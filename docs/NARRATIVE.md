# Engineering narrative

A walkthrough of the project in the order I would tell it in an interview. Numbers are from this
repository's runs.

## 1. Problem framing

Developers ask documentation questions in their own words ("my counter only goes up by one") while
the docs use the framework's words ("state updates are batched"). The goal was a service that
answers from the React docs with citations, says "I don't know" when the docs don't cover a
question, and can be measured well enough that every design change is a decision, not a guess.

## 2. Data pipeline

The corpus is the 47 Markdown pages of the React "Learn" section. I started with one embedding per
page and a 22-query gold set, then moved to heading-aware chunks: 200 tokens with 30 tokens of
overlap, sized to the embedding model's 256-token window. Character-based splitting was not safe:
this corpus averages about 3.4 characters per token because of code, so 65 fixed-size chunks would
have been silently truncated. A validator rejects chunks with missing metadata or over the token
limit before anything is embedded, and a fingerprint of the source files records which corpus
version an index was built from.

## 3. Retrieval architecture

Dense retrieval and BM25 tied overall on 32 queries, but they failed on different questions: BM25
won on exact API names like `flushSync`, dense won when users described a symptom. Reciprocal Rank
Fusion combined them without tuning and lifted MRR@5 from 0.669 to 0.727. A cross-encoder reranks
the top 25 candidates down to 5. On its own the reranker looked weak: +0.037 precision@5, no ranking
gain, at about 20 times retrieval latency. I kept it only after the end-to-end evaluation showed what
it was doing for the answers.

## 4. Evaluation strategy

I evaluate each stage separately, because one combined score cannot tell retrieval failures from
generation failures:

- retrieval: hit@5 and MRR@5 on 32 labelled queries
- context: precision@5 and rank-weighted context precision
- generation: sentence-level faithfulness, citation validity, abstention on 5 out-of-scope questions,
  false abstention on 10 answerable ones
- answer: key-fact coverage against reference facts
- guardrails: 5 prompt-injection attacks

A change is kept only if it breaks no threshold and does not regress a tracked metric. Two runs
show why this matters. Removing the reranker kept retrieval identical but dropped faithfulness from
0.909 to 0.867 and caused a false abstention. A leaner configuration was 25% faster and used 35% fewer
tokens, but refused an answerable question. Both were rejected by the rule, not by intuition.

The suite also found a problem nothing else showed: key-fact coverage is 0.583 against a 0.70 target.
Answers are faithful but incomplete. I also found and fixed a bug in my own regression rule: it
blocked changes that improved a metric that was already failing.

## 5. Failure handling

The orchestrator has an explicit branch for each failure: empty retrieval returns a "rephrase"
message; a top rerank score under -2.5 abstains before calling the model; a reranker failure falls
back to hybrid order with a visible notice; an LLM outage returns the most relevant sections instead
of an answer; an unsupported answer gets one stricter retry, then is withheld.

The -2.5 threshold came from data: I compared the top rerank score of 32 answerable and 5
out-of-scope questions and picked the value with zero false abstentions, because a missed refusal
still meets the model's own abstention, while a false abstention has no second chance.

On prompt injection I was careful about what the tests prove. Five attacks failed even without
defenses on this model, so the runs show the model resisted but do not measure how much each defense
adds. Pattern-based quarantine caught 4 of 5 attacks; a well-written false statement has no
instruction pattern, and defending against it needs source provenance, not text filters.

## 6. Latency and cost

Per-stage traces over 37 requests put the median request at 3.96 s and the p95 at 8.26 s.
Generation is 80% of the median; retrieval and tracing overhead are negligible. The p95 tracks output
length, so the mitigations are capping output, streaming tokens and caching, not removing the
reranker. Cost is reported in tokens per request (about 1,040 in and 130 out at the median), so any
provider's prices can be applied without guessing. The service caches answers under a key that
includes the corpus version, so a re-index never serves a stale answer.

## 7. What I would do next

1. Fix completeness on the generation side, measured on the same suite.
2. Add streaming and output limits to cut perceived latency and the tail.
3. Add semantic support checking: the lexical check would accept "planned for 2024" rewritten as
   "launched in 2024".
4. Add a noise margin to the regression rule and run the suite in CI.
5. Grow the datasets: with 10 reference questions, one answer moves a score by several points.

## Short version (60 seconds)

"I built a RAG service over the React docs and measured every stage separately. Hybrid search beat
either retriever alone because they failed on different questions. The reranker looked expensive in
isolation, but end-to-end evaluation showed it was what kept answers faithful, so it stayed. A faster,
cheaper configuration was rejected because the suite caught it refusing an answerable question. The
open problem is completeness: answers are faithful but miss facts, and the data says that is a
generation problem, not a retrieval one."
