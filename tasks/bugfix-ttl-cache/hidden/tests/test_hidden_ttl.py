import unittest

from ttlcache import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TestReportedBugs(unittest.TestCase):
    def test_overwrite_counts_as_use(self):
        c = TTLCache(2, 100, clock=FakeClock())
        c.set("a", 1)
        c.set("b", 2)
        c.set("a", 10)
        c.set("c", 3)
        self.assertEqual(c.keys(), ["a", "c"])
        self.assertEqual(c.get("a"), 10)

    def test_overwrite_refreshes_ttl(self):
        clock = FakeClock()
        c = TTLCache(2, 10, clock=clock)
        c.set("a", 1)
        clock.now = 8
        c.set("a", 2)
        clock.now = 15
        self.assertEqual(c.get("a"), 2)

    def test_expiry_is_inclusive(self):
        clock = FakeClock()
        c = TTLCache(2, 10, clock=clock)
        c.set("a", 1)
        clock.now = 9.999
        self.assertEqual(c.get("a"), 1)
        clock.now = 10
        self.assertIsNone(c.get("a"))

    def test_expired_not_counted_in_len_at_boundary(self):
        clock = FakeClock()
        c = TTLCache(3, 5, clock=clock)
        c.set("a", 1)
        clock.now = 5
        self.assertEqual(len(c), 0)
        self.assertNotIn("a", c)

    def test_contains_does_not_change_order(self):
        c = TTLCache(2, 100, clock=FakeClock())
        c.set("a", 1)
        c.set("b", 2)
        self.assertIn("a", c)
        c.set("c", 3)
        self.assertEqual(c.keys(), ["b", "c"])

    def test_contains_false_for_missing_and_expired(self):
        clock = FakeClock()
        c = TTLCache(2, 1, clock=clock)
        self.assertNotIn("x", c)
        c.set("x", None)
        self.assertIn("x", c)
        clock.now = 1
        self.assertNotIn("x", c)

    def test_none_value_is_a_real_value(self):
        c = TTLCache(1, 10, clock=FakeClock())
        c.set("k", None)
        self.assertIn("k", c)
        self.assertEqual(c.get("k", "default"), None)

    def test_full_cache_with_expired_entries_keeps_live_ones(self):
        clock = FakeClock()
        c = TTLCache(2, 10, clock=clock)
        c.set("old", 1)
        clock.now = 5
        c.set("live", 2)
        clock.now = 10
        c.set("new", 3)
        self.assertEqual(c.keys(), ["live", "new"])


if __name__ == "__main__":
    unittest.main()
