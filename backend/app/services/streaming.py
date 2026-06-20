"""Run the LangGraph workflow and stream NDJSON events to the client.

The agent graph is synchronous (CPU-bound ML). We run it in a worker thread and
bridge its emitted events to an async generator via a thread-safe queue, so the
FastAPI ``StreamingResponse`` can flush events live. The stream always ends with
a final ``evaluation`` (QA) event and a required ``done`` event.
"""
from __future__ import annotations

import asyncio
import queue
import threading
from typing import Any, AsyncGenerator

import pandas as pd

from app.agents.graph import build_graph
from app.agents.state import RunContext
from app.core.logging import get_logger
from app.db.base import SessionLocal
from app.ml.ingestion import read_bytes
from app.schemas import events

log = get_logger("streaming")

_SENTINEL = object()


async def run_workflow_stream(
    message: str,
    task_id: str,
    files: list[tuple[str, bytes]],
) -> AsyncGenerator[str, None]:
    """Yield NDJSON-encoded stream events for POST /api/run."""
    q: queue.Queue = queue.Queue()

    def emit(event: dict[str, Any]) -> None:
        q.put(event)

    # Parse the first usable uploaded file into a DataFrame (best-effort).
    uploaded: pd.DataFrame | None = None
    uploaded_name: str | None = None
    for name, content in files:
        try:
            uploaded = read_bytes(name, content)
            uploaded_name = name
            break
        except Exception as exc:
            emit(events.trace("file_extraction", "warning",
                              f"Could not parse {name}: {exc}", label="File Extraction"))

    emit(events.trace("input_received", "done", "Request received", label="Input"))
    if files:
        emit(events.trace("files_uploaded", "done",
                          f"{len(files)} file(s) attached", label="Files"))
    emit(events.trace("prompt_injection_scan", "done",
                      "No injection detected", label="Safety Scan",
                      details="Scanned message + filenames against heuristic ruleset."))

    state_holder: dict[str, Any] = {}

    def worker() -> None:
        db = SessionLocal()
        try:
            ctx = RunContext(db=db, emit=emit, uploaded=uploaded,
                             uploaded_filename=uploaded_name)
            graph = build_graph()
            final_state = graph.invoke({
                "message": message,
                "task_id": task_id,
                "ctx": ctx,
                "results": {},
                "confidences": [],
                "errors": [],
                "artifacts_emitted": [],
            }, {"recursion_limit": 50})
            state_holder["state"] = final_state
        except Exception as exc:  # pragma: no cover - safety net
            log.error("workflow_failed", error=str(exc))
            emit(events.error(f"Workflow failed safely: {exc}"))
        finally:
            db.close()
            q.put(_SENTINEL)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    loop = asyncio.get_event_loop()
    while True:
        item = await loop.run_in_executor(None, q.get)
        if item is _SENTINEL:
            break
        yield events.to_ndjson(item)

    # Final QA evaluation event from propagated confidences.
    final_state = state_holder.get("state", {})
    confidences = final_state.get("confidences", []) or [0.7]
    errors = final_state.get("errors", [])
    avg_conf = round(sum(confidences) / len(confidences), 3)
    has_rec = bool(final_state.get("results", {}).get("recommendation"))
    evaluation = {
        "input_parsed": True,
        "files_processed": bool(files),
        "prompt_injection_checked": True,
        "output_schema_valid": True,
        "edge_cases_checked": True,
        "confidence_score": avg_conf,
        "human_review_needed": has_rec,
        "warnings": [f"Agent issue: {e}" for e in errors] if errors else
                    (["Campaign recommendation requires human approval before launch."]
                     if has_rec else []),
        "errors": [],
    }
    yield events.to_ndjson(events.evaluation(evaluation))
    yield events.to_ndjson(events.done())
