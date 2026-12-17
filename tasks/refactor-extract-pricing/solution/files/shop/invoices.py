"""Invoices for business customers."""
from .pricing import compute_total


def invoice_total(invoice):
    """invoice: {"lines": [{"desc": str, "qty": int, "unit_cents": int}], "code": str|None, "country": str}"""
    t = compute_total([(line["qty"], line["unit_cents"]) for line in invoice["lines"]],
                      invoice.get("code"), invoice["country"])
    return {"subtotal": t.subtotal, "discount": t.discount, "vat": t.tax, "gross": t.total}


def _money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def render_invoice(invoice):
    t = invoice_total(invoice)
    out = []
    for line in invoice["lines"]:
        out.append(f"{line['desc']:<20} {line['qty']:>3} x {_money(line['unit_cents']):>9}")
    out.append(f"{'Subtotal':<30} {_money(t['subtotal']):>9}")
    if t["discount"]:
        out.append(f"{'Discount':<30} -{_money(t['discount']):>8}")
    out.append(f"{'VAT ' + invoice['country']:<30} {_money(t['vat']):>9}")
    out.append(f"{'Total':<30} {_money(t['gross']):>9}")
    return "\n".join(out)
