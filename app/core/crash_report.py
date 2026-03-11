import json
import os
import sys
import threading
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Any

from .logging import get_logger
from .version import APP_NAME, get_app_version

_logger = get_logger(__name__)
_INSTALLED = False


def _base_dir() -> Path:
    appdata = os.getenv("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def _crash_dir() -> Path:
    path = _base_dir() / "logs" / "crashes"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _short_traceback(tb: TracebackType | None, max_lines: int = 25) -> str:
    lines = traceback.format_tb(tb) if tb else []
    if len(lines) <= max_lines:
        return "".join(lines)
    keep = lines[:max_lines]
    omitted = len(lines) - max_lines
    keep.append(f"... ({omitted} frame(s) omitted)\n")
    return "".join(keep)


def write_crash_report(
    exc_type: type[BaseException],
    exc: BaseException,
    tb: TracebackType | None,
    *,
    context: str = "unhandled",
    thread_name: str = "main",
) -> Path:
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    crash_id = f"{ts}_{uuid.uuid4().hex[:8]}"
    payload: dict[str, Any] = {
        "crash_id": crash_id,
        "timestamp_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "app_version": get_app_version(),
        "python_version": sys.version,
        "context": context,
        "thread_name": thread_name,
        "error_type": exc_type.__name__,
        "error_message": str(exc),
        "traceback_short": _short_traceback(tb),
    }
    path = _crash_dir() / f"crash_{crash_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return path


def _log_crash(
    exc_type: type[BaseException],
    exc: BaseException,
    tb: TracebackType | None,
    *,
    context: str,
    thread_name: str,
) -> None:
    try:
        path = write_crash_report(
            exc_type,
            exc,
            tb,
            context=context,
            thread_name=thread_name,
        )
        _logger.error(
            "CRASH[%s] thread=%s type=%s msg=%s report=%s",
            context,
            thread_name,
            exc_type.__name__,
            exc,
            path,
        )
    except Exception as write_exc:
        _logger.error(
            "CRASH_REPORT_WRITE_FAILED context=%s thread=%s err=%s",
            context,
            thread_name,
            write_exc,
        )


def install_crash_handlers() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    old_hook = sys.excepthook

    def _main_hook(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        _log_crash(exc_type, exc, tb, context="sys.excepthook", thread_name="main")
        old_hook(exc_type, exc, tb)

    sys.excepthook = _main_hook

    if hasattr(threading, "excepthook"):
        old_thread_hook = threading.excepthook

        def _thread_hook(args: threading.ExceptHookArgs) -> None:
            thread_name = args.thread.name if args.thread else "thread"
            exc_value = (
                args.exc_value if args.exc_value is not None else RuntimeError("unknown error")
            )
            _log_crash(
                args.exc_type,
                exc_value,
                args.exc_traceback,
                context="threading.excepthook",
                thread_name=thread_name,
            )
            old_thread_hook(args)

        threading.excepthook = _thread_hook


def install_tk_crash_handler(root: Any) -> None:
    def _callback_exception(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        _log_crash(exc_type, exc, tb, context="tkinter.callback", thread_name="main")

    root.report_callback_exception = _callback_exception
