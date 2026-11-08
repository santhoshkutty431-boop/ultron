import contextvars
import logging
import re
import sys
from typing import Any, List, Optional, Tuple

# Context variable for request correlation ID
correlation_id_ctx = contextvars.ContextVar("correlation_id", default="-")


def set_correlation_id(corr_id: str) -> None:
    correlation_id_ctx.set(corr_id)


def get_correlation_id() -> str:
    return correlation_id_ctx.get()


SECRET_RULES: List[Tuple[re.Pattern, str]] = [
    (
        re.compile(r"(?i)(api[-_]?key|secret|token|password|bearer\s+)([=:\s]+)(['\"][^'\"]+['\"]|[^\s,]+)"),
        r"\1\2[REDACTED]"
    ),
    (
        re.compile(r"sk-[a-zA-Z0-9]{20,}"),
        r"sk-...[REDACTED]"
    )
]


class SecretSanitizingFormatter(logging.Formatter):
    """Sanitizes sensitive tokens and keys from logs and injects correlation IDs."""

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "correlation_id") or not record.correlation_id:
            record.correlation_id = correlation_id_ctx.get()
        orig = super().format(record)
        sanitized = orig
        for pattern, replacement in SECRET_RULES:
            sanitized = pattern.sub(replacement, sanitized)
        return sanitized


def get_logger(name: str = "creator_os") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            SecretSanitizingFormatter(
                fmt="%(asctime)s [%(levelname)s] [%(name)s] [corr:%(correlation_id)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
