from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter

logger = get_logger("ultron.access.adapter.iot")


class IoTAccessAdapter(BaseAccessAdapter):
    """
    Adapter for smart home and physical hardware integrations (MQTT, Home Assistant).
    Provides device discovery, sensor telemetry readings, state monitoring,
    and Guardian-gated actuator actuation.
    """

    def __init__(self, adapter_id: str = "iot_home_assistant", config: Optional[Dict[str, Any]] = None):
        super().__init__(adapter_id, "IOT", config)
        self.mqtt_broker = self.config.get("mqtt_broker", "localhost")
        self.ha_endpoint = self.config.get("ha_endpoint", "http://localhost:8123")
        self.devices: Dict[str, Dict[str, Any]] = {
            "light.studio_main": {"name": "Studio Main Lights", "domain": "light", "state": "on", "brightness": 255},
            "sensor.office_temperature": {"name": "Office Temperature", "domain": "sensor", "state": "22.4", "unit": "°C"},
            "sensor.power_consumption": {"name": "Whole Lab Power", "domain": "sensor", "state": "342", "unit": "W"},
            "switch.render_rig_power": {"name": "Render Rig Smart Plug", "domain": "switch", "state": "on"},
        }

    def initialize(self, config: Optional[Dict[str, Any]] = None) -> bool:
        if config:
            self.config.update(config)
            self.mqtt_broker = self.config.get("mqtt_broker", self.mqtt_broker)
            self.ha_endpoint = self.config.get("ha_endpoint", self.ha_endpoint)
        self.discover_capabilities()
        logger.info(f"IoTAccessAdapter initialized for HA endpoint: {self.ha_endpoint}")
        return True

    def connect(self) -> bool:
        self.is_connected = True
        self._last_health = {
            "status": "HEALTHY",
            "ha_endpoint": self.ha_endpoint,
            "mqtt_broker": self.mqtt_broker,
            "devices_count": len(self.devices),
        }
        return True

    def disconnect(self) -> bool:
        self.is_connected = False
        self._last_health["status"] = "DISCONNECTED"
        return True

    def health_check(self) -> Dict[str, Any]:
        self._last_health = {
            "status": "HEALTHY" if self.is_connected else "DISCONNECTED",
            "devices_online": len(self.devices),
            "mqtt_connected": self.is_connected,
        }
        return self._last_health

    def discover_capabilities(self) -> List[Dict[str, Any]]:
        self._capabilities = [
            {
                "name": "discover_devices",
                "description": "Discover all connected smart home lights, switches, and sensors",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "get_device_state",
                "description": "Query live state, brightness, or mode of a specific smart device",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "get_sensor_readings",
                "description": "Fetch telemetry metrics from environmental and power sensors",
                "risk_level": "READ",
                "requires_approval": False,
            },
            {
                "name": "call_device_service",
                "description": "Dispatch action to smart device (e.g., turn on/off light or switch)",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "mqtt_publish",
                "description": "Publish a payload string to an authorized MQTT topic",
                "risk_level": "WRITE",
                "requires_approval": False,
            },
            {
                "name": "emergency_cutoff",
                "description": "Trigger emergency power cutoff to a critical circuit or smart plug",
                "risk_level": "DESTRUCTIVE",
                "requires_approval": True,
            },
        ]
        return self._capabilities

    def execute(self, capability: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = params or {}
        if not self.is_connected:
            self.connect()

        if capability == "discover_devices":
            return {"count": len(self.devices), "devices": list(self.devices.values())}

        elif capability == "get_device_state":
            entity_id = params.get("entity_id", "light.studio_main")
            device = self.devices.get(entity_id, {"entity_id": entity_id, "state": "unknown"})
            return {"entity_id": entity_id, "state": device.get("state"), "attributes": device}

        elif capability == "get_sensor_readings":
            sensors = [d for d in self.devices.values() if d.get("domain") == "sensor"]
            return {"count": len(sensors), "sensors": sensors}

        elif capability == "call_device_service":
            entity_id = params.get("entity_id", "")
            action = params.get("action", "toggle")  # turn_on, turn_off, toggle
            if entity_id in self.devices:
                if action == "turn_on":
                    self.devices[entity_id]["state"] = "on"
                elif action == "turn_off":
                    self.devices[entity_id]["state"] = "off"
                elif action == "toggle":
                    self.devices[entity_id]["state"] = "off" if self.devices[entity_id]["state"] == "on" else "on"
                return {"status": "SUCCESS", "entity_id": entity_id, "new_state": self.devices[entity_id]["state"]}
            return {"status": "DISPATCHED", "entity_id": entity_id, "action": action}

        elif capability == "mqtt_publish":
            topic = params.get("topic", "")
            payload = params.get("payload", "")
            return {"status": "PUBLISHED", "topic": topic, "bytes": len(str(payload))}

        elif capability == "emergency_cutoff":
            entity_id = params.get("entity_id", "switch.render_rig_power")
            if entity_id in self.devices:
                self.devices[entity_id]["state"] = "off"
            return {"status": "EMERGENCY_CUTOFF_EXECUTED", "entity_id": entity_id, "state": "off"}

        else:
            raise NotImplementedError(f"IoT capability '{capability}' is not recognized.")
