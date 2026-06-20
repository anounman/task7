"""Shared LangGraph state and run context for the multi-agent workflow."""
from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Annotated, Any, Callable

from typing_extensions import TypedDict

import pandas as pd
from sqlalchemy.orm import Session


def merge_dicts(a: dict, b: dict) -> dict:
    out = dict(a or {})
    out.update(b or {})
    return out


@dataclass
class RunContext:
    """Non-serializable runtime handles passed through the graph.

    Holds the DB session, the event emitter (pushes NDJSON events to the
    streaming queue), and the parsed uploaded data.
    """
    db: Session
    emit: Callable[[dict[str, Any]], None]
    uploaded: pd.DataFrame | None = None
    uploaded_filename: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)


class AgentState(TypedDict, total=False):
    message: str
    task_id: str
    intent: dict[str, bool]
    ctx: RunContext
    # Accumulating result payload (merged across nodes).
    results: Annotated[dict[str, Any], merge_dicts]
    # Confidence scores propagated from each agent that produces one.
    confidences: Annotated[list[float], operator.add]
    errors: Annotated[list[str], operator.add]
    artifacts_emitted: Annotated[list[str], operator.add]
