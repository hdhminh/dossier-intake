import importlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import keyring

from ..automation.browser import probe_browser_availability
from .config_store import CONFIG_FILE


@dataclass(frozen=True)
class HealthIssue:
    code: str
    level: str
    message: str
    detail: str = ""
    fatal: bool = False


def _is_inside_venv(path: Path) -> bool:
    return ".venv" in {part.lower() for part in path.parts}


def _check_source_import_path() -> list[HealthIssue]:
    issues: list[HealthIssue] = []
    project_root = Path.cwd().resolve()
    expected_app_dir = (project_root / "app").resolve()

    if not expected_app_dir.is_dir():
        issues.append(
            HealthIssue(
                code="HC-SRC-001",
                level="error",
                message="Missing project app/ directory.",
                detail=str(expected_app_dir),
                fatal=True,
            )
        )
        return issues

    try:
        app_module = importlib.import_module("app")
        module_file = getattr(app_module, "__file__", None)
        if not module_file:
            raise RuntimeError("app.__file__ is missing")
        loaded_file = Path(module_file).resolve()
    except Exception as exc:
        issues.append(
            HealthIssue(
                code="HC-SRC-002",
                level="error",
                message="Unable to import app package.",
                detail=str(exc),
                fatal=True,
            )
        )
        return issues

    loaded_app_dir = loaded_file.parent.resolve()
    if _is_inside_venv(loaded_file):
        issues.append(
            HealthIssue(
                code="HC-SRC-003",
                level="error",
                message="app package is loaded from .venv, not project source.",
                detail=str(loaded_file),
                fatal=True,
            )
        )
        return issues

    if loaded_app_dir != expected_app_dir:
        issues.append(
            HealthIssue(
                code="HC-SRC-004",
                level="warning",
                message="app package path does not match project app/ directory.",
                detail=f"loaded={loaded_app_dir} expected={expected_app_dir}",
                fatal=False,
            )
        )

    return issues


def _check_config_path() -> list[HealthIssue]:
    issues: list[HealthIssue] = []
    cfg_path = Path(CONFIG_FILE).expanduser()
    cfg_dir = cfg_path.parent

    try:
        cfg_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix="health_", suffix=".tmp", dir=cfg_dir)
        os.close(fd)
        os.remove(tmp_name)
    except Exception as exc:
        issues.append(
            HealthIssue(
                code="HC-CFG-001",
                level="error",
                message="Config directory is not writable.",
                detail=f"path={cfg_dir} err={exc}",
                fatal=True,
            )
        )

    return issues


def _check_keyring_backend() -> list[HealthIssue]:
    issues: list[HealthIssue] = []
    try:
        backend = keyring.get_keyring()
        backend_name = f"{backend.__class__.__module__}.{backend.__class__.__name__}"
        if "null" in backend_name.lower():
            issues.append(
                HealthIssue(
                    code="HC-KEY-001",
                    level="warning",
                    message="Keyring backend is null; credentials fallback will be less secure.",
                    detail=backend_name,
                    fatal=False,
                )
            )
    except Exception as exc:
        issues.append(
            HealthIssue(
                code="HC-KEY-002",
                level="warning",
                message="Unable to initialize keyring backend.",
                detail=str(exc),
                fatal=False,
            )
        )
    return issues


def _check_browser_probe() -> list[HealthIssue]:
    issues: list[HealthIssue] = []
    ok, detail = probe_browser_availability()
    if not ok:
        issues.append(
            HealthIssue(
                code="HC-BRW-001",
                level="error",
                message="Browser availability probe failed.",
                detail=detail,
                fatal=False,
            )
        )
    return issues


def run_startup_health_checks() -> list[HealthIssue]:
    issues: list[HealthIssue] = []
    issues.extend(_check_source_import_path())
    issues.extend(_check_config_path())
    issues.extend(_check_keyring_backend())
    issues.extend(_check_browser_probe())
    return issues
