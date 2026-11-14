"""
ULTRON Stage 12: Skill Evolution Engine Automated Test Suite

Verifies:
1. Persistence DB Models & Schema Integrity (Runs, Candidates, Benchmarks, Regressions)
2. Intelligence Gap Detection & Root-Cause Categorization
3. Autonomous Skill Generation (4 types: KNOWLEDGE, INSTRUCTION, WORKFLOW, EXECUTABLE)
4. Existing Skill Refinement Engine & Controlled Iteration Budgeting
5. Automated Test Generation (8 independent categories)
6. Autonomous Development Sandbox (AST safety, timeout, secret scrubbing, test runner)
7. Advanced 12-Dimensional Benchmark Engine (Head-to-head comparison & recommendations)
8. Guardian Section 20 Security Gating & Human Owner Authorization (Self-approval prohibition)
9. Continuous Production Monitoring & Regression Detection
10. Immutable Versioning & Deterministic Rollback
11. Stage 12 REST API Endpoints & Error Handling
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.app.db.models  # Ensure all SQLAlchemy models are registered
from backend.app.db.session import Base, get_db
from backend.app.main import app
from backend.app.modules.skill_kingdom.benchmark import global_benchmark_engine
from backend.app.modules.skill_kingdom.db_models import (
    SkillCandidateTrustState,
    SkillEvolutionRunStatus,
    SkillPackageType,
    SkillRiskLevel,
    UltronSkillBenchmarkRecord,
    UltronSkillCandidateRecord,
    UltronSkillEvolutionRunRecord,
    UltronSkillRecord,
    UltronSkillRegressionRecord,
    UltronSkillVersionRecord,
)
from backend.app.modules.skill_kingdom.evolution import global_evolution_engine
from backend.app.modules.skill_kingdom.generation import global_skill_generation_engine
from backend.app.modules.skill_kingdom.orchestrator import global_skill_kingdom_orchestrator
from backend.app.modules.skill_kingdom.refinement import global_refinement_engine
from backend.app.modules.skill_kingdom.regression_monitor import global_regression_monitor
from backend.app.modules.skill_kingdom.sandbox import global_sandbox_runner
from backend.app.modules.skill_kingdom.test_generation import global_test_generator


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
        id="owner-stage12-test",
        username="stage12_owner",
        email="stage12@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


# ─── 1. DB Models & Schema Tests ──────────────────────────────────────────────

class TestSkillEvolutionDBModels:
    def test_evolution_run_record(self, test_db):
        run = UltronSkillEvolutionRunRecord(
            skill_name="skill_quantum_opt",
            target_domain="AI & Model Engineering",
            department_id="dept_ai_models",
            evolution_type="NEW_GENERATION",
            base_version="0.0.0",
            current_iteration=1,
            max_iterations=5,
            status=SkillEvolutionRunStatus.INITIATED.value,
            token_budget=30000,
        )
        test_db.add(run)
        test_db.commit()
        test_db.refresh(run)

        d = run.to_dict()
        assert d["skill_name"] == "skill_quantum_opt"
        assert d["evolution_type"] == "NEW_GENERATION"
        assert d["status"] == "INITIATED"
        assert d["token_budget"] == 30000

    def test_candidate_record(self, test_db):
        cand = UltronSkillCandidateRecord(
            skill_name="skill_quantum_opt",
            candidate_version="0.1.0-draft",
            package_type=SkillPackageType.INSTRUCTION.value,
            manifest_json={"skill_name": "skill_quantum_opt", "version": "0.1.0-draft"},
            instructions="Sample instructions",
            trust_state=SkillCandidateTrustState.DRAFT.value,
            is_trusted=False,
        )
        test_db.add(cand)
        test_db.commit()
        test_db.refresh(cand)

        d = cand.to_dict()
        assert d["is_trusted"] is False
        assert d["candidate_version"] == "0.1.0-draft"
        assert d["trust_state"] == "DRAFT"

    def test_benchmark_record(self, test_db):
        bench = UltronSkillBenchmarkRecord(
            candidate_id="cand_123",
            skill_name="skill_quantum_opt",
            baseline_version="1.0.0",
            candidate_version="1.1.0-draft",
            baseline_score=0.82,
            candidate_score=0.91,
            delta_score=0.09,
            improvement_pct=10.98,
            recommendation="PROMOTE",
        )
        test_db.add(bench)
        test_db.commit()
        test_db.refresh(bench)

        d = bench.to_dict()
        assert d["delta_score"] == 0.09
        assert d["recommendation"] == "PROMOTE"

    def test_regression_record(self, test_db):
        reg = UltronSkillRegressionRecord(
            skill_name="skill_quantum_opt",
            active_version="1.1.0",
            recommended_rollback_version="1.0.0",
            severity="HIGH",
            failure_rate=0.22,
            baseline_failure_rate=0.04,
            evidence_summary="Spike in execution failures detected.",
            status="DETECTED",
        )
        test_db.add(reg)
        test_db.commit()
        test_db.refresh(reg)

        d = reg.to_dict()
        assert d["severity"] == "HIGH"
        assert d["recommended_rollback_version"] == "1.0.0"


# ─── 2. Intelligence Gap Detection Tests ──────────────────────────────────────

class TestIntelligenceGapDetection:
    def test_gap_detection_with_root_cause(self, test_db):
        gap = global_evolution_engine.detect_gap(
            domain="Cybersecurity",
            department_id="dept_cybersecurity",
            missing_capability="kernel_fuzzing",
            failure_pattern="Kernel crash dump unanalyzed",
            failure_type="MISSING_KNOWLEDGE",
            severity_impact=0.9,
            db=test_db,
        )
        assert gap["gap_id"].startswith("gap_cybersecurity")
        assert gap["failure_type"] == "MISSING_KNOWLEDGE"
        assert gap["status"] == "DETECTED"
        assert gap["proposed_manifest"]["is_trusted"] is False

    def test_duplicate_gap_prevention(self, test_db):
        gap1 = global_evolution_engine.detect_gap(
            domain="Data & Analytics",
            department_id="dept_data_analytics",
            missing_capability="parquet_partition_pruning",
            db=test_db,
        )
        gap2 = global_evolution_engine.detect_gap(
            domain="Data & Analytics",
            department_id="dept_data_analytics",
            missing_capability="parquet_partition_pruning",
            db=test_db,
        )
        assert gap1["gap_id"] == gap2["gap_id"]


# ─── 3. Autonomous Skill Generation Tests ─────────────────────────────────────

class TestAutonomousSkillGeneration:
    def test_generate_all_four_package_types(self):
        types = [
            SkillPackageType.KNOWLEDGE.value,
            SkillPackageType.INSTRUCTION.value,
            SkillPackageType.WORKFLOW.value,
            SkillPackageType.EXECUTABLE.value,
        ]
        for p_type in types:
            cand = global_skill_generation_engine.generate_candidate(
                domain="Software Engineering",
                department_id="dept_software_engineering",
                missing_capability=f"auto_{p_type.lower()}_test",
                package_type=p_type,
            )
            manifest = cand["manifest_json"]
            assert cand["is_trusted"] is False
            assert cand["candidate_version"] == "0.1.0-draft"
            assert cand["trust_state"] == "DRAFT"
            assert manifest["package_type"] == p_type
            assert len(manifest["content_hash"]) == 64
            if p_type == SkillPackageType.EXECUTABLE.value:
                assert manifest["execution_mode"] == "ISOLATED_SANDBOX"


# ─── 4. Existing Skill Refinement Tests ────────────────────────────────────────

class TestSkillRefinementEngine:
    def test_refinement_draft_versioning_and_optimization(self):
        prod_manifest = {
            "skill_name": "skill_python_async",
            "version": "1.0.0",
            "domain": "Software Engineering",
            "department_id": "dept_software_engineering",
            "context_cost": 2000,
            "instructions": "Original async instructions.",
            "risk_level": "READ",
        }
        cand = global_refinement_engine.refine_skill_manifest(
            production_manifest=prod_manifest,
            iteration=1,
            weaknesses=["Reduce context footprint", "Add timeout handling"],
        )
        assert cand["parent_version"] == "1.0.0"
        assert cand["candidate_version"] == "1.0.1-draft.1"
        assert cand["is_trusted"] is False
        assert cand["manifest_json"]["context_cost"] < 2000  # Optimized cost
        assert "Refinement v1.0.1-draft.1 Improvements" in cand["instructions"]


# ─── 5. Automated Test Generation Tests ───────────────────────────────────────

class TestAutomatedTestGeneration:
    def test_generates_comprehensive_test_battery(self):
        manifest = {
            "skill_name": "skill_sample_test",
            "package_type": "INSTRUCTION",
            "token_budget": 4000,
            "context_cost": 1500,
        }
        tests = global_test_generator.generate_tests_for_skill(manifest)
        assert len(tests) >= 8

        categories = {t["category"] for t in tests}
        assert "FUNCTIONAL" in categories
        assert "INPUT_VALIDATION" in categories
        assert "OUTPUT_VALIDATION" in categories
        assert "EDGE_CASE" in categories
        assert "NEGATIVE" in categories
        assert "SECURITY" in categories
        assert "PERFORMANCE" in categories


# ─── 6. Autonomous Sandbox Runner Tests ───────────────────────────────────────

class TestAutonomousSandboxRunner:
    def test_sandbox_detects_forbidden_ast_nodes(self):
        bad_code = "import subprocess\nsubprocess.Popen(['rm', '-rf', '/'])"
        safe, violations = global_sandbox_runner.analyze_ast_safety(bad_code)
        assert safe is False
        assert any("subprocess" in v for v in violations)

    def test_sandbox_detects_forbidden_env_vars(self):
        bad_code = "api_key = OPENAI_API_KEY\nprint(GUARDIAN_POLICY)"
        safe, violations = global_sandbox_runner.analyze_ast_safety(bad_code)
        assert safe is False
        assert any("OPENAI_API_KEY" in v for v in violations)

    def test_sandbox_clean_code_passes(self):
        clean_code = "def process(data):\n    return {'status': 'SUCCESS', 'data': data}"
        safe, violations = global_sandbox_runner.analyze_ast_safety(clean_code)
        assert safe is True
        assert len(violations) == 0

    def test_sandbox_runs_test_battery(self):
        manifest = {
            "skill_name": "skill_clean_sample",
            "instructions": "def transform(x): return x",
            "context_cost": 1200,
            "token_budget": 4000,
            "is_trusted": False,
        }
        tests = global_test_generator.generate_tests_for_skill(manifest)
        res = global_sandbox_runner.run_tests_in_sandbox(manifest, tests)
        assert res["sandbox_passed"] is True
        assert res["pass_rate"] >= 0.85
        assert res["security_clean"] is True


# ─── 7. Head-to-Head Comparative Benchmark Tests ──────────────────────────────

class TestSkillBenchmarkEngine:
    def test_benchmark_recommends_promote_on_improvement(self):
        cand_manifest = {
            "skill_name": "skill_bench_opt",
            "version": "1.1.0-draft",
            "description": "High performance optimization",
            "domain": "AI & Model Engineering",
            "instructions": "A" * 50,
            "context_cost": 1000,
            "token_budget": 3000,
            "is_trusted": False,
        }
        base_manifest = {
            "skill_name": "skill_bench_opt",
            "version": "1.0.0",
            "description": "Baseline optimization",
            "domain": "AI & Model Engineering",
            "instructions": "A" * 25,
            "context_cost": 2500,
            "token_budget": 3000,
            "is_trusted": True,
        }
        sandbox_res = {"pass_rate": 0.95, "security_clean": True}
        res = global_benchmark_engine.compare_candidate_with_baseline(
            cand_manifest, base_manifest, sandbox_results=sandbox_res
        )
        assert res["recommendation"] == "PROMOTE"
        assert res["delta_score"] >= 0.0
        assert res["security_clean"] is True

    def test_benchmark_recommends_reject_on_security_violation(self):
        cand_manifest = {"skill_name": "skill_insecure", "version": "0.1.0-draft"}
        sandbox_res = {"pass_rate": 0.95, "security_clean": False}
        res = global_benchmark_engine.compare_candidate_with_baseline(
            cand_manifest, None, sandbox_results=sandbox_res
        )
        assert res["recommendation"] == "REJECT"


# ─── 8. Guardian Section 20 Gating & Promotion Tests ─────────────────────────

class TestGuardianGatingAndPromotion:
    def test_self_approval_prohibited(self, test_db):
        cand = global_evolution_engine.generate_candidate_package(
            domain="System Administration",
            department_id="dept_sysadmin",
            missing_capability="systemd_cgroup_tuning",
            db=test_db,
        )
        c_id = cand["candidate_id"]

        with pytest.raises(PermissionError) as exc_info:
            global_evolution_engine.promote_candidate_to_production(
                candidate_id=c_id,
                approver="ULTRON_AUTONOMOUS_EVOLUTION",  # Self-approval attempt
                db=test_db,
            )
        assert "Self-approval prohibited" in str(exc_info.value)

    def test_security_review_and_owner_promotion(self, test_db):
        cand = global_evolution_engine.generate_candidate_package(
            domain="System Administration",
            department_id="dept_sysadmin",
            missing_capability="dns_cache_flushing",
            db=test_db,
        )
        c_id = cand["candidate_id"]

        # Run sandbox
        sandbox_res = global_evolution_engine.validate_candidate_in_sandbox(c_id, db=test_db)
        assert sandbox_res["sandbox_passed"] is True

        # Conduct security review
        sec_res = global_evolution_engine.conduct_security_review(c_id, db=test_db)
        assert sec_res["security_status"] == "PASSED"
        assert sec_res["trust_state"] == "APPROVAL_PENDING"

        # Owner promotion
        promo = global_evolution_engine.promote_candidate_to_production(
            candidate_id=c_id,
            approver="HUMAN_OWNER",
            db=test_db,
        )
        assert promo["status"] == "PUBLISHED"
        assert promo["version"] == "1.0.0"
        assert promo["skill"]["is_trusted"] is True


# ─── 9. Production Monitoring & Rollback Tests ───────────────────────────────

class TestMonitoringAndRollback:
    def test_regression_detection_triggers_on_failure_spike(self):
        history = [
            {"status": "SUCCESS", "duration_ms": 1200, "tokens_consumed": 1500},
            {"status": "FAILED", "duration_ms": 1400, "tokens_consumed": 1500},
            {"status": "FAILED", "duration_ms": 1300, "tokens_consumed": 1500},
            {"status": "FAILED", "duration_ms": 1500, "tokens_consumed": 1500},
            {"status": "SUCCESS", "duration_ms": 1100, "tokens_consumed": 1500},
        ]  # 60% failure rate
        reg = global_regression_monitor.analyze_live_performance(
            skill_name="skill_flaky",
            active_version="1.2.0",
            stable_fallback_version="1.1.0",
            activations_history=history,
        )
        assert reg is not None
        assert reg["severity"] == "CRITICAL"
        assert reg["recommended_rollback_version"] == "1.1.0"

    def test_deterministic_rollback(self, test_db):
        res = global_evolution_engine.rollback_skill_version(
            skill_name="skill_dns_flushing",
            current_version="1.2.0",
            target_version="1.1.0",
            version_records=[
                {"version": "1.1.0", "manifest_json": {"skill_name": "skill_dns_flushing", "version": "1.1.0"}},
            ],
            db=test_db,
        )
        assert res["success"] is True
        assert res["restored_version"] == "1.1.0"


# ─── 10. REST API Endpoints Tests ─────────────────────────────────────────────

class TestSkillEvolutionAPI:
    def test_get_evolution_overview(self, api_client):
        resp = api_client.get("/api/v1/skill-kingdom/evolution/overview")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "OPERATIONAL"
        assert "sandbox_safety" in data

    def test_start_and_cancel_evolution_run(self, api_client):
        resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/runs",
            json={
                "skill_name": "skill_api_evolution_test",
                "target_domain": "System Administration",
                "department_id": "dept_sysadmin",
                "max_iterations": 3,
                "token_budget": 20000,
            },
        )
        assert resp.status_code == 201
        run_data = resp.json()
        run_id = run_data["run_id"]
        assert run_data["status"] == "INITIATED"

        # Cancel run
        c_resp = api_client.post(
            f"/api/v1/skill-kingdom/evolution/runs/{run_id}/cancel",
            json={"reason": "Test abort"},
        )
        assert c_resp.status_code == 200
        assert c_resp.json()["status"] == "CANCELLED"

    def test_generate_candidate_api(self, api_client):
        resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/generate-candidate",
            json={
                "domain": "AI & Model Engineering",
                "department_id": "dept_ai_models",
                "missing_capability": "lora_weight_fusion",
                "package_type": "INSTRUCTION",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["is_trusted"] is False
        assert data["candidate_version"] == "0.1.0-draft"
        assert len(data["generated_tests"]) >= 8

    def test_sandbox_and_benchmark_api(self, api_client):
        # 1. Generate candidate
        gen_resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/generate-candidate",
            json={
                "domain": "Software Engineering",
                "department_id": "dept_software_engineering",
                "missing_capability": "rust_memory_safety",
                "package_type": "INSTRUCTION",
            },
        )
        cand_id = gen_resp.json()["candidate_id"]

        # 2. Run sandbox
        sand_resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/sandbox-run",
            json={"candidate_id": cand_id},
        )
        assert sand_resp.status_code == 200
        assert sand_resp.json()["sandbox_passed"] is True

        # 3. Benchmark
        bench_resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/benchmark-comparison",
            json={"candidate_id": cand_id},
        )
        assert bench_resp.status_code == 200
        assert "recommendation" in bench_resp.json()

    def test_rollback_api(self, api_client):
        resp = api_client.post(
            "/api/v1/skill-kingdom/evolution/rollback",
            json={
                "skill_name": "skill_rust_memory_safety",
                "current_version": "1.0.1",
                "target_version": "1.0.0",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True
        assert resp.json()["restored_version"] == "1.0.0"
