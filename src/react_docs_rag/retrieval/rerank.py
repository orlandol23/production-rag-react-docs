"""Two-stage retrieval: hybrid top-N candidates, then cross-encoder rerank to top-K.

Stage 1 (recall):    RRF over dense + BM25 scores on structure chunks -> top-N chunks.
Stage 2 (precision): cross-encoder reads (query, chunk) pairs -> keep the best K.
The reranker only reorders the N candidates it receives; it cannot recover a chunk
that stage 1 left out.

Example:
  python -m react_docs_rag.retrieval.rerank "how do I clean up an effect?" --n 50 --k 5
"""
import argparse
import time

import numpy as np

from ..defaults import CHUNK_STRATEGY, CONTEXT_K, DATA, POOL_N, RERANKER, WIDEN_CONTEXT
from ..files import load_json, load_jsonl
from ..models import load_embedder, load_reranker
from .fusion import rrf
from .lexical import BM25Index
from .neighbours import NeighbourExpander


class RerankPipeline:
    def __init__(self, reranker_name: str = RERANKER):
        manifest = load_json(DATA / "manifest.json")
        self.chunks = load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl")
        self.vectors = np.load(DATA / "chunks" / f"{CHUNK_STRATEGY}.npy")
        if len(self.vectors) != len(self.chunks):
            raise RuntimeError("stale index: vectors and chunk records are out of sync")
        self.embedder = load_embedder(manifest["model"])
        self.bm25 = BM25Index(self.chunks)
        self.reranker = load_reranker(reranker_name)
        self.expander = NeighbourExpander(self.chunks, {d["doc_id"]: d["text"] for d in load_jsonl(DATA / "docs.jsonl")})

    def candidates(self, query: str, n: int) -> np.ndarray:
        """Stage 1: chunk indices of the top-N hybrid (RRF) candidates, best first."""
        q = self.embedder.encode(query, normalize_embeddings=True)
        fused = rrf(self.vectors @ q, self.bm25.scores(query))
        return np.argsort(-fused)[:n]

    def rerank(self, query: str, indices: np.ndarray) -> list:
        """Stage 2: (chunk index, logit) pairs sorted by cross-encoder score, best first.
        Logits are unbounded: use them to order, not as probabilities."""
        pairs = [(query, self.chunks[i]["text"]) for i in indices]
        scores = self.reranker.predict(pairs)
        order = np.argsort(-scores)
        return [(int(indices[j]), float(scores[j])) for j in order]

    def search(self, query: str, n: int = 50, k: int = 5) -> dict:
        t0 = time.perf_counter()
        pool = self.candidates(query, n)
        t1 = time.perf_counter()
        reranked = self.rerank(query, pool)
        t2 = time.perf_counter()

        stage1_rank = {int(i): r for r, i in enumerate(pool, 1)}
        return {
            "before": [self._hit(i, rank=r) for r, i in enumerate(pool[:k], 1)],
            "after": [self._hit(i, rank=r, stage1_rank=stage1_rank[i], score=s)
                      for r, (i, s) in enumerate(reranked[:k], 1)],
            "ms_retrieval": (t1 - t0) * 1000,
            "ms_rerank": (t2 - t1) * 1000,
            "pairs_scored": len(pool),
        }

    def context(self, query: str, n: int = POOL_N, k: int = CONTEXT_K, widen: bool = WIDEN_CONTEXT) -> list:
        """What the generator reads: the top-K hits, each with its neighbours unless `widen` is off."""
        hits = self.search(query, n, k)["after"]
        if not widen:
            return hits
        texts = self.expander.texts([hit["chunk_id"] for hit in hits])
        return [{**hit, "text": texts[hit["chunk_id"]]} for hit in hits if hit["chunk_id"] in texts]

    def _hit(self, i: int, **extra) -> dict:
        c = self.chunks[i]
        return {"chunk_id": c["chunk_id"], "source": c["source"], "section": c["section"],
                "text": c["text"], **extra}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query")
    parser.add_argument("--n", type=int, default=50, help="candidate pool size (stage 1)")
    parser.add_argument("--k", type=int, default=5, help="final context size (stage 2)")
    args = parser.parse_args()

    result = RerankPipeline().search(args.query, args.n, args.k)
    print(f"query: {args.query!r} | pool N={args.n} -> context K={args.k}\n")
    print("BEFORE rerank (hybrid order):")
    for h in result["before"]:
        print(f"  {h['rank']}. {h['chunk_id']} | {h['section']}")
    print("\nAFTER rerank (cross-encoder order):")
    for h in result["after"]:
        print(f"  {h['rank']}. {h['score']:7.2f}  {h['chunk_id']} | {h['section']}"
              f"  (was #{h['stage1_rank']} in the pool)")
    print(f"\nlatency: retrieval {result['ms_retrieval']:.0f} ms | rerank {result['ms_rerank']:.0f} ms "
          f"for {result['pairs_scored']} pairs")


if __name__ == "__main__":
    main()
