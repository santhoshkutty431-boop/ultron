import asyncio
import os
import time
from typing import Any, Dict, List, Optional
import httpx
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import (
    BaseConnectorAdapter,
    ConnectionTestResult,
    DiscoveredTool,
    ExecutionResult,
    HealthCheckResult,
)
from backend.app.modules.connectors.security.risk_engine import RiskEngine
from backend.app.modules.connectors.security.network_guard import NetworkGuard

logger = get_logger("creator_os.connectors.mcp")


class MCPConnectorAdapter(BaseConnectorAdapter):
    """
    Adapter for connecting to external Model Context Protocol (MCP) servers
    via either Local Stdio process or Remote Streamable HTTP / SSE transport.
    """

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        super().__init__(config, credentials)
        self.transport_type = self.config.get("transport", "stdio").lower()
        self.endpoint_url = self.config.get("url")
        self.command = self.config.get("command")
        self.args = self.config.get("args", [])
        self.env = self.config.get("env", {})

    def _get_server_params(self) -> StdioServerParameters:
        merged_env = os.environ.copy()
        for k, v in self.env.items():
            merged_env[k] = str(v)
        
        # Inject any credentials as env vars if specified
        for k, v in self.credentials.items():
            merged_env[k] = str(v)

        return StdioServerParameters(
            command=self.command,
            args=self.args,
            env=merged_env,
        )

    def _pinned_http_client_factory(self):
        """Build the MCP SDK's HTTP client with DNS pinned to the checked endpoint IP."""
        import httpx2
        from httpcore2._backends.auto import AutoBackend
        allow_local = bool(self.config.get("allow_local_dev", False))
        _, address = NetworkGuard.validate_url(self.endpoint_url, allow_local_dev=allow_local)
        from urllib.parse import urlparse
        hostname = (urlparse(self.endpoint_url).hostname or "").lower().rstrip(".")

        class PinnedBackend(AutoBackend):
            async def connect_tcp(inner_self, host, port, timeout=None, local_address=None, socket_options=None):
                if host.lower().rstrip(".") != hostname:
                    raise ValueError(f"MCP secondary host '{host}' is blocked by connector network policy.")
                return await super(PinnedBackend, inner_self).connect_tcp(address, port, timeout, local_address, socket_options)

        def factory(headers=None, timeout=None, auth=None):
            transport = httpx2.AsyncHTTPTransport(trust_env=False, retries=0)
            transport._pool._network_backend = PinnedBackend()
            options = {"transport": transport, "trust_env": False, "follow_redirects": False}
            if headers is not None:
                options["headers"] = headers
            if timeout is not None:
                options["timeout"] = timeout
            if auth is not None:
                options["auth"] = auth
            return httpx2.AsyncClient(**options)

        return factory

    async def test_connection(self) -> ConnectionTestResult:
        t0 = time.time()
        try:
            tools = await self.discover_capabilities()
            latency = int((time.time() - t0) * 1000)
            return ConnectionTestResult(
                success=True,
                message=f"MCP protocol handshake successful. Discovered {len(tools)} tools.",
                discovered_tool_count=len(tools),
                latency_ms=latency,
            )
        except Exception as e:
            latency = int((time.time() - t0) * 1000)
            logger.warning(f"MCP test connection failed: {e}")
            return ConnectionTestResult(
                success=False,
                message="MCP connection failed",
                error_details=str(e),
                latency_ms=latency,
            )

    async def discover_capabilities(self) -> List[DiscoveredTool]:
        if self.transport_type == "stdio":
            if not self.command:
                raise ValueError("MCP Stdio transport requires 'command' configuration.")
            
            params = self._get_server_params()
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    mcp_tools_res = await session.list_tools()
                    
                    discovered: List[DiscoveredTool] = []
                    for t in mcp_tools_res.tools:
                        risk = RiskEngine.classify_tool(t.name, t.description or "")
                        # Handle input schema
                        schema = getattr(t, "inputSchema", {}) or {}
                        if hasattr(schema, "model_dump"):
                            schema = schema.model_dump()
                        elif not isinstance(schema, dict):
                            schema = {}

                        discovered.append(
                            DiscoveredTool(
                                name=t.name,
                                description=t.description or f"MCP tool: {t.name}",
                                risk_level=risk.value,
                                input_schema=schema,
                                timeout_seconds=30,
                            )
                        )
                    return discovered

        elif self.transport_type in {"sse", "http", "streamable_http"}:
            if not self.endpoint_url:
                raise ValueError("MCP HTTP transport requires 'url' configuration.")
            NetworkGuard.validate_url(self.endpoint_url, allow_local_dev=bool(self.config.get("allow_local_dev", False)))
            
            from mcp.client.sse import sse_client
            headers = {}
            if "token" in self.credentials:
                headers["Authorization"] = f"Bearer {self.credentials['token']}"
            elif "api_key" in self.credentials:
                headers["X-API-Key"] = str(self.credentials["api_key"])

            async with sse_client(self.endpoint_url, headers=headers, httpx_client_factory=self._pinned_http_client_factory()) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    mcp_tools_res = await session.list_tools()
                    
                    discovered: List[DiscoveredTool] = []
                    for t in mcp_tools_res.tools:
                        risk = RiskEngine.classify_tool(t.name, t.description or "")
                        schema = getattr(t, "inputSchema", {}) or {}
                        if hasattr(schema, "model_dump"):
                            schema = schema.model_dump()
                        elif not isinstance(schema, dict):
                            schema = {}

                        discovered.append(
                            DiscoveredTool(
                                name=t.name,
                                description=t.description or f"MCP tool: {t.name}",
                                risk_level=risk.value,
                                input_schema=schema,
                                timeout_seconds=30,
                            )
                        )
                    return discovered
        else:
            raise ValueError(f"Unsupported MCP transport '{self.transport_type}'. Use 'stdio' or 'sse'.")

    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        t0 = time.time()
        try:
            if self.transport_type == "stdio":
                params = self._get_server_params()
                async with stdio_client(params) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        call_res = await session.call_tool(tool_name, arguments=parameters)
                        duration = int((time.time() - t0) * 1000)
                        
                        # Format response content
                        content_list = []
                        for c in getattr(call_res, "content", []):
                            if hasattr(c, "text"):
                                content_list.append(c.text)
                            else:
                                content_list.append(str(c))
                        
                        text_output = "\n".join(content_list)
                        is_err = getattr(call_res, "isError", False)
                        return ExecutionResult(
                            success=not is_err,
                            result_data=text_output,
                            duration_ms=duration,
                            error_message=text_output if is_err else None,
                            raw_response={"content": content_list, "isError": is_err},
                        )

            elif self.transport_type in {"sse", "http", "streamable_http"}:
                if not self.endpoint_url:
                    raise ValueError("MCP HTTP transport requires 'url' configuration.")
                NetworkGuard.validate_url(self.endpoint_url, allow_local_dev=bool(self.config.get("allow_local_dev", False)))
                from mcp.client.sse import sse_client
                headers = {}
                if "token" in self.credentials:
                    headers["Authorization"] = f"Bearer {self.credentials['token']}"
                elif "api_key" in self.credentials:
                    headers["X-API-Key"] = str(self.credentials["api_key"])

                async with sse_client(self.endpoint_url, headers=headers, httpx_client_factory=self._pinned_http_client_factory()) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        call_res = await session.call_tool(tool_name, arguments=parameters)
                        duration = int((time.time() - t0) * 1000)
                        
                        content_list = []
                        for c in getattr(call_res, "content", []):
                            if hasattr(c, "text"):
                                content_list.append(c.text)
                            else:
                                content_list.append(str(c))
                        
                        text_output = "\n".join(content_list)
                        is_err = getattr(call_res, "isError", False)
                        return ExecutionResult(
                            success=not is_err,
                            result_data=text_output,
                            duration_ms=duration,
                            error_message=text_output if is_err else None,
                            raw_response={"content": content_list, "isError": is_err},
                        )
            else:
                raise ValueError(f"Unknown transport: {self.transport_type}")

        except Exception as e:
            duration = int((time.time() - t0) * 1000)
            logger.error(f"MCP tool '{tool_name}' execution error: {e}")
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
                message="MCP server responsive and healthy.",
                tool_count=res.discovered_tool_count,
            )
        return HealthCheckResult(
            status="ERROR",
            latency_ms=res.latency_ms,
            message="Health check failed",
            last_error=res.error_details,
        )
