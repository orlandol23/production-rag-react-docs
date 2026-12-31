"""How much context does the sentence that answers need?

The reranker pool usually holds that sentence, and the final context often loses it. This measures,
with no language model, how often it survives for each number of chunks, with and without widening
each chunk to its neighbours. Tokens are the price: the generator reads all of them.

Usage: python -m experiments.context_size
Output: results/context_size.json, discussed in docs/ANSWER_QUALITY_REPORT.md
"""
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from evals.metrics import evidence_recall
from evals.questions import load_questions
from react_docs_rag.defaults import POOL_N
from react_docs_rag.pipeline.stages import Reranker, Retriever
from react_docs_rag.retrieval.rerank import RerankPipeline

OUTPUT = Path("results/context_size.json")
SIZES = (3, 5, 8, 10, 15, POOL_N)


def measure(contexts: dict, questions: list, token_count) -> dict:
    """`contexts` maps a question id to the texts the generator would read."""
    recall = [evidence_recall([e["quote"] for e in q["evidence"]], contexts[q["id"]]) for q in questions]
    tokens = [sum(token_count(text) for text in contexts[q["id"]]) for q in questions]
    return {"evidence": round(float(np.mean(recall)), 4), "median_tokens": int(np.median(tokens))}


def main() -> None:
    pipe = RerankPipeline()
    retriever = Retriever(pipe.embedder, pipe.bm25, pipe.vectors, pipe.chunks)
    reranker = Reranker(pipe.reranker)
    tokenizer = pipe.embedder.tokenizer
    tokenizer.model_max_length = 10**9  # counting only

    def token_count(text: str) -> int:
        return len(tokenizer.encode(text, add_special_tokens=False))

    rows = []
    for split in ("dev", "test"):
        questions = [q for q in load_questions(split) if q["answerable"]]
        ranked = {q["id"]: reranker.rerank(retriever.retrieve(q["question"], POOL_N), POOL_N) for q in questions}
        for k in SIZES:
            for widened in (False, True):
                contexts = {}
                for question_id, full in ranked.items():
                    context = replace(full, sources=full.sources[:k])
                    context = pipe.expander.expand(context) if widened else context
                    contexts[question_id] = [source.text for source in context.sources]
                result = measure(contexts, questions, token_count)
                rows.append({"split": split, "chunks": k, "widened": widened, **result})
                print("RECORD context_size " + json.dumps({"id": f"{split}-{k:02}-{widened}", **rows[-1]}), flush=True)
    OUTPUT.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
