"""Aggregation service for analytics & the executive dashboard.

Reads persisted metrics from the DB (fast) and assembles the dashboard payload
shared by the REST dashboard endpoint and the analytics agent.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import models
from app.ml.forecasting import forecast_revenue
from app.services import gemini


def kpi_snapshot(db: Session) -> dict[str, Any]:
    n_customers = db.query(func.count(models.Customer.id)).scalar() or 0
    total_revenue = db.query(func.coalesce(func.sum(models.Order.amount), 0.0)).scalar() or 0.0
    avg_clv = db.query(func.coalesce(func.avg(models.Customer.clv), 0.0)).scalar() or 0.0
    avg_health = db.query(func.coalesce(func.avg(models.Customer.health_score), 0.0)).scalar() or 0.0
    high_churn = (db.query(func.count(models.Prediction.id))
                  .filter(models.Prediction.churn_risk > 0.6).scalar() or 0)
    return {
        "customers": int(n_customers),
        "total_revenue": round(float(total_revenue), 2),
        "avg_clv": round(float(avg_clv), 2),
        "avg_health_score": round(float(avg_health), 1),
        "high_churn_customers": int(high_churn),
    }


def segment_distribution(db: Session) -> dict[str, int]:
    rows = (db.query(models.CustomerSegment.segment_name, func.count())
            .group_by(models.CustomerSegment.segment_name).all())
    return {name: int(count) for name, count in rows}


def monthly_revenue(db: Session) -> dict[int, float]:
    # DB-agnostic: aggregate month in Python from (date, amount) rows.
    rows = db.query(models.Order.order_date, models.Order.amount).all()
    out: dict[int, float] = {}
    for dt, amount in rows:
        if dt is None:
            continue
        out[dt.month] = round(out.get(dt.month, 0.0) + float(amount or 0.0), 2)
    return dict(sorted(out.items()))


def country_revenue(db: Session) -> dict[str, float]:
    rows = (db.query(models.Customer.country, func.sum(models.Order.amount))
            .join(models.Order, models.Order.customer_id == models.Customer.id)
            .group_by(models.Customer.country).all())
    return {c or "Unknown": round(float(t), 2) for c, t in rows}


def build_dashboard(db: Session, with_llm: bool = True) -> dict[str, Any]:
    kpis = kpi_snapshot(db)
    dist = segment_distribution(db)
    fc = forecast_revenue(db)
    summary = (gemini.executive_summary(kpis) if with_llm
               else "Executive summary unavailable.")
    return {
        "title": "Executive Dashboard",
        "kpis": kpis,
        "segment_distribution": dist,
        "monthly_revenue": monthly_revenue(db),
        "country_revenue": country_revenue(db),
        "forecast": fc.get("points", []),
        "executive_summary": summary,
    }
