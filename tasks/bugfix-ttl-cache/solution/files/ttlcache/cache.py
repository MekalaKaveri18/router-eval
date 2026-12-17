"""A small least-recently-used cache where every entry also has a time to live."""
import time
from collections import OrderedDict

_MISSING = object()


class TTLCache:
    """LRU cache with a per-entry time to live.

    - get() and set() count as a use of the key; the least recently used key is evicted
      first when the cache is full.
    - An entry expires ttl seconds after it was last written.
    - clock is injectable for tests; it must return seconds as a float.
    """

    def __init__(self, maxsize, ttl, clock=time.monotonic):
        if maxsize <= 0:
            raise ValueError("maxsize must be positive")
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data = OrderedDict()  # key -> (value, expires_at)

    def _expired(self, expires_at, now):
        return now >= expires_at

    def get(self, key, default=None):
        item = self._data.get(key, _MISSING)
        if item is _MISSING:
            return default
        value, expires_at = item
        if self._expired(expires_at, self._clock()):
            del self._data[key]
            return default
        self._data.move_to_end(key)
        return value

    def set(self, key, value):
        now = self._clock()
        if key in self._data:
            self._data[key] = (value, now + self.ttl)
            self._data.move_to_end(key)
            return
        self._purge(now)
        if len(self._data) >= self.maxsize:
            self._data.popitem(last=False)
        self._data[key] = (value, now + self.ttl)

    def delete(self, key):
        return self._data.pop(key, _MISSING) is not _MISSING

    def _purge(self, now):
        dead = [k for k, (_, exp) in self._data.items() if self._expired(exp, now)]
        for k in dead:
            del self._data[k]

    def __contains__(self, key):
        item = self._data.get(key, _MISSING)
        if item is _MISSING:
            return False
        if self._expired(item[1], self._clock()):
            del self._data[key]
            return False
        return True

    def __len__(self):
        self._purge(self._clock())
        return len(self._data)

    def keys(self):
        """Live keys, least recently used first."""
        self._purge(self._clock())
        return list(self._data.keys())
