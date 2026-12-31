"""Does a different index, embedding model or reranker find the answer more often?

Each variant changes one thing. All are measured on the 32 reviewed queries (v1) and on the
answerable questions of set v2, split into dev (choose) and test (report).

  page hit@5, MRR@5   the right page is among the top 5 pages of the hybrid search
  evidence@25, @5     the quoted sentence that answers is in the reranker pool, in its top 5

Usage: python -m experiments.retrieval_variants --variants current titled_everywhere
Output: results/retrieval_variants/<variant>.json, summarized in docs/ANSWER_QUALITY_REPORT.md
"""
import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from evals.metrics import doc_order, evidence_recall, first_relevant_rank, hit_rate, mean_reciprocal_rank
from evals.questions import load_questions
from react_docs_rag.defaults import CHUNK_STRATEGY, DATA, EMBEDDER, POOL_N, RANKING_K, RERANKER
from react_docs_rag.files import load_json, load_jsonl
from react_docs_rag.models import load_embedder, load_reranker
from react_docs_rag.retrieval.fusion import rrf
from react_docs_rag.retrieval.lexical import BM25Index

RESULTS = Path("results/retrieval_variants")
INTERNAL_PAGE = "rsc-sandbox-test"  # a test page of the react.dev repository, not documentation


@dataclass(frozen=True)
class Variant:
    embedder: str = EMBEDDER
    query_prompt: str = ""
    reranker: str = RERANKER
    title_in_dense: bool = False
    title_in_bm25: bool = False
    title_in_reranker: bool = False
    drop_internal_page: bool = False


VARIANTS = {
    "current": Variant(),
    "no_internal_page": Variant(drop_internal_page=True),
    "titled_dense": Variant(title_in_dense=True),
    "titled_everywhere": Variant(title_in_dense=True, title_in_bm25=True, title_in_reranker=True),
    "bge_small": Variant(embedder="BAAI/bge-small-en-v1.5",
                         query_prompt="Represent this sentence for searching relevant passages: "),
    "qwen3_embedding": Variant(embedder="Qwen/Qwen3-Embedding-0.6B",
                               query_prompt="Instruct: Given a web search query, retrieve relevant passages that "
                                            "answer the query\nQuery:"),
    "bge_reranker": Variant(reranker="BAAI/bge-reranker-base"),
    "mxbai_reranker": Variant(reranker="mixedbread-ai/mxbai-rerank-xsmall-v1"),
}


def titled(chunk: dict) -> str:
    return f"{chunk['title']} > {chunk['section']}\n{chunk['text']}"


class VariantSearch:
    def __init__(self, variant: Variant, chunks: list):
        self.variant = variant
        self.chunks = [c for c in chunks if not (variant.drop_internal_page and c["source"] == INTERNAL_PAGE)]
        self.embedder, self.reranker = load_embedder(variant.embedder), load_reranker(variant.reranker)
        self.vectors = self.embedder.encode(self.texts(variant.title_in_dense), normalize_embeddings=True, batch_size=32)
        self.bm25 = BM25Index([{"text": text} for text in self.texts(variant.title_in_bm25)])
        self.pair_texts = self.texts(variant.title_in_reranker)

    def texts(self, with_title: bool) -> list:
        return [titled(c) if with_title else c["text"] for c in self.chunks]

    def order(self, question: str) -> np.ndarray:
        query = self.embedder.encode(self.variant.query_prompt + question, normalize_embeddings=True)
        return np.argsort(-rrf(self.vectors @ query, self.bm25.scores(question)))

    def rerank(self, question: str, pool) -> list:
        scores = self.reranker.predict([(question, self.pair_texts[i]) for i in pool])
        return [pool[j] for j in np.argsort(-np.asarray(scores))]


def question_groups() -> dict:
    v1 = [{"id": g["query_id"], "question": g["query"], "relevant_pages": g["relevant_doc_ids"], "evidence": []}
          for g in load_json("evals/golden/gold_set.json")]
    return {"v1": v1, **{split: [q for q in load_questions(split) if q["answerable"]] for split in ("dev", "test")}}


def measure(search: VariantSearch, questions: list) -> dict:
    ranks, in_pool, in_context, rows = [], [], [], []
    for q in questions:
        order = search.order(q["question"])
        pool = [int(i) for i in order[:POOL_N]]
        context = search.rerank(q["question"], pool)[:RANKING_K]
        ranks.append(first_relevant_rank(doc_order(order, search.chunks), set(q["relevant_pages"])))
        row = {"id": q["id"], "rank": ranks[-1]}
        if quotes := [e["quote"] for e in q["evidence"]]:
            in_pool.append(evidence_recall(quotes, [search.chunks[i]["text"] for i in pool]))
            in_context.append(evidence_recall(quotes, [search.chunks[i]["text"] for i in context]))
            row.update(evidence_in_pool=in_pool[-1], evidence_in_context=in_context[-1])
        rows.append(row)
    metrics = {"hit@5": hit_rate(ranks), "mrr@5": mean_reciprocal_rank(ranks)}
    if in_pool:
        metrics.update({"evidence@25": float(np.mean(in_pool)), "evidence@5": float(np.mean(in_context))})
    return {"metrics": {name: round(value, 4) for name, value in metrics.items()}, "per_question": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    args = parser.parse_args()
    chunks = load_jsonl(DATA / "chunks" / f"{CHUNK_STRATEGY}.jsonl")
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name in args.variants:
        started = time.perf_counter()
        search = VariantSearch(VARIANTS[name], chunks)
        built = time.perf_counter()
        groups = {group: measure(search, questions) for group, questions in question_groups().items()}
        n_questions = sum(len(g["per_question"]) for g in groups.values())
        result = {"variant": name, "groups": groups, "index_seconds": round(built - started, 1),
                  "ms_per_question": round((time.perf_counter() - built) * 1000 / n_questions)}
        line = json.dumps(result)
        (RESULTS / f"{name}.json").write_text(line + "\n", encoding="utf-8")
        print(f"RECORD {line}", flush=True)


if __name__ == "__main__":
    main()
