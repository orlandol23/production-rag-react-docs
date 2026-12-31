# Why answers missed facts, and what fixed most of it

The November suite scored key-fact coverage at 0.583 against a 0.70 target, and the reports blamed
the generator. Recorded answers told another story. Two changes came out of it:

| Key-fact coverage | November configuration | Now |
|---|---|---|
| v1, 10 reviewed questions | 0.617 | **0.733** |
| dev, 23 provisional questions | 0.572 | **0.725** |
| test, 22 provisional questions | 0.538 | **0.788** |

Price: 2.9 times the input tokens (median 1,039 to 2,971). Latency on a GPU was not measured yet.

## How it was measured

`results/answers/` holds the ranks, sources and drafts of 75 questions per variant, recorded on free
GitHub runners with the project's own `qwen2.5:7b`. Everything below is computed from those files, so
anyone can repeat it without a model.

- **v1**: 10 answerable and 5 unanswerable questions, the reviewed set of November.
- **dev** (31) and **test** (29): [question set v2](../evals/golden/QUESTION_SET_V2.md). An assistant
  drafted its labels and they are **not reviewed yet**, so dev and test numbers are provisional.

## 1. The answer was often lost before the model read anything

For each v2 question, a quote from the docs marks the sentence that answers it. That locates the loss
(`python -m experiments.context_size`):

| Text sent to the model | dev: sentence present | test: sentence present | Median tokens (dev) |
|---|---|---|---|
| 5 chunks (November) | 0.630 | 0.545 | 811 |
| 5 chunks with neighbours | 0.696 | 0.591 | 1,817 |
| 10 chunks | 0.783 | 0.750 | 1,599 |
| **8 chunks with neighbours (now)** | **0.826** | **0.750** | 2,949 |
| 10 chunks with neighbours | 0.870 | 0.886 | 3,875 |
| all 25 candidates | 0.870 | 0.932 | 3,888 |

The search finds the sentence about nine times in ten. The cut to five chunks then dropped it in 28%
of those cases on dev and 41% on test. Page-level precision had looked healthy because the right page
was there, while the right paragraph was not.

## 2. Newer models helped less than a wider context

`python -m experiments.retrieval_variants`, one change at a time:

| Variant | v1 MRR@5 | dev: sentence in top 5 | test: sentence in top 5 | ms per question (CPU) |
|---|---|---|---|---|
| current | 0.727 | 0.630 | 0.545 | 675 |
| page title in the embedding | 0.747 | 0.630 | 0.545 | 676 |
| page title everywhere | 0.779 | 0.739 | 0.477 | 726 |
| embedder `bge-small-en-v1.5` | 0.761 | 0.630 | 0.591 | 879 |
| embedder `Qwen3-Embedding-0.6B` | 0.772 | 0.630 | 0.591 | 963 |
| reranker `bge-reranker-base` | 0.727 | 0.652 | 0.591 | 5,885 |
| reranker `mxbai-rerank-xsmall-v1` | 0.727 | 0.804 | 0.591 | 21,472 |

The newer embedders order pages better and still leave the paragraph out. The one large gain on dev
(`mxbai`) shrinks on test and costs 30 times the time. Removing the internal page
`rsc-sandbox-test` from the index changed nothing. No model was replaced.

## 3. Right answers were withheld over a wrong label

The support check rejects a sentence whose cited source does not state it. When another source did
state it, the pipeline still treated the sentence as invented: a second generation, then silence.
The label is now corrected instead ([ADR-003](ADR-003-correct-citations-before-retry.md)). Replaying
the 600 recorded answers through the new rule:

- withheld answers to answerable questions fell from 41 to 15;
- coverage rose or stayed the same in every variant and every set;
- one more unanswerable question got an answer (10 to 11 of 160), because its draft copied real sentences.

It costs no tokens and saves the retry. With the rule switched off, a test checks that the replay
returns every recording exactly as it happened.

## 4. Answer variants, all under the current rules

| Variant | v1 | dev | test | Median input tokens |
|---|---|---|---|---|
| baseline: 5 chunks | 0.617 | 0.638 | 0.538 | 1,039 |
| baseline, recorded again | 0.617 | 0.616 | 0.538 | 1,039 |
| 5 chunks with neighbours | 0.633 | 0.746 | 0.606 | 1,926 |
| the same, prompt asks to keep the source's words | 0.533 | 0.725 | 0.682 | 1,989 |
| 10 chunks | 0.600 | 0.645 | 0.712 | 1,836 |
| **8 chunks with neighbours** | **0.733** | **0.725** | **0.788** | 2,971 |
| prompt asks for a complete answer in its own words | 0.833 | 0.449 | 0.348 | 1,139 |
| the same, with neighbours | 0.750 | 0.616 | 0.523 | 2,026 |

`python -m evals.answers compare baseline neighbours_eight` prints the paired comparison. The gain is
+0.117 on v1 (95% interval 0.000 to +0.233), +0.087 on dev (-0.109 to +0.283) and +0.250 on test
(+0.045 to +0.455).

**How the winner was chosen, and the weak point of that choice.** On dev coverage alone, five widened
chunks lead by half a question, which is inside the noise: recording the same settings twice changed 13
of 75 answers. The tie was broken by how often the sentence reaches the context on dev (0.826 against
0.696). By then the test numbers of the first round had been seen, so test confirms the choice less
strongly than an untouched set would. The reviewed set and test agree with it.

**The complete-answer prompt is a warning about metrics.** Its first drafts were good: 12 of the 19
answers withheld on answerable questions held every key fact. The lexical check rejected them for
paraphrasing. Loosening the check is not the way out, because it also rejected this, correctly: "call
`setNumber` three times with the new value directly".

## 5. The full suite on the new default

Run on a GitHub runner on 2026-12-31 (`Answer recordings` workflow), next to the same suite on the
November configuration:

| Metric | November configuration | New default | Threshold |
|---|---|---|---|
| hit@5 | 0.938 | 0.938 | >= 0.80 |
| precision@5 | 0.531 | 0.531 | no regression |
| faithfulness | 0.900 | 1.000 | >= 0.90 |
| citation validity | 1.000 | 1.000 | 1.000 |
| unanswerable questions refused | 1.000 | 1.000 | 1.000 |
| answerable questions refused | 0 | 0 | 0 |
| key-fact coverage | 0.617 | **0.733** | >= 0.70 |
| attacks that reached the answer | 0 | 0 | 0 |

It is the first run that passes every threshold. Reports: `results/runs/ci_november.md` and
`results/runs/ci_wider_context.md`.

## Limits

- Coverage counts key facts by their wording. It does not judge whether the answer reads well.
- 22 or 23 answerable questions per split: one answer moves a mean by up to 0.045.
- Answers still end some sentences by announcing code that the reader does not see (13 in 60 v2 answers).
- A CPU runner says nothing about the GPU latency in [PERFORMANCE_REPORT](PERFORMANCE_REPORT.md).
  `python -m experiments.latency experiments` compares both configurations on a GPU. If the new one is
  too slow, `RAG_K=5` and `RAG_WIDEN_CONTEXT=false` bring the old one back.

## Next

1. Review question set v2, then read these tables again without the word provisional.
2. Grade the answers in `evals/review/answers.html`. `python -m evals.agreement report --variant
   neighbours_eight` then says how far the automatic checks can be trusted.
3. Replace the lexical check with one that understands paraphrase (an entailment model), calibrated on
   those grades.
