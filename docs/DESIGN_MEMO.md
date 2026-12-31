# Design memo: two production architectures for the docs RAG service

Measured numbers come from this project's runs (`results/`); anything marked *estimate* was not
measured and would need the evaluation suite and a load test before a decision.

## Option A: single node, local models (current)

Embeddings `all-MiniLM-L6-v2` and BM25 in process, cross-encoder on CPU, `qwen2.5:7b` on a local GPU
via Ollama, index as local files, traces as JSONL. One FastAPI process.

## Option B: managed components

Hosted embedding API, managed vector database with built-in hybrid search, hosted rerank API,
hosted LLM API, containerized service with several replicas, managed tracing (e.g. LangSmith).

## Comparison

| Dimension | A: single node, local | B: managed |
|---|---|---|
| Latency | Measured: 3.0 to 5.6 s per request; generation 78 to 89%, rerank about 11 to 21%, retrieval under 1% | *Estimate:* network hops added per stage; larger hosted models with streaming may cut time to first token. Must be measured |
| Cost | Fixed: hardware and power; near-zero marginal cost per request | Variable: per token, per rerank call, per vector read; prompt size (K chunks) drives the LLM bill. Prices to be checked with providers |
| Reliability | Single point of failure; degraded modes cover reranker or LLM loss but not host loss | Provider uptime and replicas; new failure modes: rate limits, provider outages, network |
| Freshness | Same pipeline: weekly rebuild, fingerprint, version swap | Same logic; managed upsert/delete by id makes incremental updates simpler |
| Observability | Own JSONL traces per stage; no UI | Trace trees in a UI (retriever span + generation span); easier for a team |
| Retrieval and answer quality | Measured: hit@5 0.938, faithfulness 0.909, key-fact coverage 0.583 (fails 0.70) | *Estimate:* stronger embeddings, rerankers and LLMs likely raise coverage; must be re-run on the same suite before claiming it |
| Data control | Corpus and questions never leave the machine | Questions and context sent to third parties |

## How the design changes per product constraint

| Constraint | Change | Reasoning from the measurements |
|---|---|---|
| Lower latency | Stream tokens; cap answer length; cache frequent questions | Generation is 78 to 89% of the time. Removing the reranker saves only 11 to 21% and broke two thresholds in the regression run |
| Lower cost | Stay on A, or B with smaller K and a response cache | Prompt tokens drive B's cost; K=5 chunks of up to 200 tokens is already small |
| Higher reliability | B with replicas, or A plus a hosted LLM as fallback when Ollama is down | Today an LLM outage degrades to sources-only answers |
| Stronger citation guarantees | Keep sentence-level citations and validation; add a semantic (LLM-judge or NLI) support check; abstain more readily | The lexical check misses meaning changes such as "planned" -> "launched" |

## Recommendation

For a documentation assistant with low traffic and a small public corpus: **Option A**, with
streaming and a response cache. Its weakest point was answer completeness (key-fact coverage
0.583), a context and validation problem and not an infrastructure one. It was fixed on 2026-12-31
([ANSWER_QUALITY_REPORT](ANSWER_QUALITY_REPORT.md)).

Move to **B or a hybrid** (local retrieval, hosted LLM) when one of these becomes true: traffic needs
more than one GPU, uptime must survive host loss, or a hosted model clears the key-fact threshold
on the same evaluation suite. The decision to switch should come from a suite run, not from
provider benchmarks.
