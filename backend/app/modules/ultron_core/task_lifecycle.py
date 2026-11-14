"""
ULTRON Stage 6: Task Lifecycle & State Management
Enforces strict 16-state task lifecycle transitions, persistence, checkpoints, pause, resume, cancel, and recovery.
"""

import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.ultron_core.db_models import UltronTask, UltronTaskCheckpoint, utc_now
from backend.app.modules.ultron_core.schemas import TaskStatus, TaskPriority, ErrorCategory


class TaskLifecycle:
    """Controls lifecycle transitions and state persistence for all ULTRON tasks."""

    ALLOWED_TRANSITIONS = {
        TaskStatus.CREATED: {TaskStatus.UNDERSTANDING, TaskStatus.CANCELLED},
        TaskStatus.UNDERSTANDING: {
            TaskStatus.ASSESSING,
            TaskStatus.COMPLETED,  # Allowed for simple direct-response queries
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.ASSESSING: {
            TaskStatus.SEARCHING_SKILLS,
            TaskStatus.PLANNING,
            TaskStatus.WAITING_APPROVAL,
            TaskStatus.BLOCKED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.SEARCHING_SKILLS: {
            TaskStatus.LOADING_CONTEXT,
            TaskStatus.DISCOVERING_TOOLS,
            TaskStatus.PLANNING,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.LOADING_CONTEXT: {
            TaskStatus.DISCOVERING_TOOLS,
            TaskStatus.PLANNING,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.DISCOVERING_TOOLS: {
            TaskStatus.PLANNING,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.PLANNING: {
            TaskStatus.WAITING_APPROVAL,
            TaskStatus.EXECUTING,
            TaskStatus.BLOCKED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.WAITING_APPROVAL: {
            TaskStatus.EXECUTING,
            TaskStatus.BLOCKED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.EXECUTING: {
            TaskStatus.OBSERVING,
            TaskStatus.EVALUATING,
            TaskStatus.RETRYING,
            TaskStatus.BLOCKED,
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.OBSERVING: {
            TaskStatus.EVALUATING,
            TaskStatus.RETRYING,
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.EVALUATING: {
            TaskStatus.RETRYING,
            TaskStatus.PLANNING,
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.RETRYING: {
            TaskStatus.EXECUTING,
            TaskStatus.PLANNING,
            TaskStatus.BLOCKED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.BLOCKED: {
            TaskStatus.EXECUTING,
            TaskStatus.PLANNING,
            TaskStatus.UNDERSTANDING,
            TaskStatus.CANCELLED,
        },
        TaskStatus.COMPLETED: set(),  # Terminal state
        TaskStatus.FAILED: {TaskStatus.RETRYING, TaskStatus.CANCELLED},
        TaskStatus.CANCELLED: set(),  # Terminal state
    }

    def create_task(
        self,
        user_objective: str,
        priority: str = "NORMAL",
        parent_task_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> UltronTask:
        task = UltronTask(
            user_objective=user_objective,
            priority=priority,
            parent_task_id=parent_task_id,
            status=TaskStatus.CREATED.value,
            selected_skills=[],
            selected_connectors=[],
            approval_references=[],
            execution_results=[],
            errors=[],
            recovery_attempts=0,
        )
        if db:
            db.add(task)
            db.commit()
            db.refresh(task)
        return task

    def transition(
        self,
        task_id: str,
        new_status: TaskStatus,
        step: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> UltronTask:
        if not db:
            raise ValueError("Database session required for task transition")

        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task:
            raise ValueError(f"Task {task_id} not found")

        current_enum = TaskStatus(task.status)
        target_enum = TaskStatus(new_status) if isinstance(new_status, str) else new_status

        # Validate transition
        allowed = self.ALLOWED_TRANSITIONS.get(current_enum, set())
        if target_enum not in allowed and target_enum != current_enum:
            raise ValueError(
                f"Invalid lifecycle transition: Cannot transition from {current_enum.value} to {target_enum.value}. "
                f"Allowed transitions: {[s.value for s in allowed]}"
            )

        task.status = target_enum.value
        if step:
            task.current_step = step
        task.updated_at = utc_now()
        db.commit()
        db.refresh(task)
        return task

    def checkpoint(
        self,
        task_id: str,
        step_name: str,
        data: Dict[str, Any],
        db: Optional[Session] = None,
    ) -> UltronTaskCheckpoint:
        if not db:
            raise ValueError("Database session required for checkpointing")

        cp = UltronTaskCheckpoint(
            task_id=task_id,
            step_name=step_name,
            checkpoint_data=data,
        )
        db.add(cp)
        db.commit()
        db.refresh(cp)
        return cp

    def restore_checkpoint(
        self,
        task_id: str,
        db: Optional[Session] = None,
    ) -> Optional[UltronTaskCheckpoint]:
        if not db:
            raise ValueError("Database session required for restoring checkpoint")

        return (
            db.query(UltronTaskCheckpoint)
            .filter(UltronTaskCheckpoint.task_id == task_id)
            .order_by(UltronTaskCheckpoint.created_at.desc())
            .first()
        )

    def pause(self, task_id: str, db: Optional[Session] = None) -> bool:
        if not db:
            return False
        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task or task.status in [TaskStatus.COMPLETED.value, TaskStatus.CANCELLED.value]:
            return False
        task.status = TaskStatus.BLOCKED.value
        task.current_step = "PAUSED_BY_USER"
        task.updated_at = utc_now()
        db.commit()
        return True

    def resume(self, task_id: str, db: Optional[Session] = None) -> bool:
        if not db:
            return False
        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task or task.status != TaskStatus.BLOCKED.value:
            return False
        task.status = TaskStatus.PLANNING.value
        task.current_step = "RESUMED"
        task.updated_at = utc_now()
        db.commit()
        return True

    def cancel(self, task_id: str, db: Optional[Session] = None) -> bool:
        if not db:
            return False
        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task or task.status in [TaskStatus.COMPLETED.value, TaskStatus.CANCELLED.value]:
            return False
        task.status = TaskStatus.CANCELLED.value
        task.current_step = "CANCELLED_BY_OPERATOR"
        task.updated_at = utc_now()
        db.commit()
        return True

    def get_task(self, task_id: str, db: Optional[Session] = None) -> Optional[UltronTask]:
        if not db:
            return None
        return db.query(UltronTask).filter(UltronTask.id == task_id).first()

    def list_tasks(
        self,
        status_filter: Optional[str] = None,
        limit: int = 50,
        db: Optional[Session] = None,
    ) -> List[UltronTask]:
        if not db:
            return []
        query = db.query(UltronTask)
        if status_filter:
            query = query.filter(UltronTask.status == status_filter)
        return query.order_by(UltronTask.created_at.desc()).limit(limit).all()

    def record_error(
        self,
        task_id: str,
        category: str,
        message: str,
        db: Optional[Session] = None,
    ) -> None:
        if not db:
            return
        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task:
            return
        errors = list(task.errors or [])
        errors.append({
            "category": category,
            "message": message,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        })
        task.errors = errors
        task.recovery_attempts = (task.recovery_attempts or 0) + 1
        task.updated_at = utc_now()
        db.commit()

    def record_result(
        self,
        task_id: str,
        result: Dict[str, Any],
        db: Optional[Session] = None,
    ) -> None:
        if not db:
            return
        task = db.query(UltronTask).filter(UltronTask.id == task_id).first()
        if not task:
            return
        results = list(task.execution_results or [])
        results.append(result)
        task.execution_results = results
        task.updated_at = utc_now()
        db.commit()
