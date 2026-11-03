"""Stage-level tracing: one trace per request, one JSON line per span or event.

Spans record duration, status and small diagnostic attributes (ids, scores, counts).
Full chunk texts are not logged: they are large and, in production, may hold sensitive data.
"""
import json
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

TRACE_DIR = Path("results/traces")


class Tracer:
    def __init__(self, question: str):
        self.trace_id = uuid.uuid4().hex[:12]
        self.question = question
        self.records = []

    @contextmanager
    def span(self, stage: str):
        record = {"trace_id": self.trace_id, "type": "span", "stage": stage, "status": "ok", "attrs": {}}
        start = time.perf_counter()
        try:
            yield record["attrs"]
        except Exception as error:
            record["status"] = "error"
            record["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            record["ms"] = round((time.perf_counter() - start) * 1000, 1)
            self.records.append(record)

    def event(self, stage: str, **attrs) -> None:
        self.records.append({"trace_id": self.trace_id, "type": "event", "stage": stage, "attrs": attrs})

    def save(self, name: str = "") -> Path:
        TRACE_DIR.mkdir(parents=True, exist_ok=True)
        path = TRACE_DIR / f"{name or self.trace_id}.jsonl"
        header = {"trace_id": self.trace_id, "type": "request", "question": self.question}
        path.write_text("\n".join(json.dumps(r) for r in [header] + self.records) + "\n", encoding="utf-8")
        return path
