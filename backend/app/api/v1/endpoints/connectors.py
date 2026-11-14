from typing import Any, Dict, List, Optional
import datetime
import hashlib
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.connectors.gateway import ConnectorExecutionGateway
from backend.app.modules.connectors.models import Connector, ConnectorCapability, ConnectorActionApproval, ConnectorPermission
from backend.app.modules.connectors.registry import global_dynamic_tool_registry
from backend.app.modules.connectors.schemas import (
    ConnectionTestResponse,
    ConnectorCreate,
    ConnectorDetailResponse,
    ConnectorResponse,
    ExecutionHistoryItem,
    ToolExecutionRequest,
    ToolExecutionResponse,
)
from backend.app.modules.connectors.service import UniversalConnectorService
from backend.app.modules.connectors.security.encryption import encrypt_credential, decrypt_credential, redact_sensitive_data

router = APIRouter(dependencies=[Depends(get_current_owner)])


@router.get("", response_model=List[ConnectorResponse])
def list_connectors(db: Session = Depends(get_db)):
    """Lists all configured external connectors with current status and tool counts."""
    return UniversalConnectorService.list_connectors(db)


@router.post("", response_model=ConnectorResponse, status_code=status.HTTP_201_CREATED)
def create_connector(data: ConnectorCreate, db: Session = Depends(get_db)):
    """Creates and registers a new external connector, securing credentials with Fernet encryption."""
    try:
        conn = UniversalConnectorService.create_connector(data, db)
        return UniversalConnectorService.get_connector(conn.id, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create connector: {e}")


@router.get("/{connector_id}", response_model=ConnectorDetailResponse)
def get_connector(connector_id: str, db: Session = Depends(get_db)):
    """Retrieves detailed connector settings, health, and discovered tools without exposing secrets."""
    conn = UniversalConnectorService.get_connector(connector_id, db)
    if not conn:
        raise HTTPException(status_code=404, detail=f"Connector '{connector_id}' not found.")
    return conn


@router.post("/{connector_id}/test", response_model=ConnectionTestResponse)
async def test_connector(connector_id: str, db: Session = Depends(get_db)):
    """Tests connector connectivity, authenticates handshake, and pings endpoint."""
    try:
        res = await UniversalConnectorService.test_connector(connector_id, db)
        return ConnectionTestResponse(
            success=res.success,
            message=res.message,
            discovered_tool_count=res.discovered_tool_count,
            latency_ms=res.latency_ms,
            error_details=res.error_details,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Connection test error: {e}")


@router.post("/{connector_id}/discover")
async def discover_connector_tools(connector_id: str, db: Session = Depends(get_db)):
    """Triggers capability discovery to retrieve and register tools, inputs, and schemas."""
    try:
        tools = await UniversalConnectorService.discover_tools(connector_id, db)
        return {"success": True, "discovered_count": len(tools), "tools": [t.tool_id for t in tools]}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Discovery failed: {e}")


@router.post("/{connector_id}/tools/{tool_id}/toggle")
def toggle_connector_tool(
    connector_id: str,
    tool_id: str,
    is_enabled: bool = Query(...),
    db: Session = Depends(get_db),
):
    """Enables or disables an individual tool capability from agent discovery."""
    try:
        cap = UniversalConnectorService.toggle_tool(connector_id, tool_id, is_enabled, db)
        return {"success": True, "tool_id": cap.tool_id, "is_enabled": cap.is_enabled}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{connector_id}/tools/{capability_id}/permission")
def update_tool_permission(
    connector_id: str,
    capability_id: str,
    requires_approval: bool = Query(...),
    db: Session = Depends(get_db),
):
    """Updates approval policy on a tool, enforcing owner approval prior to execution."""
    perm = UniversalConnectorService.update_tool_permission(connector_id, capability_id, requires_approval, db)
    return {"success": True, "capability_id": capability_id, "requires_approval": perm.requires_approval}


@router.post("/{connector_id}/disconnect")
def disconnect_connector(connector_id: str, db: Session = Depends(get_db)):
    """Disconnects the service and disables all associated capabilities."""
    try:
        c = UniversalConnectorService.disconnect_connector(connector_id, db)
        return {"success": True, "status": c.status}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{connector_id}")
def delete_connector(connector_id: str, db: Session = Depends(get_db)):
    """Permanently deletes the connector and cascades removal of capabilities and credentials."""
    UniversalConnectorService.delete_connector(connector_id, db)
    return {"success": True, "message": "Connector deleted."}


@router.post("/execute/{tool_id}", response_model=ToolExecutionResponse)
async def execute_tool(
    tool_id: str,
    request: ToolExecutionRequest,
    owner=Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    """Executes an authorized connected tool through the secure execution gateway."""
    res = await ConnectorExecutionGateway.execute_tool(
        tool_id=tool_id,
        parameters=request.parameters,
        initiated_by="owner_interactive",
        # A request-body flag is not proof of approval. Sensitive calls must
        # pass the gateway's approval policy instead of self-authorizing.
        owner_id=owner.id,
        approval_id=request.approval_id,
        is_owner_authorized=False,
        db=db,
    )
    return ToolExecutionResponse(
        success=res.success,
        result=res.result_data,
        duration_ms=res.duration_ms,
        error_message=res.error_message,
        status="SUCCESS" if res.success else ("APPROVAL_REQUIRED" if "APPROVAL_REQUIRED" in (res.error_message or "") else "FAILED"),
    )


@router.get("/approvals")
def list_action_approvals(owner=Depends(get_current_owner), db: Session = Depends(get_db)):
    """List the authenticated owner's pending connector actions without exposing secrets."""
    now = datetime.datetime.now(datetime.timezone.utc)
    records = db.query(ConnectorActionApproval).filter(
        ConnectorActionApproval.requested_by == owner.id,
        ConnectorActionApproval.status == "PENDING",
    ).order_by(ConnectorActionApproval.created_at.desc()).limit(100).all()
    result = []
    for record in records:
        expires = record.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=datetime.timezone.utc)
        if expires <= now:
            record.status = "EXPIRED"
            continue
        cap = db.query(ConnectorCapability).filter(ConnectorCapability.id == record.capability_id).first()
        connector = db.query(Connector).filter(Connector.id == record.connector_id).first()
        params = None
        if record.parameters_encrypted:
            try:
                params = redact_sensitive_data(decrypt_credential(record.parameters_encrypted).get("parameters", {}))
            except Exception:
                params = {"error": "Stored action details could not be decrypted."}
        result.append({
            "approval_id": record.id, "tool_id": record.tool_id,
            "connector_name": connector.display_name if connector else "Unavailable connector",
            "risk_level": cap.risk_level if cap else "UNKNOWN",
            "parameters": params, "created_at": record.created_at,
            "expires_at": record.expires_at,
        })
    db.commit()
    return result


@router.post("/approvals")
def request_action_approval(payload: ToolExecutionRequest, tool_id: str = Query(...), owner=Depends(get_current_owner), db: Session = Depends(get_db)):
    """Create a short-lived approval request tied to the exact tool and parameters."""
    cap = db.query(ConnectorCapability).filter(ConnectorCapability.tool_id == tool_id, ConnectorCapability.is_enabled.is_(True)).first()
    if not cap:
        raise HTTPException(status_code=404, detail="Enabled connector tool not found.")
    connector = db.query(Connector).filter(Connector.id == cap.connector_id, Connector.is_enabled.is_(True)).first()
    if not connector:
        raise HTTPException(status_code=404, detail="Enabled connector not found.")
    permission = db.query(ConnectorPermission).filter(ConnectorPermission.connector_id == connector.id, ConnectorPermission.capability_id == cap.id).first()
    if permission and not permission.is_allowed:
        raise HTTPException(status_code=403, detail="This connector tool is denied by policy.")
    digest = hashlib.sha256(json.dumps(payload.parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()).hexdigest()
    approval = ConnectorActionApproval(
        id=str(uuid.uuid4()), connector_id=connector.id, capability_id=cap.id, tool_id=tool_id,
        parameters_sha256=digest, parameters_encrypted=encrypt_credential({"parameters": payload.parameters}),
        requested_by=owner.id, status="PENDING",
        expires_at=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=5),
    )
    db.add(approval)
    db.commit()
    return {"approval_id": approval.id, "status": "PENDING", "tool_id": tool_id, "expires_at": approval.expires_at}


@router.post("/approvals/{approval_id}/approve")
def approve_action(approval_id: str, owner=Depends(get_current_owner), db: Session = Depends(get_db)):
    """Explicitly approve a pending connector action as the authenticated owner."""
    approval = db.query(ConnectorActionApproval).filter(
        ConnectorActionApproval.id == approval_id,
        ConnectorActionApproval.requested_by == owner.id,
        ConnectorActionApproval.status == "PENDING",
        ConnectorActionApproval.used_at.is_(None),
    ).with_for_update().first()
    if not approval:
        raise HTTPException(status_code=404, detail="Pending approval not found for this owner.")
    now = datetime.datetime.now(datetime.timezone.utc)
    expires = approval.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=datetime.timezone.utc)
    if expires <= now:
        approval.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=410, detail="Approval request expired. Create a new request.")
    approval.status = "APPROVED"
    approval.approved_at = now
    db.commit()
    return {"approval_id": approval.id, "status": approval.status, "tool_id": approval.tool_id, "expires_at": approval.expires_at}


