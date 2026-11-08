# CREATOR OS — Disaster Recovery & Business Continuity Plan (Stage 8)
**Date**: November 8, 2026  
**Status**: ACTIVE PRODUCTION RUNBOOK  

---

## 1. Overview & Recovery Objectives

CREATOR OS is engineered to maintain video production and publishing operations through infrastructure crashes, network disconnections, external API rate limiting, and hardware failures.

- **Recovery Point Objective (RPO)**: < 15 minutes (database WAL snapshots).
- **Recovery Time Objective (RTO)**: < 5 minutes (automated database restore and worker failover).

---

## 2. Backup Architecture

### 2.1 Automated Online Snapshots
- Managed by `backend/app/core/backup.py` (`DatabaseBackupManager`).
- For SQLite instances, uses SQLite's online backup API (`src_conn.backup(dst_conn)`) to ensure atomic, non-locking snapshots while the application is actively serving requests.
- Each backup file is timestamped: `creator_os_backup_YYYYMMDD_HHMMSS.db`.
- Backups include full SHA-256 integrity checksum calculation upon creation.

### 2.2 Automated Integrity Verification
- Backups are immediately tested prior to being marked valid:
  1. `PRAGMA integrity_check;` is executed on the backup file in read-only mode to verify zero corrupted pages and B-tree consistency.
  2. Table schema presence is verified for all 9 critical tables: `users`, `projects`, `media_assets`, `edit_decision_lists`, `render_versions`, `publishing_jobs`, `creative_genomes`, `social_accounts`, `approval_requests`.

---

## 3. Disaster Recovery Procedures

### 3.1 Database Corruption or Data Loss
If the primary database file is corrupted or lost:
1. Identify the latest verified backup in the backups directory (`LOCAL_STORAGE_DIR/backups/`).
2. Run automated restore via CLI or script:
   ```bash
   python -c "
   from pathlib import Path
   from backend.app.core.backup import DatabaseBackupManager
   mgr = DatabaseBackupManager()
   latest = sorted(Path('backups').glob('*.db'))[-1]
   mgr.restore_database(latest)
   print('Restored successfully.')
   "
   ```
3. The restore operation creates a pre-restore safety copy (`.pre_restore.bak`), performs an integrity check on the candidate backup, and replaces the database atomically.

### 3.2 External API Outages & Circuit Breakers
- External APIs (YouTube Data API, Meta Graph API, OpenAI, Anthropic, Gemini, Groq) are protected by `CircuitBreaker` instances (`backend/app/core/circuit_breaker.py`).
- **Failure Threshold**: 5 consecutive failures triggers `OPEN` state.
- **Fail-Fast Protection**: While `OPEN`, downstream rendering and publishing jobs fail fast without exhausting system worker threads or incurring API timeouts.
- **Auto-Recovery**: After a 30-second cooldown, the breaker enters `HALF_OPEN` and admits a probe request. Upon 2 consecutive successes, normal operation (`CLOSED`) automatically resumes.

### 3.3 PC Workstation Disconnection (Hybrid PC + Cloud)
- When a local creator workstation loses internet connectivity or shuts down:
  1. Cloud workers persist ongoing transcription, video rendering, and scheduled publishing jobs.
  2. Scheduled posts are published on time by cloud background workers.
  3. Upon creator PC reconnection, `HybridDeviceSyncManager` (`backend/app/modules/sync/device_sync.py`) delivers the reconciliation report detailing all actions completed while offline.

---

## 4. Verification & Testing Schedule

- **Automated Backup Tests**: Executed continuously in CI test suite (`test_backup_and_recovery.py`).
- **Integrity Verification**: 100% of backups are checked immediately upon write.
