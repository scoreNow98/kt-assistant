"""Reranker check: does a cross-encoder put the right page first more often than the app's own search?

A cross-encoder reads the question and one passage together and scores the pair. This takes the app's top 8
and sorts them by that score. In December 2026 it did worse than search alone (see README), so the app does
not use it and its packages are not in requirements.txt. To repeat the check (about 2 minutes, 91 MB download):

    docker compose exec api pip install onnxruntime==1.32.0 tokenizers==0.23.3 numpy==2.5.5
    docker compose exec api python eval_rerank.py <admin email>
"""
import hashlib
import sys
import time
from pathlib import Path

import httpx

import rag
from db import admin_db
from eval import TOP, load_questions, rank, workspace_ids

MODEL = "https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/resolve/233902d25c440f23af6f7d6e94d2946bac0bee0a"
FILES = {
    "onnx/model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}
FOLDER = Path("/tmp/reranker")


def download() -> None:
    for name, sha256 in FILES.items():
        path = FOLDER / Path(name).name
        if not path.exists():
            data = httpx.get(f"{MODEL}/{name}", follow_redirects=True, timeout=300).raise_for_status().content
            if hashlib.sha256(data).hexdigest() != sha256:
                sys.exit(f"{name} is not the expected file; not using it.")
            FOLDER.mkdir(exist_ok=True)
            path.write_bytes(data)


def load():
    import numpy as np
    import onnxruntime
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(FOLDER / "tokenizer.json"))
    tokenizer.enable_truncation(512)  # the most this model can read
    tokenizer.enable_padding()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 4
    session = onnxruntime.InferenceSession(str(FOLDER / "model.onnx"), options, providers=["CPUExecutionProvider"])

    def score(question: str, passages: list[str]) -> list[float]:
        pairs = tokenizer.encode_batch([(question, p) for p in passages])
        inputs = {
            "input_ids": [p.ids for p in pairs],
            "attention_mask": [p.attention_mask for p in pairs],
            "token_type_ids": [p.type_ids for p in pairs],
        }
        return session.run(None, {k: np.array(v, dtype=np.int64) for k, v in inputs.items()})[0].reshape(-1).tolist()

    return score


def main(email: str) -> None:
    download()
    score = load()
    ranks, seconds = {"search alone": [], "with reranker": []}, 0.0
    with admin_db() as conn:
        ids = workspace_ids(conn, email)
        questions = [q for q in load_questions() if q["expect"]]
        for q in questions:
            found = rag.search(conn, ids[q["workspace"]], q["question"])
            start = time.monotonic()
            scores = score(q["question"], [f"{s['document']} > {s['heading']}\n{s['text']}" for s in found])
            seconds += time.monotonic() - start
            reranked = [s for _, s in sorted(zip(scores, found), key=lambda pair: -pair[0])]
            ranks["search alone"].append(rank(found, q["expect"]))
            ranks["with reranker"].append(rank(reranked, q["expect"]))
    print(f"Right page found, out of {len(questions)} answerable questions:")
    for mode, values in ranks.items():
        print(f"{mode:>14}: " + ", ".join(f"top {k}: {sum(r is not None and r <= k for r in values)}" for k in TOP))
    print(f"reranking takes {seconds / len(questions):.2f}s per question")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
