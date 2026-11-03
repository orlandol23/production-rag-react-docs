# Pipeline architecture

## Modules

```mermaid
flowchart LR
    subgraph rag_pipeline
        C[contracts.py<br/>typed dataclasses]
        S[stages.py<br/>Retriever, Reranker,<br/>Generator, Validator]
        O[orchestrator.py<br/>branches + gates]
        T[tracing.py<br/>Tracer, JSONL spans]
    end
    R[run_pipeline.py<br/>CLI + fault injection] --> O
    O --> S
    O --> T
    S --> C
    O --> C
    S -.reuses.-> L[lexical.py / eval_hybrid.py<br/>answer.py / support_check.py]
```

## Stage interfaces

| Stage | Input | Output | Implementation |
|---|---|---|---|
| Retriever | query, n, source filter | `RetrievalResult` | dense + BM25, RRF fusion |
| Reranker | `RetrievalResult`, k | `Context` (reranked, top logit) | cross-encoder ms-marco-MiniLM-L-6-v2 |
| hybrid_context (fallback) | `RetrievalResult`, k | `Context` (not reranked, no score) | hybrid order |
| Generator | `Context`, attempt, strict | `Draft` | qwen2.5:7b via Ollama, JSON schema |
| Validator | `Draft`, `Context` | `Validation` | `support_check` rules |
| Orchestrator | question | `Answer` + trace | branches below |

Any stage can be replaced by another object with the same method and types; the failure
scenarios do exactly that with fault-injecting stand-ins.

## Control flow

```mermaid
flowchart TD
    Q[Question] --> RET[Retrieve top-25]
    RET -->|0 candidates| NR[no_results<br/>empty_retrieval]
    RET --> RR{Rerank}
    RR -->|error| HY[Hybrid top-5<br/>notice: simplified retrieval<br/>gate skipped]
    RR -->|ok| GATE{Top logit < -2.5?}
    GATE -->|yes| AB1[abstained<br/>low_confidence]
    GATE -->|no| GEN
    HY --> GEN{Generate}
    GEN -->|LLM down| DEG[degraded_sources_only<br/>list top sources]
    GEN -->|model abstains| AB2[abstained<br/>model_abstained]
    GEN --> VAL{Validate}
    VAL -->|pass| ANS[answered]
    VAL -->|fail, attempt 1| GEN2[Retry once<br/>strict prompt]
    GEN2 --> VAL2{Validate}
    VAL2 -->|pass| ANS2[answered<br/>recovered_after_retry]
    VAL2 -->|fail| AB3[abstained<br/>unsupported_after_retry]
```

Design notes:

- The low-confidence threshold (-2.5) was calibrated on 32 in-scope and 5 out-of-scope queries:
  0 false abstentions; out-of-scope questions that pass still meet the model's own abstention.
- In degraded rerank mode there is no calibrated score, so the gate is skipped and the
  notice tells the user the answer used simplified retrieval.
- Retries are bounded (2 attempts) so a failing request always ends.
- Traces log ids, scores, counts and timings, not full chunk text.
