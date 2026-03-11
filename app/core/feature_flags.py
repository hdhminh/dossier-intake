import os
from typing import Any

DEFAULT_FEATURE_FLAGS: dict[str, bool] = {
    "auto_reconnect": True,
    "secure_credential_fallback": True,
    "strict_integrity_signature": False,
    "new_runtime_panel": True,
}

FLAG_ENV_PREFIX = "DOSSIERFLOW_FLAG_"
LEGACY_FLAG_ENV_PREFIX = "TIEPNHAN_FLAG_"


def _to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    raw = str(value).strip().lower()
    if raw in {"1", "true", "yes", "on", "y"}:
        return True
    if raw in {"0", "false", "no", "off", "n"}:
        return False
    return default


def _env_flag_name(flag_name: str, *, legacy: bool = False) -> str:
    normalized = str(flag_name).strip().replace("-", "_").upper()
    prefix = LEGACY_FLAG_ENV_PREFIX if legacy else FLAG_ENV_PREFIX
    return f"{prefix}{normalized}"


def _env_flag_value(flag_name: str) -> str | None:
    for env_name in (_env_flag_name(flag_name), _env_flag_name(flag_name, legacy=True)):
        value = os.getenv(env_name)
        if value is not None:
            return value
    return None


def load_feature_flags(config: dict[str, Any] | None = None) -> dict[str, bool]:
    cfg = config if isinstance(config, dict) else {}
    cfg_flags = cfg.get("feature_flags", {})
    if not isinstance(cfg_flags, dict):
        cfg_flags = {}

    resolved: dict[str, bool] = {}
    for name, default in DEFAULT_FEATURE_FLAGS.items():
        value = _to_bool(cfg_flags.get(name), default=default)
        env_value = _env_flag_value(name)
        if env_value is not None:
            value = _to_bool(env_value, default=value)
        resolved[name] = value
    return resolved


def is_feature_enabled(
    flag_name: str,
    config: dict[str, Any] | None = None,
    *,
    default: bool | None = None,
) -> bool:
    if flag_name not in DEFAULT_FEATURE_FLAGS:
        fallback = DEFAULT_FEATURE_FLAGS.get(flag_name, False) if default is None else bool(default)
        env_value = _env_flag_value(flag_name)
        if env_value is None:
            return fallback
        return _to_bool(env_value, default=fallback)

    flags = load_feature_flags(config)
    return bool(flags.get(flag_name, DEFAULT_FEATURE_FLAGS[flag_name]))
