import re
from typing import Any

from ..core.logging import get_logger

_logger = get_logger(__name__)
ParsedRow = dict[str, Any]


def _to_int_money(value: Any) -> int:
    """
    Convert money-like text to integer VND.
    Supported examples: 20.000, 2,000, 2000, 20k, 20 000.
    """
    if value is None:
        return 0

    raw = str(value).strip().lower()
    if not raw:
        return 0

    # Keep only digits + separators + optional 'k' suffix marker.
    text = re.sub(r"[^0-9k.,\s]", "", raw).replace(" ", "")
    if not text:
        return 0

    if text.endswith("k"):
        base = text[:-1].replace(".", "").replace(",", "")
        return int(base) * 1000 if base.isdigit() else 0

    normalized = text.replace(".", "").replace(",", "")
    return int(normalized) if normalized.isdigit() else 0


def to_int_safe(value: Any) -> int:
    if isinstance(value, (int, float)):
        return int(value)
    only_digits = re.sub(r"[^\d]", "", str(value))
    return int(only_digits) if only_digits else 0


def to_calculate_money(tien_val: int, so_ban_val: int) -> int:
    if so_ban_val <= 0:
        raise ValueError("So ban phai > 0")
    don_gia = tien_val // so_ban_val
    if don_gia == 2000:
        return 1
    if don_gia == 4000:
        return 2
    return 2 + (don_gia - 4000) // 1000


def parse_money_quick(s: str) -> int:
    """
    '2' -> 2000, '16' -> 16000
    '21000' -> 21000, '21.000' -> 21000, '4k' -> 4000
    Always returns int; invalid input returns 0.
    """
    val = _to_int_money(s)
    if val <= 0:
        return 0
    return val * 1000 if val < 100 else val


def parse_pasted_line(line: str) -> ParsedRow:
    if not line or not line.strip():
        raise ValueError("Dong rong.")

    src = line.strip().replace("\t", "  ")
    head_tail = re.split(r"\s{3,}", src, maxsplit=1)
    if len(head_tail) < 2:
        head_tail = re.split(r"\s{2,}", src)
        if len(head_tail) < 5:
            raise ValueError("Dong dan thieu cot (khong tim thay moc truoc gia tien).")
        head = "  ".join(head_tail[:4])
        tail = head_tail[4]
    else:
        head, tail = head_tail[0], head_tail[1]

    cols = re.split(r"\s{2,}", head)
    if len(cols) != 4:
        raise ValueError(f"Dong dan thieu cot: can 4 cot dau, nhan {len(cols)} ({cols}).")

    fullname, giay_to, cccd_dob, so_ban_str = [c.strip() for c in cols]
    gia_str = tail.strip()

    if "-" not in cccd_dob:
        raise ValueError("Cot CCCD-ngay phai co dang 'CCCD-dd/mm'.")
    cccd, dob_dm = [x.strip() for x in cccd_dob.split("-", 1)]

    try:
        so_ban = int(so_ban_str)
    except ValueError as exc:
        raise ValueError(f"So ban khong hop le: '{so_ban_str}'") from exc

    don_gia = _to_int_money(gia_str)
    if don_gia <= 0:
        raise ValueError(f"Don gia khong hop le: '{gia_str}'")

    return {
        "fullname": fullname,
        "giay_to": giay_to,
        "cccd": cccd,
        "dob_dm": dob_dm,
        "so_ban": so_ban,
        "don_gia": don_gia,
    }


def _split_cells(line: str) -> list[str]:
    """
    Split up to 5 cells: fullname | paper | cccd-dob | quantity | price.
    """
    raw = (line or "").rstrip()
    if not raw.strip():
        return ["", "", "", "", ""]

    if "\t" in raw:
        # Keep leading empty tab cell so parser can inherit previous fullname.
        parts = [c.strip() for c in raw.split("\t")]
    else:
        parts = [c.strip() for c in re.split(r"\s{2,}", raw.strip())]

    while len(parts) < 5:
        parts.append("")
    return parts[:5]


