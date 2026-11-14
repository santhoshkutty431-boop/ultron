from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import ExecutionResult
from backend.app.modules.connectors.gateway import ConnectorExecutionGateway
from backend.app.modules.connectors.registry import global_dynamic_tool_registry

logger = get_logger("creator_os.connectors.brain_interface")


class CreatorBrainToolInterface:
    """
    Dedicated interface for Creator Brain to dynamically discover,
    inspect schemas, and execute authorized connected tools.
    """

    @staticmethod
    def discover_tools_for_intent(
        intent_query: str,
        db: Session,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Enables the AI agent to ask:
        'Which connected tool can perform this action?'
        Returns matching authorized tools with input schemas and risk levels.
        """
        return global_dynamic_tool_registry.search_tools(intent=intent_query, db=db, limit=limit)

    @staticmethod
    def get_tool_schema(tool_id: str, db: Session) -> Optional[Dict[str, Any]]:
        """Retrieves exact JSON input schema for parameter validation prior to execution."""
        tool = global_dynamic_tool_registry.get_tool(tool_id=tool_id, db=db)
        return tool.to_dict() if tool else None

    @staticmethod
    async def execute_tool(
        tool_id: str,
        arguments: Dict[str, Any],
        initiated_by: str = "creator_brain",
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> ExecutionResult:
        """Executes the discovered tool through the secure execution gateway."""
        return await ConnectorExecutionGateway.execute_tool(
            tool_id=tool_id,
            parameters=arguments,
            initiated_by=initiated_by,
            is_owner_authorized=is_owner_authorized,
            db=db,
        )
