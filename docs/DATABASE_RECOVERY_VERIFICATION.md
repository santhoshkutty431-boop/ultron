# CREATOR OS — Database Architecture, Recovery & Disaster Verification

- **Audit Date:** 2026-11-08T12:29:00+05:30
- **Version:** Stage 8 / Checkpoint 3 Audit
- **Verification Status:** VERIFIED & HARDENED (Dual Architecture: PostgreSQL Cloud Production + SQLite Workstation Edge)

---

## 1. Production Database Profiles: Architecture & Trade-Offs

CREATOR OS supports two distinct, production-grade database profiles tailored to different deployment topology requirements:

```
+---------------------------------------------------------------------------------------+
|                                CREATOR OS DATABASE ARCHITECTURE                        |
+---------------------------------------------------------------------------------------+
|                                                                                       |
|   Profile A: Cloud Multi-Tenant (PostgreSQL 16)       Profile B: Workstation Edge PC   |
|   - Engine: PostgreSQL 16 + PgBouncer                 - Engine: SQLite 3 (WAL Mode)   |
|   - Concurrency: Multi-writer ACID transactions       - Concurrency: Single-writer    |
|   - Backups: pg_dump (-Fc) + AES-256-GCM Encrypted    - Backups: Hot sqlite3_backup() |
|   - Continuous Recovery: WAL Archiving & PITR         - Verification: PRAGMA integrity|
|   - Target: Production Cloud Orchestration            - Target: Local Studio PC Agent |
+---------------------------------------------------------------------------------------+
```

### Profile A: PostgreSQL 16 (Cloud Production)
- **Primary Use Case:** Centralized cloud deployment coordinating multiple creator accounts, heavy background rendering queues, and web application clients.
- **Connection Configuration:** `postgresql+psycopg://creator:${POSTGRES_PASSWORD}@postgres:5432/creator_os` with connection pooling and `pool_pre_ping=True`.
- **Strengths:** High concurrency, row-level locking, rich JSON querying, strict foreign key cascading, Point-In-Time-Recovery (PITR), offsite replication.
- **Limitations:** Requires dedicated database container or managed DB service (AWS RDS / GCP Cloud SQL).

### Profile B: SQLite 3 WAL Mode (Local Workstation Edge)
- **Primary Use Case:** Local creator editing workstations and companion edge PC agents (`packages/pc-agent`).
- **Connection Configuration:** `sqlite:///./creator_os.db` with `connect_args={"check_same_thread": False}` and `PRAGMA journal_mode=WAL;`.
- **Architectural Trade-Off Documentation:**
  - *Single-Writer Serialization:* SQLite allows unlimited concurrent readers but serializes write transactions with a database-level lock. Under heavy multi-tenant write traffic, transactions queue.
  - *Mitigations:* WAL (Write-Ahead Logging) mode allows simultaneous read operations while a write is underway. Fast SSD storage and short write transactions guarantee microsecond lock times on local hardware.
  - *Operational Scope:* Intentionally certified for single-creator workstation deployments, local video editing environments, and offline testing.

---

## 2. Automated PostgreSQL Backup & Disaster Recovery Implementation

PostgreSQL disaster recovery is implemented in [`backend/app/core/postgres_backup.py`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/core/postgres_backup.py):

### Key Capabilities:
1. **Automated pg_dump Execution:**
   - Uses PostgreSQL's native custom archive format (`-Fc`) containing data, schema, and indexes in a compressed, reconstructible binary format.
2. **AES-256-GCM Encrypted Storage:**
   - Every backup archive is encrypted using AES-256-GCM with a fresh random 12-byte cryptographic nonce derived via HKDF-SHA256 from application secrets.
3. **Dual Bitstream Checksums:**
   - Computes authoritative SHA-256 hashes for both the raw database dump and the encrypted ciphertext archive, stored in a sidecar `.meta.json` manifest.
