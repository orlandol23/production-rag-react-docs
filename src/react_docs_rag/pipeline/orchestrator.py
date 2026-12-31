"""Orchestrator: runs the stages and picks an explicit branch for every failure.

Branches:
  empty_retrieval          no candidate matched                      -> no_results
  reranker_down            reranker raised                           -> continue on hybrid order, notice shown
  low_confidence           top rerank logit < LOW_CONFIDENCE         -> abstained before generation
  generator_down           LLM unreachable                           -> degraded_sources_only (list sources)
  model_abstained          LLM abstained                             -> abstained
  unsupported_answer       validation failed                         -> one retry with a stricter prompt
  unsupported_after_retry  validation failed twice                   -> abstained, answer withheld
  happy_path               validation passed                         -> answered
"""
from ..defaults import CONTEXT_K, LOW_CONFIDENCE, POOL_N
from .contracts import Answer
from .stages import correct_citations, hybrid_context
from .tracing import Tracer

MAX_ATTEMPTS = 2


class Orchestrator:
    def __init__(self, retriever, reranker, generator, validator,
                 low_confidence=LOW_CONFIDENCE, pool_n=POOL_N, k=CONTEXT_K, use_reranker=True):
        self.retriever, self.reranker = retriever, reranker
        self.generator, self.validator = generator, validator
        self.low_confidence, self.pool_n, self.k = low_confidence, pool_n, k
        self.use_reranker = use_reranker  # False = configured off (no notice), not a failure

    def run(self, question: str, source_filter: str = None, trace_name: str = ""):
        tracer = Tracer(question)
        notice = None

        with tracer.span("retrieve") as attrs:
            result = self.retriever.retrieve(question, self.pool_n, source_filter)
            attrs.update(n_candidates=len(result.candidates), source_filter=source_filter,
                         top_chunk_ids=[c.chunk_id for c in result.candidates[:5]])
        if not result.candidates:
            return self._finish(tracer, trace_name, "no_results", "empty_retrieval",
                                notice="No documentation matched this request. Try rephrasing or removing filters.")

        if not self.use_reranker:
            context = hybrid_context(result, self.k)
            tracer.event("config", reranker="disabled", confidence_gate="skipped (no calibrated score)",
                         context_chunk_ids=[c.chunk_id for c in context.sources])
        else:
            try:
                with tracer.span("rerank") as attrs:
                    context = self.reranker.rerank(result, self.k)
                    attrs.update(pool=len(result.candidates),
                                 top_logits=[round(c.rerank_score, 2) for c in context.sources],
                                 from_pool_ranks=[c.retrieval_rank for c in context.sources],
                                 context_chunk_ids=[c.chunk_id for c in context.sources])
            except Exception:
                context = hybrid_context(result, self.k)
                notice = "Reranker unavailable: answer built from simplified retrieval."
                tracer.event("fallback", branch="reranker_down", using="hybrid_top_k",
                             confidence_gate="skipped (no calibrated score)",
                             context_chunk_ids=[c.chunk_id for c in context.sources])

        if context.reranked:
            low = context.top_score < self.low_confidence
            tracer.event("confidence_gate", top_score=round(context.top_score, 2), threshold=self.low_confidence,
                         decision="abstain" if low else "continue")
            if low:
                return self._finish(tracer, trace_name, "abstained", "low_confidence",
                                    notice="The documentation does not appear to cover this question.")

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                with tracer.span("generate") as attrs:
                    draft = self.generator.generate(context, attempt=attempt, strict=attempt > 1)
                    attrs.update(model=getattr(self.generator, "model", "unknown"), attempt=attempt,
                                 n_sentences=len(draft.sentences), abstained=draft.abstained,
                                 **(draft.usage or {}))
            except Exception:
                tracer.event("fallback", branch="generator_down", using="sources_only")
                return self._finish(tracer, trace_name, "degraded_sources_only", "generator_down",
                                    sources=context.sources,
                                    notice="Answer generator unavailable. These documentation sections are the most relevant.")

            if draft.abstained:
                return self._finish(tracer, trace_name, "abstained", "model_abstained",
                                    notice=draft.abstain_reason)

            with tracer.span("validate") as attrs:
                generated, draft = draft, correct_citations(draft, context)
                validation = self.validator.validate(draft, context)
                attrs.update(passed=validation.passed,
                             corrected_citations=sum(a != b for a, b in zip(generated.sentences, draft.sentences)),
                             citation_coverage=round(validation.citation_coverage, 2),
                             failing_sentences=[{"index": i, "issues": list(codes)} for i, codes in validation.issues])
            if validation.passed:
                if attempt > 1:
                    branch = "recovered_after_retry"
                elif context.reranked or not self.use_reranker:
                    branch = "happy_path"
                else:
                    branch = "reranker_down"
                return self._finish(tracer, trace_name, "answered", branch, sentences=draft.sentences,
                                    sources=context.sources, notice=notice)
            if attempt < MAX_ATTEMPTS:
                tracer.event("retry", branch="unsupported_answer", next_attempt=attempt + 1, strict_prompt=True)

        return self._finish(tracer, trace_name, "abstained", "unsupported_after_retry",
                            notice="Answer withheld: it could not be supported by the documentation.")

    @staticmethod
    def _finish(tracer, trace_name, status, branch, sentences=(), sources=(), notice=None):
        labels = {f"S{i}": c.chunk_id for i, c in enumerate(sources, 1)}
        answer = Answer(status=status, branch=branch, sentences=tuple(sentences), sources=labels,
                        notice=notice, trace_id=tracer.trace_id)
        tracer.event("final", status=status, branch=branch, notice=notice, n_sentences=len(sentences))
        tracer.save(trace_name)
        return answer
