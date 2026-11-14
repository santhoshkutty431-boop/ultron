"""
ULTRON Stage 14: Production Hardening & Full Integration REST API Endpoints

Provides HTTP interfaces for:
- Pre-flight comprehensive system health verifier across all 14 stages
- Integrated 8-category security hardening & penetration audit
- Automated end-to-end execution of the 6 mandatory autonomous scenarios
- Historical hardening audit and scenario verification reports
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.production_hardening.db_models import (
    UltronHardeningAuditRecord,
    UltronScenarioExecutionRecord,
)
from backend.app.modules.production_hardening.health_verifier import global_health_verifier
from backend.app.modules.production_hardening.scenario_runner import global_scenario_runner
from backend.app.modules.production_hardening.security_audit import global_security_scanner

router = APIRouter(dependencies=[Depends(get_current_owner)])


# ─── Pydantic Request Models ───────────────────────────────────────────────────

class ScenarioRunRequest(BaseModel):
    scenario_number: Optional[int] = Field(
        default=None,
        ge=1,
        le=6,
        description="Optional scenario number (1-6). If None, all 6 scenarios run sequentially.",
    )


# ─── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/health", summary="Pre-Flight System Health Diagnostics")
async def verify_system_health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Runs automated pre-flight health checks across database, vault, model provider,
    universal access, agent kingdom, skill kingdom, evolution engine, and guardian circuit breaker.
    """
    try:
        return global_health_verifier.verify_system_health(db=db)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Health verification failed: {e}",
        )


@router.post("/security-audit", summary="Integrated Security Hardening Audit")
async def run_security_audit(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Executes the 8-category automated security hardening test suite:
    SQL injection, SSRF, path traversal, command injection, prompt injection,
    secret isolation, Guardian Two-Man Rule, and self-approval prohibition.
    """
    try:
        return global_security_scanner.run_full_security_audit(db=db)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Security hardening audit failed: {e}",
        )


@router.post("/run-scenarios", summary="Execute End-to-End Autonomous Scenarios")
async def run_scenarios(
    payload: Optional[ScenarioRunRequest] = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Executes either all 6 mandatory autonomous scenarios or a single selected scenario,
    generating verifiable execution records and evidence.
    """
    try:
        scenario_num = payload.scenario_number if payload else None
        if scenario_num is None:
            return global_scenario_runner.run_all_scenarios(db=db)
        
        if scenario_num == 1:
            res = global_scenario_runner.run_scenario_1_software_development(db=db)
        elif scenario_num == 2:
            res = global_scenario_runner.run_scenario_2_research_synthesis(db=db)
        elif scenario_num == 3:
            res = global_scenario_runner.run_scenario_3_device_operations(db=db)
        elif scenario_num == 4:
            res = global_scenario_runner.run_scenario_4_skill_evolution(db=db)
        elif scenario_num == 5:
            res = global_scenario_runner.run_scenario_5_failure_recovery(db=db)
        elif scenario_num == 6:
            res = global_scenario_runner.run_scenario_6_security_attacks(db=db)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid scenario number: {scenario_num}",
            )

        return {
            "status": "COMPLETED",
            "scenario": res,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scenario execution failed: {e}",
        )


@router.get("/reports", summary="Hardening & Scenario Reports History")
async def get_reports(
    report_type: Optional[str] = Query(None, description="FILTER: 'audits' or 'scenarios'"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Retrieves historical records for security audits and autonomous scenario verification runs.
    """
    try:
        audits = []
        scenarios = []

        if report_type != "scenarios":
            audit_records = (
                db.query(UltronHardeningAuditRecord)
                .order_by(UltronHardeningAuditRecord.created_at.desc())
                .limit(limit)
                .all()
            )
            audits = [a.to_dict() for a in audit_records]

        if report_type != "audits":
            scenario_records = (
                db.query(UltronScenarioExecutionRecord)
                .order_by(UltronScenarioExecutionRecord.created_at.desc())
                .limit(limit)
                .all()
            )
            scenarios = [s.to_dict() for s in scenario_records]

        return {
            "audits": audits,
            "scenarios": scenarios,
            "total_audits_found": len(audits),
            "total_scenarios_found": len(scenarios),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to query hardening reports: {e}",
        )
