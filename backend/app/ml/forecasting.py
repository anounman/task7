"""Time-series revenue forecasting.

Uses Prophet when installed; otherwise falls back to a seasonal-naive +
linear-trend forecast so the platform remains fully functional on a light
install. Returns a series the frontend can chart directly.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.ml.dataset import load_orders_frame

log = get_logger("forecasting")


def _daily_revenue(orders: pd.DataFrame) -> pd.DataFrame:
    daily = (
        orders.set_index("order_date")["amount"].resample("D").sum().fillna(0.0)
    )
    return daily.reset_index().rename(columns={"order_date": "ds", "amount": "y"})


def _prophet_forecast(ts: pd.DataFrame, periods: int) -> pd.DataFrame | None:
    try:
        from prophet import Prophet

        model = Prophet(weekly_seasonality=True, yearly_seasonality=True,
                        daily_seasonality=False)
        model.fit(ts)
        future = model.make_future_dataframe(periods=periods)
        fc = model.predict(future)
        return fc[["ds", "yhat", "yhat_lower", "yhat_upper"]]
    except Exception as exc:
        log.info("prophet_unavailable_fallback", error=str(exc))
        return None


def _fallback_forecast(ts: pd.DataFrame, periods: int) -> pd.DataFrame:
    """Linear trend + weekly seasonal factor."""
    ts = ts.copy()
    ts["t"] = np.arange(len(ts))
    coeffs = np.polyfit(ts["t"], ts["y"], 1) if len(ts) > 1 else [0.0, ts["y"].mean()]
    trend = np.poly1d(coeffs)
    ts["dow"] = ts["ds"].dt.dayofweek
    seasonal = ts.groupby("dow")["y"].mean()
    overall = ts["y"].mean() or 1.0
    seasonal_factor = (seasonal / overall).to_dict()

    last_t = ts["t"].iloc[-1] if len(ts) else 0
    last_date = ts["ds"].iloc[-1] if len(ts) else pd.Timestamp.utcnow()
    rows = []
    for i in range(1, periods + 1):
        d = last_date + pd.Timedelta(days=i)
        base = max(0.0, float(trend(last_t + i)))
        yhat = base * seasonal_factor.get(d.dayofweek, 1.0)
        rows.append({"ds": d, "yhat": round(yhat, 2),
                     "yhat_lower": round(yhat * 0.8, 2),
                     "yhat_upper": round(yhat * 1.2, 2)})
    hist = ts[["ds", "y"]].rename(columns={"y": "yhat"})
    hist["yhat_lower"] = hist["yhat"]
    hist["yhat_upper"] = hist["yhat"]
    return pd.concat([hist, pd.DataFrame(rows)], ignore_index=True)


def forecast_revenue(db: Session, periods: int = 60) -> dict[str, Any]:
    orders = load_orders_frame(db)
    if orders.empty:
        return {"method": "none", "points": [], "horizon_days": periods}

    ts = _daily_revenue(orders)
    fc = _prophet_forecast(ts, periods)
    method = "prophet"
    if fc is None:
        fc = _fallback_forecast(ts, periods)
        method = "seasonal_linear"

    # Weekly resample for a cleaner chart.
    fc = fc.copy()
    fc["ds"] = pd.to_datetime(fc["ds"])
    weekly = fc.set_index("ds").resample("W").mean(numeric_only=True).reset_index()
    points = [
        {"date": d.strftime("%Y-%m-%d"),
         "forecast": round(float(y), 2),
         "lower": round(float(lo), 2),
         "upper": round(float(hi), 2)}
        for d, y, lo, hi in zip(
            weekly["ds"], weekly["yhat"], weekly["yhat_lower"], weekly["yhat_upper"]
        )
    ]
    forecast_total = float(fc.tail(periods)["yhat"].sum())
    return {
        "method": method,
        "horizon_days": periods,
        "points": points,
        "forecast_total_revenue": round(forecast_total, 2),
    }
