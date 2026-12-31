"""Operational checks that break retrieval or grounding silently if nobody looks.

  freshness  -> source files changed, added or removed since the index was built
               (compares SHA-256 of each source file with a fingerprint saved at index time)
  structure  -> a document lost its headings, so structure-aware chunking put every chunk
               under "(intro)" and section metadata stopped meaning anything
  sync       -> number of vectors differs from number of chunk records

Usage:
  python -m react_docs_rag.index.freshness snapshot   # save the fingerprint of the corpus the index was built from
  python -m react_docs_rag.index.freshness check      # report stale, added, removed docs and structure drift
"""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from ..defaults import CHUNK_STRATEGY, CORPUS_DIR, DATA
from ..files import load_json, load_jsonl

FINGERPRINT = DATA / "source_fingerprint.json"
CHUNKS = DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl"
MIN_CHUNKS_FOR_STRUCTURE = 4  # short pages may legitimately have no headings


def fingerprint(corpus_dir: Path) -> dict:
    return {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(corpus_dir.glob("*.md"))}


def check_freshness(saved: dict, current: dict) -> dict:
    return {
        "stale": sorted(d for d in saved if d in current and saved[d] != current[d]),
        "added": sorted(set(current) - set(saved)),
        "removed": sorted(set(saved) - set(current)),
    }


def check_structure(chunks: list) -> list:
    """Docs with several chunks and no section other than '(intro)'."""
    sections = defaultdict(set)
    counts = defaultdict(int)
    for c in chunks:
        sections[c["source"]].add(c["section"])
        counts[c["source"]] += 1
    return sorted(d for d, s in sections.items() if s == {"(intro)"} and counts[d] >= MIN_CHUNKS_FOR_STRUCTURE)


def check_sync(n_vectors: int, n_records: int) -> bool:
    return n_vectors == n_records


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    if command == "snapshot":
        FINGERPRINT.write_text(json.dumps(fingerprint(CORPUS_DIR), indent=2))
        print(f"fingerprint saved for {len(fingerprint(CORPUS_DIR))} docs")
        return 0

    freshness = check_freshness(load_json(FINGERPRINT), fingerprint(CORPUS_DIR))
    chunks = load_jsonl(CHUNKS)
    drift = check_structure(chunks)
    for key, docs in freshness.items():
        print(f"{key:9} {len(docs)} {docs[:5]}")
    print(f"structure {len(drift)} {drift[:5]}")
    return 1 if any(freshness.values()) or drift else 0


if __name__ == "__main__":
    sys.exit(main())
