from evals.export_traces import to_trace

SEARCH = [{"chunk_id": "refs::1", "section": "Refs", "dense_rank": 1, "bm25_rank": None, "fused_rank": 1, "rerank_logit": 1.5},
          {"chunk_id": "state::2", "section": "State", "dense_rank": 7, "bm25_rank": 2, "fused_rank": 2, "rerank_logit": 6.0}]
SOURCE = {"label": "S1", "chunk_id": "state::2", "page": "state", "section": "State",
          "text": "Setting state requests a new render.", "rerank_logit": 6.0}
RECORDED = {"id": "q", "question": "?", "status": "answered", "branch": "recovered_after_retry", "notice": None,
            "answerable": True, "search": SEARCH, "sources": [SOURCE], "stages": [], "tokens": [],
            "drafts": [[{"text": "The scheduler uses a web worker.", "citations": ["S1"]}],
                       [{"text": "Setting state requests a new render.", "citations": ["S1"]}]]}


def test_candidates_carry_every_rank_and_who_was_kept():
    refs, state = to_trace(RECORDED)["candidates"]
    assert (refs["fusedRank"], refs["finalRank"], refs["keywordRank"], refs["kept"]) == (1, 2, None, False)
    assert (state["denseRank"], state["finalRank"], state["kept"]) == (7, 1, True)


def test_each_draft_carries_the_verdict_of_the_real_support_check():
    rejected, accepted = to_trace(RECORDED)["drafts"]
    assert rejected[0]["issues"] == ["unsupported"]
    assert accepted[0]["issues"] == [] and accepted[0]["coverage"] == 1.0


def test_gate_shows_the_best_score():
    assert to_trace(RECORDED)["gate"] == {"score": 6.0, "threshold": -2.5}


def test_a_corrected_citation_keeps_what_the_model_first_cited():
    other = {**SOURCE, "label": "S2", "chunk_id": "refs::1", "text": "A ref holds a value between renders."}
    draft = [{"text": "Setting state requests a new render.", "citations": ["S2"]}]
    sentence = to_trace({**RECORDED, "sources": [SOURCE, other], "drafts": [draft]})["drafts"][0][0]
    assert (sentence["citations"], sentence["firstCitations"], sentence["issues"]) == (["S1"], ["S2"], [])
