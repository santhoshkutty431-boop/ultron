"""
ULTRON Stage 10: Universal Device & Service Access REST API Endpoints

Provides HTTP interfaces for:
- Device Registry (register, list, unregister, heartbeat, auto-discover)
- Service Registry (register, list, unregister, auto-discover)
- Credential Vault (store/list/revoke — zero plaintext)
- Capability Execution (Guardian-enforced, risk-gated)
- Audit Log (full execution history)
- Emergency Stop / Resume
- Health Check per adapter
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import User
from backend.app.modules.universal_access.manager import UniversalAccessManager
from backend.app.modules.universal_access.device_registry import DeviceRegistry
from backend.app.modules.universal_access.service_registry import ServiceRegistry
from backend.app.modules.universal_access.credential_vault import CredentialVault
from backend.app.modules.universal_access.capability_router import CapabilityRouter

router = APIRouter(dependencies=[Depends(get_current_owner)])

# ─── Singleton instances ───────────────────────────────────────────────────────
_manager: Optional[UniversalAccessManager] = None
_device_registry: Optional[DeviceRegistry] = None
_service_registry: Optional[ServiceRegistry] = None
_credential_vault: Optional[CredentialVault] = None
_capability_router: Optional[CapabilityRouter] = None


def _get_manager(db: Session) -> UniversalAccessManager:
    global _manager
    if _manager is None:
        _manager = UniversalAccessManager()
    return _manager


def _get_device_registry(db: Session) -> DeviceRegistry:
    from backend.app.modules.universal_access.device_registry import global_device_registry
    return global_device_registry


def _get_service_registry(db: Session) -> ServiceRegistry:
    from backend.app.modules.universal_access.service_registry import global_service_registry
    return global_service_registry


def _get_credential_vault(db: Session) -> CredentialVault:
    from backend.app.modules.universal_access.credential_vault import global_credential_vault
    return global_credential_vault


def _get_capability_router(db: Session) -> CapabilityRouter:
    from backend.app.modules.universal_access.capability_router import global_capability_router
    return global_capability_router

# ─── Pydantic schemas ──────────────────────────────────────────────────────────

class DeviceRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    device_type: str = Field(..., description="desktop|browser|android|cloud|application|iot")
    platform: Optional[str] = None
    connection_method: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None
    permission_profile: Optional[Dict[str, Any]] = None
    device_metadata: Optional[Dict[str, Any]] = None


class ServiceRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    provider: str = Field(..., description="mcp|home_assistant|cloud_sdk|rest|graphql|webhook|cli")
    integration_type: Optional[str] = None
    auth_method: Optional[str] = None
    endpoint_url: Optional[str] = None
    actions: Optional[List[str]] = None
    capability_manifest: Optional[Dict[str, Any]] = None
    permission_requirements: Optional[List[str]] = None


class CredentialStoreRequest(BaseModel):
    credential_type: str = Field(..., description="api_key|oauth_token|ssh_key|password|certificate")
    target_id: str = Field(..., description="Device or service ID this credential belongs to")
    payload: Dict[str, Any] = Field(..., description="Credential data — will be AES-256 encrypted at rest")
    expires_at: Optional[str] = None


class ExecuteCapabilityRequest(BaseModel):
    target_id: str = Field(..., description="Device or service ID")
    target_type: str = Field(..., description="device|service")
    capability: str = Field(..., description="Capability name e.g. read_file, navigate, shell_exec")
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict)
    approval_id: Optional[str] = Field(None, description="Pre-approved approval ID for DESTRUCTIVE ops")


class EmergencyStopRequest(BaseModel):
    reason: str = Field(..., min_length=1)


# ─── Overview ──────────────────────────────────────────────────────────────────

@router.get("/overview", summary="Universal Access Overview")
async def get_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns a full summary of registered devices, services, credentials and health."""
    try:
        manager = _get_manager(db)
        return manager.get_overview()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Devices ───────────────────────────────────────────────────────────────────

