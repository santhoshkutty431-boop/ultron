import logging
import re
import sys
from typing import Any


SECRET_PATTERNS = [
    re.compile(r"(?i)(api[-_]?key|secret|token|password|bearer\s+)([=:\s]+)(['\"][^'\"]+['\"]|[^\s,]+)"),
    re.compile(r"sk-[a-zA-Z0-9]{20,}")
]


class SecretSanitizingFormatter(logging.Formatter):
    """Sanitizes sensitive tokens and keys from logs."""

    def format(self, record: logging.LogRecord) -> str:
        orig = super().format(record)
        sanitized = orig
        for pattern in SECRET_PATTERNS:
            sanitized = pattern.sub(r"\1\2[REDACTED]", sanitized)
        return sanitized


def get_logger(name: str = "creator_os") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            SecretSanitizingFormatter(
                fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
