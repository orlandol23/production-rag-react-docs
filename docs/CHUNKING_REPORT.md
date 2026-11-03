# Chunking strategies: comparison on the gold set

Corpus: React docs "Learn" section, 47 Markdown pages.
Model: `all-MiniLM-L6-v2` (max 256 tokens, 254 for content), cosine on unit vectors.
Gold set: 22 queries labelled per document. Documents are ranked by their best chunk.

## Strategies

| Strategy | How it splits | Chunks | Avg tokens | Max tokens | Over model limit |
|---|---|---|---|---|---|
| whole_doc | One vector per page (node 1 baseline) | 47 | n/a | truncated at 256 | all long pages |
| fixed | 700-char window, 100-char overlap | 2374 | 204.7 | 305 | 65 |
| recursive | LangChain recursive splitter, 200 tokens, 30 overlap | 2770 | 158.4 | 200 | 0 |
| structure | Split on `##`/`###`, oversized sections sub-split recursively | 2889 | 150.8 | 200 | 0 |

Size choice: 200 tokens leaves headroom under the model's 254-token content limit;
30-token overlap is about 15%. Token counts use the model's own tokenizer.
Character windows are not a safe proxy here: this corpus averages about 3.4 characters
per token because of code and markup, so 65 fixed chunks would be silently truncated.

## Results

| Strategy | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| whole_doc | 13/22 | 19/22 | 0.716 |
| fixed | 11/22 | 19/22 | 0.644 |
| recursive | 11/22 | 20/22 | 0.661 |
| structure | 11/22 | 20/22 | 0.663 |

No chunking strategy beat the whole-document baseline on hit@1 or MRR.
Differences of one or two queries out of 22 are within noise for this sample.

## What changed (structure vs whole_doc)

7 queries improved, 7 degraded. The failure type moved instead of disappearing.

**Improved example: q02 `useEffect cleanup function`** (MISS -> rank 2).
In node 1 this was traced to truncation: "cleanup" first appears at character 4,019
of a 61,954-character page, so the whole-page vector never saw it. With chunking the
cleanup section gets its own vector. All three node 1 misses (q02, q18, q20) moved into the top 5.

**Degraded example: q12 `Two components need to always show the same value`** (rank 1 -> MISS).
A topic-level question. The whole-page vector of `sharing-state-between-components`
is mostly its introduction, which summarizes the topic. After chunking, single chunks
from other state pages match the wording better. q07 degraded the same way, with
`index` (Quick Start, an overview of many topics) taking first place.

## Which queries benefit from which style

| Query style | Better with | Why (hypothesis) |
|---|---|---|
| Detail deep in a long page (q02, q20) | Chunks | The detail gets its own vector instead of being truncated away |
| Broad topic question (q07, q12, q21) | Whole doc | The page opening is a topic summary; small chunks match wording, not topic |
| Exact API name (q13) | Chunks (slightly) | A section focused on the API is less diluted than a whole page |

## Hypotheses, not verified yet

- Long pages and overview pages (`index`, `adding-interactivity`) get more chances to win
  because they contribute many chunks ("lottery ticket" effect).
- Very small chunks (a heading alone) may score high with little content.
- Prefixing each chunk with its page title and section could restore topic context.
- Combining page-level and chunk-level scores could keep the strengths of both.

## Limitations

22 queries, one corpus, one model. Labels are per document, so the evaluation cannot
tell whether the best chunk inside the right document is the one that explains the answer.
