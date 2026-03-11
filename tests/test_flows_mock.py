import os
import tempfile
import unittest
from unittest.mock import patch

from app.automation import flows


class _FakeApp:
    def __init__(self, upload_path=""):
        self.uploaded_file_path = upload_path
        self.statuses = []

    def set_status(self, msg):
        self.statuses.append(msg)


class _FakeNumberInput:
    def __init__(self, value="1"):
        self._value = value
        self.filled = None

    def input_value(self):
        return self._value

    def fill(self, value):
        self.filled = value


class _FakeFileInput:
    def __init__(self):
        self.path = ""

    def set_input_files(self, path):
        self.path = path

    def evaluate(self, _script):
        return 1 if self.path else 0


class _FakeRowForFill:
    def __init__(self):
        self.so_ban = _FakeNumberInput("3")
        self.so_trang = _FakeNumberInput("")

    def query_selector_all(self, selector):
        if selector == "input[type='number']":
            return [self.so_ban, self.so_trang]
        return []


class _FakeRowForUpload:
    def __init__(self):
        self.file_input = _FakeFileInput()

    def query_selector(self, selector):
        if selector == "input[type='file']":
            return self.file_input
        return None


class _FakePageForFill:
    def __init__(self):
        self.row = _FakeRowForFill()

    def wait_for_selector(self, _selector, timeout=0):
        return self.row


class _FakePageForUpload:
    def __init__(self):
        self.row = _FakeRowForUpload()

    def wait_for_selector(self, _selector, timeout=0):
        return self.row


class _FakeRowsLocator:
    def __init__(self, page):
        self.page = page

    def count(self):
        idx = min(self.page.calls, len(self.page.row_counts) - 1)
        self.page.calls += 1
        return self.page.row_counts[idx]


class _FakePageForSearch:
    def __init__(self, row_counts, body_text=""):
        self.row_counts = row_counts
        self.body_text = body_text
        self.calls = 0

    def locator(self, selector):
        if selector == "//mat-row":
            return _FakeRowsLocator(self)
        raise AssertionError(f"Unexpected locator selector: {selector}")

    def evaluate(self, _script):
        return self.body_text

    def wait_for_timeout(self, _ms):
        return None


class _FakeStatusLocator:
    def __init__(self, page):
        self.page = page

    def inner_text(self, timeout=0):
        idx = min(self.page.idx, len(self.page.statuses) - 1)
        self.page.idx += 1
        return self.page.statuses[idx]


class _FakePageForStatus:
    def __init__(self, statuses):
        self.statuses = statuses
        self.idx = 0

    def locator(self, _selector):
        return _FakeStatusLocator(self)


class _FakePageForSettle:
    def __init__(self, fail_count=0):
        self.fail_count = fail_count
        self.calls = 0
        self.waits = []

    def wait_for_load_state(self, _state, timeout=0):
        self.calls += 1
        if self.calls <= self.fail_count:
            raise RuntimeError("not ready")
        return None

    def wait_for_timeout(self, ms):
        self.waits.append(ms)


class FlowMockTests(unittest.TestCase):
    def test_wait_search_results_until_rows_exist(self):
        page = _FakePageForSearch([0, 0, 2], body_text="")
        with patch("app.automation.flows.wait_idle", lambda _page, timeout=0: None):
            rows = flows._wait_search_results(page, timeout_ms=1000, poll_ms=1)
        self.assertEqual(rows, 2)

    def test_wait_search_results_no_data(self):
        page = _FakePageForSearch([0, 0, 0], body_text="khong co du lieu")
        with patch("app.automation.flows.wait_idle", lambda _page, timeout=0: None):
            rows = flows._wait_search_results(page, timeout_ms=1000, poll_ms=1)
        self.assertEqual(rows, 0)

    def test_fill_pages_for_stt_2(self):
        app = _FakeApp()
        page = _FakePageForFill()
        ok = flows._fill_pages_for_stt_2(page, app, tien=12000)
        self.assertTrue(ok)
        self.assertEqual(page.row.so_trang.filled, "2")

    def test_upload_file_for_stt_2(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
            tmp_file = f.name

        try:
            app = _FakeApp(upload_path=tmp_file)
            page = _FakePageForUpload()
            with patch("app.automation.flows.wait_idle", lambda _page, timeout=0: None):
                ok = flows._upload_file_for_stt_2(page, app)
            self.assertTrue(ok)
            self.assertEqual(page.row.file_input.path, tmp_file)
        finally:
            if os.path.exists(tmp_file):
                os.remove(tmp_file)

    def test_upload_file_for_stt_2_missing_file(self):
        app = _FakeApp(upload_path="C:/not-found.pdf")
        page = _FakePageForUpload()
        with (
            patch("app.automation.flows.wait_idle", lambda _page, timeout=0: None),
            patch("app.automation.flows.load_uploaded_file", return_value=""),
        ):
            ok = flows._upload_file_for_stt_2(page, app)
        self.assertFalse(ok)

    def test_wait_status_contains_true(self):
        page = _FakePageForStatus(["dang xu ly", "hoan tat"])
        with patch("app.automation.flows._wait_settle", lambda _page, timeout_ms=0: True):
            ok = flows._wait_status_contains(
                page,
                status_selector="//span[@id='status']",
                expected_tokens=["hoan tat"],
                timeout_ms=400,
                poll_ms=10,
            )
        self.assertTrue(ok)

    def test_wait_settle_returns_true_when_network_idle(self):
        page = _FakePageForSettle(fail_count=1)
        with (
            patch("app.automation.flows.wait_idle", lambda _page, timeout=0: None),
            patch("app.automation.flows.micro_pause", lambda _page, min_ms=0, max_ms=0: None),
        ):
            ok = flows._wait_settle(page, timeout_ms=400)
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
