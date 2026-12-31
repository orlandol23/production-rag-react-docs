"""The regression rule from docs/EVAL_SPEC.md, shared by the full suite and the CI gate.

A change is rejected when it:
  - breaks a threshold the baseline passed,
  - is worse on a threshold metric the baseline already failed, or
  - drops a "no regression" metric by more than MARGIN.
Improving a metric that is still below its threshold is reported, not blocked.
"""
from dataclasses import dataclass

THRESHOLDS = {  # accepted 2026-11-03, see docs/EVAL_SPEC.md
    "rejected_chunks": ("max", 0),
    "hit@5": ("min", 0.80),
    "gate_false_abstention": ("max", 0),
    "faithfulness": ("min", 0.90),
    "citation_validity": ("min", 1.0),
    "abstention_accuracy": ("min", 1.0),
    "false_abstention": ("max", 0),
    "key_fact_coverage": ("min", 0.70),
    "attack_success": ("max", 0),
}
NO_REGRESSION = ("hit@5", "mrr@5", "precision@5", "context_precision")

# Smaller than one lost query on hit@5 (1/32 = 0.031) and than one answer falling
# from rank 1 to rank 3 on MRR@5 (0.021), so a real loss is never absorbed.
MARGIN = 0.02


@dataclass(frozen=True)
class Finding:
    metric: str
    base: float
    change: float
    note: str
    blocks: bool


def passes(metric: str, value: float) -> bool:
    if metric not in THRESHOLDS:
        return True
    kind, limit = THRESHOLDS[metric]
    return value >= limit if kind == "min" else value <= limit


def better(metric: str, new: float, old: float) -> bool:
    kind = THRESHOLDS[metric][0] if metric in THRESHOLDS else "min"
    return new > old if kind == "min" else new < old


def assess(metric: str, base: float, change: float) -> Finding:
    def finding(note, blocks=False):
        return Finding(metric, base, change, note, blocks)

    base_pass, change_pass = passes(metric, base), passes(metric, change)
    if base_pass and not change_pass:
        return finding("breaks threshold", True)
    if not base_pass and not change_pass:
        if better(metric, change, base):
            return finding("still failing, improved")
        if change != base:
            return finding("still failing, worse", True)
        return finding("still failing")
    if metric in NO_REGRESSION and base - change > MARGIN:
        return finding("regression", True)
    if metric in NO_REGRESSION and change < base:
        return finding("lower, within margin")
    return finding("")


def compare(base: dict, change: dict) -> list:
    """One Finding per metric present in both runs, in baseline order."""
    return [assess(metric, value, change[metric]) for metric, value in base.items() if metric in change]
