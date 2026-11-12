"""
CREATOR OS — System Health & Production Monitoring (Stage 8 + Stage 3A Hardening)
Continuously monitors host resources, database connectivity, actual service ports (Temporal,
Backend, Frontend, PostgreSQL), truthful AI provider configuration, media storage thresholds,
and stuck background workflows.
"""

import ctypes
import csv
import io
import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, text
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.health_probes import probe_tcp_service, probe_temporal_server
from backend.app.core.logging import get_logger
from backend.app.db.models import (
    ExecutionTrace,
    ProductionJob,
    PublishingJob,
    RenderJob,
    SocialAccount,
    utc_now,
)
from backend.app.modules.creator_brain.provider_registry import ProviderRegistry
from backend.app.modules.transcription.adapters.local_whisper import LocalWhisperTranscriptionAdapter

logger = get_logger("creator_os.monitoring")


def _get_windows_memory_bytes() -> Optional[Dict[str, int]]:
    """Reads actual physical and available RAM on Windows via GlobalMemoryStatusEx."""
    if os.name != "nt":
        return None

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
        return {
            "total_bytes": int(stat.ullTotalPhys),
            "available_bytes": int(stat.ullAvailPhys),
            "used_bytes": int(stat.ullTotalPhys - stat.ullAvailPhys),
            "memory_load_percent": int(stat.dwMemoryLoad),
        }
    return None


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
    status: str  # HEALTHY, UP, STOPPED, DEGRADED, DOWN, NOT_CONFIGURED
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
            dialect = session.bind.dialect.name if session.bind else ("sqlite" if "sqlite" in settings.DATABASE_URL else "postgresql")
            return ComponentHealth(
                name="database",
                status="HEALTHY",
                details={"engine": dialect, "database_url_scheme": settings.DATABASE_URL.split(":", 1)[0]},
            )
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return ComponentHealth(name="database", status="DOWN", details={"error": str(e)})

    def check_storage_health(self) -> ComponentHealth:
        storage_path = settings.LOCAL_STORAGE_DIR
        try:
            Path(storage_path).mkdir(parents=True, exist_ok=True)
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

    def check_ffmpeg_health(self) -> ComponentHealth:
        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            return ComponentHealth(
                name="ffmpeg",
                status="DOWN",
                details={"installed": False, "binary": None},
            )
        try:
            res = subprocess.run([ffmpeg_path, "-version"], capture_output=True, text=True, timeout=3)
            first_line = res.stdout.splitlines()[0] if res.stdout else ""
            if res.returncode == 0:
                return ComponentHealth(
                    name="ffmpeg",
                    status="UP",
                    details={"installed": True, "binary": ffmpeg_path, "version": first_line},
                )
        except Exception as exc:
            return ComponentHealth(
                name="ffmpeg",
                status="DEGRADED",
                details={"installed": True, "binary": ffmpeg_path, "error": str(exc)},
            )
        return ComponentHealth(
            name="ffmpeg",
            status="DEGRADED",
            details={"installed": True, "binary": ffmpeg_path},
        )

    def check_temporal_health(self, timeout: float = 0.4) -> ComponentHealth:
        """
        Actively probes Temporal gRPC socket. Never marks Temporal UP merely because CLI is installed.
        """
        probe = probe_temporal_server(settings.TEMPORAL_ADDRESS, settings.TEMPORAL_NAMESPACE, timeout=timeout)
        return ComponentHealth(
            name="temporal",
            status=probe["status"],
            details=probe,
        )

    def check_ai_providers_health(self) -> ComponentHealth:
        """
        Truthfully inspects configured AI provider credentials matching Settings & ProviderRegistry.
        """
        external_ai = {
            "text": {
                "configured": bool(settings.TEXT_MODEL_API_KEY and settings.TEXT_MODEL_API_KEY.strip()),
                "provider": settings.TEXT_MODEL_PROVIDER or "NOT_CONFIGURED",
            },
            "transcription": {
                "configured": bool(settings.TRANSCRIPTION_API_KEY and settings.TRANSCRIPTION_API_KEY.strip()),
                "provider": settings.TRANSCRIPTION_PROVIDER or "NOT_CONFIGURED",
            },
            "image": {
                "configured": bool(settings.IMAGE_PROVIDER_API_KEY and settings.IMAGE_PROVIDER_API_KEY.strip()),
                "provider": settings.IMAGE_PROVIDER or "NOT_CONFIGURED",
            },
            "video": {
                "configured": bool(settings.VIDEO_PROVIDER_API_KEY and settings.VIDEO_PROVIDER_API_KEY.strip()),
                "provider": settings.VIDEO_PROVIDER or "NOT_CONFIGURED",
            },
            "speech": {
                "configured": bool(settings.SPEECH_PROVIDER_API_KEY and settings.SPEECH_PROVIDER_API_KEY.strip()),
                "provider": settings.SPEECH_PROVIDER or "NOT_CONFIGURED",
            },
        }
        configured_list = [k for k, v in external_ai.items() if v["configured"]]
        unconfigured_list = [k for k, v in external_ai.items() if not v["configured"]]
        local_whisper_ready = LocalWhisperTranscriptionAdapter().is_configured()
        social_oauth = {
            "youtube": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
            "instagram": bool(settings.META_APP_ID and settings.META_APP_SECRET),
        }

        status = "HEALTHY" if len(configured_list) >= 1 else "NOT_CONFIGURED"
        return ComponentHealth(
            name="ai_providers",
            status=status,
            details={
                "configured_providers": configured_list,
                "unconfigured_providers": unconfigured_list,
                "total_configured": len(configured_list),
                "capabilities": external_ai,
                "local_whisper_configured": local_whisper_ready,
                "social_oauth_configured": social_oauth,
            },
        )

    def get_provider_configuration_report(self) -> Dict[str, Any]:
        """Combines ProviderRegistry capability status with runtime & OAuth checks."""
        registry = ProviderRegistry()
        statuses = [s.model_dump() for s in registry.list_all_statuses()]
        ai_health = self.check_ai_providers_health()
        temporal_health = self.check_temporal_health()
        return {
            "summary": ai_health.details,
            "overall_ai_status": ai_health.status,
            "registry_capabilities": statuses,
            "temporal_runtime": temporal_health.to_dict(),
            "env_file_exists": (Path(__file__).resolve().parents[4] / ".env").is_file(),
        }

    def check_local_service_ports(self) -> Dict[str, Any]:
        """Performs real TCP connection checks on standard Creator OS local ports."""
        targets = {
            "backend_api": ("127.0.0.1", 8000),
            "frontend_web": ("127.0.0.1", 3000),
            "postgresql": ("127.0.0.1", 5432),
            "temporal_grpc": ("127.0.0.1", 7233),
            "temporal_ui": ("127.0.0.1", 8233),
            "redis": ("127.0.0.1", 6379),
        }
        return {name: probe_tcp_service(host, port) for name, (host, port) in targets.items()}

    def _list_dev_processes(self) -> List[Dict[str, Any]]:
        """Safely enumerates relevant dev/media OS processes without exposing secrets."""
        interesting = {"python.exe", "node.exe", "postgres.exe", "temporal.exe", "ffmpeg.exe", "uvicorn.exe"}
        results: List[Dict[str, Any]] = []
        if os.name == "nt":
            try:
                proc = subprocess.run(
                    ["tasklist", "/FO", "CSV", "/NH"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                if proc.returncode == 0:
                    reader = csv.reader(io.StringIO(proc.stdout))
                    for row in reader:
                        if len(row) >= 5 and row[0].lower() in interesting:
                            results.append({
                                "image_name": row[0],
                                "pid": int(row[1]) if row[1].isdigit() else row[1],
                                "memory_usage": row[4],
                            })
            except Exception as exc:
                logger.warning(f"Failed enumerating Windows dev processes: {exc}")
        return results[:40]

    def get_pc_diagnostics(self) -> Dict[str, Any]:
        """Safe read-only host OS, CPU, RAM, storage, binary, and port diagnostics."""
        storage_health = self.check_storage_health()
        ffmpeg_health = self.check_ffmpeg_health()
        temporal_health = self.check_temporal_health()
        mem = _get_windows_memory_bytes()
        mem_summary = None
        if mem:
            mem_summary = {
                "total_gb": round(mem["total_bytes"] / (1024**3), 2),
                "available_gb": round(mem["available_bytes"] / (1024**3), 2),
                "used_gb": round(mem["used_bytes"] / (1024**3), 2),
                "memory_load_percent": mem["memory_load_percent"],
            }

        tools = {
            name: shutil.which(name)
            for name in ["git", "python", "node", "pnpm", "ffmpeg", "ffprobe", "temporal", "psql", "ollama", "docker"]
        }

        return {
            "os": platform.platform(),
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
            "cpu_logical_processors": os.cpu_count(),
            "memory": mem_summary,
            "storage": storage_health.details,
            "installed_binaries": {k: (v is not None) for k, v in tools.items()},
            "binary_paths": {k: v for k, v in tools.items() if v},
            "ffmpeg": ffmpeg_health.details,
            "temporal": temporal_health.details,
            "service_ports": self.check_local_service_ports(),
            "active_dev_processes": self._list_dev_processes(),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def detect_stuck_workflows(self, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        session = db or self.db
        if not session:
            return []

        stuck_items: List[Dict[str, Any]] = []
        now = utc_now()

        try:
            render_jobs = session.query(RenderJob).filter(RenderJob.status.in_(["RUNNING", "RENDERING"])).all()
            for rj in render_jobs:
                created = rj.created_at if (rj.created_at.tzinfo is not None) else rj.created_at.replace(tzinfo=timezone.utc)
                age_minutes = (now - created).total_seconds() / 60.0
                if age_minutes > 60.0:
                    stuck_items.append({
                        "job_type": "RENDER",
                        "job_id": rj.id,
                        "age_minutes": round(age_minutes, 1),
                        "status": rj.status,
                    })
        except Exception as e:
            logger.warning(f"Error checking render jobs: {e}")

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

    def get_workflow_overview(self, db: Optional[Session] = None, limit: int = 20) -> Dict[str, Any]:
        """Returns live Temporal + worker poller status, stuck workflow checks, and recent persisted jobs/traces."""
        session = db or self.db
        temporal = self.check_temporal_health()
        try:
            from backend.app.modules.workflows.temporal_client import TemporalWorkflowService

            temporal_details = TemporalWorkflowService().probe_connectivity(check_worker=True)
        except Exception as exc:
            temporal_details = {**temporal.details, "worker_online": False, "probe_error": str(exc)}

        stuck = self.detect_stuck_workflows(session)

        prod_jobs: List[Dict[str, Any]] = []
        render_jobs: List[Dict[str, Any]] = []
        pub_jobs: List[Dict[str, Any]] = []
        traces: List[Dict[str, Any]] = []

        if session:
            for pj in session.query(ProductionJob).order_by(desc(ProductionJob.created_at)).limit(limit).all():
                prod_jobs.append({
                    "id": pj.id,
                    "project_id": pj.project_id,
                    "pipeline_type": getattr(pj, "pipeline_type", None),
                    "status": pj.status,
                    "current_step": getattr(pj, "current_step", None),
                    "progress_percent": getattr(pj, "progress_percent", 0),
                    "temporal_workflow_id": getattr(pj, "temporal_workflow_id", None),
                    "temporal_run_id": getattr(pj, "temporal_run_id", None),
                    "heartbeat_at": pj.heartbeat_at.isoformat() if getattr(pj, "heartbeat_at", None) else None,
                    "heartbeat_detail": getattr(pj, "heartbeat_detail", None),
                    "attempt_count": getattr(pj, "attempt_count", 0),
                    "error_code": getattr(pj, "error_code", None),
                    "created_at": pj.created_at.isoformat() if pj.created_at else None,
                })
            for rj in session.query(RenderJob).order_by(desc(RenderJob.created_at)).limit(limit).all():
                render_jobs.append({
                    "id": rj.id,
                    "edl_id": rj.edl_id,
                    "version_number": rj.version_number,
                    "status": rj.status,
                    "stage": rj.stage,
                    "progress_percent": rj.progress_percent,
                    "temporal_workflow_id": getattr(rj, "temporal_workflow_id", None),
                    "heartbeat_at": rj.heartbeat_at.isoformat() if getattr(rj, "heartbeat_at", None) else None,
                    "heartbeat_detail": getattr(rj, "heartbeat_detail", None),
                    "created_at": rj.created_at.isoformat() if rj.created_at else None,
                })
            for pub in session.query(PublishingJob).order_by(desc(PublishingJob.created_at)).limit(limit).all():
                pub_jobs.append({
                    "id": pub.id,
                    "project_id": pub.project_id,
                    "platform": pub.platform,
                    "status": pub.status,
                    "created_at": pub.created_at.isoformat() if pub.created_at else None,
                })
            for tr in session.query(ExecutionTrace).order_by(desc(ExecutionTrace.created_at)).limit(limit).all():
                traces.append({
                    "id": tr.id,
                    "trace_id": tr.trace_id,
                    "task_name": tr.task_name,
                    "status": tr.status,
                    "latency_ms": tr.latency_ms,
                    "created_at": tr.created_at.isoformat() if tr.created_at else None,
                })

        return {
            "temporal": {**temporal.to_dict(), "details": temporal_details},
            "stuck_workflows_count": len(stuck),
            "stuck_workflows": stuck,
            "recent_production_jobs": prod_jobs,
            "recent_render_jobs": render_jobs,
            "recent_publishing_jobs": pub_jobs,
            "recent_execution_traces": traces,
        }

    def collect_active_alerts(self, db: Optional[Session] = None) -> List[AlertItem]:
        session = db or self.db
        alerts: List[AlertItem] = []
        now_iso = datetime.now(timezone.utc).isoformat()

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

        ai_health = self.check_ai_providers_health()
        if ai_health.status == "NOT_CONFIGURED":
            alerts.append(
                AlertItem(
                    alert_id="ALERT_NO_AI_PROVIDERS",
                    severity="WARNING",
                    title="No External AI Provider Configured",
                    message="Zero external AI providers are configured with API keys (TEXT_MODEL_API_KEY, TRANSCRIPTION_API_KEY, etc.).",
                    component="ai_providers",
                    recommended_action="Run locally via Antigravity operator / local engines or configure TEXT_MODEL_API_KEY and TRANSCRIPTION_API_KEY in .env.",
                    created_at=now_iso,
                )
            )

        temporal_health = self.check_temporal_health()
        if temporal_health.status != "UP":
            alerts.append(
                AlertItem(
                    alert_id="ALERT_TEMPORAL_STOPPED",
                    severity="INFO",
                    title="Temporal Server Not Running",
                    message=f"Temporal server is stopped / unreachable at {settings.TEMPORAL_ADDRESS}.",
                    component="temporal",
                    recommended_action="Start optional Temporal server via 'python scripts/creator_os_dev.py start --with-temporal' when async workflows are needed.",
                    created_at=now_iso,
                )
            )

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
            self.check_ffmpeg_health(),
            self.check_temporal_health(),
            self.check_ai_providers_health(),
        ]
        alerts = self.collect_active_alerts(session)
        stuck = self.detect_stuck_workflows(session)
        service_ports = self.check_local_service_ports()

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
            "service_ports": service_ports,
            "active_alerts": [a.to_dict() for a in alerts],
            "stuck_workflows_count": len(stuck),
            "stuck_workflows": stuck,
        }
