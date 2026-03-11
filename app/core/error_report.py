import logging
from typing import Any

SENSITIVE_KEYS = {
    "username",
    "password",
    "pass",
    "pwd",
    "token",
    "authorization",
    "cccd",
    "identity",
    "file_path",
    "path",
}


def _truncate(value: Any, max_len: int = 120) -> str:
    text = str(value)
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def sanitize_payload(payload: Any) -> Any:
    if payload is None:
        return None
    if isinstance(payload, dict):
        result = {}
        for key, value in payload.items():
            key_l = str(key).lower()
            if any(token in key_l for token in SENSITIVE_KEYS):
                result[key] = "***"
            else:
                result[key] = sanitize_payload(value)
        return result
    if isinstance(payload, (list, tuple)):
        return [sanitize_payload(item) for item in payload]
    return _truncate(payload)


def log_error(
    logger: logging.Logger,
    error_code: str,
    step: str,
    exc: Exception,
    payload: Any = None,
):
    safe_payload = sanitize_payload(payload)
    logger.error(
        "ERROR[%s] step=%s err=%s payload=%s",
        error_code,
        step,
        exc,
        safe_payload,
        exc_info=True,
    )
