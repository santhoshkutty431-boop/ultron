"""Task-local runtime dependencies that must never enter LangGraph state."""

from contextvars import ContextVar
from typing import Optional

from sqlalchemy.orm import Session


current_mission_db: ContextVar[Optional[Session]] = ContextVar(
    "ultron_current_mission_db", default=None
)
