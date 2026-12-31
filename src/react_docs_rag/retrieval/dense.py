"""Dense retriever CLI: question -> top-k chunks with score, id and source metadata.

Examples:
  python -m react_docs_rag.retrieval.dense "how do I clean up an effect?"
  python -m react_docs_rag.retrieval.dense "how do I clean up an effect?" --k 8 --json
  python -m react_docs_rag.retrieval.dense "anything" --source page-that-does-not-exist   # empty retrieval

Requires data/chunks/<strategy>.jsonl and .npy (see README, "Run it").
"""
import argparse
import json
import sys

import numpy as np

from ..defaults import CHUNK_STRATEGY, DATA
from ..files import load_json, load_jsonl
from ..models import load_embedder


class EmptyRetrieval(Exception):
    """No candidates to rank. Distinct from low-relevance hits."""


class Retriever:
    def __init__(self, strategy: str = CHUNK_STRATEGY):
        self.manifest = load_json(DATA / "manifest.json")
        self.chunks = load_jsonl(DATA / "chunks" / f"{strategy}.jsonl")
        self.vectors = np.load(DATA / "chunks" / f"{strategy}.npy")
        if len(self.vectors) != len(self.chunks):
            raise RuntimeError("stale index: vectors and chunk records are out of sync")
        if self.vectors.shape[1] != self.manifest["dimensions"]:
            raise RuntimeError("mixed maps: index dimension differs from the manifest")
        # Same map on both sides: the query uses the model recorded at ingest.
        self.model = load_embedder(self.manifest["model"])

    def search(self, query: str, k: int = 5, source: str | None = None):
        if not self.chunks:
            raise EmptyRetrieval("index is empty")
        candidates = np.arange(len(self.chunks))
        if source:
            candidates = np.array([i for i, c in enumerate(self.chunks) if c["source"] == source])
            if candidates.size == 0:
                raise EmptyRetrieval(f"filter source='{source}' matched no chunks")

        q = self.model.encode(query, normalize_embeddings=True)
        scores = self.vectors[candidates] @ q
        top = candidates[np.argsort(-scores)[:k]]
        return [{
            "rank": rank,
            "score": round(float(self.vectors[i] @ q), 4),
            "chunk_id": self.chunks[i]["chunk_id"],
            "source": self.chunks[i]["source"],
            "section": self.chunks[i]["section"],
            "content_type": self.chunks[i]["content_type"],
            "text": self.chunks[i]["text"],
        } for rank, i in enumerate(top, 1)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--strategy", default=CHUNK_STRATEGY, choices=["fixed", "recursive", "structure"])
    parser.add_argument("--source", help="restrict to one doc_id (metadata filter)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    retriever = Retriever(args.strategy)
    try:
        hits = retriever.search(args.query, args.k, args.source)
    except EmptyRetrieval as error:
        print(f"EMPTY RETRIEVAL: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(hits, indent=2, ensure_ascii=False))
        return 0

    print(f"query: {args.query!r} | model={retriever.manifest['model']} | strategy={args.strategy}\n")
    for h in hits:
        preview = h["text"][:160].replace("\n", " ")
        print(f"{h['rank']}. {h['score']:.3f}  {h['chunk_id']}\n"
              f"   section: {h['section']} | type: {h['content_type']}\n   {preview}...\n")
    # Heuristic only: a flat score curve often means a vague query.
    spread = hits[0]["score"] - hits[-1]["score"]
    print(f"score spread top1-top{len(hits)}: {spread:.3f} (flat curves often mean a vague query)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
