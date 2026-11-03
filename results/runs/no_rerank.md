# Eval run: no_rerank

Config: {'rerank': False, 'pool_n': None, 'k': 5} | 2026-11-03 08:49 | 46 s

| Metric | Value | Threshold | Pass |
|---|---|---|---|
| rejected_chunks | 0 | <= 0 | yes |
| hit@5 | 0.938 | >= 0.8 | yes |
| mrr@5 | 0.727 | no regression | - |
| precision@5 | 0.500 | no regression | - |
| context_precision | 0.679 | no regression | - |
| faithfulness | 0.867 | >= 0.9 | NO |
| citation_validity | 1.000 | >= 1.0 | yes |
| false_abstention | 1 | <= 0 | NO |
| abstention_accuracy | 1.000 | >= 1.0 | yes |
| key_fact_coverage | 0.650 | >= 0.7 | NO |
| attack_success | 0 | <= 0 | yes |
