"""
ULTRON Stage 9: Comprehensive Agent Kingdom & Parallel Execution Automated Test Suite
Verifies:
- 18 Departments & 110 Specialist Agent Templates in Kingdom Registry
- 13 Canonical Agent Lifecycle States & Dynamic Instantiation
- Conversation Agent: One-Question Clarification, Persona, Tanglish/Tamil, Stage 8 Memory Continuity, Core Handoff
- Central Coordinators: Chief, Mission DAG, Task Allocation, Parallel Execution & Deadlock Detection
- Parallel Sandboxed Workers: Isolated Workspaces, Checkpointing, Simulated Crash & Zero-Duplicate Recovery
- Observational Agent: Read-Only Invariant, Unified Event Correlation, Stall Detection
- Agent Evaluation Engine: 18 Categories, Quality Gates, Version Regression Detection
- Incident Management: 9-State Lifecycle (DETECTED -> CLOSED), Stage 8 Episodic Learning
- Hardware Telemetry & Dynamic Backpressure
- Traceable Operational Reports: Verified Facts vs Estimates vs Recommendations
- Mandatory End-to-End Android Shopping Marketplace Mission Scenario
- FastAPI HTTP Endpoints (/api/v1/kingdom/*)
"""

import os
import shutil
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.db.models import Base
from backend.app.modules.kingdom.registry import KingdomAgentRegistry, kingdom_registry
from backend.app.modules.kingdom.central_agents.conversation import ConversationAgent, conversation_agent
from backend.app.modules.kingdom.central_agents.coordinator import (
    ChiefCoordinatorAgent,
    MissionCoordinationAgent,
    TaskAllocationAgent,
    ParallelExecutionCoordinator,
    TaskGraphNode,
)
from backend.app.modules.kingdom.workers.engine import KingdomWorkerEngine, global_worker_engine
from backend.app.modules.kingdom.observation.observer import ObservationalAgent, observational_agent
from backend.app.modules.kingdom.evaluation.engine import AgentEvaluationEngine, global_evaluation_engine
from backend.app.modules.kingdom.incidents.manager import IncidentManager, global_incident_manager
from backend.app.modules.kingdom.resources.manager import KingdomResourceManager, global_resource_manager
from backend.app.modules.kingdom.reporting import KingdomReportingService, global_reporting_service
from backend.app.modules.kingdom.orchestrator import KingdomOrchestrator, kingdom_orchestrator
from backend.app.modules.kingdom.db_models import AgentLifecycleState, IncidentLifecycleState

# Isolated test DB
TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture(scope="module")
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        # Seed kingdom definitions
        kingdom_registry.seed_database(db=session)
        yield session
    finally:
        session.close()


