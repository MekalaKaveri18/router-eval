"""Splitting an amount of money between parties."""
from fractions import Fraction


def split_amount(total_cents, weights):
    """Split total_cents (an int) between parties in proportion to weights.

    Rules:
    - The result has one int per weight, and sum(result) == total_cents, always.
    - Each share is the exact proportional share rounded down, or that plus one cent.
    - Cents left over after rounding down go one each to the parties with the largest
      fractional remainder. Ties go to the party that comes first in the list.
    - Weights must be non-negative numbers and must not all be zero; otherwise
      ValueError. An empty weights list is also a ValueError.
    - A negative total (a refund) is split as if it were positive, then every share
      is negated. So split_amount(-1000, [1, 1, 1]) == [-334, -333, -333].
    """
    if not weights:
        raise ValueError("weights must not be empty")
    if any(w < 0 for w in weights):
        raise ValueError("weights must be non-negative")
    fw = [Fraction(w) for w in weights]
    total_weight = sum(fw)
    if total_weight == 0:
        raise ValueError("weights must not all be zero")
    sign = -1 if total_cents < 0 else 1
    amount = abs(total_cents)
    exact = [amount * w / total_weight for w in fw]
    shares = [int(e) for e in exact]
    left = amount - sum(shares)
    order = sorted(range(len(fw)), key=lambda i: (-(exact[i] - shares[i]), i))
    for i in order[:left]:
        shares[i] += 1
    return [sign * s for s in shares]
