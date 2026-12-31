# Hybrid search: dense + BM25

Corpus: React docs "Learn", 47 pages, structure-aware chunks (200 tokens, 30 overlap).
Gold set: 32 queries (22 original + 10 identifier queries), labelled per document.
Documents are ranked by their best chunk in every mode.

## Lexical retrieval

BM25 (`rank_bm25.BM25Okapi`) over the same chunk text the dense index embeds.
The tokenizer keeps identifiers whole and also splits them:
`useEffect` -> `useeffect`, `use`, `effect`; `e.stopPropagation()` -> `e`, `stoppropagation`, `stop`, `propagation`.
A query with no matching term returns all-zero scores and is reported as no match.

## Fusion methods

| Method | Formula | Tuning |
|---|---|---|
| RRF | sum over modes of 1 / (60 + rank); a chunk with no lexical match gets no lexical vote | None |
| Weighted | alpha * minmax(dense) + (1 - alpha) * minmax(bm25), per query | alpha swept 0.0 to 1.0 |

Raw scores are never added directly: cosine is bounded, BM25 is not, so BM25 would dominate by scale.

## Results

| Mode | hit@1 | hit@5 | MRR@5 |
|---|---|---|---|
| dense | 16/32 | 29/32 | 0.669 |
| bm25 | 17/32 | 28/32 | 0.660 |
| **rrf** | **18/32** | **30/32** | **0.727** |
| weighted, alpha 0.8 | 19/32 | 31/32 | 0.754 |

- Dense and BM25 tie overall but win on different queries (BM25 better on 9, dense on 8),
  which is the condition for fusion to help.
- RRF improves on dense without tuning and passes the no-regression rule (hit@5 did not drop).
- alpha 0.8 was chosen on the same 32 queries it is scored on. It is an in-sample,
  optimistic number; the gap to RRF is about one query. Confirming it needs held-out queries.

## RRF vs dense: examples

**Improved, identifier queries**

| Query | Dense | RRF |
|---|---|---|
| q23 `flushSync` | 3 | 1 |
| q24 `useImperativeHandle` | 2 | 1 |
| q28 `useImmer` | 2 | 1 |
| q02 `useEffect cleanup function` | 2 | 1 |
| q32 `className` | MISS | 4 |

**Improved, paraphrases that share page vocabulary**

| Query | Dense | RRF |
|---|---|---|
| q11 `Should I compute derived data inside an effect?` | 4 | 1 |
| q18 `Is it okay to change a variable outside the component while rendering?` | 3 | 1 |
| q09 `Add an item to a list in state without mutating it` | 3 | 1 |

**Degraded**

| Query | Dense | RRF | Likely reason |
|---|---|---|---|
| q03 `Why does my counter only go up by one when I call setCount three times?` | 2 | MISS | BM25 misses entirely (page says "queue", "batching"); equal weighting drags the dense hit down |
| q01 `How do I make a component remember a value between renders?` | 1 | 4 | Same pattern: weak lexical signal on a pure paraphrase |
| q06, q25, q27, q29 (identifiers) | 1 | 2 | BM25 puts another page that also uses the term first; the gold set may be missing that page |

12 queries improved, 7 degraded.

## Query classes and the mode that serves them

All 32 queries labelled by dominant retrieval need (`evals/golden/query_taxonomy.json`), then each mode
scored per class (`experiments/query_modes.py`, full table in `results/query_mode_taxonomy.md`). MRR@5:

| Class | n | dense | bm25 | rrf | weighted 0.8 | Best mode |
|---|---|---|---|---|---|---|
| identifier | 11 | 0.712 | **0.803** | 0.795 | 0.795 | BM25, RRF close |
| identifier_in_context | 3 | **0.833** | 0.611 | 0.667 | **0.833** | dense (small n) |
| shared_vocabulary | 12 | 0.743 | 0.785 | **0.917** | 0.903 | RRF |
| user_wording | 5 | **0.367** | 0.107 | 0.200 | 0.307 | dense, all weak |
| broad_topic | 1 | 0.333 | 0.500 | 0.500 | 0.500 | too few to judge |

- **Identifiers** need exact tokens: BM25 leads, hybrid keeps most of that gain.
- **Shared vocabulary** gains most from fusion: both signals point the same way, so RRF reinforces them.
- **User wording** is where hybrid is not the fix: BM25 has nothing to match and drags fusion down.
  Dense is best but weak; the next levers are query rewriting and reranking.
- Classes with one to three queries are indicative only.

Design choice: one hybrid retriever weighted toward dense covers identifiers and shared vocabulary
without losing much on user wording. Routing by query class is possible but needs a classifier
and more labelled queries than 32.

## Takeaways

- Fusion helps most when the two signals fail on different queries.
- Plain RRF weights both signals equally, so a confidently wrong signal hurts pure paraphrases.
  Weighting toward dense (alpha 0.8 here) reduces that, at the cost of needing tuning data.
- Identifier queries that appear on several pages expose gold-set labelling gaps.

## Limitations

32 queries, one corpus, one embedding model. Query types other than paraphrase and
exact_term have one query each. The tuned alpha is not validated on held-out queries.
