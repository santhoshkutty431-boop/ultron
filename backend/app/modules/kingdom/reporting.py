"""
ULTRON Stage 9: Operational Intelligence Reporting Services
Generates structured, traceable reports across 10 operational dimensions:
  1. MISSION_EXECUTION
  2. DEPARTMENT_PERFORMANCE
  3. AGENT_EVALUATION
  4. INCIDENT_POSTMORTEM
  5. SYSTEM_RESOURCES
  6. MULTIAGENT_COLLABORATION
  7. CROSS_DEPARTMENT_DEPENDENCIES
  8. AUTONOMOUS_RECOVERY
  9. CAPABILITY_GAP_OPTIMIZATION
 10. EXECUTIVE_KINGDOM_SUMMARY

Strict reporting principle: distinguishes verified facts vs estimated values vs recommendations.
"""

from __future__ import annotations
import datetime
import logging
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.kingdom.db_models import (
    UltronOperationalReportRecord,
    utc_now,
)

logger = logging.getLogger("ultron.kingdom.reporting")


class KingdomReportingService:
    """
    Generates traceable, evidence-grounded reports for Kingdom operations.
    """

    def create_report(
        self,
        report_type: str,
        title: str,
        verified_facts: List[str],
        estimated_values: Optional[Dict[str, Any]] = None,
        recommendations: Optional[List[str]] = None,
        unresolved_issues: Optional[List[str]] = None,
        evidence_data: Optional[Dict[str, Any]] = None,
        mission_id: Optional[str] = None,
        department_id: Optional[str] = None,
        generated_by: str = "ULTRON_CORE",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Creates and stores a validated operational report.
        """
        report_id = f"rep_{uuid.uuid4().hex[:12]}"
        now_iso = utc_now().isoformat()

        report_payload = {
            "report_id": report_id,
            "report_type": report_type.upper(),
            "title": title,
            "mission_id": mission_id,
            "department_id": department_id,
            "verified_facts": verified_facts,
            "estimated_values": estimated_values or {},
            "recommendations": recommendations or [],
            "unresolved_issues": unresolved_issues or [],
            "evidence_data": evidence_data or {},
            "generated_by": generated_by,
            "created_at": now_iso,
        }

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
                rec = UltronOperationalReportRecord(
                    report_id=report_id,
                    report_type=report_payload["report_type"],
                    title=title,
                    mission_id=mission_id,
                    department_id=department_id,
                    verified_facts=verified_facts,
                    estimated_values=report_payload["estimated_values"],
                    recommendations=report_payload["recommendations"],
                    unresolved_issues=report_payload["unresolved_issues"],
                    evidence_data=report_payload["evidence_data"],
                    generated_by=generated_by,
                )
                db.add(rec)
                db.commit()
            except Exception as e:
                logger.warning("Failed to persist operational report: %s", e)
            finally:
                if owns_db:
                    db.close()

        logger.info("Generated %s report: '%s' (%s)", report_type, title, report_id)
        return report_payload

    def list_reports(
        self,
        report_type: Optional[str] = None,
        mission_id: Optional[str] = None,
        limit: int = 20,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Lists reports matching query criteria."""
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if not db:
            return []

        try:
            query = db.query(UltronOperationalReportRecord)
            if report_type:
                query = query.filter_by(report_type=report_type.upper())
            if mission_id:
                query = query.filter_by(mission_id=mission_id)

            records = query.order_by(UltronOperationalReportRecord.created_at.desc()).limit(limit).all()
            return [
                {
                    "report_id": r.report_id,
                    "report_type": r.report_type,
                    "title": r.title,
                    "mission_id": r.mission_id,
                    "department_id": r.department_id,
                    "verified_facts": r.verified_facts,
                    "estimated_values": r.estimated_values,
                    "recommendations": r.recommendations,
                    "unresolved_issues": r.unresolved_issues,
                    "evidence_data": r.evidence_data,
                    "generated_by": r.generated_by,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in records
            ]
        finally:
            if owns_db:
                db.close()


# Global singleton instance
global_reporting_service = KingdomReportingService()
