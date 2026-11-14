"""
ULTRON Stage 9: Observational Telemetry Agent & Unified Event Correlation
Provides continuous, read-only operational observation across:
- Agents (states, token velocity, collaboration)
- Missions (DAG bottlenecks, progress, stalled workflows)
- Workers (sandboxed execution, checkpoints, crashes)
- System Resources (CPU, memory, storage, quotas)
- Intelligence (evaluation trends, accuracy, regressions)
Strictly enforces read-only authority: cannot self-approve interventions or bypass Guardian.
"""

from __future__ import annotations
import datetime
import logging
import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.kingdom.db_models import (
    UltronObservationRecord,
    utc_now,
)

logger = logging.getLogger("ultron.kingdom.observation")


@dataclass
class ObservationEvent:
    category: str  # AGENT, MISSION, WORKER, SYSTEM, INTELLIGENCE
    severity: str  # INFO, WARNING, ANOMALY, CRITICAL
    summary: str
    details: str
    mission_id: Optional[str] = None
    task_id: Optional[str] = None
    agent_id: Optional[str] = None
    worker_id: Optional[str] = None
    correlation_id: Optional[str] = None
    recommendations: List[str] = field(default_factory=list)
    is_simulated: bool = False


class ObservationalAgent:
    """
    Dedicated read-only observational agent monitoring all Kingdom operations.
    Correlates events across unified execution IDs and detects anomalies or stalls.
    """

    def __init__(self) -> None:
        self.agent_id = "observational_agent"
        self._in_memory_log: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        self.is_read_only = True  # Strict architectural invariant

    def assert_read_only(self) -> None:
        """Enforces that the observational agent cannot execute write or mutating operations."""
        if not self.is_read_only:
            raise PermissionError("Observational Agent authority violation: strictly read-only.")

    def record_observation(
        self,
        category: str,
        severity: str,
        summary: str,
        details: str,
        mission_id: Optional[str] = None,
        task_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        worker_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        recommendations: Optional[List[str]] = None,
        is_simulated: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Records an operational finding with unified correlation IDs.
        """
        self.assert_read_only()
        rec_id = f"obs_{uuid.uuid4().hex[:12]}"
        now_iso = utc_now().isoformat()
        recs = recommendations or []

        obs_dict = {
            "observation_id": rec_id,
            "category": category.upper(),
            "severity": severity.upper(),
            "summary": summary,
            "details": details,
            "mission_id": mission_id,
            "task_id": task_id,
            "agent_id": agent_id,
            "worker_id": worker_id,
            "correlation_id": correlation_id or mission_id,
            "recommendations": recs,
            "is_simulated": is_simulated,
            "created_at": now_iso,
        }

        with self._lock:
            self._in_memory_log.append(obs_dict)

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
                db_rec = UltronObservationRecord(
                    observation_id=rec_id,
                    category=obs_dict["category"],
                    severity=obs_dict["severity"],
                    summary=summary,
                    details=details,
                    mission_id=mission_id,
                    task_id=task_id,
                    agent_id=agent_id,
                    worker_id=worker_id,
                    correlation_id=obs_dict["correlation_id"],
                    recommendations=recs,
                    is_simulated=is_simulated,
                )
                db.add(db_rec)
                db.commit()
            except Exception as e:
                logger.warning("Failed to persist observation record: %s", e)
            finally:
                if owns_db:
                    db.close()

        logger.info("Observation [%s] %s: %s", obs_dict["severity"], obs_dict["category"], summary)
        return obs_dict

    def observe_mission(self, mission_id: str, tasks: List[Any]) -> Dict[str, Any]:
        """
        Analyzes a mission's execution graph, detecting completed, active, and stalled tasks.
        """
        self.assert_read_only()
        total = len(tasks)
        completed = sum(1 for t in tasks if getattr(t, "status", "") == "COMPLETED")
        running = sum(1 for t in tasks if getattr(t, "status", "") == "RUNNING")
        failed = sum(1 for t in tasks if getattr(t, "status", "") == "FAILED")
        pending = sum(1 for t in tasks if getattr(t, "status", "") == "PENDING")

        progress_pct = round((completed / total * 100), 1) if total > 0 else 0.0

        # Stall detection: if tasks are pending but no workers are active
        stalled = (pending > 0 and running == 0 and completed < total and failed == 0)

        findings: List[str] = []
        if stalled:
            findings.append("Potential mission stall detected: pending tasks remain without active worker processes.")
            self.record_observation(
                category="MISSION",
                severity="WARNING",
                summary=f"Mission {mission_id} stall risk detected",
                details=f"Tasks: {completed}/{total} completed, {pending} pending, 0 running.",
                mission_id=mission_id,
                recommendations=["Evaluate dependency resolution in ParallelExecutionCoordinator"],
            )

        if failed > 0:
            findings.append(f"{failed} task(s) encountered failure during mission execution.")

        return {
            "mission_id": mission_id,
            "total_tasks": total,
            "completed_tasks": completed,
            "running_tasks": running,
            "failed_tasks": failed,
            "pending_tasks": pending,
            "progress_percent": progress_pct,
            "is_stalled": stalled,
            "findings": findings,
            "observed_at": utc_now().isoformat(),
        }

    def get_timeline(
        self,
        mission_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        limit: int = 50,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves a correlated chronological sequence of operational events.
        """
        self.assert_read_only()
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if db:
            try:
                query = db.query(UltronObservationRecord)
                if mission_id:
                    query = query.filter_by(mission_id=mission_id)
                if correlation_id:
                    query = query.filter_by(correlation_id=correlation_id)

                records = query.order_by(UltronObservationRecord.created_at.desc()).limit(limit).all()
                if records:
                    return [
                        {
                            "observation_id": r.observation_id,
                            "category": r.category,
                            "severity": r.severity,
                            "summary": r.summary,
                            "details": r.details,
                            "mission_id": r.mission_id,
                            "task_id": r.task_id,
                            "agent_id": r.agent_id,
                            "worker_id": r.worker_id,
                            "correlation_id": r.correlation_id,
                            "recommendations": r.recommendations,
                            "created_at": r.created_at.isoformat() if r.created_at else None,
                        }
                        for r in records
                    ]
            except Exception as e:
                logger.warning("Failed to fetch observation records from DB: %s", e)
            finally:
                if owns_db:
                    db.close()

        # Fallback to in-memory log
        with self._lock:
            results = list(self._in_memory_log)
            if mission_id:
                results = [r for r in results if r.get("mission_id") == mission_id]
            if correlation_id:
                results = [r for r in results if r.get("correlation_id") == correlation_id]
            return results[-limit:]


# Global singleton instance
observational_agent = ObservationalAgent()
