"""POST /api/run — the single endpoint the agent-console UI shell calls.

Accepts multipart form data (message, task_id, files[]) and responds with a
streaming NDJSON event feed consumed by frontend/lib/streamClient.ts.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse

from app.core.deps import verify_run_access
from app.core.logging import get_logger
from app.schemas import events
from app.services.streaming import run_workflow_stream

router = APIRouter(prefix="/api", tags=["agent"])
log = get_logger("run")


@router.post("/run")
async def run_agent(
    message: str = Form(""),
    task_id: str = Form("marketing_intelligence"),
    files: list[UploadFile] = File(default=[]),
    _: None = Depends(verify_run_access),
):
    # Read files eagerly (they live in the request scope) before streaming.
    file_payload: list[tuple[str, bytes]] = []
    for f in files or []:
        try:
            content = await f.read()
            file_payload.append((f.filename or "upload", content))
        except Exception as exc:  # pragma: no cover
            log.warning("file_read_failed", filename=f.filename, error=str(exc))

    log.info("run_started", task_id=task_id, files=len(file_payload),
             message_len=len(message or ""))

    async def stream():
        try:
            async for chunk in run_workflow_stream(message, task_id, file_payload):
                yield chunk
        except Exception as exc:  # pragma: no cover - final safety net
            log.error("stream_failed", error=str(exc))
            yield events.to_ndjson(events.error(f"Stream failed safely: {exc}"))
            yield events.to_ndjson(events.done())

    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
