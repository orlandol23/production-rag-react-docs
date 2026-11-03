"""Split the same corpus with 3 chunking strategies so they can be compared.

Strategies:
  fixed      -> blind character window; ignores sentences and structure (control)
  recursive  -> LangChain RecursiveCharacterTextSplitter, budget in model tokens
  structure  -> split on Markdown headings (## / ###); oversized sections are
                sub-split with the recursive splitter, keeping the section name

Inputs:  data/docs.jsonl, data/manifest.json
Outputs: data/chunks/<strategy>.jsonl, results/chunk_samples.md
"""
import json
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

DATA = Path("data")
RESULTS = Path("results")
SAMPLE_DOC = "synchronizing-with-effects"
SAMPLE_TERM = "cleanup"

# all-MiniLM-L6-v2 reads at most 256 tokens, 2 of them special ([CLS], [SEP]).
MODEL_CONTENT_LIMIT = 254
CHUNK_TOKENS = 200     # headroom below the limit
OVERLAP_TOKENS = 30    # ~15%, within the usual 10-20%
FIXED_CHARS = 700      # ~175 tokens of English prose; code is denser
FIXED_OVERLAP = 100

HEADING = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
ANCHOR = re.compile(r"\{/\*.*?\*/\}")


def build_tokenizer(model_name: str):
    tokenizer = SentenceTransformer(model_name).tokenizer
    tokenizer.model_max_length = 10**9  # counting only; silences length warnings
    return lambda text: len(tokenizer.encode(text, add_special_tokens=False))


def scan_structure(text: str):
    """Return heading offsets and code-fence spans, ignoring '#' inside code."""
    headings, fences = [], []
    offset, fence_start = 0, None
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("```"):
            if fence_start is None:
                fence_start = offset
            else:
                fences.append((fence_start, offset + len(line)))
                fence_start = None
        elif fence_start is None:
            match = HEADING.match(stripped)
            if match:
                headings.append((offset, ANCHOR.sub("", match.group(2)).strip()))
        offset += len(line)
    return headings, fences


def section_at(headings, start: int) -> str:
    section = "(intro)"
    for offset, title in headings:
        if offset > start:
            break
        section = title
    return section


def content_type(fences, start: int, end: int) -> str:
    code = sum(max(0, min(end, f_end) - max(start, f_start)) for f_start, f_end in fences)
    ratio = code / max(1, end - start)
    return "code" if ratio >= 0.5 else "mixed" if ratio > 0 else "prose"


def locate(text: str, pieces, base: int = 0):
    """Attach the character offset of each piece inside the source text."""
    located, cursor = [], base
    for piece in pieces:
        index = text.find(piece, cursor)
        if index == -1:
            index = text.find(piece)
        located.append((index, piece))
        # Overlap is ~15%, so the next piece starts past the middle of this one.
        # Avoids matching an earlier copy of repeated text (e.g. code snippets).
        cursor = index + max(1, len(piece) // 2)
    return located


def split_fixed(text, **_):
    step = FIXED_CHARS - FIXED_OVERLAP
    pieces = []
    for start in range(0, len(text), step):
        piece = text[start:start + FIXED_CHARS]
        if piece.strip():
            pieces.append((start, piece))
        if start + FIXED_CHARS >= len(text):
            break
    return pieces


def split_recursive(text, splitter, **_):
    return locate(text, splitter.split_text(text))


def split_structure(text, splitter, token_len, headings, **_):
    bounds = [0] + [offset for offset, _ in headings if offset > 0] + [len(text)]
    pieces = []
    for start, end in zip(bounds, bounds[1:]):
        segment = text[start:end]
        if not segment.strip():
            continue
        if token_len(segment) <= CHUNK_TOKENS:
            pieces.append((start, segment))
        else:
            pieces += locate(text, splitter.split_text(segment), base=start)
    return pieces


STRATEGIES = {"fixed": split_fixed, "recursive": split_recursive, "structure": split_structure}


def main() -> None:
    manifest = json.loads((DATA / "manifest.json").read_text())
    docs = [json.loads(line) for line in open(DATA / "docs.jsonl", encoding="utf-8")]
    token_len = build_tokenizer(manifest["model"])
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_TOKENS,
        chunk_overlap=OVERLAP_TOKENS,
        length_function=token_len,
    )

    (DATA / "chunks").mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    samples = [f"# Chunk samples: `{SAMPLE_DOC}`\n"]

    for name, split in STRATEGIES.items():
        records = []
        for doc in docs:
            text = doc["text"]
            headings, fences = scan_structure(text)
            pieces = split(text, splitter=splitter, token_len=token_len, headings=headings)
            for i, (start, piece) in enumerate(pieces):
                records.append({
                    "chunk_id": f"{doc['doc_id']}::{name}::{i:03d}",
                    "source": doc["doc_id"],
                    "title": doc["title"],
                    "section": section_at(headings, start),
                    "content_type": content_type(fences, start, start + len(piece)),
                    "strategy": name,
                    "chunk_index": i,
                    "start_char": start,
                    "n_tokens": token_len(piece),
                    "text": piece.strip(),
                })

        with open(DATA / "chunks" / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

        sizes = [r["n_tokens"] for r in records]
        over = sum(s > MODEL_CONTENT_LIMIT for s in sizes)
        print(f"{name:9} chunks={len(records):5} avg_tokens={sum(sizes) / len(sizes):6.1f} "
              f"max_tokens={max(sizes):5} over_limit={over}")

        doc_chunks = [r for r in records if r["source"] == SAMPLE_DOC]
        hit = next((r for r in doc_chunks if SAMPLE_TERM in r["text"].lower()), None)
        samples.append(f"\n## {name} ({len(doc_chunks)} chunks for this doc)\n")
        for r in doc_chunks[:3] + ([hit] if hit else []):
            label = f"first chunk containing '{SAMPLE_TERM}'" if r is hit else f"chunk {r['chunk_index']}"
            preview = r["text"][:300].replace("\n", " ")
            samples.append(
                f"\n**{label}** | section: `{r['section']}` | type: `{r['content_type']}` "
                f"| tokens: {r['n_tokens']} | start_char: {r['start_char']}\n\n> {preview}...\n"
            )

    (RESULTS / "chunk_samples.md").write_text("".join(samples), encoding="utf-8")


if __name__ == "__main__":
    main()
