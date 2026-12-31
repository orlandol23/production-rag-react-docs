"""Scoring recorded answers must need no model and must not reward an answer nobody received."""
import json

from evals import answers
from evals.answers import RECORDINGS, comparison, paired_interval, replay, score, summarize
from evals.metrics import evidence_recall
from experiments import context_size
from react_docs_rag.files import load_jsonl
from react_docs_rag.pipeline import orchestrator, tracing

QUESTION = {"id": "q", "split": "dev", "answerable": True, "key_facts": [["null"], ["render nothing", "hide"]]}
SOURCE = {"label": "S1", "chunk_id": "p::1", "page": "p", "section": "", "rerank_logit": 5, "text": "In this case, you can return null to render nothing."}


def recorded(text="Return null to render nothing.", status="answered", citations=("S1",)):
    draft = [{"text": text, "citations": list(citations)}]
    return {"id": "q", "question": "?", "status": status, "branch": "happy_path", "drafts": [draft],
            "sources": [SOURCE], "stages": [], "tokens": [], "search": [{"chunk_id": "p::1", "section": "", "fused_rank": 1, "rerank_logit": 5}],
            "sentences": draft if status == "answered" else []}


def test_complete_and_supported_answer():
    row = score(recorded(), QUESTION)
    assert (row["coverage"], row["supported"], row["dangling"]) == (1.0, 1.0, 0)


def test_withheld_answer_scores_zero_coverage_but_its_draft_is_still_checked():
    row = score(recorded(status="abstained"), QUESTION)
    assert row["coverage"] == 0.0 and row["supported"] == 1.0


def test_unsupported_and_dangling_sentences_are_counted():
    row = score(recorded("The browser scheduler hides components inside a worker thread:"), QUESTION)
    assert row["supported"] == 0.0 and row["dangling"] == 1


def test_refusing_an_unanswerable_question_counts_as_right():
    rows = {"a": score(recorded(), QUESTION),
            "b": score({**recorded(status="abstained"), "id": "b", "drafts": []}, {"id": "b", "answerable": False})}
    summary = summarize(rows)
    assert summary["unanswerable, refused"] == "1/1" and summary["answerable, answered"] == "1/1"


def test_interval_covers_zero_when_nothing_changed():
    rows = {str(i): {"coverage": i % 2} for i in range(10)}
    assert paired_interval(rows, rows) == (0.0, 0.0, 0.0)


def test_comparison_reads_recordings_from_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(answers, "RECORDINGS", tmp_path)
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path / "traces")
    monkeypatch.setattr(answers, "labelled_questions", lambda: [QUESTION])
    monkeypatch.setattr(answers, "summarize", lambda rows: {"key-fact coverage": rows["q"]["coverage"]})
    (tmp_path / "old.jsonl").write_text(json.dumps(recorded("Return null.")) + "\n")
    (tmp_path / "new.jsonl").write_text(json.dumps(recorded()) + "\n")
    assert "Coverage difference: +0.500" in comparison("old", "new", "dev")


def test_evidence_ignores_line_breaks_and_counts_partial_finds():
    assert evidence_recall(["return null", "never written"], ["you can return\nnull here"]) == 0.5


def test_context_size_reports_evidence_and_its_price():
    questions = [{"id": "a", "evidence": [{"quote": "return null"}]}, {"id": "b", "evidence": [{"quote": "missing"}]}]
    contexts = {"a": ["you can return null", "extra words here"], "b": ["one two"]}
    result = context_size.measure(contexts, questions, lambda text: len(text.split()))
    assert result == {"evidence": 0.5, "median_tokens": 4}


def test_replay_without_the_new_rule_returns_exactly_what_was_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(tracing, "TRACE_DIR", tmp_path)
    monkeypatch.setattr(orchestrator, "correct_citations", lambda draft, context: draft)
    files = sorted(RECORDINGS.glob("*.jsonl"))
    assert files
    for path in files:
        for original in load_jsonl(path):
            assert replay(original) == original, (path.stem, original["id"])
