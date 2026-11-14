from typing import List, Tuple
from sqlalchemy import inspect as sa_inspect, text
from backend.app.core.logging import get_logger
from backend.app.db.bridge_migrations import upgrade_bridge_schema

logger = get_logger("creator_os.db.migrations")

# (table, column, sqlite_def, pg_def)
CORE_COLUMN_MIGRATIONS: List[Tuple[str, str, str, str]] = [
    ("connector_action_approvals", "parameters_encrypted", "TEXT", "TEXT"),
    ("approval_requests", "visibility", "VARCHAR(32) DEFAULT 'PUBLIC'", "VARCHAR(32) DEFAULT 'PUBLIC'"),
    ("approval_requests", "approval_nonce", "VARCHAR(64)", "VARCHAR(64)"),
    ("approval_requests", "approval_expires_at", "DATETIME", "TIMESTAMP WITH TIME ZONE"),
    (
        "approval_requests",
        "publication_verification_status",
        "VARCHAR(64) DEFAULT 'NONE'",
        "VARCHAR(64) DEFAULT 'NONE'",
    ),
    (
        "publishing_packages",
        "publication_verification_source",
        "VARCHAR(64) DEFAULT 'NONE'",
        "VARCHAR(64) DEFAULT 'NONE'",
    ),
    ("publishing_packages", "platform_media_id", "VARCHAR(128)", "VARCHAR(128)"),
    ("devices", "user_id", "VARCHAR(36)", "VARCHAR(36)"),
    ("devices", "device_token_hash", "VARCHAR(128)", "VARCHAR(128)"),
    ("devices", "client_version", "VARCHAR(50) DEFAULT '1.0.0'", "VARCHAR(50) DEFAULT '1.0.0'"),
    ("devices", "public_key", "TEXT", "TEXT"),
    ("devices", "ip_address", "VARCHAR(45)", "VARCHAR(45)"),
    ("devices", "capabilities", "JSON", "JSON"),
    ("devices", "last_heartbeat", "DATETIME", "TIMESTAMP WITH TIME ZONE"),
    ("devices", "is_revoked", "BOOLEAN DEFAULT 0", "BOOLEAN DEFAULT FALSE"),
    # Stage 3B SourceMedia & Temporal durability tracking
    ("source_media", "source_origin_path", "VARCHAR(1024)", "VARCHAR(1024)"),
    ("source_media", "ingest_mode", "VARCHAR(50) DEFAULT 'UPLOAD'", "VARCHAR(50) DEFAULT 'UPLOAD'"),
    ("render_jobs", "temporal_workflow_id", "VARCHAR(255)", "VARCHAR(255)"),
    ("render_jobs", "temporal_run_id", "VARCHAR(128)", "VARCHAR(128)"),
    ("render_jobs", "task_queue", "VARCHAR(128)", "VARCHAR(128)"),
    ("render_jobs", "heartbeat_at", "DATETIME", "TIMESTAMP WITH TIME ZONE"),
    ("render_jobs", "heartbeat_detail", "VARCHAR(512)", "VARCHAR(512)"),
    ("render_jobs", "attempt_count", "INTEGER DEFAULT 0 NOT NULL", "INTEGER DEFAULT 0 NOT NULL"),
    ("render_jobs", "error_code", "VARCHAR(100)", "VARCHAR(100)"),
    ("production_jobs", "temporal_workflow_id", "VARCHAR(255)", "VARCHAR(255)"),
    ("production_jobs", "temporal_run_id", "VARCHAR(128)", "VARCHAR(128)"),
    ("production_jobs", "task_queue", "VARCHAR(128)", "VARCHAR(128)"),
    ("production_jobs", "heartbeat_at", "DATETIME", "TIMESTAMP WITH TIME ZONE"),
    ("production_jobs", "heartbeat_detail", "VARCHAR(512)", "VARCHAR(512)"),
    ("production_jobs", "attempt_count", "INTEGER DEFAULT 0 NOT NULL", "INTEGER DEFAULT 0 NOT NULL"),
    ("production_jobs", "error_code", "VARCHAR(100)", "VARCHAR(100)"),
]


def upgrade_core_schema(engine) -> List[str]:
    """
    Ensures newly added tables, columns, and Creator Bridge tables exist on both SQLite and
    PostgreSQL without data loss or destructive rewrites.
    Returns list of newly applied '<table.column>' migrations.
    """
    try:
        from backend.app.db.models import Base

        Base.metadata.create_all(bind=engine, checkfirst=True)
    except Exception as e:
        logger.warning(f"Core table creation check failed: {e}")

    try:
        upgrade_bridge_schema(engine)
    except Exception as e:
        logger.warning(f"Bridge schema migration check failed: {e}")

    applied: List[str] = []
    dialect_name = engine.dialect.name
    inspector = sa_inspect(engine)
    existing_tables = set(inspector.get_table_names())

    with engine.connect() as conn:
        for table, col, sqlite_def, pg_def in CORE_COLUMN_MIGRATIONS:
            if table not in existing_tables:
                continue
            try:
                existing_cols = {c["name"] for c in inspector.get_columns(table)}
                if col in existing_cols:
                    continue
                if dialect_name == "postgresql":
                    ddl = f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "{col}" {pg_def}'
                else:
                    ddl = f"ALTER TABLE {table} ADD COLUMN {col} {sqlite_def}"
                logger.info(f"Applying {dialect_name} migration: {table}.{col}")
                conn.execute(text(ddl))
                conn.commit()
                applied.append(f"{table}.{col}")
            except Exception as e:
                logger.warning(f"Migration check failed for {table}.{col}: {e}")

    return applied


def run_sqlite_migrations(engine) -> List[str]:
    """
    Backward-compatible entrypoint that now supports both SQLite and PostgreSQL
    non-destructive column migrations plus Bridge schema setup.
    """
    return upgrade_core_schema(engine)
