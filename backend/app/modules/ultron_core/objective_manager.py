"""
ULTRON Stage 6: Objective Manager
Converts user requests into structured, verifiable objectives with explicit constraints and criteria.
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.ultron_core.db_models import UltronObjective
from backend.app.modules.ultron_core.schemas import IntentAnalysis


class ObjectiveManager:
    """Manages creation, tracking, and verification of user objectives."""

    def create_objective(
        self,
        task_id: str,
        user_request: str,
        intent: IntentAnalysis,
        db: Session,
    ) -> UltronObjective:
        """Derives a normalized objective from user input and intent analysis."""
        normalized = user_request.strip()
        expected = f"Verified completion of {intent.task_category} task"
        if intent.is_simple_query:
            expected = "Direct informative response provided to user"

        constraints = []
        if intent.security_implications:
            constraints.append("Requires Section 20 Owner Authorization for state changes")
        if intent.skill_domains:
            constraints.append(f"Domain skills: {', '.join(intent.skill_domains)}")

        obj = UltronObjective(
            task_id=task_id,
            objective_text=normalized,
            expected_result=expected,
            constraints=constraints,
            dependencies=[],
            status="ACTIVE",
        )
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj

    def get_objectives(self, task_id: str, db: Session) -> List[UltronObjective]:
        """Retrieves all objectives linked to a specific task."""
        return db.query(UltronObjective).filter(UltronObjective.task_id == task_id).all()

    def update_objective_status(self, objective_id: str, status: str, db: Session) -> bool:
        """Updates the status of an objective (e.g. ACTIVE -> COMPLETED / BLOCKED)."""
        obj = db.query(UltronObjective).filter(UltronObjective.id == objective_id).first()
        if not obj:
            return False
        obj.status = status
        db.commit()
        return True
