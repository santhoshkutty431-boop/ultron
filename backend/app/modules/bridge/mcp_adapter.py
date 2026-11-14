"""
CREATOR OS — Official Unified Operator MCP Server (mcp==2.3.0)
Exposes the unified 'creator-os-operator' MCP server via the official Model Context Protocol SDK (MCPServer):
  - Stdio transport for local Antigravity operator connection.
  - Streamable HTTP transport for remote clients.
  - Preserves all 12 Creator Bridge coordination tools alongside 32 platform & mission operator tools (44 total).
  - Delegates 100% of business logic directly to CreatorBridgeService and shared domain services.
"""

import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from backend.app.core.backup import ProductionBackupManager
from backend.app.core.logging import read_recent_logs
from backend.app.db.models import BridgeClient, BridgeClientToken
from backend.app.db.session import SessionLocal
from backend.app.modules.bridge.documentation import SafeMediaDirectoryRegistry

from backend.app.modules.bridge.exceptions import (
    AccessDeniedError,
    AuthenticationFailedError,
    BridgeError,
    ClientInactiveError,
    ClientNotFoundError,
    CyclicDependencyError,
    DocumentNotFoundError,
    InvalidStateTransitionError,
    OptimisticLockError,
    OwnerApprovalRequiredError,
    PayloadHashMismatchError,
    PermissionDeniedError,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    TaskAlreadyClaimedError,
    TaskLeaseExpiredError,
    TaskNotFoundError,
    TokenExpiredError,
    TokenRevokedError,
)
from backend.app.modules.bridge.schemas import (
    BridgeApprovalRequestCreate,
    BridgeBlockerReportRequest,
    BridgeEvidenceSubmissionRequest,
    BridgeReviewSubmissionRequest,
    BridgeReviewVerdict,
    BridgeTaskClaimRequest,
    BridgeTaskCreateRequest,
    BridgeTaskHeartbeatRequest,
    BridgeTaskPriority,
    BridgeTaskStatus,
)
from backend.app.modules.animation.prep_service import AnimationPrepService
from backend.app.modules.bridge.service import CreatorBridgeService
from backend.app.modules.edl.service import EDLService
from backend.app.modules.highlights.service import HighlightService
from backend.app.modules.media.ingestion_service import MediaIngestionService
from backend.app.modules.mission.service import (
    MissionCreditLimitError,
    MissionGateError,
    MissionStateError,
    ProductionMissionService,
)
from backend.app.modules.monitoring.system_monitor import SystemMonitor
from backend.app.modules.projects.service import ProjectService
from backend.app.modules.rendering.job_service import RenderJobService
from backend.app.modules.transcription.pipeline_service import (
    TranscriptionNotConfiguredError,
    TranscriptionPipelineService,
)
from backend.app.modules.workflows.temporal_client import (
    TemporalUnavailableError,
    TemporalWorkflowService,
)
from workers.activities.production_activities import execute_export_package_activity


def _read_token_from_file(path_value: str) -> Optional[str]:
    """Reads a trimmed non-empty operator token from an external secret file."""
    if not path_value:
        return None
    token_path = Path(path_value).expanduser()
    if not token_path.is_file():
        return None
    raw = token_path.read_text(encoding="utf-8").strip()
    return raw or None


def resolve_auth_context(
    service: CreatorBridgeService,
    auth_token: Optional[str] = None,
    ctx: Optional[Context] = None,
) -> Tuple[BridgeClient, BridgeClientToken]:
    """
    Extracts authentication token from:
      1. Explicit auth_token tool argument
      2. HTTP Authorization Bearer header via MCP Context
      3. CREATOR_BRIDGE_TOKEN environment variable
      4. CREATOR_BRIDGE_TOKEN_FILE external secret file path
      5. ~/.creator_os/operator_token (only in CREATOR_OS_MCP_STDIO=1 when CREATOR_BRIDGE_TOKEN_FILE is unset)
    """
    token_to_verify = auth_token

    if not token_to_verify and ctx and ctx.headers:
        auth_header = ctx.headers.get("authorization") or ctx.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token_to_verify = auth_header.split("Bearer ", 1)[1].strip()

    if not token_to_verify:
        token_to_verify = os.environ.get("CREATOR_BRIDGE_TOKEN")

    if not token_to_verify:
        token_file_env = os.environ.get("CREATOR_BRIDGE_TOKEN_FILE")
        if token_file_env:
            token_to_verify = _read_token_from_file(token_file_env)
        elif (
            "CREATOR_BRIDGE_TOKEN_FILE" not in os.environ
            and os.environ.get("CREATOR_OS_MCP_STDIO") == "1"
        ):
            default_token_file = Path.home() / ".creator_os" / "operator_token"
            token_to_verify = _read_token_from_file(str(default_token_file))

    if not token_to_verify:
        raise ToolError(
            "Authentication failed: No bridge token provided. Pass auth_token argument, "
            "Authorization Bearer header, CREATOR_BRIDGE_TOKEN, or CREATOR_BRIDGE_TOKEN_FILE."
        )

    try:
        return service.authenticate_token(token_to_verify)
    except BridgeError as e:
        raise ToolError(f"Authentication failed: {str(e)}")


