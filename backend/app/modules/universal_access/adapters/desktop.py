import base64
import io
import os
import pathlib
import platform
import shutil
import subprocess
from typing import Any, Dict, List, Optional
import psutil

from backend.app.core.logging import get_logger
from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter

logger = get_logger("ultron.access.adapter.desktop")


class DesktopAccessAdapter(BaseAccessAdapter):
    """
    Adapter for operating system desktop control (Windows, Linux, macOS).
    Implements application launching, window/process management, file operations,
    screen capture, keyboard/mouse automation, and clipboard operations.
    """

    def __init__(self, adapter_id: str = "desktop_local", config: Optional[Dict[str, Any]] = None):
        super().__init__(adapter_id, "DESKTOP", config)
        self.os_platform = platform.system().upper()  # WINDOWS, LINUX, DARWIN
        self.allowed_roots: List[pathlib.Path] = [
            pathlib.Path(os.getcwd()).resolve(),
            pathlib.Path.home().resolve(),
        ]
        if config and "allowed_roots" in config:
            self.allowed_roots = [pathlib.Path(p).resolve() for p in config["allowed_roots"]]

    def initialize(self, config: Optional[Dict[str, Any]] = None) -> bool:
        if config:
            self.config.update(config)
        self.discover_capabilities()
        logger.info(f"DesktopAccessAdapter initialized for platform: {self.os_platform}")
        return True

    def connect(self) -> bool:
        self.is_connected = True
        self._last_health = {
            "status": "HEALTHY",
            "platform": self.os_platform,
            "os_release": platform.release(),
            "cpu_count": psutil.cpu_count(logical=True),
            "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
        }
        return True

    def disconnect(self) -> bool:
        self.is_connected = False
        self._last_health["status"] = "DISCONNECTED"
        return True

    def health_check(self) -> Dict[str, Any]:
        try:
            mem = psutil.virtual_memory()
            cpu_percent = psutil.cpu_percent(interval=None)
            self._last_health = {
                "status": "HEALTHY" if mem.percent < 95 else "DEGRADED",
                "platform": self.os_platform,
                "cpu_percent": cpu_percent,
                "memory_used_percent": mem.percent,
                "disk_usage_percent": psutil.disk_usage("/" if self.os_platform != "WINDOWS" else "C:\\").percent,
            }
        except Exception as e:
            self._last_health = {"status": "UNHEALTHY", "error": str(e)}
        return self._last_health

    def discover_capabilities(self) -> List[Dict[str, Any]]:
        self._capabilities = [
            {
                "name": "system_settings_read",
                "description": "Read host OS platform, hardware vitals, uptime, and architecture",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "list_processes",
                "description": "List currently running OS processes with CPU/memory footprint",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "screen_capture",
                "description": "Capture the primary desktop display state",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "clipboard_read",
                "description": "Read text from the system clipboard",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "clipboard_write",
                "description": "Set text in the system clipboard",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "file_read",
                "description": "Read contents of an authorized file",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "file_write",
                "description": "Write or append contents to an authorized file",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "app_launch",
                "description": "Launch an installed desktop application or executable binary",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "keyboard_input",
                "description": "Send keyboard keystrokes or shortcut combinations to active window",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "mouse_event",
                "description": "Simulate mouse move, click, or scroll coordinates",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "file_delete",
                "description": "Delete a file or folder from the filesystem",
                "risk_level": "DESTRUCTIVE",
                "requires_approval": True,
            },
            {
                "name": "kill_process",
                "description": "Terminate a running process by PID",
                "risk_level": "DESTRUCTIVE",
                "requires_approval": True,
            },
            {
                "name": "app_terminate",
                "description": "Terminate all instances of a named application",
                "risk_level": "DESTRUCTIVE",
                "requires_approval": True,
            },
            # Common operational aliases
            {
                "name": "device_info",
                "description": "Read host OS platform, hardware vitals, uptime, and architecture",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "read_file",
                "description": "Read contents of an authorized file",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "write_file",
                "description": "Write contents to an authorized file",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "delete_file",
                "description": "Delete a file or folder from the filesystem",
                "risk_level": "DESTRUCTIVE",
                "requires_approval": True,
            },
        ]
        return self._capabilities

    def _validate_path(self, target_path: str) -> pathlib.Path:
        """
        Guards against path traversal attacks. Ensures target resolves within allowed roots.
        """
        if not target_path:
            raise ValueError("Path parameter cannot be empty.")
        p = pathlib.Path(target_path).resolve()
        is_allowed = any(root == p or root in p.parents for root in self.allowed_roots)
        if not is_allowed:
            raise PermissionError(f"Access denied: Path '{target_path}' is outside authorized directories (path traversal detected).")
        return p

    def execute(self, capability: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = dict(params or {})
        if not self.is_connected:
            self.connect()

        # Capability Aliasing and Normalization
        alias_map = {
            "desktop_app_launch": "app_launch",
            "desktop_mouse_action": "mouse_event",
            "desktop_keyboard_action": "keyboard_input",
            "desktop_screen_capture": "screen_capture",
            "desktop_list_processes": "list_processes",
            "browser_navigate": "app_launch",
            "browser_open": "app_launch",
            "open_url": "app_launch",
        }
        capability = alias_map.get(capability, capability)

        # Parameter Normalization
        if capability == "app_launch":
            if "url" in params:
                params["app_path"] = "explorer.exe"
                params["args"] = [params["url"]]
            elif not params.get("app_path") and params.get("app_name"):
                name = str(params["app_name"]).lower().strip()
                name_map = {
                    "notepad": "notepad.exe",
                    "calc": "calc.exe",
                    "calculator": "calc.exe",
                    "mspaint": "mspaint.exe",
                    "paint": "mspaint.exe",
                    "explorer": "explorer.exe",
                    "cmd": "cmd.exe",
                    "powershell": "powershell.exe",
                }
                params["app_path"] = name_map.get(name, name)
            elif params.get("app_path") and not str(params["app_path"]).endswith(".exe"):
                name = str(params["app_path"]).lower().strip()
                if name in ("notepad", "calc", "calculator", "mspaint", "paint", "explorer", "cmd", "powershell"):
                    params["app_path"] = f"{name}.exe"

        elif capability == "keyboard_input":
            if "action" in params and "operation" not in params:
                params["operation"] = params["action"]

        elif capability == "mouse_event":
            if "button" not in params:
                params["button"] = "left"

        if capability in ("system_settings_read", "device_info"):
            return {
                "platform": self.os_platform,
                "platform_release": platform.release(),
                "platform_version": platform.version(),
                "machine": platform.machine(),
                "processor": platform.processor(),
                "node_name": platform.node(),
                "cpu_count": psutil.cpu_count(logical=True),
                "memory_total_bytes": psutil.virtual_memory().total,
                "boot_time": psutil.boot_time(),
            }

        elif capability == "list_processes":
            limit = int(params.get("limit", 25))
            sort_by = params.get("sort_by", "memory_percent")
            procs = []
            for p in psutil.process_iter(["pid", "name", "username", "cpu_percent", "memory_percent"]):
                try:
                    info = p.info
                    procs.append(info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            procs.sort(key=lambda x: x.get(sort_by) or 0, reverse=True)
            return {"count": len(procs), "processes": procs[:limit]}

        elif capability == "kill_process":
            pid = int(params.get("pid", 0))
            if pid <= 0:
                raise ValueError("Valid positive PID required for kill_process.")
            # Critical OS process protection
            if pid in (0, 1, 4):
                raise PermissionError("Refusing to terminate critical system kernel process.")
            proc = psutil.Process(pid)
            name = proc.name()
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except psutil.TimeoutExpired:
                proc.kill()
            return {"status": "TERMINATED", "pid": pid, "process_name": name}

        elif capability == "app_terminate":
            app_name = params.get("app_name", "").strip().lower()
            if not app_name:
                raise ValueError("app_name required.")
            terminated = []
            for p in psutil.process_iter(["pid", "name"]):
                try:
                    if app_name in p.info["name"].lower():
                        p.terminate()
                        terminated.append(p.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return {"status": "SUCCESS", "app_name": app_name, "terminated_count": len(terminated), "terminated": terminated}

        elif capability == "app_launch":
            app_path = params.get("app_path", "").strip()
            args = params.get("args", [])
            if not app_path:
                raise ValueError("app_path parameter is required.")
            # Command injection guard: do not use shell=True
            cmd = [app_path] + [str(a) for a in args]
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"status": "LAUNCHED", "pid": proc.pid, "command": cmd}

        elif capability in ("file_read", "read_file"):
            file_path = params.get("file_path") or params.get("path", "")
            max_bytes = int(params.get("max_bytes", 1024 * 1024))
            p = self._validate_path(file_path)
            if not p.is_file():
                raise FileNotFoundError(f"File not found: {file_path}")
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                content = f.read(max_bytes)
            return {"file_path": str(p), "size_bytes": p.stat().st_size, "content": content}

        elif capability in ("file_write", "write_file"):
            file_path = params.get("file_path") or params.get("path", "")
            content = params.get("content", "")
            if not isinstance(content, str):
                raise ValueError("content must be a text string.")
            if len(content.encode("utf-8")) > 5 * 1024 * 1024:
                raise ValueError("Refusing to write more than 5 MiB in one desktop action.")
            append = bool(params.get("append", False))
            p = self._validate_path(file_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = "a" if append else "w"
            with open(p, mode, encoding="utf-8") as f:
                f.write(content)
            return {"status": "WRITTEN", "file_path": str(p), "bytes_written": len(content)}

        elif capability in ("file_delete", "delete_file"):
            file_path = params.get("file_path") or params.get("path", "")
            p = self._validate_path(file_path)
            if not p.exists():
                return {"status": "ALREADY_DELETED", "file_path": str(p)}
            if not p.is_file():
                raise PermissionError("Desktop file_delete removes files only; directory deletion is disabled.")
            p.unlink()
            return {"status": "DELETED", "file_path": str(p)}

        elif capability == "clipboard_read":
            try:
                import pyperclip
                text = pyperclip.paste()
            except Exception as exc:
                raise RuntimeError(f"Clipboard read is unavailable on this desktop: {exc}") from exc
            return {"clipboard_text": text}

        elif capability == "clipboard_write":
            text = params.get("text", "")
            if not isinstance(text, str):
                raise ValueError("text must be a string.")
            try:
                import pyperclip
                pyperclip.copy(text)
                if pyperclip.paste() != text:
                    raise RuntimeError("Clipboard verification did not match the requested text.")
            except Exception as exc:
                raise RuntimeError(f"Clipboard write is unavailable on this desktop: {exc}") from exc
            return {"status": "COPIED", "length": len(text)}

        elif capability == "screen_capture":
            # Return a real, reduced screenshot. Never report a fabricated fallback as a capture.
            try:
                from PIL import ImageGrab
                img = ImageGrab.grab()
                img.thumbnail((1600, 1200))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=78, optimize=True)
                b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
                return {
                    "format": "image/jpeg",
                    "width": img.width,
                    "height": img.height,
                    "data_base64": b64,
                    "status": "CAPTURED",
                }
            except Exception as e:
                raise RuntimeError(f"Real desktop screen capture failed: {e}") from e

        elif capability == "keyboard_input":
            import pyautogui

            pyautogui.FAILSAFE = False
            operation = str(params.get("operation", "write")).lower()
            if operation == "write":
                text = params.get("text", "")
                if not isinstance(text, str) or len(text) > 4000:
                    raise ValueError("keyboard_input write requires text of at most 4000 characters.")
                interval = max(0.0, min(float(params.get("interval", 0.01)), 0.1))
                pyautogui.write(text, interval=interval)
                return {"status": "TYPED", "characters": len(text), "platform": self.os_platform}
            if operation in ("press", "hotkey"):
                raw_keys = params.get("keys", params.get("key", []))
                keys = [raw_keys] if isinstance(raw_keys, str) else list(raw_keys)
                if not keys or len(keys) > 6:
                    raise ValueError("Provide between 1 and 6 key names.")
                allowed_keys = set(pyautogui.KEYBOARD_KEYS)
                normalized = [str(key).lower() for key in keys]
                invalid = [key for key in normalized if key not in allowed_keys]
                if invalid:
                    raise ValueError(f"Unsupported key name(s): {', '.join(invalid)}")
                if operation == "press":
                    pyautogui.press(normalized)
                else:
                    pyautogui.hotkey(*normalized)
                return {"status": "KEYS_SENT", "keys": normalized, "platform": self.os_platform}
            raise ValueError("keyboard_input operation must be write, press, or hotkey.")

        elif capability == "mouse_event":
            import pyautogui

            pyautogui.FAILSAFE = False
            action = str(params.get("action", "click")).lower()
            width, height = pyautogui.size()
            x, y = int(params.get("x", -1)), int(params.get("y", -1))
            if action in ("move", "click"):
                if not (0 <= x < width and 0 <= y < height):
                    raise ValueError(f"Coordinates must be inside the primary display ({width}x{height}).")
                if action == "move":
                    pyautogui.moveTo(x, y, duration=max(0.0, min(float(params.get("duration", 0.2)), 2.0)))
                else:
                    button = str(params.get("button", "left")).lower()
                    if button not in {"left", "right", "middle"}:
                        raise ValueError("Mouse button must be left, right, or middle.")
                    clicks = int(params.get("clicks", 1))
                    if clicks not in (1, 2):
                        raise ValueError("Only single and double click actions are supported.")
                    pyautogui.click(x=x, y=y, button=button, clicks=clicks)
            elif action == "scroll":
                amount = int(params.get("amount", 0))
                if not -20 <= amount <= 20:
                    raise ValueError("Scroll amount must be between -20 and 20.")
                pyautogui.moveTo(max(0, min(x, width - 1)), max(0, min(y, height - 1)))
                pyautogui.scroll(amount)
            else:
                raise ValueError("mouse_event action must be move, click, or scroll.")
            return {"status": "EXECUTED", "action": action, "x": x, "y": y, "display": {"width": width, "height": height}}

        else:
            raise NotImplementedError(f"Desktop capability '{capability}' is not recognized.")
