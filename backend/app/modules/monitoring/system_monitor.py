"""
CREATOR OS — System Health & Production Monitoring (Stage 8)
Continuously monitors host resources, database connectivity, external AI providers,
media storage thresholds, and stuck background workflows.
Generates actionable alerts with clear remediation guidance.
"""

import os
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.db.models import PublishingJob, RenderJob, SocialAccount, utc_now

logger = get_logger("creator_os.monitoring")


@dataclass
class AlertItem:
    alert_id: str
    severity: str  # CRITICAL, WARNING, INFO
    title: str
    message: str
    component: str
    recommended_action: str
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ComponentHealth:
    name: str
    status: str  # HEALTHY, DEGRADED, DOWN, NOT_CONFIGURED
    details: Dict[str, Any] = field(default_factory=dict)
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SystemMonitor:
    """
    Central production health and resource monitor for CREATOR OS.
    """

    def __init__(self, db: Optional[Session] = None):
        self.db = db

    def check_database_health(self, db: Optional[Session] = None) -> ComponentHealth:
        session = db or self.db
        if not session:
            return ComponentHealth(name="database", status="NOT_CONFIGURED", details={"error": "No DB session provided"})

        try:
            session.execute(text("SELECT 1"))
            return ComponentHealth(
                name="database",
                status="HEALTHY",
                details={"engine": "sqlite" if "sqlite" in settings.DATABASE_URL else "postgresql"},
            )
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return ComponentHealth(name="database", status="DOWN", details={"error": str(e)})

    def check_storage_health(self) -> ComponentHealth:
        storage_path = settings.LOCAL_STORAGE_DIR
        try:
            total, used, free = shutil.disk_usage(storage_path)
            usage_pct = round((used / total) * 100, 2)
            free_gb = round(free / (1024**3), 2)
            total_gb = round(total / (1024**3), 2)

            status = "HEALTHY"
            if usage_pct >= 95.0:
                status = "DOWN"
            elif usage_pct >= 85.0:
                status = "DEGRADED"

            return ComponentHealth(
                name="media_storage",
                status=status,
                details={
                    "path": str(storage_path),
                    "usage_percent": usage_pct,
                    "free_gb": free_gb,
                    "total_gb": total_gb,
                },
            )
        except Exception as e:
            return ComponentHealth(
                name="media_storage",
                status="DEGRADED",
                details={"path": str(storage_path), "error": str(e)},
            )

    def check_ai_providers_health(self) -> ComponentHealth:
        """
        Truthfully inspects configured AI provider credentials.
        """
        providers = {
            "openai": bool(getattr(settings, "OPENAI_API_KEY", None)),
            "anthropic": bool(getattr(settings, "ANTHROPIC_API_KEY", None)),
            "gemini": bool(getattr(settings, "GEMINI_API_KEY", None)),
            "groq": bool(getattr(settings, "GROQ_API_KEY", None)),
        }
        active_count = sum(1 for v in providers.values() if v)
        status = "HEALTHY" if active_count >= 1 else "NOT_CONFIGURED"

        return ComponentHealth(
            name="ai_providers",
            status=status,
            details={
                "configured_providers": [k for k, v in providers.items() if v],
                "unconfigured_providers": [k for k, v in providers.items() if not v],
                "total_configured": active_count,
            },
        )

    def detect_stuck_workflows(self, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        session = db or self.db
        if not session:
            return []

        stuck_items: List[Dict[str, Any]] = []
        now = utc_now()

        # Check Render Jobs in RUNNING or RENDERING status
        try:
            render_jobs = session.query(RenderJob).filter(RenderJob.status.in_(["RUNNING", "RENDERING"])).all()
            for rj in render_jobs:
                created = rj.created_at if (rj.created_at.tzinfo is not None) else rj.created_at.replace(tzinfo=timezone.utc)
                age_minutes = (now - created).total_seconds() / 60.0
                if age_minutes > 60.0:  # > 1 hour
                    stuck_items.append({
                        "job_type": "RENDER",
                        "job_id": rj.id,
                        "age_minutes": round(age_minutes, 1),
                        "status": rj.status,
                    })
        except Exception as e:
            logger.warning(f"Error checking render jobs: {e}")

        # Check Publishing Jobs in IN_PROGRESS status
        try:
            pub_jobs = session.query(PublishingJob).filter(PublishingJob.status == "IN_PROGRESS").all()
            for pj in pub_jobs:
                created = pj.created_at if (pj.created_at.tzinfo is not None) else pj.created_at.replace(tzinfo=timezone.utc)
                age_minutes = (now - created).total_seconds() / 60.0
                if age_minutes > 60.0:
                    stuck_items.append({
                        "job_type": "PUBLISHING",
                        "job_id": pj.id,
                        "age_minutes": round(age_minutes, 1),
                        "status": pj.status,
                    })
        except Exception as e:
            logger.warning(f"Error checking publishing jobs: {e}")

        return stuck_items

    def collect_active_alerts(self, db: Optional[Session] = None) -> List[AlertItem]:
        session = db or self.db
        alerts: List[AlertItem] = []
        now_iso = datetime.now(timezone.utc).isoformat()

        # 1. DB Alert
        db_health = self.check_database_health(session)
        if db_health.status == "DOWN":
            alerts.append(
                AlertItem(
                    alert_id="ALERT_DB_DOWN",
                    severity="CRITICAL",
                    title="Database Unreachable",
                    message=f"Database query failed: {db_health.details.get('error')}",
                    component="database",
                    recommended_action="Verify database service status and connection parameters.",
                    created_at=now_iso,
                )
            )

        # 2. Storage Alert
        storage_health = self.check_storage_health()
        usage_pct = storage_health.details.get("usage_percent", 0.0)
        if usage_pct >= 95.0:
            alerts.append(
                AlertItem(
                    alert_id="ALERT_STORAGE_CRITICAL",
                    severity="CRITICAL",
                    title="Media Storage Almost Full",
                    message=f"Local media disk is {usage_pct}% full ({storage_health.details.get('free_gb')} GB remaining).",
                    component="media_storage",
                    recommended_action="Purge unreferenced intermediate render caches or attach expanded disk volume.",
                    created_at=now_iso,
                )
            )
        elif usage_pct >= 85.0:
            alerts.append(
                AlertItem(
                    alert_id="ALERT_STORAGE_WARNING",
                    severity="WARNING",
                    title="Media Storage High",
                    message=f"Local media disk usage is {usage_pct}%.",
                    component="media_storage",
                    recommended_action="Archive old project master files to cloud cold storage.",
                    created_at=now_iso,
                )
            )

        # 3. AI Provider Alert
        ai_health = self.check_ai_providers_health()
        if ai_health.status == "NOT_CONFIGURED":
            alerts.append(
                AlertItem(
                    alert_id="ALERT_NO_AI_PROVIDERS",
                    severity="WARNING",
                    title="No AI Provider Configured",
                    message="Zero external AI providers are configured with active API keys.",
                    component="ai_providers",
                    recommended_action="Configure at least one provider (OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY) in .env.",
                    created_at=now_iso,
                )
            )

        # 4. Stuck Workflow Alerts
        stuck = self.detect_stuck_workflows(session)
        for s in stuck:
            alerts.append(
                AlertItem(
                    alert_id=f"ALERT_STUCK_{s['job_type']}_{s['job_id'][:8]}",
                    severity="WARNING",
                    title=f"Stuck {s['job_type']} Workflow Detected",
                    message=f"{s['job_type']} job {s['job_id']} has been in {s['status']} for {s['age_minutes']} minutes.",
                    component="workflow_engine",
                    recommended_action="Inspect worker logs or cancel and restart the job via the approval console.",
                    created_at=now_iso,
                )
            )

        # 5. Token Expiry Alerts (within 48 hours)
        if session:
            try:
                now_dt = utc_now()
                accounts = session.query(SocialAccount).filter(SocialAccount.status == "CONNECTED").all()
                for acc in accounts:
                    if acc.token_expires_at:
                        exp = acc.token_expires_at if (acc.token_expires_at.tzinfo is not None) else acc.token_expires_at.replace(tzinfo=timezone.utc)
                        hours_left = (exp - now_dt).total_seconds() / 3600.0
                        if 0 <= hours_left <= 48.0:
                            alerts.append(
                                AlertItem(
                                    alert_id=f"ALERT_TOKEN_EXPIRING_{acc.id[:8]}",
                                    severity="WARNING",
                                    title=f"Social Token Expiring Soon ({acc.platform})",
                                    message=f"Access token for {acc.account_handle} expires in {hours_left:.1f} hours.",
                                    component="social_publishing",
                                    recommended_action="Perform OAuth re-authorization to renew the long-lived publishing token.",
                                    created_at=now_iso,
                                )
                            )
            except Exception as e:
                logger.warning(f"Error checking token expiries: {e}")

        return alerts

    def get_full_system_status(self, db: Optional[Session] = None) -> Dict[str, Any]:
        session = db or self.db
        components = [
            self.check_database_health(session),
            self.check_storage_health(),
            self.check_ai_providers_health(),
        ]
        alerts = self.collect_active_alerts(session)
        stuck = self.detect_stuck_workflows(session)

        # Overall system state: DOWN if any component DOWN or CRITICAL alert, DEGRADED if any DEGRADED/WARNING, else HEALTHY
        statuses = [c.status for c in components]
        severities = [a.severity for a in alerts]

        if "DOWN" in statuses or "CRITICAL" in severities:
            overall = "DOWN"
        elif "DEGRADED" in statuses or "WARNING" in severities:
            overall = "DEGRADED"
        else:
            overall = "HEALTHY"

        return {
            "overall_status": overall,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "components": [c.to_dict() for c in components],
            "active_alerts": [a.to_dict() for a in alerts],
            "stuck_workflows_count": len(stuck),
            "stuck_workflows": stuck,
        }
