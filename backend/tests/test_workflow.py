"""Integration test: the LangGraph workflow streams the expected events."""
import json

import pytest

from app.services.streaming import run_workflow_stream


@pytest.mark.asyncio
async def test_workflow_emits_artifacts_and_done():
    events = []
    async for line in run_workflow_stream(
        "Analyze our customers, recommend a campaign, and measure uplift",
        "marketing_intelligence", [],
    ):
        events.append(json.loads(line))

    types = [e["type"] for e in events]
    assert types[-1] == "done", "stream must end with a done event"
    assert "evaluation" in types
    assert "human_review" in types  # recommendation triggers approval checkpoint

    artifact_types = {e["artifact_type"] for e in events if e["type"] == "artifact"}
    # Core artifacts the pipeline should produce.
    for expected in {"segments", "predictions", "campaign_recommendation",
                     "uplift_report", "dashboard", "insights"}:
        assert expected in artifact_types, f"missing artifact: {expected}"

    # Confidence propagation produced a numeric evaluation score.
    eval_evt = next(e for e in events if e["type"] == "evaluation")
    assert 0.0 <= eval_evt["data"]["confidence_score"] <= 1.0


@pytest.mark.asyncio
async def test_workflow_handles_uploaded_csv():
    csv = (b"customer_id,age,country,favorite_category,email\n"
           b"CUST-99001,33,Germany,Skincare,a@example.com\n"
           b"CUST-99001,33,Germany,Skincare,a@example.com\n"  # duplicate
           b"CUST-99002,250,Germany,Supplements,bad-email\n")  # invalid age + email
    events = []
    async for line in run_workflow_stream(
        "Import and clean this customer file", "marketing_intelligence",
        [("upload.csv", csv)],
    ):
        events.append(json.loads(line))

    artifact_types = {e["artifact_type"] for e in events if e["type"] == "artifact"}
    assert "data_quality" in artifact_types
    assert events[-1]["type"] == "done"
