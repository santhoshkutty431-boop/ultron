"""
ULTRON Stage 7.2: Unified Gateway Architecture
Unifies:
1. Agent Gateway: Agent identity, registry discovery, delegation authorization, inter-agent messaging.
2. MCP Gateway: MCP server connections, tool discovery, schema validation, mandatory Guardian & Connector execution.
3. LLM Gateway: Central model access, Stage 5 router integration, fallback cascades, token budgets.

Preserved Invariants:
- Gateways do not become competing authorities.
- All tool execution continues through Guardian and ConnectorExecutionGateway.
- ULTRON remains the single central sovereign Super Agent.
"""

from backend.app.modules.agent_runtime.gateways.agent_gateway import (
    AgentGateway,
    AgentMessage,
    global_agent_gateway,
)
from backend.app.modules.agent_runtime.gateways.mcp_gateway import (
    MCPGateway,
    global_mcp_gateway,
)
from backend.app.modules.agent_runtime.gateways.llm_gateway import (
    LLMGateway,
    global_llm_gateway,
)

__all__ = [
    "AgentGateway",
    "AgentMessage",
    "global_agent_gateway",
    "MCPGateway",
    "global_mcp_gateway",
    "LLMGateway",
    "global_llm_gateway",
]
