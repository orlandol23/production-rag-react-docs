"""Widening a chunk must stay inside its section and never send the same passage twice."""
import pytest

from react_docs_rag.pipeline.contracts import Candidate, Context
from react_docs_rag.retrieval.neighbours import NeighbourExpander

PAGE = "Intro text. First part. Second part. Third part. Other section."
TEXTS = ["Intro text.", "First part.", "Second part.", "Third part.", "Other section."]
CHUNKS = [{"chunk_id": f"p::{i}", "source": "p", "section": section, "text": text, "start_char": PAGE.index(text)}
          for i, (text, section) in enumerate(zip(TEXTS, ["intro", "main", "main", "main", "other"]))]


def widen(*ids):
    sources = tuple(Candidate(f"p::{i}", "p", CHUNKS[i]["section"], CHUNKS[i]["text"], rank, 1.0)
                    for rank, i in enumerate(ids, 1))
    context = Context("q", sources, reranked=True, top_score=1.0)
    return [(c.chunk_id, c.text) for c in NeighbourExpander(CHUNKS, {"p": PAGE}).expand(context).sources]


@pytest.mark.parametrize("ids, expected", [
    ((2,), [("p::2", "First part. Second part. Third part.")]),
    ((1,), [("p::1", "First part. Second part.")]),
    ((4,), [("p::4", "Other section.")]),
    ((2, 1, 4), [("p::2", "First part. Second part. Third part."), ("p::4", "Other section.")]),
])
def test_expansion_stays_in_the_section_and_sends_no_text_twice(ids, expected):
    assert widen(*ids) == expected
