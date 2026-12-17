"""Splitting an invoice total between cost centers."""
from .split import split_amount


def allocate(total_cents, centers):
    """centers: dict of cost center name -> weight. Returns dict name -> cents."""
    names = sorted(centers)
    shares = split_amount(total_cents, [centers[n] for n in names])
    return dict(zip(names, shares))
