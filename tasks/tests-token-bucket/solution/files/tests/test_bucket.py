import unittest

from throttle import TokenBucket


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


class TestTokenBucket(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.b = TokenBucket(rate=2, capacity=5, clock=self.clock)

    def test_starts_full(self):
        self.assertEqual(self.b.available(), 5)

    def test_acquire_and_refill(self):
        self.assertTrue(self.b.try_acquire(5))
        self.assertFalse(self.b.try_acquire())
        self.clock.t += 0.5
        self.assertTrue(self.b.try_acquire())
        self.assertFalse(self.b.try_acquire())

    def test_failed_acquire_takes_nothing(self):
        self.b.try_acquire(4)
        self.assertFalse(self.b.try_acquire(2))
        self.assertEqual(self.b.available(), 1)

    def test_never_exceeds_capacity(self):
        self.clock.t += 1000
        self.assertEqual(self.b.available(), 5)
        self.b.try_acquire(5)
        self.clock.t += 10
        self.assertEqual(self.b.available(), 5)

    def test_clock_backwards(self):
        self.b.try_acquire(5)
        self.clock.t -= 10
        self.assertEqual(self.b.available(), 0)

    def test_bad_n(self):
        for n in (0, -1, 6, 1.5, True):
            with self.assertRaises(ValueError):
                self.b.try_acquire(n)

    def test_bad_args(self):
        with self.assertRaises(ValueError):
            TokenBucket(0, 1)
        with self.assertRaises(ValueError):
            TokenBucket(1, 0)


if __name__ == "__main__":
    unittest.main()
