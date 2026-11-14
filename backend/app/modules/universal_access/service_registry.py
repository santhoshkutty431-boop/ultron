from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.universal_access.db_models import UltronServiceRecord, utc_now

logger = get_logger("ultron.access.registry.service")


class ServiceRecordResult(str):
    """
    Dual string/dict result allowing seamless backward-compatibility
    for callers expecting a service_id string or a dictionary.
    """
    def __new__(cls, service_id: str, data: Dict[str, Any]):
        obj = super().__new__(cls, service_id)
        obj._data = data
        return obj

    def __getitem__(self, item):
        if isinstance(item, str):
            return self._data[item]
        return super().__getitem__(item)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return self._data

    def __contains__(self, key: Any) -> bool:
        return key in self._data or super().__contains__(key)


class ServiceRegistry:
    """
    Registry for external services, webhooks, REST/GraphQL APIs, and MCP tool servers.
    Maintains service identity, authorization profiles, schemas, and endpoint availability.
    """

    def __init__(self):
        self._memory_cache: Dict[str, Dict[str, Any]] = {}

    def register_service(
        self,
        service_data: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
        **kwargs,
    ) -> ServiceRecordResult:
        """
        Registers an external service or updates an existing one if service_id matches.
        Accepts dictionary or keyword arguments.
        """
        merged_data: Dict[str, Any] = {}
        if isinstance(service_data, dict):
            merged_data.update(service_data)
        merged_data.update(kwargs)

        if "db" in merged_data and db is None:
            db = merged_data.pop("db")

        service_id = merged_data.get("service_id")
        name = merged_data.get("name", "Unnamed Service")
        provider = str(merged_data.get("provider", "CUSTOM")).upper()
        integration_type = str(merged_data.get("integration_type", "REST")).upper()
        auth_method = str(merged_data.get("auth_method", "NONE")).upper()
        endpoint_url = merged_data.get("endpoint_url")
        connection_status = str(merged_data.get("connection_status", "CONNECTED")).upper()
        actions = merged_data.get("actions", [])
        capability_manifest = merged_data.get("capability_manifest", {})
        permission_requirements = merged_data.get("permission_requirements", {})
        metadata = merged_data.get("service_metadata", {})

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = None
            if service_id:
                record = db.query(UltronServiceRecord).filter(UltronServiceRecord.service_id == service_id).first()

            if record:
                record.name = name
                record.provider = provider
                record.integration_type = integration_type
                record.auth_method = auth_method
                record.endpoint_url = endpoint_url
                record.connection_status = connection_status
                record.actions = actions
                record.capability_manifest = capability_manifest
                record.permission_requirements = permission_requirements
                record.service_metadata = metadata
                record.is_active = True
                record.updated_at = utc_now()
            else:
                record = UltronServiceRecord(
                    service_id=service_id,
                    name=name,
                    provider=provider,
                    integration_type=integration_type,
                    auth_method=auth_method,
                    endpoint_url=endpoint_url,
                    connection_status=connection_status,
                    actions=actions,
                    capability_manifest=capability_manifest,
                    permission_requirements=permission_requirements,
                    service_metadata=metadata,
                    is_active=True,
                )
                db.add(record)

            db.commit()
            db.refresh(record)
            res = record.to_dict()
            self._memory_cache[res["service_id"]] = res
            logger.info(f"Service registered: {res['name']} ({res['service_id']}) - {res['integration_type']}")
            return ServiceRecordResult(res["service_id"], res)
        finally:
            if owns_session:
                db.close()

    def get_service(self, service_id: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        if service_id in self._memory_cache:
            return self._memory_cache[service_id]

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronServiceRecord).filter(UltronServiceRecord.service_id == service_id).first()
            if record:
                res = record.to_dict()
                self._memory_cache[service_id] = res
                return res
            return None
        finally:
            if owns_session:
                db.close()

    def update_service(self, service_id: str, updates: Dict[str, Any], db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronServiceRecord).filter(UltronServiceRecord.service_id == service_id).first()
            if not record:
                return None

            for key, val in updates.items():
                if hasattr(record, key):
                    setattr(record, key, val)

            record.updated_at = utc_now()
            db.commit()
            db.refresh(record)
            res = record.to_dict()
            self._memory_cache[service_id] = res
            return res
        finally:
            if owns_session:
                db.close()

    def unregister_service(self, service_id: str, db: Optional[Session] = None) -> bool:
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronServiceRecord).filter(UltronServiceRecord.service_id == service_id).first()
            if record:
                record.is_active = False
                record.connection_status = "DISCONNECTED"
                db.commit()
                self._memory_cache.pop(service_id, None)
                logger.info(f"Service unregistered: {service_id}")
                return True
            return False
        finally:
            if owns_session:
                db.close()

    def list_services(
        self,
        integration_type: Optional[str] = None,
        provider: Optional[str] = None,
        status: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            query = db.query(UltronServiceRecord).filter(UltronServiceRecord.is_active == True)
            if integration_type:
                query = query.filter(UltronServiceRecord.integration_type == integration_type.upper())
            if provider:
                query = query.filter(UltronServiceRecord.provider == provider.upper())
            if status:
                query = query.filter(UltronServiceRecord.connection_status == status.upper())

            records = query.order_by(UltronServiceRecord.created_at.desc()).all()
            return [r.to_dict() for r in records]
        finally:
            if owns_session:
                db.close()

    def auto_discover(self, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        """
        Auto-registers baseline services: Unified MCP Operator, Home Assistant REST, Cloud APIs.
        """
        discovered = []

        # 1. Creator OS Operator MCP Server
        mcp_service = self.register_service(
            {
                "service_id": "service_mcp_operator",
                "name": "Creator OS Operator MCP Hub",
                "provider": "MCP",
                "integration_type": "MCP",
                "auth_method": "NONE",
                "connection_status": "CONNECTED",
                "actions": ["mcp_list_tools", "mcp_call_tool"],
                "capability_manifest": {
                    "transport": "stdio",
                    "tools_count": 49,
                    "categories": ["filesystem", "flow_automation", "browser", "media"],
                },
                "permission_requirements": {"risk": "WRITE"},
            },
            db=db,
        )
        discovered.append(mcp_service)

        # 2. Home Assistant REST API
        ha_service = self.register_service(
            {
                "service_id": "service_home_assistant_api",
                "name": "Home Assistant REST & WebSocket API",
                "provider": "HOME_ASSISTANT",
                "integration_type": "REST",
                "auth_method": "TOKEN",
                "endpoint_url": "http://localhost:8123/api",
                "connection_status": "CONNECTED",
                "actions": ["get_states", "call_service", "get_services"],
                "capability_manifest": {
                    "domains": ["light", "switch", "sensor", "climate"],
                },
                "permission_requirements": {"risk": "WRITE"},
            },
            db=db,
        )
        discovered.append(ha_service)

        # 3. Cloud Provider SDK Gateway
        cloud_service = self.register_service(
            {
                "service_id": "service_cloud_sdk",
                "name": "Multi-Cloud Infrastructure API",
                "provider": "AWS",
                "integration_type": "REST",
                "auth_method": "API_KEY",
                "connection_status": "CONNECTED",
                "actions": ["list_resources", "get_metrics", "query_logs", "restart_container", "deploy_service"],
                "capability_manifest": {
                    "apis": ["ec2", "s3", "cloudwatch", "k8s"],
                },
                "permission_requirements": {"risk": "DESTRUCTIVE"},
            },
            db=db,
        )
        discovered.append(cloud_service)

        logger.info(f"Auto-discovery registered {len(discovered)} baseline services.")
        return discovered


global_service_registry = ServiceRegistry()
