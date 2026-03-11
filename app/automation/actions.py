import os
import random
from datetime import datetime

from ..core.logging import get_logger
from .retry_policy import DEFAULT_RETRY_POLICY, RetryPolicy
from .timeouts import get_timeout_ms

_logger = get_logger(__name__)


def _is_perf_mode() -> bool:
    raw = (
        os.getenv("DOSSIERFLOW_PERF_MODE")
        or os.getenv("TIEPNHAN_PERF_MODE")
        or ""
    ).strip().lower()
    return raw in {"1", "true", "yes", "on"}


def micro_pause(page, min_ms=140, max_ms=260):
    if _is_perf_mode():
        min_ms = max(10, int(min_ms * 0.35))
        max_ms = max(min_ms + 10, int(max_ms * 0.45))
    page.wait_for_timeout(random.randint(min_ms, max_ms))


def _retry_pause(page, attempt_idx: int, policy: RetryPolicy = DEFAULT_RETRY_POLICY):
    """Adaptive retry pause: wait UI idle + exponential backoff + jitter."""
    try:
        wait_idle(page, timeout=min(700 + attempt_idx * 250, 1800))
    except Exception:
        pass

    delay = policy.delay_ms(attempt_idx)
    if _is_perf_mode():
        delay = max(70, int(delay * 0.55))
    page.wait_for_timeout(delay)


def _should_stop_retry(exc: Exception) -> bool:
    msg = str(exc).lower()
    stop_markers = (
        "execution context was destroyed",
        "strict mode violation",
        "not attached to the dom",
        "frame was detached",
    )
    return any(marker in msg for marker in stop_markers)


def wait_idle(page, timeout=1500):
    """Wait for common overlays/spinners to disappear. Never hard-fail."""
    try:
        page.locator("div.cdk-overlay-backdrop").first.wait_for(state="hidden", timeout=timeout)
    except Exception:
        pass
    try:
        page.locator("mat-progress-bar, .mat-progress-spinner, .spinner").first.wait_for(
            state="hidden", timeout=timeout
        )
    except Exception:
        pass


def ensure_row_ready(page, idx: int, timeout=1200) -> bool:
    """Bring row into viewport and verify first cell text is stable."""
    try:
        row = page.locator(f"(//mat-row)[{idx}]")
        row.scroll_into_view_if_needed(timeout=timeout)
        cell = page.locator(f"(//mat-row)[{idx}]//mat-cell[1]")
        t1 = cell.inner_text(timeout=timeout)
        page.wait_for_timeout(140)
        t2 = cell.inner_text(timeout=timeout)
        return t1 == t2
    except Exception:
        return False


def in_office_hours():
    now = datetime.now().hour
    return 8 <= now < 17


def pick_timeout(timeout=None, office_timeout=None, default_kind="interaction"):
    if in_office_hours() and office_timeout:
        return office_timeout
    if timeout is not None:
        return timeout
    return get_timeout_ms(default_kind)


def safe_click(
    page,
    selector,
    check_after=None,
    retries=3,
    timeout=None,
    office_timeout=None,
    label=None,
    force=False,
):
    """Click an element safely with retry policy."""
    policy = RetryPolicy(max_attempts=max(1, int(retries)))

    for i in range(policy.max_attempts):
        try:
            t = pick_timeout(timeout, office_timeout, default_kind="interaction")
            el = page.wait_for_selector(selector, timeout=t)
            el.click(force=force)
            if check_after:
                page.wait_for_selector(check_after, timeout=t)
            _logger.info("[DEBUG] Click thanh cong %s", label or selector)
            return True
        except Exception as exc:
            _logger.info(
                "[DEBUG] Click %s loi lan %s/%s: %s",
                label or selector,
                i + 1,
                policy.max_attempts,
                exc,
            )
            if _should_stop_retry(exc) or i >= policy.max_attempts - 1:
                break
            _retry_pause(page, i, policy=policy)

    return False


