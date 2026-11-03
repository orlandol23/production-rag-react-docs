# Design note: corpus embedding pipeline

## Corpus
React official docs, "Learn" section (`react.dev/src/content/learn`), 47 Markdown files.
Chosen because I can judge relevance myself, which the gold set depends on.

## Document schema (`data/docs.jsonl`)
| Field | Purpose |
|---|---|
| `doc_id` | Stable id (file stem), used by the gold set |
| `title` | From frontmatter; prepended to the text before embedding |
| `source_path` | Traceability back to the source file |
| `text` | Body without frontmatter, kept for inspection and error analysis |
| `row` | Row index into `embeddings.npy` |
| `n_chars` | Document length, used to reason about truncation |

## Embedding model
`all-MiniLM-L6-v2` (sentence-transformers), 384 dimensions.
- Trained for sentence-level similarity, unlike a vanilla BERT `[CLS]` output.
- Runs locally at no cost, small enough for fast iteration.
- Chosen as a baseline, not as the final model.

## Metric contract (`data/manifest.json`)
Vectors are L2-normalized, so dot product equals cosine similarity.
Queries must use the same model and dimension. Changing either means
re-embedding the corpus and rebuilding the index.

## Known limitations
- `max_seq_length` is 256 tokens: long documents are truncated and only
  their beginning is embedded. Expected to cause misses; chunking is the next step.
- One vector per document: a query about a detail deep in a page may not match.
- English only.
