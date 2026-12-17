"""Pricing shared by orders and invoices: discounts, tax rates, tax rounding."""
from dataclasses import dataclass

TAX_RATES = {"DE": 0.19, "FR": 0.20, "NL": 0.21, "AT": 0.20}


@dataclass(frozen=True)
class Totals:
    subtotal: int
    discount: int
    tax: int
    total: int


def _discount(subtotal, code):
    if not code:
        return 0
    if code == "SAVE10":
        return subtotal // 10
    if code == "FLAT500":
        return min(500, subtotal)
    raise ValueError(f"unknown discount code: {code}")


def _tax(amount, country):
    if country not in TAX_RATES:
        raise ValueError(f"unsupported country: {country}")
    return int(amount * TAX_RATES[country] + 0.5)


def compute_total(lines, discount_code, country):
    """lines: [(quantity, unit_price_cents), ...]"""
    subtotal = 0
    for qty, unit in lines:
        if qty <= 0:
            raise ValueError("quantity must be positive")
        subtotal += qty * unit
    discount = _discount(subtotal, discount_code)
    taxable = subtotal - discount
    tax = _tax(taxable, country)
    return Totals(subtotal, discount, tax, taxable + tax)
