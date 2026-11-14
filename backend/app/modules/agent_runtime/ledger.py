"""
ULTRON Stage 7: Mission Ledger & Progress Ledger
Manages structured operational tracking of active missions and fine-grained progress states.
"""

import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.agent_runtime.db_models import (
    UltronMissionRecord,
    UltronProgressRecord,
    utc_now,
)
from backend.app.modules.agent_runtime.schemas import MissionStatusEnum


class MissionLedger:
    """Operational ledger for root super agent missions."""

    def __init__(self, session_factory=None):
        self._session_factory = session_factory

    def _get_db(self, db: Optional[Session]) -> Optional[Session]:
        if db is not None:
            return db
        if self._session_factory is not None:
            return self._session_factory()
        return None

    def create_mission(
        self,
        user_objective: str = "",
        task_id: Optional[str] = None,
        objective: Optional[str] = None,
        initial_status: Any = MissionStatusEnum.INITIATED,
        mission_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> UltronMissionRecord:
        obj = objective or user_objective
        status_val = initial_status.value if hasattr(initial_status, "value") else str(initial_status)
        mid = mission_id or f"mission_{uuid.uuid4().hex[:8]}"
        record = UltronMissionRecord(
            id=mid,
            user_objective=obj,
            task_id=task_id,
            status=status_val,
            current_phase="START",
            mission_plan=[],
            assigned_specialists=[],
            approvals=[],
            blockers=[],
        )
        target_db = self._get_db(db)
        if target_db:
            target_db.add(record)
            target_db.commit()
            target_db.refresh(record)
        return record

    def update_status(
        self,
        mission_id: str,
        status: MissionStatusEnum,
        phase: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Optional[UltronMissionRecord]:
        target_db = self._get_db(db)
        if not target_db:
            return None
        rec = target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()
        if not rec:
            return None
        rec.status = status.value
        if phase:
            rec.current_phase = phase
        if status in [MissionStatusEnum.COMPLETED, MissionStatusEnum.FAILED, MissionStatusEnum.CANCELLED]:
            rec.completed_at = utc_now()
        rec.updated_at = utc_now()
        target_db.commit()
        target_db.refresh(rec)
        return rec

    def pause_mission(self, mission_id: str, reason: str = "User requested pause", db: Optional[Session] = None) -> Any:
        """Sets status to PAUSED (deliberate user suspension). Distinct from BLOCKED."""
        target_db = self._get_db(db)
        if not target_db:
            return False
        rec = target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()
        if not rec or rec.status in [MissionStatusEnum.CANCELLED.value]:
            return False
        rec.status = MissionStatusEnum.PAUSED.value
        rec.current_phase = reason
        rec.updated_at = utc_now()
        target_db.commit()
        target_db.refresh(rec)
        return rec

    def block_mission(self, mission_id: str, reason: str, db: Optional[Session] = None) -> Any:
        """Sets status to BLOCKED (waiting on external dependency, permission, or resource)."""
        target_db = self._get_db(db)
        if not target_db:
            return False
        rec = target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()
        if not rec:
            return False
        rec.status = MissionStatusEnum.BLOCKED.value
        rec.current_phase = f"BLOCKED: {reason}"
        blockers = list(rec.blockers or [])
        blockers.append({"reason": reason, "timestamp": utc_now().isoformat()})
        rec.blockers = blockers
        rec.updated_at = utc_now()
        target_db.commit()
        target_db.refresh(rec)
        return rec

    def resume_mission(self, mission_id: str, db: Optional[Session] = None) -> Any:
        """Resumes a PAUSED or BLOCKED mission."""
        target_db = self._get_db(db)
        if not target_db:
            return False
        rec = target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()
        if not rec or rec.status not in [MissionStatusEnum.PAUSED.value, MissionStatusEnum.BLOCKED.value]:
            return False
        rec.status = MissionStatusEnum.ACTIVE.value
        rec.current_phase = "RESUMED_EXECUTION"
        rec.updated_at = utc_now()
        target_db.commit()
        target_db.refresh(rec)
        return rec

    def cancel_mission(self, mission_id: str, db: Optional[Session] = None) -> bool:
        target_db = self._get_db(db)
        if not target_db:
            return False
        rec = target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()
        if not rec or rec.status in [MissionStatusEnum.COMPLETED.value, MissionStatusEnum.CANCELLED.value]:
            return False
        rec.status = MissionStatusEnum.CANCELLED.value
        rec.current_phase = "CANCELLED_BY_OPERATOR"
        rec.completed_at = utc_now()
        rec.updated_at = utc_now()
        target_db.commit()
        return True

    def get_mission(self, mission_id: str, db: Optional[Session] = None) -> Optional[UltronMissionRecord]:
        target_db = self._get_db(db)
        if not target_db:
            return None
        return target_db.query(UltronMissionRecord).filter(UltronMissionRecord.id == mission_id).first()

    def list_missions(self, limit: int = 50, db: Optional[Session] = None) -> List[UltronMissionRecord]:
        target_db = self._get_db(db)
        if not target_db:
            return []
        return target_db.query(UltronMissionRecord).order_by(UltronMissionRecord.created_at.desc()).limit(limit).all()


class ProgressLedger:
    """Tracks atomic step progression distinguishing PLANNED, ATTEMPTED, EXECUTED, and VERIFIED."""

    def __init__(self, session_factory=None):
        self._session_factory = session_factory

    def _get_db(self, db: Optional[Session]) -> Optional[Session]:
        if db is not None:
            return db
        if self._session_factory is not None:
            return self._session_factory()
        return None

    def record_event(
        self,
        mission_id: str,
        category: str,
        description: str,
        task_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> UltronProgressRecord:
        return self.log_progress(
            mission_id=mission_id,
            task_id=task_id or f"task_{mission_id[:8]}",
            assigned_agent="supervisor",
            status=category.upper(),
            planned_action=description,
            completed_action=description,
            db=db,
        )

    def get_mission_events(self, mission_id: str, db: Optional[Session] = None) -> List[UltronProgressRecord]:
        target_db = self._get_db(db)
        if not target_db:
            return []
        return self.get_mission_progress(mission_id=mission_id, db=target_db)

    def log_progress(
        self,
        mission_id: str,
        task_id: str,
        assigned_agent: str,
        status: str,  # PLANNED, ATTEMPTED, EXECUTED, VERIFIED, FAILED
        planned_action: str,
        completed_action: Optional[str] = None,
        verified_result: Optional[str] = None,
        evidence_reference: Optional[str] = None,
        failure_reason: Optional[str] = None,
        retry_count: int = 0,
        db: Optional[Session] = None,
    ) -> UltronProgressRecord:
        entry = UltronProgressRecord(
            mission_id=mission_id,
            task_id=task_id,
            assigned_agent=assigned_agent,
            status=status,
            planned_action=planned_action,
            completed_action=completed_action,
            verified_result=verified_result,
            evidence_reference=evidence_reference,
            failure_reason=failure_reason,
            retry_count=retry_count,
        )
        target_db = self._get_db(db)
        if target_db:
            target_db.add(entry)
            target_db.commit()
            target_db.refresh(entry)
        return entry

    def get_mission_progress(self, mission_id: str, db: Optional[Session] = None) -> List[UltronProgressRecord]:
        target_db = self._get_db(db)
        if not target_db:
            return []
        return (
            target_db.query(UltronProgressRecord)
            .filter(UltronProgressRecord.mission_id == mission_id)
            .order_by(UltronProgressRecord.timestamp.asc())
            .all()
        )


global_mission_ledger = MissionLedger()
global_progress_ledger = ProgressLedger()
