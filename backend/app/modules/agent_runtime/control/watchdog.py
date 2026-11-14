"""
ULTRON Stage 7: Watchdog Operational Monitoring Service
Detects stalls, infinite graph cycles, repetitive delegations, retry exhaustion, and budget limits.
"""

import time
from typing import Any, Dict, List, Optional, Tuple
from backend.app.modules.agent_runtime.schemas import WatchdogHealthStatus


class WatchdogService:
    """Operational monitoring service preventing runaway execution, deadlocks, and stalled tasks."""

    def __init__(
        self,
        max_graph_cycles: int = 25,
        max_consecutive_retries: int = 3,
        max_total_tokens: int = 64000,
        max_cycles: Optional[int] = None,
        max_cost_dollars: float = 10.0,
        heartbeat_timeout_sec: float = 60.0,
    ):
        self.max_graph_cycles = max_cycles if max_cycles is not None else max_graph_cycles
        self.max_consecutive_retries = max_consecutive_retries
        self.max_total_tokens = max_total_tokens
        self.max_cost_dollars = max_cost_dollars
        self.heartbeat_timeout_sec = heartbeat_timeout_sec

    def check_worker_heartbeat(self, agent_id: str, last_heartbeat_timestamp: float) -> Tuple[bool, str]:
        """Detects dead workers or lost heartbeats."""
        now = time.time()
        elapsed = now - last_heartbeat_timestamp
        if elapsed > self.heartbeat_timeout_sec:
            return False, f"HEARTBEAT_LOST: Specialist '{agent_id}' unresponsive for {elapsed:.1f}s (threshold: {self.heartbeat_timeout_sec}s)."
        return True, "Heartbeat healthy"

    def classify_state(
        self,
        is_user_paused: bool = False,
        is_blocked_gate: bool = False,
        is_stalled_loop: bool = False,
        is_failed: bool = False,
        is_cancelled: bool = False,
    ) -> str:
        """
        Explicitly categorizes task and mission states according to Stage 7.1 invariant:
        - PAUSED: deliberate suspension by owner
        - BLOCKED: unmet dependency, permission gate, or Section 20 gate
        - STALLED: no meaningful forward progress in recent cycles
        - FAILED: execution failure
        - CANCELLED: authorized cancellation
        """
        if is_cancelled:
            return "CANCELLED"
        if is_user_paused:
            return "PAUSED"
        if is_blocked_gate:
            return "BLOCKED"
        if is_stalled_loop:
            return "STALLED"
        if is_failed:
            return "FAILED"
        return "ACTIVE"

    def monitor_mission_step(
        self,
        mission_id: str,
        graph_step_count: int,
        retry_count: int,
        recent_actions: List[Dict[str, Any]],
        tokens_accumulated: int = 0,
        cost_accumulated: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Monitors graph health during each step.
        Returns diagnostic status and recovery recommendations.
        """
        # 0. Global Emergency Stop check (Watchdog NEVER overrides Guardian)
        try:
            from backend.app.modules.agent_runtime.control.guardian import global_guardian_service
            if global_guardian_service.is_emergency_stopped():
                return {
                    "status": WatchdogHealthStatus.BLOCKED.value,
                    "is_healthy": False,
                    "alert": "GLOBAL_EMERGENCY_STOP_ACTIVE: Execution halted by Guardian emergency stop.",
                    "action": "HALT_ALL",
                }
        except ImportError:
            pass

        # 1. Infinite Cycle Check
        if graph_step_count >= self.max_graph_cycles:
            return {
                "status": WatchdogHealthStatus.STALLED.value,
                "is_healthy": False,
                "alert": f"INFINITE_LOOP_DETECTED: Graph reached cycle limit ({graph_step_count}/{self.max_graph_cycles}). Halting runaway execution.",
                "action": "ABORT_MISSION",
            }

        # 2. Retry Exhaustion Check
        if retry_count >= self.max_consecutive_retries:
            return {
                "status": WatchdogHealthStatus.FAILED.value,
                "is_healthy": False,
                "alert": f"RETRY_EXHAUSTED: Consecutive failure retries ({retry_count}) exceeded limit ({self.max_consecutive_retries}).",
                "action": "HALT_FOR_DIAGNOSIS",
            }

        # 3. Budget Exhaustion Check (Tokens & Cost)
        if tokens_accumulated >= self.max_total_tokens:
            return {
                "status": WatchdogHealthStatus.BLOCKED.value,
                "is_healthy": False,
                "alert": f"BUDGET_EXHAUSTED: Mission consumed {tokens_accumulated} tokens (limit: {self.max_total_tokens}).",
                "action": "HALT_FOR_BUDGET_APPROVAL",
            }

        if cost_accumulated >= self.max_cost_dollars:
            return {
                "status": WatchdogHealthStatus.BLOCKED.value,
                "is_healthy": False,
                "alert": f"COST_BUDGET_EXHAUSTED: Mission consumed ${cost_accumulated:.2f} (budget: ${self.max_cost_dollars:.2f}).",
                "action": "HALT_FOR_BUDGET_APPROVAL",
            }

        # 4. Repetitive Delegation Check
        if len(recent_actions) >= 4:
            last_3_actions = [a.get("action") or a.get("objective") for a in recent_actions[-3:]]
            if len(set(last_3_actions)) == 1 and last_3_actions[0] is not None:
                return {
                    "status": WatchdogHealthStatus.RECOVERY_REQUIRED.value,
                    "is_healthy": False,
                    "alert": f"REPETITIVE_LOOP_DETECTED: Same action executed 3 times in succession ('{last_3_actions[0]}'). Triggering replan.",
                    "action": "TRIGGER_REPLAN",
                }

        return {
            "status": WatchdogHealthStatus.HEALTHY.value,
            "is_healthy": True,
            "alert": None,
            "action": "CONTINUE",
        }

    def check_health(
        self,
        current_cycle: int,
        retries: int = 0,
        recent_actions: Optional[List[Any]] = None,
    ) -> Tuple[WatchdogHealthStatus, str]:
        """Convenience method returning (WatchdogHealthStatus, diagnostic_message)."""
        if current_cycle >= self.max_graph_cycles:
            return WatchdogHealthStatus.FAILED, f"CRITICAL: Graph reached cycle limit ({current_cycle}/{self.max_graph_cycles}). Halting execution."

        if retries >= self.max_consecutive_retries:
            return WatchdogHealthStatus.STALLED, f"REPETITIVE_LOOP_DETECTED: Retries ({retries}) exceeded limit. Task stalled in loop."

        formatted_actions = []
        if recent_actions:
            for item in recent_actions:
                if isinstance(item, dict):
                    formatted_actions.append(item)
                else:
                    formatted_actions.append({"action": str(item)})

        res = self.monitor_mission_step(
            mission_id="monitoring_check",
            graph_step_count=current_cycle,
            retry_count=retries,
            recent_actions=formatted_actions,
        )
        status_enum = WatchdogHealthStatus(res["status"])
        msg = res["alert"] or "Operational state within nominal parameters."
        return status_enum, msg


global_watchdog_service = WatchdogService()
