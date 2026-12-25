"""Answer check: asks the 100 questions through the real pipeline (search, fit, answer) and marks each answer.

    python eval_answers.py <admin email> [--save NAME] [--every N] [--practice]
    python eval_answers.py <admin email> --rescore NAME

--save NAME  writes every answer and mark to eval_results/NAME.json as it goes, to compare versions
--every N    asks only every Nth question, for a quick look (not a score to quote)
--practice   asks the 56 practice questions instead: try a new prompt on these, then run the 100 once
--rescore    marks the saved answers of NAME again after a correction to eval_questions.json; asks the
             model only questions that were reworded or, after an interrupted run, never asked

An answerable question passes when the answer contains every fact in "facts", cites a source from an
expected page, cites only sources it was given, and does not also say "not found". An unanswerable one
passes only when the answer says "not found" and claims nothing else (no citations).
The facts check that the key point is there, not that the rest of the answer is good.
"""
import argparse
import json
import re
import statistics
import time
from pathlib import Path

import rag
from db import admin_db
from eval import has_fact, load_questions, workspace_ids


RESULTS = Path(__file__).with_name("eval_results")
CODE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)  # choices[0] in sample code is not a citation


def score(entry: dict, answer: str, sources: list[dict]) -> tuple[bool, str]:
    """(passed, reason). Pure, so it is tested without a model."""
    cited = rag.cited_order(answer)
    refused = rag.says_not_found(answer)
    if not entry["expect"]:
        return (True, "ok") if refused and not cited else (False, "answered, but should only say not found")
    if refused:
        return False, "says not found"
    if not cited:
        return False, "cites no source"
    by_number = {s["n"]: s["document"] for s in sources}
    if missing := [n for n in rag.cited_order(CODE.sub("", answer)) if n not in by_number]:
        return False, f"cites {missing}, which was not a source"
    pages = {by_number[n] for n in cited if n in by_number}
    if not pages & set(entry["expect"]):
        return False, f"cites {sorted(pages)}, wanted {' or '.join(entry['expect'])}"
    if absent := [fact for fact in entry["facts"] if not has_fact(answer, fact)]:
        return False, f"missing fact: {', '.join(absent)}"
    return True, "ok"


def report(results: list[dict]) -> dict:
    """Prints the score per group of questions and returns it."""
    groups = {"all": results}
    for r in results:
        groups.setdefault("answerable" if r["answerable"] else "unanswerable", []).append(r)
        groups.setdefault("  " + r["kind"], []).append(r)
    print()
    for name, rs in groups.items():
        good = sum(r["passed"] for r in rs)
        print(f"{name:<14} {good:>3}/{len(rs):<3} {good / len(rs):.0%}")
    print(f"typical time per question: {statistics.median(r['seconds'] for r in results)}s")
    return {name.strip(): {"passed": sum(r["passed"] for r in rs), "total": len(rs)} for name, rs in groups.items()}


def write(name: str, about: dict, results: list[dict]) -> None:
    path = RESULTS / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(about | {"results": results}, indent=1, ensure_ascii=False) + "\n")


def ask(conn, workspace_id: int, q: dict) -> dict:
    start = time.monotonic()
    sources = rag.fit(rag.search(conn, workspace_id, q["question"]))
    answer = "".join(rag.answer_stream(sources, q["question"]))
    seconds = round(time.monotonic() - start, 1)
    return mark(q, {"question": q["question"], "seconds": seconds, "answer": answer, "sources": [s["document"] for s in sources]})


def mark(q: dict, asked: dict) -> dict:
    sources = [{"n": n, "document": d} for n, d in enumerate(asked["sources"], 1)]  # numbered as search numbers them
    passed, reason = score(q, asked["answer"], sources)
    print(f"{'ok  ' if passed else 'FAIL'} {q['id']} {q['question']}  ({asked['seconds']}s)" + ("" if passed else f"\n       {reason}"), flush=True)
    return {"id": q["id"], "kind": q["kind"], "answerable": bool(q["expect"]), "passed": passed, "reason": reason} | asked


def main(email: str, save: str | None, every: int, rescore: str | None, practice: bool) -> None:
    about, saved = {"chat_model": rag.CHAT_MODEL, "embed_model": rag.EMBED_MODEL, "every": every, "practice": practice}, {}
    if rescore:
        about = json.loads((RESULTS / f"{rescore}.json").read_text())
        saved = {r["question"]: r for r in about.pop("results")}
        if about["chat_model"] != rag.CHAT_MODEL:
            raise SystemExit(f"{rescore} was made with {about['chat_model']}, not {rag.CHAT_MODEL}.")
    results, name = [], save or rescore
    with admin_db() as conn:
        ids = workspace_ids(conn, email)
        for q in load_questions(about.get("practice", False))[:: about["every"]]:
            if old := saved.get(q["question"]):
                results.append(mark(q, {k: old[k] for k in ("question", "seconds", "answer", "sources")}))
            else:
                results.append(ask(conn, ids[q["workspace"]], q))
                if save:  # a long run that stops half way keeps its answers
                    write(save, about, results)
    about["summary"] = report(results)
    if name:
        write(name, about, results)
        print(f"saved to {RESULTS.name}/{name}.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--save", metavar="NAME")
    parser.add_argument("--every", type=int, default=1, metavar="N")
    parser.add_argument("--rescore", metavar="NAME")
    parser.add_argument("--practice", action="store_true")
    args = parser.parse_args()
    main(args.email, args.save, args.every, args.rescore, args.practice)
