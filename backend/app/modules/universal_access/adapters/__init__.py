from backend.app.modules.universal_access.adapters.base import BaseAccessAdapter
from backend.app.modules.universal_access.adapters.desktop import DesktopAccessAdapter
from backend.app.modules.universal_access.adapters.browser import BrowserAccessAdapter
from backend.app.modules.universal_access.adapters.android import AndroidAccessAdapter
from backend.app.modules.universal_access.adapters.cloud import CloudAccessAdapter
from backend.app.modules.universal_access.adapters.application import ApplicationAccessAdapter
from backend.app.modules.universal_access.adapters.iot import IoTAccessAdapter

__all__ = [
    "BaseAccessAdapter",
    "DesktopAccessAdapter",
    "BrowserAccessAdapter",
    "AndroidAccessAdapter",
    "CloudAccessAdapter",
    "ApplicationAccessAdapter",
    "IoTAccessAdapter",
]
