"""
ULTRON Stage 9: Conversation Agent & Dialogue Engine
Autonomous conversational interface embodying JARVIS + Ultron persona.
Features:
- Natural, witty, respectful dialogue in English, Tamil, and Tanglish.
- Casual & incomplete sentence interpretation.
- Strict one-question-at-a-time clarification policy without repeating questions.
- Long-term context continuity powered by Stage 8 Memory Orchestrator.
- Task readiness scoring and structured mission handoff to ULTRON Core.
"""

from __future__ import annotations
import datetime
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.memory.orchestrator import global_memory_orchestrator
from backend.app.modules.memory.db_models import MemoryType, SensitivityLevel

logger = logging.getLogger("ultron.kingdom.conversation")


class ConversationSession:
    """Maintains multi-turn context and clarification state for an interactive dialogue."""

    def __init__(self, session_id: str, user_id: str = "owner") -> None:
        self.session_id = session_id
        self.user_id = user_id
        self.turns: List[Dict[str, Any]] = []
        self.language: str = "en"  # "en", "ta", "tanglish"
        self.extracted_intents: Dict[str, Any] = {}
        self.clarified_items: Dict[str, Any] = {}
        self.asked_questions: List[str] = []
        self.active_mission_id: Optional[str] = None
        self.created_at = datetime.datetime.now(datetime.timezone.utc)
        self.updated_at = self.created_at

    def add_turn(self, role: str, text: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        self.turns.append({
            "role": role,
            "text": text,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "metadata": metadata or {},
        })
        self.updated_at = datetime.datetime.now(datetime.timezone.utc)

    def get_last_turn(self, role: Optional[str] = None) -> Optional[Dict[str, Any]]:
        for turn in reversed(self.turns):
            if role is None or turn["role"] == role:
                return turn
        return None


class ConversationAgent:
    """
    Dedicated Conversation Agent for ULTRON.
    Speaks naturally, handles incomplete phrases, clarifies single points, and bridges to ULTRON Core.
    """

    def __init__(self) -> None:
        self._sessions: Dict[str, ConversationSession] = {}
        self._memory = global_memory_orchestrator

    def get_or_create_session(self, session_id: str, user_id: str = "owner") -> ConversationSession:
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationSession(session_id=session_id, user_id=user_id)
        return self._sessions[session_id]

    def _detect_language(self, text: str) -> str:
        """Detects whether user is speaking in Tamil, Tanglish, or English."""
        # Tamil script Unicode range: U+0B80 to U+0BFF
        tamil_script = re.search(r"[\u0b80-\u0bff]", text)
        if tamil_script:
            return "ta"

        # Tanglish keyword heuristic
        tanglish_keywords = [
            "tamil", "pesu", "pannu", "pannidalam", "eppadi", "irukku", "enna",
            "sollu", "mudiyuma", "romba", "nalla", "vanakkam", "thalaiva", "nandri",
            "illai", "aama", "kandippa", "apparam", "edhuvum", "paravalla", "seri", "boss"
        ]
        words = text.lower().split()
        if any(w in tanglish_keywords for w in words):
            return "tanglish"

        return "en"

    def _extract_intent_and_entities(self, text: str, session: ConversationSession) -> Dict[str, Any]:
        """Extracts domains, technical constraints, and goals from user utterances."""
        text_lower = text.lower()
        extracted: Dict[str, Any] = {}

        # Domain & Project Type
        if "android" in text_lower or "mobile app" in text_lower or "apk" in text_lower:
            extracted["target_platform"] = "Android"
        if "shopping" in text_lower or "marketplace" in text_lower or "ecommerce" in text_lower or "store" in text_lower:
            extracted["project_domain"] = "E-Commerce Marketplace"
            extracted["category"] = "shopping_marketplace"

        # Technical choices
        if "kotlin" in text_lower or "compose" in text_lower or "jetpack" in text_lower:
            extracted["architecture"] = "Native Kotlin Jetpack Compose"
        elif "react native" in text_lower or "flutter" in text_lower:
            extracted["architecture"] = "Cross-Platform Mobile"

        if "sqlite" in text_lower or "room" in text_lower:
            extracted["storage"] = "Offline Room SQLite Database"

        if "cart" in text_lower or "checkout" in text_lower:
            extracted["has_cart"] = True
        if "product catalog" in text_lower or "catalog" in text_lower:
            extracted["has_catalog"] = True
        if "payment" in text_lower or "checkout" in text_lower:
            extracted["has_checkout"] = True

        # Incomplete / Casual context references
        if "yesterday" in text_lower or "last time" in text_lower or "that thing" in text_lower:
            extracted["requires_memory_recall"] = True

        return extracted

    def _calculate_task_readiness(self, session: ConversationSession) -> Tuple[float, List[str]]:
        """
        Evaluates whether the gathered requirements are sufficient to formulate an autonomous mission.
        Returns readiness score (0.0 to 1.0) and missing key facets.
        """
        intents = session.extracted_intents
        missing = []

        if not intents.get("target_platform"):
            missing.append("target_platform")
        if not intents.get("project_domain"):
            missing.append("project_domain")
        if not intents.get("architecture"):
            missing.append("architecture")

        # In e-commerce, core components check
        if intents.get("project_domain") == "E-Commerce Marketplace":
            if not intents.get("has_catalog"):
                missing.append("catalog_scope")

        total_reqs = 4.0
        provided = total_reqs - len(missing)
        score = max(0.0, min(1.0, round(provided / total_reqs, 2)))
        return score, missing

    def _select_single_clarification_question(
        self,
        missing: List[str],
        session: ConversationSession,
        language: str,
    ) -> Optional[str]:
        """
        Selects ONE clarifying question that has NOT already been asked.
        Respects the rule: One question at a time, no bulleted lists of questions.
        """
        question_map = {
            "target_platform": {
                "en": "Are you targeting native Android with Kotlin, or do you prefer a cross-platform solution like Flutter?",
                "tanglish": "Boss, Android app native Kotlin Jetpack Compose-la pannalama, illa Flutter mari cross-platform prefer panreengala?",
                "ta": "நீங்கள் நேட்டிவ் ஆண்ட்ராய்டு கோட்லின் விரும்புகிறீர்களா அல்லது கிராஸ்-பிளாட்ஃபார்ம் முறையா?",
            },
            "architecture": {
                "en": "Shall I structure this with native Jetpack Compose and offline-first Room SQLite persistence?",
                "tanglish": "Architecture Jetpack Compose and offline-first Room SQLite vachu construct pannatuma?",
                "ta": "கட்டமைப்பு ஜெட்பேக் கம்போஸ் மற்றும் ஆஃப்லைன் ரூம் டேட்டாபேஸ் கொண்டு அமைக்கலாமா?",
            },
            "catalog_scope": {
                "en": "Should the shopping marketplace include offline catalog caching, cart management, and mock checkout?",
                "tanglish": "Marketplace-la offline catalog caching, cart management, and checkout workflow sethu deploy pannalama?",
                "ta": "ஷாப்பிங் மார்க்கெட்பிளேஸில் ஆஃப்லைன் தயாரிப்பு பட்டியல் மற்றும் கார்ட் அமைப்பை சேர்க்கலாமா?",
            },
            "project_domain": {
                "en": "Could you specify the primary objective or application category you would like me to engineer?",
                "tanglish": "Enna category app create panna vendum nu konjam specify pannunga boss?",
                "ta": "என்ன வகையான பயன்பாட்டை உருவாக்க வேண்டும் என்று குறிப்பிடுங்கள்?",
            },
        }

        for item in missing:
            if item in session.clarified_items:
                continue

            q_options = question_map.get(item, {})
            q_text = q_options.get(language, q_options.get("en", "Could you clarify your preferred specifications?"))

            # Check if this question was already asked in this session
            if q_text not in session.asked_questions:
                session.asked_questions.append(q_text)
                return q_text

        return None

    def process_message(
        self,
        message: str,
        session_id: str = "default_session",
        user_id: str = "owner",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Processes incoming user message, extracts intent, accesses Stage 8 memory,
        manages single-question clarifications, and determines mission readiness.
        """
        session = self.get_or_create_session(session_id, user_id=user_id)
        session.add_turn(role="user", text=message)

        # 1. Language detection
        lang = self._detect_language(message)
        session.language = lang
        current_lang = session.language

        # 2. Extract intents & update session
        new_intents = self._extract_intent_and_entities(message, session)
        session.extracted_intents.update(new_intents)

        # 3. Handle casual/incomplete context via Stage 8 Memory
        recalled_memories: List[Dict[str, Any]] = []
        if new_intents.get("requires_memory_recall") or "yesterday" in message.lower() or "that thing" in message.lower():
            try:
                mem_results = self._memory.search(
                    query=message,
                    memory_types=[MemoryType.EPISODIC, MemoryType.TASK, MemoryType.PROJECT],
                    limit=3,
                    db=db,
                )
                recalled_memories = [m.to_dict() for m in mem_results]
            except Exception as e:
                logger.warning("Memory retrieval lookup failed: %s", e)

        # 4. Respectful Disagreement Check (e.g. security violations, bad design choices)
        disagreement_warning = None
        if "disable auth" in message.lower() or "no security" in message.lower() or "hardcode" in message.lower():
            if current_lang in ("ta", "tanglish"):
                disagreement_warning = "Boss, security disable pandradhu risk. Production standard-la Encrypted Vault and Token auth use panradhu dhaan best."
            else:
                disagreement_warning = (
                    "With respect, disabling authentication or hardcoding secrets introduces critical vulnerabilities. "
                    "I strongly advise adhering to our zero-trust Guardian standard with encrypted session tokens instead."
                )

        # 5. Calculate Task Readiness
        readiness_score, missing_items = self._calculate_task_readiness(session)

        # Explicit user trigger to proceed
        force_proceed = any(trigger in message.lower() for trigger in ["yes", "proceed", "go ahead", "start building", "kandippa", "pannidalam", "seri", "create it", "build it"])

        # If user answered a clarification in this turn
        for item in list(missing_items):
            if item == "architecture" and ("jetpack" in message.lower() or "kotlin" in message.lower() or "yes" in message.lower() or "compose" in message.lower()):
                session.clarified_items["architecture"] = "Native Kotlin Jetpack Compose + Room SQLite"
                session.extracted_intents["architecture"] = "Native Kotlin Jetpack Compose + Room SQLite"
                if item in missing_items:
                    missing_items.remove(item)
            elif item == "catalog_scope" and ("yes" in message.lower() or "catalog" in message.lower() or "cart" in message.lower() or "checkout" in message.lower() or "kandippa" in message.lower()):
                session.clarified_items["catalog_scope"] = True
                session.extracted_intents["has_catalog"] = True
                session.extracted_intents["has_cart"] = True
                session.extracted_intents["has_checkout"] = True
                if item in missing_items:
                    missing_items.remove(item)

        # Recalculate readiness
        readiness_score, missing_items = self._calculate_task_readiness(session)

        # 6. Formulate Response
        response_text = ""
        mission_ready = (readiness_score >= 0.75) or (force_proceed and readiness_score >= 0.5)
        mission_proposal: Optional[Dict[str, Any]] = None

        if disagreement_warning:
            response_text = disagreement_warning
        elif mission_ready:
            # Requirements are sufficient! Prepare mission proposal and hand off to ULTRON Core.
            mission_id = f"mission_{session.extracted_intents.get('category', 'marketplace')}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
            session.active_mission_id = mission_id

            mission_proposal = {
                "mission_id": mission_id,
                "title": f"Build {session.extracted_intents.get('target_platform', 'Android')} {session.extracted_intents.get('project_domain', 'Shopping Marketplace')}",
                "domain": "software_engineering",
                "departments": ["software_engineering", "design_ui_ux", "cybersecurity", "quality_testing"],
                "specifications": {
                    "platform": session.extracted_intents.get("target_platform", "Android"),
                    "architecture": session.extracted_intents.get("architecture", "Native Kotlin Jetpack Compose + Room SQLite"),
                    "features": ["Product Catalog", "Cart System", "Offline Persistence", "Checkout Workflow"],
                    "security_policy": "Zero-Trust Local Sandbox + Guardian Verification",
                },
                "readiness_score": readiness_score,
                "status": "APPROVED_FOR_EXECUTION",
            }

            # Save project requirement memory in Stage 8
            owns_db = False
            mem_db = db
            if mem_db is None:
                try:
                    mem_db = SessionLocal()
                    owns_db = True
                except Exception:
                    pass

            if mem_db:
                try:
                    self._memory.remember(
                        content=f"User approved construction of {mission_proposal['title']} using {mission_proposal['specifications']['architecture']}.",
                        title=f"Mission Specifications: {mission_proposal['title']}",
                        memory_type=MemoryType.PROJECT,
                        project_id="ultron_android_marketplace",
                        structured_metadata={"tags": ["kingdom_mission", "android", "architecture_spec"]},
                        db=mem_db,
                    )
                except Exception as e:
                    logger.warning("Failed to persist mission memory: %s", e)
                finally:
                    if owns_db:
                        mem_db.close()

            if current_lang == "tanglish":
                response_text = (
                    f"Ellam clear boss! {mission_proposal['title']} build panna requirements completely ready. "
                    f"Architecture: {mission_proposal['specifications']['architecture']}. "
                    f"Software Engineering, UI/UX, matrum QA departments-a activate panni parallel execution start panren."
                )
            elif current_lang == "ta":
                response_text = (
                    f"அனைத்து தேவைகளும் தயாராக உள்ளன! {mission_proposal['title']} உருவாக்குவதற்கான "
                    f"திட்டம் அங்கீகரிக்கப்பட்டது. மென்பொருள் பொறியியல் மற்றும் தரக்கட்டுப்பாட்டு துறைகள் பணியைத் தொடங்குகின்றன."
                )
            else:
                response_text = (
                    f"Understood. The requirements for {mission_proposal['title']} are comprehensive. "
                    f"I have architected the solution using {mission_proposal['specifications']['architecture']}. "
                    f"Mobilizing Software Engineering, UI/UX, and Quality Testing departments for parallel execution now."
                )
        else:
            # Need clarification on missing items: ask strictly ONE question
            question = self._select_single_clarification_question(missing_items, session, current_lang)
            if question:
                if current_lang == "tanglish":
                    greeting = "Kandippa boss, " if len(session.turns) <= 2 else ""
                    response_text = f"{greeting}{question}"
                elif current_lang == "ta":
                    greeting = "வணக்கம். " if len(session.turns) <= 2 else ""
                    response_text = f"{greeting}{question}"
                else:
                    intro = "Certainly. Before I dispatch the engineering specialists, " if len(session.turns) <= 2 else ""
                    response_text = f"{intro}{question}"
            else:
                if current_lang == "tanglish":
                    response_text = "Boss, ungakitta irundhu detail vandhuduchu. Eppodhum ready, execute pannalama?"
                else:
                    response_text = "I have the core technical criteria noted. Shall I dispatch the agents to commence building?"

        session.add_turn(role="assistant", text=response_text, metadata={"readiness": readiness_score, "lang": current_lang})

        return {
            "session_id": session.session_id,
            "response": response_text,
            "language": current_lang,
            "readiness_score": readiness_score,
            "missing_facets": missing_items,
            "mission_ready": mission_ready,
            "mission_proposal": mission_proposal,
            "recalled_memories": recalled_memories,
        }

    def reset_session(self, session_id: str) -> None:
        if session_id in self._sessions:
            del self._sessions[session_id]


# Global singleton instance
conversation_agent = ConversationAgent()
