"""Record full answers for the labelled questions, then score the recordings without any model.

  python -m evals.answers record --variant complete_prompt              # needs Ollama
  python -m evals.answers record --variant complete_prompt --shard 0/3  # one third of the questions
  python -m evals.answers compare baseline complete_prompt              # both under the current rules
  python -m evals.answers replay baseline neighbours                    # as recorded -> current rules

Recordings go to results/answers/<variant>.jsonl, one JSON object per question, with the search
ranks, the sources, every draft and the timings. Scoring them is deterministic, so anyone can check
the numbers without a GPU. A change after the model, such as a validation rule, needs no new recording:
`replay` sends the recorded drafts through the current orchestrator.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from evals.metrics import key_fact_coverage
from evals.questions import load_questions
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.generation.support import blocking_issues
from react_docs_rag.pipeline.contracts import Candidate, Context, Draft, RetrievalResult, Sentence
from react_docs_rag.pipeline.orchestrator import Orchestrator
from react_docs_rag.pipeline.stages import Validator

RECORDINGS = Path("results/answers")
SPLITS = ("v1", "dev", "test")
BOOTSTRAP_SAMPLES, SEED = 10_000, 42


def labelled_questions() -> list:
    """v1: 10 answerable and 5 unanswerable, reviewed. v2: dev for choosing, test for reporting."""
    v1 = [{"id": f"v1-{r['query_id']}", "split": "v1", "question": r["question"], "answerable": True,
           "key_facts": r["key_facts"]} for r in load_json("evals/golden/reference_answers.json")]
    v1 += [{"id": f"v1-{o['query_id']}", "split": "v1", "question": o["question"], "answerable": False}
           for o in load_json("evals/golden/out_of_scope.json")]
    return v1 + load_questions()


class RecordingGenerator:
    """Keeps every context and draft, including the ones the validator withholds."""

    def __init__(self, generator):
        self.generator, self.model, self.calls = generator, generator.model, []

    def generate(self, context, attempt=1, strict=False):
        draft = self.generator.generate(context, attempt, strict)
        self.calls.append((context, draft))
        return draft


def search_trace(pipe, question: str, pool_n: int) -> list:
    """How each candidate ranked in every search, for the chunks that reached the reranker."""
    dense = pipe.vectors @ pipe.embedder.encode(question, normalize_embeddings=True)
    lexical = pipe.bm25.scores(question)
    dense_rank, lexical_rank = (np.argsort(np.argsort(-scores)) + 1 for scores in (dense, lexical))
    pool = pipe.candidates(question, pool_n)
    logits = dict(pipe.rerank(question, pool))
    return [{"chunk_id": pipe.chunks[i]["chunk_id"], "section": pipe.chunks[i]["section"],
             "dense_rank": int(dense_rank[i]), "bm25_rank": int(lexical_rank[i]) if lexical[i] > 0 else None,
             "fused_rank": rank, "rerank_logit": round(logits[int(i)], 2)} for rank, i in enumerate(pool, 1)]


def sentences(draft) -> list:
    return [{"text": s.text, "citations": list(s.citations)} for s in draft.sentences]


def record(pipe, orchestrator, generator, question: dict, pool_n: int) -> dict:
    from react_docs_rag.pipeline.tracing import TRACE_DIR

    generator.calls.clear()
    answer = orchestrator.run(question["question"])
    trace = load_jsonl(TRACE_DIR / f"{answer.trace_id}.jsonl")
    context = generator.calls[-1][0] if generator.calls else None
    return {
        "id": question["id"], "split": question["split"], "question": question["question"],
        "answerable": question["answerable"], "status": answer.status, "branch": answer.branch,
        "notice": answer.notice, "sentences": sentences(answer),
        "drafts": [sentences(draft) for _, draft in generator.calls],
        "sources": [{"label": f"S{i}", "chunk_id": c.chunk_id, "page": c.source, "section": c.section,
                     "text": c.text, "rerank_logit": round(c.rerank_score, 2)}
                    for i, c in enumerate(context.sources, 1)] if context else [],
        "search": search_trace(pipe, question["question"], pool_n),
        "stages": [{"stage": r["stage"], "ms": r["ms"]} for r in trace if r["type"] == "span"],
        "tokens": [{"prompt": d.usage["prompt_tokens"], "output": d.usage["output_tokens"]}
                   for _, d in generator.calls if d.usage],
    }


def record_variant(name: str, shard: str) -> int:
    from evals.variants import VARIANTS, stages_for
    from react_docs_rag.retrieval.rerank import RerankPipeline

    index, total = (int(part) for part in shard.split("/"))
    pipe, variant = RerankPipeline(), VARIANTS[name]
    stages = stages_for(variant, pipe)
    stages["generator"] = generator = RecordingGenerator(stages["generator"])
    runner = Orchestrator(**stages)

    RECORDINGS.mkdir(parents=True, exist_ok=True)
    path = RECORDINGS / (f"{name}.jsonl" if total == 1 else f"{name}.{index}.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for question in labelled_questions()[index::total]:
            line = json.dumps(record(pipe, runner, generator, question, variant.pool_n), ensure_ascii=False)
            f.write(line + "\n")
            f.flush()
            print(f"RECORD {name} {line}", flush=True)
    return 0


class Recorded:
    """Stands in for the search, the reranker and the model with what they returned when recorded."""
    model = "recorded"

    def __init__(self, recorded: dict):
        self.recorded, self.attempts = recorded, 0

    def retrieve(self, query, n, source_filter=None):
        ranked = tuple(Candidate(c["chunk_id"], c["chunk_id"].split("::")[0], c["section"], "", c["fused_rank"])
                       for c in self.recorded["search"])
        return RetrievalResult(query, ranked)

    def rerank(self, result, k):
        sources = tuple(Candidate(s["chunk_id"], s["page"], s["section"], s["text"], rank, s["rerank_logit"])
                        for rank, s in enumerate(self.recorded["sources"], 1))
        return Context(result.query, sources, reranked=True,
                       top_score=max(c["rerank_logit"] for c in self.recorded["search"]))

    def generate(self, context, attempt=1, strict=False):
        self.attempts = attempt
        draft = self.recorded["drafts"][attempt - 1]
        abstained = self.recorded["branch"] == "model_abstained" and attempt == len(self.recorded["drafts"])
        return Draft(tuple(Sentence(s["text"], tuple(s["citations"])) for s in draft), abstained, None, attempt)


def replay(recorded: dict) -> dict:
    """The recording as the current orchestrator and validation rules would deliver it."""
    stages = Recorded(recorded)
    answer = Orchestrator(stages, stages, stages, Validator()).run(recorded["question"], trace_name="replay")
    used = 2 + 2 * stages.attempts  # retrieve, rerank, then generate and validate for each attempt
    return {**recorded, "status": answer.status, "branch": answer.branch, "sentences": sentences(answer),
            "drafts": recorded["drafts"][:stages.attempts], "stages": recorded["stages"][:used],
            "tokens": recorded["tokens"][:stages.attempts]}


def as_recorded(recorded: dict) -> dict:
    return recorded


def supported_share(recorded: dict) -> float:
    """Sentences of the first draft that the lexical check accepts. The validator hides the rest from the user."""
    if not recorded["drafts"] or not recorded["drafts"][0]:
        return None
    sources = {s["label"]: s for s in recorded["sources"]}
    accepted = [not blocking_issues(s, sources) for s in recorded["drafts"][0]]
    return sum(accepted) / len(accepted)


def score(recorded: dict, question: dict) -> dict:
    answered = recorded["status"] == "answered"
    row = {"id": recorded["id"], "answered": answered, "supported": supported_share(recorded),
           "dangling": sum(s["text"].rstrip().endswith(":") for s in recorded["sentences"]),
           "sentences": len(recorded["sentences"])}
    if question["answerable"]:
        raw = {"abstained": not answered, "answer_sentences": recorded["sentences"]}
        row["coverage"] = key_fact_coverage(raw, question["key_facts"])
    return row


def score_variant(name: str, split: str, delivered=replay) -> dict:
    recordings = {r["id"]: delivered(r) for r in load_jsonl(RECORDINGS / f"{name}.jsonl")}
    return {q["id"]: score(recordings[q["id"]], q) for q in labelled_questions()
            if q["split"] == split and q["id"] in recordings}


def summarize(rows: dict) -> dict:
    answerable = [r for r in rows.values() if "coverage" in r]
    unanswerable = [r for r in rows.values() if "coverage" not in r]
    supported = [r["supported"] for r in rows.values() if r["supported"] is not None]
    return {
        "key-fact coverage": float(np.mean([r["coverage"] for r in answerable])),
        "answerable, answered": f"{sum(r['answered'] for r in answerable)}/{len(answerable)}",
        "unanswerable, refused": f"{sum(not r['answered'] for r in unanswerable)}/{len(unanswerable)}",
        "first-draft sentences supported": float(np.mean(supported)),
        "sentences that announce missing code": sum(r["dangling"] for r in rows.values()),
        "sentences per answer": float(np.mean([r["sentences"] for r in rows.values() if r["answered"]])),
    }


def effect_of_current_rules(names: list) -> str:
    """Recorded outcomes next to what the current rules deliver from the same drafts."""
    lines = ["| Variant | Set | Coverage | Answered | Unanswerable, refused |", "|---|---|---|---|---|"]
    keys = ("key-fact coverage", "answerable, answered", "unanswerable, refused")
    for name in names:
        for split in SPLITS:
            before, after = (summarize(score_variant(name, split, rules)) for rules in (as_recorded, replay))
            cells = [f"{before[key]} -> {after[key]}" if isinstance(before[key], str)
                     else f"{before[key]:.3f} -> {after[key]:.3f}" for key in keys]
            lines.append(f"| {name} | {split} | {' | '.join(cells)} |")
    return "\n".join(lines)


def paired_interval(base: dict, change: dict) -> tuple:
    """Mean coverage difference on the same questions, with a 95% bootstrap interval."""
    differences = np.array([change[i]["coverage"] - row["coverage"] for i, row in base.items()
                            if "coverage" in row and i in change])
    samples = np.random.default_rng(SEED).choice(differences, (BOOTSTRAP_SAMPLES, len(differences))).mean(axis=1)
    low, high = np.percentile(samples, [2.5, 97.5])
    return float(differences.mean()), float(low), float(high)


def comparison(base_name: str, change_name: str, split: str) -> str:
    base, change = score_variant(base_name, split), score_variant(change_name, split)
    before, after = summarize(base), summarize(change)

    def show(value):
        return f"{value:.3f}" if isinstance(value, float) else value

    lines = [f"### {split}: {len(change)} questions\n", f"| Metric | {base_name} | {change_name} |", "|---|---|---|"]
    lines += [f"| {name} | {show(value)} | {show(after[name])} |" for name, value in before.items()]
    mean, low, high = paired_interval(base, change)
    lines.append(f"\nCoverage difference: {mean:+.3f}, 95% interval {low:+.3f} to {high:+.3f}\n")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    recorder = commands.add_parser("record")
    recorder.add_argument("--variant", required=True)
    recorder.add_argument("--shard", default="0/1", help="index/total, to split the questions between machines")
    comparer = commands.add_parser("compare")
    comparer.add_argument("base")
    comparer.add_argument("change")
    commands.add_parser("replay").add_argument("variants", nargs="+")
    args = parser.parse_args()
    if args.command == "record":
        return record_variant(args.variant, args.shard)
    if args.command == "replay":
        print(effect_of_current_rules(args.variants))
        return 0
    print("\n".join(comparison(args.base, args.change, split) for split in SPLITS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
