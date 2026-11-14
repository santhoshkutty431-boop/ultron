import datetime
import base64
import io
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter

logger = get_logger("ultron.access.adapter.browser")


class BrowserAccessAdapter(BaseAccessAdapter):
    """
    Adapter for web browser discovery, session management, and Playwright/CDP automation.
    Supports Chromium and Firefox with authenticated sessions, DOM inspection, form interactions,
    and screenshot capture.
    """

    BLOCKED_HOSTS = {
        "169.254.169.254",  # Cloud metadata
        "metadata.google.internal",
        "instance-data",
        "127.0.0.1",
        "localhost",
        "::1",
    }

    def __init__(self, adapter_id: str = "browser_default", config: Optional[Dict[str, Any]] = None):
        super().__init__(adapter_id, "BROWSER", config)
        self.browser_type = self.config.get("browser_type", "chromium").lower()
        self.headless = self.config.get("headless", False)
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self._playwright = None
        # Playwright's synchronous API is thread-affine. Keep browser objects on
        # one worker even when FastAPI serves successive calls on different threads.
        self._browser_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ultron-browser")

    def initialize(self, config: Optional[Dict[str, Any]] = None) -> bool:
        if config:
            self.config.update(config)
            self.browser_type = self.config.get("browser_type", self.browser_type).lower()
        self.discover_capabilities()
        logger.info(f"BrowserAccessAdapter initialized with engine: {self.browser_type}")
        return True

    def connect(self) -> bool:
        self.is_connected = True
        self._last_health = {
            "status": "HEALTHY",
            "engine": self.browser_type,
            "headless": self.headless,
            "active_sessions": len(self.sessions),
        }
        return True

    def disconnect(self) -> bool:
        return self._browser_executor.submit(self._disconnect_on_browser_thread).result()

    def _disconnect_on_browser_thread(self) -> bool:
        for sid in list(self.sessions.keys()):
            try:
                self.sessions[sid]["browser"].close()
            except Exception:
                pass
            self.sessions[sid]["status"] = "CLOSED"
        self.sessions.clear()
        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None
        self.is_connected = False
        self._last_health["status"] = "DISCONNECTED"
        return True

    def health_check(self) -> Dict[str, Any]:
        self._last_health = {
            "status": "HEALTHY" if self.is_connected else "DISCONNECTED",
            "engine": self.browser_type,
            "active_sessions": len(self.sessions),
        }
        return self._last_health

    def discover_capabilities(self) -> List[Dict[str, Any]]:
        self._capabilities = [
            {
                "name": "list_sessions",
                "description": "List all active authenticated browser sessions and open tabs",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "inspect_dom",
                "description": "Inspect page DOM structure, title, forms, and interactive elements",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "take_screenshot",
                "description": "Capture a visual screenshot of the current page viewport",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "browser_launch",
                "description": "Launch a new browser session context",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "navigate",
                "description": "Navigate active tab to a specific URL (SSRF protected)",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "click_element",
                "description": "Click an interactive DOM element by selector or text",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "fill_form",
                "description": "Populate input fields and submit web forms",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "close_session",
                "description": "Close an open browser session and discard temporary cookies",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
        ]
        return self._capabilities

    def _validate_url(self, url: str) -> str:
        """
        SSRF guard: blocks cloud metadata endpoints and malicious IP ranges.
        """
        parsed = urllib.parse.urlparse(url)
        if not parsed.scheme or parsed.scheme not in ("http", "https"):
            raise ValueError(f"Invalid URL scheme: '{parsed.scheme}'. Only http and https are allowed.")
        hostname = (parsed.hostname or "").lower()
        if (
            hostname in self.BLOCKED_HOSTS
            or hostname.startswith("10.")
            or hostname.startswith("192.168.")
            or hostname.startswith("127.")
            or hostname.startswith("172.16.")
        ):
            raise PermissionError(f"SSRF violation: Access to metadata/internal origin '{hostname}' is strictly blocked.")
        return url

    def is_url_blocked(self, url: str) -> bool:
        """Helper to test if a URL is blocked by SSRF defense filters."""
        try:
            self._validate_url(url)
            return False
        except (ValueError, PermissionError):
            return True

    def execute(self, capability: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._browser_executor.submit(
            self._execute_on_browser_thread, capability, params or {}
        ).result()

    def _execute_on_browser_thread(self, capability: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = params or {}
        if not self.is_connected:
            self.connect()

        if capability == "browser_launch":
            session_id = f"sess_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{len(self.sessions) + 1}"
            initial_url = params.get("url", "about:blank")
            if initial_url != "about:blank":
                self._validate_url(initial_url)
            try:
                from playwright.sync_api import sync_playwright
                if self._playwright is None:
                    self._playwright = sync_playwright().start()
                engine = getattr(self._playwright, self.browser_type, None)
                if engine is None:
                    raise ValueError(f"Unsupported Playwright browser engine '{self.browser_type}'.")
                browser = engine.launch(headless=self.headless)
                context = browser.new_context()
                page = context.new_page()
                if initial_url != "about:blank":
                    page.goto(initial_url, wait_until="domcontentloaded", timeout=30000)
            except Exception as exc:
                raise RuntimeError(f"Could not launch a real Playwright browser; verify the browser runtime is installed: {exc}") from exc
            session = {
                "session_id": session_id,
                "engine": self.browser_type,
                "current_url": page.url,
                "tabs": [{"tab_id": "tab_1", "url": page.url, "title": page.title() or "New Tab"}],
                "active_tab": "tab_1",
                "status": "OPEN",
                "opened_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "browser": browser,
                "context": context,
                "page": page,
            }
            self.sessions[session_id] = session
            return {"status": "LAUNCHED", "session_id": session_id, "session": self._public_session(session)}

        elif capability == "list_sessions":
            for session in self.sessions.values():
                self._sync_session(session)
            return {"count": len(self.sessions), "sessions": [self._public_session(item) for item in self.sessions.values()]}

        elif capability == "navigate":
            session_id = params.get("session_id")
            url = params.get("url")
            if not session_id or session_id not in self.sessions:
                # Auto-create if not specified
                res = self._execute_on_browser_thread("browser_launch", {"url": url})
                return res
            if not url:
                raise ValueError("URL parameter is required for navigate.")
            validated_url = self._validate_url(url)
            page = self.sessions[session_id]["page"]
            page.goto(validated_url, wait_until="domcontentloaded", timeout=30000)
            self._sync_session(self.sessions[session_id])
            return {
                "status": "NAVIGATED",
                "session_id": session_id,
                "url": page.url,
                "title": page.title(),
            }

        elif capability == "inspect_dom":
            session_id = params.get("session_id")
            sess = self.sessions.get(session_id) if session_id else (list(self.sessions.values())[0] if self.sessions else None)
            if not sess:
                return {"session_id": None, "status": "NO_ACTIVE_SESSION", "elements": []}
            page = sess["page"]
            elements = page.locator("a, button, input, textarea, select, [role=button]").evaluate_all(
                "els => els.slice(0, 100).map(e => ({tag:e.tagName.toLowerCase(), text:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('placeholder')||'').trim().slice(0,200), type:e.getAttribute('type'), name:e.getAttribute('name'), href:e.tagName==='A'?e.href:undefined}))"
            )
            return {
                "session_id": sess["session_id"],
                "url": page.url,
                "title": page.title(),
                "page_text": page.locator("body").inner_text(timeout=10000)[:12000],
                "elements": elements,
            }

        elif capability == "click_element":
            sess = self._get_session(params.get("session_id"))
            page = sess["page"]
            selector = str(params.get("selector", "")).strip()
            text = str(params.get("text", "")).strip()
            if selector:
                page.locator(selector).first.click(timeout=10000)
            elif text:
                page.get_by_text(text, exact=False).first.click(timeout=10000)
            else:
                raise ValueError("click_element requires a CSS selector or visible text.")
            self._sync_session(sess)
            return {"status": "CLICKED", "selector": selector or None, "text": text or None, "url": page.url, "title": page.title()}

        elif capability == "fill_form":
            sess = self._get_session(params.get("session_id"))
            page = sess["page"]
            fields = params.get("fields", {})
            if not isinstance(fields, dict) or not fields or len(fields) > 30:
                raise ValueError("fields must be a non-empty object with at most 30 selectors.")
            for selector, value in fields.items():
                if not isinstance(value, (str, int, float, bool)):
                    raise ValueError(f"Form value for '{selector}' must be scalar text.")
                page.locator(str(selector)).fill(str(value), timeout=10000)
            submit_selector = str(params.get("submit_selector", "")).strip()
            if submit_selector:
                page.locator(submit_selector).click(timeout=10000)
            self._sync_session(sess)
            return {"status": "SUBMITTED" if submit_selector else "FILLED", "fields_count": len(fields), "url": page.url, "title": page.title()}

        elif capability == "take_screenshot":
            sess = self._get_session(params.get("session_id"))
            image_bytes = sess["page"].screenshot(type="jpeg", quality=75, full_page=False)
            from PIL import Image
            image = Image.open(io.BytesIO(image_bytes))
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=75, optimize=True)
            return {
                "status": "CAPTURED",
                "session_id": sess["session_id"],
                "format": "image/jpeg",
                "width": image.width,
                "height": image.height,
                "data_base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
            }

        elif capability == "close_session":
            session_id = params.get("session_id")
            if session_id and session_id in self.sessions:
                sess = self.sessions.pop(session_id)
                try:
                    sess["browser"].close()
                except Exception:
                    pass
                return {"status": "CLOSED", "session_id": session_id}
            return {"status": "NOT_FOUND", "session_id": session_id}

        else:
            raise NotImplementedError(f"Browser capability '{capability}' is not recognized.")

    def _get_session(self, session_id: Optional[str]) -> Dict[str, Any]:
        session = self.sessions.get(str(session_id)) if session_id else next(iter(self.sessions.values()), None)
        if not session or session.get("status") != "OPEN":
            raise ValueError("No active browser session. Launch a browser session first.")
        return session

    @staticmethod
    def _sync_session(session: Dict[str, Any]) -> None:
        page = session["page"]
        session["current_url"] = page.url
        session["tabs"] = [{"tab_id": "tab_1", "url": page.url, "title": page.title()}]

    @staticmethod
    def _public_session(session: Dict[str, Any]) -> Dict[str, Any]:
        return {key: value for key, value in session.items() if key not in {"browser", "context", "page"}}
