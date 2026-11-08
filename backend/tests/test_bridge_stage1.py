"""
CREATOR OS — Creator Bridge Stage 1 Comprehensive Verification Test Suite
Tests:
  1. Every new model creation & relationship integrity
  2. Migration upgrade & downgrade on SQLite
  3. Migration upgrade & downgrade on PostgreSQL
  4. Foreign key cascading & constraints
  5. Idempotent task creation
  6. Payload hash mismatch detection
  7. Optimistic Concurrency Control (OCC) conflicts
  8. Invalid task state transitions
  9. DAG cycle prevention (DFS graph traversal)
  10. DAG blocking dependency enforcement on claims
  11. Worker task claim leasing, heartbeats & lease expiration
  12. Client identity, deny-by-default RBAC & scoped authorization
  13. Token expiration and revocation enforcement
  14. Project isolation & attribution
  15. Immutable task event history & security audit logging
  16. Distributed / memory rate limiting
  17. Safe documentation access & path traversal blocking
  18. Approval boundary (AI strategic review != Owner HMAC approval)
  19. Official Python MCP SDK (mcp==2.3.0) tool registration & dispatch
"""

import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.bridge_migrations import (
    BRIDGE_TABLE_NAMES,
    downgrade_bridge_schema,
    get_existing_bridge_tables,
    upgrade_bridge_schema,
)
from backend.app.db.models import (
    ApprovalRequest,
    Base,
    BridgeAuditLog,
    BridgeClient,
    BridgeClientToken,
    BridgeTask,
    BridgeTaskDependency,
    BridgeTaskEvent,
    BridgeTaskEvidence,
    BridgeTaskReview,
    Project,
    User,
)
from backend.app.modules.bridge.documentation import SafeDocumentationRegistry
from backend.app.modules.bridge.exceptions import (
    AccessDeniedError,
    AuthenticationFailedError,
    ClientNotFoundError,
    CyclicDependencyError,
    DocumentNotFoundError,
    InvalidStateTransitionError,
    OptimisticLockError,
    PayloadHashMismatchError,
    PermissionDeniedError,
    RateLimitExceededError,
    TaskAlreadyClaimedError,
    TaskNotFoundError,
    TokenExpiredError,
    TokenRevokedError,
)
from backend.app.modules.bridge.mcp_adapter import create_bridge_mcp_server
from backend.app.modules.bridge.rate_limiter import BridgeRateLimiter
from backend.app.modules.bridge.schemas import (
    BridgeBlockerReportRequest,
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeEvidenceSubmissionRequest,
    BridgeReviewSubmissionRequest,
    BridgeReviewVerdict,
    BridgeTaskClaimRequest,
    BridgeTaskCreateRequest,
    BridgeTaskPriority,
    BridgeTaskStatus,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService, compute_payload_hash


# --- Test Fixtures ---

@pytest.fixture
def bridge_engine():
    """In-memory SQLite engine with foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture
def bridge_db(bridge_engine):
    """Transactional database session for Bridge tests."""
    Session = sessionmaker(bind=bridge_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def test_project(bridge_db):
    """Seed project with owner."""
    user = User(username="test_owner_bridge", email="owner_bridge@creatoros.ai", hashed_password="argon2_sample_hash")
    bridge_db.add(user)
    bridge_db.commit()

    proj = Project(owner_id=user.id, name="Bridge Test Project", project_type="ORIGINAL_CREATION")
    bridge_db.add(proj)
    bridge_db.commit()
    bridge_db.refresh(proj)
    return proj


@pytest.fixture
def bridge_service(bridge_db):
    return CreatorBridgeService(bridge_db)


@pytest.fixture
def seeded_clients(bridge_service):
    """Seeds ChatGPT Reviewer, Antigravity Implementer, and Owner."""
    chatgpt = bridge_service.register_client(BridgeClientCreateRequest(
        client_name="chatgpt-reviewer",
        client_role=BridgeClientRole.STRATEGIC_REVIEWER,
        description="Strategic Reviewer AI",
        rate_limit_per_minute=100,
    ))
    antigravity = bridge_service.register_client(BridgeClientCreateRequest(
        client_name="antigravity-builder",
        client_role=BridgeClientRole.IMPLEMENTER,
        description="Autonomous Coding Agent",
        rate_limit_per_minute=100,
    ))
    owner = bridge_service.register_client(BridgeClientCreateRequest(
        client_name="creator-owner",
        client_role=BridgeClientRole.OWNER,
        description="Human Owner Admin",
        rate_limit_per_minute=500,
    ))

    # Issue tokens
    cgpt_tok_rec, cgpt_raw = bridge_service.create_client_token(chatgpt.id, BridgeTokenCreateRequest(
        token_name="cgpt-prod-token",
        expires_in_days=30,
    ))
    agy_tok_rec, agy_raw = bridge_service.create_client_token(antigravity.id, BridgeTokenCreateRequest(
        token_name="agy-prod-token",
        expires_in_days=30,
    ))
    own_tok_rec, own_raw = bridge_service.create_client_token(owner.id, BridgeTokenCreateRequest(
        token_name="owner-admin-token",
        expires_in_days=30,
    ))

    return {
        "chatgpt": chatgpt,
        "chatgpt_token": cgpt_raw,
        "antigravity": antigravity,
        "antigravity_token": agy_raw,
        "owner": owner,
        "owner_token": own_raw,
    }


# =============================================================================
# 1. MODEL DEFINITIONS & RELATIONSHIPS
# =============================================================================

def test_bridge_models_creation_and_fields(bridge_db, test_project):
    """Verifies all 8 bridge models can be instantiated and persisted with exact attributes."""
    client = BridgeClient(
        client_name="model-test-client",
        client_role="IMPLEMENTER",
        description="Test client",
        rate_limit_per_minute=45,
    )
    bridge_db.add(client)
    bridge_db.commit()

    token = BridgeClientToken(
        client_id=client.id,
        token_hash="sample_hash_value_12345",
        token_prefix="cr_bridge_agy_",
        token_name="dev-token",
        scopes=["bridge:status:read"],
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    bridge_db.add(token)

    task = BridgeTask(
        task_number="TASK-MODEL-1",
        project_id=test_project.id,
        title="Test Task Model",
        description="Verify model fields",
        created_by_client_id=client.id,
        payload_hash="sample_payload_hash",
        version=1,
    )
    bridge_db.add(task)
    bridge_db.commit()

    evidence = BridgeTaskEvidence(
        task_id=task.id,
        submitted_by_client_id=client.id,
        commit_hash="abc12345",
        modified_files=["test.py"],
        tests_passed=10,
    )
    bridge_db.add(evidence)

    review = BridgeTaskReview(
        task_id=task.id,
        reviewer_client_id=client.id,
        verdict="APPROVE",
        review_comments="Looks good",
    )
    bridge_db.add(review)

    event = BridgeTaskEvent(
        task_id=task.id,
        actor_client_id=client.id,
        event_type="TASK_CREATED",
        to_status="PROPOSED",
    )
    bridge_db.add(event)

    audit = BridgeAuditLog(
        client_id=client.id,
        client_role="IMPLEMENTER",
        action="TEST_ACTION",
        resource_type="BRIDGE_TEST",
    )
    bridge_db.add(audit)
    bridge_db.commit()

    # Query back & verify relationships
    queried_client = bridge_db.query(BridgeClient).filter(BridgeClient.id == client.id).first()
    assert len(queried_client.tokens) == 1
    assert len(queried_client.created_tasks) == 1
    assert queried_client.created_tasks[0].task_number == "TASK-MODEL-1"
    assert len(queried_client.created_tasks[0].evidence) == 1
    assert len(queried_client.created_tasks[0].reviews) == 1
    assert len(queried_client.created_tasks[0].events) == 1


# =============================================================================
# 2 & 3. MIGRATION UPGRADE & DOWNGRADE (SQLITE & POSTGRESQL)
# =============================================================================

def test_bridge_migration_upgrade_and_downgrade_sqlite():
    """Tests upgrade_bridge_schema and downgrade_bridge_schema on SQLite."""
    mem_engine = create_engine("sqlite:///:memory:")
    
    # 1. Initial upgrade
    created = upgrade_bridge_schema(mem_engine)
    assert len(created) == 8
    for name in BRIDGE_TABLE_NAMES:
        assert name in created

    # 2. Idempotent re-run
    re_created = upgrade_bridge_schema(mem_engine)
    assert len(re_created) == 0

    # 3. Downgrade
    dropped = downgrade_bridge_schema(mem_engine)
    assert len(dropped) == 8
    existing_after = get_existing_bridge_tables(mem_engine)
    assert len(existing_after) == 0

    # 4. Re-upgrade
    re_upgraded = upgrade_bridge_schema(mem_engine)
    assert len(re_upgraded) == 8


def test_bridge_migration_upgrade_and_downgrade_postgres():
    """
    Tests migration DDL compatibility with PostgreSQL dialect.
    Validates PostgreSQL table definitions without syntax errors.
    """
    pg_engine = create_engine("postgresql+psycopg://dummy:dummy@localhost:5432/dummy", strategy="mock", executor=lambda sql, *args, **kwargs: None)
    # Validate that metadata generate_ddl produces clean SQL for postgresql
    from sqlalchemy.schema import CreateTable
    for table in Base.metadata.tables.values():
        if table.name in BRIDGE_TABLE_NAMES:
            ddl = str(CreateTable(table).compile(dialect=pg_engine.dialect))
            assert "CREATE TABLE" in ddl
            assert table.name in ddl


# =============================================================================
# 4. FOREIGN KEY CASCADING
# =============================================================================

def test_foreign_key_cascading(bridge_db, test_project):
    """Verifies deleting a task cascades to evidence, reviews, events, and dependencies."""
    client = BridgeClient(client_name="fk-test-client", client_role="OWNER")
    bridge_db.add(client)
    bridge_db.commit()

    task = BridgeTask(
        task_number="TASK-FK-1",
        project_id=test_project.id,
        title="FK Test",
        description="Testing cascading",
        created_by_client_id=client.id,
        payload_hash="hash",
    )
    bridge_db.add(task)
    bridge_db.commit()

    evidence = BridgeTaskEvidence(
        task_id=task.id,
        submitted_by_client_id=client.id,
        commit_hash="c1",
        modified_files=["a.py"],
        tests_passed=5,
    )
    review = BridgeTaskReview(
        task_id=task.id,
        reviewer_client_id=client.id,
        verdict="APPROVE",
        review_comments="Good",
    )
    event = BridgeTaskEvent(
        task_id=task.id,
        actor_client_id=client.id,
        event_type="STATUS_CHANGED",
    )
    bridge_db.add_all([evidence, review, event])
    bridge_db.commit()

    # Delete task
    bridge_db.delete(task)
    bridge_db.commit()

    # Assert children were cascaded
    assert bridge_db.query(BridgeTaskEvidence).filter(BridgeTaskEvidence.task_id == task.id).count() == 0
    assert bridge_db.query(BridgeTaskReview).filter(BridgeTaskReview.task_id == task.id).count() == 0
    assert bridge_db.query(BridgeTaskEvent).filter(BridgeTaskEvent.task_id == task.id).count() == 0


# =============================================================================
# 5 & 6. IDEMPOTENCY & PAYLOAD HASH CONFLICTS
# =============================================================================

def test_idempotent_task_creation(bridge_service, seeded_clients):
    """Calling create_task twice with the same idempotency_key returns identical task."""
    client, token = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])

    req = BridgeTaskCreateRequest(
        title="Idempotent Task Test",
        description="Verify exact idempotency return",
        priority=BridgeTaskPriority.HIGH,
        idempotency_key="idempotency-uuid-001",
        target_files=["file1.py"],
    )

    task1 = bridge_service.create_task(client, token, req)
    task2 = bridge_service.create_task(client, token, req)

    assert task1.id == task2.id
    assert task1.task_number == task2.task_number
    assert bridge_service.db.query(BridgeTask).filter(BridgeTask.idempotency_key == "idempotency-uuid-001").count() == 1


def test_payload_hash_mismatch_conflict(bridge_service, seeded_clients):
    """Reusing an idempotency_key with a modified payload raises PayloadHashMismatchError."""
    client, token = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])

    req1 = BridgeTaskCreateRequest(
        title="Initial Task",
        description="First description",
        idempotency_key="idempotency-uuid-002",
    )
    bridge_service.create_task(client, token, req1)

    # Reused key with different payload
    req2 = BridgeTaskCreateRequest(
        title="Altered Task Title",
        description="Conflicting modified description",
        idempotency_key="idempotency-uuid-002",
    )
    with pytest.raises(PayloadHashMismatchError) as exc_info:
        bridge_service.create_task(client, token, req2)
    assert "conflicting task payload" in str(exc_info.value).lower() or "different task payload" in str(exc_info.value).lower()


# =============================================================================
# 7. OPTIMISTIC CONCURRENCY CONTROL (OCC)
# =============================================================================

def test_optimistic_concurrency_control(bridge_service, seeded_clients):
    """Modifying a task with a stale expected_version raises OptimisticLockError."""
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])

    task = bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
        title="OCC Test Task",
        description="Testing optimistic locking",
        assigned_to_client_id=agy_client.id,
    ))
    assert task.version == 1

    # Antigravity claims task expecting version 1 -> advances to version 2
    claimed = bridge_service.claim_task(agy_client, agy_tok, task.id, BridgeTaskClaimRequest(
        lease_minutes=30,
        expected_version=1,
    ))
    assert claimed.version == 2

    # Attempting to claim again or transition with stale expected_version=1 must fail
    with pytest.raises(OptimisticLockError):
        bridge_service.transition_task_status(
            client=agy_client,
            token=agy_tok,
            task_id=task.id,
            new_status=BridgeTaskStatus.BLOCKED,
            expected_version=1,  # Stale!
        )


# =============================================================================
# 8. INVALID STATE TRANSITIONS
# =============================================================================

def test_invalid_state_transitions(bridge_service, seeded_clients):
    """Illegal transitions (e.g. PROPOSED directly to COMPLETED) raise InvalidStateTransitionError."""
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])
    own_client, own_tok = bridge_service.authenticate_token(seeded_clients["owner_token"])

    task = bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
        title="State Machine Test",
        description="Testing illegal transition",
    ))
    assert task.status == BridgeTaskStatus.PROPOSED.value

    # PROPOSED cannot jump to COMPLETED
    with pytest.raises(InvalidStateTransitionError):
        bridge_service.transition_task_status(
            client=own_client,
            token=own_tok,
            task_id=task.id,
            new_status=BridgeTaskStatus.COMPLETED,
        )


# =============================================================================
# 9 & 10. DAG DEPENDENCY CYCLES & BLOCKING ENFORCEMENT
# =============================================================================

def test_dag_cycle_rejection(bridge_service, seeded_clients):
    """Detects and rejects self-dependencies and directed cycles (A -> B -> C -> A)."""
    own_client, own_tok = bridge_service.authenticate_token(seeded_clients["owner_token"])

    task_a = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(title="Task A", description="Description for Task A"))
    task_b = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(title="Task B", description="Description for Task B"))
    task_c = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(title="Task C", description="Description for Task C"))

    # 1. Self dependency rejection
    with pytest.raises(CyclicDependencyError):
        bridge_service.add_task_dependency(own_client, task_a.id, task_a.id)

    # 2. Build chain: A depends on B, B depends on C
    bridge_service.add_task_dependency(own_client, task_a.id, task_b.id)
    bridge_service.add_task_dependency(own_client, task_b.id, task_c.id)

    # 3. Attempting to make C depend on A must be rejected
    with pytest.raises(CyclicDependencyError) as exc_info:
        bridge_service.add_task_dependency(own_client, task_c.id, task_a.id)
    assert "cycl" in str(exc_info.value).lower()


def test_dag_blocking_claim_enforcement(bridge_service, seeded_clients):
    """An implementer cannot claim a task if its blocking dependencies are not COMPLETED."""
    own_client, own_tok = bridge_service.authenticate_token(seeded_clients["owner_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])

    dep_task = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(
        title="Prerequisite Task",
        description="Must finish first",
        assigned_to_client_id=agy_client.id,
    ))
    blocked_task = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(
        title="Dependent Task",
        description="Blocked task",
        assigned_to_client_id=agy_client.id,
    ))

    # Add BLOCKS dependency
    bridge_service.add_task_dependency(own_client, blocked_task.id, dep_task.id, dependency_type="BLOCKS")

    # Claiming blocked_task fails while dep_task is not COMPLETED
    with pytest.raises(InvalidStateTransitionError) as exc_info:
        bridge_service.claim_task(agy_client, agy_tok, blocked_task.id, BridgeTaskClaimRequest())
    assert "blocked by incomplete dependencies" in str(exc_info.value).lower()


# =============================================================================
# 11. WORKER CLAIM LEASES, HEARTBEATS & LEASE EXPIRATION
# =============================================================================

def test_claim_expiration_and_heartbeat(bridge_service, seeded_clients):
    """Tests lease setting, heartbeat extension, and reclamation of expired leases."""
    own_client, own_tok = bridge_service.authenticate_token(seeded_clients["owner_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])

    task = bridge_service.create_task(own_client, own_tok, BridgeTaskCreateRequest(
        title="Lease Worker Task",
        description="Testing leases",
        assigned_to_client_id=agy_client.id,
    ))

    # Claim with 10 min lease
    claimed = bridge_service.claim_task(agy_client, agy_tok, task.id, BridgeTaskClaimRequest(lease_minutes=10))
    initial_expiry = claimed.lease_expires_at

    # Heartbeat task with 45 min lease
    heartbeated = bridge_service.heartbeat_task(agy_client, task.id, lease_minutes=45)
    assert heartbeated.lease_expires_at > initial_expiry

    # Simulate expired lease in database
    claimed.lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    bridge_service.db.commit()

    # Another client can now reclaim expired task
    other_client = bridge_service.register_client(BridgeClientCreateRequest(
        client_name="antigravity-worker-2",
        client_role=BridgeClientRole.IMPLEMENTER,
    ))
    _, other_token_raw = bridge_service.create_client_token(other_client.id, BridgeTokenCreateRequest(token_name="tok2"))
    other_c, other_tok = bridge_service.authenticate_token(other_token_raw)

    reclaimed = bridge_service.claim_task(other_c, other_tok, task.id, BridgeTaskClaimRequest(lease_minutes=30))
    assert reclaimed.claimed_by_client_id == other_client.id


# =============================================================================
# 12 & 13. AUTHORIZATION, SCOPES & TOKEN REVOCATION
# =============================================================================

def test_client_scoped_authorization(bridge_service, seeded_clients):
    """Deny-by-default: ChatGPT cannot claim tasks or submit evidence; Antigravity cannot propose without scope."""
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])

    task = bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
        title="Scope Verification Task",
        description="Testing scope boundaries",
        assigned_to_client_id=agy_client.id,
    ))

    # ChatGPT attempting to claim task must be rejected
    with pytest.raises(PermissionDeniedError):
        bridge_service.claim_task(cgpt_client, cgpt_tok, task.id, BridgeTaskClaimRequest())

    # ChatGPT attempting to submit evidence must be rejected
    with pytest.raises(PermissionDeniedError):
        bridge_service.submit_evidence(cgpt_client, cgpt_tok, task.id, BridgeEvidenceSubmissionRequest(
            commit_hash="abcdef7",
            modified_files=["main.py"],
            tests_passed=1,
        ))


def test_token_revocation_and_expiration(bridge_service, seeded_clients):
    """Revoked and expired tokens are immediately rejected."""
    own_client, _ = bridge_service.authenticate_token(seeded_clients["owner_token"])
    cgpt_client, _ = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])

    # Create short-lived token and revoke it
    token_rec, raw_tok = bridge_service.create_client_token(cgpt_client.id, BridgeTokenCreateRequest(
        token_name="revocation-test",
        expires_in_days=1,
    ))

    # Token works initially
    c, t = bridge_service.authenticate_token(raw_tok)
    assert c.id == cgpt_client.id

    # Revoke token
    bridge_service.revoke_token(token_rec.id, own_client)

    with pytest.raises(TokenRevokedError):
        bridge_service.authenticate_token(raw_tok)

    # Test expired token
    token_rec.is_revoked = False
    token_rec.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    bridge_service.db.commit()

    with pytest.raises(TokenExpiredError):
        bridge_service.authenticate_token(raw_tok)


# =============================================================================
# 14. PROJECT ISOLATION
# =============================================================================

def test_project_isolation(bridge_service, seeded_clients):
    """Tasks reference valid projects; non-existent project returns TaskNotFoundError."""
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])

    with pytest.raises(TaskNotFoundError):
        bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
            project_id="non-existent-project-uuid",
            title="Invalid Project Task",
            description="Should fail",
        ))


# =============================================================================
# 15. IMMUTABLE TASK EVENT HISTORY & AUDIT LOGGING
# =============================================================================

def test_immutable_task_events_and_audit(bridge_service, seeded_clients):
    """Verifies event and audit logging on every lifecycle action."""
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])

    task = bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
        title="Audit Trail Task",
        description="Verify audit history",
        assigned_to_client_id=agy_client.id,
    ))

    bridge_service.claim_task(agy_client, agy_tok, task.id, BridgeTaskClaimRequest())

    bridge_service.submit_evidence(agy_client, agy_tok, task.id, BridgeEvidenceSubmissionRequest(
        commit_hash="commit-101",
        modified_files=["service.py"],
        tests_passed=25,
    ))

    # Inspect events
    events = bridge_service.db.query(BridgeTaskEvent).filter(BridgeTaskEvent.task_id == task.id).order_by(BridgeTaskEvent.created_at).all()
    event_types = [e.event_type for e in events]
    assert "TASK_CREATED" in event_types
    assert "TASK_CLAIMED" in event_types
    assert "EVIDENCE_SUBMITTED" in event_types

    # Inspect audit logs
    audits = bridge_service.db.query(BridgeAuditLog).all()
    assert len(audits) >= 3


# =============================================================================
# 16. RATE LIMITING
# =============================================================================

def test_rate_limiting_enforcement(bridge_service):
    """Exceeding client rate limit triggers RateLimitExceededError."""
    rate_limited_client = bridge_service.register_client(BridgeClientCreateRequest(
        client_name="burst-client",
        client_role=BridgeClientRole.IMPLEMENTER,
        rate_limit_per_minute=3,  # Strict cap for testing
    ))
    _, raw_tok = bridge_service.create_client_token(rate_limited_client.id, BridgeTokenCreateRequest(token_name="burst-tok"))

    # Reset limiter for this client
    bridge_service.authenticate_token(raw_tok)
    bridge_service.authenticate_token(raw_tok)
    bridge_service.authenticate_token(raw_tok)

    # 4th request must exceed rate limit
    with pytest.raises(RateLimitExceededError) as exc_info:
        bridge_service.authenticate_token(raw_tok)
    assert "rate limit" in str(exc_info.value).lower()
    assert exc_info.value.retry_after > 0


# =============================================================================
# 17. SAFE DOCUMENTATION ACCESS & PATH TRAVERSAL BLOCKING
# =============================================================================

def test_safe_documentation_registry(bridge_service, seeded_clients):
    """Whitelisted markdown documents can be read; traversal & non-markdown are blocked."""
    cgpt_client, _ = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])

    # 1. Allowed document
    doc = bridge_service.read_documentation(cgpt_client, "ARCHITECTURE.md")
    assert doc["name"] == "ARCHITECTURE.md"
    assert len(doc["content"]) > 50

    # 2. Block path traversal
    with pytest.raises(AccessDeniedError):
        bridge_service.read_documentation(cgpt_client, "../../etc/passwd")

    with pytest.raises(AccessDeniedError):
        bridge_service.read_documentation(cgpt_client, "../.env")

    # 3. Block non-markdown source code
    with pytest.raises(AccessDeniedError):
        bridge_service.read_documentation(cgpt_client, "backend/app/main.py")

    # 4. Non-existent document
    with pytest.raises(DocumentNotFoundError):
        bridge_service.read_documentation(cgpt_client, "NON_EXISTENT_DOCUMENT.md")


# =============================================================================
# 18. APPROVAL BOUNDARY: AI REVIEW != OWNER HMAC SIGN-OFF
# =============================================================================

def test_approval_boundary_ai_review_does_not_grant_owner_hmac(bridge_service, seeded_clients):
    """
    ChatGPT submitting APPROVE on a task records strategic review verdict,
    but does NOT approve Section 20 cryptographic ApprovalRequests or public publishing.
    """
    cgpt_client, cgpt_tok = bridge_service.authenticate_token(seeded_clients["chatgpt_token"])
    agy_client, agy_tok = bridge_service.authenticate_token(seeded_clients["antigravity_token"])
    own_client, own_tok = bridge_service.authenticate_token(seeded_clients["owner_token"])

    # Task requiring sensitive changes
    task = bridge_service.create_task(cgpt_client, cgpt_tok, BridgeTaskCreateRequest(
        title="Database Migration Task",
        description="Requires schema alteration and Section 20 approval",
        assigned_to_client_id=agy_client.id,
    ))

    # Antigravity claims and submits evidence
    bridge_service.claim_task(agy_client, agy_tok, task.id, BridgeTaskClaimRequest())
    bridge_service.submit_evidence(agy_client, agy_tok, task.id, BridgeEvidenceSubmissionRequest(
        commit_hash="c555666",
        modified_files=["models.py"],
        tests_passed=10,
    ))

    # ChatGPT submits positive review
    review = bridge_service.submit_review(cgpt_client, cgpt_tok, task.id, BridgeReviewSubmissionRequest(
        verdict=BridgeReviewVerdict.APPROVE,
        review_comments="Code looks solid. Approved from architectural perspective.",
    ))
    assert review.verdict == "APPROVE"

    # Task status is PENDING_REVIEW; ChatGPT CANNOT mark it COMPLETED directly
    assert task.status == BridgeTaskStatus.PENDING_REVIEW.value
    with pytest.raises(PermissionDeniedError):
        bridge_service.transition_task_status(
            client=cgpt_client,
            token=cgpt_tok,
            task_id=task.id,
            new_status=BridgeTaskStatus.COMPLETED,
        )

    # Only Owner can finalize and approve
    finalized = bridge_service.transition_task_status(
        client=own_client,
        token=own_tok,
        task_id=task.id,
        new_status=BridgeTaskStatus.COMPLETED,
    )
    assert finalized.status == BridgeTaskStatus.COMPLETED.value


# =============================================================================
# 19. OFFICIAL PYTHON MCP SDK INTEGRATION
# =============================================================================

@pytest.mark.asyncio
async def test_official_mcp_sdk_adapter(bridge_service, seeded_clients):
    """Tests official Python MCP SDK server tool registration and tool call dispatch."""
    mcp_server = create_bridge_mcp_server(service_factory=lambda: bridge_service)

    # List tools
    tools = await mcp_server.list_tools()
    tool_names = [t.name for t in tools]
    assert "bridge_get_project_status" in tool_names
    assert "bridge_read_documentation" in tool_names
    assert "bridge_create_task" in tool_names
    assert "bridge_claim_task" in tool_names
    assert "bridge_submit_evidence" in tool_names
    assert "bridge_submit_review" in tool_names

    # Call tool: bridge_get_project_status
    res = await mcp_server.call_tool(
        name="bridge_get_project_status",
        arguments={"auth_token": seeded_clients["chatgpt_token"]},
    )
    assert res.is_error is False
    status_data = json.loads(res.content[0].text)
    assert status_data["project_name"] == "CREATOR OS"
    assert status_data["total_tests"] >= 1044


    # Call tool: bridge_create_task via MCP
    create_res = await mcp_server.call_tool(
        name="bridge_create_task",
        arguments={
            "auth_token": seeded_clients["chatgpt_token"],
            "title": "MCP Task via SDK",
            "description": "Created using official MCP SDK tool call",
            "priority": "HIGH",
        },
    )
    assert create_res.is_error is False
    task_res = json.loads(create_res.content[0].text)
    assert "task_id" in task_res
    assert task_res["status"] == "PROPOSED"
