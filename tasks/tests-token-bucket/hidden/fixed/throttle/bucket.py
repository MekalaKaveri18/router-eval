"""Token bucket rate limiter."""
import time


class TokenBucket:
    """A token bucket.

    - The bucket starts full, holding `capacity` tokens.
    - Tokens are added continuously at `rate` tokens per second.
    - The bucket never holds more than `capacity` tokens, however long it sits idle.
    - try_acquire(n=1) takes n tokens and returns True if at least n are available;
      otherwise it takes nothing and returns False.
    - n must be an int between 1 and capacity; anything else raises ValueError.
    - available() returns the current number of tokens (a float).
    - If the clock goes backwards, no tokens are added and nothing breaks.
    - rate and capacity must be positive; otherwise ValueError.
    - clock is injectable for tests; it returns seconds as a float.
    """

    def __init__(self, rate, capacity, clock=time.monotonic):
        if rate <= 0 or capacity <= 0:
            raise ValueError("rate and capacity must be positive")
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._tokens = float(capacity)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        elapsed = now - self._last
        if elapsed > 0:
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
            self._last = now

    def available(self):
        self._refill()
        return self._tokens

    def try_acquire(self, n=1):
        if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > self.capacity:
            raise ValueError("n must be an int between 1 and capacity")
        self._refill()
        if self._tokens >= n:
            self._tokens -= n
            return True
        return False
