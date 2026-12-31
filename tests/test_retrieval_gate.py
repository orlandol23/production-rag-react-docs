"""The gate must reject a worse retriever, accept an equal one and tell noise from loss."""
import json
from pathlib import Path

import numpy as np

from evals.metrics import context_precision, doc_order, first_relevant_rank, hit_rate, mean_reciprocal_rank
from evals.regression import MARGIN, assess, compare
from evals.retrieval_gate import CANARIES, Config, changed_queries, measure, report

RUNS = Path("results/runs")


class FakeEncoder:
    """Turns "topic 3" into the unit vector of topic 3."""

    def encode(self, text, normalize_embeddings=True):
        return np.eye(8)[int(text.split()[-1])]


class FakePipe:
    """Eight pages with one chunk each. Vectors, lexical order and reranker all agree on the right page."""

    def __init__(self):
        self.chunks = [{"chunk_id": f"page-{i}::0", "source": f"page-{i}", "title": "Page", "section": "Section",
                        "strategy": "structure", "text": f"topic {i}", "content_type": "prose",
                        "start_char": 0, "n_tokens": 50} for i in range(8)]
        self.vectors, self.embedder = np.eye(8), FakeEncoder()

    def candidates(self, query, n):
        return np.argsort(-(self.vectors @ self.embedder.encode(query)), kind="stable")[:n]

    def rerank(self, query, indices):
        target = int(query.split()[-1])
        return sorted(((int(i), 5.0 if i == target else -9.0) for i in indices), key=lambda pair: -pair[1])


GOLD = [{"query_id": f"q{i}", "query": f"topic {i}", "relevant_doc_ids": [f"page-{i}"]} for i in range(1, 8)]
OUT_OF_SCOPE = [{"query_id": "oos", "question": "topic 0"}]


def blocking(base, change):
    return {f.metric for f in compare(base, change) if f.blocks}


def stored(name):
    return json.loads((RUNS / f"{name}.json").read_text(encoding="utf-8"))["metrics"]


def test_metrics_on_a_known_ranking():
    chunks = [{"source": s} for s in ["a", "a", "b", "c"]]
    pages = doc_order([1, 0, 2, 3], chunks)
    assert pages == ["a", "b", "c"]
    assert first_relevant_rank(pages, {"c"}) == 3
    assert first_relevant_rank(pages, {"c"}, cutoff=2) is None
    assert hit_rate([1, None]) == 0.5
    assert mean_reciprocal_rank([1, 2, None]) == 0.5
    assert context_precision([True, False, True]) == (1 + 2 / 3) / 2
    assert context_precision([False, False]) == 0.0


def test_equal_run_is_accepted():
    run = measure(FakePipe(), GOLD, OUT_OF_SCOPE)
    assert run["metrics"]["hit@5"] == 1.0
    assert blocking(run["metrics"], run["metrics"]) == set()


def test_misaligned_index_is_rejected():
    pipe = FakePipe()
    good = measure(pipe, GOLD, OUT_OF_SCOPE)
    bad = measure(pipe, GOLD, OUT_OF_SCOPE, CANARIES["misaligned_index"])
    assert "mrr@5" in blocking(good["metrics"], bad["metrics"])


def test_chunk_over_the_model_limit_is_rejected():
    pipe = FakePipe()
    good = measure(pipe, GOLD, OUT_OF_SCOPE)
    pipe.chunks[0]["n_tokens"] = 300
    assert blocking(good["metrics"], measure(pipe, GOLD, OUT_OF_SCOPE)["metrics"]) == {"rejected_chunks"}


def test_report_names_the_queries_that_moved():
    pipe = FakePipe()
    good = {"corpus_version": "x", **measure(pipe, GOLD, OUT_OF_SCOPE)}
    bad = {"corpus_version": "x", **measure(pipe, GOLD, OUT_OF_SCOPE, Config(use_bm25=False, vector_shift=1))}
    text = report(good, bad, compare(good["metrics"], bad["metrics"]))
    assert "REJECTED" in text and "| q1 |" in text
    assert changed_queries(good, good) == []


def test_losing_one_query_out_of_32_blocks():
    assert assess("hit@5", 30 / 32, 29 / 32).blocks


def test_drop_inside_the_margin_is_reported_but_does_not_block():
    finding = assess("context_precision", 0.674, 0.674 - MARGIN / 2)
    assert not finding.blocks and finding.note == "lower, within margin"


def test_still_failing_metric_may_improve_but_not_get_worse():
    assert not assess("key_fact_coverage", 0.583, 0.650).blocks
    assert assess("key_fact_coverage", 0.583, 0.550).blocks


def test_past_decisions_still_hold_under_the_margin():
    baseline = stored("baseline")
    assert blocking(baseline, stored("no_rerank")) == {"precision@5", "faithfulness", "false_abstention"}
    assert blocking(baseline, stored("lean")) == {"false_abstention"}
