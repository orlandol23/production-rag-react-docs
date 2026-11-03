# Error analysis: embedding baseline

Model: `all-MiniLM-L6-v2` (384 dims, cosine on unit vectors), one vector per document.
Baseline: hit@1 = 13/22, hit@5 = 19/22, MRR@5 = 0.716.

Five cases: the 3 misses plus the 2 weakest hits.
Causes are hypotheses until verified; the "Check" column says how.

## Failure cases

| Query | Expected | Result | What ranked above | Category | Hypothesis | Check |
|---|---|---|---|---|---|---|
| q02 `useEffect cleanup function` | synchronizing-with-effects | MISS | removing-effect-dependencies (0.48), you-might-not-need-an-effect (0.38) | Poor document representation | **Verified:** the source file has 61,954 characters and "cleanup" first appears at character 4,019, past the roughly 1,000 characters that fit in 256 tokens. Only a small fraction of the page is embedded. All Effect pages also share the same vocabulary, so they crowd each other. | Done: offset checked in the source file. |
| q13 `useReducer` | extracting-state-logic-into-a-reducer | rank 2 | scaling-up-with-reducer-and-context (0.21, tie) | Opaque identifier + gold set ambiguity | A one-token API name gives the model little meaning to place. Scores are low across the board (editor-setup appears at 0.13). The page ranked first also teaches `useReducer`, so the gold set may be too strict. | Decide whether the gold set should accept both pages. |
| q16 `Why does my input lose its value when I switch tabs in the UI?` | preserving-and-resetting-state | rank 4 | managing-state (0.27), state-a-components-memory (0.26), sharing-state-between-components (0.25) | Vocabulary mismatch | The user describes a symptom; the page explains a mechanism (state tied to position in the tree). Generic "state" pages win on shared words. | Rerun with a query that uses "position in the tree" and compare the rank. |
| q18 `Is it okay to change a variable outside the component while rendering?` | keeping-components-pure | MISS | referencing-values-with-refs (0.46), state-a-components-memory (0.45) | Vocabulary mismatch | The page uses "pure", "side effect" and "mutation"; the query uses none of them. "Variable that does not cause a render" pulls the refs page instead. | Rerun with "mutating during render" and compare. |
| q20 `When does React actually update the DOM after a state change?` | render-and-commit | MISS | preserving-and-resetting-state (0.65), state-as-a-snapshot (0.64), reacting-to-input-with-state (0.60) | Crowded neighborhood + representation | Scores are high and close together: many pages talk about state changes and the DOM. The expected page's opening is likely narrative, so its vector may not center on "commit to the DOM". | Read the first 256 tokens of the page and see what they cover. |

## Cross-cutting observations

- **Overview pages act as hubs.** `managing-state` and `adding-interactivity` show up for unrelated queries because they summarize many topics in their opening text.
- **Scores are not comparable across queries.** q13's correct answer scores 0.21; q20's wrong answer scores 0.65. Ranking order is the decision signal, not a fixed threshold.
- **Exact API names are weak for dense-only retrieval** (q02, q13), matching the expectation from the embeddings fundamentals node.
- **Surprise:** q10 (deep detail) hit at rank 1 despite truncation. One query is not evidence either way.

## Hypotheses to test in later nodes

| Hypothesis | Cases | Node |
|---|---|---|
| Chunking lets deep sections get their own vector | q02, q20 | Chunking and Segmentation |
| BM25 / hybrid recovers exact API names | q02, q13 | Hybrid Search |
| A reranker separates near-tied candidates | q13, q16, q20 | Reranking |

## Limitations

22 queries is a small sample. These numbers are a baseline for comparing later changes on this corpus, not a general measure of model quality.
