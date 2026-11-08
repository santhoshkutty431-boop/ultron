"""
CREATOR OS — Official MCP SDK Adapter (mcp==2.3.0)
Exposes Creator Bridge capabilities via the official Model Context Protocol SDK (MCPServer):
  - Stdio transport for local Antigravity coding agent.
  - Streamable HTTP transport readiness for remote ChatGPT clients.
  - Delegates 100% of business logic directly to CreatorBridgeService.
"""

import asyncio
import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
import mcp.types as types

from backend.app.db.models import BridgeClient, BridgeClientToken
from backend.app.db.session import SessionLocal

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


def resolve_auth_context(
    service: CreatorBridgeService,
    auth_token: Optional[str] = None,
    ctx: Optional[Context] = None,
) -> Tuple[BridgeClient, BridgeClientToken]:
    """
    Extracts authentication token from explicit parameter, HTTP headers via Context,
    or local agent environment variable CREATOR_BRIDGE_TOKEN.
    """
    token_to_verify = auth_token

    if not token_to_verify and ctx and ctx.headers:
        auth_header = ctx.headers.get("authorization") or ctx.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token_to_verify = auth_header.split("Bearer ", 1)[1].strip()

    if not token_to_verify:
        token_to_verify = os.environ.get("CREATOR_BRIDGE_TOKEN")

    if not token_to_verify:
        raise ToolError(
            "Authentication failed: No bridge token provided. Pass auth_token argument, "
            "Authorization Bearer header, or set CREATOR_BRIDGE_TOKEN environment variable."
        )

    try:
        return service.authenticate_token(token_to_verify)
    except BridgeError as e:
        raise ToolError(f"Authentication failed: {str(e)}")


def create_bridge_mcp_server(
    service_factory: Optional[Callable[[], CreatorBridgeService]] = None,
) -> MCPServer:
    """
    Constructs and configures the official MCP Server (MCPServer) with all Creator Bridge tools.
    """
    server = MCPServer("creator-os-bridge")

    def get_service() -> CreatorBridgeService:
        if service_factory:
            return service_factory()
        db = SessionLocal()
        return CreatorBridgeService(db)

    @server.tool(
        name="bridge_get_project_status",
        description="Returns real-time Creator OS project health, test inventory, Git commit, and provider configuration status.",
    )
    async def bridge_get_project_status(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        service = get_service()
        client, token = resolve_auth_context(service, auth_token, ctx)
        try:
            res = service.get_project_status(client)
            res["timestamp"] = res["timestamp"].isoformat()
            return json.dumps(res, indent=2)
        except BridgeError as e:
            raise ToolError(f"bridge_get_project_status failed: {str(e)}")

    @server.tool(
        name="bridge_list_checkpoints",
        description="Returns verified milestone release checkpoints and baseline commits.",
    )
    async def bridge_list_checkpoints(
        auth_token: Optional[str] = None,
        ctx: Optional[Context] = None,
    ) -> str:
        service = get_service()
        client, token = resolve_auth_context(service, auth_token, ctx)
        try:
            res = service.get_checkpoints(client)
            return json.dumps(res, indent=2)
        except BridgeError as e:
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
        service = get_service()
        client, token = resolve_auth_context(service, auth_token, ctx)
        try:
            res = service.read_documentation(client, document_name)
            return res["content"]
        except BridgeError as e:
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
        service = get_service()
        client, token = resolve_auth_context(service, auth_token, ctx)
        try:
            tasks, total = service.list_tasks(
                client,
                status=status,
                priority=priority,
                assigned_to_client_id=assigned_to_client_id,
                limit=limit,
                offset=offset,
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
        client, token = resolve_auth_context(service, auth_token, ctx)
        try:
            task = service.heartbeat_task(client, task_id, lease_minutes)
            return json.dumps({

                "task_id": task.id,
                "task_number": task.task_number,
                "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None,
                "version": task.version,
            }, indent=2)
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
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
        service = get_service()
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
        except BridgeError as e:
            raise ToolError(f"bridge_propose_approval failed: {str(e)}")

    return server


async def run_stdio_server():
    """Runs the official MCP server on standard input/output for Antigravity."""
    server = create_bridge_mcp_server()
    await server.run_stdio_async()


if __name__ == "__main__":
    asyncio.run(run_stdio_server())
