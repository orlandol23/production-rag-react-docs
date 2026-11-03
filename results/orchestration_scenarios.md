# Orchestration scenarios

Traces: `results/traces/<scenario>.jsonl`

| Scenario | Final status | Branch | User-visible notice |
|---|---|---|---|
| success | answered | happy_path | - |
| empty_retrieval | no_results | empty_retrieval | No documentation matched this request. Try rephrasing or removing filters. |
| low_confidence | abstained | low_confidence | The documentation does not appear to cover this question. |
| reranker_down | answered | reranker_down | Reranker unavailable: answer built from simplified retrieval. |
| generator_down | degraded_sources_only | generator_down | Answer generator unavailable. These documentation sections are the most relevant. |
| unsupported_then_retry | answered | recovered_after_retry | - |
