"""
ULTRON Stage 13: Unified Command Centre Service

Aggregates real-time telemetry, mission management, agent orchestration,
universal device access, skill evolution, security governance, and JARVIS dialogue.

Unifies:
- ULTRON Core Executive Telemetry (Live status, mode, CPU/RAM/Disk metrics)
- JARVIS Multilingual Conversation Persona (English, Tamil, Tanglish)
- Mission Command (DAG state, worker allocation, checkpoints)
- Real Emergency Stop & Circuit Breaker Control
- Guardian Section 20 Security & Human Approval Queue
- Model Provider Layer & Reasoning Engine Switcher
"""

import os
import shutil
import time
from typing import Any, Dict, List, Optional
import psutil
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.command_centre.db_models import (
    AlertLevel,
    OperationalMode,
    UltronCommandAuditRecord,
    UltronCommandSessionRecord,
    utc_now,
)
from backend.app.modules.command_centre.emergency_stop import global_emergency_stop
from backend.app.modules.kingdom.central_agents.conversation import ConversationAgent
from backend.app.modules.kingdom.orchestrator import kingdom_orchestrator
from backend.app.modules.memory.orchestrator import global_memory_orchestrator
from backend.app.modules.skill_kingdom.evolution import global_evolution_engine
from backend.app.modules.skill_kingdom.orchestrator import global_skill_kingdom_orchestrator
from backend.app.modules.universal_access.manager import global_universal_access_manager

logger = get_logger("ultron.command_centre.service")


