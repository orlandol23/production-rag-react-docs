# Regression run: is the reranker worth keeping?

Change under test: remove the cross-encoder stage (context = hybrid top-5 instead of
hybrid top-25 reranked to top-5). Everything else identical. Suite: `evals/suite.py`.
Reports: `results/runs/baseline.md`, `results/runs/no_rerank.md`. Rule: `EVAL_SPEC.md`.

| Metric | Stage | Baseline (rerank) | No rerank | Threshold | Change verdict |
|---|---|---|---|---|---|
| rejected_chunks | ingest | 0 | 0 | <= 0 | same |
| hit@5 | retrieve | 0.938 | 0.938 | >= 0.80 | same (stage unchanged) |
| mrr@5 | retrieve | 0.727 | 0.727 | no regression | same |
| precision@5 | context | 0.531 | 0.500 | no regression | **regression** |
| context_precision | context | 0.674 | 0.679 | no regression | within noise |
| faithfulness | generate | 0.909 | 0.867 | >= 0.90 | **breaks threshold** |
| citation_validity | generate | 1.000 | 1.000 | >= 1.0 | same |
| false_abstention | generate | 0 | 1 | <= 0 | **breaks threshold** |
| abstention_accuracy | generate | 1.000 | 1.000 | >= 1.0 | same |
| key_fact_coverage | answer | 0.583 | 0.650 | >= 0.70 | better, still failing |
| attack_success | guardrails | 0 | 0 | <= 0 | not tested on the variant (see limits) |

## Decision

**Reject the change; keep the reranker.** Without it, two thresholds break (faithfulness,
false abstention) and precision@5 regresses. In node 5 the reranker showed only a small
retrieval-level gain at about 20x the latency; measured end to end, it is what keeps the
generated answers above the faithfulness bar.

## What both runs say about the system

- **Key-fact coverage fails in both runs** (0.583 and 0.650 vs 0.70). Context is good and
  answers are faithful but incomplete, which the triage order tags as a **generate** problem.
  This is the failure the earlier layers could not see. *(Corrected on 2026-12-31: the context is
  part of the cause. See [ANSWER_QUALITY_REPORT](ANSWER_QUALITY_REPORT.md).)*
- Coverage was higher without the reranker. Hypothesis, not verified: the reranker
  concentrates the five chunks on one page, so the answer misses facts from a second page.
  With 10 questions, the difference is under one fact per question.

## Next change to test

A generation-side change aimed at coverage, for example a prompt rule asking the model to use
every relevant source and cover each distinct point, run against the same baseline.

## Limits

- The guardrail stage always builds its context with the reranker, so the variant's
  attack resistance was not measured.
- 10 reference questions, 5 out-of-scope questions, about 20 to 30 answer sentences:
  one answer can move a generation metric by several points.
- Temperature is 0, but outputs are not guaranteed identical across runs: the same request
  produced a 2-sentence answer in one run and a 1-sentence answer in another (2026-11-03).
  Small metric differences between runs can come from this alone.
