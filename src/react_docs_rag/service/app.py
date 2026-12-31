"""HTTP service around the orchestrated RAG pipeline.

  POST /v1/answer   question in, answer + citations + trace id out
  GET  /v1/health   index sync, corpus freshness, LLM reachability, config summary

Run:  uvicorn react_docs_rag.service.app:app --env-file .env
"""
import hashlib
import json
import time
import urllib.request
from collections import OrderedDict
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

from ..generation.answer import OLLAMA_URL
from ..index.freshness import CORPUS_DIR, FINGERPRINT, check_freshness, check_sync, fingerprint
from ..pipeline.orchestrator import Orchestrator
from ..pipeline.stages import Generator, Reranker, Retriever, Validator
from ..pipeline.tracing import TRACE_DIR
from ..retrieval.rerank import RerankPipeline
from .config import load_settings

API_VERSION = "v1"
state = {}


class AnswerRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    source_filter: Optional[str] = Field(default=None, description="restrict retrieval to one doc id")


class Citation(BaseModel):
    label: str
    chunk_id: str
    page: str
    section: str


class SentenceOut(BaseModel):
    text: str
    citations: List[str]


class AnswerResponse(BaseModel):
    api_version: str
    status: str  # answered | abstained | no_results | degraded_sources_only
    branch: str
    sentences: List[SentenceOut]
    citations: List[Citation]
    notice: Optional[str]
    trace_id: str
    corpus_version: str
    cached: bool
    latency_ms: float
    trace: Optional[List[dict]] = None  # stage records; returned only when RAG_EXPOSE_TRACES is on (dev)


def corpus_version() -> str:
    """Hash of the source fingerprint the index was built from; changes on any re-index."""
    if not FINGERPRINT.exists():
        return "unknown"
    return hashlib.sha256(FINGERPRINT.read_bytes()).hexdigest()[:12]


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    pipe = RerankPipeline()  # loads models once, not per request
    state.update(
        settings=settings, chunks_by_id={c["chunk_id"]: c for c in pipe.chunks}, pipe=pipe,
        orchestrator=Orchestrator(
            Retriever(pipe.embedder, pipe.bm25, pipe.vectors, pipe.chunks), Reranker(pipe.reranker),
            Generator(), Validator(), low_confidence=settings.low_confidence,
            pool_n=settings.pool_n, k=settings.k, use_reranker=settings.rerank_enabled),
        cache=OrderedDict(),
    )
    yield
    state.clear()


app = FastAPI(title="React docs RAG", version="1.0.0", lifespan=lifespan)


def read_trace(trace_id: str) -> list:
    path = TRACE_DIR / f"{trace_id}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def cache_get(key):
    cache = state["cache"]
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    return None


def cache_put(key, value):
    settings, cache = state["settings"], state["cache"]
    cache[key] = value
    while len(cache) > settings.cache_size:
        cache.popitem(last=False)


@app.post(f"/{API_VERSION}/answer", response_model=AnswerResponse)
def answer(request: AnswerRequest) -> AnswerResponse:
    started = time.perf_counter()
    settings, version = state["settings"], corpus_version()
    # Cache key includes corpus_version: a re-index never serves yesterday's answer.
    key = (version, " ".join(request.question.lower().split()), request.source_filter)
    if settings.cache_enabled and (hit := cache_get(key)):
        return hit.model_copy(update={"cached": True, "latency_ms": round((time.perf_counter() - started) * 1000, 1)})

    result = state["orchestrator"].run(request.question, source_filter=request.source_filter)
    chunks = state["chunks_by_id"]
    citations = [Citation(label=label, chunk_id=cid, page=chunks[cid]["source"], section=chunks[cid]["section"])
                 for label, cid in result.sources.items()]
    response = AnswerResponse(
        api_version=API_VERSION, status=result.status, branch=result.branch,
        sentences=[SentenceOut(text=s.text, citations=list(s.citations)) for s in result.sentences],
        citations=citations, notice=result.notice, trace_id=result.trace_id, corpus_version=version,
        cached=False, latency_ms=round((time.perf_counter() - started) * 1000, 1),
        trace=read_trace(result.trace_id) if settings.expose_traces else None)
    if settings.cache_enabled and result.status == "answered":
        cache_put(key, response)
    return response


@app.get(f"/{API_VERSION}/health")
def health() -> dict:
    settings, pipe = state["settings"], state["pipe"]
    try:
        with urllib.request.urlopen(OLLAMA_URL.replace("/api/chat", "/api/tags"), timeout=2):
            llm = "reachable"
    except Exception:
        llm = "unreachable"
    if FINGERPRINT.exists():
        fresh = check_freshness(json.loads(FINGERPRINT.read_text()), fingerprint(CORPUS_DIR))
        freshness = "fresh" if not any(fresh.values()) else {k: len(v) for k, v in fresh.items()}
    else:
        freshness = "unknown (run react_docs_rag.index.freshness snapshot)"
    index_in_sync = check_sync(len(pipe.vectors), len(pipe.chunks))
    ok = index_in_sync and llm == "reachable" and freshness == "fresh"
    return {"status": "ok" if ok else "degraded", "api_version": API_VERSION, "env": settings.env,
            "index_in_sync": index_in_sync, "corpus_version": corpus_version(), "freshness": freshness,
            "llm": llm, "reranker_enabled": settings.rerank_enabled, "cache_enabled": settings.cache_enabled}
