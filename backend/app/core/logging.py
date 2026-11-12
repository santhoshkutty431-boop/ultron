import contextvars
import logging
import os
import re
import sys
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Context variable for request correlation ID
correlation_id_ctx = contextvars.ContextVar("correlation_id", default="-")

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_LOG_DIR = ROOT_DIR / "logs"
DEFAULT_LOG_FILE = DEFAULT_LOG_DIR / "creator_os.log"
LOG_FORMAT = "%(asctime)s [%(levelname)s] [%(name)s] [corr:%(correlation_id)s] %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def set_correlation_id(corr_id: str) -> None:
    correlation_id_ctx.set(corr_id)


def get_correlation_id() -> str:
    return correlation_id_ctx.get()


SECRET_RULES: List[Tuple[re.Pattern, str]] = [
    (
        re.compile(r"(?i)(api[-_]?key|secret|token|password|bearer\s+)([=:\s]+)(['\"][^'\"]+['\"]|[^\s,]+)"),
        r"\1\2[REDACTED]",
    ),
    (
        re.compile(r"sk-[a-zA-Z0-9_-]{20,}"),
        r"sk-...[REDACTED]",
    ),
    (
        re.compile(r"gsk_[a-zA-Z0-9_-]{20,}"),
        r"gsk_...[REDACTED]",
    ),
    (
        re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
        r"AIza...[REDACTED]",
    ),
    (
        re.compile(r"cr_bridge_[a-zA-Z0-9_-]{8,}"),
        r"cr_bridge_...[REDACTED]",
    ),
    (
        re.compile(r"(?i)(postgresql(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)"),
        r"\1[REDACTED]\3",
    ),
    (
        re.compile(r"(?i)(creator_session=)([^;\s]+)"),
        r"\1[REDACTED]",
    ),
]


def sanitize_log_text(text: str) -> str:
    """Applies all redaction rules to an arbitrary log line."""
    sanitized = text
    for pattern, replacement in SECRET_RULES:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class SecretSanitizingFormatter(logging.Formatter):
    """Sanitizes sensitive tokens and keys from logs and injects correlation IDs."""

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "correlation_id") or not record.correlation_id:
            record.correlation_id = correlation_id_ctx.get()
        orig = super().format(record)
        return sanitize_log_text(orig)


class SafeRotatingFileHandler(RotatingFileHandler):
    """RotatingFileHandler resilient to Windows multi-process lock contention on rollover."""

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except (PermissionError, OSError):
            # Another local process (e.g. MCP stdio + uvicorn) may temporarily hold the log file
            pass


def get_log_file_path() -> Path:
    custom = os.environ.get("CREATOR_OS_LOG_FILE")
    if custom:
        return Path(custom).resolve()
    return DEFAULT_LOG_FILE


def _build_formatter() -> SecretSanitizingFormatter:
    return SecretSanitizingFormatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)


def _attach_handlers(target_logger: logging.Logger) -> None:
    formatter = _build_formatter()

    # Always log streams to stderr so MCP stdio JSON-RPC on stdout stays uncorrupted
    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in target_logger.handlers):
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        target_logger.addHandler(stream_handler)

    log_path = get_log_file_path()
    has_file_handler = any(isinstance(h, RotatingFileHandler) for h in target_logger.handlers)
    if not has_file_handler:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = SafeRotatingFileHandler(
                filename=str(log_path),
                maxBytes=5 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
                delay=True,
            )
            file_handler.setFormatter(formatter)
            target_logger.addHandler(file_handler)
        except OSError:
            # Never crash application startup if log directory is read-only
            pass


def get_logger(name: str = "creator_os") -> logging.Logger:
    """Returns a configured logger with secret sanitization and persistent rotating file output."""
    base_logger = logging.getLogger("creator_os")
    _attach_handlers(base_logger)
    base_logger.setLevel(logging.INFO)
    base_logger.propagate = False

    if name == "creator_os" or name.startswith("creator_os."):
        child = logging.getLogger(name)
        child.setLevel(logging.INFO)
        return child

    custom_logger = logging.getLogger(name)
    _attach_handlers(custom_logger)
    custom_logger.setLevel(logging.INFO)
    return custom_logger


def read_recent_logs(
    lines: int = 100,
    level: Optional[str] = None,
    component: Optional[str] = None,
    log_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Safely reads and sanitizes the tail of the Creator OS persistent log file.
    """
    target = (log_file or get_log_file_path()).resolve()
    clamped_lines = max(1, min(int(lines), 500))

    if not target.exists() or not target.is_file():
        return {
            "log_file": str(target),
            "exists": False,
            "total_lines_returned": 0,
            "lines": [],
        }

    level_filter = f"[{level.strip().upper()}]" if level and level.strip() else None
    comp_filter = component.strip().lower() if component and component.strip() else None

    tail: deque[str] = deque(maxlen=clamped_lines)
    with open(target, "r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            cleaned = sanitize_log_text(raw_line.rstrip("\r\n"))
            if level_filter and level_filter not in cleaned:
                continue
            if comp_filter and comp_filter not in cleaned.lower():
                continue
            tail.append(cleaned)

    result_lines = list(tail)
    return {
        "log_file": str(target),
        "exists": True,
        "size_bytes": target.stat().st_size,
        "total_lines_returned": len(result_lines),
        "lines": result_lines,
    }
