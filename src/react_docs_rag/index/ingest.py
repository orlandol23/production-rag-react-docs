"""Ingest React 'Learn' docs: one record + one embedding per document.

Outputs (in ./data):
  embeddings.npy  -> float32 matrix, one row per doc, L2-normalized
  docs.jsonl      -> metadata per doc; `row` links it to embeddings.npy
  manifest.json   -> the index contract: model, dimensions, metric
"""
import json
import re
from pathlib import Path

import numpy as np

from ..defaults import CORPUS_DIR, DATA, EMBEDDER
from ..models import load_embedder

FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:\s*['\"]?(.+?)['\"]?\s*$", re.MULTILINE)


def parse(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    title, body = path.stem, raw
    match = FRONTMATTER.match(raw)
    if match:
        body = raw[match.end():]
        found = TITLE.search(match.group(1))
        if found:
            title = found.group(1)
    return {
        "doc_id": path.stem,
        "title": title,
        "source_path": str(path),
        "text": body.strip(),
    }


def main() -> None:
    docs = [parse(p) for p in sorted(CORPUS_DIR.glob("*.md"))]
    model = load_embedder(EMBEDDER)

    # Known limitation: the model truncates input at max_seq_length tokens,
    # so only the beginning of long docs is embedded. Chunking fixes this (node 2).
    texts = [f"{d['title']}\n\n{d['text']}" for d in docs]
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)

    DATA.mkdir(exist_ok=True)
    np.save(DATA / "embeddings.npy", embeddings)

    with open(DATA / "docs.jsonl", "w", encoding="utf-8") as f:
        for row, doc in enumerate(docs):
            record = {**doc, "row": row, "n_chars": len(doc["text"])}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    # One index = one embedding map + one metric contract.
    manifest = {
        "model": EMBEDDER,
        "dimensions": int(embeddings.shape[1]),
        "normalized": True,
        "metric": "cosine (dot product on unit vectors)",
        "max_seq_length": model.max_seq_length,
        "n_docs": len(docs),
    }
    (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print(f"{len(docs)} docs | embeddings {embeddings.shape} | max_seq_length={model.max_seq_length}")


if __name__ == "__main__":
    main()
