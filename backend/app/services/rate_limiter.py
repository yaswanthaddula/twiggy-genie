from collections import defaultdict, deque
from threading import Lock
import time
from fastapi import HTTPException, status

_buckets: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def check_rate_limit(key: str, *, max_requests: int, window_seconds: int) -> None:
    """Enforce a sliding-window rate limit for the given key."""
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        bucket = _buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
            )
        bucket.append(now)


def reset_rate_limiter() -> None:
    """Clear all rate-limiter buckets (used in tests)."""
    with _lock:
        _buckets.clear()
