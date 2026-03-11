import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from ..core.logging import get_logger

_logger = get_logger(__name__)

_LAUNCH_ARGS = ["--no-sandbox", "--disable-setuid-sandbox"]
_DISCONNECT_MARKERS = (
    "target page, context or browser has been closed",
    "browser has been closed",
    "connection closed",
    "browser disconnected",
    "websocket",
)


def _sync_playwright_factory():
    # Lazy import to reduce startup cost when UI opens.
    from playwright.sync_api import sync_playwright

    return sync_playwright


def _is_bundle_mode() -> bool:
    return bool(getattr(sys, "_MEIPASS", None))


def _dev_has_chromium() -> bool:
    """Check if Playwright-managed Chromium exists in local browsers cache."""
    try:
        import playwright  # noqa

        driver_pkg = Path(playwright.__file__).parent / "driver" / "package"
        matches = (driver_pkg / ".local-browsers").glob("chromium-*/chrome-win/chrome.exe")
        return any(path.is_file() for path in matches)
    except Exception:
        return False


def probe_browser_availability() -> tuple[bool, str]:
    """
    Startup health probe for browser availability.
    Returns:
      (True, "<channel>") on success
      (False, "<reason>") on failure
    """
    errors = []
    try:
        with _sync_playwright_factory()() as play:
            for channel in ("chrome", "msedge"):
                try:
                    browser = play.chromium.launch(
                        channel=channel,
                        headless=True,
                        args=_LAUNCH_ARGS,
                    )
                    browser.close()
                    return True, channel
                except Exception as exc:
                    errors.append(f"{channel}: {exc}")

            if not _is_bundle_mode() and _dev_has_chromium():
                try:
                    browser = play.chromium.launch(headless=True, args=_LAUNCH_ARGS)
                    browser.close()
                    return True, "chromium"
                except Exception as exc:
                    errors.append(f"chromium: {exc}")
    except Exception as exc:
        return False, f"playwright init failed: {exc}"

    return False, "; ".join(errors[-2:]) if errors else "no browser channel available"


class PlaywrightApp:
    def __init__(self, set_status: Callable[[str], None]):
        self.set_status = set_status
        self.browser: Any = None
        self.context: Any = None
        self.page: Any = None
        self.play: Any = None

        self.last_channel = ""
        self.last_headless = False

        self._configure_browser_path()

    @staticmethod
    def is_disconnect_error(exc: Exception) -> bool:
        msg = str(exc).lower()
        return any(marker in msg for marker in _DISCONNECT_MARKERS)

    def _configure_browser_path(self):
        """
        Bundle mode:
          - Use packaged ms-playwright only if folder exists.
        Dev mode:
          - Let Playwright use default system/browser discovery.
        """
        if _is_bundle_mode():
            bundled = os.path.join(str(getattr(sys, "_MEIPASS", "")), "ms-playwright")
            if os.path.exists(bundled):
                os.environ["PLAYWRIGHT_BROWSERS_PATH"] = bundled
            else:
                os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)
            return

        os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)

    def _auto_install_chromium(self) -> None:
        try:
            self.set_status("⬇️ Dang tai Chromium cho Playwright (DEV)...")
            subprocess.run(
                [sys.executable, "-m", "playwright", "install", "chromium"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.set_status("✅ Da cai Chromium cho Playwright.")
        except Exception as exc:
            self.set_status(f"⚠️ Khong cai duoc Chromium tu dong: {exc}")
            _logger.warning("Auto-install Chromium failed: %s", exc)

    def _ensure_playwright_started(self) -> None:
        if not self.play:
            self.play = _sync_playwright_factory()().start()

    def _launch_browser(self, headless: bool) -> tuple[Any, str]:
        launch_errors = []

        for channel, label in (
            ("chrome", "Google Chrome"),
            ("msedge", "Microsoft Edge"),
        ):
            try:
                self.set_status(f"🔎 Thu mo {label} (he thong)...")
                browser = self.play.chromium.launch(
                    channel=channel,
                    headless=headless,
                    args=_LAUNCH_ARGS,
                )
                return browser, channel
            except Exception as exc:
                launch_errors.append(f"{channel}: {exc}")

        if not _is_bundle_mode():
            try:
                if not _dev_has_chromium():
                    self._auto_install_chromium()
                self.set_status("🔎 Thu Chromium mac dinh (DEV)...")
                browser = self.play.chromium.launch(headless=headless, args=_LAUNCH_ARGS)
                return browser, "chromium"
            except Exception as exc:
                launch_errors.append(f"chromium: {exc}")

        detail = "; ".join(launch_errors[-2:]) if launch_errors else "unknown launch error"
        raise RuntimeError(
            f"Khong mo duoc Chrome/Edge. Vui long cai Google Chrome Stable. ({detail})"
        )

    def start_browser(self, headless: bool = False):
        self.last_headless = bool(headless)
        self._ensure_playwright_started()

        if self.browser and self.browser.is_connected():
            if not self.page or self.page.is_closed():
                self.context = self.context or self.browser.new_context()
                self.page = self.context.new_page()
            return self.page

        self.browser, self.last_channel = self._launch_browser(headless=bool(headless))
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        return self.page

    def _reset_handles(self):
        try:
            if self.context:
                self.context.close()
        except Exception as exc:
            _logger.warning("Context close failed: %s", exc)

        try:
            if self.browser:
                self.browser.close()
        except Exception as exc:
            _logger.warning("Browser close failed: %s", exc)

        try:
            if self.play:
                self.play.stop()
        except Exception as exc:
            _logger.warning("Playwright stop failed: %s", exc)

        self.browser = None
        self.context = None
        self.page = None
        self.play = None

    def recover_connection(self, headless=None) -> bool:
        """
        Reconnect browser one time after an explicit disconnect.
        Returns True when a fresh page is ready.
        """
        target_headless = self.last_headless if headless is None else bool(headless)
        self.set_status("⚠️ Mat ket noi browser, dang thu ket noi lai 1 lan...")
        self._reset_handles()

        try:
            self.start_browser(headless=target_headless)
            self.set_status("✅ Da ket noi lai browser.")
            return True
        except Exception as exc:
            self.set_status(f"❌ Ket noi lai browser that bai: {exc}")
            _logger.exception("Browser reconnect failed: %s", exc)
            return False

    def close(self):
        try:
            self._reset_handles()
            self.set_status("✅ Da dong Playwright browser")
        except Exception as exc:
            self.set_status(f"⚠️ Loi khi dong Playwright: {exc}")
