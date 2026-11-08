"""
CREATOR OS — Monitoring, Reliability, and Disaster Recovery Test Suite (Stage 8)
Covers:
  - SystemMonitor: DB health, storage thresholds, stuck workflows, actionable alerts
  - CircuitBreaker: CLOSED, OPEN, HALF_OPEN transitions, fail-fast protection, recovery
  - DatabaseBackupManager: hot SQLite snapshots, SHA-256 checksum, PRAGMA integrity check, atomic restore
  - Monitoring API endpoints and X-Correlation-ID middleware
"""

import time
import uuid
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.core.backup import DatabaseBackupManager
from backend.app.core.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    CircuitBreakerRegistry,
    CircuitState,
)
from backend.app.db.models import Project, RenderJob, User, utc_now
from backend.app.main import app
from backend.app.modules.monitoring.system_monitor import SystemMonitor


@pytest.fixture
def monitoring_test_setup(db_session, tmp_path):
    owner = User(
        username=f"mon_owner_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="OWNER",
    )
    db_session.add(owner)
    db_session.commit()

    proj = Project(
        name="Monitoring Reliability Project",
        owner_id=owner.id,
        project_type="ORIGINAL_CREATION",
        status="ACTIVE",
    )
    db_session.add(proj)
    db_session.commit()

    backup_dir = tmp_path / "test_backups"
    backup_mgr = DatabaseBackupManager(backup_dir=backup_dir)

    return {"owner": owner, "project": proj, "backup_mgr": backup_mgr, "backup_dir": backup_dir}


def test_system_monitor_database_and_storage(db_session):
    """Verifies SystemMonitor checks database and host storage capacity."""
    monitor = SystemMonitor(db=db_session)

    db_health = monitor.check_database_health()
    assert db_health.name == "database"
    assert db_health.status == "HEALTHY"

    storage_health = monitor.check_storage_health()
    assert storage_health.name == "media_storage"
    assert storage_health.status in ("HEALTHY", "DEGRADED", "DOWN")
    assert "usage_percent" in storage_health.details


def test_system_monitor_stuck_workflow_detection(db_session, monitoring_test_setup):
    """Verifies detection of long-running (>60m) stuck background workflows."""
    proj = monitoring_test_setup["project"]
    monitor = SystemMonitor(db=db_session)

    from backend.app.db.models import PublishingJob

    # 1. Normal active job (< 5m)
    job_recent = PublishingJob(
        project_id=proj.id,
        approval_id=str(uuid.uuid4()),
        render_version_id=str(uuid.uuid4()),
        idempotency_key=str(uuid.uuid4()),
        platform="YOUTUBE_SHORTS",
        status="IN_PROGRESS",
        created_at=utc_now(),
    )
    db_session.add(job_recent)
    db_session.commit()

    stuck_initial = monitor.detect_stuck_workflows(db_session)
    assert len(stuck_initial) == 0

    # 2. Simulated stuck job (created 120m ago)
    import datetime
    job_stuck = PublishingJob(
        project_id=proj.id,
        approval_id=str(uuid.uuid4()),
        render_version_id=str(uuid.uuid4()),
        idempotency_key=str(uuid.uuid4()),
        platform="YOUTUBE_SHORTS",
        status="IN_PROGRESS",
        created_at=utc_now() - datetime.timedelta(minutes=120),
    )
    db_session.add(job_stuck)
    db_session.commit()

    stuck_detected = monitor.detect_stuck_workflows(db_session)
    assert len(stuck_detected) >= 1
    assert any(s["job_id"] == job_stuck.id for s in stuck_detected)
    assert stuck_detected[0]["job_type"] == "PUBLISHING"
    assert any(s["job_id"] == job_stuck.id for s in stuck_detected)


def test_system_monitor_alert_generation(db_session):
    """Tests alert aggregation with severity classification."""
    monitor = SystemMonitor(db=db_session)
    alerts = monitor.collect_active_alerts(db_session)

    assert isinstance(alerts, list)
    for a in alerts:
        assert a.severity in ("CRITICAL", "WARNING", "INFO")
        assert len(a.recommended_action) > 0


