"""Stream event builders matching the frontend contract in frontend/lib/types.ts.

Events are emitted as newline-delimited JSON (NDJSON). The UI dispatches on
`type` and (for artifacts) `artifact_type`. Keep this in sync with the shell.

Trace status values: pending | running | done | warning | error
"""
from __future__ import annotations

import json
from typing import Any, Literal

TraceStatus = Literal["pending", "running", "done", "warning", "error"]


def trace(step: str, status: TraceStatus, message: str | None = None,
          duration_ms: int | None = None, details: str | None = None,
          label: str | None = None) -> dict[str, Any]:
    evt: dict[str, Any] = {"type": "trace", "step": step, "status": status}
    if message is not None:
        evt["message"] = message
    if duration_ms is not None:
        evt["durationMs"] = duration_ms
    if details is not None:
        evt["details"] = details
    if label is not None:
        evt["label"] = label
    return evt


def partial(content: str) -> dict[str, Any]:
    return {"type": "partial", "content": content}


def artifact(artifact_type: str, data: dict[str, Any]) -> dict[str, Any]:
    # The UI reads either top-level fields or a `data` envelope; we spread the
    # payload at the top level and also include it under `data` for renderers
    # that expect an envelope (json/generic fallback).
    return {"type": "artifact", "artifact_type": artifact_type, **data, "data": data}


def evaluation(data: dict[str, Any]) -> dict[str, Any]:
    return {"type": "evaluation", "data": data}


def human_review(required: bool, reason: str | None = None) -> dict[str, Any]:
    evt: dict[str, Any] = {"type": "human_review", "required": required}
    if reason is not None:
        evt["reason"] = reason
    return evt


def error(message: str) -> dict[str, Any]:
    return {"type": "error", "message": message}


def done() -> dict[str, Any]:
    return {"type": "done"}


def to_ndjson(event: dict[str, Any]) -> str:
    return json.dumps(event, default=str) + "\n"
