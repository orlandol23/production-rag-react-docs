"""Run the orchestrated pipeline on one question, or run the failure scenarios.

  python -m react_docs_rag.pipeline.run "how do I clean up an effect?"
  python -m react_docs_rag.pipeline.run --scenarios    # 1 success + 5 failure scenarios, traces in results/traces/

Failure scenarios use fault injection (a stage replaced by one that fails) so each branch
can be exercised on demand. "empty_retrieval" and "low_confidence" use real inputs.
"""
import argparse
from pathlib import Path

from ..defaults import WIDEN_CONTEXT
from ..retrieval.rerank import RerankPipeline
from .contracts import Draft, Sentence
from .orchestrator import Orchestrator
from .stages import Generator, Reranker, Retriever, Validator

ON_TOPIC = "How do I clean up an effect?"


class RerankerDown:
    def rerank(self, *args, **kwargs):
        raise RuntimeError("simulated: reranker service unavailable")


class GeneratorDown:
    model = "unreachable"

    def generate(self, *args, **kwargs):
        raise ConnectionError("simulated: Ollama unreachable")


class HallucinatesOnce:
    """First attempt returns an invented claim; later attempts use the real generator."""
    def __init__(self, real):
        self.real, self.model = real, real.model

    def generate(self, context, attempt=1, strict=False):
        if attempt == 1:
            fake = Sentence(text="React runs Effect cleanup inside a background Web Worker thread.", citations=("S1",))
            return Draft(sentences=(fake,), abstained=False, abstain_reason=None, attempt=1)
        return self.real.generate(context, attempt, strict)


def build(pipe, widen=WIDEN_CONTEXT):
    stages = {"retriever": Retriever(pipe.embedder, pipe.bm25, pipe.vectors, pipe.chunks),
              "reranker": Reranker(pipe.reranker, pipe.expander if widen else None),
              "generator": Generator(), "validator": Validator()}
    return stages


def orchestrator(stages, **overrides):
    return Orchestrator(**{**stages, **overrides})


def show(name, answer):
    print(f"\n[{name}] status={answer.status} branch={answer.branch} trace={answer.trace_id}")
    if answer.notice:
        print(f"  notice: {answer.notice}")
    for s in answer.sentences[:3]:
        print(f"  - {s.text[:110]} [{', '.join(s.citations)}]")
    if answer.status == "degraded_sources_only":
        for label, chunk_id in answer.sources.items():
            print(f"  {label}: {chunk_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("question", nargs="?")
    parser.add_argument("--scenarios", action="store_true")
    args = parser.parse_args()

    stages = build(RerankPipeline())
    if not args.scenarios:
        show("request", orchestrator(stages).run(args.question))
        return

    scenarios = [
        ("success", orchestrator(stages), ON_TOPIC, None),
        ("empty_retrieval", orchestrator(stages), ON_TOPIC, "page-that-does-not-exist"),
        ("low_confidence", orchestrator(stages), "How do I define a Kubernetes Deployment with three replicas?", None),
        ("reranker_down", orchestrator(stages, reranker=RerankerDown()), ON_TOPIC, None),
        ("generator_down", orchestrator(stages, generator=GeneratorDown()), ON_TOPIC, None),
        ("unsupported_then_retry", orchestrator(stages, generator=HallucinatesOnce(stages["generator"])), ON_TOPIC, None),
    ]
    summary = ["| Scenario | Final status | Branch | User-visible notice |", "|---|---|---|---|"]
    for name, orch, question, source_filter in scenarios:
        answer = orch.run(question, source_filter=source_filter, trace_name=name)
        show(name, answer)
        summary.append(f"| {name} | {answer.status} | {answer.branch} | {answer.notice or '-'} |")
    Path("results/orchestration_scenarios.md").write_text(
        "# Orchestration scenarios\n\nTraces: `results/traces/<scenario>.jsonl`\n\n" + "\n".join(summary) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