@router.post("/approvals/{approval_id}/execute")
async def approve_and_execute_action(approval_id: str, owner=Depends(get_current_owner), db: Session = Depends(get_db)):
    """Review an inbox item, approve it, and execute its stored exact arguments once."""
    approval = db.query(ConnectorActionApproval).filter(
        ConnectorActionApproval.id == approval_id,
        ConnectorActionApproval.requested_by == owner.id,
        ConnectorActionApproval.status == "PENDING",
        ConnectorActionApproval.used_at.is_(None),
    ).with_for_update().first()
    if not approval:
        raise HTTPException(status_code=404, detail="Pending approval not found for this owner.")
    if not approval.parameters_encrypted:
        raise HTTPException(status_code=409, detail="This request has no recoverable action details. Reject it and create a new request.")
    now = datetime.datetime.now(datetime.timezone.utc)
    expires = approval.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=datetime.timezone.utc)
    if expires <= now:
        approval.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=410, detail="Approval request expired. Create a new request.")
    try:
        params = decrypt_credential(approval.parameters_encrypted).get("parameters", {})
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not decrypt the stored action arguments.") from exc
    approval.status = "APPROVED"
    approval.approved_at = now
    db.commit()
    res = await ConnectorExecutionGateway.execute_tool(
        tool_id=approval.tool_id, parameters=params, initiated_by="owner_approval_inbox",
        owner_id=owner.id, approval_id=approval.id, db=db,
    )
    return {
        "approval_id": approval.id, "success": res.success, "result": res.result_data,
        "duration_ms": res.duration_ms, "error_message": res.error_message,
        "status": "SUCCESS" if res.success else "FAILED",
    }


