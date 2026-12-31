# React docs RAG service

Question in, cited answer out, over the React "Learn" documentation.
Hybrid retrieval (dense + BM25, RRF) -> cross-encoder rerank -> local LLM (qwen2.5:7b via Ollama)
-> support validation, with explicit fallback branches and per-request traces.

## Run

```fish
pip install fastapi uvicorn python-dotenv
cp .env.example .env
python -m react_docs_rag.index.freshness snapshot          # record the corpus version the index was built from
uvicorn react_docs_rag.service.app:app --env-file .env
```

Interactive API docs (generated from the contract below): `http://127.0.0.1:8000/docs`.

## API contract (v1)

### `POST /v1/answer`

Request:

```json
{ "question": "How do I clean up an effect?", "source_filter": null }
```

`question`: 3 to 500 characters. `source_filter`: optional doc id to restrict retrieval.

Response:

```json
{
  "api_version": "v1",
  "status": "answered",
  "branch": "happy_path",
  "sentences": [{ "text": "...", "citations": ["S1"] }],
  "citations": [{ "label": "S1", "chunk_id": "synchronizing-with-effects::structure::008",
                  "page": "synchronizing-with-effects", "section": "How to write an Effect" }],
  "notice": null,
  "trace_id": "a20e3e59b0c3",
  "corpus_version": "3f9c0a1b2d4e",
  "cached": false,
  "latency_ms": 5640.2,
  "trace": null
}
```

| `status` | Meaning | `notice` |
|---|---|---|
| `answered` | Validated, cited answer | set when degraded (e.g. reranker down) |
| `abstained` | Low confidence, model abstention, or unsupported after retry | reason shown to the user |
| `no_results` | Retrieval returned nothing (e.g. filter matched no page) | how to rephrase |
| `degraded_sources_only` | LLM unavailable; most relevant sections listed in `citations` | explains degraded mode |

Invalid input (e.g. question under 3 characters) returns HTTP 422.

### `GET /v1/health`

```json
{ "status": "ok", "api_version": "v1", "env": "prod", "index_in_sync": true,
  "corpus_version": "3f9c0a1b2d4e", "freshness": "fresh", "llm": "reachable",
  "reranker_enabled": true, "cache_enabled": true }
```

`status` is `degraded` when the index is out of sync, the corpus changed since indexing,
or the LLM is unreachable. Freshness reports counts of stale, added and removed pages.

## Configuration

`RAG_ENV` selects a profile; any `RAG_*` variable overrides it (see `.env.example`).

| Variable | dev | prod | Purpose |
|---|---|---|---|
| `RAG_RERANK_ENABLED` | true | true | Cross-encoder stage on or off |
| `RAG_POOL_N` | 25 | 25 | Candidates sent to the reranker |
| `RAG_K` | 8 | 8 | Chunks sent to the LLM |
| `RAG_WIDEN_CONTEXT` | true | true | Send each chunk with its neighbours from the same section |
| `RAG_LOW_CONFIDENCE` | -2.5 | -2.5 | Abstain below this rerank logit |
| `RAG_CACHE_ENABLED` | false | true | Response cache |
| `RAG_CACHE_SIZE` | 0 | 512 | LRU entries |
| `RAG_EXPOSE_TRACES` | true | false | Return stage records in the response |

The cache key is `(corpus_version, normalized question, source_filter)`, so a re-index never
serves a pre-index answer. Only `answered` responses are cached.

## Deployment

```mermaid
flowchart LR
    U[Client] -->|HTTP /v1| API[FastAPI + uvicorn<br/>service/app.py]
    API --> ORC[Orchestrator<br/>pipeline/]
    ORC --> IDX[(Index files<br/>chunks.jsonl + vectors.npy)]
    ORC --> EMB[Embedder + BM25<br/>in process, CPU]
    ORC --> RR[Cross-encoder<br/>in process, CPU]
    ORC --> LLM[Ollama<br/>qwen2.5:7b, GPU]
    ORC --> TR[(Traces<br/>results/traces/*.jsonl)]
    subgraph Ingestion job, separate process
        SRC[react.dev repo] --> ING[ingest + chunk + validate]
        ING --> IDX
        ING --> FP[(source fingerprint<br/>= corpus_version)]
    end
    API -.health.-> FP
```

- Models load once at startup (`lifespan`), not per request.
- Ingestion runs outside the request path; the service only reads the index and fingerprint.
- Single node today: one process, local GPU. Scaling options are discussed in the design memo.
