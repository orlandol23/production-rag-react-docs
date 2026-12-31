# Retrieval failure taxonomy

Collected from the whole-document baseline (node 1), the chunking comparison (node 2)
and the dense retriever CLI (node 3). Corpus: React docs "Learn", 47 pages.

Evidence status: **verified** = cause confirmed by a direct check;
**observed** = the failure happened, cause is a hypothesis; **guarded** = not observed,
prevented by a check in the pipeline.

## Labeled examples

| # | Example | Category | What was seen | Status |
|---|---|---|---|---|
| 1 | q02 `useEffect cleanup function` (whole_doc) | Granularity: too coarse | MISS. "cleanup" first appears at char 4,019 of a 61,954-char page; the page vector covers only the first 256 tokens | verified |
| 2 | q20 `When does React actually update the DOM after a state change?` (whole_doc) | Granularity: too coarse | MISS with high, close scores (0.57 to 0.65); moved to rank 2 after chunking | observed |
| 3 | q12 `Two components need to always show the same value` (structure) | Granularity: too fine | Rank 1 with whole_doc, MISS with chunks; single chunks from other state pages match the wording | observed |
| 4 | q07 `Show a button only if the user is logged in` (structure) | Granularity: too fine + overview page | Rank 2 with whole_doc, MISS with chunks; `index` (Quick Start) ranked first | observed |
| 5 | q16 `Why does my input lose its value when I switch tabs in the UI?` | Vocabulary mismatch | Rank 4 (whole_doc), 3 (structure); query describes a symptom, page explains a mechanism | observed |
| 6 | q18 `Is it okay to change a variable outside the component while rendering?` | Crowded neighborhood | MISS (whole_doc), rank 3 (structure). Vocabulary hypothesis tested and **not supported**: rewording to "mutate a variable during render" still kept `keeping-components-pure` out of the top 5, with a flat top 5 (spread 0.061). "variable" and "render" pull every state and ref page | observed (first hypothesis refuted) |
| 7 | q13 `useReducer` (whole_doc) | Opaque identifier | Rank 2 with correct-doc score 0.21, near unrelated pages at 0.13 | observed |
| 8 | `how do I clean up an effect?` (CLI) | Query ambiguity | Top 1 was "How to remove unnecessary Effects"; "clean up" read as "remove"; the cleanup section was not in the top 5 | observed |
| 9 | `escape-hatches` in the same CLI result | Redundant overview content | Overview page took 2 of 5 slots, repeating content from the pages it summarizes | observed |
| 10 | `--source page-that-does-not-exist` (CLI) | Empty retrieval | Filter matched no chunks; reported as `EMPTY RETRIEVAL`, exit code 2 | verified |
| 11 | 65 `fixed` chunks over 254 tokens | Metadata / schema | Would have been silently truncated at embedding; rejected by `index/validate.py` | verified |
| 12 | 3 `recursive` and 5 `structure` chunks under 8 tokens | Metadata / schema | Likely heading-only chunks; flagged, not rejected | verified |
| 13 | Index rebuilt with a different chunk count | Stale content | Not observed. `retrieval/dense.py` refuses to run when vectors and chunk records differ in count | guarded |

## Categories and remediation

| Category | Examples | Signal to look for | Proposed remediation |
|---|---|---|---|
| Granularity: too coarse | 1, 2 | Right page exists but the fact sits past the model's input limit | Chunk by section within the model's token limit (done in node 2) |
| Granularity: too fine | 3, 4 | Topic questions lose to chunks that match wording only | Prefix chunks with page title and section; combine page-level and chunk-level scores |
| Vocabulary mismatch | 5 | User wording (symptom) differs from page wording (mechanism) | Query rewriting or expansion; reranking over a larger k |
| Crowded neighborhood | 6 | Many pages share the query's key terms; flat, close scores | Retrieve a larger k and rerank; add page-level topic context to chunks |
| Opaque identifier | 7 | Exact API names score low and close to unrelated pages | Hybrid search: add BM25 for exact tokens |
| Query ambiguity | 8 | Top results answer a different reading of the question | Clarifying question or query rewriting before retrieval |
| Redundant overview content | 4, 9 | Summary pages occupy several top-k slots | Deduplicate by source; down-weight or tag overview pages in metadata |
| Empty retrieval | 10 | Zero candidates | Fail explicitly; check index, namespace and filters before tuning k |
| Metadata / schema | 11, 12 | Records missing fields or over the token limit | Validate before embedding; block rejects, review flags |
| Stale content | 13 | Vector count differs from records, old ids survive a re-chunk | Delete by source before re-upsert; refuse to serve an out-of-sync index |

## Notes

- Causes marked "observed" are hypotheses until checked. Each has a test listed in
  `ERROR_ANALYSIS.md` (node 1) or can be checked by rewording the query in `retrieval/dense.py`.
- One example can show more than one category (4 is both too fine and an overview page).
