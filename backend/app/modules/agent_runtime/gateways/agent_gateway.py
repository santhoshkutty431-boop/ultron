"""
ULTRON Stage 7.2: Agent Gateway
Manages agent authentication, identity verification, registry discovery,
delegation authorization, agent-to-agent communication, and delegation concurrency limits.
"""

import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from backend.app.modules.agent_runtime.schemas import (
    SpecialistAgentManifest,
    SpecialistDomain,
    DelegationContract,
    SpecialistTaskResult,
    GuardianDecision,
)
from backend.app.modules.agent_runtime.specialists.registry import (
    SpecialistRegistry,
    global_specialist_registry,
)
from backend.app.modules.agent_runtime.control.guardian import (
    GuardianService,
    global_guardian_service,
)


class AgentMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: f"msg_{uuid.uuid4().hex[:12]}")
    sender_id: str
    recipient_id: str
    mission_id: str
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class AgentGateway:
    """
    Central gateway governing all agent identity, discovery, authorization,
    concurrency control, and inter-agent communication.
    """

    def __init__(
        self,
        registry: Optional[SpecialistRegistry] = None,
        guardian: Optional[GuardianService] = None,
        max_concurrent_per_agent: int = 5,
        max_delegation_depth: int = 3,
    ):
        self.registry = registry or global_specialist_registry
        self.guardian = guardian or global_guardian_service
        self.max_concurrent_per_agent = max_concurrent_per_agent
        self.max_delegation_depth = max_delegation_depth

        # Concurrency tracker: agent_id -> active task count
        self._active_tasks: Dict[str, int] = {}
        # Inter-agent message inbox: recipient_id -> List[AgentMessage]
        self._inbox: Dict[str, List[AgentMessage]] = {}
        # Audit history of all delegations
        self._delegation_audit: List[Dict[str, Any]] = []

    def authenticate_agent(self, agent_id: str) -> Tuple[bool, Optional[SpecialistAgentManifest], str]:
        """
        Verifies that an agent identity is registered and active in the SpecialistRegistry.
        """
        if not agent_id:
            return False, None, "Agent ID cannot be empty."

        manifest = self.registry.get(agent_id)
        if not manifest:
            return False, None, f"AGENT_UNAUTHENTICATED: Agent '{agent_id}' is not registered in the system."

        return True, manifest, f"Agent '{agent_id}' authenticated successfully."

    def discover_specialists(self, domain: Optional[Any] = None) -> List[SpecialistAgentManifest]:
        """Discovers active specialists by domain or returns all registered agents."""
        if domain:
            dom_str = str(domain.value if hasattr(domain, "value") else domain).lower()
            return [
                s for s in self.registry.list_all()
                if (s.domain.value if hasattr(s.domain, "value") else str(s.domain)).lower() == dom_str
            ]
        return self.registry.list_all()

    @staticmethod
    def _get_target_agent_id(contract: DelegationContract) -> str:
        return (
            getattr(contract, "assigned_agent_id", None)
            or getattr(contract, "specialist_id", None)
            or getattr(contract, "target_specialist_id", "")
        )

    def authorize_delegation(
        self,
        contract: DelegationContract,
        delegation_depth: int = 1,
    ) -> Tuple[bool, str]:
        """
        Evaluates whether a delegation contract is authorized:
        1. Target specialist exists and is authenticated.
        2. Delegation depth does not exceed maximum allowable depth.
        3. Concurrency limit for target specialist is not exceeded.
        4. Permissions requested by contract do not exceed target specialist's risk ceiling.
        5. Global emergency stop is not engaged.
        """
        # 1. Global Emergency Stop check
        if self.guardian.is_emergency_stopped():
            return False, "GLOBAL_EMERGENCY_STOP_ACTIVE: All agent delegations are halted."

        target_agent_id = self._get_target_agent_id(contract)

        # 2. Authenticate target specialist
        auth_ok, manifest, auth_msg = self.authenticate_agent(target_agent_id)
        if not auth_ok or not manifest:
            return False, auth_msg

        # 3. Check delegation depth
        if delegation_depth > self.max_delegation_depth:
            return False, f"DELEGATION_DEPTH_EXCEEDED: Requested depth {delegation_depth} exceeds limit {self.max_delegation_depth}."

        # 4. Check specialist concurrency ceiling
        active_count = self._active_tasks.get(target_agent_id, 0)
        if active_count >= self.max_concurrent_per_agent:
            return False, f"CONCURRENCY_LIMIT_REACHED: Specialist '{target_agent_id}' is at capacity ({active_count}/{self.max_concurrent_per_agent})."

        # 5. Permission / Risk Ceiling Boundary Check
        specialist_perms = [p.upper() for p in manifest.permissions]
        for tool in contract.allowed_tools:
            # If tool requires WRITE but specialist is READ-only
            if manifest.risk_ceiling == "READ" and any(w in tool.lower() for w in ["write", "edit", "run"]):
                return False, f"PERMISSION_BOUNDARY_VIOLATION: Specialist '{target_agent_id}' has risk ceiling 'READ', but contract permits WRITE tool '{tool}'."

        return True, "Delegation authorized within safety envelope."

    def track_delegation_start(self, contract: DelegationContract) -> None:
        """Increments active task count and records audit entry."""
        agent_id = self._get_target_agent_id(contract)
        self._active_tasks[agent_id] = self._active_tasks.get(agent_id, 0) + 1
        self._delegation_audit.append({
            "task_id": contract.task_id,
            "mission_id": contract.mission_id,
            "agent_id": agent_id,
            "event": "DELEGATION_STARTED",
            "timestamp": time.time(),
        })

    def track_delegation_complete(self, contract: DelegationContract, result: SpecialistTaskResult) -> None:
        """Decrements active task count and records audit entry."""
        agent_id = self._get_target_agent_id(contract)
        if agent_id in self._active_tasks and self._active_tasks[agent_id] > 0:
            self._active_tasks[agent_id] -= 1
        is_success = getattr(result, "success", getattr(result, "status", "") == "SUCCESS")
        self._delegation_audit.append({
            "task_id": contract.task_id,
            "mission_id": contract.mission_id,
            "agent_id": agent_id,
            "event": "DELEGATION_COMPLETED",
            "success": is_success,
            "timestamp": time.time(),
        })

    def send_agent_message(
        self,
        sender_id: str,
        recipient_id: str,
        mission_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, Optional[AgentMessage], str]:
        """
        Routes an authenticated message between two agents with input validation.
        """
        # Validate sender and recipient
        s_ok, _, s_msg = self.authenticate_agent(sender_id)
        if not s_ok and sender_id != "supervisor":
            return False, None, f"INVALID_SENDER: {s_msg}"

        r_ok, _, r_msg = self.authenticate_agent(recipient_id)
        if not r_ok and recipient_id != "supervisor":
            return False, None, f"INVALID_RECIPIENT: {r_msg}"

        if not content or not content.strip():
            return False, None, "Message content cannot be empty."

        # Scan message content for adversarial prompt injection
        is_safe, injection_reason = self.guardian.scan_for_injection(content)
        if not is_safe:
            return False, None, f"PROMPT_INJECTION_DETECTED: Inter-agent message rejected: {injection_reason}"

        msg = AgentMessage(
            sender_id=sender_id,
            recipient_id=recipient_id,
            mission_id=mission_id,
            content=content,
            metadata=metadata or {},
        )

        if recipient_id not in self._inbox:
            self._inbox[recipient_id] = []
        self._inbox[recipient_id].append(msg)

        return True, msg, "Message routed successfully."

    def receive_agent_messages(self, recipient_id: str, clear: bool = True) -> List[AgentMessage]:
        """Retrieves and optionally clears messages in an agent's inbox."""
        messages = self._inbox.get(recipient_id, [])
        if clear:
            self._inbox[recipient_id] = []
        return messages

    def get_delegation_audit(self, mission_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns delegation audit history."""
        if mission_id:
            return [e for e in self._delegation_audit if e.get("mission_id") == mission_id]
        return list(self._delegation_audit)

    def get_scoped_memories(
        self,
        agent_id: str,
        query: str = "",
        project_id: Optional[str] = None,
        mission_id: Optional[str] = None,
        db: Optional[Any] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves strictly scoped memories for an authorized specialist agent.
        Enforces:
        - RESTRICTED and private USER memories are filtered out to prevent cross-scope leakage.
        - Specialists receive only relevant PROJECT, SKILL, TASK, and EPISODIC memories.
        """
        if not db:
            return []

        # Authenticate specialist (support software_engineer alias for software_engineering)
        auth_id = agent_id
        if not self.registry.get(auth_id):
            for candidate in self.registry.list_all():
                if candidate.agent_id.startswith(agent_id) or agent_id.startswith(candidate.agent_id):
                    auth_id = candidate.agent_id
                    break

        auth_ok, manifest, _ = self.authenticate_agent(auth_id)
        if not auth_ok or not manifest:
            return []

        from backend.app.modules.memory.db_models import UltronMemoryRecord, MemoryType
        q = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.is_archived == False,
            UltronMemoryRecord.sensitivity.in_(["PUBLIC", "INTERNAL"]),
            UltronMemoryRecord.memory_type.in_([
                MemoryType.PROJECT.value,
                MemoryType.SKILL.value,
                MemoryType.TASK.value,
                MemoryType.EPISODIC.value,
            ]),
        )
        if project_id:
            q = q.filter((UltronMemoryRecord.project_id == project_id) | (UltronMemoryRecord.project_id == None))

        records = q.order_by(UltronMemoryRecord.importance.desc()).limit(10).all()
        return [
            {
                "id": m.memory_id,
                "memory_id": m.memory_id,
                "memory_type": m.memory_type,
                "title": m.title,
                "content": m.content,
                "confidence": m.confidence,
            }
            for m in records
        ]


global_agent_gateway = AgentGateway()
