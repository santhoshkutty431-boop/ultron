import time
import uuid
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from backend.app.db.models import ExecutionTrace


class TraceRecorder:
    """Records execution traces with stable IDs and performance metrics."""

    def __init__(self, db: Session, trace_id: Optional[str] = None):
        self.db = db
        self.trace_id = trace_id or f"trace-{uuid.uuid4().hex[:12]}"

    def record(
        self,
        task_name: str,
        status: str,
        latency_ms: int = 0,
        provider_name: Optional[str] = None,
        model_version: Optional[str] = None,
        estimated_cost: float = 0.0,
        details: Optional[Dict[str, Any]] = None
    ) -> ExecutionTrace:
        trace = ExecutionTrace(
            trace_id=self.trace_id,
            task_name=task_name,
            provider_name=provider_name,
            model_version=model_version,
            status=status,
            latency_ms=latency_ms,
            estimated_cost=estimated_cost,
            details=details or {}
        )
        self.db.add(trace)
        self.db.commit()
        self.db.refresh(trace)
        return trace

    def get_traces_for_id(self) -> list[ExecutionTrace]:
        return (
            self.db.query(ExecutionTrace)
            .filter(ExecutionTrace.trace_id == self.trace_id)
            .order_by(ExecutionTrace.created_at.asc())
            .all()
        )
