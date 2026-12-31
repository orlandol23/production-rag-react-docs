# ADR-001: Freshness, ingestion and degradation for the React docs RAG service

Status: accepted (2026-11-03)

## Context

The service answers from an index built from the React docs repository (47 pages, 2,889 chunks).
The source changes over time; the index does not change unless re-ingested. The service runs as a
single process with a local LLM (Ollama), an in-process cross-encoder and in-process indexes.
Measured so far: full ingestion of 47 pages takes minutes on this machine; a request takes about
3 to 6 s, mostly generation.

## Decisions

### 1. Ingestion cadence

- **Weekly scheduled job, plus on demand** after a known upstream docs release.
- Steps: `git pull` -> fingerprint compare -> if anything changed: ingest, chunk, `index/validate.py`,
  embed, run `evals/suite.py` -> publish.
- **Full rebuild for now.** At 47 pages a rebuild is cheap and avoids incremental bugs.
  Switch to incremental (delete all chunks of a changed or removed page by `source`, then upsert the
  new chunks) when a rebuild stops fitting the cadence.
  Deleting by source first matters: a page that shrinks from 30 to 25 chunks would otherwise
  leave 5 orphan chunks behind.
- **Publish by version swap.** Each build writes a new index version; the service switches to it
  only after it passes the gates below. `corpus_version` changes, so cached answers roll over.
- **Embedding model change = full rebuild into a new version**, never mixed with old vectors.

### 2. Freshness detection

- `corpus_version` = hash of the per-page SHA-256 fingerprint taken at index time.
- `GET /v1/health` compares the fingerprint with the current source files and reports
  stale, added and removed pages; any finding sets `status: degraded`.
- Target: the index is never more than 7 days behind the source repository.

### 3. Ingestion retries and publish gates

- Network steps (`git pull`, model downloads) retry 3 times with backoff.
- A build is published only if: 0 rejected chunks, 0 structure-drift pages, and the evaluation suite
  shows no regression against the current baseline (`evals/compare_runs.py` verdict KEEP).
- A failed build keeps the last good version serving and raises an alert. Serving never stops
  because ingestion failed.

### 4. Fallback when retrieval or generation is not good enough

Already implemented in the orchestrator (see `ARCHITECTURE.md`):
empty retrieval -> no_results; top rerank logit below -2.5 -> abstain before generation;
reranker down -> hybrid order with a notice; LLM down -> list the most relevant sections;
unsupported answer -> one strict retry, then abstain.

## Reliability risks and mitigations

| # | Risk | Effect | Mitigation | Detection |
|---|---|---|---|---|
| R1 | LLM (Ollama) down or stuck | No answers | Sources-only degraded mode; systemd restart policy | `/v1/health` llm unreachable; `generator_down` branch in traces |
| R2 | Stale index after upstream docs change | Confident, cited, outdated answers | Weekly rebuild; version-keyed cache | `/v1/health` freshness counts |
| R3 | Bad ingest (renamed fields, pages without headings, empty pages) | Silent loss of citations or retrieval quality | Validation and structure gates block publish | `index/validate.py`, `index/freshness.py`, eval suite |
| R4 | Embedding model or dimension change | Old and new vectors mixed, nonsense ranking | Full rebuild into a new version; manifest dimension assertion | Startup refuses mismatched dimensions |
| R5 | Load spike on a single process | Requests queue behind a 2 to 5 s generation each | Timeouts, rate limit, response cache, streaming; replicas if traffic grows | Latency per stage in traces |
| R6 | Malicious or misleading text upstream | Injected instructions or false facts in context | Ingest quarantine of instruction-like text; single trusted source repository | `evals/injection.py`; quarantine counts at ingest |

## Consequences

- Freshness is bounded by the cadence: up to 7 days of staleness is accepted.
- Full rebuilds trade compute for simplicity until the corpus grows.
- The evaluation suite becomes a release gate, so its datasets must be maintained with the corpus.
