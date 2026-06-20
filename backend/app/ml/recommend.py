"""Campaign recommendation & scheduling.

Derives the best audience, product, channel, weekday, hour, and month from
historical order timing and segment/prediction data, then estimates expected
conversion, revenue, and ROI. Gemini (via services.gemini) adds natural-language
reasoning. Recommendations always require human approval before any spend.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models
from app.ml.dataset import load_orders_frame
from app.services import gemini

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

# Channel priors (cost per contact, baseline conversion).
CHANNEL_PRIORS = {
    "email": {"cost": 0.02, "base_conv": 0.035},
    "sms": {"cost": 0.05, "base_conv": 0.05},
    "push": {"cost": 0.01, "base_conv": 0.025},
    "meta_ads": {"cost": 0.35, "base_conv": 0.02},
    "google_ads": {"cost": 0.45, "base_conv": 0.025},
}


def _best_timing(orders: pd.DataFrame) -> dict[str, Any]:
    """Best weekday / hour / month from historical order timestamps."""
    if orders.empty:
        return {"best_weekday": "Tuesday", "best_hour": 19, "best_month": "September"}
    dts = orders["order_date"]
    weekday = int(dts.dt.dayofweek.mode().iloc[0])
    month = int(dts.dt.month.mode().iloc[0])
    # Hour is usually absent in date-only data; infer from engagement heuristic.
    hour_counts = dts.dt.hour.value_counts()
    if hour_counts.index.nunique() > 1:
        best_hour = int(hour_counts.idxmax())
    else:
        best_hour = 19  # 7 PM default — peak consumer engagement window
    return {
        "best_weekday": WEEKDAYS[weekday],
        "best_hour": best_hour,
        "best_month": MONTHS[month - 1],
    }


def _pick_channel(segment: str | None) -> str:
    seg = (segment or "").lower()
    if "vip" in seg or "high value" in seg:
        return "email"
    if "churn" in seg or "risk" in seg or "inactive" in seg:
        return "sms"
    if "new" in seg:
        return "meta_ads"
    return "email"


def recommend_campaign(db: Session, *, segment: str | None = None,
                       product: str | None = None, goal: str | None = None,
                       use_llm: bool = True) -> dict[str, Any]:
    orders = load_orders_frame(db)

    # Resolve target segment: explicit, else largest by size.
    seg_rows = db.execute(
        select(models.CustomerSegment.segment_name).distinct()
    ).scalars().all()
    if segment is None and seg_rows:
        counts = {}
        for s in db.query(models.CustomerSegment).all():
            counts[s.segment_name] = counts.get(s.segment_name, 0) + 1
        segment = max(counts, key=counts.get) if counts else "All Customers"
    segment = segment or "All Customers"

    # Audience size + predicted response for the segment.
    seg_customer_ids = [
        r.customer_id for r in db.query(models.CustomerSegment)
        .filter(models.CustomerSegment.segment_name == segment).all()
    ]
    audience_size = len(seg_customer_ids) or db.query(models.Customer).count()

    preds = db.query(models.Prediction).all()
    pred_by_cust = {p.customer_id: p for p in preds}
    if seg_customer_ids:
        seg_preds = [pred_by_cust[c] for c in seg_customer_ids if c in pred_by_cust]
    else:
        seg_preds = preds
    avg_response = float(np.mean([p.campaign_response_prob or 0.03 for p in seg_preds])) if seg_preds else 0.04
    avg_purchase = float(np.mean([p.purchase_probability or 0.1 for p in seg_preds])) if seg_preds else 0.15

    # Product focus: explicit, else top category in segment orders.
    if product is None and not orders.empty:
        if seg_customer_ids:
            seg_orders = orders[orders["customer_id"].isin(seg_customer_ids)]
        else:
            seg_orders = orders
        if not seg_orders.empty and seg_orders["category"].notna().any():
            product = seg_orders["category"].mode().iloc[0]
    product = product or "Skincare"

    channel = _pick_channel(segment)
    prior = CHANNEL_PRIORS.get(channel, CHANNEL_PRIORS["email"])
    timing = _best_timing(orders)

    # Expected economics.
    expected_conversion = round(min(0.6, prior["base_conv"] * (1 + avg_response)), 4)
    aov = float(orders["amount"].mean()) if not orders.empty else 15.0
    conversions = audience_size * expected_conversion
    expected_revenue = round(conversions * aov, 2)
    cost = round(audience_size * prior["cost"], 2)
    margin = 0.4
    expected_profit = expected_revenue * margin - cost
    expected_roi = round((expected_profit / cost), 2) if cost else 0.0

    # Confidence from data volume + model agreement.
    confidence = round(min(0.97, 0.55 + 0.3 * min(1.0, audience_size / 200) +
                           0.12 * avg_purchase), 3)

    rec: dict[str, Any] = {
        "segment": segment,
        "audience": f"{segment} ({audience_size} customers)",
        "audience_size": audience_size,
        "product": product,
        "channel": channel,
        "best_weekday": timing["best_weekday"],
        "best_hour": timing["best_hour"],
        "best_month": timing["best_month"],
        "expected_conversion": expected_conversion,
        "expected_revenue": expected_revenue,
        "expected_cost": cost,
        "expected_roi": expected_roi,
        "confidence": confidence,
        "goal": goal,
        "requires_human_review": True,
    }
    rec["reasoning"] = (
        gemini.campaign_reasoning(rec) if use_llm
        else "Reasoning generation skipped."
    )
    return rec


def persist_recommendation(db: Session, rec: dict[str, Any]) -> models.Recommendation:
    obj = models.Recommendation(
        segment=rec.get("segment"), audience=rec.get("audience"),
        product=rec.get("product"), channel=rec.get("channel"),
        best_weekday=rec.get("best_weekday"), best_hour=rec.get("best_hour"),
        best_month=rec.get("best_month"),
        expected_conversion=rec.get("expected_conversion"),
        expected_revenue=rec.get("expected_revenue"),
        expected_roi=rec.get("expected_roi"),
        confidence=rec.get("confidence", 0.0),
        reasoning=rec.get("reasoning"),
        requires_human_review=rec.get("requires_human_review", True),
    )
    db.add(obj)
    db.commit()
    return obj


def schedule_recommendation(rec: dict[str, Any], from_date: datetime | None = None) -> dict[str, Any]:
    """Resolve the next concrete datetime matching the recommended weekday/hour."""
    from_date = from_date or datetime.utcnow()
    target_dow = WEEKDAYS.index(rec.get("best_weekday", "Tuesday"))
    days_ahead = (target_dow - from_date.weekday()) % 7
    days_ahead = days_ahead or 7
    scheduled = from_date.replace(hour=int(rec.get("best_hour", 19)),
                                  minute=30, second=0, microsecond=0) + timedelta(days=days_ahead)
    return {
        "scheduled_for": scheduled.isoformat(),
        "weekday": rec.get("best_weekday"),
        "hour": rec.get("best_hour"),
        "confidence": rec.get("confidence"),
    }
