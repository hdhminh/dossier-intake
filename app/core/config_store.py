import json
import os
import tempfile
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import keyring

from .feature_flags import is_feature_enabled, load_feature_flags
from .logging import get_logger
from .runtime_profile import get_runtime_value
from .secure_store import decrypt_local_secret, encrypt_local_secret, is_encrypted_token
from .version import APP_NAME

_logger = get_logger(__name__)

ConfigDict = dict[str, Any]
CONFIG_SCHEMA_VERSION = 3
_BACKUP_PREFIX = "config_backup_"


def _config_dir() -> Path:
    appdata = os.getenv("APPDATA")
    if appdata:
        base = Path(appdata) / APP_NAME
    else:
        base = Path.home() / f".{APP_NAME.lower()}"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _backup_dir() -> Path:
    path = _config_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


CONFIG_FILE = str(_config_dir() / "config.json")
LEGACY_CONFIG_FILE = str(Path.cwd() / "config.json")


def _is_null_keyring() -> bool:
    try:
        backend = keyring.get_keyring()
        backend_name = f"{backend.__class__.__module__}.{backend.__class__.__name__}".lower()
        return "null" in backend_name
    except Exception:
        return True


def _safe_dict(value: Any) -> ConfigDict:
    return value if isinstance(value, dict) else {}