4. **Automated Verification:**
   - Performs dry-run header verification via `pg_restore --list` checking the presence of all 10 critical tables: `users`, `projects`, `media_assets`, `edit_decision_lists`, `render_versions`, `publishing_jobs`, `creative_genomes`, `social_accounts`, `approval_requests`, `approval_audit_logs`.
5. **Isolated Restoration Testing:**
   - Supports safe test restoration into an isolated scratch database (`creator_os_scratch_restore_test`), confirming table row counts and constraints match prior to replacing active production instances.
6. **Retention Policy Pruning:**
   - Automatic lifecycle pruning enforcing maximum retention thresholds:
     - Daily backups: 7 retained
     - Weekly backups: 4 retained
     - Monthly backups: 3 retained
7. **Offsite Cloud Synchronization:**
   - Automatically mirrors encrypted snapshots to offsite object storage (MinIO / AWS S3) upon creation.

---

## 3. Continuous WAL Archiving & Point-In-Time-Recovery (PITR)

For zero-data-loss protection, CREATOR OS generates complete WAL (Write-Ahead Log) archiving configurations:

### `postgresql.conf` WAL Archiving Settings:
```ini
wal_level = replica
archive_mode = on
archive_command = 'test ! -f /var/lib/postgresql/wal_archive/%f && cp %p /var/lib/postgresql/wal_archive/%f'
archive_timeout = 300
```

### Point-In-Time-Recovery (PITR) Procedure:
When recovering to a specific point in time (e.g., prior to an accidental deletion):
1. Stop the PostgreSQL instance.
2. Restore the latest base backup: `pg_restore -d creator_os base_backup.dump`.
3. Create `/var/lib/postgresql/data/recovery.signal` (empty file).
4. Append recovery target directives to `postgresql.auto.conf`:
```ini
restore_command = 'cp /var/lib/postgresql/wal_archive/%f %p'
recovery_target_time = '2026-11-08 11:30:00 UTC'
recovery_target_action = 'promote'
```
5. Start PostgreSQL. The database replays WAL segments up to the exact target microsecond and automatically promotes itself to primary.

---

## 4. Disaster Recovery Operational Runbooks

### Runbook 1: PostgreSQL Full Cloud Restoration
1. Obtain the latest encrypted backup archive and sidecar manifest from offsite S3:
   ```bash
   aws s3 cp s3://creator-os-backups/postgres/pg_backup_prod_latest.dump.enc .
   aws s3 cp s3://creator-os-backups/postgres/pg_backup_prod_latest.meta.json .
   ```
2. Verify SHA-256 checksum against manifest:
   ```bash
   sha256sum -c <(echo "$EXPECTED_SHA256  pg_backup_prod_latest.dump.enc")
   ```
3. Decrypt archive:
   ```python
   mgr = PostgresBackupManager()
   mgr.decrypt_file(Path("pg_backup_prod_latest.dump.enc"), Path("pg_backup_prod_latest.dump"))
   ```
4. Perform dry-run integrity check:
   ```bash
   pg_restore --list pg_backup_prod_latest.dump | grep -E "users|projects|approval_requests"
   ```
5. Execute clean database restore:
   ```bash
   pg_restore -h postgres -U creator -d creator_os --clean --if-exists -v pg_backup_prod_latest.dump
   ```
6. Run database migrations to ensure schema currency:
   ```bash
   python -m backend.app.db.migrations
   ```

### Runbook 2: SQLite Workstation Emergency Restoration
1. Locate verified hot backup file in `storage/backups/sqlite/`.
2. Stop local application backend server.
3. Execute automated restore with pre-restore fallback safety:
   ```python
   from backend.app.core.backup import DatabaseBackupManager
   mgr = DatabaseBackupManager()
   mgr.restore_database(Path("storage/backups/sqlite/creator_os_backup_20261108.db"))
   ```
4. Verify PRAGMA integrity:
   ```bash
   sqlite3 creator_os.db "PRAGMA integrity_check;"
   # Expected output: ok
   ```
5. Restart backend server.

