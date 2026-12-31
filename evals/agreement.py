"""How far can the automatic checks be trusted? Compare them with a person, answer by answer.

  python -m evals.agreement page --variant <name>   # build evals/review/answers.html to grade answers blind
  python -m evals.agreement report --variant <name> # compare, once the grades are saved

One percentage of agreement would flatter the checks: when most answers are good, a check that always
says "good" agrees most of the time. So the report separates the bad answers it catches from the good
ones it accuses, and adds Cohen's kappa, which discounts agreement by chance.
"""
import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from evals.answers import RECORDINGS, labelled_questions, replay, score
from evals.questions import REVIEW_DIR, content_hash, fill_template
from react_docs_rag.files import load_json, load_jsonl

GRADES = Path("evals/golden/answer_review_v2.json")
PAGE = REVIEW_DIR / "answers.html"


def delivered(variant: str) -> list:
    return [replay(recorded) for recorded in load_jsonl(RECORDINGS / f"{variant}.jsonl")]


def gradable(variant: str) -> list:
    """Answers to set v2 that reached the reader, without any automatic verdict attached."""
    return [{"id": r["id"], "question": r["question"], "sentences": r["sentences"],
             "sources": [{key: s[key] for key in ("label", "page", "section", "text")} for s in r["sources"]]}
            for r in delivered(variant) if r["status"] == "answered" and r["split"] != "v1"]


def automatic_verdicts(variant: str) -> dict:
    questions = {q["id"]: q for q in labelled_questions()}
    verdicts = {}
    for recorded in delivered(variant):
        row = score(recorded, questions[recorded["id"]]) if recorded["id"] in questions else {}
        if "coverage" in row:
            verdicts[recorded["id"]] = {"complete": row["coverage"] == 1.0}
    return verdicts


@dataclass(frozen=True)
class Agreement:
    caught: int  # bad for the person, bad for the check
    missed: int  # bad for the person, good for the check
    accused: int  # good for the person, bad for the check
    confirmed: int  # good for both

    @property
    def kappa(self) -> float:
        total = self.caught + self.missed + self.accused + self.confirmed
        observed = (self.caught + self.confirmed) / total
        person_bad, check_bad = (self.caught + self.missed) / total, (self.caught + self.accused) / total
        by_chance = person_bad * check_bad + (1 - person_bad) * (1 - check_bad)
        return 1.0 if by_chance == 1 else (observed - by_chance) / (1 - by_chance)


def compare(person: dict, check: dict) -> Agreement:
    """Both map an answer id to True (good) or False (bad). Only answers graded by both count."""
    pairs = [(person[i], check[i]) for i in person if i in check]
    return Agreement(caught=pairs.count((False, False)), missed=pairs.count((False, True)),
                     accused=pairs.count((True, False)), confirmed=pairs.count((True, True)))


def current_grades(variant: str) -> dict:
    """Grades whose answer has not changed since the person read it."""
    hashes = {item["id"]: content_hash(item) for item in gradable(variant)}
    return {i: grade for i, grade in load_json(GRADES)["reviews"].items() if grade["content_hash"] == hashes.get(i)}


def report(variant: str) -> int:
    if not GRADES.exists():
        print(f"no grades yet: open {PAGE}, grade the answers and save the file as {GRADES}")
        return 0
    grades, checks = current_grades(variant), automatic_verdicts(variant)
    result = compare({i: g["complete"] for i, g in grades.items()}, {i: c["complete"] for i, c in checks.items()})
    print("complete answers, key-fact check against the person")
    print(f"  incomplete answers caught: {result.caught} of {result.caught + result.missed}")
    print(f"  complete answers accused:  {result.accused} of {result.accused + result.confirmed}")
    print(f"  kappa: {result.kappa:.2f}")
    unsupported = sorted(i for i, grade in grades.items() if not grade["supported"])
    print(f"unsupported answers that the lexical check let through: {len(unsupported)} of {len(grades)} {unsupported}")
    return 0


def page(variant: str) -> int:
    PAGE.write_text(fill_template("answers", gradable(variant)), encoding="utf-8")
    print(f"open {PAGE} in a browser")
    return 0


def main() -> int:
    commands = {"page": page, "report": report}
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=commands)
    parser.add_argument("--variant", required=True)
    args = parser.parse_args()
    return commands[args.command](args.variant)


if __name__ == "__main__":
    sys.exit(main())
