import time
import json
import hashlib
import datetime
from typing import Any, Dict, Optional, Tuple
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import ExecutionResult
from backend.app.modules.connectors.adapters.custom_http_adapter import CustomHTTPConnectorAdapter
from backend.app.modules.connectors.adapters.local_tool_adapter import LocalToolConnectorAdapter
from backend.app.modules.connectors.adapters.mcp_adapter import MCPConnectorAdapter
from backend.app.modules.connectors.adapters.rest_openapi_adapter import OpenAPIConnectorAdapter
from backend.app.modules.connectors.adapters.webhook_adapter import WebhookConnectorAdapter
from backend.app.modules.connectors.models import (
    Connector,
    ConnectorCapability,
    ConnectorCredential,
    ConnectorExecution,
    ConnectorActionApproval,
    ConnectorPermission,
)
from backend.app.modules.connectors.security.encryption import (
    decrypt_credential,
    redact_sensitive_data,
)
from backend.app.modules.connectors.security.risk_engine import RiskEngine, ToolPermissionDecision

logger = get_logger("creator_os.connectors.gateway")


class ConnectorExecutionGateway:
    """
    Unified execution gateway for all connected tools.
    Enforces risk checks, permissions, human approval gates, input redaction,
    and audit logging.
    """

    @classmethod
    def _create_adapter(cls, connector: Connector, credentials_dict: Dict[str, Any]):
        ctype = connector.connector_type.upper()
        config = connector.config_json or {}

        if ctype == "MCP":
            return MCPConnectorAdapter(config, credentials_dict)
        elif ctype == "REST_OPENAPI":
            return OpenAPIConnectorAdapter(config, credentials_dict)
        elif ctype == "CUSTOM_HTTP":
            return CustomHTTPConnectorAdapter(config, credentials_dict)
        elif ctype == "WEBHOOK":
            return WebhookConnectorAdapter(config, credentials_dict)
        elif ctype == "LOCAL_CLI":
            return LocalToolConnectorAdapter(config, credentials_dict)
        else:
            raise ValueError(f"Unsupported connector type '{connector.connector_type}'.")

    @classmethod
    async def execute_tool(
        cls,
        tool_id: str,
        parameters: Dict[str, Any],
        initiated_by: str = "creator_brain",
        is_owner_authorized: bool = False,
        owner_id: Optional[str] = None,
        approval_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> ExecutionResult:
        t0 = time.time()
        redacted_input = redact_sensitive_data(parameters)

        if not db:
            raise ValueError("Database session required for connector execution gateway.")

        # 1. Lookup capability and connector
        cap = db.query(ConnectorCapability).filter(ConnectorCapability.tool_id == tool_id).first()
        if not cap:
            return ExecutionResult(
                success=False,
                error_message=f"Tool '{tool_id}' not found in registry.",
                duration_ms=0,
            )

        connector = db.query(Connector).filter(Connector.id == cap.connector_id).first()
        if not connector or not connector.is_enabled:
            return ExecutionResult(
                success=False,
                error_message=f"Connector '{connector.name if connector else 'unknown'}' is disabled or not found.",
                duration_ms=0,
            )

        # Only a persisted, owner-bound, exact-input, unexpired, single-use approval
        # can authorize a sensitive action. A caller-supplied boolean is never proof.
        owner_approved = False
        perm = db.query(ConnectorPermission).filter(
            ConnectorPermission.connector_id == connector.id,
            ConnectorPermission.capability_id == cap.id,
        ).first()
        sensitive = (cap.risk_level or "").upper() != "READ" or bool(perm and perm.requires_approval) or bool(approval_id)
        if sensitive and approval_id and owner_id:
            digest = hashlib.sha256(json.dumps(parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()).hexdigest()
            now = datetime.datetime.now(datetime.timezone.utc)
            approval = db.query(ConnectorActionApproval).filter(
                ConnectorActionApproval.id == approval_id,
                ConnectorActionApproval.connector_id == connector.id,
                ConnectorActionApproval.capability_id == cap.id,
                ConnectorActionApproval.tool_id == tool_id,
                ConnectorActionApproval.parameters_sha256 == digest,
                ConnectorActionApproval.requested_by == owner_id,
                ConnectorActionApproval.status == "APPROVED",
                ConnectorActionApproval.used_at.is_(None),
            ).with_for_update().first()
            if approval:
                expires = approval.expires_at
                if expires.tzinfo is None:
                    expires = expires.replace(tzinfo=datetime.timezone.utc)
                if expires > now:
                    consumed = db.query(ConnectorActionApproval).filter(
                        ConnectorActionApproval.id == approval.id,
                        ConnectorActionApproval.status == "APPROVED",
                        ConnectorActionApproval.used_at.is_(None),
                    ).update({ConnectorActionApproval.status: "USED", ConnectorActionApproval.used_at: now}, synchronize_session=False)
                    db.commit()
                    owner_approved = consumed == 1

        # 1.5. Guardian Real Tool-Action Semantic Check & Emergency Stop Enforcement
        try:
            from backend.app.modules.agent_runtime.control.guardian import global_guardian_service
            if global_guardian_service.is_emergency_stopped():
                return ExecutionResult(
                    success=False,
                    error_message="GLOBAL_EMERGENCY_STOP_ACTIVE: Execution halted by system-wide emergency stop.",
                    duration_ms=0,
                )
            guardian_eval = global_guardian_service.evaluate_tool_execution(
                tool_id=tool_id,
                connector_id=str(cap.connector_id) if cap else None,
                parameters=parameters,
                declared_risk=cap.risk_level if cap else None,
                agent_id=initiated_by,
                is_owner_authorized=owner_approved,
                via_gateway=True,
            )
            g_dec = guardian_eval.decision if hasattr(guardian_eval, "decision") else guardian_eval
            if str(g_dec) in ["DENY", "BLOCKED"]:
                err = guardian_eval.reasons[0] if hasattr(guardian_eval, "reasons") and guardian_eval.reasons else "Blocked by Guardian policy."
                return ExecutionResult(
                    success=False,
                    error_message=f"GUARDIAN_DENIED: {err}",
                    duration_ms=0,
                )
            elif str(g_dec) in ["REQUIRE_APPROVAL", "REQUIRES_APPROVAL"] and not owner_approved:
                err = guardian_eval.reasons[0] if hasattr(guardian_eval, "reasons") and guardian_eval.reasons else "Section 20 human approval required."
                return ExecutionResult(
                    success=False,
                    error_message=f"APPROVAL_REQUIRED: {err}",
                    duration_ms=0,
                    raw_response={"status": "APPROVAL_REQUIRED", "tool_id": tool_id, "reason": err},
                )
        except Exception as e:
            logger.error(f"Guardian evaluation failed closed: {e}")
            db.rollback()
            return ExecutionResult(success=False, error_message="GUARDIAN_UNAVAILABLE: execution blocked because policy could not be verified.", duration_ms=int((time.time() - t0) * 1000))

        # 2. Check permission policy and risk
        requires_approval = perm.requires_approval if perm else False
        is_tool_allowed = (perm.is_allowed if perm else True) and cap.is_enabled

        decision, reason = RiskEngine.evaluate_execution(
            risk_level=cap.risk_level,
            is_tool_enabled=is_tool_allowed,
            requires_approval=requires_approval,
            is_owner_authorized=owner_approved,
        )

        if decision == ToolPermissionDecision.APPROVAL_REQUIRED:
            duration = int((time.time() - t0) * 1000)
            execution_rec = ConnectorExecution(
                connector_id=connector.id,
                capability_id=cap.id,
                tool_id=tool_id,
                initiated_by=initiated_by,
                input_summary_json=redacted_input,
                permission_decision=decision.value,
                status="BLOCKED",
                duration_ms=duration,
                error_message=reason,
            )
            db.add(execution_rec)
            db.commit()

            return ExecutionResult(
                success=False,
                error_message=f"APPROVAL_REQUIRED: {reason}",
                duration_ms=duration,
                raw_response={"status": "APPROVAL_REQUIRED", "reason": reason, "tool_id": tool_id},
            )

        if decision == ToolPermissionDecision.DENIED:
            duration = int((time.time() - t0) * 1000)
            execution_rec = ConnectorExecution(
                connector_id=connector.id,
                capability_id=cap.id,
                tool_id=tool_id,
                initiated_by=initiated_by,
                input_summary_json=redacted_input,
                permission_decision=decision.value,
                status="BLOCKED",
                duration_ms=duration,
                error_message=reason,
            )
            db.add(execution_rec)
            db.commit()

            return ExecutionResult(
                success=False,
                error_message=f"PERMISSION_DENIED: {reason}",
                duration_ms=duration,
            )

        # 3. Decrypt credentials
        credentials_dict = {}
        cred = db.query(ConnectorCredential).filter(ConnectorCredential.connector_id == connector.id).first()
        if cred and cred.encrypted_data:
            try:
                credentials_dict = decrypt_credential(cred.encrypted_data)
            except Exception as e:
                logger.error(f"Failed to decrypt credentials for connector '{connector.name}': {e}")
                return ExecutionResult(
                    success=False,
                    error_message=f"Credential decryption error: {e}",
                    duration_ms=int((time.time() - t0) * 1000),
                )

        # 4. Instantiate adapter and execute
        try:
            adapter = cls._create_adapter(connector, credentials_dict)
            native_tool_name = cap.name  # without connector namespace
            result = await adapter.execute(native_tool_name, parameters)
            duration = int((time.time() - t0) * 1000)

            redacted_output = redact_sensitive_data(result.result_data)
            execution_rec = ConnectorExecution(
                connector_id=connector.id,
                capability_id=cap.id,
                tool_id=tool_id,
                initiated_by=initiated_by,
                input_summary_json=redacted_input,
                permission_decision=decision.value,
                status="SUCCESS" if result.success else "FAILED",
                duration_ms=duration,
                response_summary_json=redacted_output if isinstance(redacted_output, (dict, list)) else {"output": str(redacted_output)[:1000]},
                error_message=result.error_message,
            )
            db.add(execution_rec)
            db.commit()

            return result

        except Exception as e:
            duration = int((time.time() - t0) * 1000)
            execution_rec = ConnectorExecution(
                connector_id=connector.id,
                capability_id=cap.id,
                tool_id=tool_id,
                initiated_by=initiated_by,
                input_summary_json=redacted_input,
                permission_decision=decision.value,
                status="FAILED",
                duration_ms=duration,
                error_message=str(e),
            )
            db.add(execution_rec)
            db.commit()

            logger.error(f"Gateway execution failure for '{tool_id}': {e}")
            return ExecutionResult(
                success=False,
                error_message=str(e),
                duration_ms=duration,
            )
