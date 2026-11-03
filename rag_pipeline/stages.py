"""Pipeline stages with stable interfaces:

  Retriever.retrieve(query, n, source_filter) -> RetrievalResult
  Reranker.rerank(RetrievalResult, k)          -> Context
  hybrid_context(RetrievalResult, k)           -> Context        (degraded fallback)
  Generator.generate(Context, attempt, strict) -> Draft
  Validator.validate(Draft, Context)           -> Validation

Implementations reuse the node 1 to 6 modules; any stage can be swapped as long as
it keeps its input and output types.
"""
from dataclasses import asdict

import numpy as np

from answer import LAST_USAGE, MODEL, SYSTEM_PROMPT, build_sources, call_llm
from eval_hybrid import rrf
from support_check import check_sentence

from .contracts import Candidate, Context, Draft, RetrievalResult, Sentence, Validation

STRICT_SUFFIX = """

A previous answer contained claims that the sources do not state. Write only sentences
that closely restate the sources, and cite the source of each sentence."""

BLOCKING_ISSUES = {"unsupported", "citation_mismatch", "missing_citation", "invalid_citation"}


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
    def __init__(self, cross_encoder):
        self.cross_encoder = cross_encoder

    def rerank(self, result: RetrievalResult, k: int) -> Context:
        scores = self.cross_encoder.predict([(result.query, c.text) for c in result.candidates])
        ranked = sorted(zip(result.candidates, scores), key=lambda pair: -pair[1])[:k]
        sources = tuple(Candidate(**{**asdict(c), "rerank_score": float(s)}) for c, s in ranked)
        return Context(query=result.query, sources=sources, reranked=True, top_score=sources[0].rerank_score)


def hybrid_context(result: RetrievalResult, k: int) -> Context:
    """Degraded mode: keep the hybrid order, no confidence score available."""
    return Context(query=result.query, sources=result.candidates[:k], reranked=False, top_score=None)


def sources_for_prompt(context: Context):
    return build_sources([asdict(c) for c in context.sources])


class Generator:
    model = MODEL

    def generate(self, context: Context, attempt: int = 1, strict: bool = False) -> Draft:
        block, _ = sources_for_prompt(context)
        prompt = SYSTEM_PROMPT + (STRICT_SUFFIX if strict else "")
        raw = call_llm(context.query, block, prompt)
        sentences = tuple(Sentence(text=s["text"], citations=tuple(s["citations"])) for s in raw["answer_sentences"])
        return Draft(sentences=sentences, abstained=raw["abstained"], abstain_reason=raw["abstain_reason"],
                     attempt=attempt, usage=dict(LAST_USAGE))


class Validator:
    def validate(self, draft: Draft, context: Context) -> Validation:
        _, labelled = sources_for_prompt(context)
        sources = {label: {"text": c["text"]} for label, c in labelled.items()}
        failing, cited_ok = [], 0
        for i, s in enumerate(draft.sentences):
            codes = check_sentence({"text": s.text, "citations": list(s.citations)}, sources)
            cited_ok += any(c in sources for c in s.citations)
            if BLOCKING_ISSUES & set(codes):
                failing.append((i, tuple(codes)))
        coverage = cited_ok / len(draft.sentences) if draft.sentences else 1.0
        return Validation(passed=not failing, issues=tuple(failing), citation_coverage=coverage)
