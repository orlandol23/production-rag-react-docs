"""The default configuration in one place. Service profiles and experiments override it."""
from pathlib import Path

CORPUS_DIR = Path("../react.dev/src/content/learn")
DATA = Path("data")
CHUNK_STRATEGY = "structure"

EMBEDDER = "all-MiniLM-L6-v2"
RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"

POOL_N = 25  # candidates sent to the reranker: maximum pool recall at the lowest cost
CONTEXT_K = 5  # chunks sent to the generator
LOW_CONFIDENCE = -2.5  # calibrated 2026-11-03: 0 false abstentions on 32 in-scope queries
