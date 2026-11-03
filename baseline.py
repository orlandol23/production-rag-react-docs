"""Run the gold set against the embedding index and report hit/miss per query.

Inputs:  data/embeddings.npy, data/docs.jsonl, data/manifest.json, gold_set.json
Outputs: results/baseline.csv  -> one row per query, top-k ids and scores
         results/baseline.md   -> same table in Markdown + summary metrics
"""
import csv
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

DATA = Path("data")
OUT = Path("results")
K = 5


def load():
    manifest = json.loads((DATA / "manifest.json").read_text())
    embeddings = np.load(DATA / "embeddings.npy")
    docs = [json.loads(line) for line in open(DATA / "docs.jsonl", encoding="utf-8")]
    gold = json.loads(Path("gold_set.json").read_text(encoding="utf-8"))
    return manifest, embeddings, docs, gold


def main() -> None:
    manifest, embeddings, docs, gold = load()

    # Same map, same ruler: query model must match the index contract.
    model = SentenceTransformer(manifest["model"])
    queries = [g["query"] for g in gold]
    q_vecs = model.encode(queries, normalize_embeddings=True)
    assert q_vecs.shape[1] == manifest["dimensions"], "mixed maps: dimension mismatch"

    # Unit vectors: dot product == cosine similarity.
    scores = q_vecs @ embeddings.T
    doc_ids = [d["doc_id"] for d in docs]

    rows, hits1, hitsk, rr = [], 0, 0, 0.0
    for g, row_scores in zip(gold, scores):
        order = np.argsort(-row_scores)[:K]
        top = [doc_ids[i] for i in order]
        relevant = set(g["relevant_doc_ids"])
        rank = next((r for r, d in enumerate(top, 1) if d in relevant), None)

        hits1 += rank == 1
        hitsk += rank is not None
        rr += 1 / rank if rank else 0.0

        rows.append({
            "query_id": g["query_id"],
            "type": g["type"],
            "query": g["query"],
            "expected": "; ".join(g["relevant_doc_ids"]),
            "first_relevant_rank": rank or "-",
            "result": "HIT" if rank else "MISS",
            "top_k": "; ".join(f"{d} ({row_scores[i]:.2f})" for d, i in zip(top, order)),
        })

    n = len(gold)
    summary = (
        f"queries={n} | hit@1={hits1}/{n} | hit@{K}={hitsk}/{n} | MRR@{K}={rr / n:.3f} "
        f"| model={manifest['model']}"
    )

    OUT.mkdir(exist_ok=True)
    with open(OUT / "baseline.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    header = "| " + " | ".join(rows[0].keys()) + " |"
    sep = "|" + "---|" * len(rows[0])
    lines = [f"# Embedding baseline\n\n{summary}\n", header, sep]
    lines += ["| " + " | ".join(str(v) for v in r.values()) + " |" for r in rows]
    (OUT / "baseline.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for r in rows:
        print(f"{r['result']:4} {r['query_id']} [{r['type']}] rank={r['first_relevant_rank']}")
    print(summary)


if __name__ == "__main__":
    main()
