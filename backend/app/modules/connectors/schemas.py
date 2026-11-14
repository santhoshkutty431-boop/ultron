from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ConnectorCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    display_name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    connector_type: str = Field(..., description="MCP, REST_OPENAPI, CUSTOM_HTTP, WEBHOOK, LOCAL_CLI, CUSTOM_SDK")
    provider: str = Field(default="Custom")
    auth_type: str = Field(default="NONE", description="NONE, API_KEY, BEARER_TOKEN, BASIC, CUSTOM_HEADER, OAUTH2")
    config: Dict[str, Any] = Field(default_factory=dict)
    credentials: Optional[Dict[str, Any]] = Field(default_factory=dict)
    auto_discover: bool = Field(default=True)


class ConnectorUpdate(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None
    credentials: Optional[Dict[str, Any]] = None


class ConnectorCapabilityResponse(BaseModel):
    id: str
    tool_id: str
    name: str
    description: str
    risk_level: str
    input_schema: Dict[str, Any]
    output_schema: Optional[Dict[str, Any]] = None
    is_enabled: bool
    timeout_seconds: int
    rate_limit_per_minute: int
    requires_approval: bool = False


class ConnectorResponse(BaseModel):
    id: str
    name: str
    display_name: str
    description: Optional[str] = None
    connector_type: str
    provider: str
    status: str
    auth_type: str
    is_enabled: bool
    config: Dict[str, Any]
    tool_count: int = 0
    enabled_tool_count: int = 0
    last_connected_at: Optional[datetime] = None
    last_health_check_at: Optional[datetime] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConnectorDetailResponse(ConnectorResponse):
    capabilities: List[ConnectorCapabilityResponse] = []


class ConnectionTestResponse(BaseModel):
    success: bool
    message: str
    discovered_tool_count: int = 0
    latency_ms: int = 0
    error_details: Optional[str] = None


class ToolExecutionRequest(BaseModel):
    parameters: Dict[str, Any] = Field(default_factory=dict)
    approval_id: Optional[str] = None


class ToolExecutionResponse(BaseModel):
    success: bool
    result: Any = None
    duration_ms: int = 0
    error_message: Optional[str] = None
    status: str = "SUCCESS"


class ExecutionHistoryItem(BaseModel):
    id: str
    connector_id: str
    tool_id: str
    initiated_by: str
    input_summary: Dict[str, Any]
    permission_decision: str
    status: str
    duration_ms: int
    response_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
