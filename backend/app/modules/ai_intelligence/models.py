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


class ModelProviderRecord(Base):
    """Configured AI model provider service (OpenAI, Gemini, Anthropic, Ollama, LM Studio)."""
    __tablename__ = "model_providers"

    id = Column(String(50), primary_key=True)
    display_name = Column(String(100), nullable=False)
    provider_type = Column(String(50), nullable=False, index=True)
    base_url = Column(String(255), nullable=True)
    encrypted_credentials = Column(Text, nullable=True)  # Fernet-encrypted JSON payload
    is_enabled = Column(Boolean, default=True, nullable=False)
    health_status = Column(String(30), default="HEALTHY", nullable=False)
    consecutive_failures = Column(Integer, default=0, nullable=False)
    last_health_check_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    models = relationship("ModelRegistrationRecord", back_populates="provider", cascade="all, delete-orphan")


class ModelRegistrationRecord(Base):
    """Specific model registered under a provider with verified capabilities and constraints."""
    __tablename__ = "model_registrations"

    id = Column(String(100), primary_key=True)  # e.g. "gpt-4o", "claude-3-5-sonnet", "qwen2.5-coder:7b"
    provider_id = Column(String(50), ForeignKey("model_providers.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name = Column(String(100), nullable=False)
    is_local = Column(Boolean, default=False, nullable=False)
    context_window = Column(Integer, default=8192, nullable=False)
    modalities_json = Column(JSON, default=lambda: ["text"], nullable=False)
    capabilities_json = Column(JSON, default=dict, nullable=False)
    pricing_json = Column(JSON, default=dict, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    default_profiles_json = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    provider = relationship("ModelProviderRecord", back_populates="models")


class ModelRoutingProfileRecord(Base):
    """Dynamic task-profile routing policies (FAST, REASONING, CODING, VISION, LOCAL_PRIVATE, etc.)."""
    __tablename__ = "model_routing_profiles"

    profile_name = Column(String(50), primary_key=True)
    primary_model_id = Column(String(100), nullable=False)
    fallback_model_ids_json = Column(JSON, default=list, nullable=False)  # Ordered cascade
    description = Column(Text, nullable=True)
    constraints_json = Column(JSON, default=dict, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class ModelUsageAuditRecord(Base):
    """Operational audit log for token usage, latency, cost accounting, and fallback tracking."""
    __tablename__ = "model_usage_audits"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(100), nullable=True, index=True)
    provider_id = Column(String(50), nullable=False, index=True)
    model_id = Column(String(100), nullable=False, index=True)
    task_profile = Column(String(50), nullable=False, index=True)
    prompt_tokens = Column(Integer, default=0, nullable=False)
    completion_tokens = Column(Integer, default=0, nullable=False)
    total_tokens = Column(Integer, default=0, nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    estimated_cost_usd = Column(Float, default=0.0, nullable=False)
    status = Column(String(30), default="SUCCESS", nullable=False)  # SUCCESS, FAILED, FALLBACK
    is_fallback = Column(Boolean, default=False, nullable=False)
    fallback_from_model = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
