"""Invoices for business customers."""

VAT = {
    "DE": 0.19,
    "FR": 0.20,
    "NL": 0.21,
    "AT": 0.20,
}


def _discount_for(code, amount):
    if not code:
        return 0
    if code == "FLAT500":
        return amount if amount < 500 else 500
    if code == "SAVE10":
        return amount // 10
    raise ValueError(f"unknown discount code: {code}")


def _vat(net, country):
    if country not in VAT:
        raise ValueError(f"unsupported country: {country}")
    return int(net * VAT[country] + 0.5)


def invoice_total(invoice):
    """invoice: {"lines": [{"desc": str, "qty": int, "unit_cents": int}], "code": str|None, "country": str}"""
    subtotal = 0
    for line in invoice["lines"]:
        if line["qty"] <= 0:
            raise ValueError("quantity must be positive")
        subtotal += line["qty"] * line["unit_cents"]
    discount = _discount_for(invoice.get("code"), subtotal)
    net = subtotal - discount
    vat = _vat(net, invoice["country"])
    return {"subtotal": subtotal, "discount": discount, "vat": vat, "gross": net + vat}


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
