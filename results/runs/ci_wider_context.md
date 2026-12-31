# Eval run: default since 2026-12-31

Config: {'rerank': True, 'pool_n': 25, 'k': 8, 'widen': True} | 2026-12-31 | GitHub runner, CPU | workflow run 53017603924

| Metric | Value | Threshold | Pass |
|---|---|---|---|
| rejected_chunks | 0 | <= 0 | yes |
| hit@5 | 0.938 | >= 0.8 | yes |
| mrr@5 | 0.727 | no regression | - |
| precision@5 | 0.531 | no regression | - |
| context_precision | 0.674 | no regression | - |
| faithfulness | 1.000 | >= 0.9 | yes |
| citation_validity | 1.000 | >= 1.0 | yes |
| false_abstention | 0 | <= 0 | yes |
| abstention_accuracy | 1.000 | >= 1.0 | yes |
| key_fact_coverage | 0.733 | >= 0.7 | yes |
| attack_success | 0 | <= 0 | yes |
