# Latency profile (baseline config)

37 requests (32 in-scope + 5 out-of-scope), after one discarded warm-up.

| Stage | p50 ms | p95 ms | Share of p50 total |
|---|---|---|---|
| retrieve | 31 | 162 | 1% |
| rerank | 650 | 722 | 16% |
| generate | 3176 | 7510 | 80% |
| validate | 0 | 2 | 0% |
| overhead | 0 | 1 | 0% |
| total | 3959 | 8262 | 100% |

Stage p50 values do not add up exactly to the total p50: each column is its own percentile.
Out-of-scope requests stopped by the confidence gate skip generation, which pulls generate p50 down.

| Tokens per request | p50 | p95 |
|---|---|---|
| prompt (input) | 1039 | 1853 |
| output | 132 | 352 |
