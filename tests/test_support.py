"""Supported and unsupported outputs, with one test per failure rule."""
import pytest

from react_docs_rag.generation.support import blocking_issues, check_answer, check_sentence, correct_citation

SOURCES = {
    "S1": {"text": "Some Effects need to clean up. Return a cleanup function from your Effect "
                   "so React can disconnect from the chat server."},
    "S2": {"text": "flushSync forces React to update the DOM synchronously after the wrapped code runs."},
}


def issues(text, citations):
    return check_sentence({"text": text, "citations": citations}, SOURCES)


def test_supported_sentence_passes():
    assert issues("Return a cleanup function from your Effect to disconnect from the chat server.", ["S1"]) == []


def test_missing_citation():
    assert "missing_citation" in issues("Return a cleanup function from your Effect.", [])


def test_invalid_citation_label():
    assert "invalid_citation" in issues("Return a cleanup function from your Effect.", ["S7"])


def test_unsupported_invented_fact():
    found = issues("Effects run inside a Web Worker thread managed by the browser scheduler.", ["S1"])
    assert "unsupported" in found


def test_citation_mismatch_points_to_wrong_source():
    found = issues("flushSync forces React to update the DOM synchronously.", ["S1"])
    assert "citation_mismatch" in found


def test_overstatement_absolute_not_in_source():
    found = issues("You must always return a cleanup function from your Effect.", ["S1"])
    assert "overstatement" in found


def test_abstention_conflict_answer_with_abstain_flag():
    result = {"question": "q", "abstained": True, "abstain_reason": "missing",
              "answer_sentences": [{"text": "Return a cleanup function.", "citations": ["S1"]}],
              "sources": SOURCES}
    assert "abstention_conflict" in check_answer(result)["answer_issues"]


def test_clean_abstention_passes():
    result = {"question": "q", "abstained": True, "abstain_reason": "not in sources",
              "answer_sentences": [], "sources": SOURCES}
    assert check_answer(result)["passed"]


@pytest.mark.parametrize("citations", [["S1"], [], ["S7"]])
def test_right_claim_with_the_wrong_label_gets_the_source_that_states_it(citations):
    claim = {"text": "flushSync forces React to update the DOM synchronously.", "citations": citations}
    corrected = correct_citation(claim, SOURCES)
    assert corrected["citations"] == ["S2"] and not blocking_issues(corrected, SOURCES)


def test_correction_leaves_good_citations_and_invented_claims_alone():
    good = {"text": "Return a cleanup function from your Effect.", "citations": ["S1"]}
    invented = {"text": "Effects run inside a Web Worker thread managed by the browser scheduler.", "citations": ["S1"]}
    assert correct_citation(good, SOURCES) is good
    assert correct_citation(invented, SOURCES) is invented


def test_correction_needs_one_source_that_states_the_claim_not_a_mix():
    mixed = {"text": "flushSync wrapped code disconnect chat server cleanup", "citations": []}
    assert correct_citation(mixed, SOURCES) is mixed
