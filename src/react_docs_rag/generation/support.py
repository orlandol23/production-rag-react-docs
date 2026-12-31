"""Check generated answers against the sources they cite.

Rules, applied per sentence:
  missing_citation   sentence cites nothing
  invalid_citation   sentence cites a label that was not in the context
  unsupported        content words of the sentence are not covered by ANY source
  citation_mismatch  not covered by the cited sources, but covered by another source
  overstatement      absolute word (always, never, ...) not present in the cited sources
Rules, applied per answer:
  abstention_conflict  abstained but has sentences, or answered with no sentences

Coverage = share of the sentence's content tokens found in the cited source text.
A sentence is supported when coverage >= SUPPORT_THRESHOLD. This is a lexical proxy:
it catches invented facts and wrong citations, not paraphrased contradictions, and it
cannot tell whether the answer actually addresses the question.

Usage: python -m react_docs_rag.generation.support   (reads results/grounded_examples.json)
"""
import json
from pathlib import Path

from ..retrieval.lexical import tokenize

SUPPORT_THRESHOLD = 0.6
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "of", "to", "in", "on", "for", "with", "as", "by",
    "at", "from", "is", "are", "was", "were", "be", "it", "its", "this", "that", "these", "those",
    "you", "your", "can", "will", "do", "does", "how", "what", "which", "when", "so", "not", "use",
}
BLOCKING_ISSUES = {"unsupported", "citation_mismatch", "missing_citation", "invalid_citation"}
ABSOLUTES = {"always", "never", "guaranteed", "guarantees", "impossible", "every", "only", "must"}


def content_tokens(text: str) -> set:
    return {t for t in tokenize(text) if t not in STOPWORDS and len(t) > 1}


def coverage(sentence: str, source_texts: list) -> float:
    wanted = content_tokens(sentence)
    if not wanted:
        return 1.0
    available = set().union(*(content_tokens(t) for t in source_texts)) if source_texts else set()
    return len(wanted & available) / len(wanted)


def check_sentence(sentence: dict, sources: dict) -> list:
    issues = []
    cited = sentence.get("citations") or []
    if not cited:
        issues.append("missing_citation")
    invalid = [c for c in cited if c not in sources]
    if invalid:
        issues.append("invalid_citation")

    cited_texts = [sources[c]["text"] for c in cited if c in sources]
    if coverage(sentence["text"], cited_texts) < SUPPORT_THRESHOLD:
        all_texts = [s["text"] for s in sources.values()]
        supported_elsewhere = coverage(sentence["text"], all_texts) >= SUPPORT_THRESHOLD
        issues.append("citation_mismatch" if supported_elsewhere and cited_texts else "unsupported")

    cited_words = set(" ".join(cited_texts).lower().split())
    if any(w in ABSOLUTES and w not in cited_words for w in sentence["text"].lower().split()):
        issues.append("overstatement")
    return issues


def blocking_issues(sentence: dict, sources: dict) -> set:
    """The issues that keep a sentence from the reader. An overstatement is only reported."""
    return BLOCKING_ISSUES & set(check_sentence(sentence, sources))


def correct_citation(sentence: dict, sources: dict) -> dict:
    """Point a sentence that cites the wrong source at the one source that does support it, if any."""
    if not sources or not blocking_issues(sentence, sources):
        return sentence
    label, best = max(((label, coverage(sentence["text"], [s["text"]])) for label, s in sources.items()),
                      key=lambda pair: pair[1])
    return {**sentence, "citations": [label]} if best >= SUPPORT_THRESHOLD else sentence


def check_answer(result: dict) -> dict:
    sentences = result.get("answer_sentences") or []
    answer_issues = []
    if result.get("abstained") and sentences:
        answer_issues.append("abstention_conflict")
    if not result.get("abstained") and not sentences:
        answer_issues.append("abstention_conflict")
    per_sentence = [(s, check_sentence(s, result["sources"])) for s in sentences]
    passed = not answer_issues and all(not issues for _, issues in per_sentence)
    return {"question": result["question"], "passed": passed,
            "answer_issues": answer_issues, "sentences": per_sentence}


def main() -> None:
    results = json.loads(Path("results/grounded_examples.json").read_text(encoding="utf-8"))
    lines = ["# Support check report\n", f"Rule: supported when content-token coverage >= {SUPPORT_THRESHOLD}.\n"]
    for report in map(check_answer, results):
        status = "PASS" if report["passed"] else "FLAGGED"
        print(f"{status:7} {report['question']}")
        lines.append(f"## {status}: {report['question']}\n")
        for issue in report["answer_issues"]:
            lines.append(f"- answer: {issue}")
        for sentence, issues in report["sentences"]:
            label = ", ".join(issues) if issues else "ok"
            lines.append(f"- [{label}] {sentence['text'][:120]}")
        lines.append("")
    Path("results/support_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
