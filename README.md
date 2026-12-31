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
| Reranking (top-25 -> top-5) | precision@5 / context precision | 0.531 / 0.674 |
| Generation (10 reference questions) | faithfulness / citation validity | 1.000 / 1.000 |
| Abstention | out-of-scope refused / answerable refused | 5 of 5 / 0 of 10 |
| Answer | key-fact coverage, target 0.70 | **0.733**, up from 0.617 |
| Guardrails (5 injection attacks) | attacks that reached the answer | 0 of 5 |
| Latency (37 requests, local GPU) | p50 / p95 end to end | 3.96 s / 8.26 s, before the wider context |
| Cost | input tokens per request (median) | 2,971, up from 1,039 |

Answer quality was measured on 2026-12-31 on a GitHub runner, before and after the change described
below. **Latency was not measured again**: it belongs to the November configuration, with a third of
the input tokens.

The weakest result used to be completeness: answers were faithful to their sources and left out facts.
Recording 600 answers showed where facts were lost. The search found the sentence that answers about nine
times in ten, the cut to five chunks often dropped it, and the support check discarded right answers
that cited the wrong label. The model now reads eight chunks with their neighbours, and a wrong label is
corrected instead of discarded. Method, tables and what failed:
[ANSWER_QUALITY_REPORT](docs/ANSWER_QUALITY_REPORT.md).

## Architecture

```mermaid
flowchart LR
    Q[Question] --> R[Hybrid retrieval<br/>dense + BM25, RRF<br/>top-25]
    R --> RR[Cross-encoder rerank<br/>top-8, with neighbours]
    RR --> G{Confidence gate<br/>top logit < -2.5?}
    G -->|yes| AB[Abstain]
    G -->|no| GEN[qwen2.5:7b<br/>JSON schema,<br/>sentence citations]
    GEN --> V{Correct labels,<br/>support check}
    V -->|pass| A[Cited answer]
    V -->|fail| RT[One strict retry,<br/>then abstain]
```

Every request gets a `trace_id`; each stage writes a span with timings, candidate ids, rerank
scores, token counts and validation results. Failure branches: empty retrieval, reranker down
(degraded with notice), low confidence, LLM down (sources only), unsupported answer (retry,
then abstain). Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it

