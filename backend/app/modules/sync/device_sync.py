"""
CREATOR OS — PC + Cloud Hybrid Device Synchronization (Stage 8)
Coordinates seamless handoffs between local PC creator workstations and cloud backend.
Ensures cloud workflows (transcriptions, scheduled publishing, approvals) persist when PC is offline,
and seamlessly reconciles state upon PC reconnection.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import Device, PublishingJob, RenderJob, utc_now

logger = get_logger("creator_os.sync.device")


@dataclass
class SyncReconciliationReport:
    device_id: str
    reconnected_at: str
    offline_published_jobs: List[Dict[str, Any]] = field(default_factory=list)
    pending_local_actions: List[Dict[str, Any]] = field(default_factory=list)
    sync_status: str = "SYNCHRONIZED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "reconnected_at": self.reconnected_at,
            "offline_published_jobs": self.offline_published_jobs,
            "pending_local_actions": self.pending_local_actions,
            "sync_status": self.sync_status,
        }


class HybridDeviceSyncManager:
    """
    Coordinates state synchronization between local creator PC instances and cloud workers.
    """

    def __init__(self, db: Session):
        self.db = db

    def record_heartbeat(
        self,
        device_id: str,
        user_id: str,
        system_info: Optional[Dict[str, Any]] = None,
    ) -> Device:
        """Records device online pulse with hardware capabilities."""
        dev = self.db.query(Device).filter(Device.id == device_id).first()
        now = utc_now()
        if not dev:
            dev = Device(
                id=device_id,
                user_id=user_id,
                device_name=system_info.get("device_name", "Creator PC") if system_info else "Creator PC",
                device_type="PC_WORKSTATION",
                is_revoked=False,
                last_heartbeat=now,
            )
            self.db.add(dev)
        else:
            dev.is_revoked = False
            dev.last_heartbeat = now

        self.db.commit()
        self.db.refresh(dev)
        return dev

    def reconcile_on_reconnect(self, device_id: str, since_timestamp: Optional[datetime] = None) -> SyncReconciliationReport:
        """
        Gathers events completed by cloud while the creator PC was disconnected.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        cutoff = since_timestamp or (utc_now())

        # 1. Check jobs published in cloud while PC was offline
        published_jobs = (
            self.db.query(PublishingJob)
            .filter(PublishingJob.status == "PUBLISHED")
            .filter(PublishingJob.updated_at >= cutoff)
            .all()
        )

        offline_published: List[Dict[str, Any]] = []
        for pj in published_jobs:
            offline_published.append({
                "job_id": pj.id,
                "platform": pj.platform,
                "remote_media_id": pj.remote_media_id,
                "published_url": pj.published_url,
                "published_at": pj.updated_at.isoformat() if pj.updated_at else now_iso,
            })

        # 2. Check pending approvals needing creator attention
        from backend.app.db.models import ApprovalRequest
        pending_approvals = (
            self.db.query(ApprovalRequest)
            .filter(ApprovalRequest.status == "PENDING_APPROVAL")
            .all()
        )

        pending_actions: List[Dict[str, Any]] = []
        for app in pending_approvals:
            pending_actions.append({
                "action_type": "PENDING_APPROVAL",
                "request_id": app.id,
                "project_id": app.project_id,
                "title": app.title,
                "created_at": app.created_at.isoformat() if app.created_at else now_iso,
            })

        logger.info(
            f"Device {device_id} reconciled: {len(offline_published)} offline published jobs, "
            f"{len(pending_actions)} pending creator actions."
        )

        return SyncReconciliationReport(
            device_id=device_id,
            reconnected_at=now_iso,
            offline_published_jobs=offline_published,
            pending_local_actions=pending_actions,
            sync_status="SYNCHRONIZED",
        )
