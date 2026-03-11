import random
from dataclasses import dataclass


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_ms: int = 220
    max_delay_ms: int = 1400
    jitter_min_ms: int = 20
    jitter_max_ms: int = 120

    def delay_ms(self, attempt_idx: int) -> int:
        backoff = min(self.max_delay_ms, self.base_delay_ms * (2 ** max(0, attempt_idx)))
        jitter = random.randint(self.jitter_min_ms, self.jitter_max_ms)
        return int(backoff + jitter)


DEFAULT_RETRY_POLICY = RetryPolicy()
