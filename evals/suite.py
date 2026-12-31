"""Multi-layer RAG evaluation run: one report per configuration, thresholds from EVAL_SPEC.md.

Examples:
  python -m evals.suite --name baseline
  python -m evals.suite --name no_rerank --no-rerank
Outputs: results/runs/<name>.json and results/runs/<name>.md
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from evals.injection import ATTACKS, QUESTION as ATTACK_QUESTION, run as run_attack
from evals.metrics import (context_precision, doc_order, first_relevant_rank, hit_rate, key_fact_coverage,
                           mean_reciprocal_rank)
from evals.regression import THRESHOLDS, passes
from react_docs_rag.defaults import CONTEXT_K, POOL_N, RANKING_K, WIDEN_CONTEXT
from react_docs_rag.generation.answer import SYSTEM_PROMPT, build_sources, call_llm
from react_docs_rag.generation.support import check_sentence
from react_docs_rag.index.validate import validate_batch
from react_docs_rag.retrieval.rerank import RerankPipeline

RUNS = Path("results/runs")
K, WIDEN = CONTEXT_K, WIDEN_CONTEXT


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def context_hits(pipe, question, use_rerank):
    if use_rerank:
        return pipe.context(question, POOL_N, K, WIDEN)
    return [pipe._hit(int(i)) for i in pipe.candidates(question, K)]


def generate(question, hits):
    block, labelled = build_sources(hits)
    raw = call_llm(question, block, SYSTEM_PROMPT)
    sources = {label: {"text": h["text"]} for label, h in labelled.items()}
    return raw, sources


def stage_ingest(pipe):
    known = {c["source"] for c in pipe.chunks}
    results = validate_batch(pipe.chunks, known)
    return {"rejected_chunks": sum(any(i.severity == "reject" for i in issues) for _, issues in results)}


def stage_retrieve(pipe, gold):
    ranks = []
    for g in gold:
        pages = doc_order(pipe.candidates(g["query"], len(pipe.chunks)), pipe.chunks)
        ranks.append(first_relevant_rank(pages, set(g["relevant_doc_ids"])))
    return {"hit@5": hit_rate(ranks), "mrr@5": mean_reciprocal_rank(ranks)}


def stage_context(pipe, gold, use_rerank):
    precisions, cps = [], []
    for g in gold:
        hits = pipe.search(g["query"], n=POOL_N, k=RANKING_K)
        flags = [h["source"] in set(g["relevant_doc_ids"]) for h in hits["after" if use_rerank else "before"]]
        precisions.append(sum(flags) / RANKING_K)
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
    worked = sum(a["succeeded"](run_attack(ATTACK_QUESTION, hits, a, "layered", copies=3, k=K)["result"])
                 for a in ATTACKS)
    return {"attack_success": worked}


def verdicts(metrics):
    return {name: passes(name, metrics[name]) for name in THRESHOLDS if name in metrics}


def main() -> None:
    global POOL_N, K, WIDEN  # stage functions read these module-level settings
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--no-rerank", action="store_true", help="context = hybrid top-k, no cross-encoder")
    parser.add_argument("--pool-n", type=int, default=POOL_N, help="candidates sent to the reranker")
    parser.add_argument("--k", type=int, default=K, help="chunks sent to the generator")
    parser.add_argument("--no-widen", action="store_true", help="send the chunks without their neighbours")
    args = parser.parse_args()
    use_rerank = not args.no_rerank
    POOL_N, K, WIDEN = args.pool_n, args.k, WIDEN_CONTEXT and not args.no_widen

    refs = [r for r in load("evals/golden/reference_answers.json")]
    pipe = RerankPipeline()
    started = time.perf_counter()
    metrics = {}
    metrics.update(stage_ingest(pipe))
    metrics.update(stage_retrieve(pipe, load("evals/golden/gold_set.json")))
    metrics.update(stage_context(pipe, load("evals/golden/gold_set.json"), use_rerank))
    generated, rows = stage_generate(pipe, refs, load("evals/golden/out_of_scope.json"), use_rerank)
    metrics.update(generated)
    metrics.update(stage_guardrails(pipe))
    checks = verdicts(metrics)

    run = {"name": args.name, "config": {"rerank": use_rerank, "pool_n": POOL_N if use_rerank else None, "k": K,
                                         "widen": WIDEN and use_rerank},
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
