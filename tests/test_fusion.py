import numpy as np

from react_docs_rag.retrieval.fusion import rrf, weighted


def test_agreement_beats_a_single_vote():
    dense, lexical = np.array([0.9, 0.8, 0.1]), np.array([0.0, 7.0, 3.0])
    assert np.argmax(rrf(dense, lexical)) == 1


def test_chunk_without_lexical_match_gets_no_lexical_vote():
    fused = rrf(np.array([0.9, 0.1]), np.array([0.0, 0.0]))
    assert np.allclose(fused, [1 / 61, 1 / 62])


def test_weighted_extremes_are_the_single_modes():
    dense, lexical = np.array([0.9, 0.1]), np.array([1.0, 50.0])
    assert np.argmax(weighted(dense, lexical, 1.0)) == 0
    assert np.argmax(weighted(dense, lexical, 0.0)) == 1
