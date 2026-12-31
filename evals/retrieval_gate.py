"""Retrieval gate: measure retrieval and context on the pinned corpus and compare with the baseline.

Run from the repository root, after the index is built (see README, "Run it"):
  python -m evals.retrieval_gate                    # exit 1 when the change is rejected
  python -m evals.retrieval_gate --canaries         # also prove that the gate can fail
  python -m evals.retrieval_gate --update-baseline  # accept the current numbers as the baseline

No language model is involved, so the same code and corpus give the same numbers, and any
difference comes from the change under test. Decision record: docs/ADR-002-retrieval-gate-in-ci.md.
"""
import argparse
import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from evals.metrics import context_precision, doc_order, evidence_recall, first_relevant_rank, hit_rate, mean_reciprocal_rank
from evals.questions import load_questions
from evals.regression import compare
from react_docs_rag.defaults import CORPUS_DIR, LOW_CONFIDENCE, POOL_N, RANKING_K
from react_docs_rag.index.freshness import fingerprint
from react_docs_rag.index.validate import validate_batch
from react_docs_rag.retrieval.rerank import RerankPipeline

LOCK = Path("evals/corpus.lock.json")
BASELINE = Path("evals/baselines/retrieval.json")
OUTPUT = Path("results/ci/retrieval.json")

EXIT_REJECTED, EXIT_WRONG_CORPUS, EXIT_BLIND_GATE = 1, 2, 3


@dataclass(frozen=True)
class Config:
    pool_n: int = POOL_N
    k: int = RANKING_K
    use_bm25: bool = True
    use_reranker: bool = True
    vector_shift: int = 0  # simulates an index whose vectors no longer match their chunks


