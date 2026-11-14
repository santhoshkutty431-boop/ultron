import datetime
import uuid
from typing import Any, Dict
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    JSON,
    String,
    Text,
)
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class UltronDeviceRecord(Base):
    """
    Tracks registered devices (Desktop, Mobile, IoT, Cloud, Browser, App)
    controlled or accessible by ULTRON.
    """
    __tablename__ = "ultron_devices"

    device_id = Column(String(64), primary_key=True, default=generate_uuid)
    name = Column(String(128), nullable=False, index=True)
    device_type = Column(String(32), nullable=False, index=True)  # DESKTOP, BROWSER, MOBILE, CLOUD, APP, IOT
    platform = Column(String(32), nullable=False, index=True)     # WINDOWS, LINUX, MACOS, ANDROID, IOS, CLOUD, IOT
    connection_method = Column(String(64), nullable=False, default="LOCAL")  # LOCAL, ADB, SSH, WEBSOCKET, REST, MQTT
    connection_status = Column(String(32), nullable=False, default="DISCONNECTED", index=True)  # CONNECTED, DISCONNECTED, AUTHORIZING, UNAVAILABLE, FAILED
    health_status = Column(String(32), nullable=False, default="UNKNOWN")  # HEALTHY, DEGRADED, UNHEALTHY, UNKNOWN
    capabilities = Column(JSON, nullable=False, default=list)  # List of capability manifests
    permission_profile = Column(JSON, nullable=False, default=dict)  # Allowed capabilities, risk policies
    device_metadata = Column(JSON, nullable=False, default=dict)  # Host info, OS version, hardware specs
    is_active = Column(Boolean, default=True, nullable=False)
    last_seen_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "device_type": self.device_type,
            "platform": self.platform,
            "connection_method": self.connection_method,
            "connection_status": self.connection_status,
            "health_status": self.health_status,
            "capabilities": self.capabilities or [],
            "permission_profile": self.permission_profile or {},
            "device_metadata": self.device_metadata or {},
            "is_active": self.is_active,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronServiceRecord(Base):
    """
    Tracks external services, webhooks, APIs, and MCP servers registered in ULTRON.
    """
    __tablename__ = "ultron_services"

    service_id = Column(String(64), primary_key=True, default=generate_uuid)
    name = Column(String(128), nullable=False, index=True)
    provider = Column(String(64), nullable=False, default="CUSTOM")  # AWS, GCP, AZURE, DOCKER, K8S, HOME_ASSISTANT, MCP, REST
    integration_type = Column(String(32), nullable=False, index=True)  # REST, GRAPHQL, MCP, WEBHOOK, CLI, MQTT
    auth_method = Column(String(32), nullable=False, default="NONE")  # API_KEY, OAUTH2, BASIC, TOKEN, NONE
    endpoint_url = Column(String(512), nullable=True)
    connection_status = Column(String(32), nullable=False, default="DISCONNECTED", index=True)  # CONNECTED, DISCONNECTED, UNAVAILABLE, FAILED
    actions = Column(JSON, nullable=False, default=list)  # Available operations
    capability_manifest = Column(JSON, nullable=False, default=dict)  # Full schema of endpoints & tools
    permission_requirements = Column(JSON, nullable=False, default=dict)  # Required scopes & Guardian risk levels
    service_metadata = Column(JSON, nullable=False, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service_id": self.service_id,
            "name": self.name,
            "provider": self.provider,
            "integration_type": self.integration_type,
            "auth_method": self.auth_method,
            "endpoint_url": self.endpoint_url,
            "connection_status": self.connection_status,
            "actions": self.actions or [],
            "capability_manifest": self.capability_manifest or {},
            "permission_requirements": self.permission_requirements or {},
            "service_metadata": self.service_metadata or {},
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronAccessCredentialRecord(Base):
    """
    Stores encrypted credentials for devices and services.
    Credentials are encrypted at rest with AES-256 Fernet.
    Never exposed in plaintext.
    """
    __tablename__ = "ultron_access_credentials"

    credential_id = Column(String(64), primary_key=True, default=generate_uuid)
    target_id = Column(String(64), nullable=False, index=True)  # device_id or service_id
    credential_type = Column(String(32), nullable=False)  # TOKEN, API_KEY, SSH_KEY, PASSWORD, CERTIFICATE
    encrypted_payload = Column(Text, nullable=False)  # Fernet AES-256 ciphertext
    key_id = Column(String(64), nullable=False, default="v1")
    is_active = Column(Boolean, default=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "credential_id": self.credential_id,
            "target_id": self.target_id,
            "credential_type": self.credential_type,
            "is_active": self.is_active,
            "has_payload": bool(self.encrypted_payload),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronAccessSessionRecord(Base):
    """
    Tracks active automation sessions (e.g. browser instances, remote shell connections).
    """
    __tablename__ = "ultron_access_sessions"

    session_id = Column(String(64), primary_key=True, default=generate_uuid)
    target_id = Column(String(64), nullable=False, index=True)
    target_type = Column(String(32), nullable=False)  # DEVICE, SERVICE
    session_token = Column(String(128), nullable=False)
    status = Column(String(32), nullable=False, default="ACTIVE")  # ACTIVE, EXPIRED, TERMINATED
    session_metadata = Column(JSON, nullable=False, default=dict)
    opened_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "target_id": self.target_id,
            "target_type": self.target_type,
            "status": self.status,
            "session_metadata": self.session_metadata or {},
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }


class UltronAccessAuditRecord(Base):
    """
    Complete audit trail of all device and service capability executions.
    Logs requested risk level, authorization status, duration, and masked results.
    """
    __tablename__ = "ultron_access_audits"

    audit_id = Column(String(64), primary_key=True, default=generate_uuid)
    operation = Column(String(128), nullable=False, index=True)
    target_id = Column(String(64), nullable=False, index=True)
    target_type = Column(String(32), nullable=False)
    capability = Column(String(128), nullable=False, index=True)
    risk_level = Column(String(32), nullable=False, index=True)  # READ, WRITE, DESTRUCTIVE
    requested_by = Column(String(128), nullable=False)  # agent_id, specialist_id, or owner
    is_approved = Column(Boolean, default=False, nullable=False)
    approval_id = Column(String(64), nullable=True)
    execution_status = Column(String(32), nullable=False, index=True)  # SUCCESS, FAILED, REJECTED, CANCELLED
    parameters = Column(JSON, nullable=False, default=dict)  # Masked parameters
    result_summary = Column(JSON, nullable=False, default=dict)  # Masked execution summary
    error_message = Column(Text, nullable=True)
    duration_ms = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "operation": self.operation,
            "target_id": self.target_id,
            "target_type": self.target_type,
            "capability": self.capability,
            "risk_level": self.risk_level,
            "requested_by": self.requested_by,
            "is_approved": self.is_approved,
            "approval_id": self.approval_id,
            "execution_status": self.execution_status,
            "parameters": self.parameters or {},
            "result_summary": self.result_summary or {},
            "error_message": self.error_message,
            "duration_ms": self.duration_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
