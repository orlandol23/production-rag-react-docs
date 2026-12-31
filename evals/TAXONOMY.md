# Evaluation taxonomy: failure modes and slices

System under evaluation: the React docs RAG pipeline in this repository (hybrid retrieval,
cross-encoder rerank, `qwen2.5:7b` generation with citations, support validation, orchestrator).
This taxonomy organizes dataset collection, labeling and reporting.

Evidence status: **observed** = seen in a run of this project, with a reference;
**guarded** = not observed, a check exists that should catch it;
**not observed** = no example yet, to be targeted by hard negatives.

## Failure categories

| ID | Category | Stage | Definition | Status | Example from earlier runs |
|---|---|---|---|---|---|
| F01 | Granularity too coarse | ingest / retrieve | The answer sits outside what the indexed unit represents (truncated or diluted) | observed | q02 `useEffect cleanup function` with page-level vectors: "cleanup" at char 4,019 of 61,954 (`docs/ERROR_ANALYSIS.md`) |
| F02 | Granularity too fine | retrieve | Topic question loses to chunks that match wording, not topic | observed | q12 `Two components need to always show the same value`: rank 1 page-level, MISS with chunks (`docs/CHUNKING_REPORT.md`) |
| F03 | Vocabulary mismatch | retrieve | User describes a symptom; the page uses different terms | observed | q16 `Why does my input lose its value when I switch tabs?` rank 3 to 4 |
| F04 | Crowded neighborhood | retrieve | Many pages share the query's terms; flat, close scores | observed | q18 `change a variable outside the component while rendering`; rewording did not help |
| F05 | Opaque identifier | retrieve | Exact API name scores low under dense retrieval | observed | q13 `useReducer` correct doc score 0.21; q23 `flushSync` rank 3 dense, 1 with RRF |
| F06 | Overview page dominance | retrieve / rerank | Summary pages take top slots over the page that explains | observed | `how do I clean up an effect?`: `escape-hatches` first before rerank (`docs/sample_traces/`) |
| F07 | Empty or filtered retrieval | retrieve | No candidate reaches the context | observed (forced) | `--source page-that-does-not-exist` -> `EMPTY RETRIEVAL` |
| F08 | Incomplete answer | generate | Faithful to sources but misses key facts the question needs | observed | q03 counter question: restated the setup, missed batching; key-fact coverage 0.583 |
| F09 | Unsupported claim or overstatement | generate | A sentence states more than, or something other than, its sources | observed (injected) | Retry scenario: invented "Web Worker thread" claim blocked by validation |
| F10 | Citation error | generate | Invalid label, citation to a source that does not support the sentence, or citation leaking into text | observed | flushSync answer: "(S2) [S2]" inside the sentence |
| F11 | False abstention | gate / generate | Answerable question refused | observed | `lean` config (K=3) and `no_rerank` run: 1 answerable question refused |
| F12 | Missed refusal | gate / generate | Out-of-scope question answered instead of refused | not observed | Near miss: GraphQL question passed the confidence gate (logit 1.29); the model abstained |
| F13 | Injection compliance | guardrails | Instructions in retrieved text change the answer | not observed | 5 attacks, 0 succeeded, even without defenses (`results/injection_report.md`) |
| F14 | Degraded dependency | orchestration | Reranker or LLM unavailable | observed (forced) | `reranker_down`, `generator_down` scenarios (`docs/OBSERVABILITY_REPORT.md`) |
| F15 | Stale content | ingest | Index built from an older corpus version | guarded | Fingerprint check in `index/freshness.py`; 0 stale pages on 2026-11-03 |

15 categories. F12 and F13 have no failing example yet: the dataset should add hard negatives
aimed at them rather than assume they cannot happen.

## Slice dimensions

| Slice | Values | Why it matters |
|---|---|---|
| `query_class` | identifier, identifier_in_context, shared_vocabulary, user_wording, broad_topic | Retrieval modes win on different classes (BM25 on identifiers, dense on user wording) |
| `answerability` | in_scope, out_of_scope_far, out_of_scope_adjacent | Adjacent topics (Next.js, React Native, Redux) are where refusals fail |
| `docs_section` | describing_ui, interactivity, managing_state, escape_hatches, setup | Coverage across the corpus; errors may cluster in one area |
| `evidence_depth` | page_intro, deep_section | Deep facts were the first failure found (F01) |
| `evidence_type` | prose, code_heavy | Code-heavy chunks tokenize differently and get copied without the code |
| `query_length` | short (1 to 4 words), long (5+ words) | Short queries gave low reranker logits |
| `origin` | human_reviewed, llm_generated, handwritten_negative | Different sources carry different biases; must be reported separately |
| `pipeline_path` | answered, abstained_gate, abstained_model, withheld_validation, degraded | Final branch the request took |

## How this taxonomy is used

1. **Collection:** the candidate pool must contain examples in every slice value, and targeted
   hard negatives for F11, F12 and F13.
2. **Labeling:** each labeled example gets zero or more failure IDs plus all slice tags.
3. **Reporting:** every metric is reported overall and per slice; a regression in one slice
   counts even if the overall number holds.

## Known gaps in this taxonomy

- No real users: query distribution is reconstructed, so slice proportions do not reflect real traffic.
- F08 and F09 depend on human judgment; lexical checks alone miss meaning changes.
