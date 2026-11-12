import os
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.health_probes import probe_tcp_service
from backend.app.db.session import get_db
from backend.app.modules.monitoring.system_monitor import SystemMonitor

router = APIRouter()


@router.get("/health", tags=["Health"])
def get_system_health(db: Session = Depends(get_db)):
    """Comprehensive health check verifying DB, FFmpeg, Temporal server reachability, and storage."""
    monitor = SystemMonitor(db=db)
    db_health = monitor.check_database_health()
    ffmpeg_health = monitor.check_ffmpeg_health()
    temporal_health = monitor.check_temporal_health()
    storage_health = monitor.check_storage_health()
    frontend_probe = probe_tcp_service("127.0.0.1", 3000)

    db_ok = db_health.status == "HEALTHY"
    ffmpeg_ok = ffmpeg_health.status == "UP"
    storage_ok = storage_health.status != "DOWN"
    overall_status = "HEALTHY" if (db_ok and ffmpeg_ok and storage_ok) else "DEGRADED"

    return {
        "status": overall_status,
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "services": {
            "database": {
                "status": "UP" if db_ok else "DOWN",
                "details": db_health.details,
                "error": db_health.details.get("error"),
            },
            "ffmpeg": {
                "status": ffmpeg_health.status,
                "binary": ffmpeg_health.details.get("binary"),
            },
            "temporal": temporal_health.details,
            "frontend": {
                "status": frontend_probe["status"],
                "reachable": frontend_probe["reachable"],
                "port": frontend_probe["port"],
            },
            "storage": {
                "status": "UP" if os.path.exists(settings.LOCAL_STORAGE_DIR) and storage_ok else "DOWN",
                "path": settings.LOCAL_STORAGE_DIR,
            },
        },
    }


@router.get("/version", tags=["Health"])
def get_version():
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }
