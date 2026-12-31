"""Measure rerank gains (task 2) and the pool-size trade-off (task 3) on the gold set.

For each pool size N, every query goes through: hybrid top-N -> cross-encoder -> top-K.
"before" is the hybrid order of the same pool, so the only change is the reranker.

Metrics (K = 5):
  precision@5  share of the 5 context chunks whose source is a relevant doc (precision-oriented)
  hit@1, MRR@5 document level, docs ordered by their first chunk in the list
  pool recall  share of queries whose N-chunk pool contains any relevant doc
               (the ceiling: the reranker cannot exceed it)
  latency      mean milliseconds per query for the rerank stage, measured on this machine

Output: results/rerank_eval.md
"""
import time
from pathlib import Path

import numpy as np

from react_docs_rag.files import load_json
from react_docs_rag.retrieval.rerank import RerankPipeline

RESULTS = Path("results")
POOL_SIZES = [10, 25, 50, 100]
K = 5
EXAMPLE_POOL = 50


def doc_order(chunk_ids, chunks):
    seen = []
    for i in chunk_ids:
        source = chunks[i]["source"]
        if source not in seen:
            seen.append(source)
    return seen


def measure(chunk_ids, chunks, relevant):
    top = chunk_ids[:K]
    precision = sum(chunks[i]["source"] in relevant for i in top) / K
    docs = doc_order(chunk_ids, chunks)[:K]
    rank = next((r for r, d in enumerate(docs, 1) if d in relevant), None)
    return precision, rank


def aggregate(rows):
    n = len(rows)
    return {
        "precision@5": sum(p for p, _ in rows) / n,
        "hit@1": sum(r == 1 for _, r in rows),
        "mrr": sum(1 / r for _, r in rows if r) / n,
        "n": n,
    }


def fmt_rank(rank):
    return str(rank) if rank else "MISS"


def main() -> None:
    gold = load_json("evals/golden/gold_set.json")
    pipe = RerankPipeline()
    chunks = pipe.chunks
    pipe.rerank("warm-up", pipe.candidates("warm-up", 5))  # exclude model warm-up from timings

    sweep, examples = [], []
    for n in POOL_SIZES:
        before_rows, after_rows, pool_hits, rerank_ms = [], [], 0, []
        for g in gold:
            relevant = set(g["relevant_doc_ids"])
            pool = [int(i) for i in pipe.candidates(g["query"], n)]
            t0 = time.perf_counter()
            reranked = [i for i, _ in pipe.rerank(g["query"], np.array(pool))]
            rerank_ms.append((time.perf_counter() - t0) * 1000)

            before, after = measure(pool, chunks, relevant), measure(reranked, chunks, relevant)
            before_rows.append(before)
            after_rows.append(after)
            pool_hits += any(chunks[i]["source"] in relevant for i in pool)
            if n == EXAMPLE_POOL:
                examples.append((g, before, after, chunks[pool[0]]["chunk_id"], chunks[reranked[0]]["chunk_id"]))

        sweep.append((n, aggregate(before_rows), aggregate(after_rows),
                      pool_hits, float(np.mean(rerank_ms))))
        b, a = sweep[-1][1], sweep[-1][2]
        print(f"N={n:3} pool_recall={pool_hits}/{len(gold)} "
              f"P@5 {b['precision@5']:.3f}->{a['precision@5']:.3f} "
              f"hit@1 {b['hit@1']}->{a['hit@1']} MRR {b['mrr']:.3f}->{a['mrr']:.3f} "
              f"rerank {sweep[-1][4]:.0f} ms/query")

    lines = ["# Reranking evaluation\n",
             f"{len(gold)} gold queries. Stage 1: hybrid RRF top-N. Stage 2: `cross-encoder/ms-marco-MiniLM-L-6-v2`, K={K}.",
             "Before = hybrid order of the same pool. Latency measured on CPU, after a warm-up call.\n",
             "## Pool size trade-off\n",
             "| N | Pool recall | P@5 before | P@5 after | hit@1 before | hit@1 after | MRR@5 before | MRR@5 after | Rerank ms/query | Pairs scored/query |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for n, b, a, hits, ms in sweep:
        lines.append(f"| {n} | {hits}/{len(gold)} | {b['precision@5']:.3f} | {a['precision@5']:.3f} | "
                     f"{b['hit@1']}/{b['n']} | {a['hit@1']}/{a['n']} | {b['mrr']:.3f} | {a['mrr']:.3f} | {ms:.0f} | {n} |")

    lines += ["\nCost model: a local cross-encoder costs CPU time (the ms column). A hosted rerank API",
              "bills by searches or documents scored; pairs scored per query is the unit to price against",
              "the provider's current price list.\n",
              f"## Per query at N={EXAMPLE_POOL}\n",
              "| Query | Type | P@5 before | P@5 after | Doc rank before | Doc rank after | Top chunk before | Top chunk after |",
              "|---|---|---|---|---|---|---|---|"]
    for g, (pb, rb), (pa, ra), top_b, top_a in examples:
        lines.append(f"| {g['query_id']} {g['query']} | {g['type']} | {pb:.1f} | {pa:.1f} | "
                     f"{fmt_rank(rb)} | {fmt_rank(ra)} | {top_b} | {top_a} |")

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "rerank_eval.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