def safe_fill(page, selector, text, retries=3, timeout=None, office_timeout=None, label=None):
    """Fill input safely with retry policy and value verification."""
    policy = RetryPolicy(max_attempts=max(1, int(retries)))

    for i in range(policy.max_attempts):
        try:
            t = pick_timeout(timeout, office_timeout, default_kind="interaction")
            el = page.wait_for_selector(selector, timeout=t)
            el.fill(str(text))
            val = el.input_value()
            if val.strip() == str(text).strip():
                _logger.info("[DEBUG] Fill %s = %s", label or selector, text)
                return True
            _logger.info("[DEBUG] Gia tri chua khop sau fill: %s", val)
        except Exception as exc:
            _logger.info(
                "[DEBUG] Fill %s loi lan %s/%s: %s",
                label or selector,
                i + 1,
                policy.max_attempts,
                exc,
            )
            if _should_stop_retry(exc) or i >= policy.max_attempts - 1:
                break
            _retry_pause(page, i, policy=policy)

    return False


def safe_select_option(
    page,
    select_locator,
    option_locator,
    retries=3,
    office_timeout=None,
    timeout=None,
    label=None,
):
    """Open mat-select and choose one option safely with retry policy."""
    policy = RetryPolicy(max_attempts=max(1, int(retries)))

    for i in range(policy.max_attempts):
        try:
            t = pick_timeout(timeout, office_timeout, default_kind="dialog")
            page.click(select_locator, timeout=t)
            page.wait_for_selector(option_locator, timeout=t)
            page.click(option_locator, timeout=t)
            _logger.info("[DEBUG] Da chon option %s", label or option_locator)
            return True
        except Exception as exc:
            _logger.info(
                "[DEBUG] Chon option %s loi lan %s/%s: %s",
                label or option_locator,
                i + 1,
                policy.max_attempts,
                exc,
            )
            if _should_stop_retry(exc) or i >= policy.max_attempts - 1:
                break
            _retry_pause(page, i, policy=policy)

    return False


def select_mat_option_infinite_precise(
    page,
    select_xpath: str,
    target_text: str,
    label: str = "",
    max_scrolls: int = 24,
    step_wait_ms: int = 200,
):
    """
    Select one option from a mat-select using infinite scroll.
    """
    try:
        sel = page.locator(select_xpath).first
        sel.locator(".//div[contains(@class,'mat-select-trigger')]").click()

        select_id = sel.get_attribute("id")
        panel_id = sel.get_attribute("aria-owns") or sel.get_attribute("aria-controls")
        if panel_id:
            panel = page.locator(f"//div[@id='{panel_id}']")
        elif select_id:
            panel = page.locator(f"//div[@id='{select_id}-panel']")
        else:
            panel = page.locator(
                "//div[contains(@class,'cdk-overlay-pane')]"
                "//div[contains(@class,'mat-select-panel') and not(contains(@class,'-wrap'))]"
            ).last

        panel.wait_for(state="visible", timeout=get_timeout_ms("dialog"))
        try:
            panel.locator(".//div[contains(@class,'ng-animating')]").wait_for(
                state="detached",
                timeout=1500,
            )
        except Exception:
            pass

        prev_cnt = -1
        for _ in range(max_scrolls):
            opt = panel.locator(f".//mat-option//*[normalize-space()='{target_text}']").first
            if opt.count() > 0:
                opt.scroll_into_view_if_needed()
                opt.click()
                return True

            try:
                sp = panel.locator(".//mat-progress-spinner")
                sp.wait_for(state="detached", timeout=500)
            except Exception:
                pass

            panel.evaluate("el => { el.scrollTop = el.scrollHeight }")
            page.wait_for_timeout(step_wait_ms)

            try:
                cnt = panel.locator(".//mat-option").count()
                if cnt == prev_cnt:
                    page.keyboard.press("End")
                    page.wait_for_timeout(step_wait_ms)
                prev_cnt = cnt
            except Exception:
                pass

        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return False

    except Exception as exc:
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        _logger.info("[DEBUG] select_mat_option_infinite_precise loi (%s): %s", label, exc)
        return False
