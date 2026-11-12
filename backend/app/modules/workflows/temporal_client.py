"""
CREATOR OS — Durable Temporal Workflow Client & Poller Inspector
Provides unified, non-blocking workflow dispatch, deduplication via deterministic
workflow IDs, live worker poller verification, and honest STOPPED/UNAVAILABLE reporting.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
from typing import Any, Dict, Optional

from temporalio.api.enums.v1 import TaskQueueType
from temporalio.api.taskqueue.v1 import TaskQueue
from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest
from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from backend.app.core.config import settings
from backend.app.core.health_probes import probe_temporal_server
from backend.app.core.logging import get_logger

logger = get_logger("creator_os.workflows.temporal_client")

DEFAULT_TASK_QUEUE = "creator-os-tasks"


class TemporalUnavailableError(RuntimeError):
    """Raised honestly when Temporal server or required worker pollers are unavailable."""

    def __init__(self, message: str, error_code: str = "TEMPORAL_UNAVAILABLE"):
        super().__init__(message)
        self.error_code = error_code


def get_default_task_queue() -> str:
    return os.environ.get("CREATOR_OS_TASK_QUEUE", DEFAULT_TASK_QUEUE)


def _run_coro_sync(coro):
    """Runs an async coroutine safely whether or not an event loop is already active."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(asyncio.run, coro)
        return future.result()


