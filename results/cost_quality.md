# Quality-cost experiments

10 reference questions per config, after one warm-up. Quality = key-fact coverage (abstained = 0) and share of questions answered.

| Config | Rerank | Pool N | K | p50 ms | p95 ms | Prompt tokens p50 | Output tokens p50 | Key-fact coverage | Answered |
|---|---|---|---|---|---|---|---|---|---|
| baseline | True | 25 | 5 | 3666 | 6449 | 1044 | 124 | 0.583 | 9/10 |
| no_rerank | False | 25 | 5 | 2193 | 5285 | 990 | 86 | 0.567 | 8/10 |
| lean | True | 10 | 3 | 2746 | 5667 | 674 | 94 | 0.617 | 9/10 |
| wide | True | 50 | 8 | 4792 | 9553 | 1516 | 128 | 0.650 | 10/10 |
