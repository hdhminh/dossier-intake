from typing import Any
import unicodedata

from ..domain.parsers import parse_money_quick


def validate_row_dict(mode: str, row: dict[str, Any], idx: int) -> list[str]:
    errors: list[str] = []
    name = str(row.get("fullname", "")).strip()
    giay_to = str(row.get("giay_to", "")).strip()
    cccd = str(row.get("cccd_dm", "")).strip()
    quantity_raw = str(row.get("so_ban", "")).strip()
    price_raw = str(row.get("don_gia", "")).strip()

    if not name:
        errors.append(f"Dong {idx}: thieu Ho ten")
    if not giay_to:
        errors.append(f"Dong {idx}: thieu Giay to")
    if mode == "direct" and not cccd:
        errors.append(f"Dong {idx}: thieu CCCD-ngay sinh")

    try:
        quantity = int(quantity_raw or "0")
        if quantity <= 0:
            errors.append(f"Dong {idx}: So luong phai > 0")
    except Exception:
        errors.append(f"Dong {idx}: So luong khong hop le")

    if parse_money_quick(price_raw) <= 0:
        errors.append(f"Dong {idx}: Gia tien khong hop le")
    return errors


def validate_batch_rows(mode: str, rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return [f"{mode.upper()}: khong co du lieu batch"]
    errors: list[str] = []
    for idx, row in enumerate(rows, start=1):
        errors.extend(validate_row_dict(mode, row, idx))
    return errors


def parse_ck_value(value: Any) -> bool:
    raw = str(value or "").strip().lower()
    normalized = unicodedata.normalize("NFD", raw)
    normalized = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return normalized in {"ck", "true", "1", "chuyen khoan"}
