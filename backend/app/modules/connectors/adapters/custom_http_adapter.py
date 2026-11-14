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
from backend.app.modules.connectors.security.risk_engine import RiskEngine

logger = get_logger("creator_os.connectors.custom_http")


class CustomHTTPConnectorAdapter(BaseConnectorAdapter):
    """
    Adapter for custom HTTP endpoints configured manually without an OpenAPI spec.
    Supports parameterized paths, query parameters, headers, body mapping, and retry policies.
    """

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        super().__init__(config, credentials)
        self.base_url = self.config.get("base_url", "").rstrip("/")
        self.endpoints = self.config.get("endpoints", [])
        self.allow_local_dev = bool(self.config.get("allow_local_dev", False))

    async def test_connection(self) -> ConnectionTestResult:
        t0 = time.time()
        try:
            if not self.base_url:
                raise ValueError("Custom HTTP connector requires 'base_url'.")

            # Simple ping/GET or head
            headers = self._build_auth_headers()
            async with NetworkGuard.client(self.base_url, self.allow_local_dev, timeout=10.0) as client:
                resp = await NetworkGuard.request(client, "GET", self.base_url, headers=headers)
                status = resp.status_code

            latency = int((time.time() - t0) * 1000)
            tools = await self.discover_capabilities()
            return ConnectionTestResult(
                success=200 <= status < 300,
                message=f"Custom HTTP endpoint returned HTTP {status}. Configured {len(tools)} tools.",
                discovered_tool_count=len(tools),
                latency_ms=latency,
                error_details=None if 200 <= status < 300 else f"Endpoint returned HTTP {status}.",
            )
        except Exception as e:
            latency = int((time.time() - t0) * 1000)
            logger.warning(f"Custom HTTP test failed: {e}")
            return ConnectionTestResult(
                success=False,
                message="Connection test failed",
                error_details=str(e),
                latency_ms=latency,
            )

    async def discover_capabilities(self) -> List[DiscoveredTool]:
        discovered: List[DiscoveredTool] = []
        for ep in self.endpoints:
            name = ep.get("name")
            if not name:
                continue
            desc = ep.get("description", f"Custom HTTP call to {ep.get('path', '/')}")
            method = ep.get("method", "GET")
            risk = ep.get("risk_level") or RiskEngine.classify_tool(name, desc, method=method).value
            schema = ep.get("input_schema", {"type": "object", "properties": {}})
            timeout = int(ep.get("timeout_seconds", 30))

            discovered.append(
                DiscoveredTool(
                    name=name,
                    description=desc,
                    risk_level=risk,
                    input_schema=schema,
                    timeout_seconds=timeout,
                )
            )
        return discovered

    def _build_auth_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        auth_type = self.config.get("auth_type", "NONE").upper()

        if auth_type == "BEARER_TOKEN" or "token" in self.credentials:
            t = self.credentials.get("token") or self.credentials.get("bearer_token")
            if t:
                headers["Authorization"] = f"Bearer {t}"
        elif auth_type == "API_KEY" or "api_key" in self.credentials:
            hdr_name = self.config.get("api_key_header", "X-API-Key")
            k = self.credentials.get("api_key")
            if k:
                headers[hdr_name] = str(k)
        elif auth_type == "CUSTOM_HEADER":
            for k, v in self.credentials.items():
                headers[k] = str(v)

        return headers

    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        t0 = time.time()
        try:
            target_ep = None
            for ep in self.endpoints:
                if ep.get("name") == tool_name:
                    target_ep = ep
                    break

            if not target_ep:
                raise ValueError(f"Endpoint tool '{tool_name}' not configured.")

            method = target_ep.get("method", "GET").upper()
            path_tmpl = target_ep.get("path", "")
            timeout = float(target_ep.get("timeout_seconds", 30.0))
            retries = int(target_ep.get("retries", 1))

            resolved_path = path_tmpl
            query_params: Dict[str, Any] = {}
            body_data: Any = None
            headers = self._build_auth_headers()

            # Merge any endpoint-specific headers
            headers.update(target_ep.get("headers", {}))

            for k, v in parameters.items():
                if k == "body":
                    body_data = v
                elif f"{{{k}}}" in resolved_path:
                    resolved_path = resolved_path.replace(f"{{{k}}}", str(v))
                else:
                    query_params[k] = v

            full_url = f"{self.base_url}{resolved_path}"
            last_err = None
            for attempt in range(max(1, retries)):
                try:
                    async with NetworkGuard.client(full_url, self.allow_local_dev, timeout=timeout) as client:
                        req_kwargs: Dict[str, Any] = {"headers": headers}
                        if query_params:
                            req_kwargs["params"] = query_params
                        if body_data is not None:
                            req_kwargs["json"] = body_data

                        resp = await NetworkGuard.request(client, method, full_url, **req_kwargs)
                        duration = int((time.time() - t0) * 1000)

                        try:
                            res_payload = resp.json()
                        except Exception:
                            res_payload = resp.text

                        is_success = 200 <= resp.status_code < 300
                        return ExecutionResult(
                            success=is_success,
                            result_data=res_payload,
                            duration_ms=duration,
                            error_message=None if is_success else f"HTTP {resp.status_code}: {resp.text[:200]}",
                            raw_response={"status_code": resp.status_code, "data": res_payload},
                        )
                except Exception as e:
                    last_err = e
                    if attempt < retries - 1:
                        import asyncio
                        await asyncio.sleep(1.0 * (attempt + 1))

            raise last_err or RuntimeError("Execution failed")

        except Exception as e:
            duration = int((time.time() - t0) * 1000)
            logger.error(f"Custom HTTP execution error on '{tool_name}': {e}")
            return ExecutionResult(
                success=False,
                error_message=str(e),
                duration_ms=duration,
            )

    async def health_check(self) -> HealthCheckResult:
        res = await self.test_connection()
        if res.success:
            return HealthCheckResult(
                status="CONNECTED",
                latency_ms=res.latency_ms,
                message="Custom HTTP endpoints healthy.",
                tool_count=res.discovered_tool_count,
            )
        return HealthCheckResult(
            status="ERROR",
            latency_ms=res.latency_ms,
            message="Health check failed",
            last_error=res.error_details,
        )