def parse_pasted_block(text: str) -> list[ParsedRow]:
    """
    Parse many lines for direct intake tab.
    Returns list of dict keys: fullname, giay_to, cccd_dm, so_ban, don_gia.
    """
    rows = []
    last_name, last_cccd = "", ""

    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue

        c0, c1, c2, c3, c4 = _split_cells(line)
        name = c0.strip() or last_name
        giay = c1.strip()
        cccd = c2.strip() or last_cccd
        qty = c3.strip()
        price_raw = c4.strip()

        if not name or not cccd or not giay:
            raise ValueError(f"Dong thieu du lieu bat buoc: {raw}")

        try:
            so_ban = int(qty or "1")
        except ValueError as exc:
            raise ValueError(f"So ban khong hop le o dong: {raw}") from exc
        if so_ban <= 0:
            raise ValueError(f"So ban phai > 0 o dong: {raw}")

        don_gia = parse_money_quick(price_raw)
        if don_gia <= 0:
            raise ValueError(f"Don gia khong hop le o dong: {raw}")

        rows.append(
            {
                "fullname": name,
                "giay_to": giay,
                "cccd_dm": cccd,
                "so_ban": so_ban,
                "don_gia": don_gia,
            }
        )
        last_name, last_cccd = name, cccd

    if not rows:
        _logger.info("No pasted rows to parse.")
        return []
    return rows


def parse_online_block(text: str) -> list[ParsedRow]:
    """
    Parser for online intake tab.
    Expected columns: fullname | paper | cccd-dob(blank) | quantity | money
    """
    if not text:
        return []

    rows = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue

        if "\t" in line or "|" in line:
            parts = re.split(r"\s*\|\s*|\t", line)
        else:
            parts = re.split(r"\s{2,}", line)

        if len(parts) == 4:
            parts.insert(2, "")

        while len(parts) < 5:
            parts.append("")

        fullname = parts[0].strip()
        giay_to = parts[1].strip()
        cccd_dm = parts[2].strip()
        so_ban_s = parts[3].strip()
        don_gia_s = parts[4].strip()

        if not fullname or not giay_to:
            raise ValueError(f"Dong {idx}: Thieu Ho ten/Loai giay to -> {line}")
        if cccd_dm:
            raise ValueError(f"Dong {idx}: Cot CCCD-ngay sinh phai de trong -> {line}")

        try:
            so_ban = int(so_ban_s or "0")
        except ValueError as exc:
            raise ValueError(f"Dong {idx}: So ban khong hop le -> {line}") from exc
        if so_ban <= 0:
            raise ValueError(f"Dong {idx}: So ban phai > 0 -> {line}")

        don_gia = parse_money_quick(don_gia_s) if don_gia_s else 0
        if don_gia <= 0:
            raise ValueError(f"Dong {idx}: So tien phai > 0 -> {line}")

        rows.append(
            {
                "fullname": fullname,
                "giay_to": giay_to,
                "cccd_dm": "",
                "so_ban": so_ban,
                "don_gia": don_gia,
                "chuky": True,
            }
        )
    return rows


def parse_return_block(text: str, debug: bool = False) -> list[ParsedRow]:
    """
    Parser for return tab.
    Input columns:
    fullname | paper | quantity | money | [CK]
    """
    if not text:
        return []

    rows = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue

        if debug:
            _logger.info("[RETURN] Line %s: %r", idx, line)

        if "\t" in line or "|" in line:
            parts = re.split(r"\s*\|\s*|\t+", line)
        else:
            parts = re.split(r"\s{2,}", line)

        parts = [p.strip() for p in parts if p.strip()]
        while len(parts) < 5:
            parts.append("")
        if len(parts) > 5:
            parts = parts[:5]

        fullname, giay_to, so_ban_s, don_gia_s, ck_s = parts

        if debug:
            _logger.info("[RETURN] split=%s", parts)

        if not fullname or not giay_to:
            raise ValueError(f"Dong {idx}: Thieu Ho ten hoac Giay to -> {line}")

        try:
            so_ban = int(so_ban_s or "0")
        except ValueError as exc:
            raise ValueError(f"Dong {idx}: So ban khong hop le -> {line}") from exc
        if so_ban <= 0:
            raise ValueError(f"Dong {idx}: So ban phai > 0 -> {line}")

        don_gia = parse_money_quick(don_gia_s)
        if don_gia <= 0:
            raise ValueError(f"Dong {idx}: So tien phai > 0 -> {line}")

        ck = bool(ck_s and ("ck" in ck_s.lower() or "chuyen" in ck_s.lower()))
        rows.append(
            {
                "fullname": fullname,
                "giay_to": giay_to,
                "cccd_dm": "",
                "so_ban": so_ban,
                "don_gia": don_gia,
                "ck": ck,
            }
        )
    return rows
