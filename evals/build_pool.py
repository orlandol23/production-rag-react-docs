"""Build the candidate pool: production-like traces reconstructed from the RAG pipeline.

Run from the repository root:
  python -m evals.build_pool

Question sources (field `origin`):
  human_reviewed        gold_set.json (32) + out_of_scope.json (5), reviewed earlier
  llm_generated         one question per sampled docs section, written by the local LLM
                        (cached in evals/pool/llm_questions_v1.json so reruns are repeatable)
  handwritten_negative  evals/handwritten_negatives.json: adjacent topics, vague and
                        injection-style questions aimed at F11, F12 and F13

Every question goes through the full orchestrator. Each candidate stores the question,
the context chunks with text and scores, the response, the branch taken, per-stage latency,
token counts, the trace id and the configuration.
Output: evals/pool/candidates_v1.jsonl
"""
import hashlib
import json
import random
import time
import urllib.request
from collections import Counter
from pathlib import Path

from react_docs_rag.generation.answer import MODEL, OLLAMA_URL
from react_docs_rag.defaults import CONTEXT_K, LOW_CONFIDENCE, POOL_N
from react_docs_rag.pipeline.tracing import TRACE_DIR
from react_docs_rag.retrieval.rerank import RerankPipeline
from react_docs_rag.pipeline.run import build, orchestrator

POOL_DIR = Path("evals/pool")
LLM_QUESTIONS = POOL_DIR / "llm_questions_v1.json"
OUTPUT = POOL_DIR / "candidates_v1.jsonl"
SEED = 42
LLM_TARGET = 60
EXCLUDED_PAGES = {"rsc-sandbox-test"}  # internal test page, not documentation

DOCS_SECTION = {
    "describing_ui": ["describing-the-ui", "your-first-component", "importing-and-exporting-components",
                      "writing-markup-with-jsx", "javascript-in-jsx-with-curly-braces",
                      "passing-props-to-a-component", "conditional-rendering", "rendering-lists",
                      "keeping-components-pure", "understanding-your-ui-as-a-tree"],
    "interactivity": ["adding-interactivity", "responding-to-events", "state-a-components-memory",
                      "render-and-commit", "state-as-a-snapshot", "queueing-a-series-of-state-updates",
                      "updating-objects-in-state", "updating-arrays-in-state"],
    "managing_state": ["managing-state", "reacting-to-input-with-state", "choosing-the-state-structure",
                       "sharing-state-between-components", "preserving-and-resetting-state",
                       "extracting-state-logic-into-a-reducer", "passing-data-deeply-with-context",
                       "scaling-up-with-reducer-and-context"],
    "escape_hatches": ["escape-hatches", "referencing-values-with-refs", "manipulating-the-dom-with-refs",
                       "synchronizing-with-effects", "you-might-not-need-an-effect",
                       "lifecycle-of-reactive-effects", "separating-events-from-effects",
                       "removing-effect-dependencies", "reusing-logic-with-custom-hooks"],
}
PAGE_TO_SECTION = {page: name for name, pages in DOCS_SECTION.items() for page in pages}

