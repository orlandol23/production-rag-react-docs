"""Compare two eval runs with the regression rule in evals/regression.py.

Usage: python -m evals.compare_runs baseline no_rerank
"""
import json
import sys
from pathlib import Path

from evals.regression import compare

RUNS = Path("results/runs")


def load(name):
    return json.loads((RUNS / f"{name}.json").read_text(encoding="utf-8"))


def main() -> None:
    base, change = load(sys.argv[1]), load(sys.argv[2])
    findings = compare(base["metrics"], change["metrics"])
    print(f"{'metric':20} {base['name']:>12} {change['name']:>12}   note")
    for f in findings:
        print(f"{f.metric:20} {f.base:12.3f} {f.change:12.3f}   {f.note}")
    problems = [f"{f.metric}: {f.note}" for f in findings if f.blocks]
    print(f"\n{'REJECT' if problems else 'KEEP'} change" + (f" ({'; '.join(problems)})" if problems else ""))


if __name__ == "__main__":
    main()
