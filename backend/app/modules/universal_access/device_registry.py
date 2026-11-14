import datetime
import platform
import shutil
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.universal_access.db_models import UltronDeviceRecord, utc_now

logger = get_logger("ultron.access.registry.device")


class DeviceRecordResult(str):
    """
    Dual string/dict result allowing seamless backward-compatibility
    for callers expecting a device_id string or a dictionary.
    """
    def __new__(cls, device_id: str, data: Dict[str, Any]):
        obj = super().__new__(cls, device_id)
        obj._data = data
        return obj

    def __getitem__(self, item):
        if isinstance(item, str):
            return self._data[item]
        return super().__getitem__(item)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return self._data

    def __contains__(self, key: Any) -> bool:
        return key in self._data or super().__contains__(key)


class DeviceRegistry:
    """
    Central registry for physical and virtual devices managed or accessible by ULTRON.
    Tracks device identity, platform, connectivity lifecycle, capabilities, and health status.
    """

    def __init__(self):
        self._memory_cache: Dict[str, Dict[str, Any]] = {}

    def register_device(
        self,
        device_data: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
        **kwargs,
    ) -> DeviceRecordResult:
        """
        Registers a new device or updates an existing one if device_id matches.
        Accepts dictionary or keyword arguments.
        """
        merged_data: Dict[str, Any] = {}
        if isinstance(device_data, dict):
            merged_data.update(device_data)
        merged_data.update(kwargs)

        if "db" in merged_data and db is None:
            db = merged_data.pop("db")

        device_id = merged_data.get("device_id")
        name = merged_data.get("name", "Unnamed Device")
        device_type = str(merged_data.get("device_type", "DESKTOP")).upper()
        device_platform = str(merged_data.get("platform", platform.system())).upper()
        connection_method = str(merged_data.get("connection_method", "LOCAL"))
        connection_status = str(merged_data.get("connection_status", "CONNECTED")).upper()
        health_status = str(merged_data.get("health_status", "HEALTHY")).upper()
        capabilities = merged_data.get("capabilities", [])
        permission_profile = merged_data.get("permission_profile", {"allowed_risk_levels": ["READ", "WRITE"]})
        metadata = merged_data.get("device_metadata", {})

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = None
            if device_id:
                record = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.device_id == device_id).first()

            if record:
                record.name = name
                record.device_type = device_type
                record.platform = device_platform
                record.connection_method = connection_method
                record.connection_status = connection_status
                record.health_status = health_status
                record.capabilities = capabilities
                record.permission_profile = permission_profile
                record.device_metadata = metadata
                record.last_seen_at = utc_now()
                record.is_active = True
            else:
                record = UltronDeviceRecord(
                    device_id=device_id,
                    name=name,
                    device_type=device_type,
                    platform=device_platform,
                    connection_method=connection_method,
                    connection_status=connection_status,
                    health_status=health_status,
                    capabilities=capabilities,
                    permission_profile=permission_profile,
                    device_metadata=metadata,
                    is_active=True,
                    last_seen_at=utc_now(),
                )
                db.add(record)

            db.commit()
            db.refresh(record)
            res = record.to_dict()
            self._memory_cache[res["device_id"]] = res
            logger.info(f"Device registered: {res['name']} ({res['device_id']}) - {res['device_type']}")
            return DeviceRecordResult(res["device_id"], res)
        finally:
            if owns_session:
                db.close()

    def get_device(self, device_id: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        """Fetch device by ID."""
        if device_id in self._memory_cache:
            return self._memory_cache[device_id]

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.device_id == device_id).first()
            if record:
                res = record.to_dict()
                self._memory_cache[device_id] = res
                return res
            return None
        finally:
            if owns_session:
                db.close()

    def update_device(self, device_id: str, updates: Dict[str, Any], db: Optional[Session] = None) -> bool:
        """Update existing device record."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.device_id == device_id).first()
            if not record:
                return False

            for key, val in updates.items():
                if hasattr(record, key):
                    setattr(record, key, val)

            record.updated_at = utc_now()
            db.commit()
            db.refresh(record)
            res = record.to_dict()
            self._memory_cache[device_id] = res
            return True
        finally:
            if owns_session:
                db.close()

    def unregister_device(self, device_id: str, db: Optional[Session] = None) -> bool:
        """Mark device as inactive or remove from registry."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.device_id == device_id).first()
            if record:
                record.is_active = False
                record.connection_status = "DISCONNECTED"
                db.commit()
                self._memory_cache.pop(device_id, None)
                logger.info(f"Device unregistered: {device_id}")
                return True
            return False
        finally:
            if owns_session:
                db.close()

    def list_devices(
        self,
        device_type: Optional[str] = None,
        platform_filter: Optional[str] = None,
        status: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Query registered devices with optional filtering."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            query = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.is_active == True)
            if device_type:
                query = query.filter(UltronDeviceRecord.device_type == device_type.upper())
            if platform_filter:
                query = query.filter(UltronDeviceRecord.platform == platform_filter.upper())
            if status:
                query = query.filter(UltronDeviceRecord.connection_status == status.upper())

            records = query.order_by(UltronDeviceRecord.created_at.desc()).all()
            return [r.to_dict() for r in records]
        finally:
            if owns_session:
                db.close()

    def heartbeat(self, device_id: str, health_status: str = "HEALTHY", db: Optional[Session] = None) -> bool:
        """Update last seen timestamp and health state for a device."""
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronDeviceRecord).filter(UltronDeviceRecord.device_id == device_id).first()
            if record:
                record.last_seen_at = utc_now()
                record.health_status = health_status
                record.connection_status = "CONNECTED"
                db.commit()
                if device_id in self._memory_cache:
                    self._memory_cache[device_id]["last_seen_at"] = record.last_seen_at.isoformat()
                    self._memory_cache[device_id]["health_status"] = health_status
                    self._memory_cache[device_id]["connection_status"] = "CONNECTED"
                return True
            return False
        finally:
            if owns_session:
                db.close()

    def auto_discover(self, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        """
        Automatically discovers host desktop, local browser engines, and attached ADB devices.
        Ensures baseline devices are pre-registered for ULTRON.
        """
        discovered = []

        # 1. Host Desktop OS
        host_platform = platform.system().upper()
        desktop_device = self.register_device(
            {
                "device_id": "device_host_desktop",
                "name": f"Host Workstation ({platform.node()})",
                "device_type": "DESKTOP",
                "platform": host_platform,
                "connection_method": "LOCAL",
                "connection_status": "CONNECTED",
                "health_status": "HEALTHY",
                "capabilities": [
                    "system_settings_read", "list_processes", "screen_capture",
                    "clipboard_read", "clipboard_write", "file_read", "file_write",
                    "app_launch", "keyboard_input", "mouse_event", "file_delete",
                    "kill_process", "app_terminate"
                ],
                "permission_profile": {
                    "allowed_risk_levels": ["READ", "WRITE", "DESTRUCTIVE"],
                    "require_approval_for_destructive": True,
                },
                "device_metadata": {
                    "os_release": platform.release(),
                    "architecture": platform.machine(),
                    "node": platform.node(),
                },
            },
            db=db,
        )
        discovered.append(desktop_device)

        # 2. Local Browser Automation Runtime
        browser_device = self.register_device(
            {
                "device_id": "device_local_browser",
                "name": "Playwright / Chromium Engine",
                "device_type": "BROWSER",
                "platform": host_platform,
                "connection_method": "CDP_WEBSOCKET",
                "connection_status": "CONNECTED",
                "health_status": "HEALTHY",
                "capabilities": [
                    "list_sessions", "inspect_dom", "take_screenshot",
                    "browser_launch", "navigate", "click_element", "fill_form", "close_session"
                ],
                "permission_profile": {
                    "allowed_risk_levels": ["READ", "WRITE"],
                    "ssrf_enforced": True,
                },
                "device_metadata": {
                    "engine": "chromium",
                    "headless_default": True,
                },
            },
            db=db,
        )
        discovered.append(browser_device)

        # 3. Android Mobile Device
        adb_found = bool(shutil.which("adb"))
        mobile_device = self.register_device(
            {
                "device_id": "device_android_primary",
                "name": "Android Test Device (Pixel 8 Pro)",
                "device_type": "MOBILE",
                "platform": "ANDROID",
                "connection_method": "ADB",
                "connection_status": "CONNECTED" if adb_found else "DISCONNECTED",
                "health_status": "HEALTHY" if adb_found else "DEGRADED",
                "capabilities": [
                    "adb_devices", "device_info", "package_list", "screen_capture",
                    "get_notifications", "input_tap", "input_swipe", "file_push",
                    "file_pull", "package_install", "package_uninstall", "shell_exec"
                ],
                "permission_profile": {
                    "allowed_risk_levels": ["READ", "WRITE", "DESTRUCTIVE"],
                    "require_approval_for_destructive": True,
                },
                "device_metadata": {
                    "serial": "emulator-5554",
                    "adb_binary_available": adb_found,
                },
            },
            db=db,
        )
        discovered.append(mobile_device)

        # 4. IoT Home Assistant Controller
        iot_device = self.register_device(
            {
                "device_id": "device_home_assistant",
                "name": "Home Assistant & MQTT Controller",
                "device_type": "IOT",
                "platform": "IOT",
                "connection_method": "REST_WEBSOCKET",
                "connection_status": "CONNECTED",
                "health_status": "HEALTHY",
                "capabilities": [
                    "discover_devices", "get_device_state", "get_sensor_readings",
                    "call_device_service", "mqtt_publish", "emergency_cutoff"
                ],
                "permission_profile": {
                    "allowed_risk_levels": ["READ", "WRITE", "DESTRUCTIVE"],
                    "require_approval_for_destructive": True,
                },
                "device_metadata": {
                    "ha_url": "http://localhost:8123",
                    "mqtt_host": "localhost",
                },
            },
            db=db,
        )
        discovered.append(iot_device)

        # 5. Cloud Infrastructure Controller
        cloud_device = self.register_device(
            {
                "device_id": "device_cloud_cluster",
                "name": "Multi-Cloud Controller (AWS + K8s)",
                "device_type": "CLOUD",
                "platform": "CLOUD",
                "connection_method": "SDK_REST",
                "connection_status": "CONNECTED",
                "health_status": "HEALTHY",
                "capabilities": [
                    "cloud_health", "list_resources", "get_metrics", "query_logs",
                    "container_status", "restart_container", "deploy_service", "stop_service"
                ],
                "permission_profile": {
                    "allowed_risk_levels": ["READ", "WRITE", "DESTRUCTIVE"],
                    "require_approval_for_destructive": True,
                },
                "device_metadata": {
                    "providers": ["AWS", "DOCKER", "KUBERNETES"],
                    "region": "us-east-1",
                },
            },
            db=db,
        )
        discovered.append(cloud_device)

        logger.info(f"Auto-discovery registered {len(discovered)} baseline devices.")
        return discovered


global_device_registry = DeviceRegistry()
