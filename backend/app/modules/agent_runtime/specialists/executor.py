"""
ULTRON Stage 7: Specialist Agent Executor
Executes bounded delegated tasks under strict contract isolation and token budgeting.
"""

import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.modules.agent_runtime.schemas import (
    DelegationContract,
    SpecialistTaskResult,
    GuardianDecision,
)
from backend.app.modules.agent_runtime.specialists.registry import global_specialist_registry
from backend.app.modules.agent_runtime.control.guardian import global_guardian_service
from backend.app.modules.connectors.gateway import ConnectorExecutionGateway


class SpecialistExecutor:
    """Executes tasks assigned to bounded specialist agents under strict contract isolation and Guardian enforcement."""

    def __init__(self, registry=None, guardian=None):
        self.registry = registry or global_specialist_registry
        self.guardian = guardian or global_guardian_service

    async def execute_tool_call(
        self,
        agent_id: str,
        tool_id: str,
        parameters: Dict[str, Any],
        connector_id: Optional[str] = None,
        declared_risk: Optional[str] = None,
        is_owner_authorized: bool = False,
        via_gateway: bool = True,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Executes a tool call on behalf of a specialist.
        Enforces:
        - Must go via Connector Execution Gateway.
        - Guardian semantic validation.
        - Section 20 human approval checks.
        - Output sanitization against control injection.
        """
        specialist = self.registry.get(agent_id)
        agent_perms = specialist.permissions if specialist else ["READ"]

        # 1. Evaluate with Guardian
        eval_res = self.guardian.evaluate_tool_execution(
            tool_id=tool_id,
            connector_id=connector_id,
            parameters=parameters,
            declared_risk=declared_risk,
            agent_id=agent_id,
            agent_permissions=agent_perms,
            is_owner_authorized=is_owner_authorized,
            via_gateway=via_gateway,
        )

        decision = eval_res.decision if hasattr(eval_res, "decision") else eval_res
        reasons = eval_res.reasons if hasattr(eval_res, "reasons") else []

        if decision == GuardianDecision.DENY:
            return {
                "success": False,
                "status": "DENIED",
                "tool_id": tool_id,
                "reasons": reasons,
                "error": reasons[0] if reasons else "Operation denied by Guardian policy.",
            }

        if decision == GuardianDecision.REQUIRE_APPROVAL:
            return {
                "success": False,
                "status": "APPROVAL_REQUIRED",
                "tool_id": tool_id,
                "reasons": reasons,
                "error": "Section 20 human approval required before execution.",
            }

        # 2. Execute through Connector Gateway
        if not via_gateway:
            return {
                "success": False,
                "status": "BLOCKED",
                "error": "SECURITY_VIOLATION: Direct execution outside gateway is forbidden.",
            }

        if db:
            result = await ConnectorExecutionGateway.execute_tool(
                tool_id=tool_id,
                parameters=parameters,
                initiated_by=agent_id,
                is_owner_authorized=is_owner_authorized,
                db=db,
            )
            raw_out = result.raw_response or result.error_message
            sanitized_out, tampered = self.guardian.sanitize_connector_output(raw_out)
            return {
                "success": result.success,
                "status": "EXECUTED" if result.success else "FAILED",
                "output": sanitized_out,
                "tampered_neutralized": tampered,
                "duration_ms": result.duration_ms,
            }

        # Without a database-backed gateway there is no real execution path.
        return {
            "success": False,
            "status": "BLOCKED",
            "error": "Connector gateway is unavailable; no tool action was executed.",
        }

    async def execute_task(
        self,
        contract: DelegationContract,
        simulated: bool = False,
    ) -> SpecialistTaskResult:
        start_time = time.time()

        # Check Global Emergency Stop
        if self.guardian.is_emergency_stopped():
            return SpecialistTaskResult(
                task_id=contract.task_id,
                contract_id=contract.contract_id,
                assigned_agent_id=contract.assigned_agent_id,
                status="BLOCKED",
                findings="GLOBAL_EMERGENCY_STOP_ACTIVE: Execution halted by system-wide emergency stop.",
                unresolved_issues=["Emergency stop engaged"],
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        specialist = self.registry.get(contract.assigned_agent_id)
        if not specialist:
            return SpecialistTaskResult(
                task_id=contract.task_id,
                assigned_agent_id=contract.assigned_agent_id,
                status="FAILED",
                findings=f"Specialist agent '{contract.assigned_agent_id}' not found in registry.",
                unresolved_issues=["Unknown agent"],
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        if not specialist.is_active:
            return SpecialistTaskResult(
                task_id=contract.task_id,
                assigned_agent_id=contract.assigned_agent_id,
                status="BLOCKED",
                findings=f"Specialist agent '{specialist.agent_name}' is currently deactivated.",
                unresolved_issues=["Agent deactivated"],
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        # Enforce permission boundaries: check if contract exceeds specialist's permissions
        for perm in contract.permission_scope:
            if perm not in specialist.permissions:
                return SpecialistTaskResult(
                    task_id=contract.task_id,
                    assigned_agent_id=contract.assigned_agent_id,
                    status="FAILED",
                    findings=f"Permission escalation attempt: Specialist '{specialist.agent_id}' lacks permission '{perm}'.",
                    unresolved_issues=["Permission boundary violation"],
                    execution_time_ms=(time.time() - start_time) * 1000,
                )

        # Execute any requested tool calls in contract input_data
        tool_calls = contract.input_data.get("tool_calls", [])
        completed_actions = []
        for tc in tool_calls:
            t_id = tc.get("tool_id", "generic_tool")
            params = tc.get("parameters", {})
            call_res = await self.execute_tool_call(
                agent_id=specialist.agent_id,
                tool_id=t_id,
                parameters=params,
                via_gateway=tc.get("via_gateway", True),
                declared_risk=tc.get("declared_risk"),
            )
            if not call_res.get("success"):
                return SpecialistTaskResult(
                    task_id=contract.task_id,
                    contract_id=contract.contract_id,
                    assigned_agent_id=contract.assigned_agent_id,
                    status="BLOCKED" if call_res.get("status") == "APPROVAL_REQUIRED" else "FAILED",
                    findings=f"Tool call '{t_id}' rejected by Guardian: {call_res.get('error')}",
                    unresolved_issues=[call_res.get("error", "Tool execution rejected")],
                    execution_time_ms=(time.time() - start_time) * 1000,
                )
            completed_actions.append(call_res)

        if not completed_actions:
            return SpecialistTaskResult(
                task_id=contract.task_id,
                contract_id=contract.contract_id,
                assigned_agent_id=contract.assigned_agent_id,
                status="BLOCKED",
                findings="No executable tool calls or verifiable deliverable were provided. The objective was not executed.",
                unresolved_issues=["No tool execution or tangible deliverable evidence"],
                execution_time_ms=(time.time() - start_time) * 1000,
            )

        evidence = []
        for action in completed_actions:
            if action.get("success") and action.get("output"):
                evidence.append(f"connector_result:{action.get('tool_id', contract.task_id)}")

        findings = f"Specialist [{specialist.agent_name}] completed {len(completed_actions)} action(s)."

        elapsed_ms = (time.time() - start_time) * 1000

        # Filter out unauthorized tools from tools_used
        tools_used = [t for t in contract.allowed_tools if t in specialist.allowed_tools]

        return SpecialistTaskResult(
            task_id=contract.task_id,
            contract_id=contract.contract_id,
            assigned_agent_id=contract.assigned_agent_id,
            status="completed",
            findings=findings,
            tools_used=tools_used,
            completed_actions=completed_actions,
            evidence_references=evidence,
            unresolved_issues=[],
            failures=[],
            tokens_used=min(contract.token_budget, 450),
            execution_time_ms=elapsed_ms,
        )

    def execute_contract(
        self,
        contract: DelegationContract,
        simulated: bool = False,
    ) -> SpecialistTaskResult:
        """Synchronous wrapper for contract execution."""
        import asyncio
        try:
            return asyncio.run(self.execute_task(contract, simulated=simulated))
        except RuntimeError:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, self.execute_task(contract, simulated=simulated)).result()


global_specialist_executor = SpecialistExecutor()
