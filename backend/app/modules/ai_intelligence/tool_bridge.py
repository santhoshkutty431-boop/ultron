from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelRequest,
    ModelResponse,
    ToolCallProposal,
)
from backend.app.modules.connectors.adapters.base import ExecutionResult
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.connectors.security.risk_engine import RiskEngine, ToolRiskLevel

logger = get_logger("creator_os.ai_intelligence.tool_bridge")


class ModelToolBridge:
    """
    Integrates the Model Provider Layer with the existing Universal Connectors Hub.
    ENFORCES THE INVARIANT: The LLM proposes tool operations;
    all authorizations and executions flow strictly through the Universal Connectors Hub.
    """

    @staticmethod
    def format_hub_tools_for_model(discovered_tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Formats discovered tools from the Universal Connectors Hub into standardized
        function schemas acceptable to models.
        """
        formatted = []
        for t in discovered_tools:
            name = t.get("name") or t.get("tool_id", "unnamed_tool")
            desc = t.get("description", "")
            risk = t.get("risk_level", "READ")
            augmented_desc = f"{desc} [Risk: {risk}]"
            schema = t.get("input_schema") or t.get("parameters") or {"type": "object", "properties": {}}
            formatted.append({
                "name": name,
                "tool_id": t.get("tool_id", name),
                "description": augmented_desc,
                "parameters": schema,
                "risk_level": risk,
            })
        return formatted

    @staticmethod
    async def evaluate_and_dispatch_tool_call(
        proposal: ToolCallProposal,
        db: Session,
        actor_role: str = "OWNER",
        is_owner_authorized: bool = False,
    ) -> ExecutionResult:
        """
        Takes a tool call proposed by the model, evaluates risk via the Connectors Hub,
        enforces Section 20 human approval gates, and dispatches via ConnectorExecutionGateway.
        """
        tool_name = proposal.name
        tool_id = proposal.name  # Can be resolved to tool_id

        # 1. Inspect tool schema and risk level from the dynamic tool registry
        tool_info = CreatorBrainToolInterface.get_tool_schema(tool_id=tool_id, db=db)
        if not tool_info:
            # Try searching by name
            matches = CreatorBrainToolInterface.discover_tools_for_intent(intent_query=tool_name, db=db, limit=1)
            if matches:
                tool_info = matches[0]
                tool_id = tool_info.get("tool_id", tool_id)

        if tool_info and "risk_level" in tool_info:
            risk_str = tool_info["risk_level"]
        else:
            # Use RiskEngine to infer risk heuristically
            risk_level = RiskEngine.classify_tool(tool_name)
            risk_str = risk_level.value

        # 2. Section 20 Approval Gate Check
        if risk_str in (ToolRiskLevel.DESTRUCTIVE.value, ToolRiskLevel.EXTERNAL_ACTION.value):
            if not is_owner_authorized:
                logger.warning(f"Tool '{tool_name}' requires explicit owner approval (Risk: {risk_str}).")
                return ExecutionResult(
                    success=False,
                    error_message=f"APPROVAL_REQUIRED: Tool '{tool_name}' ({risk_str}) requires explicit Section 20 human authorization.",
                    result_data={"requires_approval": True, "risk_level": risk_str, "tool_id": tool_id},
                )

        # 3. Authorized Tool Execution through Universal Connectors Hub Gateway
        logger.info(f"Dispatching authorized tool '{tool_id}' through Universal Connectors Hub Gateway...")
        return await CreatorBrainToolInterface.execute_tool(
            tool_id=tool_id,
            arguments=proposal.arguments,
            initiated_by="ultron_ai_intelligence",
            is_owner_authorized=is_owner_authorized,
            db=db,
        )

    @staticmethod
    def append_tool_result_message(
        request: ModelRequest,
        proposal: ToolCallProposal,
        result: ExecutionResult,
    ) -> ModelRequest:
        """
        Appends the assistant proposal and corresponding tool execution result
        back into the request history so the model can evaluate the real outcome.
        """
        cloned = request.model_copy(deep=True)
        # 1. Append assistant message containing the tool call
        cloned.messages.append(Message(
            role=MessageRole.ASSISTANT,
            content="",
            tool_calls=[proposal],
        ))
        # 2. Append tool result message
        result_text = str(result.result_data) if result.success else f"Error: {result.error_message}"
        cloned.messages.append(Message(
            role=MessageRole.TOOL,
            name=proposal.name,
            tool_call_id=proposal.id,
            content=result_text,
        ))
        return cloned
