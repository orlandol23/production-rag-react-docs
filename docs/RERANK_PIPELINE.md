# Reranking pipeline

```mermaid
flowchart LR
    Q[User query] --> E[Embed query<br/>all-MiniLM-L6-v2]
    Q --> T[Tokenize query<br/>BM25 tokenizer]
    E --> D[Dense scores<br/>2,889 chunks]
    T --> L[BM25 scores<br/>2,889 chunks]
    D --> F[RRF fusion]
    L --> F
    F --> N[Top-N candidates<br/>stage 1: recall]
    N --> C[Cross-encoder<br/>ms-marco-MiniLM-L-6-v2<br/>scores N query-chunk pairs]
    C --> K[Top-K context<br/>stage 2: precision]
    K --> G[Generator / LLM]
```

| Stage | Component | Cost per query | Goal |
|---|---|---|---|
| 1 | Bi-encoder (dense) + BM25, fused with RRF | One query embedding; chunk vectors precomputed | Recall: get the right evidence into the pool |
| 2 | Cross-encoder over N pairs | N model passes; nothing precomputable | Precision: put the best evidence in the top K |

Design notes:

- The reranker only reorders the N candidates. A chunk missing from stage 1 cannot be recovered,
  so stage 1 is tuned for recall (hybrid search) and stage 2 for precision.
- Cross-encoder scores are unbounded logits (for example 2.36 vs -11.22 on a test pair).
  They order candidates; they are not probabilities and are not comparable with retrieval scores.
- Stage 2 cost grows linearly with N, which is the trade-off measured in the cost and latency experiment.

Code: `retrieval/rerank.py` (`RerankPipeline.candidates`, `RerankPipeline.rerank`, `RerankPipeline.search`).
