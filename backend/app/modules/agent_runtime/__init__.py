"""
ULTRON Stage 7: LangGraph Super Agent Runtime Module
"""

from backend.app.modules.agent_runtime.schemas import (
    GuardianDecision,
    WatchdogHealthStatus,
    QualityVerdict,
    SpecialistDomain,
    MissionStatusEnum,
    SpecialistAgentManifest,
    DelegationContract,
    SpecialistTaskResult,
    UpgradeProposal,
    CandidateChange,
    UpgradeVerification,
    UltronMissionState,
)
from backend.app.modules.agent_runtime.db_models import (
    UltronMissionRecord,
    UltronProgressRecord,
    UltronSpecialistRecord,
    UltronQualityVerificationRecord,
    UltronWatchdogAlertRecord,
)
from backend.app.modules.agent_runtime.specialists.registry import (
    SpecialistRegistry,
    global_specialist_registry,
)
from backend.app.modules.agent_runtime.specialists.executor import (
    SpecialistExecutor,
    global_specialist_executor,
)
from backend.app.modules.agent_runtime.control.guardian import (
    GuardianService,
    global_guardian_service,
)
from backend.app.modules.agent_runtime.control.watchdog import (
    WatchdogService,
    global_watchdog_service,
)
from backend.app.modules.agent_runtime.control.quality_controller import (
    QualityControllerService,
    global_quality_controller,
)
from backend.app.modules.agent_runtime.ledger import (
    MissionLedger,
    ProgressLedger,
    global_mission_ledger,
    global_progress_ledger,
)
from backend.app.modules.agent_runtime.graph.builder import (
    build_ultron_super_agent_graph,
)
from backend.app.modules.agent_runtime.service import (
    SuperAgentRuntimeService,
    global_super_agent_runtime,
)
from backend.app.modules.agent_runtime.persistence import (
    get_persistent_checkpointer,
    backup_checkpoints,
    IdempotencyManager,
    global_idempotency_manager,
    OperationState,
    ReconciliationResult,
    DualSqliteSaver,
)
from backend.app.modules.agent_runtime.gateways import (
    AgentGateway,
    global_agent_gateway,
    MCPGateway,
    global_mcp_gateway,
    LLMGateway,
    global_llm_gateway,
)

__all__ = [
    "GuardianDecision",
    "WatchdogHealthStatus",
    "QualityVerdict",
    "SpecialistDomain",
    "MissionStatusEnum",
    "SpecialistAgentManifest",
    "DelegationContract",
    "SpecialistTaskResult",
    "UpgradeProposal",
    "CandidateChange",
    "UpgradeVerification",
    "UltronMissionState",
    "UltronMissionRecord",
    "UltronProgressRecord",
    "UltronSpecialistRecord",
    "UltronQualityVerificationRecord",
    "UltronWatchdogAlertRecord",
    "SpecialistRegistry",
    "global_specialist_registry",
    "SpecialistExecutor",
    "global_specialist_executor",
    "GuardianService",
    "global_guardian_service",
    "WatchdogService",
    "global_watchdog_service",
    "QualityControllerService",
    "global_quality_controller",
    "MissionLedger",
    "ProgressLedger",
    "global_mission_ledger",
    "global_progress_ledger",
    "build_ultron_super_agent_graph",
    "SuperAgentRuntimeService",
    "global_super_agent_runtime",
    "get_persistent_checkpointer",
    "backup_checkpoints",
    "IdempotencyManager",
    "global_idempotency_manager",
    "OperationState",
    "ReconciliationResult",
    "DualSqliteSaver",
    "AgentGateway",
    "global_agent_gateway",
    "MCPGateway",
    "global_mcp_gateway",
    "LLMGateway",
    "global_llm_gateway",
]
