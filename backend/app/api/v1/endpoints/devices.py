import hashlib
import secrets
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import Device, User, utc_now
from backend.app.db.session import get_db

router = APIRouter()


class DeviceRegisterRequest(BaseModel):
    device_name: str = Field(..., min_length=2, max_length=100)
    device_type: str = Field(default="WINDOWS_PC", max_length=50)
    client_version: str = Field(default="1.0.0", max_length=50)
    public_key: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None


class DeviceRegisterResponse(BaseModel):
    device_id: str
    device_name: str
    device_type: str
    client_version: str
    device_token: str  # Given once upon registration
    created_at: str
    is_revoked: bool


class DeviceInfoResponse(BaseModel):
    id: str
    device_name: str
    device_type: str
    client_version: str
    is_revoked: bool
    last_heartbeat: Optional[str]
    created_at: str


class HeartbeatResponse(BaseModel):
    status: str
    device_id: str
    server_time: str
    pending_tasks: List[Dict[str, Any]] = []


def get_current_device(
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
) -> Device:
    if not x_device_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-Token header"
        )
    token_hash = hashlib.sha256(x_device_token.encode("utf-8")).hexdigest()
    device = db.query(Device).filter(Device.device_token_hash == token_hash).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device token"
        )
    if device.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Device authorization has been revoked by owner"
        )
    return device


@router.post("/register", response_model=DeviceRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    raw_token = secrets.token_hex(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    device = Device(
        user_id=current_user.id,
        device_name=payload.device_name,
        device_type=payload.device_type,
        device_token_hash=token_hash,
        client_version=payload.client_version,
        public_key=payload.public_key,
        capabilities=payload.capabilities,
        is_revoked=False,
        last_heartbeat=utc_now(),
    )
    db.add(device)
    db.commit()
    db.refresh(device)

    return DeviceRegisterResponse(
        device_id=device.id,
        device_name=device.device_name,
        device_type=device.device_type,
        client_version=device.client_version,
        device_token=raw_token,
        created_at=device.created_at.isoformat(),
        is_revoked=device.is_revoked,
    )


@router.get("", response_model=List[DeviceInfoResponse])
def list_devices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    devices = db.query(Device).filter(Device.user_id == current_user.id).order_by(Device.created_at.desc()).all()
    return [
        DeviceInfoResponse(
            id=d.id,
            device_name=d.device_name,
            device_type=d.device_type,
            client_version=d.client_version,
            is_revoked=d.is_revoked,
            last_heartbeat=d.last_heartbeat.isoformat() if d.last_heartbeat else None,
            created_at=d.created_at.isoformat(),
        )
        for d in devices
    ]


@router.post("/heartbeat", response_model=HeartbeatResponse)
def device_heartbeat(
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
):
    device.last_heartbeat = utc_now()
    db.commit()

    return HeartbeatResponse(
        status="ACTIVE",
        device_id=device.id,
        server_time=utc_now().isoformat(),
        pending_tasks=[],
    )


@router.post("/{device_id}/revoke")
def revoke_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    device = db.query(Device).filter(Device.id == device_id, Device.user_id == current_user.id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    device.is_revoked = True
    db.commit()

    return {"status": "REVOKED", "device_id": device.id, "message": "Device authorization revoked successfully"}
