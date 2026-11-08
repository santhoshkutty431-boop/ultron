"""
CREATOR OS — Official MCP SDK Adapter (mcp==2.3.0)
Exposes Creator Bridge capabilities via the official Model Context Protocol SDK (MCPServer):
  - Stdio transport for local Antigravity coding agent.
  - Streamable HTTP transport readiness for remote ChatGPT clients.
  - Delegates 100% of business logic directly to CreatorBridgeService.
"""

import asyncio
import json
from typing import Any, Callable, Dict, List, Optional

from mcp.server.mcpserver import MCPServer
import mcp.types as types

from backend.app.db.session import SessionLocal
from backend.app.modules.bridge.schemas import (
    BridgeBlockerReportRequest,
    BridgeEvidenceSubmissionRequest,
    BridgeReviewSubmissionRequest,
    BridgeReviewVerdict,
    BridgeTaskClaimRequest,
    BridgeTaskCreateRequest,
    BridgeTaskPriority,
    BridgeTaskStatus,
)
from backend.app.modules.bridge.service import CreatorBridgeService


def create_bridge_mcp_server(
    service_factory: Optional[Callable[[], CreatorBridgeService]] = None,
) -> MCPServer:
    """
    Constructs and configures the official MCP Server (MCPServer) with all Creator Bridge tools.
    """
    server = MCPServer("creator-os-bridge")

    def get_service():
        if service_factory:
            return service_factory()
        db = SessionLocal()
        return CreatorBridgeService(db)

    @server.tool(
        name="bridge_get_project_status",
        description="Returns real-time Creator OS project health, test inventory, Git commit, and provider configuration status.",
    )
    async def bridge_get_project_status(auth_token: str) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        res = service.get_project_status(client)
        res["timestamp"] = res["timestamp"].isoformat()
        return json.dumps(res, indent=2)

    @server.tool(
        name="bridge_list_checkpoints",
        description="Returns verified milestone release checkpoints and baseline commits.",
    )
    async def bridge_list_checkpoints(auth_token: str) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        res = service.get_checkpoints(client)
        return json.dumps(res, indent=2)

    @server.tool(
        name="bridge_read_documentation",
        description="Safely reads whitelisted project documentation, ADRs, or architectural specifications.",
    )
    async def bridge_read_documentation(auth_token: str, document_name: str) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        res = service.read_documentation(client, document_name)
        return res["content"]

    @server.tool(
        name="bridge_list_tasks",
        description="Lists development tasks filtered by status or assigned client.",
    )
    async def bridge_list_tasks(auth_token: str, status: Optional[str] = None) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        tasks, total = service.list_tasks(client, status=status)
        task_dicts = [
            {
                "id": t.id,
                "task_number": t.task_number,
                "title": t.title,
                "status": t.status,
                "priority": t.priority,
                "version": t.version,
            }
            for t in tasks
        ]
        return json.dumps({"tasks": task_dicts, "total": total}, indent=2)

    @server.tool(
        name="bridge_create_task",
        description="Creates an implementation task or development proposal with idempotency protection.",
    )
    async def bridge_create_task(
        auth_token: str,
        title: str,
        description: str,
        priority: str = "MEDIUM",
        target_files: Optional[List[str]] = None,
        idempotency_key: Optional[str] = None,
    ) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        req = BridgeTaskCreateRequest(
            title=title,
            description=description,
            priority=BridgeTaskPriority(priority),
            target_files=target_files,
            idempotency_key=idempotency_key,
        )
        task = service.create_task(client, token, req)
        return json.dumps({
            "task_id": task.id,
            "task_number": task.task_number,
            "status": task.status,
            "version": task.version,
        }, indent=2)

    @server.tool(
        name="bridge_claim_task",
        description="Claims an ASSIGNED task for implementation, setting lease expiration and advancing version.",
    )
    async def bridge_claim_task(
        auth_token: str,
        task_id: str,
        lease_minutes: int = 30,
        expected_version: Optional[int] = None,
    ) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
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

    @server.tool(
        name="bridge_submit_evidence",
        description="Submits real Git commit hash, modified files, and test results upon completing a task.",
    )
    async def bridge_submit_evidence(
        auth_token: str,
        task_id: str,
        commit_hash: str,
        modified_files: List[str],
        tests_passed: int,
        tests_failed: int = 0,
        test_output_summary: Optional[str] = None,
    ) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        req = BridgeEvidenceSubmissionRequest(
            commit_hash=commit_hash,
            modified_files=modified_files,
            tests_passed=tests_passed,
            tests_failed=tests_failed,
            test_output_summary=test_output_summary,
        )
        evidence = service.submit_evidence(client, token, task_id, req)
        return json.dumps({
            "evidence_id": evidence.id,
            "task_id": evidence.task_id,
            "commit_hash": evidence.commit_hash,
            "verification_status": evidence.verification_status,
        }, indent=2)

    @server.tool(
        name="bridge_submit_review",
        description="Submits an independent strategic review verdict for a completed task (decoupled from Owner sign-off).",
    )
    async def bridge_submit_review(
        auth_token: str,
        task_id: str,
        verdict: str,
        review_comments: str,
    ) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
        req = BridgeReviewSubmissionRequest(
            verdict=BridgeReviewVerdict(verdict),
            review_comments=review_comments,
        )
        review = service.submit_review(client, token, task_id, req)
        return json.dumps({
            "review_id": review.id,
            "task_id": review.task_id,
            "verdict": review.verdict,
        }, indent=2)

    @server.tool(
        name="bridge_report_blocker",
        description="Reports a technical blocker or error trace, transitioning task to BLOCKED.",
    )
    async def bridge_report_blocker(
        auth_token: str,
        task_id: str,
        blocker_reason: str,
        error_trace: Optional[str] = None,
    ) -> str:
        service = get_service()
        client, token = service.authenticate_token(auth_token)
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

    return server


async def run_stdio_server():
    """Runs the official MCP server on standard input/output for Antigravity."""
    server = create_bridge_mcp_server()
    await server.run_stdio_async()


if __name__ == "__main__":
    asyncio.run(run_stdio_server())
