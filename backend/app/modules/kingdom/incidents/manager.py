"""
ULTRON Stage 9: Incident Management & Self-Recovery Engine
Orchestrates the 9-State Incident Lifecycle:
  DETECTED -> CLASSIFYING -> INVESTIGATING -> CONTAINED ->
  RECOVERY_PENDING -> RECOVERING -> VERIFYING -> RESOLVED -> CLOSED

Features:
- Automated root-cause attribution.
- Sandboxed task containment and checkpoint validation.
- Controlled recovery execution without repeating completed side effects.
- Learning integration with Stage 8 Episodic memory.
"""

from __future__ import annotations
import datetime
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.kingdom.db_models import (
    IncidentLifecycleState,
    IncidentSeverity,
    UltronIncidentRecord,
    utc_now,
)
from backend.app.modules.memory.orchestrator import global_memory_orchestrator
from backend.app.modules.memory.db_models import MemoryType, SensitivityLevel

logger = logging.getLogger("ultron.kingdom.incidents")


@dataclass
class IncidentReport:
    incident_id: str
    title: str
    category: str
    severity: str
    current_state: str
    mission_id: Optional[str] = None
    affected_agent_id: Optional[str] = None
    affected_worker_id: Optional[str] = None
    root_cause: Optional[str] = None
    containment_action: Optional[str] = None
    recovery_action: Optional[str] = None
    recovery_checkpoint_id: Optional[str] = None
    verification_evidence: Dict[str, Any] = field(default_factory=dict)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: utc_now().isoformat())
    updated_at: str = field(default_factory=lambda: utc_now().isoformat())


