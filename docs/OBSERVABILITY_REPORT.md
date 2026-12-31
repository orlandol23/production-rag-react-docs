# Orchestration and observability

Code: `pipeline/` (contracts, stages, orchestrator, tracing), `pipeline/run.py`.
Architecture and control flow diagrams: `ARCHITECTURE.md`.
Traces: `results/traces/<scenario>.jsonl`, one JSON line per stage, keyed by `trace_id`.

## Failure scenarios (`python -m react_docs_rag.pipeline.run --scenarios`)

| Scenario | How it was triggered | Branch | Final status | User-visible behavior |
|---|---|---|---|---|
| success | normal request | happy_path | answered | 2 cited sentences |
| empty_retrieval | metadata filter matching no page (real input) | empty_retrieval | no_results | "No documentation matched this request. Try rephrasing or removing filters." |
| low_confidence | Kubernetes question (real input, top logit about -10) | low_confidence | abstained | "The documentation does not appear to cover this question." No LLM call made |
| reranker_down | reranker replaced by a failing stand-in | reranker_down | answered | Answer plus "Reranker unavailable: answer built from simplified retrieval." |
| generator_down | generator replaced by a failing stand-in | generator_down | degraded_sources_only | "Answer generator unavailable." plus the 5 most relevant sections |
| unsupported_then_retry | first draft is an invented claim | recovered_after_retry | answered | Invented claim never shown; strict retry produced a supported answer |

## Trace: successful request

| Stage | Status | ms | Diagnostics |
|---|---|---|---|
| retrieve | ok | 28 | 25 candidates; hybrid top 1 was the overview page `escape-hatches` |
| rerank | ok | 597 | top logits 5.05, 4.89, 3.70, 3.02, 2.13; pulled from pool ranks 3, 14, 1, 8, 18 |
| confidence_gate | event | - | 5.05 vs threshold -2.5: continue |
| generate | ok | 5,012 | qwen2.5:7b, attempt 1, 2 sentences, not abstained |
| validate | ok | 0.3 | passed, citation coverage 1.0, no failing sentences |
| final | event | - | answered, happy_path |

## Trace: degraded request (reranker down)

| Stage | Status | ms | Diagnostics |
|---|---|---|---|
| retrieve | ok | 14 | same 25 candidates |
| rerank | **error** | 0 | `RuntimeError: simulated: reranker service unavailable` |
| fallback | event | - | branch reranker_down, using hybrid top-5, confidence gate skipped (no calibrated score) |
| generate | ok | 2,129 | attempt 1, 1 sentence |
| validate | ok | 0.1 | passed, citation coverage 1.0 |
| final | event | - | answered, notice shown to the user |

## What the traces show

- **Generation is the bottleneck.** In the successful request the LLM took about 89% of the
  ~5.6 s total; reranking about 11%; retrieval under 1%. At retrieval level (node 5) the reranker
  looked expensive at 20x retrieval latency; end to end it is a small share.
- **Degraded mode is visible twice:** in the trace (error span, fallback event, skipped gate) and
  to the user (notice). The degraded answer was also shorter (1 sentence vs 2).
- **The reranker's value is traceable per request:** two of the five final chunks came from
  pool positions 14 and 18, which hybrid top-5 alone would never have sent.

## Limits

- Failures other than empty retrieval and low confidence were simulated with stand-in stages,
  not by taking real services down.
- Timings are from one run on one machine (local GPU for the LLM, CPU for the reranker).
- Traces are local JSONL files; a production setup would ship them to a tracing backend.
