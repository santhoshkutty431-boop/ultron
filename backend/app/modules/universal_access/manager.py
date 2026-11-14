import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.universal_access.device_registry import DeviceRegistry, global_device_registry
from backend.app.modules.universal_access.service_registry import ServiceRegistry, global_service_registry
from backend.app.modules.universal_access.credential_vault import CredentialVault, global_credential_vault
from backend.app.modules.universal_access.capability_router import CapabilityRouter, global_capability_router
from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter

logger = get_logger("ultron.access.manager")


class UniversalAccessManager:
    """
    Central Service Registry and Access Coordinator for ULTRON.
    Unifies physical and virtual device discovery, external service registration,
    modular adapter lifecycles, encrypted credential storage, and Guardian-gated execution.
    """

    def __init__(
        self,
        device_registry: Optional[DeviceRegistry] = None,
        service_registry: Optional[ServiceRegistry] = None,
        credential_vault: Optional[CredentialVault] = None,
        capability_router: Optional[CapabilityRouter] = None,
    ):
        self.device_registry = device_registry or global_device_registry
        self.service_registry = service_registry or global_service_registry
        self.credential_vault = credential_vault or global_credential_vault
        self.capability_router = capability_router or global_capability_router
        self._initialized = False

    def initialize(self, db: Optional[Session] = None) -> bool:
        """
        Initializes baseline devices, services, and adapter frameworks.
        """
        if self._initialized:
            return True

        logger.info("Initializing ULTRON Universal Access Manager...")
        self.device_registry.auto_discover(db=db)
        self.service_registry.auto_discover(db=db)
        self._initialized = True
        logger.info("Universal Access Manager successfully initialized.")
        return True

    def get_overview(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Returns high-level operational overview across all access domains.
        """
        if not self._initialized:
            self.initialize(db=db)

        devices = self.device_registry.list_devices(db=db)
        services = self.service_registry.list_services(db=db)
        credentials = self.credential_vault.list_credentials(db=db)
        audits = self.capability_router.list_audits(limit=10, db=db)

        connected_devices = [d for d in devices if d.get("connection_status") == "CONNECTED"]
        healthy_devices = [d for d in devices if d.get("health_status") == "HEALTHY"]

        adapter_healths = {}
        for name, adp in self.capability_router.adapters.items():
            adapter_healths[name] = adp.health_check()

        return {
            "status": "HEALTHY" if not self.capability_router.emergency_stopped else "EMERGENCY_STOPPED",
            "emergency_stopped": self.capability_router.emergency_stopped,
            "total_devices": len(devices),
            "connected_devices_count": len(connected_devices),
            "healthy_devices_count": len(healthy_devices),
            "total_services": len(services),
            "total_credentials_stored": len(credentials),
            "recent_audit_count": len(audits),
            "adapters": {
                name: {
                    "adapter_type": adp.adapter_type,
                    "is_connected": adp.is_connected,
                    "capabilities_count": len(adp._capabilities),
                    "health": adapter_healths.get(name, {}),
                }
                for name, adp in self.capability_router.adapters.items()
            },
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }

    def execute_for_department(
        self,
        department_name: str,
        target_id: str,
        capability: str,
        params: Optional[Dict[str, Any]] = None,
        approval_id: Optional[str] = None,
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Routes execution requests originating from Agent Kingdom departments
        (e.g., system_administration, device_iot, software_engineering).
        """
        requested_by = f"dept:{department_name}"
        return self.capability_router.execute_capability_sync(
            target_id=target_id,
            capability=capability,
            params=params,
            requested_by=requested_by,
            approval_id=approval_id,
            is_owner_authorized=is_owner_authorized,
            db=db,
        )

    def trigger_emergency_stop(self, reason: str = "owner_command") -> Dict[str, Any]:
        logger.warning(f"Emergency stop triggered. Reason: {reason}")
        return self.capability_router.trigger_emergency_stop()

    def resume_emergency_stop(self) -> Dict[str, Any]:
        return self.capability_router.resume_emergency_stop()


global_universal_access_manager = UniversalAccessManager()
