import os
from pathlib import Path

APP_NAME = "DossierFlowAutomation"
DEFAULT_VERSION = "0.8.0"


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _version_file() -> Path:
    return _project_root() / "VERSION"


def get_app_version() -> str:
    env_version = (
        os.getenv("DOSSIERFLOW_APP_VERSION")
        or os.getenv("TIEPNHAN_APP_VERSION")
        or ""
    ).strip()
    if env_version:
        return env_version

    version_path = _version_file()
    if version_path.exists():
        try:
            raw = version_path.read_text(encoding="utf-8").strip()
            if raw:
                return raw
        except Exception:
            pass
    return DEFAULT_VERSION
