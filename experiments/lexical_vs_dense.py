"""Dense vs BM25 on the same chunks and gold set, ranked at document level.

Inputs:  data/chunks/structure.jsonl + .npy, data/manifest.json, evals/golden/gold_set.json
Output:  results/lexical_vs_dense.md
"""
from collections import defaultdict
from pathlib import Path

import numpy as np

from experiments.chunking_comparison import rank_docs
from react_docs_rag.defaults import CHUNK_STRATEGY, DATA
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.models import load_embedder
from react_docs_rag.retrieval.lexical import BM25Index

RESULTS = Path("results")
K = 5


def first_relevant_rank(scores, chunks, relevant):
    if scores.max() <= 0:  # BM25: no query term in any chunk -> empty lexical retrieval
        return None, "(no match)"
    ranked = rank_docs(scores, chunks)[:K]
    rank = next((r for r, (d, _, _) in enumerate(ranked, 1) if d in relevant), None)
    return rank, ranked[0][0]


def summarize(ranks):
    n = len(ranks)
    return (sum(r == 1 for r in ranks), sum(r is not None for r in ranks),
            sum(1 / r for r in ranks if r) / n, n)


def fmt(rank):
    return str(rank) if rank else "MISS"


def main() -> None:
    manifest = load_json(DATA / "manifest.json")
    gold = load_json("evals/golden/gold_set.json")
    chunks = load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl")
    vectors = np.load(DATA / "chunks" / f"{CHUNK_STRATEGY}.npy")
    model = load_embedder(manifest["model"])
    bm25 = BM25Index(chunks)
    q_vecs = model.encode([g["query"] for g in gold], normalize_embeddings=True)

    rows = []
    for g, q in zip(gold, q_vecs):
        relevant = set(g["relevant_doc_ids"])
        dense_rank, dense_top = first_relevant_rank(vectors @ q, chunks, relevant)
        lex_rank, lex_top = first_relevant_rank(bm25.scores(g["query"]), chunks, relevant)
        rows.append((g, dense_rank, dense_top, lex_rank, lex_top))

    lines = ["# Lexical (BM25) vs dense retrieval\n",
             f"Same `{CHUNK_STRATEGY}` chunks, docs ranked by best chunk, {len(gold)} gold queries.\n",
             "| Mode | Query type | hit@1 | hit@5 | MRR@5 |", "|---|---|---|---|---|"]
    by_type = defaultdict(list)
    for row in rows:
        by_type[row[0]["type"]].append(row)
    for label, group in [("all", rows)] + sorted(by_type.items()):
        for mode, idx in [("dense", 1), ("bm25", 3)]:
            h1, h5, mrr, n = summarize([r[idx] for r in group])
            lines.append(f"| {mode} | {label} | {h1}/{n} | {h5}/{n} | {mrr:.3f} |")

    lines += ["\n## Per query\n", "| Query | Type | Dense | BM25 | Dense top doc | BM25 top doc |",
              "|---|---|---|---|---|---|"]
    for g, dr, dt, lr, lt in rows:
        lines.append(f"| {g['query_id']} {g['query']} | {g['type']} | {fmt(dr)} | {fmt(lr)} | {dt} | {lt} |")

    def better(a, b):
        return (1 / a if a else 0) > (1 / b if b else 0)

    lex_wins = [r for r in rows if better(r[3], r[1])]
    dense_wins = [r for r in rows if better(r[1], r[3])]
    lines.append("\n## BM25 ranked the relevant doc higher\n")
    lines += [f"- {g['query_id']} `{g['query']}`: dense {fmt(dr)} -> bm25 {fmt(lr)}" for g, dr, _, lr, _ in lex_wins]
    lines.append("\n## Dense ranked the relevant doc higher\n")
    lines += [f"- {g['query_id']} `{g['query']}`: bm25 {fmt(lr)} -> dense {fmt(dr)}" for g, dr, _, lr, _ in dense_wins]

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "lexical_vs_dense.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for mode, idx in [("dense", 1), ("bm25", 3)]:
        h1, h5, mrr, n = summarize([r[idx] for r in rows])
        print(f"{mode:6} hit@1={h1}/{n} hit@5={h5}/{n} MRR@5={mrr:.3f}")
    print(f"bm25 better on {len(lex_wins)} queries | dense better on {len(dense_wins)} queries")


if __name__ == "__main__":
    main()
