"""The question set must stay balanced, checkable, and honest about who reviewed what."""
from collections import Counter

import pytest

from evals import questions
from evals.questions import PAGE, QUESTIONS, content_hash, load_questions, problems, render_page, review_status
from react_docs_rag.files import load_json, load_jsonl

ALL = load_json(QUESTIONS)
PAGES = {"refs": "Changing a ref does not trigger a re-render."}


def answerable(**overrides):
    return {"id": "x", "answerable": True, "relevant_pages": ["refs"], "key_facts": [["re-render", "render again"]],
            "evidence": [{"page": "refs", "quote": "does not trigger a\nre-render"}], **overrides}


def test_sixty_questions_fifteen_without_an_answer_in_both_splits():
    assert len(ALL) == 60 == len({q["id"] for q in ALL})
    assert sum(not q["answerable"] for q in ALL) == 15
    assert Counter(q["split"] for q in ALL) == {"dev": 31, "test": 29}


def test_no_question_repeats_the_first_dataset():
    known = {row["question"].lower() for row in load_jsonl("evals/pool/candidates_v1.jsonl")}
    assert not [q["question"] for q in ALL if q["question"].lower() in known]


def test_valid_evidence_has_no_problems():
    assert problems(answerable(), PAGES) == []


@pytest.mark.parametrize("question, expected", [
    (answerable(evidence=[{"page": "refs", "quote": "invented sentence"}]), "quote not in refs"),
    (answerable(key_facts=[["web worker"]]), "no page states the key fact"),
    ({"id": "x", "answerable": False, "absent_terms": ["trigger"]}, "'trigger' appears in the docs"),
])
def test_broken_evidence_is_reported(question, expected):
    assert expected in problems(question, PAGES)[0]


def test_editing_a_reviewed_question_makes_it_pending_again():
    question = answerable()
    reviews = {"x": {"decision": "ok", "content_hash": content_hash(question)}}
    assert review_status(question, reviews) == "ok"
    assert review_status(answerable(key_facts=[["other"]]), reviews) == "pending"


def test_dropped_questions_leave_the_set(monkeypatch):
    first, second = ALL[0], ALL[1]
    monkeypatch.setattr(questions, "load_reviews", lambda: {
        first["id"]: {"decision": "drop", "content_hash": content_hash(first)},
        second["id"]: {"decision": "ok", "content_hash": content_hash(second)}})
    assert first["id"] not in {q["id"] for q in load_questions()}
    assert [q["id"] for q in load_questions(reviewed_only=True)] == [second["id"]]


def test_review_page_is_up_to_date():
    assert PAGE.read_text(encoding="utf-8") == render_page(), "run: python -m evals.questions page"
