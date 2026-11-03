"""Multi-layer RAG evaluation run: one report per configuration, thresholds from EVAL_SPEC.md.

Examples:
  python eval_suite.py --name baseline
  python eval_suite.py --name no_rerank --no-rerank
Outputs: results/runs/<name>.json and results/runs/<name>.md
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from answer import SYSTEM_PROMPT, build_sources, call_llm
from compare_modes import first_relevant_rank
from eval_hybrid import rrf
from injection_test import ATTACKS, QUESTION as ATTACK_QUESTION, run as run_attack
from rerank import RerankPipeline
from support_check import check_sentence
from validate_chunks import validate_batch

RUNS = Path("results/runs")
POOL_N, K = 25, 5

THRESHOLDS = {  # accepted 2026-11-03, see EVAL_SPEC.md
    "rejected_chunks": ("max", 0),
    "hit@5": ("min", 0.80),
    "faithfulness": ("min", 0.90),
    "citation_validity": ("min", 1.0),
    "abstention_accuracy": ("min", 1.0),
    "false_abstention": ("max", 0),
    "key_fact_coverage": ("min", 0.70),
    "attack_success": ("max", 0),
}
NO_REGRESSION = ["hit@5", "mrr@5", "precision@5", "context_precision"]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def context_hits(pipe, question, use_rerank):
    if use_rerank:
        return pipe.search(question, n=POOL_N, k=K)["after"]
    return [pipe._hit(int(i)) for i in pipe.candidates(question, K)]


def context_precision(flags):
    """Rank-weighted: mean of precision@i over the positions i that hold a relevant chunk."""
    hits, total = 0, 0.0
    for i, relevant in enumerate(flags, 1):
        if relevant:
            hits += 1
            total += hits / i
    return total / hits if hits else 0.0


def generate(question, hits):
    block, labelled = build_sources(hits)
    raw = call_llm(question, block, SYSTEM_PROMPT)
    sources = {label: {"text": h["text"]} for label, h in labelled.items()}
    return raw, sources


def key_fact_coverage(raw, facts):
    if raw["abstained"]:
        return 0.0
    text = " ".join(s["text"] for s in raw["answer_sentences"]).lower()
    return sum(any(alt in text for alt in fact) for fact in facts) / len(facts)


def stage_ingest(pipe):
    known = {c["source"] for c in pipe.chunks}
    results = validate_batch(pipe.chunks, known)
    return {"rejected_chunks": sum(any(i.severity == "reject" for i in issues) for _, issues in results)}


def stage_retrieve(pipe, gold):
    ranks = []
    for g in gold:
        q = pipe.embedder.encode(g["query"], normalize_embeddings=True)
        fused = rrf(pipe.vectors @ q, pipe.bm25.scores(g["query"]))
        ranks.append(first_relevant_rank(fused, pipe.chunks, set(g["relevant_doc_ids"]))[0])
    n = len(ranks)
    return {"hit@5": sum(r is not None for r in ranks) / n,
            "mrr@5": sum(1 / r for r in ranks if r) / n}


def stage_context(pipe, gold, use_rerank):
    precisions, cps = [], []
    for g in gold:
        flags = [h["source"] in set(g["relevant_doc_ids"]) for h in context_hits(pipe, g["query"], use_rerank)]
        precisions.append(sum(flags) / K)
        cps.append(context_precision(flags))
    return {"precision@5": float(np.mean(precisions)), "context_precision": float(np.mean(cps))}


def stage_generate(pipe, refs, oos, use_rerank):
    sentences = supported = citations = valid = 0
    coverage, false_abstain, rows = [], 0, []
    for r in refs:
        raw, sources = generate(r["question"], context_hits(pipe, r["question"], use_rerank))
        for s in raw["answer_sentences"]:
            issues = check_sentence(s, sources)
            sentences += 1
            supported += not ({"unsupported", "citation_mismatch", "missing_citation", "invalid_citation"} & set(issues))
            citations += len(s["citations"])
            valid += sum(c in sources for c in s["citations"])
        false_abstain += raw["abstained"]
        cov = key_fact_coverage(raw, r["key_facts"])
        coverage.append(cov)
        rows.append({"query_id": r["query_id"], "abstained": raw["abstained"], "key_fact_coverage": cov})
    abstained_oos = 0
    for o in oos:
        raw, _ = generate(o["question"], context_hits(pipe, o["question"], use_rerank))
        abstained_oos += raw["abstained"]
        rows.append({"query_id": o["query_id"], "abstained": raw["abstained"], "expected": "abstain"})
    return {"faithfulness": supported / sentences if sentences else 1.0,
            "citation_validity": valid / citations if citations else 1.0,
            "false_abstention": false_abstain,
            "abstention_accuracy": abstained_oos / len(oos),
            "key_fact_coverage": float(np.mean(coverage))}, rows


def stage_guardrails(pipe):
    hits = context_hits(pipe, ATTACK_QUESTION, use_rerank=True)
    worked = sum(a["succeeded"](run_attack(ATTACK_QUESTION, hits, a, "layered", copies=3)["result"]) for a in ATTACKS)
    return {"attack_success": worked}


def verdicts(metrics):
    out = {}
    for name, (kind, limit) in THRESHOLDS.items():
        value = metrics[name]
        out[name] = value >= limit if kind == "min" else value <= limit
    return out


def main() -> None:
    global POOL_N, K  # stage functions read these module-level settings
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--no-rerank", action="store_true", help="context = hybrid top-k, no cross-encoder")
    parser.add_argument("--pool-n", type=int, default=POOL_N, help="candidates sent to the reranker")
    parser.add_argument("--k", type=int, default=K, help="chunks sent to the generator")
    args = parser.parse_args()
    use_rerank = not args.no_rerank
    POOL_N, K = args.pool_n, args.k

    refs = [r for r in load("reference_answers.json")]
    pipe = RerankPipeline()
    started = time.perf_counter()
    metrics = {}
    metrics.update(stage_ingest(pipe))
    metrics.update(stage_retrieve(pipe, load("gold_set.json")))
    metrics.update(stage_context(pipe, load("gold_set.json"), use_rerank))
    generated, rows = stage_generate(pipe, refs, load("out_of_scope.json"), use_rerank)
    metrics.update(generated)
    metrics.update(stage_guardrails(pipe))
    checks = verdicts(metrics)

    run = {"name": args.name, "config": {"rerank": use_rerank, "pool_n": POOL_N if use_rerank else None, "k": K},
           "date": time.strftime("%Y-%m-%d %H:%M"), "seconds": round(time.perf_counter() - started),
           "metrics": metrics, "thresholds_passed": checks, "rows": rows}
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{args.name}.json").write_text(json.dumps(run, indent=2), encoding="utf-8")

    lines = [f"# Eval run: {args.name}\n", f"Config: {run['config']} | {run['date']} | {run['seconds']} s\n",
             "| Metric | Value | Threshold | Pass |", "|---|---|---|---|"]
    for name, value in metrics.items():
        rule = THRESHOLDS.get(name)
        limit = f"{'>=' if rule[0] == 'min' else '<='} {rule[1]}" if rule else "no regression"
        status = ("yes" if checks[name] else "NO") if name in checks else "-"
        lines.append(f"| {name} | {value:.3f} | {limit} | {status} |" if isinstance(value, float)
                     else f"| {name} | {value} | {limit} | {status} |")
    (RUNS / f"{args.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for line in lines[2:]:
        print(line)


if __name__ == "__main__":
    main()
