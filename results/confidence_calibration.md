# Confidence calibration (reranker top logit)

- In-scope (32): min -2.21 | median 6.00 | max 8.09
- Out-of-scope (5): min -10.64 | median -2.86 | max 1.29
- Best threshold: 0.56 -> 1 false abstentions, 1 missed refusals

## Lowest in-scope and all out-of-scope scores

| Query | Scope | Top logit |
|---|---|---|
| q07 Show a button only if the user is logged in | in | -2.21 |
| q11 Should I compute derived data inside an effect? | in | 0.56 |
| q16 Why does my input lose its value when I switch tabs in the UI? | in | 1.76 |
| q05 How to avoid prop drilling? | in | 1.80 |
| q06 key prop when rendering an array | in | 3.04 |
| q09 Add an item to a list in state without mutating it | in | 3.04 |
| oos2 How do I define a Kubernetes Deployment with three replicas? | out | -10.64 |
| oos5 What does the Rust borrow checker prevent? | out | -10.15 |
| oos3 How do I filter records with the Django ORM? | out | -2.86 |
| oos4 How do computed properties work in Vue? | out | -1.61 |
| oos1 How do I write a GraphQL resolver in Apollo Server? | out | 1.29 |

## Threshold sweep

| Threshold | False abstentions | Missed refusals |
|---|---|---|
| -10.64 | 0 | 5 |
| -10.15 | 0 | 3 |
| -2.86 | 0 | 3 |
| -2.21 | 1 | 2 |
| -1.61 | 1 | 2 |
| 0.56 | 1 | 1 |
| 1.29 | 2 | 1 |
| 1.76 | 3 | 0 |
| 1.80 | 3 | 0 |
| 3.04 | 4 | 0 |
| 3.47 | 7 | 0 |
| 3.96 | 7 | 0 |
| 3.97 | 9 | 0 |
| 4.80 | 10 | 0 |
| 5.04 | 11 | 0 |
| 5.73 | 12 | 0 |
| 5.76 | 12 | 0 |
| 5.83 | 13 | 0 |
| 5.86 | 14 | 0 |
| 5.96 | 15 | 0 |
| 6.04 | 16 | 0 |
| 6.09 | 17 | 0 |
| 6.32 | 18 | 0 |
| 6.45 | 20 | 0 |
| 6.48 | 20 | 0 |
| 6.49 | 21 | 0 |
| 6.51 | 22 | 0 |
| 6.71 | 23 | 0 |
| 6.93 | 24 | 0 |
| 7.08 | 26 | 0 |
| 7.46 | 27 | 0 |
| 7.74 | 28 | 0 |
| 7.77 | 28 | 0 |
| 7.83 | 30 | 0 |
| 8.02 | 31 | 0 |
| 8.09 | 32 | 0 |
