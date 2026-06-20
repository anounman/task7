"""Gemini LLM service via LangChain (the only paid API in the platform).

Wraps ``ChatGoogleGenerativeAI`` and exposes helpers for:
  - campaign recommendation reasoning
  - the AI Marketing Advisor (natural-language insights)
  - executive / dashboard narrative summaries

Every call degrades gracefully: if no API key is configured or the call fails,
a deterministic template-based response is returned so the platform always
works (e.g. for offline demos). The ML numbers are always computed locally and
free — Gemini only narrates and reasons over them.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("gemini")


@lru_cache
def _get_llm():
    """Build a cached ChatGoogleGenerativeAI client, or None if unavailable."""
    if not settings.gemini_api_key:
        log.info("gemini_no_api_key_using_fallback")
        return None
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=settings.gemini_temperature,
        )
    except Exception as exc:  # pragma: no cover
        log.warning("gemini_init_failed", error=str(exc))
        return None


def available() -> bool:
    return _get_llm() is not None


def _invoke(system: str, user: str) -> str | None:
    llm = _get_llm()
    if llm is None:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        resp = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
        return resp.content if hasattr(resp, "content") else str(resp)
    except Exception as exc:
        log.warning("gemini_invoke_failed", error=str(exc))
        return None


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------
ADVISOR_SYSTEM = (
    "You are a senior marketing analytics advisor for Dr. Theiss Naturwaren, a "
    "German health, cosmetics, and wellness company. You explain data-driven "
    "findings in clear, concise business English. You NEVER invent numbers — use "
    "only the figures provided. You recommend actions but make clear that a human "
    "must approve any advertising spend."
)


def campaign_reasoning(context: dict[str, Any]) -> str:
    """Explain why a recommended campaign should perform well."""
    user = (
        "Write 2-4 sentences of reasoning for this campaign recommendation. "
        "Reference the audience, product, channel, timing, and expected ROI. "
        "Be specific and persuasive but grounded in the data.\n\n"
        f"Recommendation data (JSON):\n{json.dumps(context, default=str, indent=2)}"
    )
    out = _invoke(ADVISOR_SYSTEM, user)
    if out:
        return out.strip()
    # Deterministic fallback.
    return (
        f"The '{context.get('segment', 'target')}' segment shows strong fit for "
        f"{context.get('product', 'this product')} via {context.get('channel', 'the recommended channel')}. "
        f"Historically this audience engages most on {context.get('best_weekday', 'midweek')} "
        f"around {context.get('best_hour', 19)}:00, and the modelled conversion of "
        f"{round(float(context.get('expected_conversion', 0)) * 100, 1)}% yields an expected ROI of "
        f"{context.get('expected_roi', 0)}x. A human should approve the budget before launch."
    )


def marketing_insights(context: dict[str, Any]) -> str:
    """Generate the natural-language AI Marketing Advisor narrative (markdown)."""
    user = (
        "Produce a short markdown briefing (with a few bullet points) of the most "
        "actionable marketing insights from this analysis. Include at least one "
        "concrete, quantified recommendation (e.g. reorder reminder timing). "
        "Do not fabricate figures.\n\n"
        f"Analysis data (JSON):\n{json.dumps(context, default=str, indent=2)}"
    )
    out = _invoke(ADVISOR_SYSTEM, user)
    if out:
        return out.strip()
    return _fallback_insights(context)


def executive_summary(context: dict[str, Any]) -> str:
    """One-paragraph executive narrative for the dashboard."""
    user = (
        "Write a concise 3-5 sentence executive summary of the current customer "
        "base and marketing opportunity, grounded only in the provided metrics.\n\n"
        f"Metrics (JSON):\n{json.dumps(context, default=str, indent=2)}"
    )
    out = _invoke(ADVISOR_SYSTEM, user)
    if out:
        return out.strip()
    s = context
    return (
        f"The customer base spans {s.get('customers', 'N/A')} customers with an average "
        f"CLV of EUR {s.get('avg_clv', 'N/A')} and an average health score of "
        f"{s.get('avg_health_score', 'N/A')}/100. {s.get('high_churn_customers', 'Several')} "
        f"customers are at elevated churn risk and represent the clearest retention "
        f"opportunity. Targeted, well-timed campaigns to the highest-value segments are "
        f"expected to lift repeat purchases. All budget decisions require human approval."
    )


def _fallback_insights(context: dict[str, Any]) -> str:
    cycle = context.get("median_purchase_cycle_days", 42)
    return (
        "### Marketing insights\n\n"
        f"- Customers reorder roughly every **{cycle} days** on average; launching a "
        f"reminder campaign **5-7 days before** the predicted reorder date is expected to "
        "increase repeat purchases.\n"
        f"- **{context.get('dormant_customers', 'Some')}** customers are dormant and should "
        "enter a win-back flow with an incentive.\n"
        f"- High-value and VIP segments warrant premium, lower-frequency outreach to protect margin.\n\n"
        "_All recommendations require human approval before any spend._"
    )
