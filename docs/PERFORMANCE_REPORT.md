# Latency, cost and quality

> **2026-12-31:** the default is now eight chunks with neighbours ([ADR-004](ADR-004-wider-context.md)).
> The latency and token numbers below describe the November configuration.

Hardware: one desktop; LLM `qwen2.5:7b` on the GPU via Ollama; embeddings, BM25 and cross-encoder on CPU.
Scripts: `python -m experiments.latency profile`, `python -m experiments.latency experiments`, `evals/suite.py`, `evals/compare_runs.py`.

## 1. Latency profile by stage (baseline: rerank N=25, K=5)

37 requests (32 in-scope, 5 out-of-scope), first warm-up request discarded.

| Stage | p50 ms | p95 ms | Share of p50 total |
|---|---|---|---|
| retrieve (embed + BM25 + RRF) | 31 | 162 | 1% |
| rerank (25 pairs, CPU) | 650 | 722 | 16% |
| generate | 3,176 | 7,510 | 80% |
| validate | 0 | 2 | 0% |
| overhead (tracing, glue) | 0 | 1 | 0% |
| **total** | **3,959** | **8,262** | 100% |

| Tokens per request | p50 | p95 |
|---|---|---|
| prompt (input) | 1,039 | 1,853 |
| output | 132 | 352 |

**Bottleneck: generation**, 80% of the median request. Its tail (p95 2.4x p50) tracks output length
(output tokens p95 352 vs p50 132) and retries, which send the prompt twice (input p95 near 2x p50).
Retrieval and tracing overhead are negligible.

**Mitigations, in order of effort:**
1. Cap output length (`num_predict` in Ollama) and ask for concise answers: attacks the tail directly.
2. Stream tokens: time to first token drops to roughly prompt processing time, total unchanged.
3. Response cache keyed by corpus version (already in the service, on in prod).
4. Cross-encoder on the GPU: would cut part of the 650 ms, but needs a ROCm build of PyTorch.

Not a mitigation: removing the reranker. It is 16% of the time and removing it broke two
evaluation thresholds (see `REGRESSION_REPORT.md`).

## 2. Quality-cost experiments

10 reference questions per configuration, through the full orchestrator (validation included).

| Config | Rerank | Pool N | K | p50 ms | p95 ms | Prompt tokens p50 | Output tokens p50 | Key-fact coverage | Answered |
|---|---|---|---|---|---|---|---|---|---|
| baseline | yes | 25 | 5 | 3,666 | 6,449 | 1,044 | 124 | 0.583 | 9/10 |
| no_rerank | no | 25 | 5 | 2,193 | 5,285 | 990 | 86 | 0.567 | 8/10 |
| lean | yes | 10 | 3 | 2,746 | 5,667 | 674 | 94 | 0.617 | 9/10 |
| wide | yes | 50 | 8 | 4,792 | 9,553 | 1,516 | 128 | 0.650 | 10/10 |

Estimated cost is reported in tokens; multiply by a provider's current per-token prices to get
money. Locally the cost is GPU time, which tracks the generate column.

### Full-suite check of the most promising config (`lean`)

`lean` looked better on every axis above, so it went through the evaluation suite and the
regression rule before being considered as default:

| Metric | baseline | lean |
|---|---|---|
| faithfulness | 0.909 | 1.000 |
| key-fact coverage | 0.583 | 0.617 (still below 0.70) |
| false abstention | 0 | **1 (breaks threshold)** |
| context precision | 0.674 | 0.659 (flagged; within noise for 32 queries) |

Verdict: **REJECT as default.** With 3 chunks, one answerable question lacked context and the
model abstained. The latency experiment alone could not show this cost.

### Recommended profiles

| Profile | Config | When |
|---|---|---|
| **default** | baseline: rerank, N=25, K=5 | Passes every threshold except key-fact coverage, which no config passes |
| latency | lean: rerank, N=10, K=3 | Tight latency budget; accepts about 1 in 10 extra refusals |
| quality | wide: rerank, N=50, K=8 | Completeness matters more than speed; +31% latency, +45% input tokens; not yet run through the suite |

Key-fact coverage stays below 0.70 in every configuration, rising only from 0.58 to 0.65 with
more context. Retrieval knobs do not fix it; the next lever is generation (prompt or model).

> **Correction, 2026-12-31.** That conclusion did not survive sentence-level labels: five chunks often leave out the
> paragraph that answers, although they come from the right page. See [ANSWER_QUALITY_REPORT](ANSWER_QUALITY_REPORT.md).

## Limits

- Single machine, one request at a time; no concurrent load was tested.
- 10 reference questions for quality: differences under about 0.05 coverage are within noise.
- The regression rule has no tolerance margin; a 0.015 drop was flagged. A margin (for example 0.02)
  would avoid rejections caused by noise.
- Outputs vary between runs even at temperature 0, which also moves latency.
