import unittest

from shop.invoices import invoice_total, render_invoice
from shop.orders import order_total


class TestOrders(unittest.TestCase):
    def test_order(self):
        t = order_total({"items": [("a", 2, 1000)], "discount_code": "SAVE10", "country": "DE"})
        self.assertEqual(t, {"subtotal": 2000, "discount": 200, "tax": 342, "total": 2142})

    def test_bad_country(self):
        with self.assertRaises(ValueError):
            order_total({"items": [("a", 1, 100)], "country": "US"})


class TestInvoices(unittest.TestCase):
    def test_invoice(self):
        inv = {"lines": [{"desc": "Consulting", "qty": 3, "unit_cents": 15000}], "code": "FLAT500", "country": "NL"}
        self.assertEqual(invoice_total(inv), {"subtotal": 45000, "discount": 500, "vat": 9345, "gross": 53845})
        self.assertIn("Total", render_invoice(inv))


if __name__ == "__main__":
    unittest.main()
