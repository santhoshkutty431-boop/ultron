"""
CREATOR OS — Monitoring Endpoints (Stage 8)
Exposes production health, host capacity metrics, and actionable system alerts.
"""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import User
from backend.app.db.session import get_db
from backend.app.modules.monitoring.system_monitor import SystemMonitor

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/health", status_code=status.HTTP_200_OK)
def get_monitoring_health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Lightweight health check endpoint for container orchestrators and load balancers."""
    monitor = SystemMonitor(db=db)
    db_health = monitor.check_database_health()
    storage_health = monitor.check_storage_health()

    is_healthy = db_health.status == "HEALTHY" and storage_health.status != "DOWN"
    return {
        "status": "UP" if is_healthy else "DOWN",
        "database": db_health.status,
        "storage": storage_health.status,
    }


@router.get("/system", status_code=status.HTTP_200_OK)
def get_system_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
) -> Dict[str, Any]:
    """Provides comprehensive operational status across all subsystem components."""
    monitor = SystemMonitor(db=db)
    return monitor.get_full_system_status(db=db)


@router.get("/alerts", status_code=status.HTTP_200_OK)
def get_active_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
) -> List[Dict[str, Any]]:
    """Lists current actionable alerts across storage, tokens, providers, and workflows."""
    monitor = SystemMonitor(db=db)
    alerts = monitor.collect_active_alerts(db=db)
    return [a.to_dict() for a in alerts]


@router.get("/stuck-workflows", status_code=status.HTTP_200_OK)
def get_stuck_workflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
) -> List[Dict[str, Any]]:
    """Identifies render or publishing jobs running abnormally long."""
    monitor = SystemMonitor(db=db)
    return monitor.detect_stuck_workflows(db=db)
