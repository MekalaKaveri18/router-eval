import itertools
import random
import unittest
from fractions import Fraction

from ledger.invoice import allocate
from ledger.split import split_amount


def expected(total, weights):
    sign = -1 if total < 0 else 1
    amt = abs(total)
    fw = [Fraction(w) for w in weights]
    tw = sum(fw)
    exact = [amt * w / tw for w in fw]
    base = [int(e) for e in exact]
    left = amt - sum(base)
    order = sorted(range(len(fw)), key=lambda i: (-(exact[i] - base[i]), i))
    for i in order[:left]:
        base[i] += 1
    return [sign * b for b in base]


class TestDocumentedRules(unittest.TestCase):
    def test_ticket_example(self):
        self.assertEqual(split_amount(1000, [1, 1, 1]), [334, 333, 333])

    def test_ties_go_to_earlier_party(self):
        self.assertEqual(split_amount(2, [1, 1, 1]), [1, 1, 0])
        self.assertEqual(split_amount(5, [1, 1, 1, 1]), [2, 1, 1, 1])

    def test_largest_remainder_wins(self):
        # exact shares 1.4, 3.6 -> floor 1, 3 -> one cent left -> goes to 3.6
        self.assertEqual(split_amount(5, [7, 18]), [1, 4])

    def test_refund(self):
        self.assertEqual(split_amount(-1000, [1, 1, 1]), [-334, -333, -333])
        self.assertEqual(split_amount(-5, [7, 18]), [-1, -4])

    def test_zero_total(self):
        self.assertEqual(split_amount(0, [1, 2]), [0, 0])

    def test_zero_weight_party_gets_nothing(self):
        self.assertEqual(split_amount(10, [0, 1, 2]), [0, 3, 7])

    def test_negative_weight_raises(self):
        with self.assertRaises(ValueError):
            split_amount(100, [1, -1, 1])
        with self.assertRaises(ValueError):
            split_amount(100, [-1])

    def test_float_weights(self):
        self.assertEqual(split_amount(100, [0.5, 0.25, 0.25]), [50, 25, 25])
        self.assertEqual(split_amount(101, [0.5, 0.25, 0.25]), [51, 25, 25])

    def test_large_amount_exact(self):
        total = 10**15 + 7
        shares = split_amount(total, [1, 1, 1])
        self.assertEqual(sum(shares), total)
        self.assertEqual(shares, expected(total, [1, 1, 1]))

    def test_ints_returned(self):
        for s in split_amount(1000, [1, 2, 3]):
            self.assertIs(type(s), int)

    def test_random_against_rules(self):
        rng = random.Random(1234)
        for _ in range(500):
            n = rng.randint(1, 7)
            weights = [rng.randint(0, 20) for _ in range(n)]
            if sum(weights) == 0:
                weights[0] = 1
            total = rng.randint(-100000, 100000)
            got = split_amount(total, weights)
            self.assertEqual(got, expected(total, weights), (total, weights))
            self.assertEqual(sum(got), total)

    def test_allocate_keeps_total(self):
        alloc = allocate(1000, {"a": 1, "b": 1, "c": 1})
        self.assertEqual(sum(alloc.values()), 1000)
        self.assertEqual(alloc, {"a": 334, "b": 333, "c": 333})


if __name__ == "__main__":
    unittest.main()
