from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.connectors.security.risk_engine import RiskEngine, ToolRiskLevel
from backend.app.modules.skills.models import SkillCandidate, SkillContext
from backend.app.modules.skills.service import global_skill_service

logger = get_logger("creator_os.skills.agent_bridge")


@dataclass
class UltronPlanProposal:
    task_intent: str
    is_trivial: bool = False
    direct_response: Optional[str] = None
    selected_skills: List[str] = field(default_factory=list)
    skill_context: Optional[Dict[str, Any]] = None
    discovered_tools: List[Dict[str, Any]] = field(default_factory=list)
    steps: List[Dict[str, Any]] = field(default_factory=list)
    requires_human_approval: bool = False
    approval_reasons: List[str] = field(default_factory=list)


class UltronAgentBridge:
    """
    Control bridge linking ULTRON Core / Creator Brain with:
    1. Skill Handler (supplying instructions and domain expertise)
    2. Universal Connectors Hub (supplying tool discovery, schemas, risk levels, and execution)
    3. Section 20 Human Approval Engine (guarding destructive and external actions)
    """

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self.skill_service = global_skill_service

    def evaluate_and_plan(
        self,
        user_prompt: str,
        max_skills: int = 3,
        max_tokens: int = 4000,
        actor_role: str = "OWNER",
    ) -> UltronPlanProposal:
        """
        Executes the two-stage cognitive pipeline:
        Stage 1: Intent assessment & triviality check.
        Stage 2: Skill candidate retrieval + tool capability discovery + bounded context assembly.
        """
        trimmed = user_prompt.strip()

        # 1. Triviality check: direct response for simple greetings / conversational queries
        if self._is_trivial_query(trimmed):
            return UltronPlanProposal(
                task_intent="conversational_greeting",
                is_trivial=True,
                direct_response="Hello! I am ULTRON, your personal AI assistant and CREATOR OS core. How can I assist you with your project, skills, or connectors today?",
            )

        # 2. Skill Discovery: Search relevant skill metadata (compact metadata only)
        candidates: List[SkillCandidate] = self.skill_service.search_skills(
            query=trimmed, limit=max_skills, db=self.db
        )

        selected_skill_names = [c.metadata.name for c in candidates if c.score >= 0.2]

        skill_context_dict: Optional[Dict[str, Any]] = None
        if selected_skill_names:
            try:
                ctx: SkillContext = self.skill_service.build_context(
                    skill_names=selected_skill_names,
                    max_tokens=max_tokens,
                    max_skills=max_skills,
                    db=self.db,
                )
                skill_context_dict = ctx.to_dict()
            except Exception as e:
                logger.warning(f"Skill context build warning: {e}")

        # 3. Tool Discovery: Search relevant tools strictly via existing Universal Connectors Hub
        discovered_tools: List[Dict[str, Any]] = []
        if self.db is not None:
            discovered_tools = CreatorBrainToolInterface.discover_tools_for_intent(
                intent_query=trimmed, db=self.db, limit=4
            )

        # 4. Human Approval Assessment (Section 20 gate)
        requires_approval = False
        approval_reasons: List[str] = []

        for tool in discovered_tools:
            risk = tool.get("risk_level", ToolRiskLevel.READ.value)
            if risk in (ToolRiskLevel.DESTRUCTIVE.value, ToolRiskLevel.EXTERNAL_ACTION.value):
                requires_approval = True
                approval_reasons.append(
                    f"Tool '{tool.get('name')}' is classified as {risk} and requires Section 20 approval."
                )

        return UltronPlanProposal(
            task_intent=trimmed[:100],
            is_trivial=False,
            selected_skills=selected_skill_names,
            skill_context=skill_context_dict,
            discovered_tools=discovered_tools,
            requires_human_approval=requires_approval,
            approval_reasons=approval_reasons,
        )

    @staticmethod
    def _is_trivial_query(prompt: str) -> bool:
        lowered = prompt.lower()
        trivial_patterns = {
            "hi",
            "hello",
            "hey",
            "who are you",
            "what is your name",
            "vanakkam",
            "வணக்கம்",
            "help",
            "ping",
        }
        return lowered in trivial_patterns or (len(lowered.split()) <= 2 and lowered in trivial_patterns)
