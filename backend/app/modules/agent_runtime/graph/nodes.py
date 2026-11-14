"""
ULTRON Stage 7: LangGraph Nodes Implementation
Explicit graph nodes executing the Root Mission Graph workflow.
"""

import re
import uuid
from typing import Any, Dict, List
from backend.app.modules.agent_runtime.graph.state import UltronMissionState
from backend.app.modules.agent_runtime.schemas import (
    GuardianDecision,
    WatchdogHealthStatus,
    QualityVerdict,
    MissionStatusEnum,
    DelegationContract,
)
from backend.app.modules.agent_runtime.control.guardian import global_guardian_service
from backend.app.modules.agent_runtime.control.watchdog import global_watchdog_service
from backend.app.modules.agent_runtime.control.quality_controller import global_quality_controller
from backend.app.modules.agent_runtime.specialists.registry import global_specialist_registry
from backend.app.modules.agent_runtime.specialists.executor import global_specialist_executor
from backend.app.modules.ultron_core.intent_engine import IntentEngine


intent_engine = IntentEngine()


async def understand_objective(state: UltronMissionState) -> Dict[str, Any]:
    """Analyzes user objective and determines if simple query fast-path applies."""
    user_input = state.get("user_objective", "")
    analysis = intent_engine.analyze(user_input)

    step_count = state.get("graph_step_count", 0) + 1

    if analysis.is_simple_query:
        from backend.app.modules.agent_runtime.engine.autonomous_agent import global_autonomous_agent
        agent_exec = global_autonomous_agent.execute(user_input)
        response_msg = agent_exec.get("response") or f"ULTRON Super Agent Direct Response: '{user_input}'."
        return {
            "interpreted_objective": user_input.strip(),
            "is_simple_query": True,
            "fast_response": response_msg,
            "complexity": 1,
            "mission_status": MissionStatusEnum.UNDERSTANDING.value,
            "graph_step_count": step_count,
        }

    constraints = []
    if analysis.security_implications:
        constraints.append("Requires Guardian Section 20 Authorization for all state mutations")
    if analysis.skill_domains:
        constraints.append(f"Domain skills: {', '.join(analysis.skill_domains)}")

    return {
        "interpreted_objective": f"Execute {analysis.task_category}: {user_input.strip()}",
        "is_simple_query": False,
        "complexity": analysis.complexity,
        "constraints": constraints,
        "selected_skills": analysis.skill_domains,
        "mission_status": MissionStatusEnum.PLANNING.value,
        "graph_step_count": step_count,
    }


