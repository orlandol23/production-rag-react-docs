"""Compare two eval runs and apply the regression rule from EVAL_SPEC.md.

Usage: python compare_runs.py baseline no_rerank

A change is rejected when it:
  - breaks a threshold the baseline passed, or
  - is worse on a threshold metric the baseline already failed, or
  - drops a "no regression" metric.
Improving a metric that is still below its threshold is reported, not blocked.
"""
import json
import sys
from pathlib import Path

from eval_suite import NO_REGRESSION, THRESHOLDS

RUNS = Path("results/runs")


def load(name):
    return json.loads((RUNS / f"{name}.json").read_text(encoding="utf-8"))


def better(metric, new, old):
    kind = THRESHOLDS[metric][0] if metric in THRESHOLDS else "min"
    return new > old if kind == "min" else new < old


def assess(metric, b, c, base_pass, change_pass):
    """Return (note, is_problem)."""
    if metric in THRESHOLDS:
        if base_pass and not change_pass:
            return "breaks threshold", True
        if not base_pass and not change_pass:
            if better(metric, c, b):
                return "still failing, improved", False
            if c != b:
                return "still failing, worse", True
            return "still failing", False
    if metric in NO_REGRESSION and c < b:
        return "regression", True
    return "", False


def main() -> None:
    base, change = load(sys.argv[1]), load(sys.argv[2])
    problems = []
    print(f"{'metric':20} {base['name']:>12} {change['name']:>12}   note")
    for metric, b in base["metrics"].items():
        c = change["metrics"].get(metric)
        if c is None:
            print(f"{metric:20} {b:12.3f} {'n/a':>12}   not in this run")
            continue
        note, problem = assess(metric, b, c,
                               base["thresholds_passed"].get(metric, True),
                               change["thresholds_passed"].get(metric, True))
        if problem:
            problems.append(f"{metric}: {note}")
        print(f"{metric:20} {b:12.3f} {c:12.3f}   {note}")
    verdict = "REJECT change" if problems else "KEEP change"
    print(f"\n{verdict}" + (f" ({'; '.join(problems)})" if problems else ""))


if __name__ == "__main__":
    main()
