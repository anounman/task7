"""LangGraph agent nodes.

Each node is a specialized agent that performs one stage of the pipeline,
emits safe trace events (workflow audit log — never chain-of-thought), and
contributes results + a confidence score to the shared state. Nodes no-op
cleanly when the planner's intent does not request them, and each is wrapped
with a small retry so a transient failure does not abort the whole run.
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Callable

from app.agents.state import AgentState, RunContext
from app.core.logging import get_logger
from app.ml import behavior, cleaning, prediction, profiling, recommend, segmentation, uplift
from app.ml.dataset import build_feature_frame, load_orders_frame
from app.ml.forecasting import forecast_revenue
from app.schemas import events
from app.services import gemini

log = get_logger("agents")

MAX_RETRIES = 2


def _run_node(state: AgentState, step: str, label: str, fn: Callable[[RunContext], dict]) -> dict:
    """Execute a node body with tracing + retry. Returns a results-merge dict."""
    ctx = state["ctx"]
    ctx.emit(events.trace(step, "running", f"{label} started", label=label))
    start = time.time()
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            result = fn(ctx)
            dur = int((time.time() - start) * 1000)
            ctx.emit(events.trace(step, "done", f"{label} complete", duration_ms=dur, label=label))
            return result
        except Exception as exc:  # retry then degrade
            last_err = exc
            log.warning("node_failed", step=step, attempt=attempt, error=str(exc))
            time.sleep(0.2)
    dur = int((time.time() - start) * 1000)
    ctx.emit(events.trace(step, "warning",
                          f"{label} skipped after error: {last_err}", duration_ms=dur, label=label))
    return {"results": {}, "errors": [f"{step}: {last_err}"]}


# ---------------------------------------------------------------------------
# Planner — derives intent from the user's message.
# ---------------------------------------------------------------------------

def planner_node(state: AgentState) -> dict:
    msg = (state.get("message") or "").lower()
    ctx = state["ctx"]
    has_file = ctx.uploaded is not None

    def has(*words: str) -> bool:
        return any(w in msg for w in words)

    intent = {
        "ingest": has_file or has("import", "upload", "load", "clean", "quality"),
        "profile": True,
        "behavior": True,
        "segment": not has("only forecast"),
        "predict": True,
        "recommend": has("campaign", "recommend", "target", "audience", "launch",
                         "send", "promote", "schedule", "best time") or not has("evaluate"),
        "evaluate": has("uplift", "performance", "after", "measure", "roas", "roi",
                        "results", "evaluate", "impact"),
        "insights": True,
    }
    ctx.emit(events.trace("planning", "done",
                          "Planned agent workflow", label="Planner",
                          details=f"Intent: {', '.join(k for k, v in intent.items() if v)}"))
    ctx.emit(events.partial("Analyzing the request and orchestrating the agent workflow...\n\n"))
    return {"intent": intent}


# ---------------------------------------------------------------------------
# Data Ingestion + Cleaning (data quality report).
# ---------------------------------------------------------------------------

def ingestion_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("ingest"):
        return {}

    def body(ctx: RunContext) -> dict:
        if ctx.uploaded is None:
            ctx.emit(events.partial("No file uploaded — analyzing existing customer database.\n\n"))
            return {"results": {"data_quality": {"note": "Used existing seeded database."}}}

        df = ctx.uploaded
        report = cleaning.assess_quality(df)
        cleaned, actions = cleaning.clean(df)
        report["cleaning_actions"] = actions
        _import_frame(ctx, cleaned)
        ctx.emit(events.artifact("data_quality", {
            "title": f"Data Quality Report — {ctx.uploaded_filename or 'upload'}",
            **report,
        }))
        ctx.emit(events.partial(
            f"Imported and validated {report['total_rows']} records "
            f"(quality score {report['quality_score']}).\n\n"
        ))
        return {"results": {"data_quality": report},
                "confidences": [report.get("quality_score", 0.8)]}

    return _run_node(state, "data_ingestion", "Data Ingestion & Cleaning", body)


def _import_frame(ctx: RunContext, df) -> None:
    """Upsert uploaded customer rows into the database."""
    from app.db.repositories import CustomerRepository

    repo = CustomerRepository(ctx.db)
    for _, row in df.iterrows():
        ext = str(row.get("customer_id") or row.get("external_id") or "").strip()
        if not ext:
            continue
        fields = {}
        for col in ["age", "gender", "country", "location", "favorite_category",
                    "marketing_channel", "payment_method", "device_type",
                    "email_opens", "email_clicks", "website_visits",
                    "session_duration", "cart_abandonment", "coupon_usage", "status"]:
            if col in df.columns and not _is_na(row.get(col)):
                fields[col] = row.get(col)
        repo.upsert(ext, email=row.get("email") if "email" in df.columns else None,
                    name=row.get("name") if "name" in df.columns else None, **fields)
    ctx.db.commit()


def _is_na(v) -> bool:
    try:
        import pandas as pd

        return pd.isna(v)
    except Exception:
        return v is None


# ---------------------------------------------------------------------------
# Customer Profiling.
# ---------------------------------------------------------------------------

def profiling_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("profile"):
        return {}

    def body(ctx: RunContext) -> dict:
        result = profiling.profile_customers(ctx.db, persist=True)
        return {"results": {"profile_summary": result.get("summary", {})},
                "confidences": [0.9]}

    return _run_node(state, "customer_profiling", "Customer Profiling (RFM / CLV)", body)


# ---------------------------------------------------------------------------
# Behavior Analysis.
# ---------------------------------------------------------------------------

def behavior_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("behavior"):
        return {}

    def body(ctx: RunContext) -> dict:
        result = behavior.analyze_behavior(ctx.db)
        return {"results": {"behavior": result}, "confidences": [0.85]}

    return _run_node(state, "behavior_analysis", "Behavior Analysis", body)


# ---------------------------------------------------------------------------
# Segmentation.
# ---------------------------------------------------------------------------

def segmentation_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("segment"):
        return {}

    def body(ctx: RunContext) -> dict:
        result = segmentation.segment_customers(ctx.db, persist=True)
        ctx.emit(events.artifact("segments", {
            "title": "Customer Segments",
            "segments": result["segments"],
            "distribution": result["distribution"],
            "silhouette": result["silhouette"],
            "k": result.get("k"),
        }))
        return {"results": {"segments": {k: v for k, v in result.items() if k != "frame"}},
                "confidences": [result.get("silhouette", 0.5) * 0.5 + 0.5]}

    return _run_node(state, "segmentation", "Customer Segmentation", body)


# ---------------------------------------------------------------------------
# Prediction + Forecasting.
# ---------------------------------------------------------------------------

def prediction_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("predict"):
        return {}

    def body(ctx: RunContext) -> dict:
        result = prediction.train_and_predict(ctx.db, persist=True)
        frame = result.pop("frame", None)
        fc = forecast_revenue(ctx.db)

        top_rows = []
        if frame is not None and not frame.empty:
            cols = ["external_id", "purchase_probability", "churn_risk",
                    "expected_revenue", "expected_clv"]
            cols = [c for c in cols if c in frame.columns]
            top = frame.sort_values("churn_risk", ascending=False).head(10)
            top_rows = top[cols].round(3).to_dict("records")

        ctx.emit(events.artifact("predictions", {
            "title": "Predictive Model Results",
            "summary": {k: v for k, v in result.items() if k != "metrics"},
            "metrics": result.get("metrics", {}),
            "top_features": result.get("top_features", {}),
            "at_risk_customers": top_rows,
        }))
        ctx.emit(events.artifact("forecast", {
            "title": "Revenue Forecast",
            **fc,
        }))
        avg_conf = result.get("metrics", {}).get("purchase", {}).get("auc", 0.7)
        return {"results": {"predictions": result, "forecast": fc},
                "confidences": [float(avg_conf) if isinstance(avg_conf, (int, float)) else 0.7]}

    return _run_node(state, "prediction", "Predictive Modeling & Forecasting", body)


# ---------------------------------------------------------------------------
# Campaign Recommendation + Scheduling.
# ---------------------------------------------------------------------------

def recommendation_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("recommend"):
        return {}

    def body(ctx: RunContext) -> dict:
        goal = state.get("message")
        rec = recommend.recommend_campaign(ctx.db, goal=goal, use_llm=True)
        schedule = recommend.schedule_recommendation(rec)
        rec["schedule"] = schedule
        recommend.persist_recommendation(ctx.db, rec)
        ctx.emit(events.artifact("campaign_recommendation", {
            "title": "Recommended Campaign",
            **rec,
        }))
        ctx.emit(events.partial(
            f"\n**Recommended campaign:** target *{rec['segment']}* with "
            f"*{rec['product']}* via **{rec['channel']}** on "
            f"**{rec['best_weekday']} at {rec['best_hour']}:30** "
            f"(confidence {round(rec['confidence'] * 100)}%).\n\n"
        ))
        return {"results": {"recommendation": rec}, "confidences": [rec.get("confidence", 0.6)]}

    return _run_node(state, "campaign_recommendation", "Campaign Recommendation", body)


def scheduling_checkpoint_node(state: AgentState) -> dict:
    """Human-approval checkpoint — never spends budget autonomously."""
    rec = state.get("results", {}).get("recommendation")
    ctx = state["ctx"]
    if rec:
        ctx.emit(events.trace("human_review", "warning",
                              "Campaign recommendation requires human approval before launch",
                              label="Human Approval Checkpoint"))
        ctx.emit(events.human_review(
            True,
            reason="A recommended campaign was generated. Approve before any budget is committed.",
        ))
    return {}


# ---------------------------------------------------------------------------
# Campaign Evaluation (uplift).
# ---------------------------------------------------------------------------

def evaluation_node(state: AgentState) -> dict:
    if not state.get("intent", {}).get("evaluate"):
        return {}

    def body(ctx: RunContext) -> dict:
        from app.db import models

        camp = (ctx.db.query(models.Campaign)
                .order_by(models.Campaign.id.desc()).first())
        result_row = None
        if camp:
            result_row = (ctx.db.query(models.CampaignResult)
                          .filter(models.CampaignResult.campaign_id == camp.id).first())
        if result_row:
            metrics = uplift.evaluate_metrics(
                sales_before=result_row.sales_before,
                sales_after=result_row.sales_after,
                contacts=1000, conversions=int(result_row.conversion_rate * 1000),
                cost=camp.budget or 1500.0,
                clicks=int(result_row.click_through_rate * 1000),
                opens=int(result_row.open_rate * 1000),
            )
            name = camp.name
        else:
            metrics = uplift.evaluate_campaign_window(ctx.db, datetime.utcnow())
            name = "Recent activity window"
        ctx.emit(events.artifact("uplift_report", {
            "title": f"Campaign Uplift — {name}",
            "campaign": name,
            **metrics,
        }))
        return {"results": {"uplift": metrics}, "confidences": [0.8]}

    return _run_node(state, "campaign_evaluation", "Campaign Evaluation (Uplift)", body)


# ---------------------------------------------------------------------------
# Executive Insights + Dashboard + Analytics (final).
# ---------------------------------------------------------------------------

def insights_node(state: AgentState) -> dict:
    def body(ctx: RunContext) -> dict:
        results = state.get("results", {})
        context = {
            **results.get("profile_summary", {}),
            **(results.get("behavior", {}).get("summary", {})),
            "predictions": results.get("predictions", {}).get("avg_churn_risk"),
            "high_churn_customers": results.get("predictions", {}).get("high_churn_customers"),
        }
        narrative = gemini.marketing_insights(context)
        ctx.emit(events.artifact("insights", {
            "title": "AI Marketing Advisor",
            "artifact_type_hint": "markdown",
            "content": narrative,
        }))
        return {"results": {"insights": narrative}}

    return _run_node(state, "executive_insights", "AI Marketing Advisor", body)


def analytics_node(state: AgentState) -> dict:
    def body(ctx: RunContext) -> dict:
        results = state.get("results", {})
        profile = results.get("profile_summary", {})
        behavior_sum = results.get("behavior", {}).get("summary", {})
        preds = results.get("predictions", {})
        segs = results.get("segments", {})

        exec_summary = gemini.executive_summary({**profile, **{
            "high_churn_customers": preds.get("high_churn_customers")}})

        dashboard = {
            "title": "Executive Dashboard",
            "kpis": {
                "customers": profile.get("customers"),
                "total_revenue": profile.get("total_revenue"),
                "avg_clv": profile.get("avg_clv"),
                "avg_health_score": profile.get("avg_health_score"),
                "high_churn_customers": preds.get("high_churn_customers"),
                "repeat_rate": behavior_sum.get("repeat_rate"),
            },
            "segment_distribution": segs.get("distribution", {}),
            "preferred_categories": profile.get("preferred_categories", {}),
            "monthly_revenue": profile.get("seasonality", {}).get("monthly_revenue", {}),
            "forecast": results.get("forecast", {}).get("points", []),
            "executive_summary": exec_summary,
        }
        ctx.emit(events.artifact("dashboard", dashboard))

        # Persist a few analytics rows.
        from app.db import models as m

        for metric, value in (dashboard["kpis"] or {}).items():
            if isinstance(value, (int, float)):
                ctx.db.add(m.Analytics(metric=metric, value=float(value)))
        ctx.db.commit()
        return {"results": {"dashboard": dashboard}}

    return _run_node(state, "analytics", "Analytics & Dashboard", body)