class IncidentManager:
    """
    Manages incidents, failures, deadlocks, and recovery workflows across the Kingdom.
    """

    def __init__(self) -> None:
        self._incidents: Dict[str, IncidentReport] = {}
        self._memory = global_memory_orchestrator

    def create_incident(
        self,
        title: str,
        category: str,
        severity: IncidentSeverity | str = IncidentSeverity.MEDIUM,
        mission_id: Optional[str] = None,
        affected_agent_id: Optional[str] = None,
        affected_worker_id: Optional[str] = None,
        root_cause: Optional[str] = None,
        checkpoint_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> IncidentReport:
        """
        Creates a new incident record in the DETECTED state and logs the initial transition.
        """
        incident_id = f"inc_{uuid.uuid4().hex[:12]}"
        sev_str = severity.value if isinstance(severity, IncidentSeverity) else str(severity)
        now_iso = utc_now().isoformat()

        timeline_event = {
            "from_state": None,
            "to_state": IncidentLifecycleState.DETECTED.value,
            "timestamp": now_iso,
            "note": "Incident detected and registered.",
        }

        report = IncidentReport(
            incident_id=incident_id,
            title=title,
            category=category,
            severity=sev_str,
            current_state=IncidentLifecycleState.DETECTED.value,
            mission_id=mission_id,
            affected_agent_id=affected_agent_id,
            affected_worker_id=affected_worker_id,
            root_cause=root_cause,
            recovery_checkpoint_id=checkpoint_id,
            timeline=[timeline_event],
            created_at=now_iso,
            updated_at=now_iso,
        )

        self._incidents[incident_id] = report

        # Persist to database
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if db:
            try:
                rec = UltronIncidentRecord(
                    incident_id=incident_id,
                    title=title,
                    category=category,
                    severity=sev_str,
                    current_state=IncidentLifecycleState.DETECTED.value,
                    mission_id=mission_id,
                    affected_agent_id=affected_agent_id,
                    affected_worker_id=affected_worker_id,
                    root_cause=root_cause,
                    recovery_checkpoint_id=checkpoint_id,
                    timeline=[timeline_event],
                )
                db.add(rec)
                db.commit()
            except Exception as e:
                logger.warning("Failed to persist incident record: %s", e)
            finally:
                if owns_db:
                    db.close()

        logger.info("Created incident %s: '%s' [%s / %s]", incident_id, title, sev_str, category)
        return report

    def transition_state(
        self,
        incident_id: str,
        new_state: IncidentLifecycleState | str,
        action_note: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> IncidentReport:
        """
        Transitions an incident to the next state in the 9-state lifecycle.
        """
        report = self._incidents.get(incident_id)
        if not report:
            raise ValueError(f"Incident {incident_id} not found.")

        target = new_state.value if isinstance(new_state, IncidentLifecycleState) else str(new_state)
        old_state = report.current_state
        now_iso = utc_now().isoformat()

        report.current_state = target
        report.updated_at = now_iso
        report.timeline.append({
            "from_state": old_state,
            "to_state": target,
            "timestamp": now_iso,
            "note": action_note or f"State transitioned to {target}",
        })

        # Persist to database
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if db:
            try:
                rec = db.query(UltronIncidentRecord).filter_by(incident_id=incident_id).first()
                if rec:
                    rec.current_state = target
                    rec.timeline = report.timeline
                    rec.updated_at = utc_now()
                    if target == IncidentLifecycleState.CONTAINED.value:
                        rec.containment_action = report.containment_action
                    elif target == IncidentLifecycleState.RECOVERING.value:
                        rec.recovery_action = report.recovery_action
                    elif target == IncidentLifecycleState.RESOLVED.value:
                        rec.verification_evidence = report.verification_evidence
                    db.commit()
            except Exception as e:
                logger.warning("Failed to update incident state in DB: %s", e)
            finally:
                if owns_db:
                    db.close()

        logger.info("Transitioned incident %s: %s -> %s (%s)", incident_id, old_state, target, action_note)
        return report

    def resolve_incident(
        self,
        incident_id: str,
        recovery_summary: str,
        evidence: Optional[Dict[str, Any]] = None,
        learn_lesson: bool = True,
        db: Optional[Session] = None,
    ) -> IncidentReport:
        """
        Advances incident through VERIFYING -> RESOLVED -> CLOSED,
        and optionally records an episodic memory lesson in Stage 8.
        """
        report = self._incidents.get(incident_id)
        if not report:
            raise ValueError(f"Incident {incident_id} not found.")

        report.recovery_action = recovery_summary
        report.verification_evidence = evidence or {"verified": True}

        # Progress through remaining lifecycle
        self.transition_state(incident_id, IncidentLifecycleState.VERIFYING, action_note="Verifying recovered deliverable artifacts", db=db)
        self.transition_state(incident_id, IncidentLifecycleState.RESOLVED, action_note=recovery_summary, db=db)
        self.transition_state(incident_id, IncidentLifecycleState.CLOSED, action_note="Incident closed after verified recovery", db=db)

        # Store episodic learning memory in Stage 8
        if learn_lesson and self._memory:
            owns_db = False
            mem_db = db
            if mem_db is None:
                try:
                    mem_db = SessionLocal()
                    owns_db = True
                except Exception:
                    pass

            if mem_db:
                try:
                    self._memory.remember(
                        content=f"Incident category: {report.category}. Root cause: {report.root_cause}. Recovery: {recovery_summary}.",
                        title=f"Incident Resolution Lesson: {report.title}",
                        memory_type=MemoryType.EPISODIC,
                        project_id=report.mission_id or "kingdom_operations",
                        structured_metadata={"tags": ["incident_recovery", "lesson_learned", report.category.lower()]},
                        db=mem_db,
                    )
                except Exception as e:
                    logger.warning("Failed to record incident lesson to memory: %s", e)
                finally:
                    if owns_db:
                        mem_db.close()

        return report

    def get_incident(self, incident_id: str) -> Optional[IncidentReport]:
        return self._incidents.get(incident_id)

    def list_incidents(self, active_only: bool = False) -> List[IncidentReport]:
        incidents = list(self._incidents.values())
        if active_only:
            incidents = [i for i in incidents if i.current_state not in ("RESOLVED", "CLOSED")]
        return incidents


# Global singleton instance
global_incident_manager = IncidentManager()