@router.post("/approvals/{approval_id}/reject")
def reject_action_approval(approval_id: str, owner=Depends(get_current_owner), db: Session = Depends(get_db)):
    approval = db.query(ConnectorActionApproval).filter(
        ConnectorActionApproval.id == approval_id,
        ConnectorActionApproval.requested_by == owner.id,
        ConnectorActionApproval.status == "PENDING",
    ).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Pending approval not found for this owner.")
    approval.status = "REJECTED"
    db.commit()
    return {"approval_id": approval.id, "status": approval.status}
@router.get("/registry/tools")
def list_registry_tools(
    only_enabled: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Returns the unified dynamic tool registry exposed to Creator Brain."""
    return global_dynamic_tool_registry.list_all_tools(db=db, only_enabled=only_enabled)


@router.post("/registry/search")
def search_tools(
    intent: str = Query(...),
    limit: int = Query(5),
    db: Session = Depends(get_db),
):
    """Enables Creator Brain to query: 'Which connected tool can perform this action?'"""
    return global_dynamic_tool_registry.search_tools(intent=intent, db=db, limit=limit)


@router.get("/activity", response_model=List[ExecutionHistoryItem])
def list_activity(
    connector_id: Optional[str] = Query(None),
    limit: int = Query(50),
    offset: int = Query(0),
    db: Session = Depends(get_db),
):
    """Returns the auditable execution history of all tool invocations with secrets redacted."""
    return UniversalConnectorService.list_activity(connector_id, limit, offset, db)