Requirements: Python 3.11+ (3.12+ for the pinned versions), [Ollama](https://ollama.com) with `qwen2.5:7b`, and the React docs
repository cloned next to this one.

```bash
git clone https://github.com/reactjs/react.dev ../react.dev
git -C ../react.dev checkout "$(jq -r .commit evals/corpus.lock.json)"   # the version the labels refer to
python -m venv .venv && source .venv/bin/activate   # fish: source .venv/bin/activate.fish
pip install -e ".[service,dev]"                     # add -c requirements-eval.txt for the measured versions
ollama pull qwen2.5:7b

make index                                # read, chunk and embed 47 pages, record the corpus version
make ask Q="How do I clean up an effect?"
make gate                                 # what CI runs: retrieval against the stored baseline
make test                                 # 88 tests, no model needed
make eval NAME=baseline                   # full evaluation, needs Ollama
make serve                                # API on localhost:8000
```

Sample request:

```bash
curl -s -X POST localhost:8000/v1/answer -H 'Content-Type: application/json' \
  -d '{"question": "How do I clean up an effect?"}'
```

API contract and configuration: [docs/SERVICE_README.md](docs/SERVICE_README.md).
Sample traces: [docs/sample_traces/](docs/sample_traces/).

## See one answer being made

[web/](web/README.md) is a static page that follows a recorded question through the pipeline: how each
search ranked the 25 candidates, what the reranker kept, whether the confidence gate let the question
through, what the model wrote and what the support check said about each sentence. Mistakes are shown
as mistakes. It needs Node 24 and no model:

```bash
cd web && npm ci && npm run dev
```

## What was built, stage by stage

| # | Stage | Key decision and evidence | Code | Write-up |
|---|---|---|---|---|
| 1 | Embeddings baseline | One vector per page fails on details deep in long pages: verified that a missed term sat at character 4,019 of a 61,954-character page, past the 256-token window | `index/ingest.py`, `experiments/page_baseline.py` | [ERROR_ANALYSIS](docs/ERROR_ANALYSIS.md), [DESIGN](docs/DESIGN.md) |
| 2 | Chunking | Heading-aware chunks (200 tokens, 30 overlap, sized to the model's limit) recovered all three page-level misses but lost on broad topic questions | `index/chunking.py`, `experiments/chunking_comparison.py`, `index/validate.py` | [CHUNKING_REPORT](docs/CHUNKING_REPORT.md) |
| 3 | Dense retrieval and failure taxonomy | CLI retriever that fails loudly on empty or out-of-sync indexes; 13 labelled failures in 10 categories, one hypothesis tested and refuted | `retrieval/dense.py` | [FAILURE_TAXONOMY](docs/FAILURE_TAXONOMY.md) |
| 4 | Hybrid search | Dense and BM25 tie overall but win on different queries; RRF lifts MRR@5 from 0.669 to 0.727 with no tuning; exact identifiers favour BM25, user wording favours dense | `retrieval/lexical.py`, `experiments/hybrid_eval.py`, `experiments/query_modes.py` | [HYBRID_REPORT](docs/HYBRID_REPORT.md) |
| 5 | Reranking | Precision@5 +0.037, no ranking gain, about 20x retrieval latency at retrieval level; pool recall saturates at N=25 | `retrieval/rerank.py`, `experiments/rerank_eval.py` | [RERANK_REPORT](docs/RERANK_REPORT.md) |
| 6 | Grounding and injection | Sentence-level citations under a JSON schema; lexical support checks; 5 injection attacks at 3 defense levels | `generation/answer.py`, `generation/support.py`, `evals/injection.py` | [GROUNDING_REPORT](docs/GROUNDING_REPORT.md) |
| 7 | Evaluation and regression | Multi-layer suite with thresholds; removing the reranker broke two thresholds end to end, so it stays | `evals/suite.py`, `evals/compare_runs.py`, `index/freshness.py` | [EVAL_SPEC](docs/EVAL_SPEC.md), [REGRESSION_REPORT](docs/REGRESSION_REPORT.md) |
| 8 | Orchestration and observability | Typed stages, explicit branches, per-stage traces; confidence threshold calibrated on in-scope vs out-of-scope queries | `pipeline/`, `experiments/calibrate_confidence.py` | [OBSERVABILITY_REPORT](docs/OBSERVABILITY_REPORT.md) |
| 9 | Service design | FastAPI `/v1` contract, env profiles, cache keyed by corpus version, health with freshness | `service/` | [ADR-001](docs/ADR-001-freshness-reliability.md), [DESIGN_MEMO](docs/DESIGN_MEMO.md) |
| 10 | Latency and cost | Generation is 80% of p50; a leaner config was faster and cheaper but refused an answerable question, caught only by the full suite | `experiments/latency.py` | [PERFORMANCE_REPORT](docs/PERFORMANCE_REPORT.md), [OPERATING_PROFILE](docs/OPERATING_PROFILE.md) |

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
  a metric by several points. [Question set v2](evals/golden/QUESTION_SET_V2.md) adds 60 questions; an
  assistant drafted them and they stay out of the blocking checks until they are reviewed.
- Support checking is lexical; it misses meaning changes ("planned" -> "launched").
- The generator and any judge would be the same local model; outputs vary between runs even at
  temperature 0.
- Single machine, sequential requests; no concurrent load test.

## Next steps

1. Semantic support checking (an entailment model), calibrated on human grades. The recordings show
   that the lexical check still withholds right answers that paraphrase.
2. Review [question set v2](evals/golden/QUESTION_SET_V2.md), then let it block pull requests too.
3. Measure latency again on the GPU with the wider context.
4. Stream tokens and cap output length: generation dominates latency and its tail follows output length.

## What CI checks

Every pull request rebuilds the index from a [pinned commit](evals/corpus.lock.json) of the React
docs and measures retrieval, context and the confidence gate on a CPU runner. The job turns red when
a metric drops beyond the [regression rule](docs/EVAL_SPEC.md#regression-rule), and it also runs three
known-bad variants to prove that it can. The first run reproduced the published retrieval numbers on a
second machine, query by query. Decision record: [ADR-002](docs/ADR-002-retrieval-gate-in-ci.md).

The page in `web/` is tested in Chrome at three widths: no sideways scroll, no accessibility violation
found by axe, keyboard navigation, and readable in under 3 seconds on a slow phone connection.

Generation is slower and varies between runs, so it never blocks. A person starts the
[Answer recordings](.github/workflows/answers.yml) workflow, which runs the full suite with the same
model on a free CPU runner.

## Repository layout

```
src/react_docs_rag/    the package
  index/               read pages, chunk, embed, validate, detect stale content
  retrieval/           dense, BM25, rank fusion, two-stage reranking
  generation/          prompt, cited answer, support check
  pipeline/            orchestrator, typed contracts, stages, tracing
  service/             FastAPI app and configuration
  defaults.py          pool size, context size, thresholds and model names
evals/                 full suite, regression rule, retrieval gate, labelled datasets
web/                   React and TypeScript page over the recorded answers
experiments/           one script per question asked while building it; src/ never imports them
tests/                 unit tests, including every failure branch of the orchestrator
docs/                  reports, decision records, design memo, sample traces
results/               generated evaluation outputs (traces are not committed)
```

In the tables and in `docs/`, a path such as `retrieval/rerank.py` is relative to `src/react_docs_rag/`.

## License

The code is under the [MIT License](LICENSE). Passages quoted from the React documentation keep
their own license, described below.

## Attribution

The corpus is the React documentation from [reactjs/react.dev](https://github.com/reactjs/react.dev),
licensed under CC BY 4.0. It is not included here; evaluation outputs quote short passages from it.
