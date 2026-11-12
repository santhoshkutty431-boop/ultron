import shutil
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.core.config import settings
from backend.app.core.health_probes import probe_temporal_server
from backend.app.db.models import Device, ExecutionTrace, User
from backend.app.db.session import get_db

router = APIRouter(prefix="/system", tags=["System & Local Companion"])


class RegisterDeviceRequest(BaseModel):
    device_name: str
    device_type: str = "WINDOWS_PC"
    public_key: Optional[str] = None


@router.get("/devices")
def list_devices(owner: User = Depends(get_current_owner), db: Session = Depends(get_db)):
    """List registered local PC companion devices."""
    devices = db.query(Device).all()
    return [
        {
            "id": d.id,
            "device_name": d.device_name,
            "device_type": d.device_type,
            "is_revoked": d.is_revoked,
            "last_heartbeat": d.last_heartbeat.isoformat() if d.last_heartbeat else None,
            "created_at": d.created_at.isoformat()
        }
        for d in devices
    ]


@router.post("/devices")
def register_device(
    req: RegisterDeviceRequest,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Registers a Windows companion PC."""
    dev = Device(
        device_name=req.device_name.strip(),
        device_type=req.device_type,
        public_key=req.public_key,
        is_revoked=False
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return {
        "id": dev.id,
        "device_name": dev.device_name,
        "status": "REGISTERED"
    }


@router.get("/status")
def get_system_monitor():
    """Returns disk storage, genuine Temporal reachability, and FFmpeg capability."""
    disk = shutil.disk_usage(settings.LOCAL_STORAGE_DIR)
    temporal = probe_temporal_server(settings.TEMPORAL_ADDRESS, settings.TEMPORAL_NAMESPACE)
    return {
        "storage": {
            "total_gb": round(disk.total / (1024**3), 2),
            "used_gb": round(disk.used / (1024**3), 2),
            "free_gb": round(disk.free / (1024**3), 2),
            "path": settings.LOCAL_STORAGE_DIR,
        },
        "temporal": temporal,
        "ffmpeg": {
            "available": shutil.which("ffmpeg") is not None,
            "binary": shutil.which("ffmpeg"),
        },
    }


@router.get("/traces")
def get_execution_traces(
    limit: int = 50,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Returns recent execution traces for observability."""
    traces = db.query(ExecutionTrace).order_by(ExecutionTrace.created_at.desc()).limit(limit).all()
    return [
        {
            "id": t.id,
            "trace_id": t.trace_id,
            "task_name": t.task_name,
            "provider_name": t.provider_name,
            "status": t.status,
            "latency_ms": t.latency_ms,
            "estimated_cost": t.estimated_cost,
            "details": t.details,
            "created_at": t.created_at.isoformat()
        }
        for t in traces
    ]
