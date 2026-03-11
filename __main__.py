import importlib.util
import json
import os
import sys
import tkinter as tk
from pathlib import Path


def _force_utf8_startup():
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if not stream:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    if os.name != "nt":
        return

    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleOutputCP(65001)
        kernel32.SetConsoleCP(65001)
    except Exception:
        pass


def _assert_project_source_resolution():
    if getattr(sys, "frozen", False):
        return

    project_root = Path.cwd().resolve()
    expected_app_dir = project_root / "app"
    if not expected_app_dir.is_dir():
        raise SystemExit(f"Missing app directory: {expected_app_dir}")

    spec = importlib.util.find_spec("app")
    if spec is None or not spec.origin:
        raise SystemExit("Cannot resolve app package from current workspace.")

    origin = Path(spec.origin).resolve()
    origin_l = str(origin).lower()
    if ".venv" in origin_l:
        raise SystemExit(
            "Refusing to run because app package resolves inside .venv. "
            "Please run source from project app/ only."
        )


_force_utf8_startup()
_assert_project_source_resolution()

from app.core.healthcheck import run_startup_health_checks
from app.core.logging import get_logger, setup_logging
from app.core.crash_report import install_crash_handlers, install_tk_crash_handler
from app.core.feature_flags import is_feature_enabled
from app.core.config_store import load_config
from app.core.integrity import collect_app_manifest, verify_manifest_signature
from app.core.version import APP_NAME, get_app_version
from app.ui.main_window import AppGUI

setup_logging()
_logger = get_logger(__name__)
install_crash_handlers()


def _write_manifest(path: str, manifest: dict):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)


def _candidate_artifact_paths(base: str, artifact_name: str) -> list[str]:
    return [
        os.path.join(base, "data", artifact_name),
        os.path.join(base, artifact_name),
        os.path.join(base, "keys", artifact_name),
    ]


def _first_existing_path(paths: list[str]) -> str:
    for item in paths:
        if os.path.exists(item):
            return item
    return ""


def _log_health_issues():
    issues = run_startup_health_checks()
    fatal_issues = []
    for issue in issues:
        msg = f"HEALTH[{issue.code}] {issue.message}"
        if issue.detail:
            msg = f"{msg} | {issue.detail}"
        if issue.level.lower() == "error":
            _logger.error(msg)
        else:
            _logger.warning(msg)
        if issue.fatal:
            fatal_issues.append(issue)

    if fatal_issues:
        joined = ", ".join(f"{item.code}" for item in fatal_issues)
        raise SystemExit(f"Startup health check failed: {joined}")


def verify_integrity():
    base = getattr(sys, "_MEIPASS", os.getcwd())
    app_root = os.path.join(base, "app")
    man_path = _first_existing_path(_candidate_artifact_paths(base, "integrity_manifest.json"))
    sig_path = _first_existing_path(_candidate_artifact_paths(base, "integrity_manifest.json.sig"))
    pub_key_path = _first_existing_path(_candidate_artifact_paths(base, "integrity_public.pem"))
    strict_mode = bool(getattr(sys, "frozen", False))
    strict_sig = strict_mode or is_feature_enabled(
        "strict_integrity_signature",
        load_config(),
        default=False,
    )

    if not os.path.isdir(app_root):
        return True

    current = collect_app_manifest(app_root)

    if not man_path:
        if strict_mode:
            raise SystemExit("Integrity manifest missing.")
        man_path = os.path.join(base, "integrity_manifest.json")
        _write_manifest(man_path, current)
        _logger.warning("Integrity manifest missing, auto-generated for dev mode.")
        return True

    try:
        with open(man_path, "r", encoding="utf-8") as f:
            expected = json.load(f)
    except Exception as e:
        if strict_mode:
            raise SystemExit(f"Integrity manifest invalid: {e}")
        _write_manifest(man_path, current)
        _logger.warning("Integrity manifest invalid (%s), refreshed for dev mode.", e)
        return True

    mismatched = None
    for rel, want_hash in expected.items():
        got_hash = current.get(rel)
        if got_hash != want_hash:
            mismatched = rel
            break

    if mismatched:
        if strict_mode:
            raise SystemExit("Integrity check failed at: " + mismatched)
        _write_manifest(man_path, current)
        _logger.warning(
            "Integrity mismatch at %s, manifest refreshed for dev mode.", mismatched
        )
        return True

    if not strict_mode and set(expected.keys()) != set(current.keys()):
        _write_manifest(man_path, current)
        _logger.warning("Integrity file list changed, manifest refreshed for dev mode.")

    if strict_sig:
        ok, detail = verify_manifest_signature(
            manifest_path=man_path,
            signature_path=sig_path,
            public_key_path=pub_key_path,
        )
        if not ok:
            raise SystemExit(f"Integrity signature verification failed: {detail}")
    else:
        if sig_path and pub_key_path:
            ok, detail = verify_manifest_signature(
                manifest_path=man_path,
                signature_path=sig_path,
                public_key_path=pub_key_path,
            )
            if not ok:
                _logger.warning("Integrity signature invalid in non-strict mode: %s", detail)

    return True


_log_health_issues()
verify_integrity()


if __name__ == "__main__":
    _logger.info("Booting %s version=%s", APP_NAME, get_app_version())
    root = tk.Tk()
    install_tk_crash_handler(root)
    AppGUI(root)
    root.mainloop()
