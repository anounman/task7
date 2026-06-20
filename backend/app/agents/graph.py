"""LangGraph assembly: wires the specialized agents into a stateful workflow.

Flow (intent-gated; nodes no-op when not requested):
  planner -> ingestion -> profiling -> behavior -> segmentation -> prediction
          -> recommendation -> human checkpoint -> evaluation -> insights -> analytics

Shared state carries results + confidence propagation; nodes retry internally.
The human-approval checkpoint emits a review signal and never commits spend.
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from app.agents import nodes
from app.agents.state import AgentState


@lru_cache
def build_graph():
    g = StateGraph(AgentState)

    g.add_node("planner", nodes.planner_node)
    g.add_node("ingestion", nodes.ingestion_node)
    g.add_node("profiling", nodes.profiling_node)
    g.add_node("behavior", nodes.behavior_node)
    g.add_node("segmentation", nodes.segmentation_node)
    g.add_node("prediction", nodes.prediction_node)
    g.add_node("recommendation", nodes.recommendation_node)
    g.add_node("checkpoint", nodes.scheduling_checkpoint_node)
    g.add_node("evaluation", nodes.evaluation_node)
    g.add_node("insights", nodes.insights_node)
    g.add_node("analytics", nodes.analytics_node)

    g.add_edge(START, "planner")
    g.add_edge("planner", "ingestion")
    g.add_edge("ingestion", "profiling")
    g.add_edge("profiling", "behavior")
    g.add_edge("behavior", "segmentation")
    g.add_edge("segmentation", "prediction")
    g.add_edge("prediction", "recommendation")
    g.add_edge("recommendation", "checkpoint")
    g.add_edge("checkpoint", "evaluation")
    g.add_edge("evaluation", "insights")
    g.add_edge("insights", "analytics")
    g.add_edge("analytics", END)

    return g.compile()
