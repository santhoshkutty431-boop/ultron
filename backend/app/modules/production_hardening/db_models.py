"""
ULTRON Stage 14: Production Hardening & Full Integration Database Models

Maintains persistent records for:
- UltronHardeningAuditRecord: Security audit findings, vulnerability scans, and system pre-flight health checks.
- UltronScenarioExecutionRecord: Traceable evidence logs of end-to-end autonomous mission scenarios.
"""

import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, JSON, String, Text
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class AuditVerdict(str, Enum):
    PASSED = "PASSED"
    WARNING = "WARNING"
    FAILED = "FAILED"


class UltronHardeningAuditRecord(Base):
    """
    Stores automated security scan reports, attack resistance evaluations, and pre-flight health checks.
    """
    __tablename__ = "ultron_hardening_audit_records"

    audit_id = Column(String(64), primary_key=True, default=generate_uuid)
    audit_type = Column(String(50), nullable=False, index=True)  # SECURITY_SCAN, PREFLIGHT_HEALTH, RESILIENCE
    verdict = Column(String(50), default=AuditVerdict.PASSED.value, nullable=False, index=True)
    tests_run = Column(Integer, default=0, nullable=False)
    tests_passed = Column(Integer, default=0, nullable=False)
    tests_failed = Column(Integer, default=0, nullable=False)
    findings = Column(JSON, default=list, nullable=False)
    conducted_by = Column(String(100), default="ULTRON_SECURITY_CONTROLLER", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "audit_type": self.audit_type,
            "verdict": self.verdict,
            "tests_run": self.tests_run,
            "tests_passed": self.tests_passed,
            "tests_failed": self.tests_failed,
            "findings": self.findings or [],
            "conducted_by": self.conducted_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UltronScenarioExecutionRecord(Base):
    """
    Traceable execution records and evidence of end-to-end autonomous mission scenarios.
    """
    __tablename__ = "ultron_scenario_execution_records"

    scenario_id = Column(String(64), primary_key=True, default=generate_uuid)
    scenario_number = Column(Integer, nullable=False, index=True)  # 1 through 6
    scenario_name = Column(String(200), nullable=False)
    status = Column(String(50), default="COMPLETED", nullable=False, index=True)
    duration_ms = Column(Float, default=0.0, nullable=False)
    steps_executed = Column(JSON, default=list, nullable=False)
    evidence_summary = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "scenario_number": self.scenario_number,
            "scenario_name": self.scenario_name,
            "status": self.status,
            "duration_ms": self.duration_ms,
            "steps_executed": self.steps_executed or [],
            "evidence_summary": self.evidence_summary,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
