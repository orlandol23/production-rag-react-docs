"""Validate chunk records before they are embedded.

Each check returns an Issue with a severity:
  reject -> the record must not reach the index (broken grounding or truncation)
  flag   -> the record is allowed but suspicious; review it

Usage: python validate_chunks.py   (exits 1 if any strategy has rejected records)
Output: results/validation_report.md
"""
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

DATA = Path("data")
RESULTS = Path("results")
STRATEGIES = ["fixed", "recursive", "structure"]

REQUIRED_TEXT_FIELDS = ["chunk_id", "source", "title", "section", "strategy", "text"]
CONTENT_TYPES = {"prose", "mixed", "code"}
MODEL_CONTENT_LIMIT = 254  # all-MiniLM-L6-v2: 256 minus [CLS] and [SEP]
MIN_TOKENS = 8             # below this a chunk is usually a heading alone


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # "reject" | "flag"
    message: str


def validate_record(record: dict, known_sources: set) -> list:
    issues = []

    for field in REQUIRED_TEXT_FIELDS:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            issues.append(Issue("missing_field", "reject", f"'{field}' is missing or empty"))

    source = record.get("source")
    if isinstance(source, str) and source.strip() and source not in known_sources:
        issues.append(Issue("unknown_source", "reject", f"source '{source}' is not in the corpus"))

    if record.get("content_type") not in CONTENT_TYPES:
        issues.append(Issue("bad_content_type", "reject",
                            f"content_type '{record.get('content_type')}' not in {sorted(CONTENT_TYPES)}"))

    start = record.get("start_char")
    if not isinstance(start, int) or start < 0:
        issues.append(Issue("bad_offset", "reject", f"start_char '{start}' is not a valid offset"))

    tokens = record.get("n_tokens")
    if not isinstance(tokens, int):
        issues.append(Issue("missing_tokens", "reject", "n_tokens is missing"))
    elif tokens > MODEL_CONTENT_LIMIT:
        issues.append(Issue("over_model_limit", "reject",
                            f"{tokens} tokens > {MODEL_CONTENT_LIMIT}: would be silently truncated"))
    elif tokens < MIN_TOKENS:
        issues.append(Issue("too_small", "flag", f"{tokens} tokens: likely a heading with no content"))

    return issues


def validate_batch(records: list, known_sources: set) -> list:
    """Return (record, issues) pairs, including batch-level duplicate ids."""
    id_counts = Counter(r.get("chunk_id") for r in records)
    results = []
    for record in records:
        issues = validate_record(record, known_sources)
        if id_counts[record.get("chunk_id")] > 1:
            issues.append(Issue("duplicate_id", "reject", f"chunk_id '{record.get('chunk_id')}' repeats"))
        results.append((record, issues))
    return results


def main() -> int:
    known_sources = {json.loads(line)["doc_id"] for line in open(DATA / "docs.jsonl", encoding="utf-8")}
    lines = ["# Chunk validation report\n",
             f"Reject: breaks grounding or exceeds {MODEL_CONTENT_LIMIT} tokens. "
             f"Flag: under {MIN_TOKENS} tokens.\n",
             "| Strategy | Records | Rejected | Flagged | Issue codes |", "|---|---|---|---|---|"]
    examples, any_rejected = [], False

    for strategy in STRATEGIES:
        records = [json.loads(line) for line in open(DATA / "chunks" / f"{strategy}.jsonl", encoding="utf-8")]
        results = validate_batch(records, known_sources)
        rejected = [(r, i) for r, i in results if any(x.severity == "reject" for x in i)]
        flagged = [(r, i) for r, i in results if i and not any(x.severity == "reject" for x in i)]
        codes = Counter(x.code for _, issues in results for x in issues)
        any_rejected |= bool(rejected)

        lines.append(f"| {strategy} | {len(records)} | {len(rejected)} | {len(flagged)} | "
                     + (", ".join(f"{c}={n}" for c, n in codes.most_common()) or "none") + " |")
        for record, issues in (rejected[:2] + flagged[:1]):
            examples.append(f"- `{record['chunk_id']}` ({record['n_tokens']} tokens): "
                            + "; ".join(f"{x.severity} {x.code}: {x.message}" for x in issues))
        print(f"{strategy:9} records={len(records):5} rejected={len(rejected):4} flagged={len(flagged):4}")

    lines += ["\n## Examples from the real corpus\n"] + examples
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if any_rejected else 0


if __name__ == "__main__":
    sys.exit(main())
