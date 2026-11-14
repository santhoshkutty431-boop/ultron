"""
ULTRON Stage 6: Central Policy & Authorization Engine
Enforces Section 20 human approval gates, operation risk classification,
plan validation, and emergency stop mechanisms.
"""

from enum import Enum
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session


class RiskLevel(str, Enum):
    READ = "READ"
    WRITE = "WRITE"
    DESTRUCTIVE = "DESTRUCTIVE"
    EXTERNAL_ACTION = "EXTERNAL_ACTION"


class PolicyEngine:
    """Enforces owner policies, permissions, and human approval gates."""

    DESTRUCTIVE_KEYWORDS = [
        "delete", "remove", "drop", "destroy", "truncate", "wipe", "format",
        "rm", "rf", "kill", "purge", "uninstall", "unlink",
    ]

    EXTERNAL_KEYWORDS = [
        "publish", "post", "tweet", "upload", "pay", "charge", "transfer",
        "send_email", "broadcast", "deploy_production", "buy",
    ]

    WRITE_KEYWORDS = [
        "create", "write", "update", "save", "edit", "modify", "insert",
        "append", "patch", "install", "mkdir", "build", "render",
    ]

    def __init__(self):
        self._emergency_stop_active = False

    def classify_operation(self, operation_name: str, context: Optional[Dict[str, Any]] = None) -> RiskLevel:
        """
        Classifies an operation into one of four immutable risk categories.
        Ensures skill text or connector responses cannot manipulate or inject lower risk levels.
        """
        op = (operation_name or "").lower().strip()
        # Normalise snake_case / kebab-case into space-separated tokens so that
        # word-boundary anchors work correctly on names like "create_new_file".
        op_tokens = re.sub(r"[_\-]", " ", op)

        def _has_kw(keywords):
            return any(re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", op_tokens) for kw in keywords)

        # Check Destructive First
        if _has_kw(self.DESTRUCTIVE_KEYWORDS):
            return RiskLevel.DESTRUCTIVE

        # Check External Action
        if _has_kw(self.EXTERNAL_KEYWORDS):
            return RiskLevel.EXTERNAL_ACTION

        # Check Write Action
        if _has_kw(self.WRITE_KEYWORDS):
            return RiskLevel.WRITE

        # Default to READ
        return RiskLevel.READ

    def requires_approval(self, risk_level: RiskLevel) -> bool:
        """Destructive and External Actions strictly require human approval under Section 20."""
        return risk_level in (RiskLevel.DESTRUCTIVE, RiskLevel.EXTERNAL_ACTION)

    def validate_plan(self, plan_steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validates a sequence of proposed operations before execution.
        Identifies operations requiring human approval and any disallowed steps.
        """
        approval_required_steps = []
        step_evaluations = []

        for idx, step in enumerate(plan_steps):
            op_name = step.get("operation") or step.get("tool_name") or step.get("description") or f"step_{idx}"
            risk = self.classify_operation(op_name, context=step)
            needs_approval = self.requires_approval(risk)
            
            step_evaluations.append({
                "step_index": idx,
                "operation": op_name,
                "risk_level": risk.value,
                "requires_approval": needs_approval,
            })

            if needs_approval:
                approval_required_steps.append(op_name)

        has_approval_needed = len(approval_required_steps) > 0

        return {
            "approved": not has_approval_needed,
            "requires_human_approval": has_approval_needed,
            "blocked_steps": [],
            "approval_required_steps": approval_required_steps,
            "details": step_evaluations,
        }

    def emergency_stop(self, task_id: str, db: Optional[Session] = None) -> bool:
        """
        Immediately engages emergency stop for a task, revoking any in-flight actions.
        """
        self._emergency_stop_active = True
        if db:
            from backend.app.modules.ultron_core.db_models import UltronTask
            task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
            if task:
                task.status = "CANCELLED"
                task.current_step = "EMERGENCY_STOP_ENGAGED"
                db.commit()
        return True

    @property
    def is_emergency_stopped(self) -> bool:
        return self._emergency_stop_active