class TemporalWorkflowService:
    """
    Shared Temporal dispatch & inspection layer used by REST API endpoints,
    domain services, SystemMonitor, and the unified 'creator-os-operator' MCP server.
    """

    def __init__(
        self,
        address: Optional[str] = None,
        namespace: Optional[str] = None,
        task_queue: Optional[str] = None,
    ):
        self.address = address or settings.TEMPORAL_ADDRESS
        self.namespace = namespace or settings.TEMPORAL_NAMESPACE
        self.task_queue = task_queue or get_default_task_queue()

    async def probe_connectivity_async(
        self,
        task_queue: Optional[str] = None,
        timeout: float = 1.5,
        check_worker: bool = True,
    ) -> Dict[str, Any]:
        """
        Checks TCP reachability first, then optionally inspects active Temporal pollers
        for the configured task queue.
        """
        target_queue = task_queue or self.task_queue
        tcp_probe = probe_temporal_server(
            temporal_address=self.address,
            namespace=self.namespace,
            timeout=min(timeout, 0.6),
        )
        result: Dict[str, Any] = {
            **tcp_probe,
            "task_queue": target_queue,
            "worker_online": False,
            "workflow_pollers": 0,
            "activity_pollers": 0,
        }
        if not tcp_probe.get("reachable"):
            return result

        if not check_worker:
            return result

        try:
            client = await asyncio.wait_for(
                Client.connect(self.address, namespace=self.namespace),
                timeout=timeout,
            )
            wf_desc = await asyncio.wait_for(
                client.workflow_service.describe_task_queue(
                    DescribeTaskQueueRequest(
                        namespace=self.namespace,
                        task_queue=TaskQueue(name=target_queue),
                        task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_WORKFLOW,
                    )
                ),
                timeout=timeout,
            )
            act_desc = await asyncio.wait_for(
                client.workflow_service.describe_task_queue(
                    DescribeTaskQueueRequest(
                        namespace=self.namespace,
                        task_queue=TaskQueue(name=target_queue),
                        task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_ACTIVITY,
                    )
                ),
                timeout=timeout,
            )
            wf_pollers = len(getattr(wf_desc, "pollers", []) or [])
            act_pollers = len(getattr(act_desc, "pollers", []) or [])
            result["workflow_pollers"] = wf_pollers
            result["activity_pollers"] = act_pollers
            result["worker_online"] = wf_pollers > 0 and act_pollers > 0
        except Exception as exc:
            result["worker_probe_error"] = str(exc)

        return result

    def probe_connectivity(
        self,
        task_queue: Optional[str] = None,
        timeout: float = 1.5,
        check_worker: bool = True,
    ) -> Dict[str, Any]:
        return _run_coro_sync(
            self.probe_connectivity_async(
                task_queue=task_queue,
                timeout=timeout,
                check_worker=check_worker,
            )
        )

    async def start_workflow_async(
        self,
        workflow_name: str,
        payload: Dict[str, Any],
        workflow_id: str,
        task_queue: Optional[str] = None,
        require_worker: bool = False,
        id_reuse_policy: WorkflowIDReusePolicy = WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        timeout: float = 3.0,
    ) -> Dict[str, Any]:
        """
        Dispatches a Temporal workflow without executing heavy work inside the caller.
        Raises TemporalUnavailableError when Temporal server is stopped or unreachable.
        Deduplicates gracefully if workflow_id is already running.
        """
        target_queue = task_queue or self.task_queue
        probe = await self.probe_connectivity_async(
            task_queue=target_queue,
            timeout=min(timeout, 1.5),
            check_worker=require_worker,
        )
        if not probe.get("reachable"):
            raise TemporalUnavailableError(
                f"Temporal server is unavailable at {self.address} (status={probe.get('status')}). "
                "Start Temporal server + worker via scripts/creator_os_dev.py.",
                error_code="TEMPORAL_UNAVAILABLE",
            )
        if require_worker and not probe.get("worker_online"):
            raise TemporalUnavailableError(
                f"Temporal server is up at {self.address}, but no active worker is polling "
                f"task queue '{target_queue}'. Start workers/worker.py.",
                error_code="TEMPORAL_WORKER_UNAVAILABLE",
            )

        try:
            client = await asyncio.wait_for(
                Client.connect(self.address, namespace=self.namespace),
                timeout=timeout,
            )
            handle = await asyncio.wait_for(
                client.start_workflow(
                    workflow_name,
                    payload,
                    id=workflow_id,
                    task_queue=target_queue,
                    id_reuse_policy=id_reuse_policy,
                ),
                timeout=timeout,
            )
            return {
                "status": "QUEUED",
                "deduplicated": False,
                "workflow_name": workflow_name,
                "workflow_id": handle.id,
                "run_id": handle.first_execution_run_id or handle.result_run_id,
                "task_queue": target_queue,
            }
        except WorkflowAlreadyStartedError:
            try:
                client = await asyncio.wait_for(
                    Client.connect(self.address, namespace=self.namespace),
                    timeout=timeout,
                )
                handle = client.get_workflow_handle(workflow_id)
                desc = await asyncio.wait_for(handle.describe(), timeout=timeout)
                run_id = getattr(desc, "run_id", None)
                wf_status = getattr(desc.status, "name", str(desc.status)) if getattr(desc, "status", None) else "RUNNING"
            except Exception:
                run_id = None
                wf_status = "RUNNING"
            return {
                "status": wf_status,
                "deduplicated": True,
                "workflow_name": workflow_name,
                "workflow_id": workflow_id,
                "run_id": run_id,
                "task_queue": target_queue,
            }
        except TemporalUnavailableError:
            raise
        except Exception as exc:
            raise TemporalUnavailableError(
                f"Failed to dispatch Temporal workflow '{workflow_name}' ({workflow_id}): {exc}",
                error_code="TEMPORAL_DISPATCH_FAILED",
            ) from exc

    def start_workflow(
        self,
        workflow_name: str,
        payload: Dict[str, Any],
        workflow_id: str,
        task_queue: Optional[str] = None,
        require_worker: bool = False,
        id_reuse_policy: WorkflowIDReusePolicy = WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        timeout: float = 3.0,
    ) -> Dict[str, Any]:
        return _run_coro_sync(
            self.start_workflow_async(
                workflow_name=workflow_name,
                payload=payload,
                workflow_id=workflow_id,
                task_queue=task_queue,
                require_worker=require_worker,
                id_reuse_policy=id_reuse_policy,
                timeout=timeout,
            )
        )

    async def describe_workflow_async(self, workflow_id: str, timeout: float = 2.0) -> Dict[str, Any]:
        probe = await self.probe_connectivity_async(timeout=min(timeout, 0.8), check_worker=False)
        if not probe.get("reachable"):
            return {"workflow_id": workflow_id, "reachable": False, "status": "TEMPORAL_UNAVAILABLE"}

        try:
            client = await asyncio.wait_for(
                Client.connect(self.address, namespace=self.namespace),
                timeout=timeout,
            )
            handle = client.get_workflow_handle(workflow_id)
            desc = await asyncio.wait_for(handle.describe(), timeout=timeout)
            status_obj = getattr(desc, "status", None)
            status_name = getattr(status_obj, "name", str(status_obj)) if status_obj else "UNKNOWN"
            return {
                "workflow_id": workflow_id,
                "reachable": True,
                "run_id": getattr(desc, "run_id", None),
                "status": status_name,
                "start_time": desc.start_time.isoformat() if getattr(desc, "start_time", None) else None,
                "close_time": desc.close_time.isoformat() if getattr(desc, "close_time", None) else None,
            }
        except Exception as exc:
            return {"workflow_id": workflow_id, "reachable": True, "status": "UNKNOWN", "error": str(exc)}

    def describe_workflow(self, workflow_id: str, timeout: float = 2.0) -> Dict[str, Any]:
        return _run_coro_sync(self.describe_workflow_async(workflow_id=workflow_id, timeout=timeout))