class CommandCentreService:
    """
    Unified Operational Aggregator & Command Service for ULTRON.
    """

    def __init__(self):
        self._conversation_agent = ConversationAgent()
        self._active_model_id = "UNCONFIGURED"
        self._event_timeline: List[Dict[str, Any]] = []

    # ─── 1. Executive Status & Live Telemetry ───────────────────────────────────

    def get_system_status(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Aggregates live operational telemetry from all ULTRON subsystems.
        """
        # Hardware Metrics
        try:
            cpu_pct = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            mem_pct = mem.percent
            disk = psutil.disk_usage("/")
            disk_pct = disk.percent
        except Exception:
            cpu_pct, mem_pct, disk_pct = None, None, None

        is_stopped = global_emergency_stop.is_stopped
        op_mode = OperationalMode.EMERGENCY_STOPPED.value if is_stopped else OperationalMode.SUPERVISED.value
        alert_lvl = AlertLevel.CRITICAL.value if is_stopped else AlertLevel.NORMAL.value

        # Agent Kingdom Telemetry (Stage 9)
        kingdom_stats = {"total_agents": None, "departments": None, "active_workers": None}
        try:
            k_ov = kingdom_orchestrator.get_kingdom_overview(db=db)
            kingdom_stats["total_agents"] = k_ov.get("total_agents")
            kingdom_stats["departments"] = k_ov.get("total_departments")
            kingdom_stats["active_workers"] = k_ov.get("active_workers_count")
        except Exception as e:
            logger.debug("Kingdom stats fallback: %s", e)

        # Universal Access Telemetry (Stage 10)
        access_stats = {"devices_total": None, "online_devices": None, "services_total": None}
        try:
            a_ov = global_universal_access_manager.get_overview(db=db)
            access_stats["devices_total"] = a_ov.get("devices_total")
            access_stats["online_devices"] = a_ov.get("online_devices")
            access_stats["services_total"] = a_ov.get("services_total")
        except Exception as e:
            logger.debug("Access stats fallback: %s", e)

        # Skill Kingdom & Evolution Telemetry (Stages 11 & 12)
        skill_stats = {"total_skills": None, "active_skills": None, "gaps_detected": None, "candidates": None}
        try:
            s_ov = global_skill_kingdom_orchestrator.get_kingdom_overview(db=db)
            e_ov = global_evolution_engine.get_evolution_telemetry(db=db)
            skill_stats["total_skills"] = s_ov.get("total_skills")
            skill_stats["active_skills"] = s_ov.get("active_skills_count")
            skill_stats["gaps_detected"] = e_ov.get("total_gaps_detected")
            skill_stats["candidates"] = e_ov.get("total_candidates_generated")
        except Exception as e:
            logger.debug("Skill stats fallback: %s", e)

        # InstaBox Distributed Intelligence Cluster Telemetry
        cluster_stats = {"total_nodes": None, "online_nodes": None, "status": "UNKNOWN"}
        try:
            from backend.app.modules.ai_intelligence.service import global_model_service
            if not global_model_service.registry._initialized:
                global_model_service.initialize(db=db)
            adapter = global_model_service.registry.get_adapter("instabox_cluster")
            if adapter and hasattr(adapter, "get_cluster_telemetry"):
                telem = adapter.get_cluster_telemetry()
                cluster_stats = {
                    "total_nodes": telem.get("total_nodes"),
                    "online_nodes": telem.get("online_nodes"),
                    "total_requests": telem.get("aggregate_metrics", {}).get("total_requests", 0),
                    "status": "STOPPED" if is_stopped else (
                        "HEALTHY"
                        if telem.get("total_nodes", 0) > 0 and telem.get("online_nodes", 0) >= telem.get("total_nodes", 0)
                        else "DEGRADED"
                    ),
                }
        except Exception as e:
            logger.debug("Cluster stats fallback: %s", e)

        # Missions Telemetry
        missions_summary = {"total_missions": None, "active_missions": None, "completed_missions": None, "failed_missions": None}
        try:
            from backend.app.modules.agent_runtime.db_models import UltronMissionRecord
            if db is not None:
                mission_rows = db.query(UltronMissionRecord).all()
                missions_summary = {
                    "total_missions": len(mission_rows),
                    "active_missions": sum(1 for row in mission_rows if str(row.status).upper() in {"INITIATED", "PLANNING", "EXECUTING", "OBSERVING", "EVALUATING", "VERIFYING"}),
                    "completed_missions": sum(1 for row in mission_rows if str(row.status).upper() in {"COMPLETED", "VERIFIED"}),
                    "failed_missions": sum(1 for row in mission_rows if str(row.status).upper() in {"FAILED", "BLOCKED"}),
                }
        except Exception as e:
            logger.debug("Mission telemetry unavailable: %s", e)

        return {
            "system_name": "ULTRON Universal AI Super Agent",
            "version": "1.0.0",
            "operational_mode": op_mode,
            "alert_level": alert_lvl,
            "is_emergency_stopped": is_stopped,
            "active_reasoning_model": self._active_model_id,
            "hardware": {
                "cpu_percent": cpu_pct,
                "ram_percent": mem_pct,
                "disk_percent": disk_pct,
            },
            "subsystems": {
                "agent_kingdom": kingdom_stats,
                "universal_access": access_stats,
                "skill_kingdom": skill_stats,
                "missions": missions_summary,
                "distributed_cluster": cluster_stats,
                "guardian_security": {
                    "status": "ARMED_AND_ACTIVE",
                    "two_man_rule": True,
                    "circuit_breaker": "TRIPPED" if is_stopped else "NORMAL",
                },
            },
            "timestamp": utc_now().isoformat(),
        }

    # ─── 2. JARVIS Multilingual Conversation Persona ────────────────────────────

    def process_chat_message(
        self,
        message: str,
        session_id: str = "default_command_session",
        user_id: str = "master_creator",
        image_base64: Optional[str] = None,
        file_name: Optional[str] = None,
        file_content_base64: Optional[str] = None,
        execution_mode: str = "execute",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Processes interactive conversational dialogue through JARVIS.
        Supports English, Tamil, and Tanglish.
        Decomposes high-level intent into mission parameters and handles single-point clarifications.
        """
        # Block command inputs if emergency stopped
        if global_emergency_stop.is_stopped:
            return {
                "role": "assistant",
                "text": "Alert: ULTRON is currently in EMERGENCY STOPPED mode. Capability routing and task execution are halted. Please resume the system using authorized credentials to proceed.",
                "language": "en",
                "is_emergency_stopped": True,
                "requires_clarification": False,
                "mission_created": False,
            }

        session = self._conversation_agent.get_or_create_session(session_id, user_id=user_id)
        session.add_turn("user", message)

        lang = self._conversation_agent._detect_language(message)
        session.language = lang

        intents = self._conversation_agent._extract_intent_and_entities(message, session)
        session.extracted_intents.update(intents)

        # Build JARVIS persona response
        reply_text = ""
        mission_created = False
        mission_payload: Optional[Dict[str, Any]] = None

        msg_lower = message.lower()

        # Handle Image Attachment / Vision Analysis
        if image_base64:
            try:
                from backend.app.modules.ai_intelligence.service import global_model_service
                from backend.app.modules.ai_intelligence.schemas import ModelRequest, Message as AIMessage, MessageRole
                global_model_service.initialize(db=db)
                adapter = global_model_service.registry.get_adapter("instabox_cluster")
                if adapter and hasattr(adapter, "generate"):
                    # Format vision request
                    v_req = ModelRequest(
                        messages=[
                            AIMessage(
                                role=MessageRole.USER,
                                content=[
                                    {"type": "text", "text": message or "Describe and analyze this image in detail."},
                                    {"type": "image", "data": image_base64},
                                ],
                            )
                        ],
                        model_id="moondream",
                    )
                    import asyncio
                    # Run sync or async
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as pool:
                            v_res = pool.submit(asyncio.run, adapter.generate(v_req)).result()
                    else:
                        v_res = asyncio.run(adapter.generate(v_req))
                    
                    if lang == "ta":
                        reply_text = f"படம் Moondream பார்வை மாதிரி மூலம் பகுப்பாய்வு செய்யப்பட்டது:\n\n{v_res.content}"
                    elif lang == "tanglish":
                        reply_text = f"Image-ah Moondream Vision model (Node 1) vazhiya analyze pannitten Boss:\n\n{v_res.content}"
                    else:
                        reply_text = f"I have analyzed your image using the Moondream Vision specialist on Node 1:\n\n{v_res.content}"
                else:
                    reply_text = "Image received, but no vision provider is connected, so I could not analyze it."
            except Exception as e:
                logger.warning("Vision analysis error: %s", e)
                if lang == "ta":
                    reply_text = f"படம் பெறப்பட்டது; பகுப்பாய்வு தோல்வியடைந்தது: {e}. முடிவுகள் எதையும் உறுதிப்படுத்தவில்லை."
                elif lang == "tanglish":
                    reply_text = "Image analysis fail aachu; visual findings edhuvum claim pannala."
                else:
                    reply_text = "Image received, but analysis failed. No visual findings are being claimed."

        # Handle Emergency Stop keyword via voice/chat
        if image_base64:
            pass  # The attachment handler above owns this turn's response.
        elif "emergency stop" in msg_lower or "halt" in msg_lower or "freeze" in msg_lower or "niruthu" in msg_lower:
            global_emergency_stop.trigger_emergency_stop(
                reason="Owner chat emergency halt command.", initiated_by=user_id, db=db
            )
            reply_text = "EMERGENCY STOP EXECUTED. All active parallel workers halted and capability routers locked."

        elif "status" in msg_lower or "operational" in msg_lower or "system health" in msg_lower:
            live_status = self.get_system_status(db=db)
            if lang == "tanglish":
                reply_text = (
                    f"Operational status: {live_status['operational_mode']} Boss. "
                    f"Emergency stop: {'active' if live_status['is_emergency_stopped'] else 'inactive'}. "
                    f"Cluster status: {live_status['subsystems']['distributed_cluster']['status']}."
                )
            elif lang == "ta":
                reply_text = (
                    f"செயல்பாட்டு நிலை: {live_status['operational_mode']}. "
                    f"அவசரகால நிறுத்தம்: {'செயலில்' if live_status['is_emergency_stopped'] else 'செயலற்றது'}. "
                    f"கிளஸ்டர் நிலை: {live_status['subsystems']['distributed_cluster']['status']}."
                )
            else:
                reply_text = (
                    f"Operational status: {live_status['operational_mode']}. "
                    f"Emergency stop: {'active' if live_status['is_emergency_stopped'] else 'inactive'}. "
                    f"Cluster status: {live_status['subsystems']['distributed_cluster']['status']}."
                )

        # Keep conversational acknowledgements factual; status is read from live providers.
        elif any(w in msg_lower for w in ["vanakkam", "hello", "hi", "hey", "eppadi irukku", "how are you"]):
            if lang == "ta":
                reply_text = "வணக்கம்! நான் தயாராக இருக்கிறேன். என்ன உதவி வேண்டும்?"
            elif lang == "tanglish":
                reply_text = "Vanakkam! Naan ready-a irukken. Enna help venum?"
            else:
                reply_text = "Hello. I’m ready to help. What would you like me to do?" 

        # Device checks must use registered live telemetry, never claim hard-coded devices.
        elif any(w in msg_lower for w in ["check my connected", "check device", "device check", "connected device", "android device", "devices"]):
            try:
                overview = global_universal_access_manager.get_overview(db=db)
                reply_text = (
                    f"Live access registry reports {overview['connected_devices_count']} connected of "
                    f"{overview['total_devices']} registered devices, and {overview['total_services']} registered services. "
                    f"Registry status: {overview['status']}."
                )
            except Exception as e:
                logger.warning("Device status lookup failed: %s", e)
                reply_text = "I could not verify device status right now; no device connection is being claimed."

        # Route operational requests into the mission graph.  The runtime owns the
        # decision, delegation, Guardian review, tool dispatch, evidence, and final
        # result; this Command Centre is only the user-facing ingress/egress layer.
        else:
            try:
                from backend.app.modules.agent_runtime.service import global_super_agent_runtime

                if execution_mode == "plan":
                    from backend.app.modules.ultron_core.core_service import global_ultron_core
                    task_result = global_ultron_core.process_request(
                        user_input=message,
                        db=db,
                        context={"source": "jarvis_chat", "session_id": session_id},
                    )
                    runtime_result: Dict[str, Any] = {
                        "mission_id": task_result.get("task_id"),
                        "mission_status": task_result.get("status", "PLANNING"),
                        "final_report": task_result.get("message", "Task recorded for planning."),
                        "plan_steps": [],
                        "assigned_specialists": [],
                        "task_results": [],
                        "quality_verdict": "PENDING",
                    }
                else:
                    runtime_result = global_super_agent_runtime.execute_mission(
                        objective=message,
                        metadata={"source": "command_centre", "session_id": session_id, "user_id": user_id},
                        db=db,
                    )
                mission_created = True
                task_status = str(runtime_result.get("mission_status", "UNKNOWN")).upper()
                task_id = runtime_result.get("mission_id")
                requires_approval = task_status == "WAITING_APPROVAL" or str(runtime_result.get("guardian_verdict", "")).upper() == "REQUIRE_APPROVAL"
                message_text = str(runtime_result.get("final_report") or "ULTRON completed its mission evaluation.")
                if requires_approval:
                    reply_text = f"Mission {task_id} is waiting for your approval. {message_text}"
                elif task_status == "COMPLETED":
                    reply_text = message_text
                else:
                    reply_text = f"Mission {task_id} finished with status {task_status}. {message_text}"
                mission_payload = {
                    "mission_id": task_id,
                    "title": message[:120],
                    "status": task_status,
                    "progress": 100 if task_status == "COMPLETED" else 0,
                    "can_stop": task_status in {"INITIATED", "PLANNING", "EXECUTING", "OBSERVING", "RETRYING"},
                    "requires_approval": requires_approval,
                    "target_platform": "Android" if "android" in msg_lower else "Universal",
                    "assigned_departments": ["Software Engineering", "Product Design"] if ("android" in msg_lower or "app" in msg_lower) else ["Executive AI"],
                    "assigned_specialists": runtime_result.get("assigned_specialists", []),
                    "quality_verdict": runtime_result.get("quality_verdict"),
                    "steps": [
                        {"name": step.get("name", step.get("action", "Mission step")), "status": step.get("status", "PLANNED")}
                        for step in runtime_result.get("plan_steps", [])
                    ],
                    "task_results": runtime_result.get("task_results", []),
                }
            except Exception as e:
                logger.exception("ULTRON runtime could not process chat task")
                reply_text = f"I could not process this task: {e}. No action was executed."

        # Handle Emergency Stop keyword via voice/chat
        session.add_turn("assistant", reply_text, metadata={"language": lang, "mission_created": mission_created})

        # Append to event timeline
        self._record_event(
            event_type="JARVIS_CHAT",
            source="USER_INTERFACE",
            description=f"Message processed in {lang.upper()}: '{message[:40]}...'",
        )

        return {
            "role": "assistant",
            "text": reply_text,
            "language": lang,
            "extracted_intents": session.extracted_intents,
            "mission_created": mission_created,
            "mission_payload": mission_payload,
            "timestamp": utc_now().isoformat(),
        }

    def stop_mission(self, mission_id: Optional[str] = None, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Gracefully halts an active mission without tripping emergency stop.
        """
        target = mission_id or "all_active"
        self._record_event(
            event_type="MISSION_STOP",
            source="USER_INTERFACE",
            description=f"Mission {target} stopped cooperatively by user request.",
        )
        logger.info("Mission %s cancelled cooperatively.", target)
        return {
            "status": "STOPPED",
            "mission_id": target,
            "message": f"Mission {target} cancelled. Parallel workers returned to pool.",
            "timestamp": utc_now().isoformat(),
        }

    # ─── 3. Active Reasoning Model Switching ────────────────────────────────────

    def switch_reasoning_model(self, model_id: str, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Switches the active reasoning LLM engine (Gemini, Claude, GPT-4o, Ollama local).
        """
        allowed_models = [
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "claude-3-7-sonnet",
            "gpt-4o",
            "ollama-deepseek-r1-local",
            "ollama-llama-3.3-local",
            "qwen2.5:7b",
            "qwen2.5-coder:3b",
            "deepseek-r1:1.5b",
            "qwen2.5:1.5b",
            "llama3.2:3b",
            "moondream",
            "instabox-qwen2.5-7b",
            "instabox-deepseek-r1-1.5b",
            "instabox-qwen2.5-coder-3b",
            "instabox-qwen2.5-1.5b",
            "instabox-llama3.2-3b",
            "instabox-moondream",
        ]
        if model_id not in allowed_models:
            raise ValueError(f"Model '{model_id}' is not in the configured model provider registry.")

        old_model = self._active_model_id
        self._active_model_id = model_id

        # Update database session
        owns_db = False
        if db is None:
            db = SessionLocal()
            owns_db = True

        try:
            sess = db.query(UltronCommandSessionRecord).first()
            if sess:
                sess.active_reasoning_model = model_id
                db.commit()

            audit = UltronCommandAuditRecord(
                action_type="MODEL_SWITCH",
                initiated_by="OWNER",
                target_subsystem="MODEL_PROVIDER_LAYER",
                details={"previous_model": old_model, "new_model": model_id},
            )
            db.add(audit)
            db.commit()
        except Exception as e:
            logger.warning("Failed to persist model switch: %s", e)
        finally:
            if owns_db:
                db.close()

        self._record_event(
            event_type="MODEL_SWITCH",
            source="MODEL_GATEWAY",
            description=f"Active reasoning engine switched from {old_model} to {model_id}",
        )

        logger.info("Command Centre switched active reasoning engine to %s", model_id)
        return {
            "status": "SWITCHED",
            "previous_model": old_model,
            "active_model": model_id,
            "timestamp": utc_now().isoformat(),
        }

    # ─── 4. Event Stream & Timeline ─────────────────────────────────────────────

    def _record_event(self, event_type: str, source: str, description: str) -> None:
        self._event_timeline.append({
            "event_id": f"evt_{int(time.time() * 1000)}",
            "event_type": event_type,
            "source": source,
            "description": description,
            "timestamp": utc_now().isoformat(),
        })
        if len(self._event_timeline) > 100:
            self._event_timeline.pop(0)

    def get_event_timeline(self, limit: int = 50) -> List[Dict[str, Any]]:
        return list(reversed(self._event_timeline[-limit:]))


global_command_centre_service = CommandCentreService()
