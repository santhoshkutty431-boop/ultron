import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import ConnectionTestResult
from backend.app.modules.connectors.gateway import ConnectorExecutionGateway
from backend.app.modules.connectors.models import (
    Connector,
    ConnectorAuditEvent,
    ConnectorCapability,
    ConnectorCredential,
    ConnectorExecution,
    ConnectorPermission,
)
from backend.app.modules.connectors.registry import global_dynamic_tool_registry
from backend.app.modules.connectors.schemas import (
    ConnectorCreate,
    ConnectorDetailResponse,
    ConnectorResponse,
    ConnectorUpdate,
)
from backend.app.modules.connectors.security.encryption import (
    decrypt_credential,
    encrypt_credential,
)

logger = get_logger("creator_os.connectors.service")


class UniversalConnectorService:
    """
    Central business service for the Universal Connectors Hub.
    Manages connector lifecycle, encrypted credential storage, capability discovery,
    permissions, and registry synchronization.
    """

    @classmethod
    def create_connector(cls, data: ConnectorCreate, db: Session) -> Connector:
        # Check name collision
        clean_name = data.name.strip().lower().replace(" ", "_")
        existing = db.query(Connector).filter(Connector.name == clean_name).first()
        if existing:
            raise ValueError(f"A connector named '{clean_name}' already exists.")

        connector = Connector(
            name=clean_name,
            display_name=data.display_name,
            description=data.description,
            connector_type=data.connector_type.upper(),
            provider=data.provider,
            auth_type=data.auth_type.upper(),
            config_json=data.config or {},
            status="CONNECTING",
        )
        db.add(connector)
        db.flush()

        # Encrypt and store credentials if provided
        if data.credentials:
            encrypted_str = encrypt_credential(data.credentials)
            cred = ConnectorCredential(
                connector_id=connector.id,
                encrypted_data=encrypted_str,
                auth_type=data.auth_type.upper(),
            )
            db.add(cred)

        # Audit event
        audit = ConnectorAuditEvent(
            connector_id=connector.id,
            event_type="CREATED",
            details_json={"name": clean_name, "type": data.connector_type},
        )
        db.add(audit)
        db.commit()

        # Auto discover if requested
        if data.auto_discover:
            try:
                cls.discover_tools(connector.id, db)
                connector.status = "CONNECTED"
                connector.last_connected_at = datetime.datetime.now(datetime.timezone.utc)
            except Exception as e:
                logger.warning(f"Initial auto-discovery failed for '{clean_name}': {e}")
                connector.status = "DEGRADED"
                connector.last_error = str(e)
            db.commit()

        # Refresh runtime tool registry
        global_dynamic_tool_registry.refresh(db)
        return connector

    @classmethod
    def list_connectors(cls, db: Session) -> List[Dict[str, Any]]:
        connectors = db.query(Connector).order_by(Connector.created_at.desc()).all()
        results = []
        for c in connectors:
            caps = c.capabilities
            enabled_caps = [cap for cap in caps if cap.is_enabled]
            results.append({
                "id": c.id,
                "name": c.name,
                "display_name": c.display_name,
                "description": c.description,
                "connector_type": c.connector_type,
                "provider": c.provider,
                "status": c.status,
                "auth_type": c.auth_type,
                "is_enabled": c.is_enabled,
                "config": c.config_json,
                "tool_count": len(caps),
                "enabled_tool_count": len(enabled_caps),
                "last_connected_at": c.last_connected_at,
                "last_health_check_at": c.last_health_check_at,
                "last_error": c.last_error,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            })
        return results

    @classmethod
    def get_connector(cls, connector_id: str, db: Session) -> Optional[Dict[str, Any]]:
        c = db.query(Connector).filter(Connector.id == connector_id).first()
        if not c:
            return None

        caps = []
        for cap in c.capabilities:
            perm = db.query(ConnectorPermission).filter(
                ConnectorPermission.connector_id == c.id,
                ConnectorPermission.capability_id == cap.id,
            ).first()
            caps.append({
                "id": cap.id,
                "tool_id": cap.tool_id,
                "name": cap.name,
                "description": cap.description,
                "risk_level": cap.risk_level,
                "input_schema": cap.input_schema_json or {},
                "output_schema": cap.output_schema_json or {},
                "is_enabled": cap.is_enabled,
                "timeout_seconds": cap.timeout_seconds,
                "rate_limit_per_minute": cap.rate_limit_per_minute,
                "requires_approval": perm.requires_approval if perm else False,
            })

        return {
            "id": c.id,
            "name": c.name,
            "display_name": c.display_name,
            "description": c.description,
            "connector_type": c.connector_type,
            "provider": c.provider,
            "status": c.status,
            "auth_type": c.auth_type,
            "is_enabled": c.is_enabled,
            "config": c.config_json,
            "tool_count": len(c.capabilities),
            "enabled_tool_count": len([x for x in c.capabilities if x.is_enabled]),
            "capabilities": caps,
            "last_connected_at": c.last_connected_at,
            "last_health_check_at": c.last_health_check_at,
            "last_error": c.last_error,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        }

    @classmethod
    async def test_connector(cls, connector_id: str, db: Session) -> ConnectionTestResult:
        c = db.query(Connector).filter(Connector.id == connector_id).first()
        if not c:
            raise ValueError(f"Connector '{connector_id}' not found.")

        cred = db.query(ConnectorCredential).filter(ConnectorCredential.connector_id == c.id).first()
        credentials_dict = {}
        if cred and cred.encrypted_data:
            credentials_dict = decrypt_credential(cred.encrypted_data)

        adapter = ConnectorExecutionGateway._create_adapter(c, credentials_dict)
        test_res = await adapter.test_connection()

        c.last_health_check_at = datetime.datetime.now(datetime.timezone.utc)
        if test_res.success:
            c.status = "CONNECTED"
            c.last_connected_at = datetime.datetime.now(datetime.timezone.utc)
            c.last_error = None
        else:
            c.status = "ERROR"
            c.last_error = test_res.error_details

        db.commit()
        return test_res

    @classmethod
    async def discover_tools(cls, connector_id: str, db: Session) -> List[ConnectorCapability]:
        c = db.query(Connector).filter(Connector.id == connector_id).first()
        if not c:
            raise ValueError(f"Connector '{connector_id}' not found.")

        cred = db.query(ConnectorCredential).filter(ConnectorCredential.connector_id == c.id).first()
        credentials_dict = {}
        if cred and cred.encrypted_data:
            credentials_dict = decrypt_credential(cred.encrypted_data)

        adapter = ConnectorExecutionGateway._create_adapter(c, credentials_dict)
        tools = await adapter.discover_capabilities()

        # Upsert discovered capabilities
        registered_caps: List[ConnectorCapability] = []
        for t in tools:
            namespaced_tool_id = f"{c.name}.{t.name}"
            cap = db.query(ConnectorCapability).filter(
                ConnectorCapability.connector_id == c.id,
                ConnectorCapability.tool_id == namespaced_tool_id,
            ).first()

            if not cap:
                cap = ConnectorCapability(
                    connector_id=c.id,
                    tool_id=namespaced_tool_id,
                    name=t.name,
                    description=t.description,
                    risk_level=t.risk_level,
                    input_schema_json=t.input_schema,
                    output_schema_json=t.output_schema or {},
                    timeout_seconds=t.timeout_seconds,
                    rate_limit_per_minute=t.rate_limit_per_minute,
                    is_enabled=True,
                )
                db.add(cap)
                db.flush()

                # Default permission policy
                perm = ConnectorPermission(
                    connector_id=c.id,
                    capability_id=cap.id,
                    permission_type="READ_ONLY" if t.risk_level == "READ" else "READ_WRITE",
                    requires_approval=t.risk_level in {"DESTRUCTIVE", "EXTERNAL_ACTION"},
                )
                db.add(perm)
            else:
                cap.description = t.description
                cap.input_schema_json = t.input_schema
                cap.output_schema_json = t.output_schema or {}
                cap.risk_level = t.risk_level

            registered_caps.append(cap)

        c.status = "CONNECTED"
        c.last_connected_at = datetime.datetime.now(datetime.timezone.utc)
        db.commit()

        # Refresh registry
        global_dynamic_tool_registry.refresh(db)
        return registered_caps

    @classmethod
    def toggle_tool(cls, connector_id: str, tool_id: str, is_enabled: bool, db: Session) -> ConnectorCapability:
        cap = db.query(ConnectorCapability).filter(
            ConnectorCapability.connector_id == connector_id,
            ConnectorCapability.tool_id == tool_id,
        ).first()
        if not cap:
            raise ValueError(f"Capability '{tool_id}' not found on connector '{connector_id}'.")

        cap.is_enabled = is_enabled
        db.commit()
        global_dynamic_tool_registry.refresh(db)
        return cap

    @classmethod
    def update_tool_permission(
        cls,
        connector_id: str,
        capability_id: str,
        requires_approval: bool,
        db: Session,
    ) -> ConnectorPermission:
        perm = db.query(ConnectorPermission).filter(
            ConnectorPermission.connector_id == connector_id,
            ConnectorPermission.capability_id == capability_id,
        ).first()

        if not perm:
            perm = ConnectorPermission(
                connector_id=connector_id,
                capability_id=capability_id,
                requires_approval=requires_approval,
            )
            db.add(perm)
        else:
            perm.requires_approval = requires_approval

        db.commit()
        return perm

    @classmethod
    def disconnect_connector(cls, connector_id: str, db: Session) -> Connector:
        c = db.query(Connector).filter(Connector.id == connector_id).first()
        if not c:
            raise ValueError(f"Connector '{connector_id}' not found.")

        c.status = "DISCONNECTED"
        c.is_enabled = False
        
        # Disable all capabilities in registry
        for cap in c.capabilities:
            cap.is_enabled = False

        audit = ConnectorAuditEvent(
            connector_id=c.id,
            event_type="DISCONNECTED",
            details_json={"action": "disconnected_by_owner"},
        )
        db.add(audit)
        db.commit()

        global_dynamic_tool_registry.refresh(db)
        return c

    @classmethod
    def delete_connector(cls, connector_id: str, db: Session) -> None:
        c = db.query(Connector).filter(Connector.id == connector_id).first()
        if not c:
            return

        db.delete(c)
        db.commit()
        global_dynamic_tool_registry.refresh(db)

    @classmethod
    def list_activity(
        cls,
        connector_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        q = db.query(ConnectorExecution)
        if connector_id:
            q = q.filter(ConnectorExecution.connector_id == connector_id)
        executions = q.order_by(ConnectorExecution.created_at.desc()).offset(offset).limit(limit).all()

        return [
            {
                "id": e.id,
                "connector_id": e.connector_id,
                "tool_id": e.tool_id,
                "initiated_by": e.initiated_by,
                "input_summary": e.input_summary_json or {},
                "permission_decision": e.permission_decision,
                "status": e.status,
                "duration_ms": e.duration_ms,
                "response_summary": e.response_summary_json or {},
                "error_message": e.error_message,
                "created_at": e.created_at,
            }
            for e in executions
        ]
