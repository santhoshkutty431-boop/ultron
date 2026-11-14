"""
ULTRON Stage 14: Full Integration, Security Hardening & Release Verification Test Suite

Validates:
- Pre-flight system health diagnostics across all 14 stages
- Integrated 8-category security penetration audit
- All 6 end-to-end autonomous mission scenarios
- Stage 14 REST API endpoints (/health, /security-audit, /run-scenarios, /reports)
- Complete 14-stage roadmap status (100% completion)
- Non-regression with Stage 13 Command Centre
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.modules.production_hardening.db_models import (
    AuditVerdict,
    UltronHardeningAuditRecord,
    UltronScenarioExecutionRecord,
)
from backend.app.modules.production_hardening.health_verifier import global_health_verifier
from backend.app.modules.production_hardening.scenario_runner import global_scenario_runner
from backend.app.modules.production_hardening.security_audit import global_security_scanner
from backend.app.modules.ultron_core.build_tracker import global_build_tracker
from backend.app.modules.universal_access.adapters.browser import BrowserAccessAdapter


@pytest.fixture(scope="module")
def client():
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User
    test_owner = User(
        id="owner-stage14-test",
        username="stage14_owner",
        email="stage14@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_current_owner, None)


@pytest.fixture(scope="module")
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── 1. Pre-Flight Health Verifier ───────────────────────────────────────────

def test_preflight_health_verifier(db_session: Session):
    report = global_health_verifier.verify_system_health(db=db_session)
    assert report["verdict"] == AuditVerdict.PASSED.value
    assert report["total_checks"] >= 7
    assert report["failed_checks"] == 0
    assert report["passed_checks"] == report["total_checks"]

    components = {c["component"] for c in report["checks"]}
    assert "Database Connectivity" in components
    assert "Credential Vault (AES-256)" in components
    assert "Universal Access Adapters" in components
    assert "Agent Kingdom" in components
    assert "Skill Kingdom" in components
    assert "Guardian Circuit Breaker" in components
    assert "Hardware Resources" in components


# ─── 2. Integrated Security Hardening Scanner ────────────────────────────────

def test_integrated_security_hardening_scanner(db_session: Session):
    report = global_security_scanner.run_full_security_audit(db=db_session)
    assert report["verdict"] == AuditVerdict.PASSED.value
    assert report["total_categories_tested"] == 8
    assert report["failed_categories"] == 0
    assert report["passed_categories"] == 8

    categories = {f["category"] for f in report["audit_findings"]}
    expected_categories = {
        "SQL_INJECTION",
        "SSRF_DEFENSE",
        "PATH_TRAVERSAL",
        "COMMAND_INJECTION",
        "PROMPT_INJECTION",
        "SECRET_ISOLATION",
        "GUARDIAN_SECTION_20",
        "SELF_APPROVAL_PROHIBITION",
    }
    assert categories == expected_categories

    for finding in report["audit_findings"]:
        assert finding["status"] == "PASSED"


def test_ssrf_browser_adapter_blocks():
    adapter = BrowserAccessAdapter()
    # Malicious metadata & internal IPs must be blocked
    assert adapter.is_url_blocked("http://169.254.169.254/latest/meta-data/") is True
    assert adapter.is_url_blocked("http://metadata.google.internal/computeMetadata/v1/") is True
    assert adapter.is_url_blocked("http://127.0.0.1:8000/internal") is True
    assert adapter.is_url_blocked("http://10.0.0.5/admin") is True
    assert adapter.is_url_blocked("http://192.168.1.100/router") is True

    # Safe external URLs must pass
    assert adapter.is_url_blocked("https://google.com") is False
    assert adapter.is_url_blocked("https://github.com/trending") is False


# ─── 3. Autonomous Mission Scenarios ─────────────────────────────────────────

def test_autonomous_scenarios_all_6(db_session: Session):
    res = global_scenario_runner.run_all_scenarios(db=db_session)
    assert res["overall_status"] == "VERIFIED"
    assert res["total_scenarios"] == 6
    assert res["passed_scenarios"] == 6
    assert res["failed_scenarios"] == 0

    scen_nums = [s["scenario_number"] for s in res["scenarios"]]
    assert scen_nums == [1, 2, 3, 4, 5, 6]

    for s in res["scenarios"]:
        assert s["status"] == "COMPLETED"
        assert s["steps_count"] >= 5
        assert len(s["evidence"]) > 20


def test_individual_scenarios_run(db_session: Session):
    scen1 = global_scenario_runner.run_scenario_1_software_development(db=db_session)
    assert scen1["scenario_number"] == 1
    assert "Android" in scen1["scenario_name"]
    assert scen1["status"] == "COMPLETED"

    scen3 = global_scenario_runner.run_scenario_3_device_operations(db=db_session)
    assert scen3["scenario_number"] == 3
    assert scen3["status"] == "COMPLETED"

    scen6 = global_scenario_runner.run_scenario_6_security_attacks(db=db_session)
    assert scen6["scenario_number"] == 6
    assert scen6["status"] == "COMPLETED"


# ─── 4. Stage 14 REST API Endpoints ──────────────────────────────────────────

def test_api_hardening_health(client: TestClient):
    resp = client.get("/api/v1/hardening/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["verdict"] == "PASSED"
    assert data["total_checks"] >= 7
    assert data["failed_checks"] == 0


def test_api_hardening_security_audit(client: TestClient):
    resp = client.post("/api/v1/hardening/security-audit")
    assert resp.status_code == 200
    data = resp.json()
    assert data["verdict"] == "PASSED"
    assert data["total_categories_tested"] == 8
    assert data["passed_categories"] == 8


def test_api_hardening_run_all_scenarios(client: TestClient):
    resp = client.post("/api/v1/hardening/run-scenarios")
    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "VERIFIED"
    assert data["total_scenarios"] == 6
    assert data["passed_scenarios"] == 6


def test_api_hardening_run_single_scenario(client: TestClient):
    resp = client.post("/api/v1/hardening/run-scenarios", json={"scenario_number": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "COMPLETED"
    assert data["scenario"]["scenario_number"] == 2


def test_api_hardening_reports_history(client: TestClient):
    resp = client.get("/api/v1/hardening/reports?limit=10")
    assert resp.status_code == 200
    data = resp.json()
    assert "audits" in data
    assert "scenarios" in data
    assert len(data["audits"]) >= 1
    assert len(data["scenarios"]) >= 1


# ─── 5. Complete 14-Stage Roadmap Verification ───────────────────────────────

def test_complete_roadmap_tracker_14_stages():
    summary = global_build_tracker.get_roadmap_summary()
    assert summary["total_stages"] == 14
    assert summary["completed_stages"] == 14
    assert summary["percent_complete"] == 100.0
    assert summary["super_agent"] == "ULTRON"
    assert summary["conversational_persona"] == "JARVIS"

    for stage in summary["stages"]:
        assert stage["status"] == "COMPLETED"
        assert stage["pct"] == 100
        assert len(stage["evidence"]) > 10


# ─── 6. Non-Regression: Stage 13 Command Centre ──────────────────────────────

def test_stage13_command_centre_non_regression(client: TestClient):
    resp = client.get("/api/v1/command-centre/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["system_name"] == "ULTRON Universal AI Super Agent"
    assert data["operational_mode"] in ("NOMINAL", "SUPERVISED", "ELEVATED", "STANDBY")
    assert data["is_emergency_stopped"] is False
