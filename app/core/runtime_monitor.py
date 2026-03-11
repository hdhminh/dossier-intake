import os
import sys
from dataclasses import dataclass
from typing import Any, Callable

from .logging import get_logger

_logger = get_logger(__name__)


def current_memory_mb() -> float | None:
    """
    Return current process memory usage in MB.
    """
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                    ("PrivateUsage", ctypes.c_size_t),
                ]

            counters = PROCESS_MEMORY_COUNTERS_EX()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
            get_mem = ctypes.windll.psapi.GetProcessMemoryInfo
            proc = ctypes.windll.kernel32.GetCurrentProcess()
            if get_mem(proc, ctypes.byref(counters), counters.cb):
                return round(counters.WorkingSetSize / (1024 * 1024), 2)
            return None

        import resource

        getrusage: Callable[[Any], Any] | None = getattr(resource, "getrusage", None)
        usage_self = getattr(resource, "RUSAGE_SELF", None)
        if getrusage is None or usage_self is None:
            return None
        rss = getrusage(usage_self).ru_maxrss
        if sys.platform == "darwin":
            return round(rss / (1024 * 1024), 2)
        return round(rss / 1024, 2)
    except Exception:
        return None


@dataclass
class BatchMemoryTracker:
    warn_threshold_mb: float = 900.0
    sample_every_items: int = 5
    _sample_count: int = 0

    def sample(self, tag: str, processed_items: int, remaining_items: int):
        self._sample_count += 1
        if processed_items <= 0:
            return
        if (processed_items % self.sample_every_items) != 0:
            return

        mem_mb = current_memory_mb()
        if mem_mb is None:
            return

        level = _logger.warning if mem_mb >= self.warn_threshold_mb else _logger.info
        level(
            "MEM[%s] processed=%s remaining=%s rss_mb=%.2f",
            tag,
            processed_items,
            remaining_items,
            mem_mb,
        )
