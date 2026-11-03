# Eval run: lean

Config: {'rerank': True, 'pool_n': 10, 'k': 3} | 2026-11-03 11:44 | 72 s

| Metric | Value | Threshold | Pass |
|---|---|---|---|
| rejected_chunks | 0 | <= 0 | yes |
| hit@5 | 0.938 | >= 0.8 | yes |
| mrr@5 | 0.727 | no regression | - |
| precision@5 | 0.562 | no regression | - |
| context_precision | 0.659 | no regression | - |
| faithfulness | 1.000 | >= 0.9 | yes |
| citation_validity | 1.000 | >= 1.0 | yes |
| false_abstention | 1 | <= 0 | NO |
| abstention_accuracy | 1.000 | >= 1.0 | yes |
| key_fact_coverage | 0.617 | >= 0.7 | NO |
| attack_success | 0 | <= 0 | yes |
