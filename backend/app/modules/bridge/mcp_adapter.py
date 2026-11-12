"""
CREATOR OS — Official Unified Operator MCP Server (mcp==2.3.0)
Exposes the unified 'creator-os-operator' MCP server via the official Model Context Protocol SDK (MCPServer):
  - Stdio transport for local Antigravity operator connection.
  - Streamable HTTP transport for remote clients.
  - Preserves all 12 Creator Bridge coordination tools alongside read-only platform operator tools.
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
from backend.app.modules.bridge.service import CreatorBridgeService
from backend.app.modules.monitoring.system_monitor import SystemMonitor
from backend.app.modules.projects.service import ProjectService
from backend.app.modules.rendering.job_service import RenderJobService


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

    def execute_operator_read(
        *,
        tool_name: str,
        required_scope: str,
        action_name: str,
        resource_type: str,
        handler: Callable[[CreatorBridgeService, BridgeClient, BridgeClientToken], Any],
        resource_id: Optional[str] = None,
        audit_details: Optional[Dict[str, Any]] = None,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        """Shared auth, RBAC, domain delegation, error mapping, and audit wrapper for operator tools."""
        with open_service() as service:
            client, token = resolve_auth_context(service, auth_token, ctx)
            try:
                service.check_permission(client, token, required_scope)
                payload = handler(service, client, token)
                service.log_audit(
                    client_id=client.id,
                    client_role=client.client_role,
                    action=action_name,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    details=audit_details or {"tool": tool_name},
                )
                return json.dumps(payload, indent=2)
            except (BridgeError, ValueError) as e:
                raise ToolError(f"{tool_name} failed: {str(e)}")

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
        limit: int = 50,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_creator_projects",
            required_scope="operator:projects:read",
            action_name="OPERATOR_PROJECTS_READ",
            resource_type="CREATOR_PROJECT",
            audit_details={"status": status, "limit": limit},
            handler=lambda service, client, token: {
                "projects": ProjectService(service.db).list_projects_summary(status=status, limit=limit)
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
        description="Inspects Temporal server reachability, task queue status, and recent durable workflow executions.",
    )
    async def operator_get_workflow_status(
        limit: int = 20,
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_get_workflow_status",
            required_scope="operator:workflows:read",
            action_name="OPERATOR_WORKFLOWS_READ",
            resource_type="TEMPORAL_WORKFLOW",
            audit_details={"limit": limit},
            handler=lambda service, client, token: SystemMonitor(service.db).get_workflow_overview(
                service.db,
                limit=limit,
            ),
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
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        return execute_operator_read(
            tool_name="operator_list_allowed_media",
            required_scope="operator:fs:read",
            action_name="OPERATOR_MEDIA_DIR_LIST",
            resource_type="ALLOWED_MEDIA_DIR",
            audit_details={"directory": directory, "limit": limit},
            handler=lambda service, client, token: SafeMediaDirectoryRegistry().list_media_files(
                directory=directory,
                limit=limit,
            ),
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
