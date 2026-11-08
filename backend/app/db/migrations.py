import sqlite3
from sqlalchemy import text
from backend.app.core.logging import get_logger
from backend.app.db.bridge_migrations import upgrade_bridge_schema

logger = get_logger("creator_os.db.migrations")


def run_sqlite_migrations(engine):
    """
    Ensures newly added columns and bridge tables exist without data loss.
    """
    # 1. Ensure Bridge schema tables are provisioned
    try:
        upgrade_bridge_schema(engine)
    except Exception as e:
        logger.warning(f"Bridge schema migration check failed: {e}")

    if "sqlite" not in str(engine.url):
        return

    migrations = [
        # (table, column, col_type)
        ("approval_requests", "visibility", "VARCHAR(32) DEFAULT 'PUBLIC'"),
        ("approval_requests", "approval_nonce", "VARCHAR(64)"),
        ("approval_requests", "approval_expires_at", "DATETIME"),
        ("approval_requests", "publication_verification_status", "VARCHAR(64) DEFAULT 'NONE'"),
        ("publishing_packages", "publication_verification_source", "VARCHAR(64) DEFAULT 'NONE'"),
        ("publishing_packages", "platform_media_id", "VARCHAR(128)"),
        ("devices", "user_id", "VARCHAR(36)"),
        ("devices", "device_token_hash", "VARCHAR(128)"),
        ("devices", "client_version", "VARCHAR(50) DEFAULT '1.0.0'"),
        ("devices", "public_key", "TEXT"),
        ("devices", "ip_address", "VARCHAR(45)"),
        ("devices", "capabilities", "JSON"),
        ("devices", "last_heartbeat", "DATETIME"),
        ("devices", "is_revoked", "BOOLEAN DEFAULT 0"),
    ]

    with engine.connect() as conn:
        for table, col, col_def in migrations:
            try:
                # Check if column exists
                result = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
                existing_cols = [r[1] for r in result]
                if existing_cols and col not in existing_cols:
                    logger.info(f"Applying migration: ADD COLUMN {col} to {table}")
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}"))
                    conn.commit()
            except Exception as e:
                logger.warning(f"Migration check failed for {table}.{col}: {e}")
