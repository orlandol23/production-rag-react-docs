"""Pipeline stages with stable interfaces:

  Retriever.retrieve(query, n, source_filter) -> RetrievalResult
  Reranker.rerank(RetrievalResult, k)          -> Context
  hybrid_context(RetrievalResult, k)           -> Context        (degraded fallback)
  Generator.generate(Context, attempt, strict) -> Draft
  correct_citations(Draft, Context)            -> Draft          (right claim, wrong label)
  Validator.validate(Draft, Context)           -> Validation

Any stage can be swapped as long as
it keeps its input and output types.
"""
from dataclasses import asdict, replace

import numpy as np

from ..generation.answer import LAST_USAGE, MODEL, SYSTEM_PROMPT, build_sources, call_llm
from ..generation.support import blocking_issues, check_sentence, correct_citation
from ..retrieval.fusion import rrf
from .contracts import Candidate, Context, Draft, RetrievalResult, Sentence, Validation

STRICT_SUFFIX = """

A previous answer contained claims that the sources do not state. Write only sentences
that closely restate the sources, and cite the source of each sentence."""


class Retriever:
    """Hybrid retrieval: dense + BM25 fused with RRF, optional metadata filter on source."""

    def __init__(self, embedder, bm25, vectors, chunks):
        self.embedder, self.bm25, self.vectors, self.chunks = embedder, bm25, vectors, chunks

    def retrieve(self, query: str, n: int, source_filter: str = None) -> RetrievalResult:
        q = self.embedder.encode(query, normalize_embeddings=True)
        order = np.argsort(-rrf(self.vectors @ q, self.bm25.scores(query)))
        if source_filter:
            order = [i for i in order if self.chunks[i]["source"] == source_filter]
        candidates = tuple(
            Candidate(chunk_id=self.chunks[i]["chunk_id"], source=self.chunks[i]["source"],
                      section=self.chunks[i]["section"], text=self.chunks[i]["text"], retrieval_rank=r)
            for r, i in enumerate(order[:n], 1)
        )
        return RetrievalResult(query=query, candidates=candidates)


class Reranker:
    def __init__(self, cross_encoder, expander=None):
        self.cross_encoder, self.expander = cross_encoder, expander

    def rerank(self, result: RetrievalResult, k: int) -> Context:
        scores = self.cross_encoder.predict([(result.query, c.text) for c in result.candidates])
        ranked = sorted(zip(result.candidates, scores), key=lambda pair: -pair[1])[:k]
        sources = tuple(Candidate(**{**asdict(c), "rerank_score": float(s)}) for c, s in ranked)
        context = Context(query=result.query, sources=sources, reranked=True, top_score=sources[0].rerank_score)
        return self.expander.expand(context) if self.expander else context


def hybrid_context(result: RetrievalResult, k: int) -> Context:
    """Degraded mode: keep the hybrid order, no confidence score available."""
    return Context(query=result.query, sources=result.candidates[:k], reranked=False, top_score=None)


def sources_for_prompt(context: Context):
    return build_sources([asdict(c) for c in context.sources])


class Generator:
    model = MODEL

    def __init__(self, system_prompt: str = SYSTEM_PROMPT):
        self.system_prompt = system_prompt

    def generate(self, context: Context, attempt: int = 1, strict: bool = False) -> Draft:
        block, _ = sources_for_prompt(context)
        prompt = self.system_prompt + (STRICT_SUFFIX if strict else "")
        raw = call_llm(context.query, block, prompt)
        sentences = tuple(Sentence(text=s["text"], citations=tuple(s["citations"])) for s in raw["answer_sentences"])
        return Draft(sentences=sentences, abstained=raw["abstained"], abstain_reason=raw["abstain_reason"],
                     attempt=attempt, usage=dict(LAST_USAGE))


def labelled_texts(context: Context) -> dict:
    _, labelled = sources_for_prompt(context)
    return {label: {"text": candidate["text"]} for label, candidate in labelled.items()}


def correct_citations(draft: Draft, context: Context) -> Draft:
    """A small model often states a fact from S2 and cites S1. That needs a new label, not a new answer."""
    sources = labelled_texts(context)
    corrected = (correct_citation({"text": s.text, "citations": s.citations}, sources) for s in draft.sentences)
    return replace(draft, sentences=tuple(Sentence(c["text"], tuple(c["citations"])) for c in corrected))


class Validator:
    def validate(self, draft: Draft, context: Context) -> Validation:
        sources = labelled_texts(context)
        failing, cited_ok = [], 0
        for i, s in enumerate(draft.sentences):
            sentence = {"text": s.text, "citations": list(s.citations)}
            cited_ok += any(c in sources for c in s.citations)
            if blocking_issues(sentence, sources):
                failing.append((i, tuple(check_sentence(sentence, sources))))
        coverage = cited_ok / len(draft.sentences) if draft.sentences else 1.0
        return Validation(passed=not failing, issues=tuple(failing), citation_coverage=coverage)
