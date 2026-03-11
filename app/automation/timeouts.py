TIMEOUT_PROFILES_MS = {
    "navigation": 30000,
    "interaction": 5000,
    "dialog": 7000,
    "upload": 12000,
    "search": 10000,
}


def get_timeout_ms(kind: str, fallback: int = 5000) -> int:
    return int(TIMEOUT_PROFILES_MS.get(kind, fallback))
