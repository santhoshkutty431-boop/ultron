import json
import re
import time
from typing import Any, Dict, List, Optional
import httpx
import yaml
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import (
    BaseConnectorAdapter,
    ConnectionTestResult,
    DiscoveredTool,
    ExecutionResult,
    HealthCheckResult,
)
from backend.app.modules.connectors.security.network_guard import NetworkGuard, SSRFSecurityError
from backend.app.modules.connectors.security.risk_engine import RiskEngine

logger = get_logger("creator_os.connectors.openapi")


class OpenAPIConnectorAdapter(BaseConnectorAdapter):
    """
    Adapter for REST APIs supporting OpenAPI 3.0 / 3.1 specifications in JSON or YAML.
    Discovers endpoints and operations, converting them into typed agent tools.
    """

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        super().__init__(config, credentials)
        self.spec_url = self.config.get("spec_url")
        self.spec_raw = self.config.get("spec_raw")
        self.base_url_override = self.config.get("base_url")
        self.allow_local_dev = bool(self.config.get("allow_local_dev", False))
        self._parsed_spec: Optional[Dict[str, Any]] = None
        self._operations: Dict[str, Dict[str, Any]] = {}

    async def _load_spec(self) -> Dict[str, Any]:
        if self._parsed_spec:
            return self._parsed_spec

        if self.spec_raw:
            try:
                self._parsed_spec = json.loads(self.spec_raw)
            except Exception:
                self._parsed_spec = yaml.safe_load(self.spec_raw)
            return self._parsed_spec

        if self.spec_url:
            async with NetworkGuard.client(self.spec_url, self.allow_local_dev, timeout=10.0) as client:
                resp = await NetworkGuard.request(client, "GET", self.spec_url)
                resp.raise_for_status()
                text = resp.text
                try:
                    self._parsed_spec = json.loads(text)
                except Exception:
                    self._parsed_spec = yaml.safe_load(text)
                return self._parsed_spec

        raise ValueError("OpenAPI connector requires either 'spec_raw' or 'spec_url'.")

    def _get_base_url(self, spec: Dict[str, Any]) -> str:
        if self.base_url_override:
            return self.base_url_override.rstrip("/")
        servers = spec.get("servers", [])
        if servers and isinstance(servers, list) and "url" in servers[0]:
            return servers[0]["url"].rstrip("/")
        if self.spec_url:
            from urllib.parse import urlparse
            p = urlparse(self.spec_url)
            return f"{p.scheme}://{p.netloc}"
        return "https://api.example.com"

    async def test_connection(self) -> ConnectionTestResult:
        t0 = time.time()
        try:
            tools = await self.discover_capabilities()
            latency = int((time.time() - t0) * 1000)
            return ConnectionTestResult(
                success=True,
                message=f"OpenAPI specification loaded successfully. Discovered {len(tools)} operations.",
                discovered_tool_count=len(tools),
                latency_ms=latency,
            )
        except Exception as e:
            latency = int((time.time() - t0) * 1000)
            logger.warning(f"OpenAPI connection test failed: {e}")
            return ConnectionTestResult(
                success=False,
                message="OpenAPI specification loading failed",
                error_details=str(e),
                latency_ms=latency,
            )

    async def discover_capabilities(self) -> List[DiscoveredTool]:
        spec = await self._load_spec()
        paths = spec.get("paths", {})
        discovered: List[DiscoveredTool] = []
        self._operations.clear()

        for path, path_item in paths.items():
            if not isinstance(path_item, dict):
                continue
            for method in ["get", "post", "put", "delete", "patch"]:
                if method not in path_item:
                    continue
                op = path_item[method]
                if not isinstance(op, dict):
                    continue

                op_id = op.get("operationId") or f"{method}_{re.sub(r'[^a-zA-Z0-9_]', '_', path.strip('/'))}"
                summary = op.get("summary") or op.get("description") or f"{method.upper()} {path}"
                risk = RiskEngine.classify_tool(op_id, summary, method=method)

                # Build input schema from parameters + requestBody
                properties: Dict[str, Any] = {}
                required_props: List[str] = []

                # Parameters (path, query, header)
                params = op.get("parameters", []) + path_item.get("parameters", [])
                for param in params:
                    if not isinstance(param, dict):
                        continue
                    p_name = param.get("name")
                    if not p_name:
                        continue
                    p_schema = param.get("schema", {"type": "string"})
                    p_desc = param.get("description", "")
                    properties[p_name] = {
                        "type": p_schema.get("type", "string"),
                        "description": f"({param.get('in', 'query')}) {p_desc}",
                    }
                    if param.get("required"):
                        required_props.append(p_name)

                # Request body
                req_body = op.get("requestBody", {})
                if req_body and isinstance(req_body, dict):
                    content = req_body.get("content", {})
                    json_media = content.get("application/json", {})
                    if "schema" in json_media:
                        properties["body"] = json_media["schema"]
                        if req_body.get("required"):
                            required_props.append("body")

                schema = {
                    "type": "object",
                    "properties": properties,
                    "required": required_props,
                }

                self._operations[op_id] = {
                    "method": method.upper(),
                    "path": path,
                    "parameters_def": params,
                    "has_body": "body" in properties,
                }

                discovered.append(
                    DiscoveredTool(
                        name=op_id,
                        description=summary,
                        risk_level=risk.value,
                        input_schema=schema,
                        timeout_seconds=30,
                    )
                )

        return discovered

    def _build_auth_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        auth_type = self.config.get("auth_type", "NONE").upper()

        if auth_type == "BEARER_TOKEN" or "token" in self.credentials:
            token = self.credentials.get("token") or self.credentials.get("bearer_token")
            if token:
                headers["Authorization"] = f"Bearer {token}"
        elif auth_type == "API_KEY" or "api_key" in self.credentials:
            key_name = self.config.get("api_key_header", "X-API-Key")
            key_val = self.credentials.get("api_key")
            if key_val:
                headers[key_name] = str(key_val)
        elif auth_type == "BASIC":
            import base64
            user = self.credentials.get("username", "")
            pw = self.credentials.get("password", "")
            b64 = base64.b64encode(f"{user}:{pw}".encode("utf-8")).decode("utf-8")
            headers["Authorization"] = f"Basic {b64}"
        elif auth_type == "CUSTOM_HEADER":
            for k, v in self.credentials.items():
                headers[k] = str(v)

        return headers

    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        t0 = time.time()
        try:
            if not self._operations:
                await self.discover_capabilities()

            if tool_name not in self._operations:
                raise ValueError(f"Unknown OpenAPI operation '{tool_name}'.")

            op = self._operations[tool_name]
            method = op["method"]
            path_tmpl = op["path"]
            spec = await self._load_spec()
            base_url = self._get_base_url(spec)

            # Substitute path parameters
            resolved_path = path_tmpl
            query_params: Dict[str, Any] = {}
            body_data: Any = None
            headers = self._build_auth_headers()

            # Separate path params, query params, and body
            for k, v in parameters.items():
                if k == "body":
                    body_data = v
                elif f"{{{k}}}" in resolved_path:
                    resolved_path = resolved_path.replace(f"{{{k}}}", str(v))
                else:
                    query_params[k] = v

            full_url = f"{base_url}{resolved_path}"
            async with NetworkGuard.client(full_url, self.allow_local_dev, timeout=30.0) as client:
                req_kwargs: Dict[str, Any] = {
                    "headers": headers,
                    "params": query_params if query_params else None,
                }
                if body_data is not None:
                    req_kwargs["json"] = body_data

                resp = await NetworkGuard.request(client, method, full_url, **req_kwargs)
                duration = int((time.time() - t0) * 1000)

                # Try parsing JSON, fallback to text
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
            duration = int((time.time() - t0) * 1000)
            logger.error(f"OpenAPI execution error on '{tool_name}': {e}")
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
                message="OpenAPI specification loaded and verified.",
                tool_count=res.discovered_tool_count,
            )
        return HealthCheckResult(
            status="ERROR",
            latency_ms=res.latency_ms,
            message="OpenAPI health check failed",
            last_error=res.error_details,
        )
