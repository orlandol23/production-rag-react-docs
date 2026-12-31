"""Fuse dense and BM25 rankings and compare against each mode alone.

Caveat: alpha is swept on the same 32 queries it is scored on, so the best alpha
is an optimistic, in-sample number. RRF needs no tuning and is the fair comparison.

Inputs:  data/chunks/structure.jsonl + .npy, data/manifest.json, evals/golden/gold_set.json
Output:  results/hybrid_eval.md
"""
from pathlib import Path

import numpy as np

from experiments.lexical_vs_dense import first_relevant_rank, fmt, summarize
from react_docs_rag.defaults import CHUNK_STRATEGY, DATA
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.models import load_embedder
from react_docs_rag.retrieval.fusion import rrf, weighted
from react_docs_rag.retrieval.lexical import BM25Index

RESULTS = Path("results")
ALPHAS = [round(a * 0.1, 1) for a in range(11)]


def main() -> None:
    manifest = load_json(DATA / "manifest.json")
    gold = load_json("evals/golden/gold_set.json")
    chunks = load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl")
    vectors = np.load(DATA / "chunks" / f"{CHUNK_STRATEGY}.npy")
    model = load_embedder(manifest["model"])
    bm25 = BM25Index(chunks)
    q_vecs = model.encode([g["query"] for g in gold], normalize_embeddings=True)

    signals = [(vectors @ q, bm25.scores(g["query"])) for g, q in zip(gold, q_vecs)]
    modes = {
        "dense": lambda d, l: d,
        "bm25": lambda d, l: l,
        "rrf": rrf,
        **{f"weighted a={a}": (lambda d, l, a=a: weighted(d, l, a)) for a in ALPHAS},
    }

    ranks = {name: [] for name in modes}
    for g, (dense, lexical) in zip(gold, signals):
        relevant = set(g["relevant_doc_ids"])
        for name, fuse in modes.items():
            ranks[name].append(first_relevant_rank(fuse(dense, lexical), chunks, relevant)[0])

    def row(name):
        h1, h5, mrr, n = summarize(ranks[name])
        return f"| {name} | {h1}/{n} | {h5}/{n} | {mrr:.3f} |"

    best_alpha = max(ALPHAS, key=lambda a: summarize(ranks[f"weighted a={a}"])[2])
    lines = ["# Hybrid search evaluation\n",
             f"`{CHUNK_STRATEGY}` chunks, {len(gold)} gold queries, docs ranked by best chunk.\n",
             "## Main comparison\n", "| Mode | hit@1 | hit@5 | MRR@5 |", "|---|---|---|---|",
             row("dense"), row("bm25"), row("rrf"), row(f"weighted a={best_alpha}"),
             f"\nBest alpha by MRR@5: {best_alpha} (in-sample, optimistic).\n",
             "## Alpha sweep (weighted)\n", "| Mode | hit@1 | hit@5 | MRR@5 |", "|---|---|---|---|"]
    lines += [row(f"weighted a={a}") for a in ALPHAS]

    lines += ["\n## Per query\n", "| Query | Type | Dense | BM25 | RRF |", "|---|---|---|---|---|"]
    for i, g in enumerate(gold):
        lines.append(f"| {g['query_id']} {g['query']} | {g['type']} | {fmt(ranks['dense'][i])} "
                     f"| {fmt(ranks['bm25'][i])} | {fmt(ranks['rrf'][i])} |")

    def score(rank):
        return 1 / rank if rank else 0.0

    lines.append("\n## RRF vs dense\n")
    for i, g in enumerate(gold):
        before, after = ranks["dense"][i], ranks["rrf"][i]
        if score(after) != score(before):
            verdict = "IMPROVED" if score(after) > score(before) else "DEGRADED"
            lines.append(f"- {verdict} {g['query_id']} [{g['type']}] `{g['query']}`: "
                         f"{fmt(before)} -> {fmt(after)}")

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "hybrid_eval.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name in ["dense", "bm25", "rrf", f"weighted a={best_alpha}"]:
        h1, h5, mrr, n = summarize(ranks[name])
        print(f"{name:16} hit@1={h1}/{n} hit@5={h5}/{n} MRR@5={mrr:.3f}")


if __name__ == "__main__":
    main()