# Known-bad variants. A gate that lets one of these through is not measuring anything.
CANARIES = {
    "no_bm25": Config(use_bm25=False),
    "no_reranker": Config(use_reranker=False),
    "misaligned_index": Config(use_bm25=False, vector_shift=1),
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def corpus_version(corpus_dir: Path = CORPUS_DIR) -> str:
    """Same hash the service reports: SHA-256 over the per-page fingerprint file."""
    return hashlib.sha256(json.dumps(fingerprint(corpus_dir), indent=2).encode()).hexdigest()[:12]


def rejected_chunks(pipe) -> int:
    results = validate_batch(pipe.chunks, {c["source"] for c in pipe.chunks})
    return sum(any(issue.severity == "reject" for issue in issues) for _, issues in results)


def chunk_order(pipe, question: str, config: Config) -> np.ndarray:
    if config.use_bm25:
        return pipe.candidates(question, len(pipe.chunks))
    query = pipe.embedder.encode(question, normalize_embeddings=True)
    return np.argsort(-(np.roll(pipe.vectors, config.vector_shift, axis=0) @ query))


def select_context(pipe, question: str, order: np.ndarray, config: Config) -> tuple:
    """(chunk indices sent to the generator, top rerank logit or None)."""
    if not config.use_reranker:
        return [int(i) for i in order[:config.k]], None
    reranked = pipe.rerank(question, order[:config.pool_n])
    return [i for i, _ in reranked[:config.k]], reranked[0][1]


def measure(pipe, gold: list, out_of_scope: list, config: Config = Config()) -> dict:
    rows, precisions, weighted, top_logits = [], [], [], []
    for item in gold:
        relevant = set(item["relevant_doc_ids"])
        order = chunk_order(pipe, item["query"], config)
        context, top_logit = select_context(pipe, item["query"], order, config)
        flags = [pipe.chunks[i]["source"] in relevant for i in context]
        precisions.append(sum(flags) / config.k)
        weighted.append(context_precision(flags))
        top_logits.append(top_logit)
        rows.append({
            "query_id": item["query_id"],
            "rank": first_relevant_rank(doc_order(order, pipe.chunks), relevant),
            "relevant_in_context": sum(flags),
            "top_logit": None if top_logit is None else round(top_logit, 2),
        })

    ranks = [row["rank"] for row in rows]
    metrics = {
        "rejected_chunks": rejected_chunks(pipe),
        "hit@5": hit_rate(ranks),
        "mrr@5": mean_reciprocal_rank(ranks),
        "precision@5": float(np.mean(precisions)),
        "context_precision": float(np.mean(weighted)),
    }
    if config.use_reranker:
        metrics["gate_false_abstention"] = sum(logit < LOW_CONFIDENCE for logit in top_logits)
        metrics["gate_refused_out_of_scope"] = sum(
            select_context(pipe, o["question"], chunk_order(pipe, o["question"], config), config)[1] < LOW_CONFIDENCE
            for o in out_of_scope)
    return {"config": asdict(config), "metrics": {k: round(v, 4) for k, v in metrics.items()}, "per_query": rows}


def changed_queries(base: dict, change: dict) -> list:
    before = {row["query_id"]: row for row in base["per_query"]}
    fields = ("rank", "relevant_in_context")
    return [(before[row["query_id"]], row) for row in change["per_query"]
            if row["query_id"] in before and any(before[row["query_id"]][f] != row[f] for f in fields)]


def report(base: dict, change: dict, findings: list) -> str:
    rejected = any(f.blocks for f in findings)
    lines = [f"## Retrieval gate: {'REJECTED' if rejected else 'accepted'}\n",
             f"Corpus `{change['corpus_version']}`, {len(change['per_query'])} labelled queries, no language model.\n",
             "| Metric | Baseline | This change | Note |", "|---|---|---|---|"]
    lines += [f"| {f.metric} | {f.base:g} | {f.change:g} | {'**' + f.note + '**' if f.blocks else f.note} |"
              for f in findings]
    moved = changed_queries(base, change)
    if moved:
        lines += ["\n### Queries that moved\n", "| Query | Page rank | Relevant chunks in context |", "|---|---|---|"]
        lines += [f"| {b['query_id']} | {b['rank'] or 'miss'} -> {c['rank'] or 'miss'} "
                  f"| {b['relevant_in_context']} -> {c['relevant_in_context']} |" for b, c in moved]
    return "\n".join(lines) + "\n"


def publish(markdown: str) -> None:
    print(markdown)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(markdown + "\n")


def run_canaries(pipe, gold: list, out_of_scope: list, base: dict) -> list:
    """Names of the known-bad variants that the rule failed to reject."""
    missed, lines = [], ["### Canaries: known-bad variants the gate must reject\n",
                         "| Variant | Verdict | Blocking findings |", "|---|---|---|"]
    for name, config in CANARIES.items():
        blocking = [f for f in compare(base["metrics"], measure(pipe, gold, out_of_scope, config)["metrics"]) if f.blocks]
        if not blocking:
            missed.append(name)
        detail = ", ".join(f"{f.metric} {f.base:g} -> {f.change:g}" for f in blocking) or "none"
        lines.append(f"| {name} | {'rejected' if blocking else '**not caught**'} | {detail} |")
    publish("\n".join(lines) + "\n")
    return missed


def measure_question_set(pipe) -> dict:
    """Question set v2: reported on every run, blocking only once Orlando has reviewed it."""
    selected = load_questions()
    answerable = [{"query_id": q["id"], "query": q["question"], "relevant_doc_ids": q["relevant_pages"]}
                  for q in selected if q["answerable"]]
    run = measure(pipe, answerable, [q for q in selected if not q["answerable"]])
    found = [evidence_recall([e["quote"] for e in q["evidence"]], [hit["text"] for hit in pipe.context(q["question"])])
             for q in selected if q["answerable"]]
    run["metrics"]["evidence_in_context"] = round(float(np.mean(found)), 4)
    return {**run, "reviewed": sum(q["review"] == "ok" for q in selected), "questions": len(selected)}


def question_set_report(run: dict) -> str:
    lines = [f"### Question set v2: {run['reviewed']} of {run['questions']} reviewed, does not block\n",
             "| Metric | Value |", "|---|---|"]
    lines += [f"| {name} | {value:g} |" for name, value in run["metrics"].items()]
    missed = [row["query_id"] for row in run["per_query"] if row["rank"] is None]
    return "\n".join(lines) + f"\n\nRelevant page outside the top 5: {', '.join(missed) or 'none'}\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--canaries", action="store_true", help="also check that known-bad variants are rejected")
    parser.add_argument("--update-baseline", action="store_true", help="store this run as the new baseline")
    args = parser.parse_args()

    expected, found = load(LOCK)["corpus_version"], corpus_version()
    if found != expected:
        print(f"corpus is {found}, the labels and the baseline belong to {expected}: "
              f"check out the commit in {LOCK}", file=sys.stderr)
        return EXIT_WRONG_CORPUS

    pipe, gold, out_of_scope = RerankPipeline(), load(Path("evals/golden/gold_set.json")), load(Path("evals/golden/out_of_scope.json"))
    run = {"corpus_version": found, **measure(pipe, gold, out_of_scope), "question_set_v2": measure_question_set(pipe)}
    target = BASELINE if args.update_baseline else OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(run, indent=1) + "\n", encoding="utf-8")
    if args.update_baseline:
        print(f"baseline written to {BASELINE}")
        return 0

    base = load(BASELINE)
    findings = compare(base["metrics"], run["metrics"])
    publish(report(base, run, findings))
    publish(question_set_report(run["question_set_v2"]))
    if args.canaries and (missed := run_canaries(pipe, gold, out_of_scope, base)):
        print(f"the gate accepted known-bad variants: {missed}", file=sys.stderr)
        return EXIT_BLIND_GATE
    return EXIT_REJECTED if any(f.blocks for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
