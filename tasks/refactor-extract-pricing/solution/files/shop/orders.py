"""Order totals for the web shop."""
from .pricing import compute_total


def order_total(order):
    """order: {"items": [(sku, qty, unit_cents), ...], "discount_code": str|None, "country": str}"""
    t = compute_total([(qty, unit) for _sku, qty, unit in order["items"]],
                      order.get("discount_code"), order["country"])
    return {"subtotal": t.subtotal, "discount": t.discount, "tax": t.tax, "total": t.total}
