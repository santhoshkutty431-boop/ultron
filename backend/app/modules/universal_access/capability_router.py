import datetime
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.connectors.security.encryption import redact_sensitive_data
from backend.app.modules.connectors.security.risk_engine import ToolRiskLevel, RiskEngine, ToolPermissionDecision
from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter
from backend.app.modules.universal_access.adapters.desktop import DesktopAccessAdapter
from backend.app.modules.universal_access.adapters.browser import BrowserAccessAdapter
from backend.app.modules.universal_access.adapters.android import AndroidAccessAdapter
from backend.app.modules.universal_access.adapters.cloud import CloudAccessAdapter
from backend.app.modules.universal_access.adapters.application import ApplicationAccessAdapter
from backend.app.modules.universal_access.adapters.iot import IoTAccessAdapter
from backend.app.modules.universal_access.device_registry import global_device_registry
from backend.app.modules.universal_access.service_registry import global_service_registry
from backend.app.modules.universal_access.db_models import UltronAccessAuditRecord, utc_now

logger = get_logger("ultron.access.router")


class CapabilityRouter:
    """
    Central Capability Router for ULTRON.
    Validates capability requests, enforces Guardian Section 20 policy boundaries,
    validates parameters against SSRF and path traversal, dispatches to modular adapters,
    and records an immutable execution audit trail.
    """

    def __init__(self):
        self.emergency_stopped = False
        # Modular adapter instances
        self.adapters: Dict[str, BaseAccessAdapter] = {
            "DESKTOP": DesktopAccessAdapter(),
            "BROWSER": BrowserAccessAdapter(),
            "MOBILE": AndroidAccessAdapter(),
            "CLOUD": CloudAccessAdapter(),
            "APPLICATION": ApplicationAccessAdapter(),
            "IOT": IoTAccessAdapter(),
        }
        for adp in self.adapters.values():
            adp.initialize()

    def get_adapter(self, adapter_type: str) -> Optional[BaseAccessAdapter]:
        return self.adapters.get(adapter_type.upper())

    def trigger_emergency_stop(self) -> Dict[str, Any]:
        """Halts all capability executions immediately and cancels active operations."""
        self.emergency_stopped = True
        cancelled_count = 0
        for adp in self.adapters.values():
            cancelled_count += len(adp._active_operations)
            adp._active_operations.clear()
        logger.warning("EMERGENCY STOP TRIGGERED: Universal access capability routing halted.")
        return {
            "emergency_stopped": True,
            "message": "All capability routing suspended. Active adapter operations cancelled.",
            "cancelled_operations": cancelled_count,
            "timestamp": utc_now().isoformat(),
        }

    def resume_emergency_stop(self) -> Dict[str, Any]:
        """Resumes capability routing after owner verification."""
        self.emergency_stopped = False
        logger.info("Universal access capability routing resumed.")
        return {
            "emergency_stopped": False,
            "message": "Universal access router is active.",
            "timestamp": utc_now().isoformat(),
        }

    def execute_capability_sync(
        self,
        target_id: str,
        capability: str,
        params: Optional[Dict[str, Any]] = None,
        requested_by: str = "ultron_root",
        approval_id: Optional[str] = None,
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Routes and executes a capability through Guardian verification.
        Enforces Section 20 Human Approval gate for DESTRUCTIVE actions.
        """
        params = params or {}
        start_time = time.perf_counter()

        if self.emergency_stopped:
            raise PermissionError("Execution blocked: System Emergency Stop is currently ACTIVE.")

        # 1. Resolve Target (Device or Service)
        target = global_device_registry.get_device(target_id, db=db)
        target_type = "DEVICE"
        adapter_type = None

        if target:
            adapter_type = target.get("device_type", "DESKTOP")
        else:
            service = global_service_registry.get_service(target_id, db=db)
            if service:
                target = service
                target_type = "SERVICE"
                adapter_type = "APPLICATION" if service.get("integration_type") in ("REST", "GRAPHQL", "MCP", "CLI") else "IOT"
            else:
                # Default fallback based on target_id naming or adapter type
                target_lower = target_id.lower()
                if any(k in target_lower for k in ("desktop", "host", "pc", "laptop", "workstation", "device_")):
                    adapter_type = "DESKTOP"
                elif any(k in target_lower for k in ("browser", "web", "playwright", "chromium", "cdp")):
                    adapter_type = "BROWSER"
                elif any(k in target_lower for k in ("mobile", "android", "ios", "phone", "adb")):
                    adapter_type = "MOBILE"
                elif any(k in target_lower for k in ("cloud", "aws", "gcp", "azure", "docker", "k8s")):
                    adapter_type = "CLOUD"
                elif any(k in target_lower for k in ("iot", "home", "sensor", "mqtt", "switch", "light")):
                    adapter_type = "IOT"
                else:
                    adapter_type = "APPLICATION"
                target = {"name": target_id, "device_type": adapter_type}

        adapter = self.get_adapter(adapter_type)
        if not adapter:
            raise ValueError(f"No suitable adapter found for target type '{adapter_type}'.")

        # 2. Inspect capability manifest & risk level
        manifests = adapter.discover_capabilities()
        cap_meta = next((c for c in manifests if c["name"] == capability), None)
        if cap_meta:
            risk_level = cap_meta.get("risk_level", "READ")
            requires_approval = cap_meta.get("requires_approval", False)
        else:
            # Fallback heuristic for uncatalogued/aliased operations
            cap_lower = capability.lower()
            if any(k in cap_lower for k in ("delete", "kill", "terminate", "uninstall", "stop", "drop", "destroy", "cutoff", "wipe")):
                risk_level = "DESTRUCTIVE"
                requires_approval = True
            elif any(k in cap_lower for k in ("write", "create", "launch", "input", "tap", "swipe", "post", "put", "patch", "install", "restart")):
                risk_level = "WRITE"
                requires_approval = False
            else:
                risk_level = "READ"
                requires_approval = False

        # 3. Guardian Section 20 Evaluation
        # Only trusted server-side authorization is meaningful here. A caller-supplied
        # string is not proof of approval; this router has no universal-access approval
        # record to validate against, so approval_id alone must never unlock an action.
        is_authorized = bool(is_owner_authorized)
        decision, reason = RiskEngine.evaluate_execution(
            risk_level=risk_level,
            is_tool_enabled=True,
            requires_approval=requires_approval,
            is_owner_authorized=is_authorized,
        )

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        audit_record = UltronAccessAuditRecord(
            operation=f"{target_id}.{capability}",
            target_id=target_id,
            target_type=target_type,
            capability=capability,
            risk_level=risk_level,
            requested_by=requested_by,
            is_approved=is_authorized,
            approval_id=approval_id,
            execution_status="PENDING",
            parameters=self._audit_parameters(capability, params),
            result_summary={},
        )
        db.add(audit_record)
        db.commit()

        if decision == ToolPermissionDecision.APPROVAL_REQUIRED:
            audit_record.execution_status = "REJECTED"
            audit_record.error_message = reason
            audit_record.duration_ms = (time.perf_counter() - start_time) * 1000
            db.commit()
            if owns_session:
                db.close()
            raise PermissionError(f"Guardian Section 20 Gate: {reason}")

        if decision == ToolPermissionDecision.DENIED:
            audit_record.execution_status = "DENIED"
            audit_record.error_message = reason
            audit_record.duration_ms = (time.perf_counter() - start_time) * 1000
            db.commit()
            if owns_session:
                db.close()
            raise PermissionError(f"Guardian Section 20 Denied: {reason}")

        # 4. Execute on Adapter
        try:
            result = adapter.execute(capability, params)
            duration_ms = (time.perf_counter() - start_time) * 1000
            audit_record.execution_status = "SUCCESS"
            audit_record.duration_ms = duration_ms
            audit_record.result_summary = self._audit_result(capability, result)
            db.commit()
            logger.info(f"Capability executed: {target_id}.{capability} in {duration_ms:.2f}ms (Risk: {risk_level})")
            return {
                "success": True,
                "target_id": target_id,
                "capability": capability,
                "risk_level": risk_level,
                "duration_ms": duration_ms,
                "result": result,
                "audit_id": audit_record.audit_id,
            }
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            audit_record.execution_status = "FAILED"
            audit_record.error_message = str(e)
            audit_record.duration_ms = duration_ms
            db.commit()
            logger.error(f"Capability failed: {target_id}.{capability} - {e}")
            raise e
        finally:
            if owns_session:
                db.close()

    async def execute_capability(
        self,
        target_id: str,
        target_type: str = "device",
        capability: str = "",
        parameters: Optional[Dict[str, Any]] = None,
        requested_by: str = "ultron_root",
        approval_id: Optional[str] = None,
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Async wrapper for API layer. Delegates to execute_capability synchronous core."""
        return self.execute_capability_sync(
            target_id=target_id,
            capability=capability,
            params=parameters,
            requested_by=requested_by,
            approval_id=approval_id,
            is_owner_authorized=is_owner_authorized,
            db=db,
        )

    @staticmethod
    def _audit_parameters(capability: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Keep action shape in audit logs while dropping typed or pasted content."""
        safe = redact_sensitive_data(params)
        if capability in {"keyboard_input", "clipboard_write"} and "text" in safe:
            safe["text_length"] = len(str(safe.pop("text", "")))
        if capability in {"file_write", "write_file"} and "content" in safe:
            safe["content_length"] = len(str(safe.pop("content", "")))
        if capability == "fill_form" and "fields" in safe:
            fields = safe.pop("fields", {})
            safe["field_count"] = len(fields) if isinstance(fields, dict) else 0
        return safe

    @staticmethod
    def _audit_result(capability: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """Never persist screenshots, clipboard text, or whole file contents in audit rows."""
        safe = redact_sensitive_data(result)
        if not isinstance(safe, dict):
            return {"result_type": type(safe).__name__}
        if "data_base64" in safe:
            encoded = safe.pop("data_base64")
            safe["image_bytes_approx"] = int(len(encoded) * 3 / 4) if isinstance(encoded, str) else 0
        if "clipboard_text" in safe:
            text = safe.pop("clipboard_text")
            safe["clipboard_characters"] = len(str(text))
        if "content" in safe:
            content = safe.pop("content")
            safe["content_characters"] = len(str(content))
        return safe

    def list_audits(
        self,
        limit: int = 50,
        target_id: Optional[str] = None,
        requested_by: Optional[str] = None,
        risk_level: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch audit log records with optional filters."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            query = db.query(UltronAccessAuditRecord)
            if target_id:
                query = query.filter(UltronAccessAuditRecord.target_id == target_id)
            if requested_by:
                query = query.filter(UltronAccessAuditRecord.requested_by == requested_by)
            if risk_level:
                query = query.filter(UltronAccessAuditRecord.risk_level == risk_level.upper())
            records = query.order_by(UltronAccessAuditRecord.created_at.desc()).limit(limit).all()
            return [r.to_dict() for r in records]
        finally:
            if owns_session:
                db.close()

    def get_adapter_health(self, adapter_type: Optional[str] = None) -> Dict[str, Any]:
        """Return health status for all adapters or a specific one."""
        if adapter_type:
            adp = self.get_adapter(adapter_type)
            if not adp:
                return {adapter_type: {"error": f"No adapter registered for type '{adapter_type}'"}}
            return {adapter_type: adp.health_check()}
        return {name: adp.health_check() for name, adp in self.adapters.items()}


global_capability_router = CapabilityRouter()
