import unittest

from ledger.invoice import allocate
from ledger.split import split_amount


class TestSplit(unittest.TestCase):
    def test_even(self):
        self.assertEqual(split_amount(900, [1, 1, 1]), [300, 300, 300])

    def test_weighted(self):
        self.assertEqual(split_amount(1000, [3, 1]), [750, 250])

    def test_empty(self):
        with self.assertRaises(ValueError):
            split_amount(100, [])

    def test_all_zero(self):
        with self.assertRaises(ValueError):
            split_amount(100, [0, 0])

    def test_allocate(self):
        self.assertEqual(allocate(1000, {"ops": 1, "eng": 3}), {"eng": 750, "ops": 250})


if __name__ == "__main__":
    unittest.main()
