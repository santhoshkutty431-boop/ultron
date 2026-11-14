import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import relationship
from backend.app.db.session import Base


def utc_now():
    return datetime.now(timezone.utc)


class Connector(Base):
    __tablename__ = "connectors"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False, index=True)
    display_name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    connector_type = Column(String(50), nullable=False, index=True)  # MCP, REST_OPENAPI, CUSTOM_HTTP, WEBHOOK, LOCAL_CLI, CUSTOM_SDK
    provider = Column(String(100), nullable=False, default="Custom")
    status = Column(String(50), nullable=False, default="NOT_CONFIGURED", index=True)  # NOT_CONFIGURED, CONNECTING, CONNECTED, AUTHENTICATION_REQUIRED, PERMISSION_REQUIRED, DEGRADED, ERROR, DISCONNECTED
    auth_type = Column(String(50), nullable=False, default="NONE")  # NONE, API_KEY, BEARER_TOKEN, BASIC, CUSTOM_HEADER, OAUTH2
    config_json = Column(JSON, nullable=False, default=dict)
    last_connected_at = Column(DateTime(timezone=True), nullable=True)
    last_health_check_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    capabilities = relationship("ConnectorCapability", back_populates="connector", cascade="all, delete-orphan")
    credentials = relationship("ConnectorCredential", back_populates="connector", cascade="all, delete-orphan")
    permissions = relationship("ConnectorPermission", back_populates="connector", cascade="all, delete-orphan")
    executions = relationship("ConnectorExecution", back_populates="connector", cascade="all, delete-orphan")
    audit_events = relationship("ConnectorAuditEvent", back_populates="connector", cascade="all, delete-orphan")


class ConnectorCredential(Base):
    __tablename__ = "connector_credentials"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    encrypted_data = Column(Text, nullable=False)  # Fernet encrypted payload
    key_version = Column(Integer, default=1, nullable=False)
    auth_type = Column(String(50), nullable=False, default="API_KEY")
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    connector = relationship("Connector", back_populates="credentials")


class ConnectorCapability(Base):
    __tablename__ = "connector_capabilities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    tool_id = Column(String(150), unique=True, nullable=False, index=True)  # namespaced e.g. "github.create_issue"
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    risk_level = Column(String(30), default="READ", nullable=False)  # READ, WRITE, DESTRUCTIVE, EXTERNAL_ACTION
    input_schema_json = Column(JSON, nullable=False, default=dict)
    output_schema_json = Column(JSON, nullable=True, default=dict)
    is_enabled = Column(Boolean, default=True, nullable=False)
    timeout_seconds = Column(Integer, default=30, nullable=False)
    rate_limit_per_minute = Column(Integer, default=60, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    connector = relationship("Connector", back_populates="capabilities")
    permissions = relationship("ConnectorPermission", back_populates="capability", cascade="all, delete-orphan")


class ConnectorPermission(Base):
    __tablename__ = "connector_permissions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    capability_id = Column(String(36), ForeignKey("connector_capabilities.id", ondelete="CASCADE"), nullable=True, index=True)
    permission_type = Column(String(50), default="READ_ONLY", nullable=False)  # READ_ONLY, READ_WRITE, ADMIN
    requires_approval = Column(Boolean, default=False, nullable=False)
    daily_execution_limit = Column(Integer, nullable=True)
    is_allowed = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    connector = relationship("Connector", back_populates="permissions")
    capability = relationship("ConnectorCapability", back_populates="permissions")


class ConnectorExecution(Base):
    __tablename__ = "connector_executions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    capability_id = Column(String(36), ForeignKey("connector_capabilities.id", ondelete="SET NULL"), nullable=True, index=True)
    tool_id = Column(String(150), nullable=False, index=True)
    initiated_by = Column(String(100), default="owner", nullable=False)  # owner, creator_brain, webhook, api_test
    input_summary_json = Column(JSON, nullable=False, default=dict)  # Redacted
    permission_decision = Column(String(50), default="ALLOWED", nullable=False)  # ALLOWED, APPROVAL_REQUIRED, DENIED
    status = Column(String(50), default="SUCCESS", nullable=False, index=True)  # SUCCESS, FAILED, BLOCKED, TIMEOUT
    duration_ms = Column(Integer, default=0, nullable=False)
    response_summary_json = Column(JSON, nullable=True, default=dict)  # Redacted
    error_message = Column(Text, nullable=True)
    approval_request_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    connector = relationship("Connector", back_populates="executions")


class ConnectorActionApproval(Base):
    """One-time owner approval bound to a precise connector action and input."""
    __tablename__ = "connector_action_approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    capability_id = Column(String(36), ForeignKey("connector_capabilities.id", ondelete="CASCADE"), nullable=False, index=True)
    tool_id = Column(String(150), nullable=False, index=True)
    parameters_sha256 = Column(String(64), nullable=False)
    parameters_encrypted = Column(Text, nullable=True)
    requested_by = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    used_at = Column(DateTime(timezone=True), nullable=True)


class WebhookSubscription(Base):
    __tablename__ = "webhook_subscriptions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    direction = Column(String(20), default="INCOMING", nullable=False)  # INCOMING, OUTGOING
    target_url = Column(String(1024), nullable=False)
    secret_hash = Column(String(128), nullable=False)
    event_types_json = Column(JSON, nullable=False, default=list)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    deliveries = relationship("WebhookDelivery", back_populates="subscription", cascade="all, delete-orphan")


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    subscription_id = Column(String(36), ForeignKey("webhook_subscriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)
    payload_json = Column(JSON, nullable=False, default=dict)
    signature = Column(String(256), nullable=True)
    status_code = Column(Integer, nullable=True)
    attempt_count = Column(Integer, default=1, nullable=False)
    delivered_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    subscription = relationship("WebhookSubscription", back_populates="deliveries")


class ConnectorAuditEvent(Base):
    __tablename__ = "connector_audit_events"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    connector_id = Column(String(36), ForeignKey("connectors.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(100), nullable=False, index=True)  # CREATED, CONNECTED, DISCONNECTED, TOOL_TOGGLED, etc.
    details_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    connector = relationship("Connector", back_populates="audit_events")
