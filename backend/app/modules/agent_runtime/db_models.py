"""
ULTRON Stage 7: LangGraph Super Agent Runtime Database Models
Tables for Mission Ledger, Progress Ledger, Specialist Registry, Quality Verifications, and Watchdog Alerts.
"""

import datetime
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class UltronMissionRecord(Base):
    """Mission Ledger: Central operational record for LangGraph Super Agent missions."""
    __tablename__ = "ultron_missions"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    task_id = Column(String(50), nullable=True, index=True)
    user_objective = Column(Text, nullable=False)
    interpreted_objective = Column(Text, nullable=True)
    status = Column(String(30), default="INITIATED", nullable=False, index=True)
    current_phase = Column(String(100), default="START", nullable=False)
    mission_plan = Column(JSON, default=list, nullable=False)
    assigned_specialists = Column(JSON, default=list, nullable=False)
    approvals = Column(JSON, default=list, nullable=False)
    blockers = Column(JSON, default=list, nullable=False)
    final_report = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    progress_entries = relationship("UltronProgressRecord", back_populates="mission", cascade="all, delete-orphan")

    @property
    def mission_id(self) -> str:
        return self.id

    @property
    def pause_reason(self) -> str:
        return self.current_phase

    @property
    def block_reason(self) -> str:
        if self.blockers and isinstance(self.blockers, list) and len(self.blockers) > 0:
            last = self.blockers[-1]
            if isinstance(last, dict):
                return last.get("reason", self.current_phase)
        return self.current_phase


class UltronProgressRecord(Base):
    """Progress Ledger: Fine-grained tracking distinguishing planned, attempted, executed, and verified actions."""
    __tablename__ = "ultron_mission_progress"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    mission_id = Column(String(50), ForeignKey("ultron_missions.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String(50), nullable=False, index=True)
    assigned_agent = Column(String(100), nullable=False)
    status = Column(String(30), default="PLANNED", nullable=False)  # PLANNED, ATTEMPTED, EXECUTED, VERIFIED, FAILED
    planned_action = Column(Text, nullable=False)
    completed_action = Column(Text, nullable=True)
    verified_result = Column(Text, nullable=True)
    evidence_reference = Column(Text, nullable=True)
    failure_reason = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    mission = relationship("UltronMissionRecord", back_populates="progress_entries")

    @property
    def category(self) -> str:
        return self.status.lower()

    @property
    def description(self) -> str:
        return self.completed_action or self.planned_action


class UltronSpecialistRecord(Base):
    """Persistent Specialist Agent Registry."""
    __tablename__ = "ultron_specialist_agents"

    id = Column(String(100), primary_key=True)  # e.g. specialist_software_engineering
    name = Column(String(150), nullable=False)
    domain = Column(String(100), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    permissions = Column(JSON, default=list, nullable=False)
    risk_ceiling = Column(String(30), default="WRITE", nullable=False)
    max_token_budget = Column(Integer, default=16000, nullable=False)
    health_status = Column(String(30), default="HEALTHY", nullable=False)
    manifest_data = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class UltronQualityVerificationRecord(Base):
    """Independent Quality Verification Ledger."""
    __tablename__ = "ultron_quality_verifications"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    mission_id = Column(String(50), ForeignKey("ultron_missions.id", ondelete="CASCADE"), nullable=False, index=True)
    verdict = Column(String(30), nullable=False)  # VERIFIED, PARTIALLY_VERIFIED, FAILED, NEEDS_HUMAN_REVIEW
    evidence_items = Column(JSON, default=list, nullable=False)
    notes = Column(Text, nullable=True)
    verified_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class UltronWatchdogAlertRecord(Base):
    """Watchdog Operational Monitoring & Anomaly Ledger."""
    __tablename__ = "ultron_watchdog_alerts"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    mission_id = Column(String(50), nullable=True, index=True)
    alert_type = Column(String(50), nullable=False)  # STALL, INFINITE_LOOP, BUDGET_EXHAUSTED, TIMEOUT, HEARTBEAT_LOSS
    severity = Column(String(30), default="WARNING", nullable=False)  # WARNING, CRITICAL, HALT
    details = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)