def test_circuit_breaker_full_lifecycle():
    """Tests CircuitBreaker state transitions: CLOSED -> OPEN -> HALF_OPEN -> CLOSED."""
    cb = CircuitBreaker(
        name="test_api_service",
        failure_threshold=3,
        recovery_timeout_seconds=0.1,  # Fast 100ms cooldown for test
        half_open_success_threshold=2,
    )

    assert cb.state == CircuitState.CLOSED
    assert cb.can_execute() is True

    # 1. Simulate 3 consecutive failures
    cb.record_failure()
    assert cb.state == CircuitState.CLOSED
    cb.record_failure()
    assert cb.state == CircuitState.CLOSED
    cb.record_failure()

    # Breaker should now be OPEN
    assert cb.state == CircuitState.OPEN
    assert cb.can_execute() is False

    # Calling execute() should fail fast
    def dummy_call():
        return "ok"

    with pytest.raises(CircuitBreakerOpenError) as exc_info:
        cb.execute(dummy_call)
    assert "test_api_service" in str(exc_info.value)

    # 2. Wait for recovery timeout
    time.sleep(0.15)
    assert cb.can_execute() is True
    assert cb.state == CircuitState.HALF_OPEN

    # 3. Simulate first successful probe
    cb.record_success()
    assert cb.state == CircuitState.HALF_OPEN  # Needs 2 successes

    # 4. Simulate second successful probe
    cb.record_success()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0


def test_circuit_breaker_registry():
    """Verifies registry management across multiple services."""
    CircuitBreakerRegistry.reset_all()

    yt_cb = CircuitBreakerRegistry.get_breaker("youtube_data_api")
    meta_cb = CircuitBreakerRegistry.get_breaker("meta_graph_api")

    assert yt_cb.name == "youtube_data_api"
    assert meta_cb.name == "meta_graph_api"

    statuses = CircuitBreakerRegistry.get_all_statuses()
    assert "youtube_data_api" in statuses
    assert "meta_graph_api" in statuses


def test_database_backup_and_restore_verification(db_session, monitoring_test_setup, tmp_path):
    """Tests creating hot SQLite snapshot, PRAGMA integrity verification, and restore."""
    backup_mgr = monitoring_test_setup["backup_mgr"]

    # 1. Create hot snapshot
    meta = backup_mgr.create_backup("test_stage8_snapshot.db")
    assert meta.verified is True
    assert meta.size_bytes > 0
    assert len(meta.sha256_checksum) == 64
    assert meta.tables_count >= 5

    # 2. Verify snapshot file on disk
    backup_path = Path(meta.backup_path)
    assert backup_path.exists()

    is_valid, details = backup_mgr.verify_backup_integrity(backup_path)
    assert is_valid is True
    assert details["integrity_check"] == "ok"
    assert "users" in details["tables"]

    # 3. Restore snapshot to scratch test path
    restore_target = tmp_path / "restored_test.db"
    success = backup_mgr.restore_database(backup_path, target_path=restore_target)
    assert success is True
    assert restore_target.exists()

    # Check restored file integrity
    valid_restored, _ = backup_mgr.verify_backup_integrity(restore_target)
    assert valid_restored is True


def test_correlation_id_middleware():
    """Tests X-Correlation-ID header injection into requests and responses."""
    client = TestClient(app)

    # 1. Without client header: server generates corr_
    resp1 = client.get("/")
    assert resp1.status_code == 200
    corr1 = resp1.headers.get("X-Correlation-ID")
    assert corr1 is not None
    assert corr1.startswith("corr_")

    # 2. With client header: server preserves header
    custom_corr = "client_trace_987654321"
    resp2 = client.get("/", headers={"X-Correlation-ID": custom_corr})
    assert resp2.status_code == 200
    assert resp2.headers.get("X-Correlation-ID") == custom_corr