def _write_json_atomic(path: str | Path, payload: ConfigDict) -> None:
    cfg_path = Path(path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        prefix=f"{cfg_path.stem}.",
        suffix=".tmp",
        dir=str(cfg_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, cfg_path)
    except Exception:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def _migrate_legacy_config() -> None:
    if os.path.exists(CONFIG_FILE) or not os.path.exists(LEGACY_CONFIG_FILE):
        return
    try:
        with open(LEGACY_CONFIG_FILE, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            save_config(data)
    except Exception as exc:
        _logger.warning("Legacy config migration failed: %s", exc)


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return int(default)


def _normalize_feature_flags(cfg: ConfigDict) -> bool:
    current = cfg.get("feature_flags", {})
    if not isinstance(current, dict):
        current = {}
    resolved = load_feature_flags({"feature_flags": current})
    changed = current != resolved
    cfg["feature_flags"] = resolved
    return changed


def _migrate_v1_to_v2(cfg: ConfigDict) -> bool:
    changed = False
    if "resume_batches" not in cfg:
        cfg["resume_batches"] = True
        changed = True
    if _normalize_feature_flags(cfg):
        changed = True
    cfg["schema_version"] = 2
    return True or changed


def _migrate_v2_to_v3(cfg: ConfigDict) -> bool:
    changed = False
    plain_pass = str(cfg.get("last_pass", "") or "")
    enc_pass = str(cfg.get("last_pass_enc", "") or "")
    secure_flag = is_feature_enabled("secure_credential_fallback", cfg, default=True)

    if plain_pass and secure_flag:
        try:
            token = encrypt_local_secret(plain_pass, purpose="credential")
            cfg["last_pass_enc"] = token
            cfg["last_pass"] = ""
            changed = True
        except Exception as exc:
            _logger.warning("Password encryption migration failed: %s", exc)
    elif enc_pass and not is_encrypted_token(enc_pass):
        # Edge case: legacy token or plain text accidentally in encrypted field.
        if secure_flag:
            token = encrypt_local_secret(enc_pass, purpose="credential")
            cfg["last_pass_enc"] = token
            changed = True
    if _normalize_feature_flags(cfg):
        changed = True
    cfg["schema_version"] = 3
    return True or changed


def _apply_schema_migrations(cfg: ConfigDict) -> tuple[ConfigDict, bool]:
    data = deepcopy(_safe_dict(cfg))
    raw_version = _as_int(data.get("schema_version", 1), 1)
    changed = False
    if "task_profiles" in data:
        data.pop("task_profiles", None)
        changed = True

    if raw_version < 2:
        changed = _migrate_v1_to_v2(data) or changed
        raw_version = 2
    if raw_version < 3:
        changed = _migrate_v2_to_v3(data) or changed
        raw_version = 3

    if raw_version > CONFIG_SCHEMA_VERSION:
        _logger.warning(
            "Config schema %s is newer than supported %s.",
            raw_version,
            CONFIG_SCHEMA_VERSION,
        )
    elif raw_version != CONFIG_SCHEMA_VERSION:
        data["schema_version"] = CONFIG_SCHEMA_VERSION
        changed = True

    if _normalize_feature_flags(data):
        changed = True

    return data, changed


def load_settings() -> ConfigDict:
    cfg_path = os.path.join(os.path.dirname(__file__), "config", "settings.json")
    default_base_url = str(get_runtime_value("base_url", "https://example.local/"))
    if not os.path.exists(cfg_path):
        return {"base_url": default_base_url, "theme": "light"}
    with open(cfg_path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    settings = _safe_dict(data)
    settings.setdefault("base_url", default_base_url)
    return settings


def load_config() -> ConfigDict:
    _migrate_legacy_config()
    if not os.path.exists(CONFIG_FILE):
        cfg, _ = _apply_schema_migrations({})
        return cfg

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        cfg = _safe_dict(data)
    except Exception as exc:
        _logger.warning("Load config failed: %s", exc)
        cfg = {}

    migrated, changed = _apply_schema_migrations(cfg)
    if changed:
        try:
            _write_json_atomic(CONFIG_FILE, migrated)
        except Exception as exc:
            _logger.warning("Save migrated config failed: %s", exc)
    return migrated


def save_config(config: ConfigDict) -> None:
    cfg, _ = _apply_schema_migrations(_safe_dict(config))
    _write_json_atomic(CONFIG_FILE, cfg)


def save_creds(username: str, password: str) -> None:
    user = username or ""
    pwd = password or ""
    cfg = load_config()
    secure_flag = is_feature_enabled("secure_credential_fallback", cfg, default=True)

    if not _is_null_keyring():
        try:
            keyring.set_password(APP_NAME, "username", user)
            keyring.set_password(APP_NAME, f"pwd:{user}", pwd)
            cfg["last_user"] = user
            cfg["last_pass"] = ""
            cfg["last_pass_enc"] = ""
            save_config(cfg)
            return
        except Exception as exc:
            _logger.warning("Keyring save failed, fallback to local encrypted config: %s", exc)

    cfg["last_user"] = user
    cfg["last_pass"] = ""
    if secure_flag and pwd:
        cfg["last_pass_enc"] = encrypt_local_secret(pwd, purpose="credential")
    else:
        cfg["last_pass_enc"] = ""
        cfg["last_pass"] = pwd
    save_config(cfg)


def load_creds() -> tuple[str, str]:
    user = ""
    pwd = ""

    if not _is_null_keyring():
        try:
            user = keyring.get_password(APP_NAME, "username") or ""
            if user:
                pwd = keyring.get_password(APP_NAME, f"pwd:{user}") or ""
        except Exception as exc:
            _logger.warning("Keyring read failed, fallback to config: %s", exc)
            user, pwd = "", ""

    if not user:
        cfg = load_config()
        user = str(cfg.get("last_user", "") or "")
        enc_pwd = str(cfg.get("last_pass_enc", "") or "")
        if enc_pwd:
            pwd = decrypt_local_secret(enc_pwd, purpose="credential")
        else:
            # backward-compatible with plain fallback.
            pwd = str(cfg.get("last_pass", "") or "")

        if user and not pwd and not _is_null_keyring():
            try:
                pwd = keyring.get_password(APP_NAME, f"pwd:{user}") or ""
            except Exception as exc:
                _logger.warning("Keyring password lookup failed for '%s': %s", user, exc)
    return user, pwd


def save_uploaded_file(path: str) -> None:
    clean_path = path or ""
    try:
        keyring.set_password(APP_NAME, "uploaded_file", clean_path)
    except Exception as exc:
        _logger.warning("Save uploaded file to keyring failed: %s", exc)

    cfg = load_config()
    cfg["uploaded_file_path"] = clean_path
    save_config(cfg)


def load_uploaded_file() -> str:
    path = ""
    try:
        path = keyring.get_password(APP_NAME, "uploaded_file") or ""
    except Exception as exc:
        _logger.warning("Load uploaded file from keyring failed: %s", exc)

    if not path:
        cfg = load_config()
        path = str(cfg.get("uploaded_file_path", "") or "")
    return path


def export_config(path: str) -> str:
    cfg = load_config()
    payload: ConfigDict = {
        "schema_version": CONFIG_SCHEMA_VERSION,
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "app": APP_NAME,
        "config": cfg,
    }
    _write_json_atomic(path, payload)
    return str(path)


def import_config(path: str) -> ConfigDict:
    with open(path, "r", encoding="utf-8-sig") as f:
        payload = json.load(f)
    data: ConfigDict
    if isinstance(payload, dict) and isinstance(payload.get("config"), dict):
        data = _safe_dict(payload["config"])
    else:
        data = _safe_dict(payload)

    migrated, _ = _apply_schema_migrations(data)
    save_config(migrated)
    return migrated


def create_backup() -> str:
    backup_path = _backup_dir() / f"{_BACKUP_PREFIX}{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    export_config(str(backup_path))
    return str(backup_path)


def list_backups(limit: int = 20) -> list[str]:
    files = sorted(
        _backup_dir().glob(f"{_BACKUP_PREFIX}*.json"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return [str(p) for p in files[: max(1, int(limit))]]


def restore_backup(path: str) -> ConfigDict:
    return import_config(path)


def restore_latest_backup() -> str | None:
    backups = list_backups(limit=1)
    if not backups:
        return None
    restore_backup(backups[0])
    return backups[0]


def get_daily_total() -> int:
    cfg = load_config()
    today = datetime.now().strftime("%Y-%m-%d")
    if cfg.get("daily_date") != today:
        cfg["daily_date"] = today
        cfg["daily_total"] = 0
        save_config(cfg)
    return int(cfg.get("daily_total", 0) or 0)


def add_daily_total(amount: int) -> int:
    cfg = load_config()
    today = datetime.now().strftime("%Y-%m-%d")
    if cfg.get("daily_date") != today:
        cfg["daily_date"] = today
        cfg["daily_total"] = 0
    cfg["daily_total"] = int(cfg.get("daily_total", 0) or 0) + int(amount or 0)
    save_config(cfg)
    return int(cfg["daily_total"])
