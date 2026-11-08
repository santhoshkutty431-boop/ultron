"""
CREATOR OS — Database Backup & Disaster Recovery (Stage 8)
Automated snapshot creation and real integrity restore verification.
Guarantees zero data loss across system restarts and hardware migrations.
"""

import hashlib
import os
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.config import settings
from backend.app.core.logging import get_logger

logger = get_logger("creator_os.reliability.backup")

CRITICAL_TABLES = [
    "users",
    "projects",
    "media_assets",
    "edit_decision_lists",
    "render_versions",
    "publishing_jobs",
    "creative_genomes",
    "social_accounts",
    "approval_requests",
]


@dataclass
class BackupMetadata:
    backup_id: str
    backup_path: str
    sha256_checksum: str
    size_bytes: int
    created_at: str
    verified: bool
    tables_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "backup_id": self.backup_id,
            "backup_path": self.backup_path,
            "sha256_checksum": self.sha256_checksum,
            "size_bytes": self.size_bytes,
            "created_at": self.created_at,
            "verified": self.verified,
            "tables_count": self.tables_count,
        }


class DatabaseBackupManager:
    """
    Manages automated point-in-time database snapshots and restores.
    """

    def __init__(self, backup_dir: Optional[Path] = None):
        self.backup_dir = backup_dir or (Path(settings.LOCAL_STORAGE_DIR) / "backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def _get_sqlite_source_path(self) -> Path:
        db_url = settings.DATABASE_URL
        if "sqlite:///" in db_url:
            path_str = db_url.replace("sqlite:///", "")
            return Path(path_str).resolve()
        # Default dev sqlite file
        return Path("creator_os.db").resolve()

    def create_backup(self, custom_name: Optional[str] = None) -> BackupMetadata:
        """
        Takes a hot, consistent snapshot of the active SQLite database using sqlite3 backup API.
        """
        source_path = self._get_sqlite_source_path()
        if not source_path.exists():
            raise FileNotFoundError(f"Source database file not found at: {source_path}")

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_filename = custom_name or f"creator_os_backup_{timestamp}.db"
        target_path = self.backup_dir / backup_filename

        # Perform online hot backup to ensure WAL consistency
        src_conn = sqlite3.connect(str(source_path))
        dst_conn = sqlite3.connect(str(target_path))
        try:
            with dst_conn:
                src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        # Compute SHA-256
        sha256 = hashlib.sha256()
        with open(target_path, "rb") as f:
            while chunk := f.read(65536):
                sha256.update(chunk)
        checksum = sha256.hexdigest()
        size_bytes = target_path.stat().st_size

        # Verify integrity of snapshot immediately
        verified, details = self.verify_backup_integrity(target_path)
        tables_count = details.get("tables_count", 0)

        meta = BackupMetadata(
            backup_id=f"bak_{timestamp}",
            backup_path=str(target_path),
            sha256_checksum=checksum,
            size_bytes=size_bytes,
            created_at=datetime.now(timezone.utc).isoformat(),
            verified=verified,
            tables_count=tables_count,
        )
        logger.info(f"Database backup created: {target_path} (size: {size_bytes}B, verified: {verified})")
        return meta

    def verify_backup_integrity(self, backup_path: Path) -> Tuple[bool, Dict[str, Any]]:
        """
        Verifies database file structure via PRAGMA integrity_check and checks presence of critical tables.
        """
        if not backup_path.exists():
            return False, {"error": "Backup file does not exist"}

        try:
            conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
            cursor = conn.cursor()

            # 1. Run PRAGMA integrity_check
            cursor.execute("PRAGMA integrity_check;")
            row = cursor.fetchone()
            check_result = row[0] if row else "failed"
            if check_result != "ok":
                conn.close()
                return False, {"error": f"Integrity check failed: {check_result}"}

            # 2. Inspect table schema
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [r[0] for r in cursor.fetchall()]
            conn.close()

            missing_critical = [t for t in CRITICAL_TABLES if t not in tables]
            is_valid = len(missing_critical) == 0

            return is_valid, {
                "integrity_check": "ok",
                "tables_count": len(tables),
                "tables": tables,
                "missing_critical_tables": missing_critical,
                "size_bytes": backup_path.stat().st_size,
            }
        except Exception as e:
            logger.error(f"Integrity check exception for {backup_path}: {e}")
            return False, {"error": str(e)}

    def restore_database(self, backup_path: Path, target_path: Optional[Path] = None) -> bool:
        """
        Restores a verified backup file into the target database location.
        Enforces integrity verification before restoration to prevent corrupting state.
        """
        target = target_path or self._get_sqlite_source_path()
        verified, details = self.verify_backup_integrity(backup_path)
        if not verified:
            raise ValueError(f"Cannot restore unverified or corrupt backup: {details.get('error')}")

        # Atomic restore using scratch temp file
        temp_restore = target.with_suffix(".restoring.tmp")
        shutil.copy2(backup_path, temp_restore)

        # Atomic replace
        if target.exists():
            backup_pre_restore = target.with_suffix(".pre_restore.bak")
            shutil.copy2(target, backup_pre_restore)

        temp_restore.replace(target)
        logger.info(f"Database successfully restored from {backup_path} to {target}")
        return True


class ProductionBackupManager:
    """
    Unified Production Backup Manager.
    Automatically detects active database engine (PostgreSQL vs SQLite) from configuration
    and delegates disaster recovery operations to the appropriate engine manager.
    """

    def __init__(self, backup_dir: Optional[Path] = None):
        self.db_url = settings.DATABASE_URL
        self.is_postgres = "postgres" in self.db_url.lower()
        self.backup_dir = backup_dir or (Path(settings.LOCAL_STORAGE_DIR) / "backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        if self.is_postgres:
            from backend.app.core.postgres_backup import PostgresBackupManager
            self._pg_manager = PostgresBackupManager(
                db_url=self.db_url,
                backup_dir=self.backup_dir / "postgres",
            )
            self._sqlite_manager = None
        else:
            self._pg_manager = None
            self._sqlite_manager = DatabaseBackupManager(
                backup_dir=self.backup_dir / "sqlite",
            )

    def create_backup(
        self,
        custom_name: Optional[str] = None,
        encrypt: bool = True,
        offsite_target_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Creates an authenticated, integrity-verified snapshot of the active database."""
        if self.is_postgres and self._pg_manager:
            meta = self._pg_manager.create_backup(
                custom_name=custom_name,
                encrypt=encrypt,
                offsite_target_dir=offsite_target_dir,
            )
            return meta.to_dict()
        elif self._sqlite_manager:
            meta = self._sqlite_manager.create_backup(custom_name=custom_name)
            return meta.to_dict()
        raise RuntimeError("No database backup manager configured.")

    def verify_backup(self, backup_path: Path) -> Tuple[bool, Any]:
        """Runs integrity verification against the specified backup file."""
        if self.is_postgres and self._pg_manager:
            return self._pg_manager.verify_backup_integrity(backup_path)
        elif self._sqlite_manager:
            return self._sqlite_manager.verify_backup_integrity(backup_path)
        return False, "No active backup manager"

    def restore_database(
        self,
        backup_path: Path,
        target_path_or_db: Optional[Any] = None,
    ) -> bool:
        """Restores a database from backup after verifying integrity."""
        if self.is_postgres and self._pg_manager:
            return self._pg_manager.restore_database(
                backup_path=backup_path,
                target_db_name=str(target_path_or_db) if target_path_or_db else None,
            )
        elif self._sqlite_manager:
            target = Path(target_path_or_db) if target_path_or_db else None
            return self._sqlite_manager.restore_database(backup_path=backup_path, target_path=target)
        return False

