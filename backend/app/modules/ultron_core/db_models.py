"""
ULTRON Stage 6: Database Models
SQLAlchemy tables for UltronTask, UltronObjective, UltronTaskCheckpoint,
and the permanent Ultron Build Progression Simulator.
"""

import datetime
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class UltronTask(Base):
    """Central Task Lifecycle Record managed by UltronCore."""
    __tablename__ = "ultron_tasks"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    parent_task_id = Column(String(50), nullable=True, index=True)
    user_objective = Column(Text, nullable=False)
    normalized_definition = Column(Text, nullable=True)
    status = Column(String(30), default="CREATED", nullable=False, index=True)
    priority = Column(String(20), default="NORMAL", nullable=False)
    current_step = Column(String(100), nullable=True)
    selected_model = Column(String(100), nullable=True)
    selected_skills = Column(JSON, default=list, nullable=False)
    selected_connectors = Column(JSON, default=list, nullable=False)
    approval_references = Column(JSON, default=list, nullable=False)
    execution_results = Column(JSON, default=list, nullable=False)
    errors = Column(JSON, default=list, nullable=False)
    recovery_attempts = Column(Integer, default=0, nullable=False)
    verification_evidence = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class UltronObjective(Base):
    """Structured objective derived from user request."""
    __tablename__ = "ultron_objectives"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    task_id = Column(String(50), ForeignKey("ultron_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    objective_text = Column(Text, nullable=False)
    expected_result = Column(Text, nullable=True)
    constraints = Column(JSON, default=list, nullable=False)
    dependencies = Column(JSON, default=list, nullable=False)
    status = Column(String(30), default="ACTIVE", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class UltronTaskCheckpoint(Base):
    """State snapshots for task pause, resume, and crash recovery."""
    __tablename__ = "ultron_task_checkpoints"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    task_id = Column(String(50), ForeignKey("ultron_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    checkpoint_data = Column(JSON, nullable=False)
    step_name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class UltronBuildStage(Base):
    """Permanent Roadmap Stages (01 to 14) for the Build Progression Simulator."""
    __tablename__ = "ultron_build_stages"

    id = Column(String(50), primary_key=True)  # e.g. "stage_01", "stage_06"
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    stage_number = Column(Integer, nullable=False, index=True)
    status = Column(String(30), default="NOT_STARTED", nullable=False)  # NOT_STARTED, IN_PROGRESS, COMPLETED, FAILED, BLOCKED
    completion_pct = Column(Integer, default=0, nullable=False)
    evidence = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class UltronBuildComponent(Base):
    """Individual subcomponents within each Stage."""
    __tablename__ = "ultron_build_components"

    id = Column(String(100), primary_key=True)  # e.g. "stage_06_core_service"
    stage_id = Column(String(50), ForeignKey("ultron_build_stages.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(30), default="IDLE", nullable=False)  # IDLE, ACTIVE, DONE, ERROR, FALLBACK
    file_path = Column(String(255), nullable=True)
    test_reference = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class UltronBuildDependency(Base):
    """Dependency relations between build components for visual animated lines."""
    __tablename__ = "ultron_build_dependencies"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    from_component_id = Column(String(100), ForeignKey("ultron_build_components.id", ondelete="CASCADE"), nullable=False)
    to_component_id = Column(String(100), ForeignKey("ultron_build_components.id", ondelete="CASCADE"), nullable=False)
    dependency_type = Column(String(30), default="REQUIRES", nullable=False)


class UltronBuildEvent(Base):
    """Immutable Event Ledger tracking live telemetry, tests, and build progress."""
    __tablename__ = "ultron_build_events"

    id = Column(String(50), primary_key=True, default=generate_uuid)
    stage_id = Column(String(50), ForeignKey("ultron_build_stages.id", ondelete="CASCADE"), nullable=False, index=True)
    component_id = Column(String(100), ForeignKey("ultron_build_components.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type = Column(String(50), nullable=False)  # INSPECTION, IMPLEMENTATION, TESTING, etc.
    state = Column(String(30), nullable=False)  # IDLE, ACTIVE, DONE, ERROR, FALLBACK
    message = Column(Text, nullable=False)
    source = Column(String(30), default="SYSTEM", nullable=False)  # TELEMETRY, TEST, GIT, MANUAL, DEMO
    file_ref = Column(String(255), nullable=True)
    error_ref = Column(String(255), nullable=True)
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
