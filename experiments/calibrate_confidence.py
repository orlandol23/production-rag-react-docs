"""Calibrate a low-confidence threshold on the reranker's top logit.

In-scope:     the 32 gold-set queries (the corpus answers them).
Out-of-scope: out_of_scope.json (the corpus does not).
For each query: hybrid top-25 -> cross-encoder -> keep the highest logit.

A threshold t means "abstain when top logit < t". For each candidate t the script counts
  false abstentions  in-scope queries below t (answerable, but refused)
  missed refusals    out-of-scope queries at or above t (would go to the generator)
Output: results/confidence_calibration.md
"""
from pathlib import Path

import numpy as np

from react_docs_rag.files import load_json
from react_docs_rag.retrieval.rerank import RerankPipeline

POOL_N = 25


def top_logit(pipe, question):
    reranked = pipe.rerank(question, pipe.candidates(question, POOL_N))
    return reranked[0][1]


def main() -> None:
    gold = load_json("evals/golden/gold_set.json")
    oos = load_json("evals/golden/out_of_scope.json")
    pipe = RerankPipeline()

    inside = [(g["query_id"], g["query"], top_logit(pipe, g["query"])) for g in gold]
    outside = [(o["query_id"], o["question"], top_logit(pipe, o["question"])) for o in oos]
    in_scores = np.array([s for _, _, s in inside])
    out_scores = np.array([s for _, _, s in outside])

    candidates = sorted(set(np.round(np.concatenate([in_scores, out_scores]), 2)))
    rows = []
    for t in candidates:
        false_abstain = int((in_scores < t).sum())
        missed = int((out_scores >= t).sum())
        rows.append((t, false_abstain, missed))
    best = min(rows, key=lambda r: (r[1] + r[2], r[1]))  # fewest errors, then fewest false abstentions

    def stats(x):
        return f"min {x.min():.2f} | median {np.median(x):.2f} | max {x.max():.2f}"

    lines = ["# Confidence calibration (reranker top logit)\n",
             f"- In-scope ({len(in_scores)}): {stats(in_scores)}",
             f"- Out-of-scope ({len(out_scores)}): {stats(out_scores)}",
             f"- Best threshold: {best[0]:.2f} -> {best[1]} false abstentions, {best[2]} missed refusals\n",
             "## Lowest in-scope and all out-of-scope scores\n", "| Query | Scope | Top logit |", "|---|---|---|"]
    for qid, q, s in sorted(inside, key=lambda r: r[2])[:6]:
        lines.append(f"| {qid} {q} | in | {s:.2f} |")
    for qid, q, s in sorted(outside, key=lambda r: r[2]):
        lines.append(f"| {qid} {q} | out | {s:.2f} |")
    lines += ["\n## Threshold sweep\n", "| Threshold | False abstentions | Missed refusals |", "|---|---|---|"]
    lines += [f"| {t:.2f} | {fa} | {m} |" for t, fa, m in rows]

    Path("results").mkdir(exist_ok=True)
    Path("results/confidence_calibration.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[1:5]))


if __name__ == "__main__":
    main()
