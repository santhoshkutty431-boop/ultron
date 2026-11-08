"""
CREATOR OS — Creator Bridge Database Schema Migrations (Dual Engine: PostgreSQL & SQLite)
Provides automated, transactional schema upgrade and downgrade routines for:
  - bridge_clients
  - bridge_client_tokens
  - bridge_tasks
  - bridge_task_dependencies
  - bridge_task_evidence
  - bridge_task_reviews
  - bridge_task_events
  - bridge_audit_logs

Supports both:
  1. Profile A: PostgreSQL 15/16 Cloud Production
  2. Profile B: SQLite 3 WAL Mode Local Edge
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from backend.app.core.logging import get_logger
from backend.app.db.models import (
    Base,
    BridgeAuditLog,
    BridgeClient,
    BridgeClientToken,
    BridgeTask,
    BridgeTaskDependency,
    BridgeTaskEvent,
    BridgeTaskEvidence,
    BridgeTaskReview,
)

logger = get_logger("creator_os.db.bridge_migrations")

BRIDGE_TABLES_ORDERED = [
    BridgeClient.__table__,
    BridgeClientToken.__table__,
    BridgeTask.__table__,
    BridgeTaskDependency.__table__,
    BridgeTaskEvidence.__table__,
    BridgeTaskReview.__table__,
    BridgeTaskEvent.__table__,
    BridgeAuditLog.__table__,
]

BRIDGE_TABLE_NAMES = [t.name for t in BRIDGE_TABLES_ORDERED]


def get_existing_bridge_tables(engine: Engine) -> list[str]:
    """Inspects engine and returns any existing bridge table names."""
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    return [name for name in BRIDGE_TABLE_NAMES if name in existing]


def upgrade_bridge_schema(engine: Engine) -> list[str]:
    """
    Applies the Creator Bridge schema migration to target engine (PostgreSQL or SQLite).
    Creates tables if they do not exist and configures indexes.
    Returns list of newly created tables.
    """
    dialect = engine.dialect.name
    logger.info(f"Running Creator Bridge schema upgrade on engine dialect: {dialect}")

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    tables_to_create = [
        t for t in BRIDGE_TABLES_ORDERED if t.name not in existing_tables
    ]

    created_tables = []
    if tables_to_create:
        Base.metadata.create_all(bind=engine, tables=tables_to_create)
        created_tables = [t.name for t in tables_to_create]
        logger.info(f"Successfully created Bridge tables: {', '.join(created_tables)}")
    else:
        logger.info("All Creator Bridge tables already exist. No DDL changes required.")

    # SQLite WAL mode assurance if running on SQLite
    if dialect == "sqlite":
        with engine.connect() as conn:
            conn.execute(text("PRAGMA foreign_keys = ON;"))
            conn.commit()

    return created_tables


def downgrade_bridge_schema(engine: Engine) -> list[str]:
    """
    Reverses the Creator Bridge schema migration.
    Drops all bridge tables in reverse dependency order.
    Returns list of dropped tables.
    """
    dialect = engine.dialect.name
    logger.warning(f"Running Creator Bridge schema downgrade (DROP) on dialect: {dialect}")

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    # Reverse dependency order for safe dropping without foreign key constraint violations
    tables_to_drop = [
        t for t in reversed(BRIDGE_TABLES_ORDERED) if t.name in existing_tables
    ]

    dropped_tables = []
    if tables_to_drop:
        # For SQLite or PostgreSQL, drop with metadata
        Base.metadata.drop_all(bind=engine, tables=tables_to_drop)
        dropped_tables = [t.name for t in tables_to_drop]
        logger.info(f"Successfully dropped Bridge tables: {', '.join(dropped_tables)}")
    else:
        logger.info("No Creator Bridge tables found to drop.")

    return dropped_tables
