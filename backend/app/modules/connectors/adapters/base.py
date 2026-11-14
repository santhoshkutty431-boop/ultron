from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DiscoveredTool(BaseModel):
    name: str
    description: str
    risk_level: str = "READ"  # READ, WRITE, DESTRUCTIVE, EXTERNAL_ACTION
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    output_schema: Optional[Dict[str, Any]] = None
    timeout_seconds: int = 30
    rate_limit_per_minute: int = 60


class ConnectionTestResult(BaseModel):
    success: bool
    message: str
    discovered_tool_count: int = 0
    latency_ms: int = 0
    error_details: Optional[str] = None


class ExecutionResult(BaseModel):
    success: bool
    result_data: Any = None
    duration_ms: int = 0
    error_message: Optional[str] = None
    raw_response: Optional[Any] = None


class HealthCheckResult(BaseModel):
    status: str  # CONNECTED, DEGRADED, ERROR, DISCONNECTED
    latency_ms: int = 0
    message: str
    tool_count: int = 0
    last_error: Optional[str] = None


class BaseConnectorAdapter(ABC):
    """
    Standard extension interface for all Universal Connectors Hub adapters.
    Ensures modularity, uniform error handling, and clean capability discovery.
    """

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.credentials = credentials or {}

    @abstractmethod
    async def test_connection(self) -> ConnectionTestResult:
        """Verifies endpoint reachability, credentials, and basic protocol handshake."""
        pass

    @abstractmethod
    async def discover_capabilities(self) -> List[DiscoveredTool]:
        """Discovers available operations/tools, inputs, schemas, and descriptions."""
        pass

    @abstractmethod
    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        """Executes a named tool with validated parameters."""
        pass

    @abstractmethod
    async def health_check(self) -> HealthCheckResult:
        """Pings connection and returns live status."""
        pass

    async def disconnect(self) -> None:
        """Cleans up sockets, child processes, or active sessions."""
        pass
