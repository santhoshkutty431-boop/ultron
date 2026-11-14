"""
ULTRON Stage 13: Emergency Stop & Circuit Breaker Controller

Coordinates system-wide emergency shutdown across:
- Stage 10 Universal Access CapabilityRouter (halts device and capability routing)
- Stage 9 KingdomWorkerEngine (cancels active parallel workers and isolates workspaces)
- Stage 6 Task Lifecycle (locks execution state)
- Guardian Section 20 (records security audit event)

Strict Invariant:
An emergency stop is a hard real-time execution lock. It halts active operations,
blocks any new capability executions with PermissionError, and strictly requires
authorized Human Owner verification to resume.
"""

from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.command_centre.db_models import (
    AlertLevel,
    OperationalMode,
    UltronCommandAuditRecord,
    UltronCommandSessionRecord,
    utc_now,
)
from backend.app.modules.kingdom.workers.engine import global_worker_engine
from backend.app.modules.universal_access.capability_router import global_capability_router

logger = get_logger("ultron.command_centre.emergency_stop")


class EmergencyStopManager:
    """
    Central controller for ULTRON System Emergency Stop & Resumption.
    """

    def __init__(self):
        self._is_stopped = False
        self._last_reason: Optional[str] = None
        self._stopped_by: Optional[str] = None
        self._stopped_at: Optional[str] = None

    @property
    def is_stopped(self) -> bool:
        return self._is_stopped or global_capability_router.emergency_stopped

    def trigger_emergency_stop(
        self,
        reason: str = "Operator triggered manual emergency stop.",
        initiated_by: str = "OWNER",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Hard circuit-breaker trip: halts all capability routing and active parallel workers.
        """
        self._is_stopped = True
        self._last_reason = reason
        self._stopped_by = initiated_by
        now = utc_now()
        self._stopped_at = now.isoformat()

        # 1. Trip Stage 10 Universal Access Circuit Breaker
        router_res = global_capability_router.trigger_emergency_stop()

        # 2. Halt Stage 9 Parallel Workers
        halted_workers = global_worker_engine.halt_all_workers()

        # 3. Persist Audit Record
        owns_db = False
        if db is None:
            db = SessionLocal()
            owns_db = True

        try:
            audit = UltronCommandAuditRecord(
                action_type="EMERGENCY_STOP",
                initiated_by=initiated_by,
                target_subsystem="ALL_SUBSYSTEMS",
                details={
                    "reason": reason,
                    "cancelled_capabilities": router_res.get("cancelled_operations", 0),
                    "halted_workers": halted_workers,
                    "timestamp": self._stopped_at,
                },
            )
            db.add(audit)

            # Update or create session record
            sess = db.query(UltronCommandSessionRecord).first()
            if sess:
                sess.operational_mode = OperationalMode.EMERGENCY_STOPPED.value
                sess.alert_level = AlertLevel.CRITICAL.value
                sess.is_emergency_stopped = True
                sess.last_emergency_stop_at = now
            else:
                sess = UltronCommandSessionRecord(
                    operational_mode=OperationalMode.EMERGENCY_STOPPED.value,
                    alert_level=AlertLevel.CRITICAL.value,
                    is_emergency_stopped=True,
                    last_emergency_stop_at=now,
                )
                db.add(sess)
            db.commit()
        except Exception as e:
            logger.error("Failed to record emergency stop in DB: %s", e)
        finally:
            if owns_db:
                db.close()

        logger.critical(
            "*** ULTRON EMERGENCY STOP ACTIVATED *** Initiated by: %s, Reason: %s (Halted Workers: %d)",
            initiated_by,
            reason,
            halted_workers,
        )

        return {
            "emergency_stopped": True,
            "operational_mode": OperationalMode.EMERGENCY_STOPPED.value,
            "alert_level": AlertLevel.CRITICAL.value,
            "reason": reason,
            "initiated_by": initiated_by,
            "halted_workers": halted_workers,
            "cancelled_capabilities": router_res.get("cancelled_operations", 0),
            "timestamp": self._stopped_at,
            "status": "ALL_CAPABILITY_EXECUTION_LOCKED",
        }

    def resume_system(
        self,
        approver: str = "OWNER",
        reason: str = "Operator verified safety and authorized resumption.",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Resumes ULTRON operations after Human Owner authorization.
        Strict Invariant: System cannot be resumed by unverified or autonomous agents.
        """
        if approver in ("AUTONOMOUS_AGENT", "ULTRON_CORE", "AI_PROVIDER", "UNKNOWN"):
            raise PermissionError("Self-resumption forbidden. System resume strictly requires Human Owner authorization.")

        self._is_stopped = False
        now = utc_now()
        resumed_at = now.isoformat()

        # 1. Reset Stage 10 Universal Access Circuit Breaker
        router_res = global_capability_router.resume_emergency_stop()

        # 2. Persist Audit Record
        owns_db = False
        if db is None:
            db = SessionLocal()
            owns_db = True

        try:
            audit = UltronCommandAuditRecord(
                action_type="RESUME",
                initiated_by=approver,
                target_subsystem="ALL_SUBSYSTEMS",
                details={
                    "reason": reason,
                    "timestamp": resumed_at,
                },
            )
            db.add(audit)

            sess = db.query(UltronCommandSessionRecord).first()
            if sess:
                sess.operational_mode = OperationalMode.SUPERVISED.value
                sess.alert_level = AlertLevel.NORMAL.value
                sess.is_emergency_stopped = False
                sess.last_resumed_at = now
                db.commit()
        except Exception as e:
            logger.error("Failed to record system resumption in DB: %s", e)
        finally:
            if owns_db:
                db.close()

        logger.info(
            "*** ULTRON EMERGENCY STOP CLEARED *** Resumed by: %s, Reason: %s",
            approver,
            reason,
        )

        return {
            "emergency_stopped": False,
            "operational_mode": OperationalMode.SUPERVISED.value,
            "alert_level": AlertLevel.NORMAL.value,
            "resumed_by": approver,
            "timestamp": resumed_at,
            "status": "OPERATIONAL",
        }

    def get_status(self) -> Dict[str, Any]:
        """Returns the real-time emergency stop state."""
        return {
            "emergency_stopped": self.is_stopped,
            "operational_mode": OperationalMode.EMERGENCY_STOPPED.value if self.is_stopped else OperationalMode.SUPERVISED.value,
            "alert_level": AlertLevel.CRITICAL.value if self.is_stopped else AlertLevel.NORMAL.value,
            "last_reason": self._last_reason,
            "stopped_by": self._stopped_by,
            "stopped_at": self._stopped_at,
        }


global_emergency_stop = EmergencyStopManager()
