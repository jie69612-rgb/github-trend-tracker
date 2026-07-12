"""Rate limiter with token bucket + exponential backoff + jitter."""
import time, random, functools
from loguru import logger

class RateLimiter:
    def __init__(self, max_calls: int, period: float = 1.0):
        self.max_calls = max_calls; self.period = period
        self._tokens = max_calls; self._last_refill = time.time()
    def acquire(self) -> bool:
        now = time.time(); elapsed = now - self._last_refill
        self._tokens = min(self.max_calls, self._tokens + elapsed * (self.max_calls / self.period))
        self._last_refill = now
        if self._tokens >= 1: self._tokens -= 1; return True
        wait = (1 - self._tokens) * (self.period / self.max_calls)
        time.sleep(wait); self._tokens = 0; self._last_refill = time.time()
        return True

def retry_on_limit(max_retries=3, base_wait=2):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try: return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1: raise
                    wait = base_wait ** attempt + random.uniform(0, 1)
                    logger.warning(f"Retry {attempt+1}/{max_retries} after {wait:.1f}s: {e}")
                    time.sleep(wait)
            return None
        return wrapper
    return decorator