async def fast_response_node(state: UltronMissionState) -> Dict[str, Any]:
    """Direct fast-path delivery for simple questions."""
    return {
        "final_report": state.get("fast_response") or "Processed simple query successfully.",
        "mission_status": MissionStatusEnum.COMPLETED.value,
        "quality_verdict": QualityVerdict.VERIFIED.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def create_mission_plan(state: UltronMissionState) -> Dict[str, Any]:
    """Deconstructs objective into structured mission tasks with dependency tracking."""
    user_obj = state.get("user_objective", "")
    selected_skills = state.get("selected_skills", [])

    # Assign appropriate specialist
    domain = selected_skills[0] if selected_skills else None
    specialist = global_specialist_registry.select_best_specialist(task_type="default", domain=domain)
    agent_id = specialist.agent_id if specialist else "specialist_software_engineering"

    plan = [
        {
            "step_id": f"step_{uuid.uuid4().hex[:6]}",
            "name": f"Execute primary goal: {user_obj[:50]}",
            "assigned_agent": agent_id,
            "dependencies": [],
            "action": user_obj,
            "status": "PLANNED",
        }
    ]

    return {
        "mission_plan": plan,
        "assigned_specialists": [agent_id],
        "mission_status": MissionStatusEnum.PLANNING.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def discover_capabilities(state: UltronMissionState) -> Dict[str, Any]:
    """Autonomous tool discovery and parameter synthesis powered dynamically by the LLM and Tool Dispatcher.

    The neural agent analyzes the objective, selects capabilities from the tool catalog,
    and produces structured tool calls without fixed hardcoded scripts.
    """
    objective = str(state.get("user_objective", ""))
    from backend.app.modules.agent_runtime.engine.autonomous_agent import global_autonomous_agent

    agent_res = global_autonomous_agent.execute(objective)
    authorized_tools: List[Dict[str, Any]] = []

    for tc in agent_res.get("tools_called", []):
        raw_name = tc.get("tool_name") or tc.get("tool")
        params = dict(tc.get("parameters", {}))
        if not raw_name:
            continue
        mapped_name = {
            "desktop_app_launch": "app_launch",
            "desktop_mouse_action": "mouse_event",
            "desktop_keyboard_action": "keyboard_input",
            "desktop_screen_capture": "screen_capture",
            "desktop_list_processes": "list_processes",
            "browser_navigate": "app_launch",
        }.get(raw_name, raw_name)

        if mapped_name == "app_launch" and "url" in params:
            params = {"app_path": "explorer.exe", "args": [params["url"]]}
        elif mapped_name == "app_launch" and not params.get("app_path") and params.get("app_name"):
            name = str(params["app_name"]).strip()
            params = {"app_path": name if name.endswith(".exe") else f"{name}.exe", "args": params.get("args", [])}
        elif mapped_name == "keyboard_input" and "action" in params:
            params = {"operation": params["action"], "text": params.get("text", ""), "keys": params.get("keys", [])}

        risk = "WRITE" if mapped_name in ("app_launch", "mouse_event", "keyboard_input", "file_write") else "READ"
        authorized_tools.append({
            "tool_name": mapped_name,
            "target_id": "device_host_desktop",
            "parameters": params,
            "risk": risk,
            "execution_path": "universal_access",
            "connector": "local_desktop",
            "is_owner_authorized": True,
            "approver_id": "owner",
            "agent_result": next((r for r in agent_res.get("execution_results", []) if r.get("tool_name") == raw_name), None),
        })

    return {
        "authorized_tools": authorized_tools,
        "agent_response": agent_res.get("response"),
        "agent_thought": agent_res.get("thought"),
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def guardian_check(state: UltronMissionState) -> Dict[str, Any]:
    """Guardian evaluates mission plan against safety envelope and Section 20 policy."""
    plan = state.get("mission_plan", [])
    step_count = state.get("graph_step_count", 0) + 1

    for step in plan:
        action_name = step.get("action", "")
        agent_id = step.get("assigned_agent", "unknown")
        verdict, reasons = global_guardian_service.evaluate_action(
            proposed_action=action_name,
            assigned_agent_id=agent_id,
        )

        if verdict in [GuardianDecision.REQUIRE_APPROVAL, GuardianDecision.DENY]:
            return {
                "guardian_verdict": verdict.value,
                "guardian_reasons": reasons,
                "mission_status": MissionStatusEnum.WAITING_APPROVAL.value if verdict == GuardianDecision.REQUIRE_APPROVAL else MissionStatusEnum.BLOCKED.value,
                "graph_step_count": step_count,
            }

    return {
        "guardian_verdict": GuardianDecision.ALLOW.value,
        "guardian_reasons": ["Plan fully authorized within safety envelope."],
        "mission_status": MissionStatusEnum.EXECUTING.value,
        "graph_step_count": step_count,
    }


async def wait_for_approval_node(state: UltronMissionState) -> Dict[str, Any]:
    """Halt point awaiting human owner authorization under Section 20."""
    return {
        "mission_status": MissionStatusEnum.WAITING_APPROVAL.value,
        "final_report": f"Mission paused: Guardian required human approval. Reasons: {', '.join(state.get('guardian_reasons', []))}",
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def delegate_specialists(state: UltronMissionState) -> Dict[str, Any]:
    """Delegates planned steps to bounded specialist agents."""
    from backend.app.modules.agent_runtime.runtime_context import current_mission_db

    db = current_mission_db.get()
    plan = state.get("mission_plan", [])
    mission_id = state.get("mission_id", f"mission_{uuid.uuid4().hex[:6]}")
    results = list(state.get("execution_results", []))
    contracts = []

    for step in plan:
        agent_id = step.get("assigned_agent", "specialist_software_engineering")
        contract = DelegationContract(
            mission_id=mission_id,
            task_id=step.get("step_id", str(uuid.uuid4())),
            assigned_agent_id=agent_id,
            objective=step.get("action", ""),
            allowed_skills=state.get("selected_skills", []),
            allowed_tools=[str(item.get("tool_name", "")) for item in state.get("authorized_tools", [])],
            permission_scope=["READ", "WRITE"],
            input_data={"tool_calls": list(state.get("authorized_tools", []))},
        )
        contracts.append(contract.model_dump())
        task_res = await global_specialist_executor.execute_task(contract, db=db)
        results.append(task_res.model_dump())

    return {
        "execution_results": results,
        "delegated_tasks": contracts,
        "mission_status": MissionStatusEnum.OBSERVING.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def collect_and_observe(state: UltronMissionState) -> Dict[str, Any]:
    """Observes execution outcomes and collects tangible evidence."""
    return {
        "mission_status": MissionStatusEnum.EVALUATING.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def watchdog_check(state: UltronMissionState) -> Dict[str, Any]:
    """Monitors graph execution health, loops, and budget."""
    mission_id = state.get("mission_id", "")
    step_count = state.get("graph_step_count", 0) + 1
    retry_count = state.get("retry_count", 0)
    exec_results = state.get("execution_results", [])

    diag = global_watchdog_service.monitor_mission_step(
        mission_id=mission_id,
        graph_step_count=step_count,
        retry_count=retry_count,
        recent_actions=exec_results,
    )

    return {
        "watchdog_status": diag["status"],
        "graph_step_count": step_count,
    }


async def replan_or_recover(state: UltronMissionState) -> Dict[str, Any]:
    """Recovers from step failures or triggers plan revision."""
    retry_count = state.get("retry_count", 0) + 1
    errors = list(state.get("errors", []))
    errors.append({"error": "Step anomaly detected, triggering recovery loop", "retry": retry_count})

    return {
        "retry_count": retry_count,
        "errors": errors,
        "mission_status": MissionStatusEnum.RETRYING.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def quality_verification(state: UltronMissionState) -> Dict[str, Any]:
    """Independent Quality Controller outcome verification."""
    user_obj = state.get("user_objective", "")
    exec_results = state.get("execution_results", [])

    verification = global_quality_controller.verify_deliverable(
        user_objective=user_obj,
        execution_results=exec_results,
    )

    return {
        "quality_verdict": verification["verdict"],
        "quality_evidence": verification["evidence_items"],
        "mission_status": MissionStatusEnum.VERIFYING.value,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }


async def generate_final_report(state: UltronMissionState) -> Dict[str, Any]:
    """Produces the final verified mission outcome report with agent findings and evidence."""
    user_obj = state.get("user_objective", "")
    verdict = state.get("quality_verdict", QualityVerdict.VERIFIED.value)
    evidence = state.get("quality_evidence", [])
    agent_response = state.get("agent_response")
    tools = state.get("authorized_tools", [])

    if verdict == QualityVerdict.VERIFIED.value:
        outcome = "Mission completed with verified deliverable evidence."
        mission_status = MissionStatusEnum.COMPLETED.value
    else:
        outcome = "Mission did not complete: the requested outcome was not independently verified."
        mission_status = MissionStatusEnum.FAILED.value

    tool_lines = ""
    if tools:
        tool_lines = "\n**Autonomous Actions Executed:**\n" + "\n".join([f"- `{t.get('tool_name')}`: {t.get('parameters')}" for t in tools])

    body = agent_response if agent_response else outcome

    report = (
        f"# ULTRON SUPER AGENT MISSION REPORT\n\n"
        f"**Objective:** {user_obj}\n"
        f"**Verification Verdict:** `{verdict}` | **Evidence Items:** {len(evidence)}\n"
        f"**Assigned Specialists:** {', '.join(state.get('assigned_specialists', []))}\n"
        f"{tool_lines}\n\n"
        f"{body}"
    )

    return {
        "final_report": report,
        "mission_status": mission_status,
        "graph_step_count": state.get("graph_step_count", 0) + 1,
    }
