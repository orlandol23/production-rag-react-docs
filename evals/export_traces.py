"""Export recorded answers to the trace viewer in web/.

Usage: python -m evals.export_traces --variant <name of a file in results/answers/>
Output: web/src/traces/<question id>.json, one file per question, and web/src/traces/index.json

The support check runs here, in the same Python code the pipeline uses, so the page shows the real
verdict of each sentence instead of a second implementation of it. Recordings go through `replay`
first: the page shows what the current rules deliver from the recorded drafts.
"""
import argparse
import json
from pathlib import Path

from evals.answers import RECORDINGS, replay
from react_docs_rag.defaults import LOW_CONFIDENCE
from react_docs_rag.files import load_jsonl
from react_docs_rag.generation.support import SUPPORT_THRESHOLD, blocking_issues, correct_citation, coverage

TRACES = Path("web/src/traces")


def check(sentence: dict, sources: dict) -> dict:
    corrected = correct_citation(sentence, sources)
    cited = [sources[label]["text"] for label in corrected["citations"] if label in sources]
    return {**corrected, "coverage": round(coverage(sentence["text"], cited), 2),
            "issues": sorted(blocking_issues(corrected, sources)),
            "firstCitations": None if corrected is sentence else sentence["citations"]}


def candidates(search: list, kept_ids: set) -> list:
    reranked = sorted(search, key=lambda c: -c["rerank_logit"])
    rank = {c["chunk_id"]: i for i, c in enumerate(reranked, 1)}
    return [{"id": c["chunk_id"], "page": c["chunk_id"].split("::")[0], "section": c["section"],
             "denseRank": c["dense_rank"], "keywordRank": c["bm25_rank"], "fusedRank": c["fused_rank"],
             "finalRank": rank[c["chunk_id"]], "score": c["rerank_logit"], "kept": c["chunk_id"] in kept_ids}
            for c in search]


def to_trace(recorded: dict) -> dict:
    sources = {s["label"]: s for s in recorded["sources"]}
    drafts = [[check(sentence, sources) for sentence in draft] for draft in recorded["drafts"]]
    return {
        "id": recorded["id"], "question": recorded["question"], "status": recorded["status"],
        "branch": recorded["branch"], "notice": recorded["notice"], "answerable": recorded["answerable"],
        "candidates": candidates(recorded["search"], {s["chunk_id"] for s in recorded["sources"]}),
        "gate": {"score": max(c["rerank_logit"] for c in recorded["search"]), "threshold": LOW_CONFIDENCE},
        "sources": [{"label": s["label"], "page": s["page"], "section": s["section"], "text": s["text"],
                     "id": s["chunk_id"]} for s in recorded["sources"]],
        "drafts": drafts, "supportThreshold": SUPPORT_THRESHOLD,
        "stages": recorded["stages"], "tokens": recorded["tokens"],
    }


def write(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", required=True)
    parser.add_argument("--questions", nargs="+", required=True, help="question ids, in the order of the menu")
    args = parser.parse_args()
    recorded = {r["id"]: replay(r) for r in load_jsonl(RECORDINGS / f"{args.variant}.jsonl")}
    TRACES.mkdir(parents=True, exist_ok=True)
    for stale in TRACES.glob("*.json"):
        stale.unlink()
    traces = [to_trace(recorded[question_id]) for question_id in args.questions]
    for trace in traces:
        write(TRACES / f"{trace['id']}.json", trace)
    write(TRACES / "index.json", [{key: t[key] for key in ("id", "question", "status", "branch")} for t in traces])
    print(f"{len(traces)} traces -> {TRACES}")


if __name__ == "__main__":
    main()
