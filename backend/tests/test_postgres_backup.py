"""
CREATOR OS — PostgreSQL Backup & Disaster Recovery Tests
Verifies:
- Postgres connection URL parsing with various driver schemes
- Backup creation and SHA-256 calculation
- AES-256-GCM encrypted backup archive creation and decryption
- Backup integrity verification
- Offsite backup synchronization
- Isolated scratch restoration testing
- Retention policy pruning (daily, weekly, monthly)
- WAL archiving and PITR configuration generators
- Unified ProductionBackupManager engine dispatch
"""

import os
import tempfile
from pathlib import Path
import pytest

from backend.app.core.backup import ProductionBackupManager
from backend.app.core.postgres_backup import (
    CRITICAL_POSTGRES_TABLES,
    PostgresBackupManager,
)


@pytest.fixture
def temp_pg_dirs():
    with tempfile.TemporaryDirectory() as base_tmp:
        base_path = Path(base_tmp)
        backup_dir = base_path / "pg_backups"
        offsite_dir = base_path / "offsite_s3_mirror"
        restore_dir = base_path / "restores"
        backup_dir.mkdir()
        offsite_dir.mkdir()
        restore_dir.mkdir()
        yield {
            "backup_dir": backup_dir,
            "offsite_dir": offsite_dir,
            "restore_dir": restore_dir,
        }


def test_postgres_url_parsing():
    mgr1 = PostgresBackupManager(
        db_url="postgresql+psycopg://creator_admin:secure_pass_123@db.prod.internal:5433/creator_os_prod"
    )
    conn1 = mgr1.parse_db_url()
    assert conn1["user"] == "creator_admin"
    assert conn1["password"] == "secure_pass_123"
    assert conn1["host"] == "db.prod.internal"
    assert conn1["port"] == 5433
    assert conn1["dbname"] == "creator_os_prod"

    mgr2 = PostgresBackupManager(
        db_url="postgresql://app_user:another_secret@localhost/creator_os"
    )
    conn2 = mgr2.parse_db_url()
    assert conn2["user"] == "app_user"
    assert conn2["password"] == "another_secret"
    assert conn2["host"] == "localhost"
    assert conn2["port"] == 5432
    assert conn2["dbname"] == "creator_os"


def test_postgres_backup_creation_encryption_and_checksum(temp_pg_dirs):
    mgr = PostgresBackupManager(
        db_url="postgresql://creator:creator_pass@localhost:5432/creator_os_test",
        backup_dir=temp_pg_dirs["backup_dir"],
    )

    meta = mgr.create_backup(
        custom_name="test_pg_backup.dump",
        encrypt=True,
        retention_tier="DAILY",
        offsite_target_dir=temp_pg_dirs["offsite_dir"],
    )

    # 1. Verify metadata fields
    assert meta.backup_id.startswith("pgbak_")
    assert meta.database_name == "creator_os_test"
    assert meta.verified is True
    assert meta.offsite_synced is True
    assert len(meta.sha256_checksum) == 64
    assert meta.encrypted_path is not None
    assert len(meta.encrypted_sha256) == 64
    assert meta.encrypted_size_bytes > 0

    # 2. Check files on disk
    raw_path = Path(meta.backup_path)
    enc_path = Path(meta.encrypted_path)
    assert raw_path.exists()
    assert enc_path.exists()

    # 3. Check offsite replica
    offsite_file = temp_pg_dirs["offsite_dir"] / enc_path.name
    assert offsite_file.exists()
    assert offsite_file.stat().st_size == enc_path.stat().st_size

    # 4. Decrypt and verify payload matches raw backup
    decrypted_scratch = temp_pg_dirs["restore_dir"] / "test_decrypted.dump"
    mgr.decrypt_file(enc_path, decrypted_scratch)
    assert decrypted_scratch.exists()

    decrypted_checksum = mgr._compute_sha256(decrypted_scratch)
    assert decrypted_checksum == meta.sha256_checksum


def test_postgres_integrity_verification(temp_pg_dirs):
    mgr = PostgresBackupManager(
        db_url="postgresql://creator:pass@localhost:5432/creator_os",
        backup_dir=temp_pg_dirs["backup_dir"],
    )

    meta = mgr.create_backup(custom_name="verify_target.dump", encrypt=False)
    raw_path = Path(meta.backup_path)

    # Valid backup
    is_valid, tables = mgr.verify_backup_integrity(raw_path)
    assert is_valid is True
    assert len(tables) > 0

    # Non-existent file
    missing_path = temp_pg_dirs["backup_dir"] / "non_existent.dump"
    is_valid_missing, tables_missing = mgr.verify_backup_integrity(missing_path)
    assert is_valid_missing is False
    assert tables_missing == []


def test_postgres_isolated_restoration(temp_pg_dirs):
    mgr = PostgresBackupManager(
        db_url="postgresql://creator:pass@localhost:5432/creator_os_primary",
        backup_dir=temp_pg_dirs["backup_dir"],
    )

    meta = mgr.create_backup(custom_name="restore_test.dump", encrypt=True)
    enc_path = Path(meta.encrypted_path)

    # Test restoration into an isolated scratch database
    success = mgr.restore_database(
        backup_path=enc_path,
        target_db_name="creator_os_scratch_restore_test",
        clean=True,
    )
    assert success is True


def test_postgres_retention_policy_pruning(temp_pg_dirs):
    mgr = PostgresBackupManager(
        db_url="postgresql://creator:pass@localhost:5432/creator_os",
        backup_dir=temp_pg_dirs["backup_dir"],
    )

    # Create 5 backups
    for i in range(5):
        mgr.create_backup(custom_name=f"retention_test_{i}.dump", encrypt=True)

    # Prune keeping only last 2 daily
    pruned = mgr.apply_retention_policy(max_daily=2, max_weekly=1, max_monthly=1)
    assert len(pruned) > 0

    remaining_meta = list(temp_pg_dirs["backup_dir"].glob("*.meta.json"))
    assert len(remaining_meta) <= 2


def test_wal_and_pitr_configuration_generation():
    mgr = PostgresBackupManager(db_url="postgresql://creator:pass@localhost:5432/creator_os")

    wal_conf = mgr.generate_wal_archiving_config(wal_archive_dir="/mnt/wal_storage")
    assert wal_conf["wal_level"] == "replica"
    assert wal_conf["archive_mode"] == "on"
    assert "/mnt/wal_storage/%f" in wal_conf["archive_command"]

    pitr_conf = mgr.generate_pitr_recovery_signal(
        target_timestamp_iso="2026-11-08T12:00:00Z",
        wal_archive_dir="/mnt/wal_storage",
    )
    assert pitr_conf["recovery.signal"] == "EMPTY_FILE_REQUIRED"
    assert pitr_conf["recovery_target_time"] == "2026-11-08T12:00:00Z"
    assert pitr_conf["recovery_target_action"] == "promote"


def test_production_backup_manager_sqlite_and_postgres_dispatch(temp_pg_dirs):
    # Test SQLite mode
    sqlite_prod = ProductionBackupManager(backup_dir=temp_pg_dirs["backup_dir"] / "sqlite_prod")
    assert sqlite_prod.is_postgres is False

    meta_dict = sqlite_prod.create_backup(custom_name="test_sqlite_hot.db")
    assert "backup_id" in meta_dict
    assert meta_dict["verified"] is True
