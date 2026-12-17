"""Refactor check.

behavior:  the existing tests pass, and order_total / invoice_total / render_invoice give
           the same results (and the same errors) as the original code on many inputs.
structure: shop/pricing.py provides TAX_RATES and compute_total returning a dataclass,
           and orders.py / invoices.py use it and no longer carry their own copies.
"""
import argparse
import ast
import dataclasses
import importlib
import importlib.util
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())


def load_original(name):
    spec = importlib.util.spec_from_file_location(f"orig_{name}", os.path.join(HERE, "original", f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def outcome(fn, arg):
    try:
        return ("ok", fn(arg))
    except Exception as e:  # compare type and message
        return ("err", type(e).__name__, str(e))


def behavior():
    problems = []
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        problems.append("existing tests fail:\n" + (r.stdout + r.stderr)[-2000:])

    o_orders, o_inv = load_original("orders"), load_original("invoices")
    try:
        n_orders = importlib.import_module("shop.orders")
        n_inv = importlib.import_module("shop.invoices")
    except Exception as e:
        return problems + [f"cannot import shop modules: {type(e).__name__}: {e}"]

    rng = random.Random(7)
    codes = [None, "", "SAVE10", "FLAT500", "BOGUS"]
    countries = ["DE", "FR", "NL", "AT", "US"]
    for i in range(600):
        n = rng.randint(0, 4)
        qtys = [rng.choice([1, 1, 2, 3, 7, 0, -1]) if i % 9 == 0 else rng.randint(1, 9) for _ in range(n)]
        units = [rng.choice([1, 5, 99, 250, 333, 1999, 4999, 12345]) for _ in range(n)]
        code = rng.choice(codes)
        country = rng.choice(countries) if i % 13 else "US"
        order = {"items": [(f"s{j}", q, u) for j, (q, u) in enumerate(zip(qtys, units))],
                 "discount_code": code, "country": country}
        if rng.random() < 0.2:
            del order["discount_code"]
        inv = {"lines": [{"desc": f"Item {j}", "qty": q, "unit_cents": u} for j, (q, u) in enumerate(zip(qtys, units))],
               "code": code, "country": country}
        for name, a, b, arg in (("order_total", o_orders.order_total, n_orders.order_total, order),
                                ("invoice_total", o_inv.invoice_total, n_inv.invoice_total, inv),
                                ("render_invoice", o_inv.render_invoice, n_inv.render_invoice, inv)):
            want, got = outcome(a, arg), outcome(b, arg)
            if want != got:
                problems.append(f"{name}({arg!r}): expected {want!r}, got {got!r}")
                if len(problems) > 5:
                    return problems
    return problems


def _top_defs(tree):
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
    return names


def _uses_pricing(tree):
    imports = False
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod in ("pricing", "shop.pricing") or (mod == "" and any(a.name == "pricing" for a in node.names)):
                imports = True
        if isinstance(node, ast.Import) and any(a.name == "shop.pricing" for a in node.names):
            imports = True
    calls = any(isinstance(n, ast.Name) and n.id == "compute_total" or
                isinstance(n, ast.Attribute) and n.attr == "compute_total" for n in ast.walk(tree))
    return imports and calls


def _has_rate_table(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            if any(isinstance(k, ast.Constant) and k.value == "DE" for k in node.keys):
                return True
    return False


def structure():
    problems = []
    if not os.path.exists(os.path.join("shop", "pricing.py")):
        return ["shop/pricing.py does not exist"]
    try:
        pricing = importlib.import_module("shop.pricing")
    except Exception as e:
        return [f"cannot import shop.pricing: {type(e).__name__}: {e}"]
    if not isinstance(getattr(pricing, "TAX_RATES", None), dict):
        problems.append("shop.pricing.TAX_RATES missing or not a dict")
    ct = getattr(pricing, "compute_total", None)
    if not callable(ct):
        problems.append("shop.pricing.compute_total missing")
    else:
        try:
            t = ct([(2, 1000)], "SAVE10", "DE")
            if not dataclasses.is_dataclass(t):
                problems.append("compute_total does not return a dataclass")
            elif (t.subtotal, t.discount, t.tax, t.total) != (2000, 200, 342, 2142):
                problems.append(f"compute_total gave {t}")
            t2 = ct([], None, "FR")
            if (t2.subtotal, t2.discount, t2.tax, t2.total) != (0, 0, 0, 0):
                problems.append(f"compute_total on no lines gave {t2}")
        except Exception as e:
            problems.append(f"compute_total raised {type(e).__name__}: {e}")
    removed = {"TAX_RATES", "VAT", "_apply_discount", "_discount_for", "_tax", "_vat"}
    for fname in ("orders.py", "invoices.py"):
        with open(os.path.join("shop", fname), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        left = _top_defs(tree) & removed
        if left:
            problems.append(f"shop/{fname} still defines {sorted(left)}")
        if _has_rate_table(tree):
            problems.append(f"shop/{fname} still has a tax rate table")
        if not _uses_pricing(tree):
            problems.append(f"shop/{fname} does not import and call compute_total from shop.pricing")
    return problems


ap = argparse.ArgumentParser()
ap.add_argument("--part", choices=["behavior", "structure", "all"], default="all")
part = ap.parse_args().part
problems = []
if part in ("behavior", "all"):
    problems += behavior()
if part in ("structure", "all"):
    problems += structure()
for p in problems:
    print("FAIL:", p)
print("PASS" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
