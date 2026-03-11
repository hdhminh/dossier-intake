import logging
import os
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from .version import APP_NAME

LOG_FILE_NAME = "app.log"
_LOGGING_READY = False
_DEBUG_ENABLED = (
    os.getenv("DOSSIERFLOW_DEBUG")
    or os.getenv("TIEPNHAN_DEBUG")
    or ""
).strip().lower() in {"1", "true", "yes", "on"}
_SENSITIVE_KEYWORDS = (
    "password",
    "pass",
    "pwd",
    "token",
    "authorization",
    "secret",
    "cccd",
    "identity",
)
_ASSIGNMENT_PATTERNS = (
    re.compile(r"(?i)(password|pass|pwd|token|authorization)\s*[:=]\s*([^\s,;]+)"),
    re.compile(r"(?i)(cccd)\s*[:=]\s*([0-9]{6,16})"),
)
_LONG_DIGIT_PATTERN = re.compile(r"\b\d{10,16}\b")


class _DebugTagFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if _DEBUG_ENABLED:
            return True
        try:
            msg = record.getMessage()
        except Exception:
            msg = str(record.msg)
        return "[DEBUG]" not in msg


def _mask_string(text: str) -> str:
    masked = text
    for pattern in _ASSIGNMENT_PATTERNS:
        masked = pattern.sub(lambda m: f"{m.group(1)}=***", masked)

    def _mask_digits(match: re.Match[str]) -> str:
        value = match.group(0)
        return value[:2] + "*" * max(0, len(value) - 4) + value[-2:]

    masked = _LONG_DIGIT_PATTERN.sub(_mask_digits, masked)
    return masked


def _mask_payload(value: Any) -> Any:
    if isinstance(value, str):
        return _mask_string(value)
    if isinstance(value, dict):
        result: dict[Any, Any] = {}
        for key, item in value.items():
            key_raw = str(key).lower()
            if any(token in key_raw for token in _SENSITIVE_KEYWORDS):
                result[key] = "***"
            else:
                result[key] = _mask_payload(item)
        return result
    if isinstance(value, tuple):
        return tuple(_mask_payload(item) for item in value)
    if isinstance(value, list):
        return [_mask_payload(item) for item in value]
    return value


class _SensitiveDataFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = _mask_payload(record.msg)
            record.args = _mask_payload(record.args)
        except Exception:
            # Never block logging because of mask failure.
            pass
        return True


def _base_dir() -> Path:
    appdata = os.getenv("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def _log_dir() -> Path:
    log_dir = _base_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _log_level() -> int:
    raw = (
        os.getenv("DOSSIERFLOW_LOG_LEVEL")
        or os.getenv("TIEPNHAN_LOG_LEVEL")
        or "INFO"
    ).upper().strip()
    return getattr(logging, raw, logging.INFO)


def _force_utf8_console():
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is None:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def setup_logging() -> logging.Logger:
    global _LOGGING_READY

    root = logging.getLogger(APP_NAME)
    if _LOGGING_READY:
        return root

    _force_utf8_console()

    root.setLevel(_log_level())
    root.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        _log_dir() / LOG_FILE_NAME,
        maxBytes=2 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.addFilter(_DebugTagFilter())
    file_handler.addFilter(_SensitiveDataFilter())
    root.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    console_handler.addFilter(_DebugTagFilter())
    console_handler.addFilter(_SensitiveDataFilter())
    root.addHandler(console_handler)

    _LOGGING_READY = True
    return root


def get_logger(name: str = "") -> logging.Logger:
    setup_logging()
    if not name:
        return logging.getLogger(APP_NAME)
    return logging.getLogger(f"{APP_NAME}.{name}")


def set_runtime_log_level(level_name: str):
    """
    Update log level at runtime.
    """
    root = setup_logging()
    level = getattr(logging, str(level_name or "INFO").upper().strip(), logging.INFO)
    root.setLevel(level)
    for handler in root.handlers:
        handler.setLevel(level)


def set_debug_enabled(enabled: bool):
    global _DEBUG_ENABLED
    _DEBUG_ENABLED = bool(enabled)
