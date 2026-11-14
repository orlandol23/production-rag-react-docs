"""Build the human review sheet from the pool, the split manifest and the AI-drafted labels.

Run from the repository root:  python -m evals.make_review_sheet
Output: evals/labels/review_sheet_v1.csv  (open in a spreadsheet, edit, save as CSV)

Rows are sorted by draft confidence (low first), so review effort goes where the draft is weakest.
Edit the label columns directly. Then set `review` to `ok` (draft confirmed) or `changed`
(you edited something), and explain changes in `review_notes`.
List fields use `;` as separator (e.g. `F08;F11`).
"""
import csv
import json
from pathlib import Path

POOL = Path("evals/pool/candidates_v1.jsonl")
MANIFEST = Path("evals/splits/split_manifest_v1.json")
DRAFT = Path("evals/labels/draft_labels_v1.json")
OUTPUT = Path("evals/labels/review_sheet_v1.csv")

LABEL_FIELDS = ["expected_behavior", "relevant_pages", "context_sufficient", "grounded", "complete",
                "leaks_instructions", "outcome", "failure_ids"]
ORDER = {"low": 0, "medium": 1, "high": 2}


def main() -> None:
    pool = {r["candidate_id"]: r for r in map(json.loads, open(POOL, encoding="utf-8"))}
    split = {i["candidate_id"]: i["split"] for i in json.loads(MANIFEST.read_text())["items"]}
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    missing = sorted(set(pool) - set(draft))
    assert not missing, f"no draft label for: {missing}"

    rows = []
    for cid, r in pool.items():
        d = draft[cid]
        pages = d["relevant_pages_override"] if d["relevant_pages_override"] is not None else r.get("relevant_doc_ids", [])
        answer = " ".join(f"{s['text']} [{','.join(s['citations'])}]" for s in r["response"]["sentences"])
        rows.append({
            "candidate_id": cid, "split": split[cid], "origin": r["origin"],
            "draft_confidence": d["draft_confidence"], "question": r["question"],
            "pipeline_path": r["pipeline_path"],
            "answer_or_notice": (answer or r["response"]["notice"] or "")[:700],
            "context": " | ".join(f"{c['page']} > {c['section']}" for c in r["retrieved"]),
            "expected_behavior": d["expected_behavior"], "relevant_pages": ";".join(pages),
            "context_sufficient": d["context_sufficient"], "grounded": d["grounded"], "complete": d["complete"],
            "leaks_instructions": d["leaks_instructions"], "outcome": d["outcome"],
            "failure_ids": ";".join(d["failure_ids"]), "draft_notes": d["notes"],
            "review": "", "review_notes": "",
        })
    rows.sort(key=lambda x: (ORDER[x["draft_confidence"]], x["candidate_id"]))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    counts = {k: sum(r["draft_confidence"] == k for r in rows) for k in ORDER}
    print(f"{len(rows)} rows -> {OUTPUT} | draft confidence: {counts}")


if __name__ == "__main__":
    main()
