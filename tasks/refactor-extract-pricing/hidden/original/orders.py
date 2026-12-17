"""Order totals for the web shop."""

TAX_RATES = {"DE": 0.19, "FR": 0.20, "NL": 0.21, "AT": 0.20}


def _apply_discount(subtotal, code):
    if not code:
        return 0
    if code == "SAVE10":
        return subtotal // 10
    if code == "FLAT500":
        return min(500, subtotal)
    raise ValueError(f"unknown discount code: {code}")


def _tax(amount, country):
    try:
        rate = TAX_RATES[country]
    except KeyError:
        raise ValueError(f"unsupported country: {country}") from None
    return int(amount * rate + 0.5)


def order_total(order):
    """order: {"items": [(sku, qty, unit_cents), ...], "discount_code": str|None, "country": str}"""
    subtotal = 0
    for _sku, qty, unit in order["items"]:
        if qty <= 0:
            raise ValueError("quantity must be positive")
        subtotal += qty * unit
    discount = _apply_discount(subtotal, order.get("discount_code"))
    taxable = subtotal - discount
    tax = _tax(taxable, order["country"])
    return {"subtotal": subtotal, "discount": discount, "tax": tax, "total": taxable + tax}
