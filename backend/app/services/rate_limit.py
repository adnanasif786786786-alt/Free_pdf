"""Per-client sliding-window rate limiter (in process).

Good for a single API process. Behind several API replicas, put the limit in
the reverse proxy or swap this for a Redis-backed limiter with the same API.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

from app.core.errors import AppError


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


class SlidingWindowLimiter:
    def __init__(
        self,
        limit: int,
        window_seconds: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = 10_000,
        message: str = "Too many uploads in a short time. Please wait {wait} seconds and try again.",
    ) -> None:
        self.message = message
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self.max_clients = max_clients
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, client: str) -> None:
        """Record one hit for ``client`` or raise ``RateLimitedError``."""
        now = self.clock()
        with self._lock:
            hits = self._hits.setdefault(client, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                wait = max(1, int(hits[0] + self.window - now) + 1)
                raise RateLimitedError(self.message.format(wait=wait, minutes=max(1, wait // 60)))
            hits.append(now)
            if len(self._hits) > self.max_clients:
                self._evict(now)

    def _evict(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - self.window]:
            del self._hits[key]
