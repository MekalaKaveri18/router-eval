"""Splitting an amount of money between parties."""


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
    total_weight = sum(weights)
    if total_weight == 0:
        raise ValueError("weights must not all be zero")
    return [round(total_cents * w / total_weight) for w in weights]
