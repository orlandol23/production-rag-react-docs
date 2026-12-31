# ADR-002: Retrieval gate on every pull request

Status: proposed (2026-12-31)

## Context

The evaluation suite could only run on one desktop: it needs the corpus, the index, a GPU-sized
language model and a person to start it. CI ran unit tests, so a change that made search worse
would have merged green. The README also asked readers to trust numbers they could not repeat,
because the corpus was "the React docs", with no commit.

## Decisions

### 1. Pin the corpus

`evals/corpus.lock.json` names the react.dev commit. It was recovered, not chosen: the evaluation
runs of November 2026 stored a corpus hash (`7cd007571d38`), and this commit is the one whose pages
produce that hash. The gate refuses to compare runs from another corpus (exit code 2). Updating the
docs means moving the lock, reviewing the labels and storing a new baseline in the same pull request.

### 2. Gate retrieval, not generation

Embeddings, BM25 and the cross-encoder run on a free CPU runner in minutes and return the same
numbers for the same code. Generation is slower and varies between runs, so it stays outside the
blocking check.

### 3. Compare with a stored baseline, query by query

`evals/baselines/retrieval.json` holds the metrics and the rank of every labelled query. The report
lists the queries that moved, because an average of 32 queries can hide one gained and one lost.
Accepting a worse number is possible, but only by editing the baseline in the diff, where a reviewer
sees it.

### 4. Prove that the gate can fail

Every run also measures three known-bad variants: no BM25, no reranker, and an index whose vectors
are shifted by one chunk. If the rule accepts any of them, the job fails (exit code 3). A check that
has never been red proves nothing.

## First run

The baseline file was written from the numbers published in November, not from a CI run. The first
run on a GitHub runner (2026-12-31, CPU, current library versions) returned the same metrics and the
same rank for all 32 queries. The published retrieval numbers are reproducible on another machine.

The canaries also showed a blind spot. Shifting every vector by one chunk leaves the page ranking
untouched, because the neighbouring chunk usually belongs to the same page. Only the chunk-level
metrics (precision@5, 0.53 to 0.41) and the confidence gate catch it.

## Consequences

- A pull request that worsens search is blocked without a GPU and without a model provider.
- The labels are 32 queries. The gate catches regressions on them, not on questions nobody wrote.
- `no_reranker` and `no_bm25` are only bad variants for the current models. If a better embedding
  model makes one of them harmless, replace that canary in the same pull request.
- Evaluation dependencies are pinned in `requirements-eval.txt`. Upgrading them is a change like any
  other: the gate shows its effect.
