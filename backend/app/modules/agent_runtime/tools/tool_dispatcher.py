"""
ULTRON Autonomous Tool Dispatcher
Provides unified, resilient execution of desktop, OS, browser, file, and MCP capabilities.
All executions produce verifiable tangible evidence.
"""

from __future__ import annotations

import base64
import io
import json
import os
import pathlib
import platform
import re
import subprocess
import time
import urllib.parse
import webbrowser
from typing import Any, Dict, List, Optional

import psutil

try:
    import pyautogui
    pyautogui.FAILSAFE = False
except ImportError:
    pyautogui = None

try:
    from PIL import ImageGrab, Image
except ImportError:
    ImageGrab = None
    try:
        from PIL import Image  # type: ignore
    except Exception:
        Image = None  # type: ignore

try:
    import pytesseract  # type: ignore
except Exception:
    pytesseract = None  # type: ignore

from backend.app.core.logging import get_logger

logger = get_logger("ultron.agent_runtime.tool_dispatcher")


class AutonomousToolDispatcher:
    """Executes real-world tools across OS, Desktop, Browser, and Subsystems."""

    def __init__(self):
        self.os_platform = platform.system().upper()

    def get_tool_catalog(self) -> List[Dict[str, Any]]:
        """Returns OpenAPI/JSON schema style tool descriptions for LLM prompting."""
        return [
            {
                "name": "desktop_app_launch",
                "description": "Launch a Windows desktop application, protocol, or executable (e.g. notepad, whatsapp, calc, explorer).",
                "parameters": {
                    "app_name": "Application name, executable, or protocol target (e.g. 'notepad', 'whatsapp', 'WhatsApp.exe', 'whatsapp:')",
                    "args": "Optional list of string arguments (e.g. URLs or file paths)",
                },
            },
            {
                "name": "desktop_wait",
                "description": "Wait/pause for a short duration to allow UI or applications to load before the next action.",
                "parameters": {
                    "seconds": "Number of seconds to wait (max 15)",
                },
            },
            {
                "name": "desktop_mouse_action",
                "description": "Move the physical mouse cursor on screen or perform clicks (move, click, double_click, right_click).",
                "parameters": {
                    "action": "One of: 'move', 'click', 'double_click', 'right_click'",
                    "x": "Integer X coordinate on screen (0 to screen width)",
                    "y": "Integer Y coordinate on screen (0 to screen height)",
                    "duration": "Seconds to take for smooth gliding movement (default: 0.3)",
                },
            },
            {
                "name": "desktop_keyboard_action",
                "description": "Type text into the currently active window or press keyboard hotkeys/shortcuts.",
                "parameters": {
                    "action": "One of: 'write', 'press', 'hotkey'",
                    "text": "Text string to type out (if action is 'write')",
                    "keys": "List of key names to press together (e.g. ['ctrl', 's'] or ['enter'])",
                },
            },
            {
                "name": "desktop_screen_capture",
                "description": "Capture the current live desktop screen and save screenshot evidence to disk.",
                "parameters": {
                    "save_path": "Optional local file path to save screenshot PNG (e.g. 'storage/screenshot.png')",
                },
            },
            {
                "name": "desktop_read_screen_text",
                "description": "Capture the current screen and extract visible on-screen text (OCR/vision). Use for reading DMs, chats, messages, notifications, or any visible UI text.",
                "parameters": {
                    "save_path": "Optional path to save the screenshot evidence",
                    "question": "Optional instruction/question about what to read (e.g. 'list my WhatsApp DMs/chats visible on screen')",
                    "use_vision": "Optional boolean; if true prefer vision-model analysis when available, else try OCR first",
                },
            },
            {
                "name": "desktop_list_processes",
                "description": "List currently running processes on the system with PID, memory, and CPU usage.",
                "parameters": {
                    "filter": "Optional search term to filter processes by name (e.g. 'whatsapp', 'python', 'edge')",
                    "limit": "Max number of processes to return (default: 15)",
                },
            },
            {
                "name": "desktop_run_command",
                "description": "Execute a Windows PowerShell or CLI command and capture stdout/stderr output.",
                "parameters": {
                    "command": "The exact PowerShell command line to run",
                },
            },
            {
                "name": "browser_navigate",
                "description": "Open a website, YouTube search, web app, or URL in the default web browser.",
                "parameters": {
                    "url": "Full destination URL to navigate to (e.g. 'https://web.whatsapp.com')",
                },
            },
            {
                "name": "file_read",
                "description": "Read the contents of a local file.",
                "parameters": {
                    "path": "Absolute or relative file path to read",
                },
            },
            {
                "name": "file_write",
                "description": "Write or create a text file on the local filesystem.",
                "parameters": {
                    "path": "File path to create or overwrite",
                    "content": "Full text content to write into the file",
                },
            },
        ]

    def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Executes the specified tool synchronously and returns evidence dictionary."""
        t0 = time.time()
        logger.info("Executing autonomous tool '%s' with params: %s", tool_name, parameters)

        try:
            if tool_name in ("desktop_app_launch", "app_launch"):
                return self._exec_app_launch(parameters, t0)
            elif tool_name in ("desktop_wait", "wait", "sleep"):
                return self._exec_wait(parameters, t0)
            elif tool_name in ("desktop_mouse_action", "mouse_event"):
                return self._exec_mouse_action(parameters, t0)
            elif tool_name in ("desktop_keyboard_action", "keyboard_input"):
                return self._exec_keyboard_action(parameters, t0)
            elif tool_name in ("desktop_screen_capture", "screen_capture"):
                return self._exec_screen_capture(parameters, t0)
            elif tool_name in ("desktop_read_screen_text", "read_screen_text", "screen_ocr", "read_screen", "ocr_screen"):
                return self._exec_read_screen_text(parameters, t0)
            elif tool_name in ("desktop_list_processes", "list_processes"):
                return self._exec_list_processes(parameters, t0)
            elif tool_name in ("desktop_run_command", "run_command"):
                return self._exec_run_command(parameters, t0)
            elif tool_name in ("browser_navigate", "browser_open", "open_url"):
                return self._exec_browser_navigate(parameters, t0)
            elif tool_name in ("file_read", "read_file"):
                return self._exec_file_read(parameters, t0)
            elif tool_name in ("file_write", "write_file"):
                return self._exec_file_write(parameters, t0)
            else:
                return {
                    "success": False,
                    "tool_name": tool_name,
                    "error": f"Unknown tool '{tool_name}'",
                    "duration_ms": round((time.time() - t0) * 1000, 2),
                }
        except Exception as exc:
            logger.exception("Error executing tool '%s': %s", tool_name, exc)
            return {
                "success": False,
                "tool_name": tool_name,
                "error": str(exc),
                "duration_ms": round((time.time() - t0) * 1000, 2),
            }

    def _exec_wait(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        seconds = float(params.get("seconds", params.get("duration", 1.0)))
        seconds = max(0.0, min(seconds, 15.0))
        time.sleep(seconds)
        return {
            "success": True,
            "tool_name": "desktop_wait",
            "status": "WAITED",
            "seconds": seconds,
            "evidence": f"waited:{seconds}s",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_app_launch(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        app_name = str(params.get("app_name") or params.get("app_path") or params.get("url") or "").strip()
        args = params.get("args", [])
        if isinstance(args, str):
            args = [args]

        if not app_name:
            raise ValueError("app_name is required for desktop_app_launch")

        # Protocol/URL targets
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+\-.]*:", app_name) or app_name.startswith("http://") or app_name.startswith("https://"):
            target = app_name
            try:
                os.startfile(target)  # type: ignore[attr-defined]
            except Exception:
                if target.startswith("http://") or target.startswith("https://"):
                    webbrowser.open(target)
                else:
                    subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
            return {
                "success": True,
                "tool_name": "desktop_app_launch",
                "status": "LAUNCHED",
                "binary": target,
                "pid": None,
                "evidence": f"app_launch:{target}",
                "duration_ms": round((time.time() - t0) * 1000, 2),
            }

        # Map common aliases to Windows binaries / launchers
        app_map = {
            "notepad": "notepad.exe",
            "calc": "calc.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
            "mspaint": "mspaint.exe",
            "explorer": "explorer.exe",
            "cmd": "cmd.exe",
            "powershell": "powershell.exe",
            "code": "code",
            "edge": "msedge.exe",
            "chrome": "chrome.exe",
            "whatsapp": "WhatsApp.exe",
        }
        lower = app_name.lower().strip().strip('"\'')
        binary = app_map.get(lower, app_name)

        # Try direct launch first
        launch_errors = []
        pid = None
        used = binary
        try:
            cmd = [binary] + [str(a) for a in args]
            proc = subprocess.Popen(cmd, shell=False)
            pid = proc.pid
        except Exception as e:
            launch_errors.append(str(e))
            # Fallbacks for Store/UWP apps (e.g. WhatsApp Desktop) and PATH-resolved names
            try:
                if lower in ("whatsapp", "whatsapp.exe"):
                    for candidate in ("whatsapp:", "WhatsApp.exe", "shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"):
                        try:
                            os.startfile(candidate)  # type: ignore[attr-defined]
                            used = candidate
                            launch_errors = []
                            break
                        except Exception as e2:
                            launch_errors.append(f"{candidate}: {e2}")
                    else:
                        subprocess.Popen(["cmd", "/c", "start", "", "whatsapp:"], shell=False)
                        used = "whatsapp:"
                        launch_errors = []
                else:
                    subprocess.Popen(["cmd", "/c", "start", "", binary] + [str(a) for a in args], shell=False)
                    used = f"start:{binary}"
                    launch_errors = []
            except Exception as e3:
                launch_errors.append(str(e3))

        if launch_errors:
            raise RuntimeError(f"Failed to launch '{app_name}': {'; '.join(launch_errors)}")

        return {
            "success": True,
            "tool_name": "desktop_app_launch",
            "status": "LAUNCHED",
            "binary": used,
            "pid": pid,
            "evidence": f"process_started:{used}" + (f":{pid}" if pid else ""),
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_mouse_action(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        if pyautogui is None:
            raise RuntimeError("pyautogui is not installed in the environment")

        action = str(params.get("action", "click")).lower()
        width, height = pyautogui.size()
        x = int(params.get("x", width // 2))
        y = int(params.get("y", height // 2))
        duration = float(params.get("duration", 0.3))

        # Clamp to bounds
        x = max(0, min(x, width - 1))
        y = max(0, min(y, height - 1))

        if action == "move":
            pyautogui.moveTo(x, y, duration=duration)
        elif action == "click":
            pyautogui.moveTo(x, y, duration=duration)
            pyautogui.click(x, y)
        elif action == "double_click":
            pyautogui.moveTo(x, y, duration=duration)
            pyautogui.doubleClick(x, y)
        elif action == "right_click":
            pyautogui.moveTo(x, y, duration=duration)
            pyautogui.rightClick(x, y)
        else:
            raise ValueError(f"Unsupported mouse action '{action}'")

        cur_x, cur_y = pyautogui.position()
        return {
            "success": True,
            "tool_name": "desktop_mouse_action",
            "action": action,
            "coordinates": {"x": cur_x, "y": cur_y},
            "evidence": f"mouse_{action}_at_({cur_x},{cur_y})",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_keyboard_action(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        if pyautogui is None:
            raise RuntimeError("pyautogui is not installed in the environment")

        action = str(params.get("action", "write")).lower()
        if action == "write":
            text = str(params.get("text", ""))
            pyautogui.write(text, interval=0.02)
            return {
                "success": True,
                "tool_name": "desktop_keyboard_action",
                "action": "write",
                "chars_typed": len(text),
                "evidence": f"keyboard_typed_{len(text)}_characters",
                "duration_ms": round((time.time() - t0) * 1000, 2),
            }
        elif action in ("press", "hotkey"):
            raw_keys = params.get("keys", params.get("key", []))
            keys = [raw_keys] if isinstance(raw_keys, str) else list(raw_keys)
            keys = [str(k).lower().strip() for k in keys if k]
            if not keys:
                keys = ["enter"]
            if action == "press":
                for k in keys:
                    pyautogui.press(k)
            else:
                pyautogui.hotkey(*keys)
            return {
                "success": True,
                "tool_name": "desktop_keyboard_action",
                "action": action,
                "keys": keys,
                "evidence": f"keyboard_{action}_{'_'.join(keys)}",
                "duration_ms": round((time.time() - t0) * 1000, 2),
            }
        else:
            raise ValueError(f"Unsupported keyboard action '{action}'")

    def _capture_screen_image(self):
        if ImageGrab is not None:
            return ImageGrab.grab()
        try:
            import mss  # type: ignore
            with mss.mss() as sct:
                mon = sct.monitors[0]
                shot = sct.grab(mon)
                from PIL import Image as PILImage  # type: ignore
                return PILImage.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        except Exception as e:
            raise RuntimeError(f"Screen capture unavailable: {e}") from e

    def _exec_read_screen_text(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        img = self._capture_screen_image()
        save_path = params.get("save_path") or f"storage/screen_read_{int(time.time())}.png"
        abs_path = os.path.abspath(str(save_path))
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        img.save(abs_path, format="PNG")

        question = str(params.get("question") or "Extract and list all visible text on screen, especially chats, DMs, messages, notifications, names, and timestamps.").strip()
        prefer_vision = bool(params.get("use_vision", False))
        extracted_text = ""
        method = ""
        errors: List[str] = []

        def _try_ocr() -> str:
            if pytesseract is None:
                raise RuntimeError("pytesseract not installed")
            # best-effort; if tesseract binary missing this raises
            return str(pytesseract.image_to_string(img) or "").strip()

        def _try_vision() -> str:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
            try:
                from backend.app.modules.ai_intelligence.service import global_model_service
                from backend.app.modules.ai_intelligence.schemas import ModelRequest, Message as AIMessage, MessageRole
                global_model_service.initialize(db=None)
                adapter = global_model_service.registry.get_adapter("instabox_cluster")
                if not adapter or not hasattr(adapter, "generate"):
                    raise RuntimeError("no vision-capable adapter available")
                v_req = ModelRequest(
                    messages=[AIMessage(
                        role=MessageRole.USER,
                        content=[
                            {"type": "text", "text": question},
                            {"type": "image", "data": b64},
                        ],
                    )],
                    model_id="moondream",
                )
                import asyncio, concurrent.futures
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop and loop.is_running():
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        v_res = pool.submit(asyncio.run, adapter.generate(v_req)).result(timeout=25)
                else:
                    v_res = asyncio.run(adapter.generate(v_req))
                return str(getattr(v_res, "content", "") or "").strip()
            except Exception as e:
                raise RuntimeError(str(e)) from e

        attempts = [("vision", _try_vision), ("ocr", _try_ocr)] if prefer_vision else [("ocr", _try_ocr), ("vision", _try_vision)]
        for name, fn in attempts:
            try:
                text = fn()
                if text:
                    extracted_text = text
                    method = name
                    break
                errors.append(f"{name}: empty result")
            except Exception as e:
                errors.append(f"{name}: {e}")

        success = bool(extracted_text)
        preview = extracted_text[:4000] if extracted_text else ""
        evidence = f"screen_text_read:{method or 'unavailable'}:{len(extracted_text)}_chars:{abs_path}"
        result: Dict[str, Any] = {
            "success": success,
            "tool_name": "desktop_read_screen_text",
            "status": "EXTRACTED" if success else "CAPTURED_NO_TEXT",
            "method": method or None,
            "saved_file": abs_path,
            "width": img.width,
            "height": img.height,
            "characters": len(extracted_text),
            "text": preview,
            "text_preview": preview[:1000],
            "question": question,
            "evidence": evidence,
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }
        if not success:
            result["note"] = (
                "Screenshot captured, but text extraction was unavailable/empty. "
                "Install/configure OCR (Tesseract + pytesseract) or a reachable vision model (e.g. moondream) "
                "and retry, or inspect the saved screenshot."
            )
            result["errors"] = errors[:6]
        return result

    def _exec_screen_capture(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        img = self._capture_screen_image()
        save_path = params.get("save_path") or f"storage/desktop_screenshot_{int(time.time())}.png"
        abs_path = os.path.abspath(str(save_path))
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        img.save(abs_path, format="PNG")

        return {
            "success": True,
            "tool_name": "desktop_screen_capture",
            "status": "CAPTURED",
            "width": img.width,
            "height": img.height,
            "saved_file": abs_path,
            "evidence": f"screenshot_saved:{abs_path}",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_list_processes(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        flt = str(params.get("filter", "")).lower()
        limit = int(params.get("limit", 15))

        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
            try:
                info = p.info
                name = info.get("name") or ""
                if flt and flt not in name.lower():
                    continue
                mem_mb = round((info.get("memory_info").rss if info.get("memory_info") else 0) / (1024 * 1024), 1)
                procs.append({
                    "pid": info.get("pid"),
                    "name": name,
                    "memory_mb": mem_mb,
                    "cpu_percent": info.get("cpu_percent") or 0.0,
                })
                if len(procs) >= limit:
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return {
            "success": True,
            "tool_name": "desktop_list_processes",
            "count": len(procs),
            "processes": procs,
            "evidence": f"process_list_returned_{len(procs)}_entries",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_run_command(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        command = str(params.get("command", "")).strip()
        if not command:
            raise ValueError("command string is required")

        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=30,
        )

        return {
            "success": res.returncode == 0,
            "tool_name": "desktop_run_command",
            "returncode": res.returncode,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
            "evidence": f"cmd_executed:returncode={res.returncode}",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_browser_navigate(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        url = str(params.get("url", "")).strip()
        if not url:
            query = params.get("query", "")
            if query:
                url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(str(query))}"
            else:
                url = "https://www.google.com"

        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"

        webbrowser.open(url)
        return {
            "success": True,
            "tool_name": "browser_navigate",
            "url": url,
            "evidence": f"browser_opened:{url}",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_file_read(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        path = str(params.get("path", "")).strip()
        if not path or not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {path}")

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(10000)

        return {
            "success": True,
            "tool_name": "file_read",
            "path": path,
            "characters": len(content),
            "content_preview": content[:1000],
            "evidence": f"file_read:{path}:{len(content)}_chars",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }

    def _exec_file_write(self, params: Dict[str, Any], t0: float) -> Dict[str, Any]:
        path = str(params.get("path", "")).strip()
        content = str(params.get("content", ""))
        if not path:
            raise ValueError("File path is required")

        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "success": True,
            "tool_name": "file_write",
            "path": path,
            "characters": len(content),
            "evidence": f"file_written:{path}:{len(content)}_chars",
            "duration_ms": round((time.time() - t0) * 1000, 2),
        }


global_tool_dispatcher = AutonomousToolDispatcher()