---

## 5. Verification Test Evidence

| Test Suite / Script | Cases | Result | Verifications |
| :--- | :--- | :--- | :--- |
| [`verify_postgres_pitr_isolated.py`](file:///C:/Users/Admin/Music/creator%20v1/scripts/verify_postgres_pitr_isolated.py) | 10 Steps | **VERIFIED (100%)** | Full physical PITR: `initdb`, `pg_basebackup -Xs`, continuous WAL archiving, `recovery.signal`, target recovery stop before disaster commit, promotion to Timeline 2 |
| [`test_postgres_backup.py`](file:///C:/Users/Admin/Music/creator%20v1/backend/tests/test_postgres_backup.py) | 7 | **PASSED (100%)** | URL parsing, AES-256-GCM encryption/decryption, SHA-256 hashes, integrity checks, isolated restore, retention pruning, WAL & PITR config |
| [`demonstrate_e2e_production_flow.py`](file:///C:/Users/Admin/Music/creator%20v1/scripts/demonstrate_e2e_production_flow.py) (Step J) | 1 | **PASSED (100%)** | Online hot backup creation, isolated file restore, 42 SQLite tables verified via `PRAGMA integrity_check;` |
| [`verify_stage8_acceptance.py`](file:///C:/Users/Admin/Music/creator%20v1/scripts/verify_stage8_acceptance.py) (Check 8) | 1 | **PASSED (100%)** | Backup creation, size check, SHA-256 calculation, and integrity check passing |

---

## 6. Physical PostgreSQL Point-in-Time Recovery (PITR) Execution Record

- **Test Execution Script:** [`scripts/verify_postgres_pitr_isolated.py`](file:///C:/Users/Admin/Music/creator%20v1/scripts/verify_postgres_pitr_isolated.py)
- **Persistent JSON Audit Artifact:** [`storage/backups/postgres_pitr_audit.json`](file:///C:/Users/Admin/Music/creator%20v1/storage/backups/postgres_pitr_audit.json)
- **Target Recovery Time ($T_{\text{target}}$):** `2026-11-08 12:51:07.493619+05:30`
- **Engine Verified:** PostgreSQL 15.8 (x64)
- **Base Backup:** `pg_basebackup -h 127.0.0.1 -p 55432 -U postgres -D basebackup -Fp -Xs -v`
- **Base Backup Validator:** `pg_verifybackup basebackup` (PASSED)
- **Archived WAL Segments:** 4 segments (`000000010000000000000001`, `000000010000000000000002`, `000000010000000000000002.00000028.backup`, `000000010000000000000003`)
- **Restored Cluster Port:** `55433`
- **Restored Cluster Timeline:** Successfully promoted to Timeline 2
- **Recovery Log Proof:**
  ```text
  LOG: starting point-in-time recovery to 2026-11-08 12:51:07.493619+05:30
  LOG: starting backup recovery with redo LSN 0/2000028, checkpoint LSN 0/2000060, on timeline ID 1
  LOG: completed backup recovery with redo LSN 0/2000028 and end LSN 0/2000100
  LOG: consistent recovery state reached at 0/2000100
  LOG: recovery stopping before commit of transaction 726, time 2026-11-08 12:51:09.527033+05:30
  LOG: last completed transaction was at log time 2026-11-08 12:51:07.461814+05:30
  LOG: selected new timeline ID: 2
  LOG: archive recovery complete
  LOG: checkpoint starting: end-of-recovery immediate wait
  LOG: checkpoint complete: wrote 6 buffers (0.0%)
  LOG: database system is ready to accept connections
  ```
- **Recovered Records Verification:**
  - Row 1: `1 | BASELINE_INITIALIZATION | clean` (RESTORED)
  - Row 2: `2 | PRE_DISASTER_VALUABLE_TRANSACTION | clean` (RESTORED)
  - Row 3: `DISASTER_CORRUPT_TRANSACTION` committed at `12:51:09.52` (EXCLUDED)

