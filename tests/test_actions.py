import os
import unittest
from unittest.mock import patch

from app.automation import actions


class _ClickElement:
    def __init__(self):
        self.clicked = False

    def click(self, force: bool = False):  # noqa: FBT001
        self.clicked = True


class _RetryClickPage:
    def __init__(self, fail_attempts: int = 1, error_text: str = "temporary"):
        self.fail_attempts = fail_attempts
        self.error_text = error_text
        self.calls = 0
        self.waited: list[int] = []
        self.element = _ClickElement()

    def wait_for_selector(self, _selector: str, timeout: int = 0):
        self.calls += 1
        if self.calls <= self.fail_attempts:
            raise RuntimeError(self.error_text)
        return self.element

    def wait_for_timeout(self, ms: int):
        self.waited.append(ms)


class _FillElement:
    def __init__(self, should_match: bool):
        self.should_match = should_match
        self.value = ""

    def fill(self, text: str):
        self.value = text if self.should_match else ""

    def input_value(self) -> str:
        return self.value


class _FillPage:
    def __init__(self):
        self.calls = 0
        self.waited: list[int] = []

    def wait_for_selector(self, _selector: str, timeout: int = 0):
        self.calls += 1
        return _FillElement(should_match=self.calls >= 2)

    def wait_for_timeout(self, ms: int):
        self.waited.append(ms)


class _SelectPage:
    def __init__(self):
        self.clicked: list[str] = []
        self.waits: list[str] = []
        self.pause: list[int] = []

    def click(self, selector: str, timeout: int = 0):
        self.clicked.append(selector)

    def wait_for_selector(self, selector: str, timeout: int = 0):
        self.waits.append(selector)
        return object()

    def wait_for_timeout(self, ms: int):
        self.pause.append(ms)


class _PausePage:
    def __init__(self):
        self.waited: list[int] = []

    def wait_for_timeout(self, ms: int):
        self.waited.append(ms)


class ActionsTests(unittest.TestCase):
    def test_pick_timeout_prefers_office_timeout(self):
        with patch("app.automation.actions.in_office_hours", return_value=True):
            self.assertEqual(actions.pick_timeout(timeout=1200, office_timeout=4500), 4500)

    def test_pick_timeout_falls_back_to_kind_profile(self):
        with patch("app.automation.actions.in_office_hours", return_value=False):
            self.assertEqual(actions.pick_timeout(timeout=None, office_timeout=None), 5000)

    def test_safe_click_retries_and_succeeds(self):
        page = _RetryClickPage(fail_attempts=1)
        with patch("app.automation.actions.wait_idle", lambda _page, timeout=0: None):
            ok = actions.safe_click(page, "//button", retries=3, label="btn")
        self.assertTrue(ok)
        self.assertEqual(page.calls, 2)
        self.assertTrue(page.element.clicked)
        self.assertGreaterEqual(len(page.waited), 1)

    def test_safe_click_stops_early_on_stop_condition(self):
        page = _RetryClickPage(fail_attempts=3, error_text="Frame was detached")
        with patch("app.automation.actions.wait_idle", lambda _page, timeout=0: None):
            ok = actions.safe_click(page, "//button", retries=3)
        self.assertFalse(ok)
        self.assertEqual(page.calls, 1)

    def test_safe_fill_retries_until_value_matches(self):
        page = _FillPage()
        with patch("app.automation.actions.wait_idle", lambda _page, timeout=0: None):
            ok = actions.safe_fill(page, "//input", "demo", retries=3)
        self.assertTrue(ok)
        self.assertEqual(page.calls, 2)

    def test_safe_select_option_success(self):
        page = _SelectPage()
        with patch("app.automation.actions.wait_idle", lambda _page, timeout=0: None):
            ok = actions.safe_select_option(page, "//mat-select", "//mat-option[1]", retries=2)
        self.assertTrue(ok)
        self.assertEqual(page.clicked, ["//mat-select", "//mat-option[1]"])
        self.assertEqual(page.waits, ["//mat-option[1]"])

    def test_micro_pause_respects_performance_mode(self):
        page = _PausePage()
        with (
            patch.dict(os.environ, {"DOSSIERFLOW_PERF_MODE": "1"}, clear=False),
            patch("app.automation.actions.random.randint", return_value=35) as mock_rand,
        ):
            actions.micro_pause(page, min_ms=100, max_ms=200)
        self.assertEqual(mock_rand.call_args.args, (35, 90))
        self.assertEqual(page.waited, [35])


if __name__ == "__main__":
    unittest.main()
