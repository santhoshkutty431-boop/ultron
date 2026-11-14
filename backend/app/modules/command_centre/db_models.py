"""
ULTRON Stage 13: Command Centre Database Models & Persistence Schema

Maintains persistent records for:
- UltronCommandAuditRecord: Audit log for emergency stops, security interventions, and owner administrative controls.
- UltronCommandSessionRecord: Command Centre session state, active operational modes, and alert levels.
"""

import datetime
from enum import Enum
from typing import Any, Dict, Optional
import uuid

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, JSON, String, Text
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class OperationalMode(str, Enum):
    AUTONOMOUS = "AUTONOMOUS"
    SUPERVISED = "SUPERVISED"
    RESTRICTED = "RESTRICTED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"


class AlertLevel(str, Enum):
    NORMAL = "NORMAL"
    ELEVATED = "ELEVATED"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class UltronCommandAuditRecord(Base):
    """
    Audited operational events from the Command Centre (e.g. Emergency Stop, Resume, Model Switch).
    """
    __tablename__ = "ultron_command_audit_records"

    audit_id = Column(String(64), primary_key=True, default=generate_uuid)
    action_type = Column(String(50), nullable=False, index=True)  # EMERGENCY_STOP, RESUME, MODE_CHANGE, APPROVAL
    initiated_by = Column(String(100), default="OWNER", nullable=False)
    target_subsystem = Column(String(100), default="CORE", nullable=False)
    details = Column(JSON, default=dict, nullable=False)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "action_type": self.action_type,
            "initiated_by": self.initiated_by,
            "target_subsystem": self.target_subsystem,
            "details": self.details or {},
            "ip_address": self.ip_address,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UltronCommandSessionRecord(Base):
    """
    State snapshot of the Command Centre operational mode and security alert status.
    """
    __tablename__ = "ultron_command_session_records"

    session_id = Column(String(64), primary_key=True, default=generate_uuid)
    operational_mode = Column(String(50), default=OperationalMode.SUPERVISED.value, nullable=False)
    alert_level = Column(String(50), default=AlertLevel.NORMAL.value, nullable=False)
    is_emergency_stopped = Column(Boolean, default=False, nullable=False)
    active_operator = Column(String(100), default="MASTER_CREATOR", nullable=False)
    active_reasoning_model = Column(String(100), default="gemini-2.5-pro", nullable=False)
    last_emergency_stop_at = Column(DateTime(timezone=True), nullable=True)
    last_resumed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "operational_mode": self.operational_mode,
            "alert_level": self.alert_level,
            "is_emergency_stopped": self.is_emergency_stopped,
            "active_operator": self.active_operator,
            "active_reasoning_model": self.active_reasoning_model,
            "last_emergency_stop_at": self.last_emergency_stop_at.isoformat() if self.last_emergency_stop_at else None,
            "last_resumed_at": self.last_resumed_at.isoformat() if self.last_resumed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