@router.get("/devices", summary="List All Registered Devices")
async def list_devices(
    device_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List all registered devices, optionally filtered by type."""
    try:
        registry = _get_device_registry(db)
        devices = registry.list_devices(device_type=device_type)
        return {"devices": devices, "total": len(devices)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/devices", status_code=status.HTTP_201_CREATED, summary="Register a Device")
async def register_device(
    request: DeviceRegisterRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Register a new device in the Universal Access layer."""
    try:
        registry = _get_device_registry(db)
        device_id = registry.register_device(
            name=request.name,
            device_type=request.device_type,
            platform=request.platform,
            connection_method=request.connection_method,
            capabilities=request.capabilities,
            permission_profile=request.permission_profile,
            device_metadata=request.device_metadata,
        )
        return {"device_id": device_id, "status": "registered"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/devices/{device_id}", summary="Get Device Details")
async def get_device(device_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get a single registered device by ID."""
    try:
        registry = _get_device_registry(db)
        device = registry.get_device(device_id)
        if not device:
            raise HTTPException(status_code=404, detail=f"Device {device_id} not found")
        return device
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/devices/{device_id}", summary="Unregister a Device")
async def unregister_device(device_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Unregister and deactivate a device."""
    try:
        registry = _get_device_registry(db)
        ok = registry.unregister_device(device_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Device {device_id} not found")
        return {"device_id": device_id, "status": "unregistered"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/devices/{device_id}/heartbeat", summary="Update Device Heartbeat")
async def device_heartbeat(device_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Record a heartbeat for a device to mark it as still alive."""
    try:
        registry = _get_device_registry(db)
        ok = registry.heartbeat(device_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Device {device_id} not found")
        return {"device_id": device_id, "heartbeat": "recorded"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Services ──────────────────────────────────────────────────────────────────

@router.get("/services", summary="List All Registered Services")
async def list_services(
    provider: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List all registered external services."""
    try:
        registry = _get_service_registry(db)
        services = registry.list_services(provider=provider)
        return {"services": services, "total": len(services)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/services", status_code=status.HTTP_201_CREATED, summary="Register a Service")
async def register_service(
    request: ServiceRegisterRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Register a new external service integration."""
    try:
        registry = _get_service_registry(db)
        service_id = registry.register_service(
            name=request.name,
            provider=request.provider,
            integration_type=request.integration_type,
            auth_method=request.auth_method,
            endpoint_url=request.endpoint_url,
            actions=request.actions,
            capability_manifest=request.capability_manifest,
            permission_requirements=request.permission_requirements,
        )
        return {"service_id": service_id, "status": "registered"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/services/{service_id}", summary="Get Service Details")
async def get_service(service_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get a registered service by ID."""
    try:
        registry = _get_service_registry(db)
        service = registry.get_service(service_id)
        if not service:
            raise HTTPException(status_code=404, detail=f"Service {service_id} not found")
        return service
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/services/{service_id}", summary="Unregister a Service")
async def unregister_service(service_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Unregister and deactivate a service."""
    try:
        registry = _get_service_registry(db)
        ok = registry.unregister_service(service_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Service {service_id} not found")
        return {"service_id": service_id, "status": "unregistered"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Credentials ───────────────────────────────────────────────────────────────

@router.get("/credentials", summary="List Credentials (Masked)")
async def list_credentials(
    target_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    List stored credentials. NEVER returns plaintext payloads.
    Only returns: id, credential_type, target_id, is_active, expires_at, created_at.
    """
    try:
        vault = _get_credential_vault(db)
        credentials = vault.list_credentials(target_id=target_id)
        return {"credentials": credentials, "total": len(credentials)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/credentials", status_code=status.HTTP_201_CREATED, summary="Store an Encrypted Credential")
async def store_credential(
    request: CredentialStoreRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Store a credential encrypted with AES-256 Fernet.
    The plaintext payload is never stored or logged.
    """
    try:
        vault = _get_credential_vault(db)
        cred_id = vault.store_credential(
            credential_type=request.credential_type,
            target_id=request.target_id,
            payload=request.payload,
            expires_at=request.expires_at,
        )
        return {"credential_id": cred_id, "status": "stored", "note": "Payload encrypted at rest. Plaintext not persisted."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/credentials/{credential_id}", summary="Revoke a Credential")
async def revoke_credential(credential_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Revoke and deactivate a stored credential."""
    try:
        vault = _get_credential_vault(db)
        ok = vault.revoke_credential(credential_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Credential {credential_id} not found")
        return {"credential_id": credential_id, "status": "revoked"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Capability Execution ──────────────────────────────────────────────────────

@router.post("/execute", summary="Execute a Device or Service Capability")
async def execute_capability(
    request: ExecuteCapabilityRequest,
    db: Session = Depends(get_db),
    owner: User = Depends(get_current_owner),
) -> Dict[str, Any]:
    """
    Execute a capability on a registered device or service.
    
    - READ operations: execute immediately.
    - WRITE operations: execute with audit log.
    - DESTRUCTIVE operations: require a server-validated approval_id.
    
    All executions pass through the Guardian's RiskEngine.
    All executions are recorded in the audit log.
    """
    try:
        cap_router = _get_capability_router(db)
        result = await cap_router.execute_capability(
            target_id=request.target_id,
            target_type=request.target_type,
            capability=request.capability,
            parameters=request.parameters or {},
            requested_by=owner.id,
            approval_id=request.approval_id,
            # Approval authority comes from the server-side approval workflow,
            # never from a request-body boolean.
            is_owner_authorized=False,
        )
        return result
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Audit Log ─────────────────────────────────────────────────────────────────

@router.get("/audits", summary="List Capability Execution Audit Records")
async def list_audits(
    target_id: Optional[str] = Query(None),
    requested_by: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Returns the execution audit log for all capability executions.
    Parameters and results are automatically masked for sensitive data.
    """
    try:
        cap_router = _get_capability_router(db)
        audits = cap_router.list_audits(
            target_id=target_id,
            requested_by=requested_by,
            risk_level=risk_level,
            limit=limit,
        )
        return {"audits": audits, "total": len(audits)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Emergency Controls ─────────────────────────────────────────────────────────

@router.post("/emergency-stop", summary="Trigger Global Emergency Stop")
async def emergency_stop(
    request: EmergencyStopRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Immediately halt all capability executions across all adapters.
    Requires explicit reason. This is a Guardian Section 20 action.
    """
    try:
        manager = _get_manager(db)
        result = manager.trigger_emergency_stop(reason=request.reason)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/emergency-resume", summary="Resume After Emergency Stop")
async def emergency_resume(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Resume normal capability execution after an emergency stop."""
    try:
        manager = _get_manager(db)
        result = manager.resume_emergency_stop()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Health ────────────────────────────────────────────────────────────────────

@router.get("/health", summary="Adapter Health Check")
async def adapter_health(
    adapter_type: Optional[str] = Query(None, description="desktop|browser|android|cloud|application|iot"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Returns health status for all adapters, or a specific adapter type.
    Read-only. Never triggers any device action.
    """
    try:
        cap_router = _get_capability_router(db)
        health = cap_router.get_adapter_health(adapter_type=adapter_type)
        return {"health": health, "adapter_type": adapter_type or "all"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Auto-Discovery ────────────────────────────────────────────────────────────

@router.post("/auto-discover", summary="Auto-Discover Devices & Services")
async def auto_discover(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Run auto-discovery to register baseline devices and services.
    Idempotent — safe to call multiple times.
    """
    try:
        manager = _get_manager(db)
        result = manager.initialize()
        return {"status": "initialized", "details": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
