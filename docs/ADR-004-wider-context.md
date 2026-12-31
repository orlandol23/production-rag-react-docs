# ADR-004: Send eight chunks with their neighbours

Status: proposed (2026-12-31)

## Context

Five chunks of 200 tokens kept the prompt small and often left out the paragraph that answers, even
when the search had found it ([ANSWER_QUALITY_REPORT](ANSWER_QUALITY_REPORT.md)).

## Decision

`CONTEXT_K` goes from 5 to 8, and each chunk is sent with the chunk before and after it when they
belong to the same section. Search and reranking still score single chunks. A chunk that a
better-ranked one already contains is not sent again.

Ranking metrics keep their depth of five (`RANKING_K`), so they stay comparable with every earlier
run. The gate now also reports how often the sentence that answers reaches the context.

## Alternatives

| Option | Why not |
|---|---|
| 10 plain chunks | Fewer tokens, smaller gain in the answers |
| Larger chunks | Past the 256 tokens that the embedding model reads |
| A stronger reranker | 9 to 30 times slower on a CPU, and test did not confirm the gain |

## Consequences

- Key-fact coverage passes its target for the first time, on the reviewed set and on the provisional one.
- The prompt grows from about 1,000 to 3,000 tokens. It fits the 8,192 window: the longest was 3,653.
- Every latency and cost number published before this date describes the old configuration. They have
  to be measured again on the GPU before anyone quotes them for this one.
