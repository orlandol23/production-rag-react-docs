# Production RAG over the React docs: a case study

![CI](https://github.com/orlandol23/production-rag-react-docs/actions/workflows/ci.yml/badge.svg)

A retrieval-augmented question-answering service over the React "Learn" documentation, built
stage by stage and measured at every stage: embeddings, chunking, hybrid retrieval, reranking,
grounded generation with citations, a multi-layer evaluation suite, an orchestrator with explicit
failure branches, a FastAPI service, and latency and cost profiling.

Everything runs locally: `all-MiniLM-L6-v2` embeddings, BM25, a `ms-marco-MiniLM-L-6-v2`
cross-encoder and `qwen2.5:7b` through Ollama. All numbers below were measured in this repository
on its own datasets; they describe this system on this corpus, not a general benchmark.

## Results at a glance

| Layer | Metric | Value |
|---|---|---|
| Retrieval (hybrid RRF, 32 queries) | hit@5 / MRR@5 | 0.938 / 0.727 |
| Context (rerank top-25 -> top-5) | precision@5 / context precision | 0.531 / 0.674 |
| Generation (10 reference questions) | faithfulness / citation validity | 0.909 / 1.000 |
| Abstention | out-of-scope refused / answerable refused | 5 of 5 / 0 of 10 |
| Answer | key-fact coverage | **0.583, below the 0.70 target** |
| Guardrails (5 injection attacks) | attacks that reached the answer | 0 of 5 |
| Latency (37 requests, local GPU) | p50 / p95 end to end | 3.96 s / 8.26 s |
| Cost | input / output tokens per request (p50) | 1,039 / 132 |

The weakest result is answer completeness: answers are faithful to their sources but leave out
facts. Retrieval-side changes (more context, different rerank depth) moved coverage only from
0.58 to 0.65, so the next lever is generation. See [Next steps](#next-steps).

## Architecture

```mermaid
flowchart LR
    Q[Question] --> R[Hybrid retrieval<br/>dense + BM25, RRF<br/>top-25]
    R --> RR[Cross-encoder rerank<br/>top-5]
    RR --> G{Confidence gate<br/>top logit < -2.5?}
    G -->|yes| AB[Abstain]
    G -->|no| GEN[qwen2.5:7b<br/>JSON schema,<br/>sentence citations]
    GEN --> V{Support check}
    V -->|pass| A[Cited answer]
    V -->|fail| RT[One strict retry,<br/>then abstain]
```

Every request gets a `trace_id`; each stage writes a span with timings, candidate ids, rerank
scores, token counts and validation results. Failure branches: empty retrieval, reranker down
(degraded with notice), low confidence, LLM down (sources only), unsupported answer (retry,
then abstain). Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it

Requirements: Python 3.11+, [Ollama](https://ollama.com) with `qwen2.5:7b`, and the React docs
repository cloned next to this one.

```bash
git clone https://github.com/reactjs/react.dev ../react.dev
git -C ../react.dev checkout "$(jq -r .commit evals/corpus.lock.json)"   # the version the labels refer to
python -m venv .venv && source .venv/bin/activate   # fish: source .venv/bin/activate.fish
pip install -r requirements.txt
ollama pull qwen2.5:7b

python ingest.py                  # 47 pages -> document embeddings + manifest
python chunking.py                # 3 chunking strategies -> data/chunks/
python eval_chunks.py             # chunk embeddings (cached) + chunking comparison
python ops_checks.py snapshot     # record the corpus version the index was built from

python run_pipeline.py "How do I clean up an effect?"
python run_pipeline.py --scenarios          # 1 success + 5 failure branches, traces in results/traces/
python eval_suite.py --name baseline        # full multi-layer evaluation
python -m evals.retrieval_gate --canaries   # what CI runs: retrieval against the stored baseline
python -m pytest -q test_*.py               # 34 tests: chunks, support checks, ops checks, regression rule

cp .env.example .env && uvicorn service.app:app --env-file .env
```

Sample request:

```bash
curl -s -X POST localhost:8000/v1/answer -H 'Content-Type: application/json' \
  -d '{"question": "How do I clean up an effect?"}'
```

API contract and configuration: [docs/SERVICE_README.md](docs/SERVICE_README.md).
Sample traces: [docs/sample_traces/](docs/sample_traces/).

## What was built, stage by stage

| # | Stage | Key decision and evidence | Code | Write-up |
|---|---|---|---|---|
| 1 | Embeddings baseline | One vector per page fails on details deep in long pages: verified that a missed term sat at character 4,019 of a 61,954-character page, past the 256-token window | `ingest.py`, `baseline.py` | [ERROR_ANALYSIS](docs/ERROR_ANALYSIS.md), [DESIGN](docs/DESIGN.md) |
| 2 | Chunking | Heading-aware chunks (200 tokens, 30 overlap, sized to the model's limit) recovered all three page-level misses but lost on broad topic questions | `chunking.py`, `eval_chunks.py`, `validate_chunks.py` | [CHUNKING_REPORT](docs/CHUNKING_REPORT.md) |
| 3 | Dense retrieval and failure taxonomy | CLI retriever that fails loudly on empty or out-of-sync indexes; 13 labelled failures in 10 categories, one hypothesis tested and refuted | `retrieve.py` | [FAILURE_TAXONOMY](docs/FAILURE_TAXONOMY.md) |
| 4 | Hybrid search | Dense and BM25 tie overall but win on different queries; RRF lifts MRR@5 from 0.669 to 0.727 with no tuning; exact identifiers favour BM25, user wording favours dense | `lexical.py`, `eval_hybrid.py`, `query_modes.py` | [HYBRID_REPORT](docs/HYBRID_REPORT.md) |
| 5 | Reranking | Precision@5 +0.037, no ranking gain, about 20x retrieval latency at retrieval level; pool recall saturates at N=25 | `rerank.py`, `eval_rerank.py` | [RERANK_REPORT](docs/RERANK_REPORT.md) |
| 6 | Grounding and injection | Sentence-level citations under a JSON schema; lexical support checks; 5 injection attacks at 3 defense levels | `answer.py`, `support_check.py`, `injection_test.py` | [GROUNDING_REPORT](docs/GROUNDING_REPORT.md) |
| 7 | Evaluation and regression | Multi-layer suite with thresholds; removing the reranker broke two thresholds end to end, so it stays | `eval_suite.py`, `compare_runs.py`, `ops_checks.py` | [EVAL_SPEC](docs/EVAL_SPEC.md), [REGRESSION_REPORT](docs/REGRESSION_REPORT.md) |
| 8 | Orchestration and observability | Typed stages, explicit branches, per-stage traces; confidence threshold calibrated on in-scope vs out-of-scope queries | `rag_pipeline/`, `run_pipeline.py`, `calibrate_confidence.py` | [OBSERVABILITY_REPORT](docs/OBSERVABILITY_REPORT.md) |
| 9 | Service design | FastAPI `/v1` contract, env profiles, cache keyed by corpus version, health with freshness | `service/` | [ADR-001](docs/ADR-001-freshness-reliability.md), [DESIGN_MEMO](docs/DESIGN_MEMO.md) |
| 10 | Latency and cost | Generation is 80% of p50; a leaner config was faster and cheaper but refused an answerable question, caught only by the full suite | `perf.py` | [PERFORMANCE_REPORT](docs/PERFORMANCE_REPORT.md), [OPERATING_PROFILE](docs/OPERATING_PROFILE.md) |

Engineering narrative for interviews: [docs/NARRATIVE.md](docs/NARRATIVE.md).
Readiness checklist (each stage -> artifact, metric, lesson): [docs/READINESS_CHECKLIST.md](docs/READINESS_CHECKLIST.md).

## Decisions that went against the first intuition

- **Reranker kept despite looking expensive.** At retrieval level it cost about 20x retrieval latency for
  a small precision gain. End to end it is 16% of request time, and removing it dropped faithfulness
  below threshold and caused a false abstention.
- **The fastest, cheapest config was rejected.** `lean` (N=10, K=3) was 25% faster with 35% fewer input
  tokens and higher faithfulness, but refused an answerable question. The latency experiment could
  not see that; the evaluation suite did.
- **Chunking is not an automatic win.** It fixed detail questions and hurt broad topic questions.

## Limits

- Small datasets: 32 retrieval queries, 10 reference answers, 5 out-of-scope questions. One row moves
  a metric by several points.
- Support checking is lexical; it misses meaning changes ("planned" -> "launched").
- The generator and any judge would be the same local model; outputs vary between runs even at
  temperature 0.
- Single machine, sequential requests; no concurrent load test.
- The repository is flat: experiment scripts and pipeline modules share the root so that early
  scripts keep working. A `src/` layout is a pending refactor.

## Next steps

1. Lift key-fact coverage: a generation prompt that asks for each distinct point across sources,
   evaluated against the same baseline.
2. Stream tokens and cap output length: generation dominates latency and its tail follows output length.
3. Semantic support checking (NLI or an LLM judge) alongside the lexical check.

## What CI checks

Every pull request rebuilds the index from a [pinned commit](evals/corpus.lock.json) of the React
docs and measures retrieval, context and the confidence gate on a CPU runner. The job turns red when
a metric drops beyond the [regression rule](docs/EVAL_SPEC.md#regression-rule), and it also runs three
known-bad variants to prove that it can. Generation needs a language model and still runs by hand.
The first run
reproduced the published retrieval numbers on a second machine, query by query. Decision record: [ADR-002](docs/ADR-002-retrieval-gate-in-ci.md).

## Repository layout

```
rag_pipeline/          orchestrator, typed contracts, stages, tracing
service/               FastAPI app and configuration
*.py                   pipeline stages and experiment scripts (see table above)
evals/                 regression rule, retrieval gate, corpus lock, labelled dataset
test_*.py              tests for chunk validation, support checks, ops checks, regression rule
gold_set.json, reference_answers.json, out_of_scope.json, query_taxonomy.json   datasets
docs/                  reports, ADR, design memo, diagrams, sample traces
results/               generated evaluation outputs (traces are not committed)
```

## License

The code is under the [MIT License](LICENSE). Passages quoted from the React documentation keep
their own license, described below.

## Attribution

The corpus is the React documentation from [reactjs/react.dev](https://github.com/reactjs/react.dev),
licensed under CC BY 4.0. It is not included here; evaluation outputs quote short passages from it.
