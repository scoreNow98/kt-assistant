"""Search check: does search find the right page for each question? Takes seconds, no chat model needed.

    python eval.py <admin email>        (after loading the sample data)

eval_questions.json holds 100 questions. "expect" lists the pages that answer a question (any one is
right), or is null for a question the documents cannot answer. Those 20 are left out of the search
score and only used for the distance ranges at the end.
Prints, for search by meaning alone, with keywords counting equally (as before stage 2) and as the app
does it now, how often the right page came first, in the top 3 and in the top 8. eval_answers.py checks
the answers themselves.
"""
import json
import sys
from pathlib import Path

import rag
from db import admin_db

TOP = (1, 3, 8)


def load_questions(practice: bool = False) -> list[dict]:
    """The 100 test questions, or the 56 to tune on, so the test set stays unseen until the end."""
    return json.loads(Path(__file__).with_name("eval_practice.json" if practice else "eval_questions.json").read_text())


def has_fact(text: str, fact: str) -> bool:
    """A fact is one or more accepted spellings separated by "|"; upper and lower case are the same."""
    return any(spelling.lower() in text.lower() for spelling in fact.split("|"))


def rank(found: list[dict], expect: list[str]) -> int | None:
    """Position (from 1) of the first result from an expected page, or None."""
    return next((i for i, s in enumerate(found, 1) if s["document"] in expect), None)


def suggest_max_distance(answerable: list[float], unanswerable: list[float]) -> float | None:
    """Halfway between the farthest answerable and the nearest unanswerable question, when they do not overlap."""
    if not answerable or not unanswerable or max(answerable) >= min(unanswerable):
        return None
    return round((max(answerable) + min(unanswerable)) / 2, 3)


def workspace_ids(conn, email: str) -> dict:
    ids = dict(
        conn.execute(
            "SELECT w.name, w.id FROM workspaces w JOIN users u ON u.org_id = w.org_id WHERE u.email = %s",
            (email.lower(),),
        ).fetchall()
    )
    for name in ("client-a", "client-b"):
        if name not in ids:
            sys.exit(f"Workspace {name} not found for {email}. Load the sample data first.")
    return ids


def main(email: str) -> None:
    rag.MAX_DISTANCE = None  # measure every match, also the ones a gate would drop
    questions = load_questions()
    weights = {"meaning only": 0, "equal keywords": 1, "app": rag.KEYWORD_WEIGHT}
    ranks = {mode: [] for mode in weights}
    distances = {"answerable": [], "unanswerable": []}
    with admin_db() as conn:
        ids = workspace_ids(conn, email)
        for q in questions:
            found = {
                mode: rag.search(conn, ids[q["workspace"]], q["question"], keyword_weight=weight)
                for mode, weight in weights.items()
            }
            if found["meaning only"]:
                best = min(s["distance"] for s in found["meaning only"])
                distances["answerable" if q["expect"] else "unanswerable"].append(best)
            if not q["expect"]:
                continue
            for mode in ranks:
                ranks[mode].append(rank(found[mode], q["expect"]))
            if ranks["app"][-1] is None:
                print(f"MISS {q['id']} [{q['workspace']}] {q['question']}\n"
                      f"     wanted {' or '.join(q['expect'])}, got {[s['document'] for s in found['app']][:3]}")
    print(f"\nRight page found, out of {len(ranks['app'])} answerable questions:")
    for mode, values in ranks.items():
        print(f"{mode:>14}: " + ", ".join(f"top {k}: {sum(r is not None and r <= k for r in values)}" for k in TOP))
    for kind, values in distances.items():
        if values:
            print(f"{kind:>14}: best distance {min(values):.3f} to {max(values):.3f} ({len(values)} questions)")
    suggestion = suggest_max_distance(distances["answerable"], distances["unanswerable"])
    if suggestion is not None:
        print(f"The ranges do not overlap: try MAX_DISTANCE={suggestion}")
    elif all(distances.values()):
        print("The ranges overlap: a MAX_DISTANCE would turn away answerable questions too. Leave it unset.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
