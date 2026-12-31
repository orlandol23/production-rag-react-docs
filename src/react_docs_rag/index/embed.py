"""Embed chunk records and cache the vectors next to them.

Usage: python -m react_docs_rag.index.embed   (embeds the strategy the pipeline serves)
Output: data/chunks/<strategy>.npy
"""
import numpy as np

from ..defaults import CHUNK_STRATEGY, DATA
from ..files import load_json, load_jsonl
from ..models import load_embedder


def chunk_embeddings(model, strategy: str, chunks: list) -> np.ndarray:
    cache = DATA / "chunks" / f"{strategy}.npy"
    if cache.exists():
        vectors = np.load(cache)
        if len(vectors) == len(chunks):
            return vectors
    vectors = model.encode([c["text"] for c in chunks], normalize_embeddings=True,
                           show_progress_bar=True, batch_size=64)
    np.save(cache, vectors)
    return vectors


def main() -> None:
    model = load_embedder(load_json(DATA / "manifest.json")["model"])
    vectors = chunk_embeddings(model, CHUNK_STRATEGY, load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl"))
    print(f"{CHUNK_STRATEGY}: {vectors.shape[0]} chunks, {vectors.shape[1]} dimensions")


if __name__ == "__main__":
    main()