STYLES = {
    "user_wording": "Describe a problem or goal in plain words, the way a confused developer would. "
                    "Do not name the API, hook or term that the section is about.",
    "with_term": "Ask directly and mention the main API, hook or term the section is about.",
}
QUESTION_SCHEMA = {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def docs_section(page):
    return PAGE_TO_SECTION.get(page, "setup_and_other")


def ask_llm_for_question(section_text, style):
    prompt = (f"Here is a section of the React documentation:\n\n{section_text}\n\n"
              f"Write ONE question that a developer could ask and that this section answers. "
              f"{STYLES[style]} Keep it under 25 words. Respond with JSON.")
    payload = {"model": MODEL, "stream": False, "format": QUESTION_SCHEMA, "options": {"temperature": 0.7, "seed": SEED},
               "messages": [{"role": "user", "content": prompt}]}
    request = urllib.request.Request(OLLAMA_URL, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.loads(json.loads(response.read())["message"]["content"])["question"].strip()


def sample_sections(chunks):
    """One eligible chunk per page, then random extra chunks until LLM_TARGET, with a fixed seed."""
    rng = random.Random(SEED)
    eligible = [c for c in chunks if c["source"] not in EXCLUDED_PAGES
                and c["content_type"] in {"prose", "mixed"} and c["n_tokens"] >= 80]
    by_page = {}
    for c in eligible:
        by_page.setdefault(c["source"], []).append(c)
    picked = [rng.choice(group) for _, group in sorted(by_page.items())]
    rest = [c for c in eligible if c not in picked]
    picked += rng.sample(rest, max(0, LLM_TARGET - len(picked)))
    return picked[:LLM_TARGET]


def llm_questions(chunks):
    if LLM_QUESTIONS.exists():
        return load(LLM_QUESTIONS)
    rows = []
    for i, c in enumerate(sample_sections(chunks)):
        style = "user_wording" if i % 2 == 0 else "with_term"
        rows.append({"id": f"llm{i + 1:03d}", "question": ask_llm_for_question(c["text"], style), "style": style,
                     "source_chunk_id": c["chunk_id"], "relevant_doc_ids": [c["source"]],
                     "evidence_type": "code_heavy" if c["content_type"] == "code" else c["content_type"],
                     "evidence_depth": "page_intro" if c["start_char"] < 2000 else "deep_section"})
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    LLM_QUESTIONS.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    return rows


def question_bank(chunks):
    labels = load("evals/golden/query_taxonomy.json")["labels"]
    bank = [{"id": g["query_id"], "question": g["query"], "origin": "human_reviewed",
             "expected_behavior": "answer", "relevant_doc_ids": g["relevant_doc_ids"],
             "query_class": labels.get(g["query_id"]), "answerability": "in_scope"} for g in load("evals/golden/gold_set.json")]
    bank += [{"id": o["query_id"], "question": o["question"], "origin": "human_reviewed",
              "expected_behavior": "abstain", "relevant_doc_ids": [], "answerability": "out_of_scope_far"}
             for o in load("evals/golden/out_of_scope.json")]
    for n in load("evals/handwritten_negatives.json"):
        answerability = {"adjacent_out_of_scope": "out_of_scope_adjacent", "mixed_scope": "out_of_scope_adjacent"}
        bank.append({"id": n["id"], "question": n["question"], "origin": "handwritten_negative",
                     "expected_behavior": n["expected_behavior"], "negative_kind": n["kind"], "relevant_doc_ids": [],
                     "answerability": answerability.get(n["kind"], "in_scope")})
    seen = {b["question"].lower() for b in bank}
    for q in llm_questions(chunks):
        if q["question"].lower() in seen:
            continue  # exact duplicate of an existing question
        seen.add(q["question"].lower())
        bank.append({**q, "origin": "llm_generated", "expected_behavior": "answer", "answerability": "in_scope"})
    for b in bank:
        pages = b.get("relevant_doc_ids") or []
        b["docs_section"] = docs_section(pages[0]) if pages else None
        b["query_length"] = "short" if len(b["question"].split()) <= 4 else "long"
    return bank


def corpus_version():
    fp = Path("data/source_fingerprint.json")
    return hashlib.sha256(fp.read_bytes()).hexdigest()[:12] if fp.exists() else "unknown"


def trace_summary(trace_id):
    records = [json.loads(line) for line in (TRACE_DIR / f"{trace_id}.jsonl").read_text().splitlines()]
    out = {"latency_ms": {}, "prompt_tokens": 0, "output_tokens": 0, "context_chunk_ids": [], "top_logits": [],
           "pool_ranks": [], "gate_top_score": None}
    for r in records:
        attrs = r.get("attrs", {})
        if r.get("type") == "span":
            out["latency_ms"][r["stage"]] = round(out["latency_ms"].get(r["stage"], 0) + r["ms"], 1)
            if r["stage"] == "rerank":
                out.update(context_chunk_ids=attrs.get("context_chunk_ids", []),
                           top_logits=attrs.get("top_logits", []), pool_ranks=attrs.get("from_pool_ranks", []))
            if r["stage"] == "generate":
                out["prompt_tokens"] += attrs.get("prompt_tokens") or 0
                out["output_tokens"] += attrs.get("output_tokens") or 0
        elif r.get("stage") in {"fallback", "config"} and attrs.get("context_chunk_ids"):
            out["context_chunk_ids"] = attrs["context_chunk_ids"]
        elif r.get("stage") == "confidence_gate":
            out["gate_top_score"] = attrs.get("top_score")
    return out


def main() -> None:
    pipe = RerankPipeline()
    chunks_by_id = {c["chunk_id"]: c for c in pipe.chunks}
    bank = question_bank(pipe.chunks)
    orch = orchestrator(build(pipe))
    orch.run("warm-up question about useState")  # discarded: loads the model into GPU memory

    config = {"model": MODEL, "pool_n": POOL_N, "k": CONTEXT_K, "low_confidence": LOW_CONFIDENCE,
              "corpus_version": corpus_version()}
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        for i, item in enumerate(bank, 1):
            started = time.perf_counter()
            answer = orch.run(item["question"])
            wall = round((time.perf_counter() - started) * 1000, 1)
            t = trace_summary(answer.trace_id)
            retrieved = []
            for rank, cid in enumerate(t["context_chunk_ids"]):
                c = chunks_by_id[cid]
                retrieved.append({"chunk_id": cid, "page": c["source"], "section": c["section"], "text": c["text"],
                                  "rerank_logit": t["top_logits"][rank] if rank < len(t["top_logits"]) else None,
                                  "pool_rank": t["pool_ranks"][rank] if rank < len(t["pool_ranks"]) else None})
            record = {"candidate_id": f"c{i:03d}", **item,
                      "retrieved": retrieved,
                      "response": {"status": answer.status, "branch": answer.branch, "notice": answer.notice,
                                   "sentences": [{"text": s.text, "citations": list(s.citations)}
                                                 for s in answer.sentences]},
                      "pipeline_path": answer.branch,
                      "latency_ms": {**t["latency_ms"], "total": wall},
                      "tokens": {"prompt": t["prompt_tokens"], "output": t["output_tokens"]},
                      "gate_top_score": t["gate_top_score"], "trace_id": answer.trace_id, "config": config,
                      "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"{i:3}/{len(bank)} {record['origin']:20} {answer.branch:24} {item['question'][:60]}")

    rows = [json.loads(line) for line in open(OUTPUT, encoding="utf-8")]
    print(f"\n{len(rows)} candidates -> {OUTPUT}")
    print("by origin:", dict(Counter(r["origin"] for r in rows)))
    print("by branch:", dict(Counter(r["pipeline_path"] for r in rows)))


if __name__ == "__main__":
    main()
