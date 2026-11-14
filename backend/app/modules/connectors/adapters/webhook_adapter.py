import hashlib
import hmac
import json
import time
from typing import Any, Dict, List, Optional
import httpx
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import (
    BaseConnectorAdapter,
    ConnectionTestResult,
    DiscoveredTool,
    ExecutionResult,
    HealthCheckResult,
)
from backend.app.modules.connectors.security.network_guard import NetworkGuard

logger = get_logger("creator_os.connectors.webhook")


class WebhookConnectorAdapter(BaseConnectorAdapter):
    """
    Adapter for incoming and outgoing webhooks.
    Includes HMAC-SHA256 signature validation, replay attack protection,
    and event dispatching.
    """

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        super().__init__(config, credentials)
        self.direction = self.config.get("direction", "OUTGOING").upper()
        self.target_url = self.config.get("target_url")
        self.signature_header = self.config.get("signature_header", "X-Creator-Signature")
        self.secret = self.credentials.get("webhook_secret") or self.config.get("secret", "")
        self.allow_local_dev = bool(self.config.get("allow_local_dev", False))

    def compute_signature(self, payload_bytes: bytes) -> str:
        """Computes HMAC-SHA256 hex digest for payload using webhook secret."""
        if not self.secret:
            return ""
        return hmac.new(self.secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    def verify_incoming_signature(self, raw_body: bytes, received_signature: str, timestamp_str: Optional[str] = None) -> bool:
        """
        Verifies incoming webhook signature and checks timestamp to prevent replay attacks.
        """
        if not self.secret:
            return True  # If no secret configured, open endpoint

        # Check timestamp skew (max 300s) if provided
        if timestamp_str:
            try:
                ts = float(timestamp_str)
                now = time.time()
                if abs(now - ts) > 300:
                    logger.warning(f"Webhook rejected: timestamp skew {abs(now - ts)}s > 300s (replay protection)")
                    return False
            except ValueError:
                return False

        # Support 'sha256=...' prefix
        clean_sig = received_signature.replace("sha256=", "").strip()
        expected = self.compute_signature(raw_body)
        return hmac.compare_digest(clean_sig, expected)

    async def test_connection(self) -> ConnectionTestResult:
        t0 = time.time()
        try:
            if self.direction == "OUTGOING":
                if not self.target_url:
                    raise ValueError("Outgoing webhook requires 'target_url'.")
                # Test ping
                ping_payload = {"event": "ping", "timestamp": time.time(), "source": "CREATOR_OS"}
                raw_bytes = json.dumps(ping_payload).encode("utf-8")
                sig = self.compute_signature(raw_bytes)
                headers = {
                    "Content-Type": "application/json",
                    self.signature_header: sig,
                }
                async with NetworkGuard.client(self.target_url, self.allow_local_dev, timeout=10.0) as client:
                    resp = await NetworkGuard.request(client, "POST", self.target_url, content=raw_bytes, headers=headers)
                    latency = int((time.time() - t0) * 1000)
                    is_ok = resp.status_code < 400
                    return ConnectionTestResult(
                        success=is_ok,
                        message=f"Outgoing webhook test delivered with HTTP {resp.status_code}",
                        discovered_tool_count=1,
                        latency_ms=latency,
                    )
            else:
                latency = int((time.time() - t0) * 1000)
                return ConnectionTestResult(
                    success=True,
                    message="Incoming webhook endpoint configuration verified.",
                    discovered_tool_count=1,
                    latency_ms=latency,
                )
        except Exception as e:
            latency = int((time.time() - t0) * 1000)
            return ConnectionTestResult(
                success=False,
                message="Webhook connection test failed",
                error_details=str(e),
                latency_ms=latency,
            )

    async def discover_capabilities(self) -> List[DiscoveredTool]:
        if self.direction == "OUTGOING":
            return [
                DiscoveredTool(
                    name="dispatch_webhook_event",
                    description=f"Dispatches a signed webhook event to {self.target_url}",
                    risk_level="EXTERNAL_ACTION",
                    input_schema={
                        "type": "object",
                        "properties": {
                            "event_type": {"type": "string"},
                            "payload": {"type": "object"},
                        },
                        "required": ["event_type", "payload"],
                    },
                )
            ]
        else:
            return [
                DiscoveredTool(
                    name="receive_incoming_webhook",
                    description="Processes validated incoming webhook payload",
                    risk_level="WRITE",
                    input_schema={
                        "type": "object",
                        "properties": {
                            "payload": {"type": "object"},
                        },
                    },
                )
            ]

    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        t0 = time.time()
        try:
            if self.direction == "OUTGOING":
                if not self.target_url:
                    raise ValueError("Outgoing webhook requires 'target_url'.")
                
                payload_dict = {
                    "event_type": parameters.get("event_type", "custom_event"),
                    "timestamp": time.time(),
                    "data": parameters.get("payload", {}),
                }
                raw_bytes = json.dumps(payload_dict).encode("utf-8")
                sig = self.compute_signature(raw_bytes)
                headers = {
                    "Content-Type": "application/json",
                    self.signature_header: sig,
                }
                async with NetworkGuard.client(self.target_url, self.allow_local_dev, timeout=15.0) as client:
                    resp = await NetworkGuard.request(client, "POST", self.target_url, content=raw_bytes, headers=headers)
                    duration = int((time.time() - t0) * 1000)
                    is_ok = 200 <= resp.status_code < 300
                    return ExecutionResult(
                        success=is_ok,
                        result_data={"status_code": resp.status_code, "response": resp.text[:200]},
                        duration_ms=duration,
                        error_message=None if is_ok else f"Webhook delivery returned HTTP {resp.status_code}",
                    )
            else:
                duration = int((time.time() - t0) * 1000)
                return ExecutionResult(
                    success=True,
                    result_data={"status": "RECEIVED", "payload": parameters.get("payload")},
                    duration_ms=duration,
                )
        except Exception as e:
            duration = int((time.time() - t0) * 1000)
            return ExecutionResult(success=False, error_message=str(e), duration_ms=duration)

    async def health_check(self) -> HealthCheckResult:
        res = await self.test_connection()
        return HealthCheckResult(
            status="CONNECTED" if res.success else "ERROR",
            latency_ms=res.latency_ms,
            message=res.message,
            tool_count=res.discovered_tool_count,
            last_error=res.error_details,
        )
