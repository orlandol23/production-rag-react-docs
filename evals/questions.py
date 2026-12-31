"""Question set v2: 45 answerable and 15 unanswerable questions, each with checkable evidence.

Commands, from the repository root:
  python -m evals.questions check    # every quote exists in the pinned corpus, every "absent" term is absent
  python -m evals.questions status   # how many questions Orlando has reviewed
  python -m evals.questions page     # rebuild evals/review/index.html, the review page

An AI assistant drafted the questions. A question counts as reviewed only when
evals/golden/review_v2.json, exported from the review page, holds a decision for its exact content.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from react_docs_rag.defaults import CORPUS_DIR
from react_docs_rag.files import load_json

QUESTIONS = Path("evals/golden/questions_v2.json")
REVIEW = Path("evals/golden/review_v2.json")
REVIEW_DIR = Path("evals/review")
PAGE = REVIEW_DIR / "index.html"

DECISIONS = ("ok", "change", "drop")


def content_hash(question: dict) -> str:
    """Identifies what was reviewed: editing a question afterwards makes it pending again."""
    return hashlib.sha256(json.dumps(question, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def review_status(question: dict, reviews: dict) -> str:
    review = reviews.get(question["id"])
    if not review or review["content_hash"] != content_hash(question):
        return "pending"
    return review["decision"]


def load_reviews(path: Path = REVIEW) -> dict:
    return load_json(path)["reviews"] if path.exists() else {}


def load_questions(split: str = None, reviewed_only: bool = False) -> list:
    """Questions in use. Dropped ones never come back; pending ones do unless reviewed_only is set."""
    reviews, selected = load_reviews(), []
    for question in load_json(QUESTIONS):
        status = review_status(question, reviews)
        if status == "drop" or (split and question["split"] != split) or (reviewed_only and status != "ok"):
            continue
        selected.append({**question, "review": status})
    return selected


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def problems(question: dict, pages: dict) -> list:
    """Why the evidence of this question does not hold on the given corpus (page id -> text)."""
    if not question["answerable"]:
        corpus = " ".join(pages.values()).lower()
        return [f"'{term}' appears in the docs" for term in question["absent_terms"] if term in corpus]

    found = [f"quote not in {e['page']}: {e['quote'][:60]}" for e in question["evidence"]
             if normalize(e["quote"]) not in pages.get(e["page"], "")]
    evidence_pages = " ".join(pages.get(page, "") for page in question["relevant_pages"]).lower()
    found += [f"no page states the key fact {fact}" for fact in question["key_facts"]
              if not any(wording in evidence_pages for wording in fact)]
    return found


def read_pages(corpus_dir: Path = CORPUS_DIR) -> dict:
    return {path.stem: normalize(path.read_text(encoding="utf-8")) for path in corpus_dir.glob("*.md")}


def check() -> int:
    pages = read_pages()
    if not pages:
        print(f"no pages in {CORPUS_DIR}", file=sys.stderr)
        return 1
    failures = {q["id"]: found for q in load_json(QUESTIONS) if (found := problems(q, pages))}
    for question_id, found in failures.items():
        print(f"{question_id}: {'; '.join(found)}")
    print(f"{len(load_json(QUESTIONS))} questions checked against {len(pages)} pages, {len(failures)} with problems")
    return 1 if failures else 0


def status() -> int:
    reviews = load_reviews()
    counts = Counter(review_status(q, reviews) for q in load_json(QUESTIONS))
    print(", ".join(f"{name}: {counts[name]}" for name in (*DECISIONS, "pending")))
    return 0


def fill_template(name: str, items: list) -> str:
    """A self-contained page: items and styles are written into the HTML, so it opens from disk."""
    data = json.dumps([{**item, "content_hash": content_hash(item)} for item in items], ensure_ascii=False)
    template = (REVIEW_DIR / f"{name}.template.html").read_text(encoding="utf-8")
    style = (REVIEW_DIR / "style.css").read_text(encoding="utf-8")
    return template.replace("/*STYLE*/", style).replace("/*ITEMS*/[]", data.replace("</", "<\\/"))


def render_page() -> str:
    return fill_template("questions", load_json(QUESTIONS))


def page() -> int:
    PAGE.write_text(render_page(), encoding="utf-8")
    print(f"open {PAGE} in a browser")
    return 0


def main() -> int:
    commands = {"check": check, "status": status, "page": page}
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=commands)
    return commands[parser.parse_args().command]()


if __name__ == "__main__":
    sys.exit(main())