def create_bridge_mcp_server(
    service_factory: Optional[Callable[[], CreatorBridgeService]] = None,
) -> MCPServer:
    """
    Constructs and configures the official unified MCP Server ('creator-os-operator')
    exposing all 12 Creator Bridge coordination tools and read-only local operator tools.
    """
    server = MCPServer("creator-os-operator")

    @contextmanager
    def open_service():
        if service_factory:
            yield service_factory()
            return
        db = SessionLocal()
        try:
            yield CreatorBridgeService(db)
        finally:
            db.close()

    def _execute_operator_tool(
        *,
        tool_name: str,
        required_scope: str,
        action_name: str,
        resource_type: str,
        handler: Callable[[CreatorBridgeService, BridgeClient, BridgeClientToken], Any],
        allowed_roles: Optional[Tuple[str, ...]] = None,
        resource_id: Optional[str] = None,
        audit_details: Optional[Dict[str, Any]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        """Shared auth, RBAC, role guard, domain delegation, error mapping, and audit wrapper."""
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                if allowed_roles is not None and client.client_role not in allowed_roles:
                    raise AccessDeniedError(
                        f"Role '{client.client_role}' is not authorized to execute '{tool_name}'."
                    )
                service.check_permission(client, token, required_scope)
                payload = handler(service, client, token)
                resolved_resource_id = resource_id
                if not resolved_resource_id and isinstance(payload, dict):
                    resolved_resource_id = (
                        payload.get("id")
                        or payload.get("mission_id")
                        or payload.get("media_id")
                        or payload.get("source_media_id")
                        or payload.get("production_job_id")
                        or payload.get("render_version_id")
                        or payload.get("approval_id")
                    )
                service.log_audit(
                    client_id=client.id,
                    client_role=client.client_role,
                    action=action_name,
                    resource_type=resource_type,
                    resource_id=resolved_resource_id,
                    details=audit_details or {"tool": tool_name},
                )
                return json.dumps(payload, indent=2)
            except (
                BridgeError,
                ValueError,
                FileNotFoundError,
                PermissionError,
                TemporalUnavailableError,
                TranscriptionNotConfiguredError,
                MissionStateError,
                MissionCreditLimitError,
                MissionGateError,
            ) as e:
                raise ToolError(f"{tool_name} failed: {str(e)}")

    def execute_operator_read(**kwargs) -> str:
        return _execute_operator_tool(allowed_roles=None, **kwargs)

    def execute_operator_write(**kwargs) -> str:
        return _execute_operator_tool(
            allowed_roles=("OPERATOR", "IMPLEMENTER", "OWNER"),
            **kwargs,
        )

    @server.tool(
        name="bridge_get_project_status",
        description="Returns real-time Creator OS project health, test inventory, Git commit, and provider configuration status.",
    )
    async def bridge_get_project_status(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                res = service.get_project_status(client, token=token)
                res["timestamp"] = res["timestamp"].isoformat()
                return json.dumps(res, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_get_project_status failed: {str(e)}")

    @server.tool(
        name="bridge_list_checkpoints",
        description="Returns verified milestone release checkpoints and baseline commits dynamically from Git.",
    )
    async def bridge_list_checkpoints(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                res = service.get_checkpoints(client, token=token)
                return json.dumps(res, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_list_checkpoints failed: {str(e)}")

    @server.tool(
        name="bridge_read_documentation",
        description="Safely reads whitelisted project documentation, ADRs, or architectural specifications.",
    )
    async def bridge_read_documentation(
        document_name: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                res = service.read_documentation(client, document_name, token=token)
                return res["content"]
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_read_documentation failed: {str(e)}")

    @server.tool(
        name="bridge_list_tasks",
        description="Lists development tasks filtered by status or assigned client.",
    )
    async def bridge_list_tasks(
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_to_client_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                tasks, total = service.list_tasks(
                    client,
                    status=status,
                    priority=priority,
                    assigned_to_client_id=assigned_to_client_id,
                    limit=limit,
                    offset=offset,
                    token=token,
                )
                task_dicts = [
                    {
                        "id": t.id,
                        "task_number": t.task_number,
                        "title": t.title,
                        "status": t.status,
                        "priority": t.priority,
                        "version": t.version,
                        "claimed_by_client_id": t.claimed_by_client_id,
                        "lease_expires_at": t.lease_expires_at.isoformat() if t.lease_expires_at else None,
                    }
                    for t in tasks
                ]
                return json.dumps({"tasks": task_dicts, "total": total}, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_list_tasks failed: {str(e)}")

    @server.tool(
        name="bridge_create_task",
        description="Creates an implementation task or development proposal with idempotency protection.",
    )
    async def bridge_create_task(
        title: str,
        description: str,
        priority: str = "MEDIUM",
        phase: str = "DEVELOPMENT",
        target_files: Optional[List[str]] = None,
        requirements: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeTaskCreateRequest(
                    title=title,
                    description=description,
                    priority=BridgeTaskPriority(priority),
                    phase=phase,
                    target_files=target_files,
                    requirements=requirements,
                    idempotency_key=idempotency_key,
                )
                task = service.create_task(client, token, req)
                return json.dumps({
                    "task_id": task.id,
                    "task_number": task.task_number,
                    "status": task.status,
                    "version": task.version,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_create_task failed: {str(e)}")

    @server.tool(
        name="bridge_claim_task",
        description="Claims an ASSIGNED task for implementation, setting lease expiration and advancing version.",
    )
    async def bridge_claim_task(
        task_id: str,
        lease_minutes: int = 30,
        expected_version: Optional[int] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeTaskClaimRequest(
                    lease_minutes=lease_minutes,
                    expected_version=expected_version,
                )
                task = service.claim_task(client, token, task_id, req)
                return json.dumps({
                    "task_id": task.id,
                    "task_number": task.task_number,
                    "status": task.status,
                    "version": task.version,
                    "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_claim_task failed: {str(e)}")

    @server.tool(
        name="bridge_heartbeat_task",
        description="Renews worker lease on an actively claimed task.",
    )
    async def bridge_heartbeat_task(
        task_id: str,
        lease_minutes: int = 30,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                task = service.heartbeat_task(client, task_id, lease_minutes)
                return json.dumps({
                    "task_id": task.id,
                    "task_number": task.task_number,
                    "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None,
                    "version": task.version,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_heartbeat_task failed: {str(e)}")

    @server.tool(
        name="bridge_transition_task",
        description="Transitions a task to a new status with OCC version checking.",
    )
    async def bridge_transition_task(
        task_id: str,
        new_status: str,
        expected_version: Optional[int] = None,
        reason: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                task = service.transition_task_status(
                    client=client,
                    token=token,
                    task_id=task_id,
                    new_status=BridgeTaskStatus(new_status),
                    expected_version=expected_version,
                    reason=reason,
                )

                return json.dumps({
                    "task_id": task.id,
                    "task_number": task.task_number,
                    "status": task.status,
                    "version": task.version,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_transition_task failed: {str(e)}")

    @server.tool(
        name="bridge_submit_evidence",
        description="Submits real Git commit hash, modified files, and test results upon completing a task.",
    )
    async def bridge_submit_evidence(
        task_id: str,
        commit_hash: str,
        modified_files: List[str],
        tests_passed: int,
        tests_failed: int = 0,
        tests_skipped: int = 0,
        execution_duration_sec: float = 0.0,
        test_output_summary: Optional[str] = None,
        verification_status: str = "VERIFIED",
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeEvidenceSubmissionRequest(
                    commit_hash=commit_hash,
                    modified_files=modified_files,
                    tests_passed=tests_passed,
                    tests_failed=tests_failed,
                    tests_skipped=tests_skipped,
                    execution_duration_sec=execution_duration_sec,
                    test_output_summary=test_output_summary,
                    verification_status=verification_status,
                )
                evidence = service.submit_evidence(client, token, task_id, req)
                return json.dumps({
                    "evidence_id": evidence.id,
                    "task_id": evidence.task_id,
                    "commit_hash": evidence.commit_hash,
                    "verification_status": evidence.verification_status,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_submit_evidence failed: {str(e)}")

    @server.tool(
        name="bridge_submit_review",
        description="Submits an independent strategic review verdict for a completed task (decoupled from Owner sign-off).",
    )
    async def bridge_submit_review(
        task_id: str,
        verdict: str,
        review_comments: str,
        suggested_improvements: Optional[List[str]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeReviewSubmissionRequest(
                    verdict=BridgeReviewVerdict(verdict),
                    review_comments=review_comments,
                    suggested_improvements=suggested_improvements,
                )
                review = service.submit_review(client, token, task_id, req)
                return json.dumps({
                    "review_id": review.id,
                    "task_id": review.task_id,
                    "verdict": review.verdict,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_submit_review failed: {str(e)}")

    @server.tool(
        name="bridge_report_blocker",
        description="Reports a technical blocker or error trace, transitioning task to BLOCKED.",
    )
    async def bridge_report_blocker(
        task_id: str,
        blocker_reason: str,
        error_trace: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeBlockerReportRequest(
                    blocker_reason=blocker_reason,
                    error_trace=error_trace,
                )
                task = service.report_blocker(client, token, task_id, req)
                return json.dumps({
                    "task_id": task.id,
                    "task_number": task.task_number,
                    "status": task.status,
                }, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_report_blocker failed: {str(e)}")

    @server.tool(
        name="bridge_propose_approval",
        description="Proposes a sensitive operation (code release, deployment, config change) requiring human Owner cryptographic HMAC sign-off.",
    )
    async def bridge_propose_approval(
        operation_type: str,
        summary: str,
        justification: str,
        task_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                req = BridgeApprovalRequestCreate(
                    task_id=task_id,
                    operation_type=operation_type,
                    summary=summary,
                    justification=justification,
                    payload=payload,
                )
                result = service.create_approval_request(client, token, req)
                result["created_at"] = result["created_at"].isoformat()
                return json.dumps(result, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"bridge_propose_approval failed: {str(e)}")

    # =========================================================================
    # STAGE 3A — UNIFIED LOCAL OPERATOR READ-ONLY INSPECTION TOOLS
    # =========================================================================

    @server.tool(
        name="operator_list_documentation",
        description="Lists all whitelisted Creator OS architectural docs, reports, and specification files.",
    )
    async def operator_list_documentation(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_documentation",
            required_scope="bridge:docs:read",
            action_name="OPERATOR_LIST_DOCS",
            resource_type="BRIDGE_DOCUMENTATION",
            handler=lambda service, client, token: {
                "documents": service.list_documentation(client, token=token)
            },
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_task_details",
        description="Retrieves full Bridge task details including dependencies, events, evidence, and reviews.",
    )
    async def operator_get_task_details(
        task_id: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _handler(service: CreatorBridgeService, client: BridgeClient, token: BridgeClientToken):
            task = service.get_task(client, task_id, token=token)
            return {
                "id": task.id,
                "task_number": task.task_number,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "phase": task.phase,
                "version": task.version,
                "target_files": task.target_files or [],
                "requirements": task.requirements or {},
                "claimed_by_client_id": task.claimed_by_client_id,
                "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None,
                "created_at": task.created_at.isoformat() if task.created_at else None,
                "updated_at": task.updated_at.isoformat() if task.updated_at else None,
                "dependencies": [
                    {
                        "task_id": d.task_id,
                        "depends_on_task_id": d.depends_on_task_id,
                        "type": d.dependency_type,
                    }
                    for d in (task.dependencies or [])
                ],
                "events": [
                    {
                        "event_type": e.event_type,
                        "from_status": e.from_status,
                        "to_status": e.to_status,
                        "created_at": e.created_at.isoformat() if e.created_at else None,
                    }
                    for e in (task.events or [])
                ],
                "evidence_count": len(task.evidence or []),
                "reviews": [
                    {
                        "id": r.id,
                        "verdict": r.verdict,
                        "review_comments": r.review_comments,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in (task.reviews or [])
                ],
            }

        return execute_operator_read(
            tool_name="operator_get_task_details",
            required_scope="bridge:tasks:read",
            action_name="OPERATOR_GET_TASK",
            resource_type="BRIDGE_TASK",
            resource_id=task_id,
            handler=_handler,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_system_health",
        description="Inspects truthful Creator OS health across database, storage, FFmpeg, Temporal server, local ports, and AI providers.",
    )
    async def operator_get_system_health(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_system_health",
            required_scope="operator:health:read",
            action_name="OPERATOR_HEALTH_READ",
            resource_type="SYSTEM_HEALTH",
            handler=lambda service, client, token: SystemMonitor(service.db).get_full_system_status(service.db),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_provider_status",
        description="Returns truthful configuration and runtime status for AI, media, social OAuth, and workflow providers (no secret values exposed).",
    )
    async def operator_get_provider_status(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_provider_status",
            required_scope="operator:providers:read",
            action_name="OPERATOR_PROVIDERS_READ",
            resource_type="PROVIDER_CONFIG",
            handler=lambda service, client, token: SystemMonitor(service.db).get_provider_configuration_report(),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_list_creator_projects",
        description="Lists Creator OS production projects with source media counts, EDL counts, and render settings.",
    )
    async def operator_list_creator_projects(
        status: Optional[str] = None,
        project_type: Optional[str] = None,
        limit: int = 50,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_creator_projects",
            required_scope="operator:projects:read",
            action_name="OPERATOR_PROJECTS_READ",
            resource_type="CREATOR_PROJECT",
            audit_details={"status": status, "project_type": project_type, "limit": limit},
            handler=lambda service, client, token: {
                "projects": ProjectService(service.db).list_projects_summary(
                    status=status,
                    project_type=project_type,
                    limit=limit,
                )
            },
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_list_render_jobs",
        description="Lists Creator OS video rendering jobs and status counts (active or historical).",
    )
    async def operator_list_render_jobs(
        status: Optional[str] = None,
        project_id: Optional[str] = None,
        active_only: bool = False,
        limit: int = 50,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_render_jobs",
            required_scope="operator:render:read",
            action_name="OPERATOR_RENDER_JOBS_READ",
            resource_type="RENDER_JOB",
            audit_details={"status": status, "project_id": project_id, "active_only": active_only, "limit": limit},
            handler=lambda service, client, token: RenderJobService(service.db).get_render_overview(
                status=status,
                project_id=project_id,
                active_only=active_only,
                limit=limit,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_workflow_status",
        description="Inspects Temporal server reachability, active workers, recent durable executions, or a specific Temporal workflow_id.",
    )
    async def operator_get_workflow_status(
        workflow_id: Optional[str] = None,
        limit: int = 20,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _handler(service, client, token):
            overview = SystemMonitor(service.db).get_workflow_overview(service.db, limit=limit)
            if workflow_id:
                overview["workflow_execution"] = TemporalWorkflowService().describe_workflow(workflow_id)
            return overview

        return execute_operator_read(
            tool_name="operator_get_workflow_status",
            required_scope="operator:workflows:read",
            action_name="OPERATOR_WORKFLOWS_READ",
            resource_type="TEMPORAL_WORKFLOW",
            resource_id=workflow_id,
            audit_details={"workflow_id": workflow_id, "limit": limit},
            handler=_handler,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_read_system_logs",
        description="Reads recent redacted entries from the Creator OS rotating system log file.",
    )
    async def operator_read_system_logs(
        lines: int = 100,
        level: Optional[str] = None,
        component: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_read_system_logs",
            required_scope="operator:logs:read",
            action_name="OPERATOR_LOGS_READ",
            resource_type="SYSTEM_LOGS",
            audit_details={"lines": lines, "level": level, "component": component},
            handler=lambda service, client, token: read_recent_logs(
                lines=lines,
                level=level,
                component=component,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_pc_diagnostics",
        description="Reports local Windows PC diagnostics including CPU/RAM, FFmpeg/Temporal/Python binaries, service ports, and active Creator OS processes.",
    )
    async def operator_get_pc_diagnostics(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_pc_diagnostics",
            required_scope="operator:diagnostics:read",
            action_name="OPERATOR_PC_DIAGNOSTICS_READ",
            resource_type="LOCAL_ENVIRONMENT",
            handler=lambda service, client, token: SystemMonitor(service.db).get_pc_diagnostics(),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_backup_status",
        description="Inspects SQLite/PostgreSQL backup artifacts, PITR verification report, and Git baseline bundles (read-only).",
    )
    async def operator_get_backup_status(
        verify_latest_sqlite: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_backup_status",
            required_scope="operator:backups:read",
            action_name="OPERATOR_BACKUP_STATUS_READ",
            resource_type="BACKUP_INVENTORY",
            audit_details={"verify_latest_sqlite": verify_latest_sqlite},
            handler=lambda service, client, token: ProductionBackupManager().get_backup_status(
                verify_latest_sqlite=verify_latest_sqlite
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_list_allowed_media",
        description="Lists files inside explicitly allowlisted Creator OS storage and Windows media directories (blocks traversal outside allowlist).",
    )
    async def operator_list_allowed_media(
        directory: Optional[str] = None,
        limit: int = 50,
        media_only: bool = True,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_allowed_media",
            required_scope="operator:fs:read",
            action_name="OPERATOR_MEDIA_DIR_LIST",
            resource_type="ALLOWED_MEDIA_DIR",
            audit_details={"directory": directory, "limit": limit, "media_only": media_only},
            handler=lambda service, client, token: SafeMediaDirectoryRegistry().list_media_files(
                directory=directory,
                limit=limit,
                media_only=media_only,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    # =========================================================================
    # STAGE 3B CREATOR PRODUCTION OPERATOR TOOLS (Shared Domain Services)
    # =========================================================================

    @server.tool(
        name="operator_create_project",
        description="Creates a new Creator OS production project (LONG_TO_SHORTS or ORIGINAL_CREATION) with default settings.",
    )
    async def operator_create_project(
        name: str,
        project_type: str = "LONG_TO_SHORTS",
        language: str = "ta-en",
        description: Optional[str] = None,
        target_duration_seconds: int = 45,
        target_aspect_ratio: str = "9:16",
        burned_captions: bool = True,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_create_project",
            required_scope="operator:projects:write",
            action_name="OPERATOR_PROJECT_CREATED",
            resource_type="CREATOR_PROJECT",
            audit_details={
                "name": name,
                "project_type": project_type,
                "language": language,
                "target_aspect_ratio": target_aspect_ratio,
            },
            handler=lambda service, client, token: ProjectService(service.db).create_project(
                name=name,
                project_type=project_type,
                description=description,
                language=language,
                target_duration_seconds=target_duration_seconds,
                target_aspect_ratio=target_aspect_ratio,
                burned_captions=burned_captions,
                bootstrap_local_owner=True,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_import_local_media",
        description="Safely imports a video/audio file from an allowlisted directory into a Creator OS project with SHA-256 deduplication, FFprobe validation, and durable MediaIngestionWorkflow dispatch.",
    )
    async def operator_import_local_media(
        project_id: str,
        file_path: str,
        require_temporal: bool = True,
        require_worker: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_import_local_media",
            required_scope="operator:media:write",
            action_name="OPERATOR_LOCAL_MEDIA_IMPORTED",
            resource_type="SOURCE_MEDIA",
            audit_details={"project_id": project_id, "file_path": file_path},
            handler=lambda service, client, token: MediaIngestionService(service.db).import_local_media(
                project_id=project_id,
                file_path=file_path,
                trigger_workflow=True,
                require_temporal=require_temporal,
                require_worker=require_worker,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_transcribe_media",
        description="Enqueues durable speech transcription (Local CPU Whisper or configured provider) for a SourceMedia record.",
    )
    async def operator_transcribe_media(
        media_id: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        model_size: Optional[str] = None,
        force: bool = False,
        require_temporal: bool = True,
        require_worker: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_transcribe_media",
            required_scope="operator:transcription:write",
            action_name="OPERATOR_TRANSCRIPTION_STARTED",
            resource_type="SOURCE_MEDIA",
            resource_id=media_id,
            audit_details={"media_id": media_id, "language": language, "model_size": model_size, "force": force},
            handler=lambda service, client, token: TranscriptionPipelineService(service.db).start_transcription(
                media_id=media_id,
                language=language,
                prompt=prompt,
                model_size=model_size,
                force=force,
                trigger_workflow=True,
                require_temporal=require_temporal,
                require_worker=require_worker,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_generate_highlights",
        description="Enqueues durable HighlightGenerationWorkflow for a transcribed SourceMedia file.",
    )
    async def operator_generate_highlights(
        media_id: str,
        min_duration: float = 15.0,
        max_duration: float = 60.0,
        top_n: int = 5,
        require_temporal: bool = True,
        require_worker: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_generate_highlights",
            required_scope="operator:highlights:write",
            action_name="OPERATOR_HIGHLIGHTS_STARTED",
            resource_type="SOURCE_MEDIA",
            resource_id=media_id,
            audit_details={"media_id": media_id, "min_duration": min_duration, "max_duration": max_duration, "top_n": top_n},
            handler=lambda service, client, token: HighlightService(service.db).start_highlight_generation(
                media_id=media_id,
                min_duration=min_duration,
                max_duration=max_duration,
                top_n=top_n,
                trigger_workflow=True,
                require_temporal=require_temporal,
                require_worker=require_worker,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_create_edl",
        description="Creates an EditDecisionList timeline linking project, source media, optional highlight candidate, trim range, and vertical/horizontal aspect ratio.",
    )
    async def operator_create_edl(
        project_id: str,
        source_media_id: str,
        highlight_candidate_id: Optional[str] = None,
        title: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        target_aspect_ratio: str = "9:16",
        target_resolution: Optional[str] = None,
        subtitle_enabled: bool = True,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _handler(service, client, token):
            svc = EDLService(service.db)
            edl = svc.create_edl(
                project_id=project_id,
                source_media_id=source_media_id,
                highlight_candidate_id=highlight_candidate_id,
                title=title,
                start_time=start_time,
                end_time=end_time,
                target_aspect_ratio=target_aspect_ratio,
                target_resolution=target_resolution,
                subtitle_enabled=subtitle_enabled,
            )
            return svc.serialize(edl)

        return execute_operator_write(
            tool_name="operator_create_edl",
            required_scope="operator:edl:write",
            action_name="OPERATOR_EDL_CREATED",
            resource_type="EDIT_DECISION_LIST",
            audit_details={
                "project_id": project_id,
                "source_media_id": source_media_id,
                "target_aspect_ratio": target_aspect_ratio,
            },
            handler=_handler,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_start_render",
        description="Starts a durable ClipRenderingWorkflow in Temporal for an EDL with anti-duplicate active render protection.",
    )
    async def operator_start_render(
        edl_id: str,
        require_temporal: bool = True,
        require_worker: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_start_render",
            required_scope="operator:render:write",
            action_name="OPERATOR_RENDER_STARTED",
            resource_type="RENDER_JOB",
            audit_details={"edl_id": edl_id},
            handler=lambda service, client, token: RenderJobService(service.db).enqueue_render(
                edl_id=edl_id,
                require_temporal=require_temporal,
                require_worker=require_worker,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_check_render_qa",
        description="Runs FFprobe technical QA and SHA-256 bitstream integrity verification on a rendered RenderVersion or RenderJob.",
    )
    async def operator_check_render_qa(
        version_id: Optional[str] = None,
        job_id: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_check_render_qa",
            required_scope="operator:render:read",
            action_name="OPERATOR_RENDER_QA_CHECKED",
            resource_type="RENDER_VERSION",
            resource_id=version_id or job_id,
            audit_details={"version_id": version_id, "job_id": job_id},
            handler=lambda service, client, token: RenderJobService(service.db).verify_version_qa(
                version_id=version_id,
                job_id=job_id,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_prepare_animation",
        description="Starts durable AnimationProductionWorkflow for storyboard, character/world pre-viz, and shot preparation.",
    )
    async def operator_prepare_animation(
        project_id: str,
        creative_direction: str,
        language: str = "ta-en",
        budget_limit_usd: float = 2.0,
        require_temporal: bool = True,
        require_worker: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_prepare_animation",
            required_scope="operator:animation:write",
            action_name="OPERATOR_ANIMATION_STARTED",
            resource_type="ANIMATION_PRODUCTION",
            resource_id=project_id,
            audit_details={"project_id": project_id, "language": language, "budget_limit_usd": budget_limit_usd},
            handler=lambda service, client, token: AnimationPrepService(service.db).start_animation_prep(
                project_id=project_id,
                creative_direction=creative_direction,
                language=language,
                budget_limit_usd=budget_limit_usd,
                trigger_workflow=True,
                require_temporal=require_temporal,
                require_worker=require_worker,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_prepare_export_package",
        description="Packages a completed RenderVersion into a verified MANUAL_EXPORT ZIP (video, thumbnail, SRT, metadata manifest, checklist) while keeping status AWAITING_REVIEW for Section 20 OWNER review.",
    )
    async def operator_prepare_export_package(
        render_version_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        language: str = "ta-en",
        category: str = "ENTERTAINMENT",
        destination_platforms: Optional[List[str]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_prepare_export_package",
            required_scope="operator:export:write",
            action_name="OPERATOR_EXPORT_PACKAGED",
            resource_type="PUBLISHING_PACKAGE",
            resource_id=render_version_id,
            audit_details={"render_version_id": render_version_id, "language": language},
            handler=lambda service, client, token: execute_export_package_activity(
                {
                    "render_version_id": render_version_id,
                    "title": title,
                    "description": description,
                    "hashtags": hashtags,
                    "language": language,
                    "category": category,
                    "destination_platforms": destination_platforms or ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
                    "prepare_zip": True,
                    "actor_id": client.id,
                },
                db=service.db,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_submit_for_approval",
        description="Submits a RenderVersion to the Approval Center in MANUAL_EXPORT + AWAITING_REVIEW state for human OWNER cryptographic approval (never approves or publishes).",
    )
    async def operator_submit_for_approval(
        render_version_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        language: str = "ta-en",
        category: str = "ENTERTAINMENT",
        destination_platforms: Optional[List[str]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_submit_for_approval",
            required_scope="operator:approval:request",
            action_name="OPERATOR_APPROVAL_SUBMITTED",
            resource_type="APPROVAL_REQUEST",
            resource_id=render_version_id,
            audit_details={"render_version_id": render_version_id},
            handler=lambda service, client, token: execute_export_package_activity(
                {
                    "render_version_id": render_version_id,
                    "title": title,
                    "description": description,
                    "hashtags": hashtags,
                    "language": language,
                    "category": category,
                    "destination_platforms": destination_platforms or ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
                    "prepare_zip": False,
                    "actor_id": client.id,
                },
                db=service.db,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_create_mission",
        description="Creates and autonomously plans a complete multi-scene production mission from one natural-language instruction (Creator Brain -> StoryUniverse characters -> Script -> Storyboard -> Scene checkpoints).",
    )
    async def operator_create_mission(
        project_id: str,
        user_instruction: str,
        aspect_ratio: str = "9:16",
        target_duration_seconds: Optional[float] = None,
        scene_count: Optional[int] = None,
        character_count: Optional[int] = None,
        language: Optional[str] = None,
        style_preset: str = "CINEMATIC_ANIMATED",
        preferred_model: str = "Veo 3.1",
        max_credits_authorized: float = 100.0,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _create(service: CreatorBridgeService, client: BridgeClient, _tok: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.create_and_plan_mission(
                project_id=project_id,
                user_instruction=user_instruction,
                aspect_ratio=aspect_ratio,
                target_duration_seconds=target_duration_seconds,
                scene_count=scene_count,
                character_count=character_count,
                language=language,
                style_preset=style_preset,
                preferred_model=preferred_model,
                max_credits_authorized=max_credits_authorized,
                actor_role=client.client_role,
            )
            return svc.build_dashboard_snapshot(m.id, project_id=project_id)

        return execute_operator_write(
            tool_name="operator_create_mission",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_CREATED",
            resource_type="PRODUCTION_MISSION",
            audit_details={"project_id": project_id, "aspect_ratio": aspect_ratio},
            handler=_create,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_mission_status",
        description="Retrieves full persisted dashboard status, scenes, Flow session state, credits, QA reports, and Approval Center status for a production mission.",
    )
    async def operator_get_mission_status(
        mission_id: str,
        project_id: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_mission_status",
            required_scope="operator:missions:read",
            action_name="OPERATOR_MISSION_READ",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            audit_details={"mission_id": mission_id},
            handler=lambda service, _c, _t: ProductionMissionService(service.db).build_dashboard_snapshot(
                mission_id, project_id=project_id
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_list_missions",
        description="Lists persisted production missions optionally filtered by project_id and mission status.",
    )
    async def operator_list_missions(
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 25,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _list(service: CreatorBridgeService, _c: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            rows = svc.list_missions(project_id=project_id, status=status, limit=limit)
            return {
                "count": len(rows),
                "missions": [svc.build_dashboard_snapshot(m.id, project_id=m.project_id) for m in rows],
            }

        return execute_operator_read(
            tool_name="operator_list_missions",
            required_scope="operator:missions:read",
            action_name="OPERATOR_MISSIONS_LISTED",
            resource_type="PRODUCTION_MISSION",
            audit_details={"project_id": project_id, "status": status},
            handler=_list,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_update_mission_flow_session",
        description="Updates observable Google Flow browser conversation ID, session status, project URL, account status, and observed credit allowance (never stores cookies).",
    )
    async def operator_update_mission_flow_session(
        mission_id: str,
        browser_conversation_id: Optional[str] = None,
        browser_status: Optional[str] = None,
        flow_project_url: Optional[str] = None,
        flow_account_status: Optional[str] = None,
        credit_allowance: Optional[float] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _update(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.update_flow_session(
                mission_id=mission_id,
                browser_conversation_id=browser_conversation_id,
                browser_status=browser_status,
                flow_project_url=flow_project_url,
                flow_account_status=flow_account_status,
                credit_allowance=credit_allowance,
                actor=client.client_name,
            )
            return svc.build_dashboard_snapshot(m.id, project_id=m.project_id)

        return execute_operator_write(
            tool_name="operator_update_mission_flow_session",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_FLOW_UPDATED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=_update,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_authorize_mission_scene",
        description="Checks authorized credit cap and observed Flow allowance before triggering scene generation in Google Flow; pauses mission cleanly if credit cap would be exceeded.",
    )
    async def operator_authorize_mission_scene(
        mission_id: str,
        scene_number: int,
        estimated_cost: float = 20.0,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _auth_scene(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            sc = ProductionMissionService(service.db).authorize_scene_credit_spend(
                mission_id=mission_id,
                scene_number=scene_number,
                estimated_cost=estimated_cost,
                actor=client.client_name,
            )
            return {"mission_id": mission_id, "scene_number": sc.scene_number, "status": sc.status, "attempt_count": sc.attempt_count}

        return execute_operator_write(
            tool_name="operator_authorize_mission_scene",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_SCENE_AUTHORIZED",
            resource_type="MISSION_SCENE",
            resource_id=mission_id,
            handler=_auth_scene,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_ingest_mission_scene",
        description="Verifies a downloaded scene clip has genuine moving video frames (rejects static slideshows), imports it into SourceMedia, and checkpoints the MissionScene.",
    )
    async def operator_ingest_mission_scene(
        mission_id: str,
        scene_number: int,
        file_path: str,
        credits_charged: float = 0.0,
        flow_generation_label: Optional[str] = None,
        selected_model: Optional[str] = None,
        verify_genuine_motion: bool = True,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _ingest(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            sc = ProductionMissionService(service.db).ingest_scene_clip(
                mission_id=mission_id,
                scene_number=scene_number,
                file_path=file_path,
                credits_charged=credits_charged,
                flow_generation_label=flow_generation_label,
                selected_model=selected_model,
                verify_genuine_motion=verify_genuine_motion,
                actor=client.client_name,
            )
            return {
                "mission_id": mission_id,
                "scene_number": sc.scene_number,
                "status": sc.status,
                "imported_source_media_id": sc.imported_source_media_id,
                "imported_sha256": sc.imported_sha256,
            }

        return execute_operator_write(
            tool_name="operator_ingest_mission_scene",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_SCENE_INGESTED",
            resource_type="MISSION_SCENE",
            resource_id=mission_id,
            handler=_ingest,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_pause_mission",
        description="Pauses an active mission safely (e.g. awaiting Google Flow login, CAPTCHA, or credit confirmation) while preserving completed scenes.",
    )
    async def operator_pause_mission(
        mission_id: str,
        reason: str,
        flow_account_status: Optional[str] = None,
        browser_status: Optional[str] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _pause(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.pause_mission(
                mission_id=mission_id,
                reason=reason,
                flow_account_status=flow_account_status,
                browser_status=browser_status,
                actor=client.client_name,
            )
            return svc.build_dashboard_snapshot(m.id, project_id=m.project_id)

        return execute_operator_write(
            tool_name="operator_pause_mission",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_PAUSED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=_pause,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_resume_mission",
        description="Resumes a paused mission from its persisted checkpoint without regenerating already verified scenes.",
    )
    async def operator_resume_mission(
        mission_id: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _resume(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.resume_mission(mission_id=mission_id, actor=client.client_name)
            return svc.build_dashboard_snapshot(m.id, project_id=m.project_id)

        return execute_operator_write(
            tool_name="operator_resume_mission",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_RESUMED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=_resume,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_cancel_mission",
        description="Cancels a non-completed production mission cleanly and logs cancellation audit event.",
    )
    async def operator_cancel_mission(
        mission_id: str,
        reason: str = "Cancelled by operator",
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _cancel(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.cancel_mission(mission_id=mission_id, reason=reason, actor=client.client_name)
            return svc.build_dashboard_snapshot(m.id, project_id=m.project_id)

        return execute_operator_write(
            tool_name="operator_cancel_mission",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_CANCELLED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=_cancel,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_assemble_mission_video",
        description="Assembles all verified MissionScenes into a final edited MP4 with Tamil/English subtitles, audio mixing, RenderQA verification, Critic evaluation, and Section 20 AWAITING_REVIEW ZIP export package.",
    )
    async def operator_assemble_mission_video(
        mission_id: str,
        bgm_path: Optional[str] = None,
        burn_subtitles: bool = True,
        auto_tts_dialogue: bool = False,
        verify_genuine_motion: bool = True,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_write(
            tool_name="operator_assemble_mission_video",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_ASSEMBLED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=lambda service, client, _t: ProductionMissionService(service.db).assemble_and_verify_render(
                mission_id=mission_id,
                bgm_path=bgm_path,
                burn_subtitles=burn_subtitles,
                auto_tts_dialogue=auto_tts_dialogue,
                verify_genuine_motion=verify_genuine_motion,
                actor=client.client_name,
            ),
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_complete_mission",
        description="Marks a mission COMPLETED strictly only after verifying all scenes imported, final RenderQA passed, ApprovalRequest created, and export ZIP package exists on disk.",
    )
    async def operator_complete_mission(
        mission_id: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        def _complete(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            svc = ProductionMissionService(service.db)
            m = svc.complete_mission(mission_id=mission_id, actor=client.client_name)
            return svc.build_dashboard_snapshot(m.id, project_id=m.project_id)

        return execute_operator_write(
            tool_name="operator_complete_mission",
            required_scope="operator:missions:write",
            action_name="OPERATOR_MISSION_COMPLETED",
            resource_type="PRODUCTION_MISSION",
            resource_id=mission_id,
            handler=_complete,
            auth_token=auth_token,
            ctx=ctx,
        )

    # =========================================================================
    # UNIVERSAL CONNECTORS HUB OPERATOR TOOLS
    # =========================================================================

    @server.tool(
        name="operator_list_connectors",
        description="Lists all external service connectors (MCP, OpenAPI REST, Custom HTTP, Webhooks, Local Tools) configured in the Universal Connectors Hub.",
    )
    async def operator_list_connectors(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        from backend.app.modules.connectors.service import UniversalConnectorService

        def _list(service: CreatorBridgeService, _c: BridgeClient, _t: BridgeClientToken) -> List[Dict[str, Any]]:
            return UniversalConnectorService.list_connectors(service.db)

        return execute_operator_read(
            tool_name="operator_list_connectors",
            required_scope="operator:read",
            handler=_list,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_get_connector_details",
        description="Retrieves configuration, health status, and full tool capability manifest for a connector.",
    )
    async def operator_get_connector_details(
        connector_id: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        from backend.app.modules.connectors.service import UniversalConnectorService

        def _details(service: CreatorBridgeService, _c: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            res = UniversalConnectorService.get_connector(connector_id, service.db)
            if not res:
                raise DocumentNotFoundError(f"Connector '{connector_id}' not found.")
            return res

        return execute_operator_read(
            tool_name="operator_get_connector_details",
            required_scope="operator:read",
            handler=_details,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_discover_connector_tools",
        description="Triggers capability discovery on a connector to register new tools and input schemas into the Dynamic Tool Registry.",
    )
    async def operator_discover_connector_tools(
        connector_id: str,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        from backend.app.modules.connectors.service import UniversalConnectorService

        def _discover(service: CreatorBridgeService, _c: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            tools = asyncio.run(UniversalConnectorService.discover_tools(connector_id, service.db))
            return {"connector_id": connector_id, "discovered_count": len(tools), "tools": [t.tool_id for t in tools]}

        return execute_operator_write(
            tool_name="operator_discover_connector_tools",
            required_scope="operator:write",
            action_name="OPERATOR_CONNECTOR_DISCOVERED",
            resource_type="CONNECTOR",
            resource_id=connector_id,
            handler=_discover,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_search_brain_tools",
        description="Searches all available external tools in the Dynamic Tool Registry by natural-language intent for Creator Brain capability selection.",
    )
    async def operator_search_brain_tools(
        intent: str,
        limit: int = 5,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        from backend.app.modules.connectors.registry import global_dynamic_tool_registry

        def _search(service: CreatorBridgeService, _c: BridgeClient, _t: BridgeClientToken) -> List[Dict[str, Any]]:
            return global_dynamic_tool_registry.search_tools(intent=intent, db=service.db, limit=limit)

        return execute_operator_read(
            tool_name="operator_search_brain_tools",
            required_scope="operator:read",
            handler=_search,
            auth_token=auth_token,
            ctx=ctx,
        )

    @server.tool(
        name="operator_execute_connector_tool",
        description="Executes an authorized connected tool through the secure execution gateway with risk policy checks and secret redaction.",
    )
    async def operator_execute_connector_tool(
        tool_id: str,
        parameters_json: str = "{}",
        is_owner_authorized: bool = False,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        from backend.app.modules.connectors.gateway import ConnectorExecutionGateway

        def _exec(service: CreatorBridgeService, client: BridgeClient, _t: BridgeClientToken) -> Dict[str, Any]:
            try:
                params = json.loads(parameters_json)
            except Exception:
                params = {}
            res = asyncio.run(
                ConnectorExecutionGateway.execute_tool(
                    tool_id=tool_id,
                    parameters=params,
                    initiated_by=client.client_name,
                    is_owner_authorized=is_owner_authorized,
                    db=service.db,
                )
            )
            return {
                "tool_id": tool_id,
                "success": res.success,
                "result": res.result_data,
                "duration_ms": res.duration_ms,
                "error_message": res.error_message,
            }

        return execute_operator_write(
            tool_name="operator_execute_connector_tool",
            required_scope="operator:write",
            action_name="OPERATOR_CONNECTOR_TOOL_EXECUTED",
            resource_type="CONNECTOR_CAPABILITY",
            resource_id=tool_id,
            handler=_exec,
            auth_token=auth_token,
            ctx=ctx,
        )

    return server


async def run_stdio_server():
    """Runs the official MCP server on standard input/output for Antigravity."""
    server = create_bridge_mcp_server()
    await server.run_stdio_async()


if __name__ == "__main__":
    asyncio.run(run_stdio_server())
