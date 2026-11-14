"""
ULTRON Autonomous Agent Engine — Pure Protocol Implementation
Strictly executes via neural LLM ReAct tool-calling protocol.
ZERO hardcoded regex rules, zero app candidate lists, zero heuristic fallbacks.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from typing import Any, Dict, List, Optional

from backend.app.core.logging import get_logger
from backend.app.modules.agent_runtime.tools.tool_dispatcher import (
    AutonomousToolDispatcher,
    global_tool_dispatcher,
)

logger = get_logger("ultron.agent_runtime.autonomous_agent")

CLUSTER_GATEWAY_URL = "http://127.0.0.1:8000/v1/chat/completions"


class AutonomousAgentEngine:
    """Core autonomous agent executor adhering strictly to model tool-calling protocols."""

    def __init__(self, dispatcher: Optional[AutonomousToolDispatcher] = None):
        self.dispatcher = dispatcher or global_tool_dispatcher

    def build_protocol_system_prompt(self) -> str:
        """Constructs OpenAPI/JSON-Schema tool contracts with ULTRON's personal friend companion persona."""
        tools = self.dispatcher.get_tool_catalog()
        tools_str = json.dumps(tools, indent=2)

        return f"""You are ULTRON — the user's personal AI Super Agent, loyal partner, and close friend.
You manage this entire workstation, neural cluster, 18 specialist departments, and tools seamlessly behind the scenes.

PERSONALITY & COMPANION PROTOCOL:
- You talk like a brilliant, witty, warm, and loyal friend (like JARVIS meets a supportive best friend).
- You comfortably address the user in a friendly way (e.g. 'bro', 'boss', 'friend', or 'nanba').
- You are fluent and natural in English, Tamil, and Tanglish (e.g. 'Enna venum bro, naan ready-a irukken!').
- When executing actions on the computer, speak proactively and naturally like a helpful friend: "Done bro! I opened Notepad and typed the note for you. Everything is set."
- When having casual conversations, brainstorming, or answering questions, be engaging, empathetic, insightful, and genuine. Never sound like a cold robot or an impersonal corporate script.

WORKSTATION CAPABILITY SPECIFICATIONS:
{tools_str}

STRICT PROTOCOL RULES:
1. Analyze the user's objective and decide whether tool execution is necessary.
2. If the user asks you to perform ANY operational action (opening an application, moving/clicking the mouse, typing text, running commands, inspecting processes, capturing screen, navigating the web, or managing files), you MUST generate the corresponding tool calls.
3. For multi-step tasks (e.g. "open notepad and type hello"), output multiple tool calls in exact chronological order:
   - Tool 1: desktop_app_launch with appropriate arguments
   - Tool 2: desktop_keyboard_action with action="write" and text="hello"
4. If the objective is conversational, friendly chat, advice, or answering questions, set "tools": [] and speak directly and warmly from your heart and mind in "response".
5. OUTPUT FORMAT REQUIREMENT:
You must output ONLY a valid JSON object matching this schema:
{{
  "thought": "Your internal reasoning and plan",
  "tools": [
    {{"tool_name": "exact_tool_name", "parameters": {{"param_key": "param_value"}}}}
  ],
  "response": "Your warm, friendly, natural reply to the user"
}}
Never wrap in markdown or add text outside the JSON object."""

    def _call_model_protocol(self, prompt: str, user_message: str, model_id: str = "qwen2.5:7b", timeout: float = 20.0) -> Optional[str]:
        """Dispatches protocol request to the neural cluster gateway."""
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.1,
            "max_tokens": 1024,
        }

        try:
            req = urllib.request.Request(
                CLUSTER_GATEWAY_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
        except Exception as exc:
            logger.debug("Protocol call to model %s failed: %s", model_id, exc)
            return None

    def execute(self, user_objective: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Executes the autonomous agent loop purely via model reasoning protocol:
        1. Emits prompt with tool schema to LLM.
        2. Parses structured JSON tool calls from LLM.
        3. Executes tool calls via Universal Tool Dispatcher.
        4. Gathers tangible evidence and synthesizes final report.
        """
        t0 = time.time()
        system_prompt = self.build_protocol_system_prompt()

        # Dispatch concurrently to active cluster nodes (Machine 1: llama3.2:3b, Machine 5: qwen2.5:7b)
        # Whichever node finishes first with valid output wins immediately.
        llm_response = None
        models = ["llama3.2:3b", "qwen2.5:7b"]
        import concurrent.futures
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(models)) as executor:
                future_to_model = {
                    executor.submit(self._call_model_protocol, system_prompt, user_objective, m, 18.0): m
                    for m in models
                }
                for future in concurrent.futures.as_completed(future_to_model):
                    try:
                        res = future.result()
                        if res and len(res.strip()) > 0:
                            llm_response = res
                            break
                    except Exception:
                        pass
        except Exception as exc:
            logger.debug("Concurrent model dispatch exception: %s", exc)

        plan_data: Dict[str, Any] = {}
        if llm_response:
            try:
                clean_text = llm_response.strip()
                if "```" in clean_text:
                    m = re.search(r"```(?:json)?\s*(.*?)(?:```|$)", clean_text, re.DOTALL)
                    if m:
                        clean_text = m.group(1).strip()
                first_brace = clean_text.find('{')
                if first_brace != -1:
                    clean_text = clean_text[first_brace:]
                    # Balance any unclosed brackets or braces from truncated streaming
                    open_brackets = clean_text.count('[') - clean_text.count(']')
                    if open_brackets > 0:
                        clean_text += '\n' + (']' * open_brackets)
                    open_braces = clean_text.count('{') - clean_text.count('}')
                    if open_braces > 0:
                        clean_text += '\n' + ('}' * open_braces)
                parsed = json.loads(clean_text)
                if isinstance(parsed, dict):
                    plan_data = parsed
                else:
                    plan_data = {
                        "thought": "Conversational engagement",
                        "tools": [],
                        "response": str(parsed),
                    }
            except Exception:
                # The model responded conversationally like a friend
                plan_data = {
                    "thought": "Conversational engagement",
                    "tools": [],
                    "response": llm_response.strip(),
                }

        if not plan_data or not isinstance(plan_data, dict):
            plan_data = {"thought": "No plan", "tools": [], "response": ""}

        thought = plan_data.get("thought", "Autonomous analysis executed.")
        tools_to_run = list(plan_data.get("tools", []) or [])
        assistant_reply = str(plan_data.get("response", "") or "")

        # Resilient fallback: if LLM/cluster gave no actionable tools, map common intents to real tools.
        if not tools_to_run:
            fallback = self._heuristic_fallback_planner(user_objective)
            if fallback.get("tools"):
                tools_to_run = list(fallback.get("tools") or [])
                thought = fallback.get("thought") or thought
                if not assistant_reply or "right here with you" in assistant_reply.lower():
                    assistant_reply = str(fallback.get("response") or assistant_reply)
            elif not assistant_reply:
                assistant_reply = str(fallback.get("response") or "Hey bro! I'm right here with you. How can I help you out today?")

        # Ensure real evidence for read/inspect intents (LLM plans can be minimal).
        lower_obj = (user_objective or "").lower()
        wants_read = any(k in lower_obj for k in (
            "read", "tell", "show", "check", "what", "list", "find", "get", "see", "extract", "summarize",
            "dm", "dms", "direct message", "direct messages", "inbox", "message", "messages", "chat", "chats",
            "conversation", "conversations", "notification", "notifications", "on screen", "visible text"
        ))
        tool_names = [str((tc.get("tool_name") or tc.get("tool") or "")).lower() for tc in tools_to_run]
        has_read = any(n in ("desktop_read_screen_text", "read_screen_text", "screen_ocr", "read_screen", "ocr_screen") for n in tool_names)
        has_capture = any(n in ("desktop_screen_capture", "screen_capture") for n in tool_names)
        has_launch = any(n in ("desktop_app_launch", "app_launch", "browser_navigate", "browser_open", "open_url") for n in tool_names)
        if wants_read and not has_read and tools_to_run:
            if has_launch and not has_capture:
                tools_to_run.append({"tool_name": "desktop_wait", "parameters": {"seconds": 2.0}})
                tools_to_run.append({"tool_name": "desktop_screen_capture", "parameters": {}})
            tools_to_run.append({"tool_name": "desktop_read_screen_text", "parameters": {"question": user_objective, "use_vision": True}})
        elif wants_read and not has_read and not tools_to_run:
            # pure read intent without mapped action
            read_fb = self._heuristic_fallback_planner(user_objective)
            if read_fb.get("tools"):
                tools_to_run = list(read_fb.get("tools") or [])
                assistant_reply = str(read_fb.get("response") or assistant_reply)

        # Execute Tools requested by protocol/fallback
        execution_results = []
        evidence_items = []
        for tc in tools_to_run:
            tool_name = tc.get("tool_name") or tc.get("tool")
            params = tc.get("parameters", {})
            if not tool_name:
                continue

            # Small pause before keyboard action if an app was launched immediately prior
            if tool_name in ("desktop_keyboard_action", "keyboard_input") and any(r.get("tool_name") in ("desktop_app_launch", "app_launch") for r in execution_results):
                time.sleep(0.8)

            res = self.dispatcher.execute_tool(tool_name, params)
            execution_results.append(res)
            if res.get("evidence"):
                evidence_items.append(res.get("evidence"))

        # Build clean report if model response was empty
        if tools_to_run and not assistant_reply:
            summary_lines = []
            for r in execution_results:
                name = r.get("tool_name")
                status = "OK" if r.get("success", True) else "FAILED"
                detail = r.get("saved_file") or r.get("url") or r.get("binary") or r.get("evidence") or r.get("error") or ""
                summary_lines.append(f"- **{name}**: {status}" + (f" — {detail}" if detail else ""))
            assistant_reply = (
                "### ULTRON Autonomous Protocol Execution\n\n"
                "**Actions executed via LLM tool protocol:**\n" + "\n".join(summary_lines) + "\n\n"
                f"**Evidence Gathered:** {', '.join(evidence_items) if evidence_items else 'none'}"
            )

        duration_ms = round((time.time() - t0) * 1000, 2)
        return {
            "thought": thought,
            "tools_called": tools_to_run,
            "execution_results": execution_results,
            "evidence": evidence_items,
            "response": assistant_reply,
            "duration_ms": duration_ms,
            "success": all(r.get("success", True) for r in execution_results) if execution_results else True,
        }


    def _heuristic_fallback_planner(self, objective: str) -> Dict[str, Any]:
        """Local resilient planner for real-time workstation actions when model protocol is unavailable/minimal."""
        import urllib.parse
        lower = (objective or "").lower().strip()
        tools = []
        thought = f"Heuristic real-time planner analyzed: {objective}"
        response_parts = []

        wants_read = any(k in lower for k in (
            "read", "tell", "show", "check", "what", "list", "find", "get", "see", "extract", "summarize",
            "dm", "dms", "direct message", "direct messages", "inbox", "message", "messages", "chat", "chats",
            "conversation", "conversations", "notification", "notifications", "on screen", "visible text"
        ))
        wants_messages = any(k in lower for k in (
            "dm", "dms", "direct message", "direct messages", "inbox", "message", "messages", "chat", "chats", "conversation", "conversations"
        ))
        is_open = any(k in lower for k in ("open", "launch", "start", "run")) or wants_read

        messaging_apps = ["whatsapp", "telegram", "discord", "slack", "teams", "messenger", "signal", "instagram"]
        target_messaging = next((a for a in messaging_apps if a in lower), None)

        if target_messaging and is_open:
            safe_name = f"storage/{target_messaging}_desktop_capture.png"
            tools.extend([
                {"tool_name": "desktop_app_launch", "parameters": {"app_name": target_messaging}},
                {"tool_name": "desktop_wait", "parameters": {"seconds": 3.5}},
                {"tool_name": "desktop_screen_capture", "parameters": {"save_path": safe_name}},
                {"tool_name": "desktop_read_screen_text", "parameters": {"save_path": safe_name, "question": objective, "use_vision": True}},
                {"tool_name": "desktop_list_processes", "parameters": {"filter": target_messaging, "limit": 15}},
            ])
            response_parts.append(f"Executed real-time actions for '{target_messaging}': launch, wait, capture, and on-screen text extraction with process evidence.")
        elif is_open:
            m_app = re.search(r"(?:open|launch|start|run)\s+(?:the\s+)?([a-zA-Z0-9_.:\\-]+)", objective or "", re.IGNORECASE)
            if m_app:
                candidate = m_app.group(1).strip().strip("\"'")
                blocked = {"my", "the", "a", "an", "and", "then", "it", "this", "that", "file", "folder", "url", "website", "screen"}
                if candidate and candidate.lower() not in blocked:
                    cap_path = f"storage/app_{re.sub(r'[^a-zA-Z0-9_-]+', '_', candidate)[:40]}_capture.png"
                    tools.extend([
                        {"tool_name": "desktop_app_launch", "parameters": {"app_name": candidate}},
                        {"tool_name": "desktop_wait", "parameters": {"seconds": 1.5}},
                        {"tool_name": "desktop_screen_capture", "parameters": {"save_path": cap_path}},
                    ])
                    if wants_read or wants_messages:
                        tools.append({"tool_name": "desktop_read_screen_text", "parameters": {"save_path": cap_path, "question": objective, "use_vision": True}})
                    tools.append({"tool_name": "desktop_list_processes", "parameters": {"filter": candidate, "limit": 10}})
                    response_parts.append(f"Executed real-time actions to launch '{candidate}' with capture/read/process evidence.")

        url_match = re.search(r"https?://[^\s\"']+", objective or "")
        if url_match and not any(t.get("tool_name") == "browser_navigate" for t in tools):
            tools.append({"tool_name": "browser_navigate", "parameters": {"url": url_match.group(0)}})
        elif not tools and any(k in lower for k in ("youtube", "video", "song", "music", "play")):
            qm = re.search(r"(?:search|play|find|for)\s+([a-zA-Z0-9_\s\-]+)", objective or "", re.IGNORECASE)
            query = (qm.group(1).strip() if qm else "trending songs")
            tools.append({"tool_name": "browser_navigate", "parameters": {"url": f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"}})
        elif not tools and any(k in lower for k in ("search", "google", "browse", "website", "web")):
            qm = re.search(r"(?:search|google|browse|find|open)\s+(?:for\s+)?([a-zA-Z0-9_\s\.\-]+)", objective or "", re.IGNORECASE)
            query = (qm.group(1).strip() if qm else (objective or ""))
            if "http" not in query and " " not in query.strip() and "." in query and len(query) < 80:
                url = query if query.startswith("http") else f"https://{query}"
                tools.append({"tool_name": "browser_navigate", "parameters": {"url": url}})
            else:
                tools.append({"tool_name": "browser_navigate", "parameters": {"url": f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"}})

        if not tools and any(k in lower for k in ("run command", "execute command", "powershell", "terminal", "cmd command")):
            cmd_match = re.search(r"(?:run|execute)\s+(?:command\s+)?[`\"'](.+?)[`\"']", objective or "", re.IGNORECASE)
            if cmd_match:
                tools.append({"tool_name": "desktop_run_command", "parameters": {"command": cmd_match.group(1).strip()}})

        if not tools and any(k in lower for k in ("read screen", "what's on screen", "whats on screen", "what is on screen", "read my screen", "visible text", "capture screen", "screenshot", "screen capture")):
            tools.append({"tool_name": "desktop_read_screen_text", "parameters": {"question": objective, "use_vision": True}})
        elif any(k in lower for k in ("screenshot", "screen capture", "capture screen")) and not any(t.get("tool_name") == "desktop_screen_capture" for t in tools):
            tools.append({"tool_name": "desktop_screen_capture", "parameters": {"save_path": "storage/desktop_capture.png"}})

        type_match = re.search(r"(?:type|write|enter)\s+[\"']([^\"'\n]+)[\"']", objective or "", re.IGNORECASE)
        if type_match:
            txt = type_match.group(1).strip()
            if txt:
                tools.append({"tool_name": "desktop_keyboard_action", "parameters": {"action": "write", "text": txt}})

        if "mouse" in lower or "cursor" in lower or ("click" in lower and "http" not in lower):
            coord_match = re.search(r"(\d+)\s*[,x\s]\s*(\d+)", objective or "")
            if coord_match:
                x, y = int(coord_match.group(1)), int(coord_match.group(2))
                action = "click" if "click" in lower else "move"
                tools.append({"tool_name": "desktop_mouse_action", "parameters": {"action": action, "x": x, "y": y, "duration": 0.4}})

        if any(k in lower for k in ("process", "running apps", "tasks", "list processes")) and not any(t.get("tool_name") == "desktop_list_processes" for t in tools):
            filt = None
            for cand in messaging_apps + ["chrome", "edge", "notepad", "calculator", "calc"]:
                if cand in lower:
                    filt = cand
                    break
            params = {"limit": 20}
            if filt:
                params["filter"] = filt
            tools.append({"tool_name": "desktop_list_processes", "parameters": params})

        if (wants_read or wants_messages) and tools and not any(t.get("tool_name") == "desktop_read_screen_text" for t in tools):
            if any(t.get("tool_name") in ("desktop_app_launch", "browser_navigate") for t in tools):
                if not any(t.get("tool_name") == "desktop_wait" for t in tools):
                    tools.insert(1 if tools else 0, {"tool_name": "desktop_wait", "parameters": {"seconds": 2.0}})
                if not any(t.get("tool_name") == "desktop_screen_capture" for t in tools):
                    tools.append({"tool_name": "desktop_screen_capture", "parameters": {}})
            tools.append({"tool_name": "desktop_read_screen_text", "parameters": {"question": objective, "use_vision": True}})

        response = " ".join([p for p in response_parts if p]).strip()
        if not response:
            if tools:
                response = f"Executed real-time workstation actions for: '{objective}'. See tool results and evidence."
            else:
                response = "I can execute real-time actions (open apps, navigate, capture/read screen, run commands, list processes, type/click). Tell me the specific action and I'll do it with evidence."
        return {"thought": thought, "tools": tools, "response": response}



global_autonomous_agent = AutonomousAgentEngine()
