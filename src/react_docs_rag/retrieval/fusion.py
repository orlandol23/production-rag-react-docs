"""Combine dense and BM25 scores for the same chunks.

  rrf       -> Reciprocal Rank Fusion: sum of 1 / (RRF_K + rank). Uses positions only,
               so the unbounded BM25 scale cannot dominate. No tuning.
  weighted  -> alpha * minmax(dense) + (1 - alpha) * minmax(bm25), per query.
               alpha = 1 is dense only, alpha = 0 is BM25 only. Needs tuning.
"""
import numpy as np

RRF_K = 60  # standard constant from the original RRF paper


def to_ranks(scores: np.ndarray) -> np.ndarray:
    ranks = np.empty(len(scores), dtype=int)
    ranks[np.argsort(-scores)] = np.arange(1, len(scores) + 1)
    return ranks


def rrf(dense: np.ndarray, lexical: np.ndarray) -> np.ndarray:
    fused = 1.0 / (RRF_K + to_ranks(dense))
    # A chunk with no matching term gets no lexical vote.
    fused += np.where(lexical > 0, 1.0 / (RRF_K + to_ranks(lexical)), 0.0)
    return fused


def minmax(x: np.ndarray) -> np.ndarray:
    lo, hi = x.min(), x.max()
    return np.zeros_like(x) if hi == lo else (x - lo) / (hi - lo)


def weighted(dense: np.ndarray, lexical: np.ndarray, alpha: float) -> np.ndarray:
    return alpha * minmax(dense) + (1 - alpha) * minmax(lexical)
