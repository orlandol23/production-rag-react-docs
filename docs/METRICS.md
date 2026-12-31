# Retrieval metrics and move-forward criteria

Baseline: dense retrieval, `all-MiniLM-L6-v2`, structure-aware chunks (200 tokens, 30 overlap),
documents ranked by their best chunk. Gold set: 22 queries labelled per document.

## Metric definitions

| Metric | Definition | Why it is tracked |
|---|---|---|
| hit@5 (recall@5) | Share of queries with a relevant document in the top 5. Equals recall@5 when a query has one relevant document | Can the generator receive the right source at all |
| hit@1 | Share of queries with a relevant document at rank 1 | Is the best source first |
| MRR@5 | Mean of 1/rank of the first relevant document, 0 if absent from the top 5 | Rewards finding it early, not only finding it |

## Current scores

| Strategy | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| whole_doc | 13/22 | 19/22 | 0.716 |
| structure (baseline) | 11/22 | 20/22 | 0.663 |

## Move-forward criteria

1. **Threshold to advance:** hit@5 >= 18/22 (about 80%). Current baseline: 20/22, passes.
2. **No regression:** a later change (hybrid search, reranking, new model) is accepted only if
   hit@5 does not drop below the baseline on the same gold set.
3. **Reproducibility:** every reported score comes from a script run on the committed gold set
   and index manifest (model, dimensions, metric).

Rationale: with 22 queries, one query moves a score by about 4.5 percentage points, so
targets above 90% sit inside the noise. hit@1 and MRR are tracked and reported but are not
gates yet: the structure baseline trails whole_doc on both, which later nodes should address.

## Acceptable failure categories at this stage

| Category | Accepted now? | Reason |
|---|---|---|
| Broad topic queries ranking a summary page first | Yes | Known trade-off of chunking; target of reranking |
| Exact API names ranked below rank 1 | Yes | Known dense-only gap; target of hybrid search |
| Empty retrieval caused by a filter | Yes | Reported explicitly, never silent |
| Missing or invalid chunk metadata | No | Blocked by `index/validate.py` before embedding |
| Index out of sync with chunk records | No | `retrieval/dense.py` refuses to run |
