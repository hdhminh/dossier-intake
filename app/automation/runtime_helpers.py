import os
import unicodedata

from ..core.config_store import load_uploaded_file
from ..core.runtime_profile import get_runtime_value
from .actions import safe_click
from .selectors import OPTION_INVOICE_BOOK_FALLBACK

OPT_PROCEDURE_815_FALLBACK = (
    "//mat-option//span[contains(normalize-space(),'Chung thuc ban sao tu ban chinh')]"
    " | "
    "//mat-option//span[contains(normalize-space(),'Certified true copy')]"
)


def xpath_literal(value: str) -> str:
    text = str(value or "")
    if "'" not in text:
        return f"'{text}'"
    if '"' not in text:
        return f'"{text}"'
    parts = text.split("'")
    segments: list[str] = []
    for idx, part in enumerate(parts):
        if part:
            segments.append(f"'{part}'")
        if idx < len(parts) - 1:
            segments.append('"\'"')
    return "concat(" + ", ".join(segments) + ")"


def runtime_procedure_code() -> str:
    return str(get_runtime_value("procedure_code", "")).strip()


def runtime_procedure_keyword() -> str:
    keyword = str(get_runtime_value("procedure_search_keyword", "")).strip()
    if keyword:
        return keyword
    code = runtime_procedure_code()
    if not code:
        return ""
    digits = "".join(ch for ch in code if ch.isdigit())
    if len(digits) >= 3:
        return digits[-3:]
    return ""


def runtime_procedure_option_selectors() -> tuple[str, ...]:
    label_contains = str(get_runtime_value("procedure_option_label_contains", "")).strip()
    if label_contains:
        literal = xpath_literal(label_contains)
        return (
            f"//mat-option//span[contains(normalize-space(), {literal})]",
            OPT_PROCEDURE_815_FALLBACK,
        )
    return (OPT_PROCEDURE_815_FALLBACK,)


def runtime_invoice_option_selector() -> str:
    option_text = str(get_runtime_value("invoice_book_option", "")).strip()
    if option_text:
        literal = xpath_literal(option_text)
        return (
            f"//mat-option//span[normalize-space()={literal}]"
            f" | //mat-option//span[contains(normalize-space(), {literal})]"
        )
    return OPTION_INVOICE_BOOK_FALLBACK


def resolve_upload_file_path(app, fallback_loader=None) -> str:
    """Resolve upload file path from live UI state first, then legacy storage."""
    candidates = []

    for attr in ("uploaded_file_path", "upload_file_path"):
        val = getattr(app, attr, "")
        if isinstance(val, str) and val.strip():
            candidates.append(val.strip())

    for var_name in ("var_file_path_online", "var_file_path"):
        var_obj = getattr(app, var_name, None)
        if var_obj is None:
            continue
        try:
            val = var_obj.get()
        except Exception:
            val = var_obj if isinstance(var_obj, str) else ""
        if isinstance(val, str) and val.strip():
            candidates.append(val.strip())

    bot = getattr(app, "bot", None)
    if bot:
        bot_path = getattr(bot, "uploaded_file_path", "")
        if isinstance(bot_path, str) and bot_path.strip():
            candidates.append(bot_path.strip())

    loader = fallback_loader or load_uploaded_file
    try:
        legacy = loader()
    except Exception:
        legacy = ""
    if isinstance(legacy, str) and legacy.strip():
        candidates.append(legacy.strip())

    for path in candidates:
        if os.path.exists(path):
            return path
    return ""


def status_prefix(prefix: str) -> str:
    prefix = (prefix or "").strip()
    return f"{prefix} " if prefix else ""


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFD", str(text or ""))
    normalized = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return normalized.lower().strip()


def safe_click_any(page, selectors, **kwargs) -> bool:
    for selector in selectors:
        if not selector:
            continue
        if safe_click(page, selector, **kwargs):
            return True
    return False


def count_result_rows(page, result_row_xpath: str) -> int:
    counts = []
    for selector in ("//mat-row", result_row_xpath):
        try:
            counts.append(int(page.locator(selector).count()))
        except Exception:
            continue
    return max(counts) if counts else 0


def row_xpath(index: int, result_row_xpath: str) -> str:
    return f"({result_row_xpath})[{max(1, int(index))}]"


def safe_inner_text(page, selector: str, timeout: int = 1800) -> str:
    try:
        return (page.locator(selector).first.inner_text(timeout=timeout) or "").strip()
    except Exception:
        return ""
