# Production RAG readiness checklist

Minimum evidence for beginner-level production RAG competence: one artifact, one metric and one
lesson per stage. All metrics were measured in this repository.

| Stage | Artifact | Metric | Lesson learned |
|---|---|---|---|
| Embeddings | `index/ingest.py`, `docs/DESIGN.md`, `docs/ERROR_ANALYSIS.md` | Page-level baseline hit@5 19/22, MRR@5 0.716 | A vector covers only what fits in the model's window: a term at character 4,019 of a long page was never embedded |
| Chunking | `index/chunking.py`, `index/validate.py`, `docs/CHUNKING_REPORT.md` | 65 fixed-size chunks over the token limit, rejected before embedding | Size chunks in model tokens, not characters; chunking helps detail questions and can hurt topic questions |
| Dense retrieval | `retrieval/dense.py`, `docs/FAILURE_TAXONOMY.md` | 13 labelled failures across 10 categories | Score values are not comparable across queries; read chunk text, and test hypotheses (one was refuted) |
| Hybrid search | `retrieval/lexical.py`, `experiments/hybrid_eval.py`, `docs/HYBRID_REPORT.md` | MRR@5 0.669 (dense) -> 0.727 (RRF) on 32 queries | Fusion helps when signals fail on different queries; never add raw BM25 and cosine scores |
| Reranking | `retrieval/rerank.py`, `docs/RERANK_REPORT.md` | Precision@5 0.500 -> 0.537; pool recall saturates at N=25 | A reranker only reorders what retrieval returns; judge it end to end, not in isolation |
| Grounding | `generation/answer.py`, `generation/support.py`, `docs/GROUNDING_REPORT.md` | Citation validity 1.000; correct abstention on out-of-corpus questions | Grounded is not the same as useful: a copying model passes support checks and still misses the point |
| Unsafe context | `evals/injection.py` | 0 of 5 attacks reached the answer; 4 of 5 quarantined at ingest | Text filters catch instructions, not well-written false facts; a resisted attack does not prove a defense works |
| Evaluation | `evals/suite.py`, `evals/compare_runs.py`, `docs/EVAL_SPEC.md` | Faithfulness 0.909; key-fact coverage 0.583, then 0.733 with a wider context (target 0.70) | Evaluate each stage separately; only the answer layer exposed the real weakness |
| Regression discipline | `docs/REGRESSION_REPORT.md`, `docs/PERFORMANCE_REPORT.md` | 2 changes rejected (no rerank, lean config) | Decide changes by a fixed rule on fixed datasets; the rule itself needs testing (mine had a bug) |
| Operations | `index/freshness.py`, `tests/test_freshness.py` | 7 tests for stale content, schema drift, structure drift, index sync | Freshness and schema problems fail silently unless something checks for them |
| Orchestration | `pipeline/`, `pipeline/run.py`, `docs/ARCHITECTURE.md` | 6 scenarios end in the expected branch; confidence threshold -2.5 with 0 false abstentions on 32 queries | Every failure needs an explicit, user-visible branch; thresholds on uncalibrated scores must come from data |
| Observability | `pipeline/tracing.py`, `docs/OBSERVABILITY_REPORT.md` | Tracing overhead 0 ms at p50, 1 ms at p95 | Per-stage traces show where time goes; isolated measurements pointed at the wrong bottleneck |
| Service | `service/`, `docs/SERVICE_README.md`, `docs/ADR-001-freshness-reliability.md` | `/v1/health` reports index sync, freshness and LLM reachability | Cache keys must include the corpus version; ingestion failures must never stop serving |
| Latency and cost | `experiments/latency.py`, `docs/OPERATING_PROFILE.md` | p50 3.96 s, p95 8.26 s; generation 80% of p50; 1,039 input tokens p50 | Use percentiles, not means; cost in tokens is provider-neutral; faster and cheaper can still be worse |

## Gaps still open

- Latency not measured since the context grew ([why it grew](ANSWER_QUALITY_REPORT.md)).
- Lexical support checking misses meaning changes and rejects paraphrases.
- No concurrent load test; datasets are small.
