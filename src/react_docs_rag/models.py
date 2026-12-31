"""Model loading. Heavy imports live here, so every other module can be imported and tested without them."""
from .defaults import RERANKER


def load_embedder(name: str):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def load_reranker(name: str = RERANKER):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(name)
