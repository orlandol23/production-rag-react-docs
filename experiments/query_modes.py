"""Measure which retrieval mode works best for each class of query.

Labels come from query_taxonomy.json (dominant retrieval need per query).
For each class, every mode is scored on the same queries; the best mode is the
one with the highest MRR@5, so the mapping is measured, not asserted.

Output: results/query_mode_taxonomy.md
"""
from collections import defaultdict
from pathlib import Path

import numpy as np

from experiments.lexical_vs_dense import first_relevant_rank, fmt, summarize
from react_docs_rag.defaults import CHUNK_STRATEGY, DATA
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.models import load_embedder
from react_docs_rag.retrieval.fusion import rrf, weighted
from react_docs_rag.retrieval.lexical import BM25Index

RESULTS = Path("results")
MODES = {
    "dense": lambda d, l: d,
    "bm25": lambda d, l: l,
    "rrf": rrf,
    "weighted_0.8": lambda d, l: weighted(d, l, 0.8),  # in-sample alpha
}


def main() -> None:
    manifest = load_json(DATA / "manifest.json")
    gold = load_json("evals/golden/gold_set.json")
    taxonomy = load_json("evals/golden/query_taxonomy.json")
    labels = taxonomy["labels"]
    missing = [g["query_id"] for g in gold if g["query_id"] not in labels]
    assert not missing, f"queries without a taxonomy label: {missing}"

    chunks = load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl")
    vectors = np.load(DATA / "chunks" / f"{CHUNK_STRATEGY}.npy")
    model = load_embedder(manifest["model"])
    bm25 = BM25Index(chunks)
    q_vecs = model.encode([g["query"] for g in gold], normalize_embeddings=True)

    per_query = []
    for g, q in zip(gold, q_vecs):
        dense, lexical = vectors @ q, bm25.scores(g["query"])
        relevant = set(g["relevant_doc_ids"])
        ranks = {m: first_relevant_rank(f(dense, lexical), chunks, relevant)[0] for m, f in MODES.items()}
        per_query.append((g, labels[g["query_id"]], ranks))

    by_class = defaultdict(list)
    for g, label, ranks in per_query:
        by_class[label].append(ranks)

    lines = ["# Query taxonomy by retrieval mode\n",
             f"{len(gold)} queries, `{CHUNK_STRATEGY}` chunks. Best mode = highest MRR@5 within the class.",
             "`weighted_0.8` uses an alpha tuned on these same queries (in-sample).\n",
             "## Classes\n", "| Class | Definition | Queries |", "|---|---|---|"]
    for name, definition in taxonomy["classes"].items():
        lines.append(f"| {name} | {definition} | {len(by_class[name])} |")

    lines += ["\n## Mode performance per class (MRR@5, hit@1/n)\n",
              "| Class | n | " + " | ".join(MODES) + " | Best mode |", "|---|---|" + "---|" * (len(MODES) + 1)]
    for name in taxonomy["classes"]:
        group = by_class[name]
        if not group:
            continue
        stats = {m: summarize([r[m] for r in group]) for m in MODES}
        best_mrr = max(s[2] for s in stats.values())
        best = [m for m, s in stats.items() if abs(s[2] - best_mrr) < 1e-9]
        cells = [f"{s[2]:.3f} ({s[0]}/{s[3]})" for s in stats.values()]
        lines.append(f"| {name} | {len(group)} | " + " | ".join(cells) + f" | {', '.join(best)} |")

    lines += ["\n## Per query\n", "| Query | Class | " + " | ".join(MODES) + " |",
              "|---|---|" + "---|" * len(MODES)]
    for g, label, ranks in per_query:
        lines.append(f"| {g['query_id']} {g['query']} | {label} | "
                     + " | ".join(fmt(ranks[m]) for m in MODES) + " |")

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "query_mode_taxonomy.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name in taxonomy["classes"]:
        group = by_class[name]
        if group:
            scores = {m: summarize([r[m] for r in group])[2] for m in MODES}
            print(f"{name:22} n={len(group):2} " + " ".join(f"{m}={v:.3f}" for m, v in scores.items()))


if __name__ == "__main__":
    main()
