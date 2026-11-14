"""
ULTRON Stage 7: LangGraph StateGraph Builder
Assembles the Root Mission Execution Graph with conditional routing, nodes, and checkpointer.
"""

from typing import Any, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

try:
    from backend.app.modules.agent_runtime.persistence import get_persistent_checkpointer
except ImportError:
    get_persistent_checkpointer = None

from backend.app.modules.agent_runtime.graph.state import UltronMissionState
from backend.app.modules.agent_runtime.graph.nodes import (
    understand_objective,
    fast_response_node,
    create_mission_plan,
    discover_capabilities,
    guardian_check,
    wait_for_approval_node,
    delegate_specialists,
    collect_and_observe,
    watchdog_check,
    replan_or_recover,
    quality_verification,
    generate_final_report,
)


def route_after_understand(state: UltronMissionState) -> str:
    if state.get("is_simple_query", False):
        return "fast_response"
    return "create_mission_plan"


def route_after_guardian(state: UltronMissionState) -> str:
    verdict = state.get("guardian_verdict", "ALLOW")
    if verdict in ["REQUIRE_APPROVAL", "DENY"]:
        return "wait_for_approval"
    return "delegate_specialists"


def route_after_watchdog(state: UltronMissionState) -> str:
    status = state.get("watchdog_status", "HEALTHY")
    if status in ["RECOVERY_REQUIRED", "STALLED"]:
        return "replan_or_recover"
    return "quality_verification"


def route_after_quality(state: UltronMissionState) -> str:
    verdict = state.get("quality_verdict", "VERIFIED")
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)

    if verdict == "VERIFIED":
        return "generate_final_report"
    elif retry_count < max_retries:
        return "replan_or_recover"
    return "generate_final_report"


def build_ultron_super_agent_graph(checkpointer: Optional[Any] = None):
    """
    Constructs and compiles the official ULTRON Super Agent LangGraph StateGraph.
    """
    workflow = StateGraph(UltronMissionState)

    # 1. Add Nodes
    workflow.add_node("understand_objective", understand_objective)
    workflow.add_node("fast_response", fast_response_node)
    workflow.add_node("create_mission_plan", create_mission_plan)
    workflow.add_node("discover_capabilities", discover_capabilities)
    workflow.add_node("guardian_check", guardian_check)
    workflow.add_node("wait_for_approval", wait_for_approval_node)
    workflow.add_node("delegate_specialists", delegate_specialists)
    workflow.add_node("collect_and_observe", collect_and_observe)
    workflow.add_node("watchdog_check", watchdog_check)
    workflow.add_node("replan_or_recover", replan_or_recover)
    workflow.add_node("quality_verification", quality_verification)
    workflow.add_node("generate_final_report", generate_final_report)

    # 2. Add Edges
    workflow.add_edge(START, "understand_objective")

    workflow.add_conditional_edges(
        "understand_objective",
        route_after_understand,
        {
            "fast_response": "fast_response",
            "create_mission_plan": "create_mission_plan",
        },
    )

    workflow.add_edge("fast_response", END)

    workflow.add_edge("create_mission_plan", "discover_capabilities")
    workflow.add_edge("discover_capabilities", "guardian_check")

    workflow.add_conditional_edges(
        "guardian_check",
        route_after_guardian,
        {
            "wait_for_approval": "wait_for_approval",
            "delegate_specialists": "delegate_specialists",
        },
    )

    workflow.add_edge("wait_for_approval", END)

    workflow.add_edge("delegate_specialists", "collect_and_observe")
    workflow.add_edge("collect_and_observe", "watchdog_check")

    workflow.add_conditional_edges(
        "watchdog_check",
        route_after_watchdog,
        {
            "replan_or_recover": "replan_or_recover",
            "quality_verification": "quality_verification",
        },
    )

    workflow.add_conditional_edges(
        "quality_verification",
        route_after_quality,
        {
            "replan_or_recover": "replan_or_recover",
            "generate_final_report": "generate_final_report",
        },
    )

    workflow.add_edge("replan_or_recover", "delegate_specialists")
    workflow.add_edge("generate_final_report", END)

    # 3. Compile with Checkpointer
    if checkpointer is not None:
        cp = checkpointer
    elif get_persistent_checkpointer is not None:
        try:
            cp = get_persistent_checkpointer()
        except Exception:
            cp = MemorySaver()
    else:
        cp = MemorySaver()
    return workflow.compile(checkpointer=cp)
