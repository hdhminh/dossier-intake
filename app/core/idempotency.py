import hashlib
import json
import time
from typing import Any


class IdempotencyGuard:
    def __init__(self, ttl_seconds: int = 600, max_entries: int = 512):
        self.ttl_seconds = max(30, int(ttl_seconds))
        self.max_entries = max(64, int(max_entries))
        self._inflight: dict[str, float] = {}
        self._completed: dict[str, float] = {}

    @staticmethod
    def make_key(namespace: str, payload: Any) -> str:
        try:
            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
        except Exception:
            raw = str(payload)
        digest = hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()
        return f"{namespace}:{digest}"

    def _cleanup(self):
        now = time.time()
        for bucket in (self._inflight, self._completed):
            expired = [k for k, ts in bucket.items() if now - ts > self.ttl_seconds]
            for key in expired:
                bucket.pop(key, None)

        if len(self._completed) > self.max_entries:
            for key, _ in sorted(self._completed.items(), key=lambda kv: kv[1])[
                : len(self._completed) - self.max_entries
            ]:
                self._completed.pop(key, None)

    def acquire(self, key: str) -> bool:
        self._cleanup()
        now = time.time()
        if key in self._inflight:
            return False
        if key in self._completed and (now - self._completed[key]) <= self.ttl_seconds:
            return False
        self._inflight[key] = now
        return True

    def complete(self, key: str, success: bool):
        self._inflight.pop(key, None)
        if success:
            self._completed[key] = time.time()
        else:
            self._completed.pop(key, None)
        self._cleanup()
