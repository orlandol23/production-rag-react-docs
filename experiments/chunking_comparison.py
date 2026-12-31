"""Compare chunking strategies on the same gold set used for the doc-level baseline.

The gold set is labelled per document, but chunk strategies return chunks.
Each document is scored by its best chunk (max similarity), then documents are
ranked. The best chunk's section is kept to show what would ground the answer.

Inputs:  data/chunks/<strategy>.jsonl, data/embeddings.npy, data/docs.jsonl,
         data/manifest.json, evals/golden/gold_set.json
Outputs: data/chunks/<strategy>.npy (cache), results/chunking_comparison.md
"""
from pathlib import Path

import numpy as np

from react_docs_rag.defaults import DATA
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.index.embed import chunk_embeddings
from react_docs_rag.models import load_embedder

RESULTS = Path("results")
STRATEGIES = ["fixed", "recursive", "structure"]
K = 5


def rank_docs(scores, units):
    """Collapse unit scores to doc scores (max), return ranked [(doc_id, score, unit)]."""
    best = {}
    for i in np.argsort(-scores):
        doc_id = units[i]["source"]
        if doc_id not in best:
            best[doc_id] = (doc_id, float(scores[i]), units[i])
    return list(best.values())


def evaluate(q_vecs, vectors, units, gold):
    per_query, hits1, hitsk, rr = [], 0, 0, 0.0
    for g, q in zip(gold, q_vecs):
        ranked = rank_docs(vectors @ q, units)[:K]
        relevant = set(g["relevant_doc_ids"])
        rank = next((r for r, (d, _, _) in enumerate(ranked, 1) if d in relevant), None)
        hits1 += rank == 1
        hitsk += rank is not None
        rr += 1 / rank if rank else 0.0
        top_unit = ranked[0][2]
        per_query.append({"rank": rank, "top_doc": ranked[0][0],
                          "top_section": top_unit.get("section", "(whole doc)")})
    n = len(gold)
    return {"hit@1": hits1, "hit@5": hitsk, "mrr": rr / n, "n": n, "per_query": per_query}


def fmt_rank(rank):
    return str(rank) if rank else "MISS"


def main() -> None:
    manifest = load_json(DATA / "manifest.json")
    gold = load_json("evals/golden/gold_set.json")
    model = load_embedder(manifest["model"])
    q_vecs = model.encode([g["query"] for g in gold], normalize_embeddings=True)

    # Strategy 0: one vector per document (node 1 baseline).
    docs = load_jsonl(DATA / "docs.jsonl")
    units = [{"source": d["doc_id"], "section": "(whole doc)"} for d in docs]
    results = {"whole_doc": evaluate(q_vecs, np.load(DATA / "embeddings.npy"), units, gold)}

    for strategy in STRATEGIES:
        chunks = load_jsonl(DATA / "chunks" / f"{strategy}.jsonl")
        vectors = chunk_embeddings(model, strategy, chunks)
        assert vectors.shape[1] == manifest["dimensions"], "mixed maps: dimension mismatch"
        results[strategy] = evaluate(q_vecs, vectors, chunks, gold)

    names = list(results)
    lines = ["# Chunking comparison\n",
             f"Model `{manifest['model']}`, {len(gold)} gold queries, docs ranked by best chunk.\n",
             "| Strategy | hit@1 | hit@5 | MRR@5 |", "|---|---|---|---|"]
    for name in names:
        r = results[name]
        lines.append(f"| {name} | {r['hit@1']}/{r['n']} | {r['hit@5']}/{r['n']} | {r['mrr']:.3f} |")

    lines += ["\n## Rank of the first relevant doc per query\n",
              "| Query | Type | " + " | ".join(names) + " | Top section (structure) |",
              "|---|---|" + "---|" * len(names) + "---|"]
    for i, g in enumerate(gold):
        ranks = [fmt_rank(results[n]["per_query"][i]["rank"]) for n in names]
        section = results["structure"]["per_query"][i]["top_section"]
        lines.append(f"| {g['query_id']} {g['query']} | {g['type']} | " + " | ".join(ranks)
                     + f" | {section} |")

    def score(rank):
        return 1 / rank if rank else 0.0

    lines.append("\n## Changes vs whole_doc (structure strategy)\n")
    for i, g in enumerate(gold):
        before = results["whole_doc"]["per_query"][i]["rank"]
        after = results["structure"]["per_query"][i]["rank"]
        if score(after) != score(before):
            verdict = "IMPROVED" if score(after) > score(before) else "DEGRADED"
            lines.append(f"- {verdict} {g['query_id']}: {fmt_rank(before)} -> {fmt_rank(after)}"
                         f" | top doc now `{results['structure']['per_query'][i]['top_doc']}`")

    (RESULTS / "chunking_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name in names:
        r = results[name]
        print(f"{name:10} hit@1={r['hit@1']}/{r['n']} hit@5={r['hit@5']}/{r['n']} MRR@5={r['mrr']:.3f}")


if __name__ == "__main__":
    main()
