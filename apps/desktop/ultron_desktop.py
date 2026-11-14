#!/usr/bin/env python3
"""ULTRON native Windows desktop shell — V1.0

Launches the JARVIS holographic web UI inside an Edge app-mode window and
provides an always-on-top command overlay for quick access.  All heavy
AI work is forwarded to the local ULTRON API running on port 8001.

No third-party GUI toolkit is required; only the Win32 API via ctypes.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from typing import Any, Callable, Optional


APP_NAME = "ULTRON"
APP_VERSION = "V1.0"
DEFAULT_API_URL = "http://127.0.0.1:8001"
DEFAULT_WEB_URL = "http://127.0.0.1:3000"
DEFAULT_USERNAME = os.environ.get("ULTRON_OWNER", "admin")
DEFAULT_PASSWORD = os.environ.get("ULTRON_PASSWORD", "admin123")

WM_CREATE, WM_DESTROY, WM_SIZE, WM_COMMAND, WM_CLOSE, WM_APP = 0x0001, 0x0002, 0x0005, 0x0111, 0x0010, 0x8000
WM_LBUTTONDOWN, WM_NCLBUTTONDOWN = 0x0201, 0x00A1
SIZE_MINIMIZED, HTCAPTION = 1, 2
WS_OVERLAPPEDWINDOW, WS_VISIBLE, WS_POPUP, WS_BORDER = 0x00CF0000, 0x10000000, 0x80000000, 0x00800000
WS_CHILD, WS_TABSTOP, WS_VSCROLL, ES_MULTILINE, ES_AUTOVSCROLL, ES_WANTRETURN = 0x40000000, 0x00010000, 0x00200000, 0x0040, 0x0040, 0x1000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_CLIENTEDGE = 0x00000008, 0x00000080, 0x00000200
SW_HIDE, SW_SHOW, SW_RESTORE = 0, 5, 9
SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = 0x0002, 0x0001, 0x0040
HWND_TOPMOST = -1
IDC_ARROW = 32512
BN_CLICKED = 0
ID_EXECUTE, ID_STUDIO, ID_OVERLAY, ID_REFRESH, ID_HALT = range(1001, 1006)
ID_OVERLAY_SEND, ID_OVERLAY_MAIN, ID_OVERLAY_HIDE, ID_OVERLAY_EXIT = range(1010, 1014)
WM_RESULT = WM_APP + 41


def workspace_root() -> Path:
    configured = os.environ.get("ULTRON_WORKSPACE")
    candidates = [Path(configured)] if configured else []
    candidates.extend([
        Path(__file__).resolve().parent,
        Path(sys.executable).resolve().parent,
        Path(r"C:\Users\Admin\Music\creator v1"),
    ])
    for base in candidates:
        for parent in (base, *base.parents):
            if (parent / "scripts" / "start_ultron.py").is_file():
                return parent
    return Path(r"C:\Users\Admin\Music\creator v1")


def launcher_python() -> str:
    """Return an actual Python interpreter even when running inside ULTRON.exe."""
    if not getattr(sys, "frozen", False):
        return sys.executable
    configured = os.environ.get("ULTRON_PYTHON")
    candidates = [configured, getattr(sys, "_base_executable", None), shutil.which("python")]
    for candidate in candidates:
        if candidate and Path(candidate).name.lower() != "ultron.exe":
            return str(candidate)
    raise RuntimeError("No Python interpreter found. Set ULTRON_PYTHON to the Python executable path.")


class UltronApi:
    """Thin authenticated HTTP client for the ULTRON local API."""

    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.session_token: Optional[str] = None

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json", "User-Agent": f"ULTRON-Desktop/{APP_VERSION}"}
        if self.session_token:
            h["X-Session-Token"] = self.session_token
        return h

    def request(self, method: str, path: str, body: Optional[dict[str, Any]] = None, timeout: float = 25) -> dict[str, Any]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"{self.base_url}{path}", data=data, method=method, headers=self._headers(),
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            # If 401, session expired — clear and re-auth next call
            if exc.code == 401:
                self.session_token = None
            raise RuntimeError(f"ULTRON API {exc.code}: {detail[:280]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"ULTRON local API is unavailable: {exc.reason}") from exc

    def login(self) -> bool:
        try:
            result = self.request("POST", "/api/v1/auth/login", {
                "username": self.username, "password": self.password,
            }, timeout=10)
            token = result.get("session_token") or result.get("access_token")
            if token:
                self.session_token = token
                return True
        except Exception:
            pass
        return False

    def ensure_authenticated(self) -> None:
        """Login if no session token is held."""
        if not self.session_token:
            self.login()

    def health(self) -> dict[str, Any]:
        return self.request("GET", "/api/v1/health", timeout=4)

    def chat(self, message: str) -> str:
        self.ensure_authenticated()
        response = self.request("POST", "/api/v1/command-centre/chat", {
            "message": message, "session_id": "desktop_native",
        }, timeout=120)
        return str(response.get("text") or response.get("response") or response.get("final_report") or "Done.")

    def status(self) -> dict[str, Any]:
        self.ensure_authenticated()
        return self.request("GET", "/api/v1/command-centre/status", timeout=15)

    def specialists(self) -> list[dict[str, Any]]:
        self.ensure_authenticated()
        result = self.request("GET", "/api/v1/agent_runtime/specialists", timeout=15)
        if isinstance(result, list):
            return result
        return result.get("specialists", [])

    def emergency_stop(self) -> dict[str, Any]:
        self.ensure_authenticated()
        return self.request("POST", "/api/v1/command-centre/emergency-stop", {
            "reason": "Native desktop shell emergency stop",
        }, timeout=15)


class LocalServiceSupervisor:
    def __init__(self, root: Path, api: UltronApi) -> None:
        self.root = root
        self.api = api

    def ensure_running(self, complete: Callable[[bool, str], None]) -> None:
        def worker() -> None:
            # Already running?
            try:
                self.api.health()
                # Try to log in
                self.api.login()
                complete(True, "Local ULTRON services are online.")
                return
            except RuntimeError:
                pass
            # Start the backend
            launcher = self.root / "scripts" / "start_ultron.py"
            if not launcher.is_file():
                complete(False, f"Workspace not found at: {self.root}")
                return
            try:
                subprocess.Popen(
                    [launcher_python(), str(launcher), "--no-browser"],
                    cwd=str(self.root),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                complete(False, f"Could not start local services: {exc}")
                return
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    self.api.health()
                    self.api.login()
                    complete(True, "ULTRON services started and ready.")
                    return
                except RuntimeError:
                    time.sleep(0.75)
            complete(False, "ULTRON API did not become ready in time. Check logs/backend.log.")
        threading.Thread(target=worker, name="ultron-service-start", daemon=True).start()


if sys.platform != "win32":
    raise SystemExit("ULTRON Desktop is a Windows-only application.")

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
HINSTANCE = getattr(wintypes, "HINSTANCE", wintypes.HANDLE)
HICON = getattr(wintypes, "HICON", wintypes.HANDLE)
HCURSOR = getattr(wintypes, "HCURSOR", wintypes.HANDLE)
HBRUSH = getattr(wintypes, "HBRUSH", wintypes.HANDLE)
HFONT = getattr(wintypes, "HFONT", wintypes.HANDLE)
HMENU = getattr(wintypes, "HMENU", wintypes.HANDLE)

kernel32.GetModuleHandleW.restype = HINSTANCE
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", HINSTANCE),
        ("hIcon", HICON), ("hCursor", HCURSOR), ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", HICON),
    ]


def configure_win32_api() -> None:
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, HMENU, HINSTANCE, ctypes.c_void_p,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.LoadCursorW.argtypes = [HINSTANCE, ctypes.c_void_p]
    user32.LoadCursorW.restype = HCURSOR
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = LRESULT
    user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
    user32.SetWindowTextW.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL]
    user32.SetWindowRgn.restype = ctypes.c_int
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = ctypes.c_int
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.DestroyWindow.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    user32.MessageBoxW.restype = ctypes.c_int
    user32.ReleaseCapture.restype = wintypes.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    gdi32.CreateFontW.argtypes = [
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.LPCWSTR,
    ]
    gdi32.CreateFontW.restype = HFONT
    gdi32.CreateSolidBrush.argtypes = [wintypes.DWORD]
    gdi32.CreateSolidBrush.restype = HBRUSH
    gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRoundRectRgn.restype = wintypes.HANDLE


configure_win32_api()


def loword(value: int) -> int:
    return value & 0xFFFF


def hiword(value: int) -> int:
    return (value >> 16) & 0xFFFF


def create_control(class_name: str, text: str, style: int, x: int, y: int, width: int, height: int, parent: int, control_id: int, font: int) -> int:
    hwnd = user32.CreateWindowExW(
        WS_EX_CLIENTEDGE if class_name == "EDIT" else 0, class_name, text,
        WS_CHILD | WS_VISIBLE | style, x, y, width, height, parent, control_id,
        kernel32.GetModuleHandleW(None), None,
    )
    if font:
        user32.SendMessageW(hwnd, 0x0030, font, 1)  # WM_SETFONT
    return hwnd


def set_text(hwnd: int, text: str) -> None:
    if hwnd:
        user32.SetWindowTextW(hwnd, str(text))


def get_text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


class UltronDesktopApp:
    MAIN_CLASS = "ULTRONDesktopMain_v10"
    OVERLAY_CLASS = "ULTRONDesktopOverlay_v10"

    def __init__(self, api_url: str, web_url: str, username: str, password: str) -> None:
        self.api = UltronApi(api_url, username, password)
        self.web_url = web_url.rstrip("/")
        self.supervisor = LocalServiceSupervisor(workspace_root(), self.api)
        self.hinstance = kernel32.GetModuleHandleW(None)
        self.main_hwnd = 0
        self.overlay_hwnd = 0
        self.controls: dict[str, int] = {}
        self._results: dict[int, tuple[str, bool, str]] = {}
        self._next_result = 1
        self._web_app_opened = False
        self._font = gdi32.CreateFontW(-18, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 0, 0, "Segoe UI")
        self._small_font = gdi32.CreateFontW(-14, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 0, 0, "Segoe UI")
        self._main_proc = WNDPROC(self._main_window_proc)
        self._overlay_proc = WNDPROC(self._overlay_window_proc)
        self._register_window_classes()

    def _register_window_classes(self) -> None:
        for name, proc in ((self.MAIN_CLASS, self._main_proc), (self.OVERLAY_CLASS, self._overlay_proc)):
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = proc
            wc.hInstance = self.hinstance
            wc.hCursor = user32.LoadCursorW(None, IDC_ARROW)
            # Dark ULTRON background: RGB(10, 12, 20) = 0x000C0A0A
            wc.hbrBackground = gdi32.CreateSolidBrush(0x0014100A)
            wc.lpszClassName = name
            if not user32.RegisterClassExW(ctypes.byref(wc)) and ctypes.get_last_error() != 1410:
                raise ctypes.WinError(ctypes.get_last_error())

    def _create_main(self) -> None:
        self.main_hwnd = user32.CreateWindowExW(
            0, self.MAIN_CLASS, f"ULTRON {APP_VERSION}  |  Personal AI Super Agent",
            WS_OVERLAPPEDWINDOW | WS_VISIBLE,
            100, 60, 1200, 820, None, None, self.hinstance, None,
        )

    def _build_main_controls(self) -> None:
        h = self.main_hwnd
        create_control("STATIC", f"U.L.T.R.O.N.  {APP_VERSION}  |  Personal AI Super Agent  |  18 Departments  |  110 Specialists", 0, 20, 18, 900, 32, h, 0, self._font)
        self.controls["connection"] = create_control("STATIC", "● STARTING LOCAL SERVICES...", 0, 920, 24, 240, 22, h, 0, self._small_font)
        create_control("STATIC", "Mission Flow:  You → ULTRON Core → LangGraph Planner → 110 Specialists → Guardian Section 20 → Tools → Evidence → Result", 0, 20, 62, 1140, 22, h, 0, self._small_font)

        # Conversation log
        self.controls["conversation"] = create_control(
            "EDIT",
            "SYSTEM\r\nULTRON Desktop Command Centre starting...\r\nConnecting to local AI services...\r\n",
            ES_MULTILINE | ES_AUTOVSCROLL | WS_VSCROLL, 20, 100, 760, 420, h, 0, self._small_font,
        )
        # Read-only
        user32.SendMessageW(self.controls["conversation"], 0xCF, True, 0)  # EM_SETREADONLY

        # Command input
        create_control("STATIC", "Command:", 0, 20, 532, 70, 20, h, 0, self._small_font)
        self.controls["command"] = create_control(
            "EDIT", "", ES_MULTILINE | WS_TABSTOP | WS_VSCROLL, 20, 554, 650, 100, h, 0, self._small_font,
        )
        create_control("BUTTON", "▶  EXECUTE", WS_TABSTOP, 684, 554, 100, 46, h, ID_EXECUTE, self._small_font)
        create_control("BUTTON", "⚠  HALT", WS_TABSTOP, 684, 608, 100, 46, h, ID_HALT, self._small_font)

        # Status panels
        self.controls["status"] = create_control(
            "STATIC", "LIVE SYSTEM STATUS\r\nConnecting...", 0, 800, 100, 370, 220, h, 0, self._small_font,
        )
        self.controls["agents"] = create_control(
            "STATIC", "ACTIVE SPECIALISTS\r\nLoading registry...", 0, 800, 335, 370, 320, h, 0, self._small_font,
        )

        # Action buttons
        create_control("BUTTON", "🌐  Open JARVIS Web UI", WS_TABSTOP, 20, 670, 180, 36, h, ID_STUDIO, self._small_font)
        create_control("BUTTON", "🔲  Show Overlay", WS_TABSTOP, 212, 670, 150, 36, h, ID_OVERLAY, self._small_font)
        create_control("BUTTON", "🔄  Refresh Status", WS_TABSTOP, 376, 670, 150, 36, h, ID_REFRESH, self._small_font)

    def _create_overlay(self) -> None:
        self.overlay_hwnd = user32.CreateWindowExW(
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW, self.OVERLAY_CLASS, "ULTRON",
            WS_POPUP | WS_BORDER,
            30, 200, 320, 160, None, None, self.hinstance, None,
        )
        region = gdi32.CreateRoundRectRgn(0, 0, 320, 160, 22, 22)
        user32.SetWindowRgn(self.overlay_hwnd, region, True)
        self.controls["overlay_state"] = create_control(
            "STATIC", f"● ULTRON {APP_VERSION}  |  STANDING BY", 0, 10, 10, 295, 22,
            self.overlay_hwnd, 0, self._small_font,
        )
        self.controls["overlay_input"] = create_control(
            "EDIT", "", WS_TABSTOP, 10, 40, 298, 32, self.overlay_hwnd, 0, self._small_font,
        )
        create_control("BUTTON", "SEND", WS_TABSTOP, 10, 84, 72, 30, self.overlay_hwnd, ID_OVERLAY_SEND, self._small_font)
        create_control("BUTTON", "WEB UI", WS_TABSTOP, 90, 84, 72, 30, self.overlay_hwnd, ID_OVERLAY_MAIN, self._small_font)
        create_control("BUTTON", "HIDE", WS_TABSTOP, 170, 84, 68, 30, self.overlay_hwnd, ID_OVERLAY_HIDE, self._small_font)
        create_control("BUTTON", "EXIT", WS_TABSTOP, 246, 84, 64, 30, self.overlay_hwnd, ID_OVERLAY_EXIT, self._small_font)

    def _post_result(self, kind: str, ok: bool, payload: str) -> None:
        key = self._next_result
        self._next_result += 1
        self._results[key] = (kind, ok, payload)
        target = self.main_hwnd or self.overlay_hwnd
        if target:
            user32.PostMessageW(target, WM_RESULT, key, 0)

    def _background(self, kind: str, task: Callable[[], str]) -> None:
        def worker() -> None:
            try:
                self._post_result(kind, True, task())
            except Exception as exc:
                self._post_result(kind, False, str(exc))
        threading.Thread(target=worker, name=f"ultron-{kind}", daemon=True).start()

    def _append_conversation(self, speaker: str, text: str) -> None:
        hwnd = self.controls.get("conversation")
        if not hwnd:
            return
        # Sanitize for Win32 edit control (remove null bytes, limit length)
        clean = text.encode("utf-16", "surrogatepass").decode("utf-16")
        combined = (get_text(hwnd) + f"\r\n{speaker}\r\n{clean.strip()}\r\n")[-16000:]
        set_text(hwnd, combined)
        user32.SendMessageW(hwnd, 0x00B7, 0, 0)  # EM_SCROLLCARET to bottom

    def _send_command(self, command: str) -> None:
        command = command.strip()
        if not command:
            return
        self._append_conversation("YOU", command)
        set_text(self.controls.get("connection", 0), "● ULTRON IS PROCESSING...")
        set_text(self.controls.get("overlay_state", 0), f"● ULTRON {APP_VERSION}  |  WORKING")

        def task() -> str:
            return self.api.chat(command)
        self._background("command", task)

    def _refresh(self) -> None:
        def task() -> str:
            status = self.api.status()
            specs = self.api.specialists()
            return json.dumps({"status": status, "specialists": specs})
        self._background("refresh", task)

    def _ensure_services(self) -> None:
        self.supervisor.ensure_running(lambda ok, msg: self._post_result("service", ok, msg))

    def _open_web_app(self) -> None:
        """Open the Next.js JARVIS UI in Edge app-mode (frameless native window)."""
        if self._web_app_opened:
            return
        self._web_app_opened = True
        edge_paths = [
            shutil.which("msedge.exe"),
            shutil.which("msedge"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for path in edge_paths:
            if path and Path(path).is_file():
                try:
                    subprocess.Popen(
                        [str(path), f"--app={self.web_url}", "--start-maximized"],
                    )
                    return
                except OSError:
                    continue
        # Fallback: default browser
        webbrowser.open(self.web_url)

    def _handle_result(self, key: int) -> None:
        result = self._results.pop(key, None)
        if not result:
            return
        kind, ok, payload = result
        if kind == "service":
            status_text = "● CONNECTED  |  JARVIS READY" if ok else "● API OFFLINE"
            overlay_text = f"● ULTRON {APP_VERSION}  |  READY" if ok else f"● ULTRON {APP_VERSION}  |  API OFFLINE"
            set_text(self.controls.get("connection", 0), status_text)
            set_text(self.controls.get("overlay_state", 0), overlay_text)
            self._append_conversation("SYSTEM", payload)
            if ok:
                self._refresh()
        elif kind == "command":
            set_text(self.controls.get("connection", 0), "● CONNECTED  |  JARVIS READY" if ok else "● COMMAND ERROR")
            set_text(self.controls.get("overlay_state", 0), f"● ULTRON {APP_VERSION}  |  READY" if ok else f"● ULTRON {APP_VERSION}  |  CHECK MAIN")
            self._append_conversation("JARVIS", payload if ok else f"Error: {payload}")
            if ok:
                self._refresh()
        elif kind == "refresh":
            if not ok:
                set_text(self.controls.get("status", 0), f"LIVE SYSTEM STATUS\r\nUnavailable: {payload[:120]}")
                return
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                return
            status = data.get("status", {})
            subsystems = status.get("subsystems", {})
            cluster = subsystems.get("distributed_cluster", {})
            missions = subsystems.get("missions", {})
            access = subsystems.get("universal_access", {})
            hw = status.get("hardware", {})
            set_text(self.controls.get("status", 0), (
                "LIVE SYSTEM STATUS\r\n"
                f"Mode: {status.get('operational_mode', 'ACTIVE')}\r\n"
                f"Alert: {status.get('alert_level', 'GREEN')}\r\n"
                f"Model: {status.get('active_reasoning_model', 'not configured')}\r\n"
                f"Cluster: {cluster.get('online_nodes', 0)}/{cluster.get('total_nodes', 5)} nodes  {cluster.get('status', '')}\r\n"
                f"Missions: {missions.get('active_missions', 0)} active  {missions.get('completed_missions', 0)} done\r\n"
                f"Devices: {access.get('online_devices', 0)}/{access.get('devices_total', 0)} online\r\n"
                f"CPU: {hw.get('cpu_percent', '—')}%   RAM: {hw.get('ram_percent', '—')}%"
            ))
            specs = data.get("specialists", [])
            set_text(self.controls.get("agents", 0),
                "ACTIVE SPECIALISTS\r\n" +
                "\r\n".join(f"  ● {s.get('agent_name') or s.get('name', 'Specialist')}" for s in specs[:18])
            )
            set_text(self.controls.get("connection", 0), "● CONNECTED  |  JARVIS READY")

    def _emergency_stop(self) -> None:
        confirmed = user32.MessageBoxW(
            self.main_hwnd,
            "Stop all active ULTRON missions immediately?\n\nThis will halt all running agents.",
            APP_NAME, 0x00000004 | 0x00000030,
        )
        if confirmed == 6:  # IDYES
            self._background("command", lambda: str(self.api.emergency_stop()))

    def _main_window_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_CREATE:
            self.main_hwnd = hwnd
            self._build_main_controls()
            return 0
        if msg == WM_COMMAND and hiword(wparam) == BN_CLICKED:
            cid = loword(wparam)
            if cid == ID_EXECUTE:
                cmd = get_text(self.controls["command"])
                set_text(self.controls["command"], "")
                self._send_command(cmd)
            elif cid == ID_STUDIO:
                self._web_app_opened = False
                self._open_web_app()
            elif cid == ID_OVERLAY:
                self.show_overlay()
            elif cid == ID_REFRESH:
                self._refresh()
            elif cid == ID_HALT:
                self._emergency_stop()
            return 0
        if msg == WM_RESULT:
            self._handle_result(int(wparam))
            return 0
        if msg == WM_SIZE and int(wparam) == SIZE_MINIMIZED:
            user32.ShowWindow(hwnd, SW_HIDE)
            self.show_overlay()
            return 0
        if msg == WM_CLOSE:
            user32.ShowWindow(hwnd, SW_HIDE)
            self.show_overlay()
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _overlay_window_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_COMMAND and hiword(wparam) == BN_CLICKED:
            cid = loword(wparam)
            if cid == ID_OVERLAY_SEND:
                cmd = get_text(self.controls["overlay_input"])
                set_text(self.controls["overlay_input"], "")
                self._send_command(cmd)
            elif cid == ID_OVERLAY_MAIN:
                self._web_app_opened = False
                self._open_web_app()
            elif cid == ID_OVERLAY_HIDE:
                user32.ShowWindow(hwnd, SW_HIDE)
            elif cid == ID_OVERLAY_EXIT:
                user32.DestroyWindow(hwnd)
                user32.DestroyWindow(self.main_hwnd)
            return 0
        if msg == WM_RESULT:
            self._handle_result(int(wparam))
            return 0
        if msg == WM_LBUTTONDOWN:
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
            return 0
        if msg == WM_CLOSE:
            user32.ShowWindow(hwnd, SW_HIDE)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def show_main(self) -> None:
        if not self.main_hwnd:
            self._create_main()
        user32.ShowWindow(self.main_hwnd, SW_SHOW)
        user32.SetForegroundWindow(self.main_hwnd)

    def show_overlay(self) -> None:
        if not self.overlay_hwnd:
            self._create_overlay()
        user32.ShowWindow(self.overlay_hwnd, SW_SHOW)
        user32.SetWindowPos(
            self.overlay_hwnd, HWND_TOPMOST, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
        )

    def run(self) -> None:
        """Main application entry point."""
        # Show native main window and compact overlay, start services, then open JARVIS web UI
        self.show_main()
        self.show_overlay()
        self._ensure_services()
        self._open_web_app()
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))


def main() -> None:
    parser = argparse.ArgumentParser(description=f"ULTRON {APP_VERSION} native Windows desktop shell")
    parser.add_argument("--api-url", default=os.environ.get("ULTRON_API_URL", DEFAULT_API_URL))
    parser.add_argument("--web-url", default=os.environ.get("ULTRON_WEB_URL", DEFAULT_WEB_URL))
    parser.add_argument("--username", default=DEFAULT_USERNAME)
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    parser.add_argument("--diagnose", action="store_true", help="Print resolved paths and exit")
    args = parser.parse_args()
    if args.diagnose:
        print(json.dumps({
            "workspace": str(workspace_root()),
            "api_url": args.api_url,
            "web_url": args.web_url,
            "username": args.username,
            "version": APP_VERSION,
        }, indent=2))
        return
    UltronDesktopApp(
        api_url=args.api_url,
        web_url=args.web_url,
        username=args.username,
        password=args.password,
    ).run()


if __name__ == "__main__":
    main()
