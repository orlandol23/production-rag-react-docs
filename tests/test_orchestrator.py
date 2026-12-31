"""Every failure must end in its own explicit branch, with a trace and without a model."""
import json

import pytest

from react_docs_rag.pipeline import tracing
from react_docs_rag.pipeline.contracts import Candidate, Context, Draft, RetrievalResult, Sentence, Validation
from react_docs_rag.pipeline.orchestrator import Orchestrator
from react_docs_rag.pipeline.stages import Validator as RealValidator

CANDIDATES = tuple(Candidate(f"page::{i}", "page", "Section", f"text {i}", i) for i in range(1, 8))
CLAIM = (Sentence("Return a cleanup function.", ("S1",)),)


class Retriever:
    def __init__(self, candidates=CANDIDATES):
        self.candidates = candidates

    def retrieve(self, query, n, source_filter=None):
        return RetrievalResult(query, self.candidates[:n])


class Reranker:
    def __init__(self, top_score=5.0, error=None):
        self.top_score, self.error = top_score, error

    def rerank(self, result, k):
        if self.error:
            raise self.error
        sources = tuple(Candidate(c.chunk_id, c.source, c.section, c.text, c.retrieval_rank, self.top_score)
                        for c in result.candidates[:k])
        return Context(result.query, sources, reranked=True, top_score=self.top_score)


class Generator:
    model = "fake"

    def __init__(self, abstained=False, error=None):
        self.abstained, self.error, self.strict_flags = abstained, error, []

    def generate(self, context, attempt=1, strict=False):
        self.strict_flags.append(strict)
        if self.error:
            raise self.error
        reason = "not in the sources" if self.abstained else None
        return Draft(() if self.abstained else CLAIM, self.abstained, reason, attempt)


class Validator:
    """Passes from the given attempt on; 0 never passes."""

    def __init__(self, passes_at=1):
        self.passes_at = passes_at

    def validate(self, draft, context):
        passed = 0 < self.passes_at <= draft.attempt
        return Validation(passed, () if passed else ((0, ("unsupported",)),), 1.0)


@pytest.fixture(autouse=True)
def trace_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path)
    return tmp_path


def run(**stages):
    defaults = {"retriever": Retriever(), "reranker": Reranker(), "generator": Generator(), "validator": Validator()}
    return Orchestrator(**{**defaults, **stages}).run("How do I clean up an effect?")


@pytest.mark.parametrize("stages, status, branch", [
    ({}, "answered", "happy_path"),
    ({"retriever": Retriever(())}, "no_results", "empty_retrieval"),
    ({"reranker": Reranker(error=RuntimeError("down"))}, "answered", "reranker_down"),
    ({"reranker": Reranker(top_score=-2.6)}, "abstained", "low_confidence"),
    ({"generator": Generator(error=ConnectionError("down"))}, "degraded_sources_only", "generator_down"),
    ({"generator": Generator(abstained=True)}, "abstained", "model_abstained"),
    ({"validator": Validator(passes_at=2)}, "answered", "recovered_after_retry"),
    ({"validator": Validator(passes_at=0)}, "abstained", "unsupported_after_retry"),
    ({"use_reranker": False}, "answered", "happy_path"),
])
def test_each_failure_ends_in_its_branch(stages, status, branch):
    answer = run(**stages)
    assert (answer.status, answer.branch) == (status, branch)


def test_low_confidence_abstains_before_spending_a_generation():
    generator = Generator()
    run(reranker=Reranker(top_score=-2.6), generator=generator)
    assert generator.strict_flags == []


def test_score_on_the_threshold_is_answered():
    assert run(reranker=Reranker(top_score=-2.5)).status == "answered"


def test_retry_is_strict_and_happens_once():
    generator = Generator()
    run(validator=Validator(passes_at=0), generator=generator)
    assert generator.strict_flags == [False, True]


def test_withheld_answer_never_reaches_the_user():
    answer = run(validator=Validator(passes_at=0))
    assert answer.sentences == () and "withheld" in answer.notice


def test_degraded_modes_tell_the_user():
    assert "simplified retrieval" in run(reranker=Reranker(error=RuntimeError("down"))).notice
    down = run(generator=Generator(error=ConnectionError("down")))
    assert len(down.sources) == len(CANDIDATES) and "unavailable" in down.notice


def test_trace_records_the_path_and_the_error(trace_dir):
    answer = run(reranker=Reranker(error=RuntimeError("down")))
    records = [json.loads(line) for line in (trace_dir / f"{answer.trace_id}.jsonl").read_text().splitlines()]
    assert [r.get("stage") for r in records[1:]] == ["retrieve", "rerank", "fallback", "generate", "validate", "final"]
    assert records[2]["status"] == "error" and "down" in records[2]["error"]
    assert "text 1" not in json.dumps(records)  # chunk text stays out of the logs


def test_wrong_label_is_corrected_without_a_second_generation():
    pages = tuple(Candidate(f"page::{i}", "page", "Section", text, i)
                  for i, text in enumerate(["Keys identify list items.", CLAIM[0].text], 1))
    generator = Generator()  # always cites S1
    answer = run(retriever=Retriever(pages), generator=generator, validator=RealValidator())
    assert answer.sentences[0].citations == ("S2",)
    assert generator.strict_flags == [False]
