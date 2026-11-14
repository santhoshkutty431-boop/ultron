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
        """Constructs OpenAPI/JSON-Schema tool contracts for the model."""
        tools = self.dispatcher.get_tool_catalog()
        tools_str = json.dumps(tools, indent=2)

        return f"""You are ULTRON, the Autonomous AI Super Agent.
You control this workstation and software environment dynamically through structured tool calls.

WORKSTATION CAPABILITY SPECIFICATIONS:
{tools_str}

STRICT PROTOCOL RULES:
1. Analyze the user's objective and decide whether tool execution is necessary.
2. If the user asks you to perform ANY operational action (opening an application, moving/clicking the mouse, typing text, running commands, inspecting processes, capturing screen, navigating the web, or managing files), you MUST generate the corresponding tool calls.
3. For multi-step tasks (e.g. "open notepad and type hello"), output multiple tool calls in exact chronological order:
   - Tool 1: desktop_app_launch with appropriate arguments
   - Tool 2: desktop_keyboard_action with action="write" and text="hello"
4. If the objective is conversational or conceptual, set "tools": [] and provide the complete response in "response".
5. OUTPUT FORMAT REQUIREMENT:
You must output ONLY a valid JSON object matching this schema:
{{
  "thought": "Your internal reasoning and plan",
  "tools": [
    {{"tool_name": "exact_tool_name", "parameters": {{"param_key": "param_value"}}}}
  ],
  "response": "Your conversational reply to the user"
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

        # Dispatch via neural models on the cluster
        llm_response = None
        for model in ["qwen2.5:7b", "llama3.2:3b", "qwen2.5:1.5b"]:
            llm_response = self._call_model_protocol(system_prompt, user_objective, model_id=model, timeout=20.0)
            if llm_response:
                break

        plan_data: Dict[str, Any] = {}
        if llm_response:
            try:
                clean_text = llm_response.strip()
                if "```" in clean_text:
                    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean_text, re.DOTALL)
                    if m:
                        clean_text = m.group(1)
                else:
                    m = re.search(r"\{.*\}", clean_text, re.DOTALL)
                    if m:
                        clean_text = m.group(0)
                plan_data = json.loads(clean_text)
            except Exception as e:
                logger.warning("Protocol JSON parse failed: %s. Raw LLM output: %s", e, llm_response[:300])

        # If model did not return valid protocol output, report protocol status truthfully
        if not plan_data:
            return {
                "thought": "Model protocol execution attempted.",
                "tools_called": [],
                "execution_results": [],
                "evidence": [],
                "response": "Agent Protocol Notice: Neural reasoning engine was unreachable or did not return a valid tool JSON structure.",
                "duration_ms": round((time.time() - t0) * 1000, 2),
                "success": False,
            }

        thought = plan_data.get("thought", "Autonomous protocol analysis executed.")
        tools_to_run = plan_data.get("tools", [])
        assistant_reply = plan_data.get("response", "")

        # Execute Tools requested by the LLM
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


global_autonomous_agent = AutonomousAgentEngine()
