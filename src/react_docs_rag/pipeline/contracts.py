"""Typed data passed between stages. Each stage reads one of these and returns the next."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Candidate:
    chunk_id: str
    source: str
    section: str
    text: str
    retrieval_rank: int
    rerank_score: Optional[float] = None  # cross-encoder logit; None when not reranked


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    candidates: tuple  # tuple[Candidate, ...], hybrid order


@dataclass(frozen=True)
class Context:
    query: str
    sources: tuple  # tuple[Candidate, ...], final order sent to the generator
    reranked: bool
    top_score: Optional[float]  # highest rerank logit; None in degraded mode


@dataclass(frozen=True)
class Sentence:
    text: str
    citations: tuple  # source labels such as "S1"


@dataclass(frozen=True)
class Draft:
    sentences: tuple  # tuple[Sentence, ...]
    abstained: bool
    abstain_reason: Optional[str]
    attempt: int
    usage: Optional[dict] = None  # prompt/output tokens and model-side timings, when the LLM reports them


@dataclass(frozen=True)
class Validation:
    passed: bool
    issues: tuple  # tuple[(sentence index, tuple of issue codes), ...] for failing sentences
    citation_coverage: float  # share of sentences with at least one valid citation


@dataclass(frozen=True)
class Answer:
    status: str  # answered | abstained | no_results | degraded_sources_only
    branch: str  # which path produced it, e.g. "happy_path", "low_confidence"
    sentences: tuple
    sources: dict  # label -> chunk_id for the sources shown to the user
    notice: Optional[str]  # user-visible explanation for abstention or degraded mode
    trace_id: str
