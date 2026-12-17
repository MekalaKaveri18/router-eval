"""Refactor check for the exporter registry.

behavior:  existing tests pass; export() matches the original on many inputs, errors included.
structure: EXPORTERS / register_exporter / available_formats exist and work, and export()
           no longer compares fmt against format names.
"""
import argparse
import ast
import importlib
import importlib.util
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())


def outcome(fn, *args):
    try:
        return ("ok", fn(*args))
    except Exception as e:
        return ("err", type(e).__name__, str(e))


def behavior():
    problems = []
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        problems.append("existing tests fail:\n" + (r.stdout + r.stderr)[-2000:])
    spec = importlib.util.spec_from_file_location("orig_export", os.path.join(HERE, "original", "export.py"))
    orig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orig)
    try:
        new = importlib.import_module("reports.export")
    except Exception as e:
        return problems + [f"cannot import reports.export: {type(e).__name__}: {e}"]
    rng = random.Random(11)
    values = [None, 0, 1, -3, 2.5, 1 / 3, "", "plain", "a,b", 'say "x"', "tab\there", "line\nbreak", "pipe|x", True]
    fmts = ["csv", "tsv", "json", "markdown", "CSV", " Markdown ", "xml", "", "md"]
    for _ in range(400):
        keys = rng.sample(["id", "name", "price", "note", "flag"], rng.randint(0, 4))
        rows = [{k: rng.choice(values) for k in keys if rng.random() < 0.85} for _ in range(rng.randint(0, 4))]
        fmt = rng.choice(fmts)
        want, got = outcome(orig.export, rows, fmt), outcome(new.export, rows, fmt)
        if want != got:
            problems.append(f"export({rows!r}, {fmt!r}): expected {want!r}, got {got!r}")
            if len(problems) > 5:
                break
    return problems


def structure():
    problems = []
    try:
        mod = importlib.import_module("reports.export")
    except Exception as e:
        return [f"cannot import reports.export: {type(e).__name__}: {e}"]
    reg = getattr(mod, "EXPORTERS", None)
    if not isinstance(reg, dict):
        return ["reports.export.EXPORTERS missing or not a dict"]
    missing = {"csv", "tsv", "json", "markdown"} - set(reg)
    if missing:
        problems.append(f"EXPORTERS lacks {sorted(missing)}")
    if not all(callable(f) for f in reg.values()):
        problems.append("EXPORTERS has values that are not callable")
    af = getattr(mod, "available_formats", None)
    if not callable(af) or list(af()) != sorted(reg):
        problems.append("available_formats() missing or not the sorted registered names")
    register = getattr(mod, "register_exporter", None)
    if not callable(register):
        problems.append("register_exporter missing")
    else:
        try:
            @register("upper_test_fmt")
            def _upper(rows):
                return "UP"
            if mod.export([{"a": 1}], "upper_test_fmt") != "UP":
                problems.append("export() does not use a newly registered exporter")
        except Exception as e:
            problems.append(f"registering a new exporter failed: {type(e).__name__}: {e}")
        try:
            register("csv")(lambda rows: "")
            problems.append("register_exporter('csv') did not raise ValueError for a duplicate name")
        except ValueError:
            pass
        except Exception as e:
            problems.append(f"duplicate registration raised {type(e).__name__}, not ValueError")
        reg.pop("upper_test_fmt", None)

    with open(os.path.join("reports", "export.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    names = {"csv", "tsv", "json", "markdown"}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "export":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Compare):
                    consts = [c.value for c in [sub.left, *sub.comparators] if isinstance(c, ast.Constant)]
                    if any(c in names for c in consts):
                        problems.append("export() still compares the format against format names")
                        break
                if isinstance(sub, ast.Match):
                    problems.append("export() still switches on the format with match/case")
                    break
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
