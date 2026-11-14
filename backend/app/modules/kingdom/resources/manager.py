"""
ULTRON Stage 9: Hardware Telemetry & Resource Manager
Tracks:
- Host CPU, Memory, GPU, Storage metrics.
- Token velocity, provider costs, and active concurrency limits.
- Dynamic backpressure and load throttling.
"""

from __future__ import annotations
import datetime
import logging
import os
import shutil
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import psutil
from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.kingdom.db_models import (
    UltronResourceRecord,
    utc_now,
)

logger = logging.getLogger("ultron.kingdom.resources")


@dataclass
class ResourceMetrics:
    cpu_percent: float
    ram_used_mb: float
    ram_total_mb: float
    ram_percent: float
    gpu_percent: Optional[float]
    gpu_memory_used_mb: Optional[float]
    storage_used_gb: float
    storage_total_gb: float
    active_workers: int
    running_missions: int
    total_tokens_consumed: int
    cumulative_cost_dollars: float
    is_throttled: bool
    recorded_at: str


class KingdomResourceManager:
    """
    Monitors host system resources and Kingdom workload metrics.
    Enforces concurrency limits and applies backpressure when thresholds are breached.
    """

    CPU_THROTTLE_THRESHOLD = 85.0
    RAM_THROTTLE_THRESHOLD = 90.0
    MAX_CONCURRENT_WORKERS = 8

    def __init__(self) -> None:
        self._total_tokens_consumed = 0
        self._cumulative_cost = 0.0
        self._active_workers_count = 0
        self._running_missions_count = 0

    def record_usage(self, tokens: int, cost_dollars: float = 0.0) -> None:
        self._total_tokens_consumed += tokens
        self._cumulative_cost += cost_dollars

    def set_workload(self, active_workers: int, running_missions: int) -> None:
        self._active_workers_count = active_workers
        self._running_missions_count = running_missions

    def get_metrics_snapshot(self, db: Optional[Session] = None) -> ResourceMetrics:
        """
        Captures real-time host hardware metrics and kingdom usage statistics.
        """
        # CPU & RAM
        cpu_pct = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        ram_used_mb = round(mem.used / (1024 * 1024), 1)
        ram_total_mb = round(mem.total / (1024 * 1024), 1)
        ram_pct = mem.percent

        # Disk
        disk = shutil.disk_usage(os.getcwd())
        storage_used_gb = round(disk.used / (1024 * 1024 * 1024), 2)
        storage_total_gb = round(disk.total / (1024 * 1024 * 1024), 2)

        # GPU placeholder (safe fallback if no CUDA/Nvidia driver)
        gpu_pct = None
        gpu_mem_used_mb = None

        # Check backpressure conditions
        is_throttled = (
            (cpu_pct > self.CPU_THROTTLE_THRESHOLD)
            or (ram_pct > self.RAM_THROTTLE_THRESHOLD)
            or (self._active_workers_count >= self.MAX_CONCURRENT_WORKERS)
        )

        now_iso = utc_now().isoformat()
        snapshot = ResourceMetrics(
            cpu_percent=cpu_pct,
            ram_used_mb=ram_used_mb,
            ram_total_mb=ram_total_mb,
            ram_percent=ram_pct,
            gpu_percent=gpu_pct,
            gpu_memory_used_mb=gpu_mem_used_mb,
            storage_used_gb=storage_used_gb,
            storage_total_gb=storage_total_gb,
            active_workers=self._active_workers_count,
            running_missions=self._running_missions_count,
            total_tokens_consumed=self._total_tokens_consumed,
            cumulative_cost_dollars=round(self._cumulative_cost, 4),
            is_throttled=is_throttled,
            recorded_at=now_iso,
        )

        # Optionally persist record
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if db:
            try:
                rec = UltronResourceRecord(
                    cpu_percent=cpu_pct,
                    ram_used_mb=ram_used_mb,
                    ram_total_mb=ram_total_mb,
                    ram_percent=ram_pct,
                    gpu_percent=gpu_pct,
                    gpu_memory_used_mb=gpu_mem_used_mb,
                    storage_used_gb=storage_used_gb,
                    storage_total_gb=storage_total_gb,
                    active_workers=self._active_workers_count,
                    running_missions=self._running_missions_count,
                    total_tokens_consumed=self._total_tokens_consumed,
                    cumulative_cost_dollars=round(self._cumulative_cost, 4),
                    is_throttled=is_throttled,
                )
                db.add(rec)
                db.commit()
            except Exception as e:
                logger.warning("Failed to persist resource metrics: %s", e)
            finally:
                if owns_db:
                    db.close()

        return snapshot

    def check_capacity(self) -> Dict[str, Any]:
        """Checks whether the system can accept new tasks without throttling."""
        metrics = self.get_metrics_snapshot()
        available_slots = max(0, self.MAX_CONCURRENT_WORKERS - metrics.active_workers)
        can_accept = not metrics.is_throttled and available_slots > 0

        return {
            "can_accept_tasks": can_accept,
            "is_throttled": metrics.is_throttled,
            "available_worker_slots": available_slots,
            "active_workers": metrics.active_workers,
            "cpu_percent": metrics.cpu_percent,
            "ram_percent": metrics.ram_percent,
        }


# Global singleton instance
global_resource_manager = KingdomResourceManager()
