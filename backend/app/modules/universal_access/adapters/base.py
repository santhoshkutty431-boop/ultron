import abc
import datetime
from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger

logger = get_logger("ultron.access.adapter.base")


class BaseAccessAdapter(abc.ABC):
    """
    Standard interface for all Stage 10 Universal Device and Service Access Adapters.
    Every adapter (Desktop, Browser, Android, Cloud, Application, IoT) must implement this contract.
    """

    def __init__(self, adapter_id: str, adapter_type: str, config: Optional[Dict[str, Any]] = None):
        self.adapter_id = adapter_id
        self.adapter_type = adapter_type
        self.config = config or {}
        self.is_connected = False
        self._capabilities: List[Dict[str, Any]] = []
        self._last_health: Dict[str, Any] = {"status": "UNKNOWN", "timestamp": None}
        self._active_operations: Dict[str, Any] = {}

    @abc.abstractmethod
    def initialize(self, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        Initialize the adapter environment, load credentials, verify drivers/binaries.
        """
        pass

    @abc.abstractmethod
    def connect(self) -> bool:
        """
        Establish connection to the target device, daemon, session, or service.
        """
        pass

    @abc.abstractmethod
    def disconnect(self) -> bool:
        """
        Safely disconnect, terminate active sessions, and release system resources.
        """
        pass

    @abc.abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """
        Perform a non-destructive ping or health probe and return status dictionary.
        """
        pass

    @abc.abstractmethod
    def discover_capabilities(self) -> List[Dict[str, Any]]:
        """
        Return the list of supported capability manifests with risk levels and schemas.
        """
        pass

    @abc.abstractmethod
    def execute(self, capability: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Execute an authorized capability. Input must already be validated and risk-gated.
        """
        pass

    def cancel(self, operation_id: str) -> bool:
        """
        Cancel a running asynchronous operation if supported.
        """
        if operation_id in self._active_operations:
            self._active_operations.pop(operation_id, None)
            logger.info(f"Operation {operation_id} cancelled on adapter {self.adapter_id}")
            return True
        return False

    def get_status(self) -> Dict[str, Any]:
        """
        Return the current state, connectivity, and capabilities of the adapter.
        """
        return {
            "adapter_id": self.adapter_id,
            "adapter_type": self.adapter_type,
            "is_connected": self.is_connected,
            "last_health": self._last_health,
            "capabilities_count": len(self._capabilities),
            "active_operations_count": len(self._active_operations),
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
