"""
ULTRON Stage 6: Central Intelligence Core Service
The primary orchestrator and single authority managing task lifecycles,
intent processing, policy enforcement, and subsystem coordination.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.ultron_core.schemas import (
    TaskStatus,
    TaskPriority,
    CoreStatus,
    IntentAnalysis,
)
from backend.app.modules.ultron_core.identity import get_core_directives, get_stage_identity_summary
from backend.app.modules.ultron_core.task_lifecycle import TaskLifecycle
from backend.app.modules.ultron_core.intent_engine import IntentEngine
from backend.app.modules.ultron_core.objective_manager import ObjectiveManager
from backend.app.modules.ultron_core.policy_engine import PolicyEngine, RiskLevel
from backend.app.modules.ultron_core.build_tracker import BuildProgressTracker


class UltronCore:
    """
    ULTRON Central Intelligence Service.
    Acts as the single central head of the entire system.
    """

    def __init__(self):
        self.identity = get_core_directives()
        self.task_lifecycle = TaskLifecycle()
        self.intent_engine = IntentEngine()
        self.objective_manager = ObjectiveManager()
        self.policy_engine = PolicyEngine()
        self.build_tracker = BuildProgressTracker()
        self._subsystem_health: Dict[str, str] = {
            "model_provider_layer": "HEALTHY",
            "skill_handler": "HEALTHY",
            "universal_connectors_hub": "HEALTHY",
            "task_lifecycle": "HEALTHY",
            "policy_engine": "HEALTHY",
            "build_tracker": "HEALTHY",
        }

    def process_request(
        self,
        user_input: str,
        db: Session,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Primary request entry point.
        Enforces controlled reasoning workflow:
        Input -> Understanding -> Assessing/Direct Path -> Objective -> Policy Check -> Planning.
        """
        # 1. Create Task Record
        task = self.task_lifecycle.create_task(user_objective=user_input, db=db)

        # 2. Transition to UNDERSTANDING and analyze intent
        self.task_lifecycle.transition(task.id, TaskStatus.UNDERSTANDING, step="ANALYZING_INTENT", db=db)
        intent: IntentAnalysis = self.intent_engine.analyze(user_input, context=context)

        # 3. Direct-Response Fast Path for Simple Queries
        if intent.is_simple_query:
            self.task_lifecycle.transition(task.id, TaskStatus.COMPLETED, step="DIRECT_RESPONSE_DELIVERED", db=db)
            self.task_lifecycle.record_result(
                task.id,
                {"type": "direct_response", "message": "Direct response path executed without unnecessary tool or skill loading."},
                db=db,
            )
            return {
                "task_id": task.id,
                "status": "COMPLETED",
                "is_simple": True,
                "response": f"ULTRON Core processed query: '{user_input}'.",
                "intent": intent.model_dump(),
            }

        # 4. Complex Objective Assessment
        self.task_lifecycle.transition(task.id, TaskStatus.ASSESSING, step="ESTABLISHING_OBJECTIVE", db=db)
        obj = self.objective_manager.create_objective(task.id, user_input, intent, db)

        # 5. Policy & Section 20 Human Approval Check
        risk = self.policy_engine.classify_operation(user_input, context=context)
        if self.policy_engine.requires_approval(risk):
            self.task_lifecycle.transition(task.id, TaskStatus.WAITING_APPROVAL, step="AWAITING_OWNER_AUTHORIZATION", db=db)
            return {
                "task_id": task.id,
                "status": "WAITING_APPROVAL",
                "requires_approval": True,
                "risk_level": risk.value,
                "objective_id": obj.id,
                "intent": intent.model_dump(),
                "message": f"Operation classified as {risk.value}. Section 20 human approval required before execution.",
            }

        # 6. Planning & Subsystem Coordination
        self.task_lifecycle.transition(task.id, TaskStatus.PLANNING, step="GENERATING_PLAN", db=db)

        # Optional skill domain lookup
        if intent.skill_domains:
            task.selected_skills = intent.skill_domains
            db.commit()

        return {
            "task_id": task.id,
            "status": "PLANNING",
            "requires_approval": False,
            "risk_level": risk.value,
            "objective_id": obj.id,
            "intent": intent.model_dump(),
            "selected_skills": intent.skill_domains,
            "message": "Task assessed and transitioned to PLANNING state.",
        }

    def get_status(self, db: Session) -> CoreStatus:
        """Returns consolidated health, availability, active task counts, and identity status."""
        from backend.app.modules.ai_intelligence.identity import global_ultron_identity

        executing_tasks = self.task_lifecycle.list_tasks(status_filter="EXECUTING", db=db)
        planning_tasks = self.task_lifecycle.list_tasks(status_filter="PLANNING", db=db)
        waiting_tasks = self.task_lifecycle.list_tasks(status_filter="WAITING_APPROVAL", db=db)
        total_active = len(executing_tasks) + len(planning_tasks) + len(waiting_tasks)

        return CoreStatus(
            identity_active=True,
            core_available=True,
            active_model="gemini-2.5-flash / auto-routed",
            active_tasks_count=total_active,
            subsystem_health=self._subsystem_health,
            owner_authorized=True,
            emergency_stop_engaged=self.policy_engine.is_emergency_stopped,
        )

    def emergency_stop(self, task_id: str, db: Session) -> Dict[str, Any]:
        """Halts an active task immediately via emergency stop."""
        ok = self.policy_engine.emergency_stop(task_id, db=db)
        if ok:
            try:
                self.task_lifecycle.transition(task_id, TaskStatus.CANCELLED, step="EMERGENCY_STOP", db=db)
            except Exception:
                pass
        return {"stopped": ok, "task_id": task_id}


global_ultron_core = UltronCore()
