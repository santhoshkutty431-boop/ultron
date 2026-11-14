"""
ULTRON Stage 7.2: MCP Gateway
Manages Model Context Protocol (MCP) server connections, client lifecycle,
tool discovery, schema validation, and mandatory Guardian & ConnectorExecutionGateway enforcement.
"""

import time
import json
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.connectors.gateway import ConnectorExecutionGateway
from backend.app.modules.connectors.models import Connector, ConnectorCapability, ConnectorExecution
from backend.app.modules.connectors.adapters.base import ExecutionResult, ConnectionTestResult
from backend.app.modules.agent_runtime.control.guardian import (
    GuardianService,
    global_guardian_service,
)
from backend.app.modules.agent_runtime.schemas import GuardianDecision


class MCPGateway:
    """
    Dedicated gateway for discovering, managing, and invoking MCP tools.
    Strict Invariant: All execution must flow through ConnectorExecutionGateway and Guardian.
    Never bypasses policy checks or creates competing tool registries.
    """

    def __init__(self, guardian: Optional[GuardianService] = None):
        self.guardian = guardian or global_guardian_service
        self._mcp_audit: List[Dict[str, Any]] = []

    def list_mcp_servers(self, db: Session) -> List[Dict[str, Any]]:
        """Lists all registered MCP connectors and their connection state."""
        connectors = db.query(Connector).filter(Connector.connector_type == "MCP").all()
        return [
            {
                "id": str(c.id),
                "name": c.name,
                "transport": (c.config_json or {}).get("transport", "stdio"),
                "is_enabled": c.is_enabled,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in connectors
        ]

    def list_mcp_tools(self, db: Session, connector_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Discovers all tools exposed by MCP connectors."""
        q = db.query(ConnectorCapability, Connector).join(
            Connector, ConnectorCapability.connector_id == Connector.id
        ).filter(Connector.connector_type == "MCP")

        if connector_id:
            q = q.filter(Connector.id == connector_id)

        rows = q.all()
        tools = []
        for cap, conn in rows:
            tools.append({
                "tool_id": cap.tool_id,
                "native_name": cap.name,
                "connector_id": str(conn.id),
                "connector_name": conn.name,
                "description": cap.description,
                "input_schema": cap.input_schema_json or {},
                "risk_level": cap.risk_level,
                "is_enabled": cap.is_enabled and conn.is_enabled,
            })
        return tools

    def validate_tool_schema(
        self,
        tool_id: str,
        parameters: Dict[str, Any],
        db: Session,
    ) -> Tuple[bool, str]:
        """
        Validates execution parameters against the registered JSON schema of the MCP tool.
        """
        cap = db.query(ConnectorCapability).filter(ConnectorCapability.tool_id == tool_id).first()
        if not cap:
            return False, f"Tool '{tool_id}' not found in registry."

        schema = cap.input_schema_json or {}
        required_fields = schema.get("required", [])

        # Check for missing required parameters
        for f in required_fields:
            if f not in parameters:
                return False, f"SCHEMA_VALIDATION_ERROR: Missing required parameter '{f}' for tool '{tool_id}'."

        return True, "Schema validation successful."

    async def invoke_mcp_tool(
        self,
        tool_id: str,
        parameters: Dict[str, Any],
        initiated_by: str = "supervisor",
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> ExecutionResult:
        """
        Executes an MCP tool through the mandatory ConnectorExecutionGateway and Guardian.
        Enforces:
        - Emergency stop check.
        - Guardian semantic validation.
        - Schema validation.
        - Audit trail.
        """
        t0 = time.time()

        if not db:
            return ExecutionResult(
                success=False,
                error_message="MCPGateway requires an active database session.",
                duration_ms=0,
            )

        # 1. Global Emergency Stop check
        if self.guardian.is_emergency_stopped():
            return ExecutionResult(
                success=False,
                error_message="GLOBAL_EMERGENCY_STOP_ACTIVE: Execution halted by system-wide emergency stop.",
                duration_ms=0,
            )

        # 2. Schema Validation
        is_valid, schema_err = self.validate_tool_schema(tool_id, parameters, db)
        if not is_valid:
            return ExecutionResult(
                success=False,
                error_message=schema_err,
                duration_ms=int((time.time() - t0) * 1000),
            )

        # 3. Mandatory Execution via ConnectorExecutionGateway
        result = await ConnectorExecutionGateway.execute_tool(
            tool_id=tool_id,
            parameters=parameters,
            initiated_by=initiated_by,
            is_owner_authorized=is_owner_authorized,
            db=db,
        )

        # 4. Record Audit Entry
        duration = int((time.time() - t0) * 1000)
        self._mcp_audit.append({
            "tool_id": tool_id,
            "initiated_by": initiated_by,
            "success": result.success,
            "duration_ms": duration,
            "is_owner_authorized": is_owner_authorized,
            "timestamp": time.time(),
        })

        return result

    def get_audit_trail(self) -> List[Dict[str, Any]]:
        """Returns MCP invocation audit trail."""
        return list(self._mcp_audit)


global_mcp_gateway = MCPGateway()
