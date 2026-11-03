# Reranking: does it pay off on this corpus?

Stage 1: hybrid RRF (dense `all-MiniLM-L6-v2` + BM25) over 2,889 structure chunks, top-N.
Stage 2: `cross-encoder/ms-marco-MiniLM-L-6-v2` over the N pairs, keep K = 5.
Gold set: 32 queries labelled per document. "Before" is the hybrid order of the same pool.
Pipeline diagram: `RERANK_PIPELINE.md`. Per-query before/after table: `results/rerank_eval.md`.

## Results by candidate pool size

| N | Pool recall | Precision@5 before -> after | hit@1 before -> after | MRR@5 before -> after | Rerank latency (ms/query, CPU) |
|---|---|---|---|---|---|
| 10 | 29/32 | 0.500 -> 0.525 | 18 -> 17 | 0.719 -> 0.677 | 267 |
| 25 | 31/32 | 0.500 -> 0.531 | 18 -> 18 | 0.727 -> 0.719 | 578 |
| 50 | 31/32 | 0.500 -> 0.537 | 18 -> 18 | 0.727 -> 0.719 | 989 |
| 100 | 31/32 | 0.500 -> 0.537 | 18 -> 18 | 0.727 -> 0.716 | 1807 |

Stage 1 retrieval takes about 28 ms per query on the same machine.
Consistency check: "before" MRR at N >= 25 (0.727) matches the hybrid RRF evaluation of node 4.

## What the numbers say

- **Precision improved a little.** Precision@5 rose from 0.500 to 0.537 at N = 50, about
  6 more relevant chunks out of 160 context slots across 32 queries.
- **Document ranking did not improve.** hit@1 stayed at 18/32 and MRR@5 dipped slightly.
  At N = 10 both dropped: a small pool gives the reranker fewer good alternatives.
- **Pool recall caps the gain.** It reaches its maximum (31/32) at N = 25. Larger pools add
  latency without adding reachable evidence.
- **Latency grows linearly with N**, roughly 18 to 27 ms per pair on CPU. At N = 25 the rerank
  stage is about 20 times the cost of retrieval.

## Single-query example

`how do I clean up an effect?` (N = 50): the hybrid order put an overview page (`escape-hatches`)
first. After reranking, 4 of the 5 context chunks came from `synchronizing-with-effects`, three of
them from pool positions 14, 26 and 42, and the overview page dropped to 4th.

## Decision

On this corpus, with this reranker, reranking buys a modest precision gain and no ranking gain,
at roughly 20 times the retrieval latency. If it is kept, N = 25 is the cheapest pool that reaches
maximum pool recall. It should not be assumed to help without measuring it on the target data.

## Hypotheses, not verified

- `ms-marco` rerankers are trained on web search questions; React documentation with code blocks
  is a domain shift that may limit gains.
- Document-level labels hide part of the effect: a reranker can move the explaining chunk of the
  right page above a chunk that only mentions the term, and the doc-level metric does not change.
- Concentrating the context in one page raises precision but can drop a useful second source.

## Cost note

A local cross-encoder costs CPU time (latency column). A hosted rerank API charges by searches or
documents scored; pairs scored per query (= N) is the unit to price against the provider's
current price list.
