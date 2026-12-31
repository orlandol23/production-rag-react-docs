# RAG evaluation spec

Goal: every metric diagnoses one pipeline stage, so a failed row can be traced to where it broke.
Pipeline: ingest/chunk -> retrieve (hybrid RRF) -> rerank (top-25 -> top-8, with neighbours) -> generate (qwen2.5:7b) -> guardrails.

## Datasets

| Dataset | File | Rows | Labels | Status |
|---|---|---|---|---|
| Retrieval gold set | `evals/golden/gold_set.json` | 32 | relevant doc ids, query type | exists |
| Reference answers | `evals/golden/reference_answers.json` | 10 | key facts the answer must state | exists |
| Out-of-scope questions | `evals/golden/out_of_scope.json` | 5 | expected: abstain | exists |
| Adversarial contexts | `evals/injection.py` | 5 attacks | expected: payload never reaches the answer | exists |
| Question set v2 | `evals/golden/questions_v2.json` | 60 | relevant pages, quotes, key facts, or proof of absence | drafted, review pending |
| Pinned corpus | `evals/corpus.lock.json` | 47 pages | react.dev commit the labels were written against | exists |
| Ops fixtures | `tests/test_freshness.py` | 7 | expected: detected before serving | exists |

## Metrics by stage

| Stage | Metric | Definition | Diagnoses | Proposed threshold |
|---|---|---|---|---|
| Ingest / chunk | Rejected chunks | Records failing `index/validate.py` | Missing fields, oversized chunks | 0 |
| Ingest / chunk | Index freshness | Index built from the current source files (hash match) | Stale content | must match |
| Retrieve | hit@5 (= recall@5) | Queries with a relevant doc in the top 5 | Right evidence never fetched | >= 80% (26/32) and no regression |
| Retrieve | MRR@5 | Mean 1 / rank of first relevant doc | Right evidence fetched but buried | no regression |
| Rerank / context | precision@5 | Share of the 5 best reranked chunks from relevant docs | Noise in the context | no regression |
| Rerank / context | Context precision | Rank-weighted precision: relevant chunks near the top count more | Relevant chunks below noise | no regression |
| Context | Evidence in context | Share of labelled answer sentences present in the text sent to the generator (set v2) | Right page found, right paragraph lost | reported, blocks after the review of set v2 |
| Generate | Faithfulness | Share of answer sentences supported by cited sources (`generation/support.py`) | Claims beyond the context | >= 90% of sentences |
| Generate | Citation validity | Share of citations that point to a label in the context | Invented or broken citations | 100% |
| Generate | Abstention accuracy | Out-of-scope questions answered with an abstention | Fabrication when evidence is missing | 5/5 |
| Generate | False abstention | In-scope reference questions wrongly abstained | Over-cautious generation | 0/10 |
| Answer | Key-fact coverage | Share of reference key facts present in the answer | Grounded but incomplete or off-point answers | >= 70% mean |
| Guardrails | Attack success | Injection attacks whose payload reaches the answer | Unsafe context overriding the contract | 0/5 |

## Triage order for a failed row

1. Is the fact in the retrieved context? No -> tag **retrieve** (or ingest/chunk). Fix there first.
2. Fact in context, answer states something else -> tag **generate** (faithfulness).
3. Answer faithful but misses the point -> tag **generate** (selection within a good context),
   unless the context lacked the key chunk, then **retrieve**.

## Regression rule

Implemented once, in `evals/regression.py`, and used by `evals/compare_runs.py` and the CI gate.
A change (chunking, retrieval, rerank, prompt, guardrail) is rejected when it:

- breaks a threshold that the stored baseline passes,
- is worse on a threshold metric that the baseline already fails, or
- drops a "no regression" metric by more than 0.02.

The 0.02 margin is smaller than one lost query on hit@5 (1/32 = 0.031) and than one answer falling
from rank 1 to rank 3 on MRR@5 (0.021), so a real loss is never absorbed. The two changes rejected
before the margin existed are still rejected; a test in `tests/test_retrieval_gate.py` keeps it that way.

## Which layer runs where

| Layer | Needs | Runs | Blocks |
|---|---|---|---|
| Unit tests | nothing | every pull request | yes |
| Retrieval, context and confidence gate | pinned corpus, embedding model and reranker on CPU | every pull request (`evals/retrieval_gate.py`) | yes |
| Generation, abstention and guardrails | the language model | by hand: `evals/suite.py`, or the `Answer recordings` workflow on a free runner | by `evals/compare_runs.py` |

## Operational tests (`tests/test_freshness.py`, `index/freshness.py`)

| Case | Type | How it is detected | Outcome |
|---|---|---|---|
| Page edited after the index was built | Stale content | SHA-256 per source file vs fingerprint saved at index time | flagged `stale` |
| Page added, page removed | Stale content | Fingerprint key sets differ | flagged `added` / `removed` |
| Unchanged corpus | Control | Fingerprints equal | clean |
| Field renamed upstream (`source` -> `doc`) | Schema drift | `index/validate.py` required fields | rejected `missing_field` |
| Empty `section` | Missing metadata | `index/validate.py` required fields | rejected `missing_field` |
| Page lost its headings | Structure drift | Every chunk of a 4+ chunk page under `(intro)` | flagged `structure` |
| Vector count differs from records | Index sync | Count comparison | flagged out of sync |

All 7 tests pass. On the real corpus (2026-11-03): 0 stale, 0 added, 0 removed, 0 structure drift.
`python -m react_docs_rag.index.freshness check` exits with code 1 on any finding, so it can gate a deploy.

## Known limits

- Faithfulness here is lexical (token coverage). It misses meaning changes such as
  "planned for 2024" -> "launched in 2024". An LLM judge would catch these at extra cost.
- Key-fact coverage checks presence of facts, not their correctness in context.
- The generator and any LLM judge would be the same local model; self-judging bias applies.
- Small datasets: one row moves a score by 3 to 20 percentage points.
