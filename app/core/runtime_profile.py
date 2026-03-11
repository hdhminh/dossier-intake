import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

PROFILE_ENV_VAR = "DOSSIERFLOW_PROFILE_PATH"
LEGACY_PROFILE_ENV_VAR = "TIEPNHAN_PROFILE_PATH"
PROFILE_FILE_NAME = "runtime_profile.json"

DEFAULT_RUNTIME_PROFILE: dict[str, Any] = {
    "base_url": "https://example.local/",
    "procedure_code": "",
    "procedure_search_keyword": "",
    "procedure_option_label_contains": "",
    "invoice_book_option": "",
}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _profile_path() -> Path:
    env_path = (
        os.getenv(PROFILE_ENV_VAR)
        or os.getenv(LEGACY_PROFILE_ENV_VAR)
        or ""
    ).strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    return (_project_root() / PROFILE_FILE_NAME).resolve()


def _safe_load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


@lru_cache(maxsize=1)
def load_runtime_profile() -> dict[str, Any]:
    merged = dict(DEFAULT_RUNTIME_PROFILE)
    merged.update(_safe_load_json(_profile_path()))
    return merged


def clear_runtime_profile_cache() -> None:
    load_runtime_profile.cache_clear()


def get_runtime_value(key: str, default: Any = "") -> Any:
    profile = load_runtime_profile()
    value = profile.get(key, default)
    if isinstance(value, str):
        return value.strip()
    return value
