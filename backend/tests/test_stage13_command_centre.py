"""
ULTRON Stage 13: Command Centre Automated Test Suite

Verifies:
1. Persistence Models & Session Schema Integrity
2. Executive System Status & Hardware Resource Aggregation
3. Real Emergency Stop Circuit Breaker (Trips CapabilityRouter, halts workers, locks execution)
4. Two-Man Rule Owner Resumption (Blocks self-resumption, restores operational state)
5. Multilingual JARVIS Conversation Engine (English, Tamil, Tanglish, Mission Planning)
6. Reasoning Model Engine Switcher (Gemini, Claude, GPT-4o, Ollama Local)
7. Operational Event Timeline & Audit Logging
8. REST API Endpoints & Error Handling
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.app.db.models  # Connect all ORM models
from backend.app.db.session import Base, get_db
from backend.app.main import app
from backend.app.modules.command_centre.db_models import (
    AlertLevel,
    OperationalMode,
    UltronCommandAuditRecord,
    UltronCommandSessionRecord,
)
from backend.app.modules.command_centre.emergency_stop import global_emergency_stop
from backend.app.modules.command_centre.service import global_command_centre_service
from backend.app.modules.universal_access.capability_router import global_capability_router


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="module")
def api_client(test_db):
    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User

    test_owner = User(
        id="owner-cmd-test",
        username="cmd_owner",
        email="cmd@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


# ─── 1. DB Models & Persistence Tests ─────────────────────────────────────────

class TestCommandCentreDBModels:
    def test_audit_record_instantiation(self, test_db):
        audit = UltronCommandAuditRecord(
            action_type="EMERGENCY_STOP",
            initiated_by="OWNER",
            target_subsystem="CORE",
            details={"reason": "Test audit creation"},
        )
        test_db.add(audit)
        test_db.commit()
        test_db.refresh(audit)

        d = audit.to_dict()
        assert d["action_type"] == "EMERGENCY_STOP"
        assert d["initiated_by"] == "OWNER"
        assert "audit_id" in d

    def test_session_record_instantiation(self, test_db):
        sess = UltronCommandSessionRecord(
            operational_mode=OperationalMode.SUPERVISED.value,
            alert_level=AlertLevel.NORMAL.value,
            active_operator="MASTER_CREATOR",
            active_reasoning_model="gemini-2.5-pro",
        )
        test_db.add(sess)
        test_db.commit()
        test_db.refresh(sess)

        d = sess.to_dict()
        assert d["operational_mode"] == "SUPERVISED"
        assert d["active_reasoning_model"] == "gemini-2.5-pro"


# ─── 2. System Status & Hardware Telemetry Tests ─────────────────────────────

class TestCommandCentreStatus:
    def test_get_system_status_aggregation(self, test_db):
        status = global_command_centre_service.get_system_status(db=test_db)
        assert status["system_name"] == "ULTRON Universal AI Super Agent"
        assert "hardware" in status
        assert "cpu_percent" in status["hardware"]
        assert "ram_percent" in status["hardware"]
        assert "disk_percent" in status["hardware"]
        assert "subsystems" in status
        assert "agent_kingdom" in status["subsystems"]
        assert "universal_access" in status["subsystems"]
        assert "skill_kingdom" in status["subsystems"]


# ─── 3. Real Emergency Stop & Circuit Breaker Tests ──────────────────────────

class TestEmergencyStopController:
    def test_emergency_stop_trips_router_and_locks_execution(self, test_db):
        # 1. Trigger Emergency Stop
        stop_res = global_emergency_stop.trigger_emergency_stop(
            reason="Security containment drill.",
            initiated_by="OWNER",
            db=test_db,
        )
        assert stop_res["emergency_stopped"] is True
        assert stop_res["operational_mode"] == "EMERGENCY_STOPPED"
        assert stop_res["alert_level"] == "CRITICAL"
        assert global_capability_router.emergency_stopped is True

        # 2. Verify capability routing is hard blocked with PermissionError
        with pytest.raises(PermissionError) as exc_info:
            global_capability_router.execute_capability_sync(
                target_id="mock_device",
                capability="reboot",
                db=test_db,
            )
        assert "System Emergency Stop is currently ACTIVE" in str(exc_info.value)

    def test_self_resumption_prohibited(self, test_db):
        # Attempt self-resumption by autonomous agent
        with pytest.raises(PermissionError) as exc_info:
            global_emergency_stop.resume_system(
                approver="AUTONOMOUS_AGENT",
                db=test_db,
            )
        assert "Self-resumption forbidden" in str(exc_info.value)

    def test_owner_resumption_restores_operations(self, test_db):
        # Owner authorizes resumption
        resume_res = global_emergency_stop.resume_system(
            approver="OWNER",
            reason="Containment verified. Resuming normal operations.",
            db=test_db,
        )
        assert resume_res["emergency_stopped"] is False
        assert resume_res["operational_mode"] == "SUPERVISED"
        assert global_emergency_stop.is_stopped is False
        assert global_capability_router.emergency_stopped is False


# ─── 4. Multilingual JARVIS Dialogue Tests ────────────────────────────────────

class TestJarvisMultilingualChat:
    def test_jarvis_english_dialogue(self, test_db):
        res = global_command_centre_service.process_chat_message(
            message="Hello Jarvis, what is your current operational status?",
            session_id="test_sess_en",
            db=test_db,
        )
        assert res["role"] == "assistant"
        assert res["language"] == "en"
        assert "operational" in res["text"].lower() or "greetings" in res["text"].lower()

    def test_jarvis_tamil_dialogue(self, test_db):
        res = global_command_centre_service.process_chat_message(
            message="வணக்கம் அல்ட்ரான், கணினி நிலை எப்படி இருக்கிறது?",
            session_id="test_sess_ta",
            db=test_db,
        )
        assert res["role"] == "assistant"
        assert res["language"] == "ta"
        assert "வணக்கம்" in res["text"] or "இயங்குகிறது" in res["text"]

    def test_jarvis_tanglish_dialogue(self, test_db):
        res = global_command_centre_service.process_chat_message(
            message="Vanakkam boss, eppadi irukku system status?",
            session_id="test_sess_tanglish",
            db=test_db,
        )
        assert res["role"] == "assistant"
        assert res["language"] == "tanglish"
        assert "Boss" in res["text"] or "ready" in res["text"].lower()

    def test_jarvis_mission_creation_intent(self, test_db):
        res = global_command_centre_service.process_chat_message(
            message="Ultron, build an Android shopping app with Room database",
            session_id="test_sess_mission",
            db=test_db,
        )
        assert res["mission_created"] is True
        assert res["mission_payload"] is not None
        assert res["mission_payload"]["target_platform"] == "Android"
        assert "Software Engineering" in res["mission_payload"]["assigned_departments"]


# ─── 5. Reasoning Model Switcher Tests ────────────────────────────────────────

class TestReasoningModelSwitcher:
    def test_switch_model_valid(self, test_db):
        res = global_command_centre_service.switch_reasoning_model("claude-3-7-sonnet", db=test_db)
        assert res["status"] == "SWITCHED"
        assert res["active_model"] == "claude-3-7-sonnet"

        # Restore default
        global_command_centre_service.switch_reasoning_model("gemini-2.5-pro", db=test_db)

    def test_switch_model_invalid_raises_error(self, test_db):
        with pytest.raises(ValueError) as exc_info:
            global_command_centre_service.switch_reasoning_model("unregistered_fake_model", db=test_db)
        assert "not in the configured model provider registry" in str(exc_info.value)


# ─── 6. REST API Endpoints Tests ──────────────────────────────────────────────

class TestCommandCentreAPI:
    def test_get_status_api(self, api_client):
        resp = api_client.get("/api/v1/command-centre/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["system_name"] == "ULTRON Universal AI Super Agent"
        assert "hardware" in data
        assert "subsystems" in data

    def test_get_telemetry_api(self, api_client):
        resp = api_client.get("/api/v1/command-centre/telemetry")
        assert resp.status_code == 200
        data = resp.json()
        assert "hardware" in data
        assert "cpu_percent" in data["hardware"]

    def test_chat_api(self, api_client):
        resp = api_client.post(
            "/api/v1/command-centre/chat",
            json={"message": "Hey Jarvis, run system check", "session_id": "api_test_sess"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["role"] == "assistant"
        assert len(data["text"]) > 0

    def test_emergency_stop_and_resume_api(self, api_client):
        # 1. Trigger stop
        stop_resp = api_client.post(
            "/api/v1/command-centre/emergency-stop",
            json={"reason": "API Emergency stop test", "initiated_by": "OWNER"},
        )
        assert stop_resp.status_code == 200
        assert stop_resp.json()["emergency_stopped"] is True

        # 2. Verify chat is gated during emergency stop
        chat_resp = api_client.post(
            "/api/v1/command-centre/chat",
            json={"message": "Try to execute something", "session_id": "api_test_sess"},
        )
        assert chat_resp.status_code == 200
        assert chat_resp.json()["is_emergency_stopped"] is True

        # 3. Resume
        resume_resp = api_client.post(
            "/api/v1/command-centre/resume",
            json={"approver": "OWNER", "reason": "API resume verified"},
        )
        assert resume_resp.status_code == 200
        assert resume_resp.json()["emergency_stopped"] is False

    def test_model_switch_api(self, api_client):
        resp = api_client.post(
            "/api/v1/command-centre/model-switch",
            json={"model_id": "gemini-2.5-flash"},
        )
        assert resp.status_code == 200
        assert resp.json()["active_model"] == "gemini-2.5-flash"

        # Revert
        api_client.post(
            "/api/v1/command-centre/model-switch",
            json={"model_id": "gemini-2.5-pro"},
        )

    def test_timeline_and_audits_api(self, api_client):
        resp_t = api_client.get("/api/v1/command-centre/timeline")
        assert resp_t.status_code == 200
        assert "events" in resp_t.json()

        resp_a = api_client.get("/api/v1/command-centre/audits")
        assert resp_a.status_code == 200
        assert "audits" in resp_a.json()
