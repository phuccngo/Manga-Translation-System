"""Async token bucket that keeps requests under MangaDex rate limits.

MangaDex limits requests per IP address (about 5 requests per second for the API as a
whole, 40 per minute for ``/at-home/server``). The client never tries to get around these
limits (CLAUDE.md invariant 10): it waits for a token before each request and stops sending
when the server says the quota is used up.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable

Clock = Callable[[], float]
"""Monotonic clock in seconds."""

Sleep = Callable[[float], Awaitable[None]]
"""Coroutine that waits the given number of seconds."""

_EPSILON = 1e-9
"""Float tolerance: a token short by less than this counts as whole. Without it a wait of
a few nanoseconds can be lost in ``now + delay`` and the waiter would loop forever."""


class TokenBucket:
    """Allows ``rate`` requests per second on average, with bursts of up to ``capacity``.

    Waiters are served one at a time in arrival order: the lock is held while waiting, so a
    request that arrives later never takes a token before an earlier one.
    """

    def __init__(
        self,
        rate: float,
        capacity: float,
        *,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        if rate <= 0:
            raise ValueError(f"rate must be positive, got {rate}")
        if capacity < 1:
            raise ValueError(f"capacity must be at least 1, got {capacity}")
        self._rate = rate
        self._capacity = capacity
        self._clock = clock
        self._sleep = sleep
        self._tokens = capacity
        self._updated = clock()
        self._paused_until = self._updated
        self._lock = asyncio.Lock()

    @property
    def rate(self) -> float:
        return self._rate

    async def acquire(self) -> float:
        """Wait until a request may be sent and take one token. Returns the seconds waited."""
        waited = 0.0
        async with self._lock:
            while True:
                now = self._clock()
                self._refill(now)
                delay = self._paused_until - now
                if delay <= _EPSILON:
                    if self._tokens >= 1 - _EPSILON:
                        self._tokens = max(0.0, self._tokens - 1)
                        return waited
                    delay = (1 - self._tokens) / self._rate
                await self._sleep(delay)
                waited += delay

    def pause(self, seconds: float) -> None:
        """Send nothing for ``seconds`` from now (server asked to wait, or retry backoff).

        A shorter pause never shortens one already in force. The bucket is emptied and
        does not refill during the pause, so requests resume at the normal rate instead of
        in a burst.
        """
        if seconds <= 0:
            return
        now = self._clock()
        self._paused_until = max(self._paused_until, now + seconds)
        self._tokens = 0.0
        self._updated = max(self._updated, self._paused_until)

    def _refill(self, now: float) -> None:
        elapsed = now - self._updated
        if elapsed > 0:
            self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
            self._updated = now
