import unittest

from ttlcache import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TestBasics(unittest.TestCase):
    def test_get_set(self):
        c = TTLCache(2, 10, clock=FakeClock())
        c.set("a", 1)
        self.assertEqual(c.get("a"), 1)
        self.assertIsNone(c.get("b"))

    def test_evicts_least_recently_used(self):
        c = TTLCache(2, 10, clock=FakeClock())
        c.set("a", 1)
        c.set("b", 2)
        c.get("a")
        c.set("c", 3)
        self.assertEqual(c.keys(), ["a", "c"])

    def test_expiry(self):
        clock = FakeClock()
        c = TTLCache(2, 10, clock=clock)
        c.set("a", 1)
        clock.now = 11
        self.assertIsNone(c.get("a"))
        self.assertEqual(len(c), 0)

    def test_bad_args(self):
        with self.assertRaises(ValueError):
            TTLCache(0, 1)
        with self.assertRaises(ValueError):
            TTLCache(1, 0)


if __name__ == "__main__":
    unittest.main()
