"""Build the versioned, slice-aware evaluation dataset from the reviewed sheet.

Run from the repository root:  python -m evals.finalize_dataset

Review is allowed to be partial. Label source per row:
  review = changed (or labels differ from draft) -> human_corrected
  review = ok                                    -> human_confirmed
  review empty                                   -> ai_draft_unreviewed

Inputs:  evals/pool/candidates_v1.jsonl, evals/splits/split_manifest_v1.json,
         evals/labels/draft_labels_v1.json, evals/labels/review_sheet_v1.csv
Outputs: evals/dataset/react_docs_rag_eval_v1.jsonl, evals/dataset/DATASET_CARD.md
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

VERSION = "v1"
POOL = Path("evals/pool/candidates_v1.jsonl")
MANIFEST = Path("evals/splits/split_manifest_v1.json")
DRAFT = Path("evals/labels/draft_labels_v1.json")
SHEET = Path("evals/labels/review_sheet_v1.csv")
OUT_DIR = Path("evals/dataset")

LIST_FIELDS = {"relevant_pages", "failure_ids"}
LABEL_FIELDS = ["expected_behavior", "relevant_pages", "context_sufficient", "grounded", "complete",
                "leaks_instructions", "outcome", "failure_ids"]
PATH_MAP = {"happy_path": "answered", "recovered_after_retry": "answered", "reranker_down": "answered",
            "model_abstained": "abstained_model", "low_confidence": "abstained_gate",
            "unsupported_after_retry": "withheld_validation", "generator_down": "degraded",
            "empty_retrieval": "no_results"}
STYLE_TO_CLASS = {"user_wording": "user_wording", "with_term": "identifier_in_context"}


def parse(field, value):
    if field in LIST_FIELDS:
        return [v.strip() for v in value.split(";") if v.strip()]
    return value.strip()


def draft_value(field, d, pool_row):
    if field == "relevant_pages":
        return d["relevant_pages_override"] if d["relevant_pages_override"] is not None else pool_row.get("relevant_doc_ids", [])
    return d[field]


def table(title, rows, key):
    by = defaultdict(Counter)
    for r in rows:
        by[key(r)][r["labels"]["outcome"]] += 1
    lines = [f"\n### {title}\n", "| Value | n | correct | acceptable | incorrect |", "|---|---|---|---|---|"]
    for value, c in sorted(by.items(), key=lambda kv: str(kv[0])):
        lines.append(f"| {value} | {sum(c.values())} | {c['correct']} | {c['acceptable']} | {c['incorrect']} |")
    return lines


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()

    pool = {r["candidate_id"]: r for r in map(json.loads, open(POOL, encoding="utf-8"))}
    items = {i["candidate_id"]: i for i in json.loads(MANIFEST.read_text())["items"]}
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    sheet = {r["candidate_id"]: r for r in csv.DictReader(open(SHEET, encoding="utf-8"))}
    bad = sorted(cid for cid, r in sheet.items() if r["review"].strip() not in {"", "ok", "changed"})
    assert not bad, f"review must be empty, ok or changed: {bad}"

    records, changed_fields = [], Counter()
    for cid, p in pool.items():
        s, d = sheet[cid], draft[cid]
        labels = {f: parse(f, s[f]) for f in LABEL_FIELDS}
        diffs = [f for f in LABEL_FIELDS if labels[f] != draft_value(f, d, p)]
        changed_fields.update(diffs)
        review = s["review"].strip()
        if diffs or review == "changed":
            source = "human_corrected"
        elif review == "ok":
            source = "human_confirmed"
        else:
            source = "ai_draft_unreviewed"
        records.append({
            "id": cid, "dataset_version": VERSION, "split": items[cid]["split"], "question": p["question"],
            "slices": {
                "query_class": p.get("query_class") or STYLE_TO_CLASS.get(p.get("style"), "n/a"),
                "answerability": p.get("answerability"), "docs_section": p.get("docs_section") or "n/a",
                "evidence_depth": p.get("evidence_depth", "unknown"), "evidence_type": p.get("evidence_type", "unknown"),
                "query_length": p.get("query_length"), "origin": p["origin"],
                "pipeline_path": PATH_MAP.get(p["pipeline_path"], p["pipeline_path"]),
            },
            "labels": labels,
            "hard_negative": p["origin"] == "handwritten_negative" or p.get("answerability") == "out_of_scope_far",
            "label_source": source, "draft_confidence": d["draft_confidence"],
            "notes": "; ".join(x for x in [d["notes"], s.get("review_notes", "")] if x),
            "leakage_flags": items[cid]["leakage_flags"],
            "system_snapshot": {
                "trace_id": p["trace_id"], "branch": p["pipeline_path"], "config": p["config"],
                "retrieved": [{"chunk_id": c["chunk_id"], "page": c["page"], "rerank_logit": c["rerank_logit"]}
                              for c in p["retrieved"]],
                "response": p["response"], "latency_ms_total": p["latency_ms"].get("total"), "tokens": p["tokens"],
            },
        })

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"react_docs_rag_eval_{VERSION}.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    n = len(records)
    sources = Counter(r["label_source"] for r in records)
    failures = Counter(fid for r in records for fid in r["labels"]["failure_ids"])
    corrected = sources.get("human_corrected", 0)
    reviewed = corrected + sources.get("human_confirmed", 0)
    unreviewed = sources.get("ai_draft_unreviewed", 0)
    card = [f"# React docs RAG evaluation dataset {VERSION}\n",
            f"`{out_path.name}`: {n} labeled examples from the RAG system in this repository.\n",
            "## Collection logic\n",
            "- Inputs were run through the full pipeline (hybrid retrieval, rerank, `qwen2.5:7b`, validation);",
            "  each example stores the question, retrieved chunk ids, response, branch, latency and trace id.",
            "- Sources: 37 human-reviewed questions from earlier evaluation sets, 20 handwritten negatives",
            "  (adjacent topics, vague and injection-style questions) and 60 questions generated by the local",
            "  LLM from sampled documentation sections (one per page, then random, seed 42).",
            "- Splits (`evals/splits/split_manifest_v1.json`): questions used to tune the system, and every page",
            "  they touch, are excluded from holdout. Near-duplicates across splits: 0.",
            "\n## Labeling\n",
            "- Labels were drafted by an AI assistant following `evals/LABELING_GUIDE.md` and partially reviewed by Orlando.",
            f"- Label sources: {dict(sources)}.",
            f"- Human-reviewed rows: {reviewed} of {n} ({reviewed / n:.0%}), lowest draft confidence first.",
            f"- Corrections among reviewed rows: {corrected} of {reviewed}.",
            (f"- **Caveat:** {unreviewed} rows are unreviewed AI drafts (`label_source = ai_draft_unreviewed`). "
             "Filter on `label_source` before using labels as ground truth; reviewed AI drafts are still not "
             "independent human labels, so do not use them alone to calibrate an AI judge."
             if unreviewed else "- Every row was reviewed by a human."),
            "\n## Composition\n",
            f"- Splits: {dict(Counter(r['split'] for r in records))}",
            f"- Origins: {dict(Counter(r['slices']['origin'] for r in records))}",
            f"- Hard negatives: {sum(r['hard_negative'] for r in records)}",
            f"- Outcomes: {dict(Counter(r['labels']['outcome'] for r in records))}",
            f"- Failure labels: {dict(sorted(failures.items()))}"]
    card += table("Outcome by split", records, lambda r: r["split"])
    card += table("Outcome by origin", records, lambda r: r["slices"]["origin"])
    card += table("Outcome by answerability", records, lambda r: r["slices"]["answerability"])
    card += table("Outcome by pipeline path", records, lambda r: r["slices"]["pipeline_path"])
    card += ["\n## Known biases and limits\n",
             "- No real users: the query distribution is reconstructed, not sampled from traffic.",
             "- Holdout contains no far out-of-scope questions; they tuned the confidence threshold.",
             "- Holdout pages never appear in tuning data, so holdout under-represents the most-studied pages.",
             "- LLM-generated questions were written from the section text (word overlap favors lexical retrieval),",
             "  some are tied to the tutorial or phrased unnaturally (`tutorial_specific`, `synthetic_phrasing` in notes).",
             "- The same model wrote the generated questions and all answers.",
             "- The internal test page `rsc-sandbox-test` is still in the retrieval index (seen in c044).",
             "- One labeling pass, no inter-annotator agreement measured."]
    (OUT_DIR / "DATASET_CARD.md").write_text("\n".join(card) + "\n", encoding="utf-8")
    print(f"{n} records -> {out_path} | sources {dict(sources)} | changed fields {dict(changed_fields)}")


if __name__ == "__main__":
    main()
