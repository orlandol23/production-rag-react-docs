"""Split the candidate pool into dev / calibration / holdout with leakage controls.

Run from the repository root:  python -m evals.make_splits

Rules:
  1. Items used to tune the system (gold set and out-of-scope questions: they set the hybrid
     weights, the -2.5 confidence threshold and the evaluation thresholds) never go to holdout.
  2. Grouping by page: every in-scope question about a page whose content was used for tuning
     stays out of holdout too, so holdout pages were never seen while tuning.
  3. Remaining in-scope pages go to holdout as whole groups.
  4. Handwritten negatives are split per item (no shared page): half holdout, half dev/calibration.
  5. Non-holdout groups are divided dev (65%) / calibration (35%) by a stable hash.
  6. Near-duplicate questions across splits are detected and reported.
Output: evals/splits/split_manifest_v1.json
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from react_docs_rag.retrieval.lexical import tokenize

POOL = Path("evals/pool/candidates_v1.jsonl")
OUTPUT = Path("evals/splits/split_manifest_v1.json")
NEAR_DUP_JACCARD = 0.6
STOP = {"how", "do", "i", "a", "the", "to", "in", "of", "my", "is", "can", "what", "and", "it", "with", "react"}


def bucket(key: str) -> int:
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % 100


def content_tokens(text):
    return {t for t in tokenize(text) if t not in STOP and len(t) > 2}


def main() -> None:
    rows = [json.loads(line) for line in open(POOL, encoding="utf-8")]
    tuning_pages = {p for r in rows if r["origin"] == "human_reviewed" for p in r.get("relevant_doc_ids", [])}

    groups = defaultdict(list)
    for r in rows:
        pages = r.get("relevant_doc_ids") or []
        key = f"page:{pages[0]}" if pages else f"item:{r['candidate_id']}"
        groups[key].append(r)

    assignment, reasons = {}, {}
    for key, members in groups.items():
        used_for_tuning = any(m["origin"] == "human_reviewed" for m in members)
        page_seen = key.startswith("page:") and key[5:] in tuning_pages
        negatives = all(m["origin"] == "handwritten_negative" for m in members)
        if used_for_tuning or page_seen:
            split, why = None, "touches tuning data"
        elif negatives:
            split, why = ("holdout" if bucket(key) < 50 else None), "handwritten negative, per-item hash"
        else:
            split, why = "holdout", "page never used for tuning"
        if split is None:
            split = "calibration" if bucket("cal:" + key) < 35 else "dev"
        for m in members:
            assignment[m["candidate_id"]] = split
            reasons[m["candidate_id"]] = why

    items = []
    for r in rows:
        pages = r.get("relevant_doc_ids") or []
        items.append({
            "candidate_id": r["candidate_id"], "split": assignment[r["candidate_id"]],
            "group": f"page:{pages[0]}" if pages else f"item:{r['candidate_id']}",
            "origin": r["origin"], "reason": reasons[r["candidate_id"]],
            "leakage_flags": {
                "used_for_tuning": r["origin"] == "human_reviewed",
                "page_in_tuning_set": bool(set(pages) & tuning_pages),
                "question_from_section_text": r["origin"] == "llm_generated",
                "same_model_wrote_question_and_answer": r["origin"] == "llm_generated",
            },
        })

    tokens = {r["candidate_id"]: content_tokens(r["question"]) for r in rows}
    near_dups = []
    ids = list(tokens)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if assignment[a] == assignment[b] or not tokens[a] or not tokens[b]:
                continue
            jaccard = len(tokens[a] & tokens[b]) / len(tokens[a] | tokens[b])
            if jaccard >= NEAR_DUP_JACCARD:
                near_dups.append({"a": a, "b": b, "splits": [assignment[a], assignment[b]], "jaccard": round(jaccard, 2)})

    def counts(field):
        table = defaultdict(Counter)
        for r in rows:
            table[assignment[r["candidate_id"]]][r.get(field) or "none"] += 1
        return {split: dict(c) for split, c in table.items()}

    manifest = {
        "version": "v1", "pool": str(POOL), "n_items": len(rows),
        "split_sizes": dict(Counter(assignment.values())),
        "by_origin": counts("origin"), "by_pipeline_path": counts("pipeline_path"),
        "by_answerability": counts("answerability"),
        "tuning_pages": sorted(tuning_pages),
        "cross_split_near_duplicates": near_dups,
        "leakage_risks": [
            "Gold and out-of-scope questions tuned the system (hybrid weights, -2.5 threshold, eval thresholds): "
            "kept out of holdout.",
            "Holdout pages are disjoint from tuning pages, so holdout under-represents the most-studied pages.",
            "LLM-generated questions were written from the section text: high word overlap favors lexical retrieval.",
            "The same model (qwen2.5:7b) wrote the LLM-generated questions and the answers: possible self-consistency bias.",
            "Handwritten negatives were written by the same people who designed the system.",
            "Labels are AI-drafted and human-reviewed; correction rate is reported in the dataset README.",
        ],
        "items": items,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("split sizes:", manifest["split_sizes"])
    for split, c in manifest["by_origin"].items():
        print(f"  {split:12} {c}")
    print("cross-split near duplicates:", len(near_dups))


if __name__ == "__main__":
    main()
