# Operating profile: React docs RAG service

> **2026-12-31:** the default is now eight chunks with neighbours ([ADR-004](ADR-004-wider-context.md)).
> The latency and token numbers below describe the November configuration.

Default configuration: hybrid retrieval, rerank N=25, K=5, `qwen2.5:7b` local, prod profile (cache on).
Targets are set from measured values (`PERFORMANCE_REPORT.md`, 2026-11-03) with headroom; revisit
after any model, hardware or configuration change.

## Targets

| Target | Value | Basis |
|---|---|---|
| Latency p95, uncached | <= 9.0 s | Measured 8.26 s over 37 requests |
| Latency p50, uncached | <= 4.5 s | Measured 3.96 s |
| Latency, cache hit | <= 50 ms | No retrieval or generation on a hit |
| Retrieval failure rate (no relevant doc in top 5) | <= 20% | Evaluation threshold hit@5 >= 0.80; measured 6% (2/32) |
| Faithfulness (supported answer sentences) | >= 90% | Evaluation threshold; measured 0.909 |
| False abstention on reference questions | 0 | Evaluation threshold; measured 0/10 |
| Index staleness | <= 7 days | ADR-001 |

## Cost per request

| Measure | p50 | p95 | Note |
|---|---|---|---|
| Input tokens | 1,039 | 1,853 | Context (K=5 chunks) plus instructions; retries roughly double it |
| Output tokens | 132 | 352 | |
| GPU generation time | 3.2 s | 7.5 s | Local cost driver |

Money per request = input tokens x input price + output tokens x output price, using the
provider's current price list if generation moves to a hosted model. Locally, cost is GPU time
and power; the marginal cost per request is close to zero while one GPU covers the load.

## Alerts

| Condition | Window | Severity | First check |
|---|---|---|---|
| p95 latency > 9 s | rolling 100 requests | warning | Output token p95; retry rate |
| `generator_down` or `reranker_down` branch seen | any | critical | `/v1/health`; Ollama service |
| `/v1/health` status degraded | any | critical | freshness, index sync, LLM reachability |
| Abstention rate (low_confidence + unsupported_after_retry) > 2x weekly baseline | daily | warning | Corpus change? Validation rule change? |
| Input tokens p95 > 4,500 | daily | warning | Context window is 8,192 tokens |
| Evaluation suite regression on a rebuild | each build | blocks publish | `evals/compare_runs.py` output |

## How these are measured

- Per-request stage timings, branch and token counts come from the JSONL traces
  (`results/traces/`); `experiments/latency.py` aggregates them into p50 and p95.
- Quality targets come from `evals/suite.py` on the fixed datasets, run on every rebuild.
- Freshness comes from `/v1/health` (fingerprint vs current source files).

## Known gap

Key-fact coverage (0.58, target 0.70) fails in every configuration tested. It is tracked, not
alerted, until a generation-side change lifts it above the threshold.
