import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.models import Connector, ConnectorCapability
from backend.app.modules.creator_brain.tool_registry import CreatorToolDefinition, ToolRegistry

logger = get_logger("creator_os.connectors.registry")


class RegisteredConnectorTool:
    def __init__(
        self,
        tool_id: str,
        connector_id: str,
        connector_name: str,
        name: str,
        description: str,
        risk_level: str,
        input_schema: Dict[str, Any],
        output_schema: Optional[Dict[str, Any]],
        is_enabled: bool,
        timeout_seconds: int,
    ):
        self.tool_id = tool_id
        self.connector_id = connector_id
        self.connector_name = connector_name
        self.name = name
        self.description = description
        self.risk_level = risk_level
        self.input_schema = input_schema or {}
        self.output_schema = output_schema or {}
        self.is_enabled = is_enabled
        self.timeout_seconds = timeout_seconds

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool_id": self.tool_id,
            "connector_id": self.connector_id,
            "connector_name": self.connector_name,
            "name": self.name,
            "description": self.description,
            "risk_level": self.risk_level,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "is_enabled": self.is_enabled,
            "timeout_seconds": self.timeout_seconds,
        }


class DynamicToolRegistry:
    """
    Unified Dynamic Tool Registry that aggregates built-in tools from ToolRegistry
    and all dynamically discovered capabilities from connected connectors.
    Provides runtime capability discovery and semantic search without requiring restarts.
    """

    def __init__(self, db_session_factory=None):
        self._db_session_factory = db_session_factory
        self._cache: Dict[str, RegisteredConnectorTool] = {}
        self._builtin_registry = ToolRegistry()

    def refresh(self, db: Session) -> int:
        """Reloads all active connector capabilities from the database into the runtime registry."""
        self._cache.clear()

        # 1. Load active connectors & capabilities
        connectors = db.query(Connector).filter(Connector.is_enabled == True).all()
        for conn in connectors:
            for cap in conn.capabilities:
                reg_tool = RegisteredConnectorTool(
                    tool_id=cap.tool_id,
                    connector_id=conn.id,
                    connector_name=conn.name,
                    name=cap.name,
                    description=cap.description,
                    risk_level=cap.risk_level,
                    input_schema=cap.input_schema_json or {},
                    output_schema=cap.output_schema_json or {},
                    is_enabled=cap.is_enabled and conn.status == "CONNECTED",
                    timeout_seconds=cap.timeout_seconds or 30,
                )
                self._cache[cap.tool_id] = reg_tool

        logger.info(f"DynamicToolRegistry refreshed. Active external tools: {len(self._cache)}")
        return len(self._cache)

    def get_tool(self, tool_id: str, db: Optional[Session] = None) -> Optional[RegisteredConnectorTool]:
        if tool_id in self._cache:
            return self._cache[tool_id]
        if db:
            cap = db.query(ConnectorCapability).filter(ConnectorCapability.tool_id == tool_id).first()
            if cap:
                conn = db.query(Connector).filter(Connector.id == cap.connector_id).first()
                if conn:
                    reg_tool = RegisteredConnectorTool(
                        tool_id=cap.tool_id,
                        connector_id=conn.id,
                        connector_name=conn.name,
                        name=cap.name,
                        description=cap.description,
                        risk_level=cap.risk_level,
                        input_schema=cap.input_schema_json or {},
                        output_schema=cap.output_schema_json or {},
                        is_enabled=cap.is_enabled and conn.status == "CONNECTED",
                        timeout_seconds=cap.timeout_seconds or 30,
                    )
                    self._cache[tool_id] = reg_tool
                    return reg_tool
        return None

    def list_all_tools(self, db: Optional[Session] = None, only_enabled: bool = False) -> List[Dict[str, Any]]:
        if db:
            self.refresh(db)
        
        tools = list(self._cache.values())
        if only_enabled:
            tools = [t for t in tools if t.is_enabled]
        return [t.to_dict() for t in tools]

    def search_tools(self, intent: str, db: Optional[Session] = None, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Capability discovery search: finds available tools matching a natural-language
        user objective or agent intent (e.g., 'transcribe audio', 'generate voice', 'create issue').
        """
        if db:
            self.refresh(db)

        if not intent:
            return self.list_all_tools(only_enabled=True)[:limit]

        query_terms = set(re.findall(r"\w+", intent.lower()))
        scored: List[tuple[int, RegisteredConnectorTool]] = []

        for tool in self._cache.values():
            if not tool.is_enabled:
                continue
            text = f"{tool.tool_id} {tool.name} {tool.description}".lower()
            score = 0
            for term in query_terms:
                if term in text:
                    score += 2
                    if term in tool.name.lower():
                        score += 3
            if score > 0:
                scored.append((score, tool))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1].to_dict() for item in scored[:limit]]


# Global registry instance
global_dynamic_tool_registry = DynamicToolRegistry()
