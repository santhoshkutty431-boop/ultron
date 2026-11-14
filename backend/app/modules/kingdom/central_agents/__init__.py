"""
Central Management Agents for ULTRON Kingdom.
"""
from backend.app.modules.kingdom.central_agents.conversation import ConversationAgent, conversation_agent
from backend.app.modules.kingdom.central_agents.coordinator import (
    ChiefCoordinatorAgent,
    MissionCoordinationAgent,
    TaskAllocationAgent,
    ParallelExecutionCoordinator,
    chief_coordinator,
)

__all__ = [
    "ConversationAgent",
    "conversation_agent",
    "ChiefCoordinatorAgent",
    "MissionCoordinationAgent",
    "TaskAllocationAgent",
    "ParallelExecutionCoordinator",
    "chief_coordinator",
]
