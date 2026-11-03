"""BM25 lexical index over the same chunk records used by dense retrieval.

Tokenization decides what BM25 can match. Identifiers are kept whole AND split,
so "useEffect" yields ["useeffect", "use", "effect"]: an exact query for
`useEffect` matches the whole token, a phrase like "use effect" still matches parts.
"""
import re

import numpy as np
from rank_bm25 import BM25Okapi

WORD = re.compile(r"[A-Za-z0-9_]+")
CAMEL_PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+")


def tokenize(text: str) -> list:
    tokens = []
    for word in WORD.findall(text):
        tokens.append(word.lower())
        parts = [p.lower() for p in CAMEL_PART.findall(word)]
        if len(parts) > 1:
            tokens.extend(parts)
    return tokens


class BM25Index:
    def __init__(self, chunks: list):
        # Same text the dense index embedded, so both modes see the same evidence.
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])

    def scores(self, query: str) -> np.ndarray:
        """Unbounded BM25 scores, one per chunk. All zeros means no term matched."""
        return np.asarray(self.bm25.get_scores(tokenize(query)), dtype=float)
