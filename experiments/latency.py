"""Latency profile by stage (task 1) and quality-cost experiments (task 2).

  python -m experiments.latency profile       # default config, 32 gold + 5 out-of-scope requests
  python -m experiments.latency experiments   # 4 configs x 10 reference questions

Every run starts with a discarded warm-up request (model load into GPU memory).
Stage times come from the traces; "overhead" = wall time minus the sum of stage spans
(trace writing, object building, glue code).
Cost is reported in tokens per request; multiply by a provider's current prices to get money.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from evals.metrics import key_fact_coverage
from react_docs_rag.defaults import CONTEXT_K, POOL_N, WIDEN_CONTEXT
from react_docs_rag.pipeline.orchestrator import Orchestrator
from react_docs_rag.pipeline.run import build
from react_docs_rag.pipeline.tracing import TRACE_DIR
from react_docs_rag.retrieval.rerank import RerankPipeline

RESULTS = Path("results")
STAGES = ["retrieve", "rerank", "generate", "validate"]
CONFIGS = [
    {"name": "default", "use_reranker": True, "pool_n": POOL_N, "k": CONTEXT_K, "widen": WIDEN_CONTEXT},
    {"name": "november", "use_reranker": True, "pool_n": 25, "k": 5, "widen": False},
    {"name": "no_rerank", "use_reranker": False, "pool_n": 25, "k": 5, "widen": False},
    {"name": "wide", "use_reranker": True, "pool_n": 50, "k": 8, "widen": False},
    {"name": "lean", "use_reranker": True, "pool_n": 10, "k": 3, "widen": False},
]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def trace_records(trace_id):
    return [json.loads(line) for line in (TRACE_DIR / f"{trace_id}.jsonl").read_text().splitlines()]


def measure(orch, question):
    """Run one request; return the answer and a flat row of timings and token counts."""
    started = time.perf_counter()
    answer = orch.run(question)
    wall = (time.perf_counter() - started) * 1000
    row = {s: 0.0 for s in STAGES}
    row.update(prompt_tokens=0, output_tokens=0)
    for r in trace_records(answer.trace_id):
        if r.get("type") == "span" and r["stage"] in row:
            row[r["stage"]] += r["ms"]  # sums retries
            if r["stage"] == "generate":
                row["prompt_tokens"] += r["attrs"].get("prompt_tokens") or 0
                row["output_tokens"] += r["attrs"].get("output_tokens") or 0
    row["total"] = wall
    row["overhead"] = wall - sum(row[s] for s in STAGES)
    return answer, row


def pct(values, q):
    return float(np.percentile(values, q)) if values else 0.0


def make(pipe, cfg):
    return Orchestrator(**build(pipe, widen=cfg["widen"]), pool_n=cfg["pool_n"], k=cfg["k"], use_reranker=cfg["use_reranker"])


def profile(pipe):
    orch = make(pipe, CONFIGS[0])
    questions = [g["query"] for g in load("evals/golden/gold_set.json")] + [o["question"] for o in load("evals/golden/out_of_scope.json")]
    measure(orch, questions[0])  # warm-up, discarded
    rows = [measure(orch, q)[1] for q in questions]

    total_p50 = pct([r["total"] for r in rows], 50)
    lines = ["# Latency profile (default config)\n",
             f"{len(rows)} requests (32 in-scope + 5 out-of-scope), after one discarded warm-up.\n",
             "| Stage | p50 ms | p95 ms | Share of p50 total |", "|---|---|---|---|"]
    for stage in STAGES + ["overhead", "total"]:
        values = [r[stage] for r in rows]
        share = pct(values, 50) / total_p50 * 100 if total_p50 else 0
        lines.append(f"| {stage} | {pct(values, 50):.0f} | {pct(values, 95):.0f} | {share:.0f}% |")
    lines += ["\nStage p50 values do not add up exactly to the total p50: each column is its own percentile.",
              "Out-of-scope requests stopped by the confidence gate skip generation, which pulls generate p50 down.\n",
              "| Tokens per request | p50 | p95 |", "|---|---|---|",
              f"| prompt (input) | {pct([r['prompt_tokens'] for r in rows], 50):.0f} | {pct([r['prompt_tokens'] for r in rows], 95):.0f} |",
              f"| output | {pct([r['output_tokens'] for r in rows], 50):.0f} | {pct([r['output_tokens'] for r in rows], 95):.0f} |"]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "latency_profile.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[2:]))


def experiments(pipe):
    refs = load("evals/golden/reference_answers.json")
    lines = ["# Quality-cost experiments\n",
             f"{len(refs)} reference questions per config, after one warm-up. Quality = key-fact coverage "
             "(abstained = 0) and share of questions answered.\n",
             "| Config | Rerank | Pool N | K | Widened | p50 ms | p95 ms | Prompt tokens p50 | Output tokens p50 | Key-fact coverage | Answered |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for cfg in CONFIGS:
        orch = make(pipe, cfg)
        measure(orch, refs[0]["question"])  # warm-up, discarded
        rows, coverage, answered = [], [], 0
        for r in refs:
            answer, row = measure(orch, r["question"])
            rows.append(row)
            raw = {"abstained": answer.status != "answered",
                   "answer_sentences": [{"text": s.text} for s in answer.sentences]}
            coverage.append(key_fact_coverage(raw, r["key_facts"]))
            answered += answer.status == "answered"
        line = (f"| {cfg['name']} | {cfg['use_reranker']} | {cfg['pool_n']} | {cfg['k']} | {cfg['widen']} | "
                f"{pct([x['total'] for x in rows], 50):.0f} | {pct([x['total'] for x in rows], 95):.0f} | "
                f"{pct([x['prompt_tokens'] for x in rows], 50):.0f} | {pct([x['output_tokens'] for x in rows], 50):.0f} | "
                f"{np.mean(coverage):.3f} | {answered}/{len(refs)} |")
        lines.append(line)
        print(line)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "cost_quality.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "profile"
    pipe = RerankPipeline()
    {"profile": profile, "experiments": experiments}[mode](pipe)


if __name__ == "__main__":
    main()