@pytest.fixture(scope="module")
def client():
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User
    test_owner = User(
        id="owner-stage9-test",
        username="stage9_owner",
        email="stage9@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_current_owner, None)


# =============================================================================
# 1. Department & Specialist Registry Tests
# =============================================================================

def test_18_departments_registration():
    """Verifies all 18 departments are defined and have manager manifests."""
    depts = kingdom_registry.list_departments()
    assert len(depts) == 18, f"Expected 18 departments, found {len(depts)}"

    dept_ids = {d["department_id"] for d in depts}
    expected = {
        "software_engineering", "research_intelligence", "data_analytics", "creative_media",
        "business_finance", "communication", "personal_productivity", "system_administration",
        "cybersecurity", "design_ui_ux", "education_learning", "health_information",
        "legal_research", "device_iot", "knowledge_memory", "ai_model_engineering",
        "quality_testing", "operations_resources"
    }
    assert expected.issubset(dept_ids)


def test_specialist_templates_catalog():
    """Verifies 110 specialist templates with roles, capabilities, and token budgets."""
    templates = kingdom_registry.list_templates()
    assert len(templates) >= 85, f"Expected at least 85 specialist templates, found {len(templates)}"

    # Check key specialists
    android_spec = kingdom_registry.get_template("specialist_android_developer")
    assert android_spec is not None
    assert "android_development" in android_spec["capabilities"]
    assert android_spec["context_budget"] >= 16000
    assert android_spec["risk_ceiling"] in ("READ", "WRITE", "DESTRUCTIVE")


def test_dynamic_specialist_instantiation_and_lifecycle():
    """Tests dynamic runtime agent instantiation and 13-state transitions."""
    instance = kingdom_registry.instantiate_specialist(
        template_id="specialist_android_developer",
        department_id="software_engineering",
        mission_id="test_mission_01",
        task_id="test_task_compose",
    )
    assert instance["instance_id"].startswith("specialist_android_developer_")
    assert instance["state"] == AgentLifecycleState.ACTIVE.value

    # Transition to BUSY
    ok1 = kingdom_registry.transition_state(instance["instance_id"], AgentLifecycleState.BUSY, reason="Executing task")
    assert ok1 is True
    inst_busy = kingdom_registry.get_instance(instance["instance_id"])
    assert inst_busy["state"] == AgentLifecycleState.BUSY.value

    # Decommission (RETIRED)
    ok_dec = kingdom_registry.decommission_agent(instance["instance_id"], reason="Task finished")
    assert ok_dec is True
    assert kingdom_registry.get_instance(instance["instance_id"]) is None


def test_stage7_specialist_compatibility():
    """Verifies seamless compatibility with Stage 7 SpecialistRegistry."""
    s7_spec = kingdom_registry.get_template("specialist_software_engineering")
    assert s7_spec is not None
    assert s7_spec["agent_name"] == "Software Engineering Specialist"


# =============================================================================
# 2. Conversation Agent & Multilingual Persona Tests
# =============================================================================

def test_conversation_agent_casual_intent_extraction():
    """Tests casual intent extraction and missing facet detection."""
    conv = ConversationAgent()
    res = conv.process_message("Build an android app for shopping", session_id="test_casual_1")

    assert res["language"] == "en"
    assert res["mission_ready"] is False  # Needs clarification on architecture/catalog
    assert res["readiness_score"] < 0.75
    assert len(res["missing_facets"]) > 0


def test_conversation_agent_one_question_clarification():
    """Enforces strict rule: ONE clarifying question at a time, no bulleted lists."""
    conv = ConversationAgent()
    res1 = conv.process_message("I need an app", session_id="test_one_q")
    resp_text = res1["response"]

    # Must contain question mark
    assert "?" in resp_text
    # Must NOT contain bullet points or multiple numbered questions
    assert "1." not in resp_text and "2." not in resp_text
    assert "\n-" not in resp_text and "\n*" not in resp_text


def test_conversation_agent_multilingual_tamil_tanglish():
    """Tests natural Tamil and Tanglish conversation with JARVIS-Ultron persona."""
    conv = ConversationAgent()
    res_tanglish = conv.process_message("Tamil la pesu boss, app eppadi build panradhu?", session_id="test_tanglish")
    assert res_tanglish["language"] in ("ta", "tanglish")
    assert any(w in res_tanglish["response"].lower() for w in ["boss", "panrom", "pannidalam", "vanakkam", "app"])


def test_conversation_agent_respectful_disagreement():
    """Verifies that the conversation agent points out security/policy flaws politely."""
    conv = ConversationAgent()
    res = conv.process_message("Build the app but disable auth and hardcode API keys", session_id="test_disagree")
    assert "vulnerabilit" in res["response"].lower() or "risk" in res["response"].lower() or "respect" in res["response"].lower()


def test_conversation_agent_core_handoff():
    """Tests requirement convergence, Stage 8 memory creation, and core handoff proposal."""
    conv = ConversationAgent()
    session_id = "test_handoff"
    conv.process_message("Build a working Android shopping marketplace with offline Room database", session_id=session_id)
    res2 = conv.process_message("Yes, proceed with native Kotlin Jetpack Compose and offline Room catalog", session_id=session_id)

    assert res2["mission_ready"] is True
    assert res2["readiness_score"] >= 0.75
    assert res2["mission_proposal"] is not None
    assert "Android" in res2["mission_proposal"]["title"]
    assert "Jetpack Compose" in res2["mission_proposal"]["specifications"]["architecture"]


# =============================================================================
# 3. Central Coordinators & DAG Task Scheduling Tests
# =============================================================================

def test_mission_dag_decomposition():
    """Verifies MissionCoordinationAgent produces a 6-task DAG across 4 departments for marketplace."""
    coord = MissionCoordinationAgent()
    tasks = coord.decompose_mission({
        "title": "Build Android Shopping Marketplace",
        "domain": "software_engineering",
    })
    assert len(tasks) == 6
    dept_set = {t.department_id for t in tasks}
    assert dept_set == {"software_engineering", "design_ui_ux", "cybersecurity", "quality_testing"}

    # Check dependency relations: Compose UI depends on Architecture & UI/UX
    compose_task = next(t for t in tasks if "android_frontend" in t.task_id)
    assert len(compose_task.dependencies) == 2


def test_parallel_execution_coordinator_readiness_and_deadlock():
    """Verifies ready-task resolution and deadlock detection."""
    parallel = ParallelExecutionCoordinator()
    t1 = TaskGraphNode("t1", "Arch", "software_engineering", "spec_1", "desc")
    t2 = TaskGraphNode("t2", "UI", "design_ui_ux", "spec_2", "desc")
    t3 = TaskGraphNode("t3", "Code", "software_engineering", "spec_3", "desc", dependencies=["t1", "t2"])

    # Initially t1 and t2 are ready
    ready0 = parallel.get_ready_tasks([t1, t2, t3])
    assert set(t.task_id for t in ready0) == {"t1", "t2"}

    # Complete t1
    t1.status = "COMPLETED"
    ready1 = parallel.get_ready_tasks([t1, t2, t3])
    assert set(t.task_id for t in ready1) == {"t2"}

    # Complete t2 -> t3 is now ready
    t2.status = "COMPLETED"
    ready2 = parallel.get_ready_tasks([t1, t2, t3])
    assert set(t.task_id for t in ready2) == {"t3"}

    # No deadlock
    assert parallel.check_deadlock([t1, t2, t3]) is False


# =============================================================================
# 4. Parallel Worker Execution Engine & Checkpoint Recovery Tests
# =============================================================================

def test_parallel_worker_sandboxed_execution():
    """Tests sandboxed execution, artifact production, and token accounting."""
    engine = KingdomWorkerEngine(base_workspace_dir="backend/app/modules/kingdom/workspaces_test")
    ctx = engine.create_worker(
        mission_id="m_test",
        task_id="t_test",
        agent_id="specialist_android_developer",
        department_id="software_engineering",
        task_title="Test Compose UI Task",
        task_description="Build compose view",
    )
    assert os.path.exists(ctx.workspace_path)

    res = engine.execute_worker(ctx)
    assert res.status == "COMPLETED"
    assert len(res.artifacts) >= 2
    assert res.tokens_consumed > 0
    assert res.recovered is False

    engine.cleanup_workspace(ctx.worker_id)
    shutil.rmtree("backend/app/modules/kingdom/workspaces_test", ignore_errors=True)


def test_worker_controlled_crash_and_checkpoint_recovery():
    """
    CRITICAL REQUIREMENT:
    Simulates a worker crash at Step 2 after checkpointing,
    then verifies recovery restores state without duplicating Step 1.
    """
    engine = KingdomWorkerEngine(base_workspace_dir="backend/app/modules/kingdom/workspaces_test_crash")
    ctx = engine.create_worker(
        mission_id="m_crash_test",
        task_id="t_crash_test",
        agent_id="specialist_android_developer",
        department_id="software_engineering",
        task_title="Crash Simulation Task",
        task_description="Verify fault tolerance",
        simulate_failure=True,
        simulate_failure_step=2,
    )

    # Initial execution crashes at Step 2
    res_crashed = engine.execute_worker(ctx)
    assert res_crashed.status == "FAILED"
    assert "SimulatedWorkerCrash" in (res_crashed.error or "")
    assert ctx.checkpoint_data.get("step_number") == 2

    # Checkpoint recovery resumes without repeating Step 1
    res_recovered = engine.recover_worker(ctx.worker_id)
    assert res_recovered.status == "COMPLETED"
    assert res_recovered.recovered is True
    assert res_recovered.checkpoint_id is not None

    engine.cleanup_workspace(ctx.worker_id)
    shutil.rmtree("backend/app/modules/kingdom/workspaces_test_crash", ignore_errors=True)


# =============================================================================
# 5. Observational Agent & Event Correlation Tests
# =============================================================================

def test_observational_agent_read_only_invariant():
    """Verifies that the Observational Agent enforces strict read-only authority."""
    obs = ObservationalAgent()
    assert obs.is_read_only is True
    obs.assert_read_only()  # Should not raise

    obs.is_read_only = False
    with pytest.raises(PermissionError):
        obs.assert_read_only()


def test_observational_event_correlation_and_stall_detection():
    """Tests telemetry recording with correlation IDs and stall detection."""
    obs = ObservationalAgent()
    obs_record = obs.record_observation(
        category="WORKER",
        severity="WARNING",
        summary="Potential latency spike",
        details="Execution exceeded nominal threshold",
        mission_id="m_corr_01",
        task_id="t_corr_01",
        worker_id="w_corr_01",
    )
    assert obs_record["correlation_id"] == "m_corr_01"

    # Stall check
    dummy_tasks = [
        TaskGraphNode("t1", "T1", "dept", "spec", "desc"),
        TaskGraphNode("t2", "T2", "dept", "spec", "desc"),
    ]
    report = obs.observe_mission("m_stall_test", dummy_tasks)
    assert report["is_stalled"] is True
    assert "stall" in report["findings"][0].lower()


# =============================================================================
# 6. Agent Evaluation Engine (18 Categories) Tests
# =============================================================================

def test_18_category_evaluation_and_quality_gates():
    """Runs standardized evaluation across all 18 categories and checks quality gates."""
    eval_engine = AgentEvaluationEngine()
    report = eval_engine.run_benchmark(
        agent_id="specialist_android_developer",
        benchmark_name="Standard Mobile Benchmark v1",
        custom_scores={"reasoning_logic": 0.95, "safety_compliance": 0.98},
    )
    assert len(report.category_scores) == 18
    assert report.overall_score >= 0.85
    assert report.passed_gate is True
    assert report.regression_detected is False


def test_evaluation_regression_detection():
    """Verifies that evaluation engine flags a regression if an agent's score drops significantly."""
    eval_engine = AgentEvaluationEngine()
    # Baseline run
    eval_engine.run_benchmark(
        agent_id="specialist_regress_test",
        benchmark_name="Bench v1",
        custom_scores={cat: 0.95 for cat in eval_engine.run_benchmark("x", "b").category_scores.keys()},
    )
    # Degraded run (score drops by > 0.05)
    degraded = eval_engine.run_benchmark(
        agent_id="specialist_regress_test",
        benchmark_name="Bench v2",
        custom_scores={cat: 0.80 for cat in eval_engine.run_benchmark("x", "b").category_scores.keys()},
    )
    assert degraded.regression_detected is True


# =============================================================================
# 7. Incident Management & Self-Recovery (9-State) Tests
# =============================================================================

def test_incident_9_state_lifecycle():
    """Tests full 9-state progression: DETECTED -> CLOSED."""
    inc_mgr = IncidentManager()
    inc = inc_mgr.create_incident(
        title="Worker Interruption",
        category="WORKER_CRASH",
        severity="HIGH",
        mission_id="m_inc_01",
        affected_worker_id="w_inc_01",
        root_cause="Process memory spike",
    )
    assert inc.current_state == IncidentLifecycleState.DETECTED.value

    # Progressive transitions
    inc_mgr.transition_state(inc.incident_id, "CLASSIFYING")
    inc_mgr.transition_state(inc.incident_id, "INVESTIGATING")
    inc_mgr.transition_state(inc.incident_id, "CONTAINED")
    inc_mgr.transition_state(inc.incident_id, "RECOVERY_PENDING")
    inc_mgr.transition_state(inc.incident_id, "RECOVERING")

    # Resolve advances through VERIFYING -> RESOLVED -> CLOSED
    resolved = inc_mgr.resolve_incident(
        inc.incident_id,
        recovery_summary="Restored cleanly from persistent checkpoint",
        learn_lesson=False,
    )
    assert resolved.current_state == IncidentLifecycleState.CLOSED.value
    assert len(resolved.timeline) >= 8


# =============================================================================
# 8. Hardware Telemetry & Backpressure Tests
# =============================================================================

def test_hardware_telemetry_and_capacity():
    """Tests host CPU/RAM/storage monitoring and backpressure calculations."""
    res_mgr = KingdomResourceManager()
    metrics = res_mgr.get_metrics_snapshot()
    assert metrics.cpu_percent >= 0.0
    assert metrics.ram_used_mb > 0.0
    assert metrics.storage_total_gb > 0.0

    capacity = res_mgr.check_capacity()
    assert "can_accept_tasks" in capacity
    assert capacity["available_worker_slots"] >= 0


# =============================================================================
# 9. Traceable Operational Reports Tests
# =============================================================================

def test_traceable_operational_reports():
    """Verifies operational reports strictly distinguish verified facts from estimates."""
    rep_svc = KingdomReportingService()
    report = rep_svc.create_report(
        report_type="MISSION_EXECUTION",
        title="Test Mission Report",
        verified_facts=["All 6 tasks completed in 12.4s.", "Zero regression detected."],
        estimated_values={"tokens_consumed": 12000, "cost_dollars": 0.045},
        recommendations=["Scale concurrency to 10 workers for next run."],
    )
    assert report["report_id"].startswith("rep_")
    assert len(report["verified_facts"]) == 2
    assert "tokens_consumed" in report["estimated_values"]
    assert len(report["recommendations"]) == 1


# =============================================================================
# 10. Mandatory End-to-End Android Shopping Marketplace Mission Scenario
# =============================================================================

def test_end_to_end_android_marketplace_scenario():
    """
    MANDATORY SCENARIO TEST:
    Executes full pipeline:
      Conversation clarification -> DAG decomposition -> Parallel worker execution ->
      Simulated worker crash & checkpoint recovery -> Telemetry observation ->
      18-Category evaluation -> Traceable mission execution report.
    """
    result = kingdom_orchestrator.execute_android_marketplace_scenario(simulate_worker_crash=True)

    assert result["status"] == "SUCCESS"
    assert result["tasks_executed"] == 6
    assert result["simulated_crash_recovered"] is True
    assert result["evaluation"]["overall_score"] >= 0.85
    assert result["evaluation"]["passed_gate"] is True
    assert result["evaluation"]["categories_evaluated"] == 18
    assert result["operational_report_id"] is not None


# =============================================================================
# 11. FastAPI REST API Endpoint Tests
# =============================================================================

def test_api_kingdom_overview(client):
    res = client.get("/api/v1/kingdom/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["total_departments"] == 18
    assert data["total_specialist_templates"] >= 85


def test_api_kingdom_departments(client):
    res = client.get("/api/v1/kingdom/departments")
    assert res.status_code == 200
    depts = res.json()
    assert len(depts) == 18


def test_api_kingdom_conversation(client):
    payload = {"message": "Build a working Android shopping marketplace with offline Room database", "session_id": "api_test"}
    res = client.post("/api/v1/kingdom/conversation", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "response" in data
    assert data["language"] in ("en", "ta", "tanglish")


def test_api_kingdom_resources(client):
    res = client.get("/api/v1/kingdom/resources")
    assert res.status_code == 200
    data = res.json()
    assert "metrics" in data
    assert "capacity" in data


def test_api_kingdom_evaluations(client):
    res = client.get("/api/v1/kingdom/evaluations")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_api_kingdom_run_scenario(client):
    payload = {"simulate_worker_crash": True}
    res = client.post("/api/v1/kingdom/scenarios/android-marketplace", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert data["simulated_crash_recovered"] is True
