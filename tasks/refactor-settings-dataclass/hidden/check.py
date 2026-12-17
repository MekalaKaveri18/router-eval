"""Refactor check for the settings dataclass.

behavior:  for many raw configs, parse_config raises the same errors as the original, and
           build_url / retry_delays / describe give the same output. Also load_config works.
structure: Settings is a frozen dataclass with the requested fields, parse_config returns it,
           and svc/app.py no longer subscripts or .get()s the config.
"""
import argparse
import ast
import dataclasses
import importlib
import importlib.util
import json
import os
import random
import tempfile
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())
FIELDS = ["host", "port", "use_tls", "timeout", "retries", "backoff", "tags"]


def load_original():
    mods = {}
    for name in ("config", "app"):
        spec = importlib.util.spec_from_file_location(f"orig_{name}", os.path.join(HERE, "original", f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mods[name] = mod
    return mods["config"], mods["app"]


def outputs(config_mod, app_mod, raw):
    try:
        cfg = config_mod.parse_config(raw)
    except Exception as e:
        return ("err", type(e).__name__, str(e))
    try:
        return ("ok", app_mod.build_url(cfg), app_mod.build_url(cfg, "v1/items"),
                app_mod.retry_delays(cfg), app_mod.describe(cfg))
    except Exception as e:
        return ("app-err", type(e).__name__, str(e))


def random_raw(rng):
    choices = {
        "host": ["localhost", "api.example.eu", "", 5],
        "port": [80, 443, 8080, 1, 65535, 0, 70000, "80", True],
        "use_tls": [True, False, "yes", 1],
        "timeout": [5, 0.25, 3, 0, -1, 2.5],
        "retries": [0, 1, 3, 6, -1, 2.0, False],
        "backoff": [0, 0.5, 1, 1.5, -0.1],
        "tags": [[], ["b", "a"], ["prod"], "prod", [1]],
    }
    raw = {}
    for k, vals in choices.items():
        if rng.random() < 0.5:
            raw[k] = rng.choice(vals)
    if rng.random() < 0.05:
        raw["colour"] = "blue"
    return raw


def behavior():
    import subprocess
    problems = []
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        problems.append("tests fail:\n" + (r.stdout + r.stderr)[-2000:])
    o_config, o_app = load_original()
    try:
        n_config = importlib.import_module("svc.config")
        n_app = importlib.import_module("svc.app")
    except Exception as e:
        return problems + [f"cannot import svc modules: {type(e).__name__}: {e}"]
    rng = random.Random(5)
    for _ in range(700):
        raw = random_raw(rng)
        want = outputs(o_config, o_app, json.loads(json.dumps(raw)))
        got = outputs(n_config, n_app, json.loads(json.dumps(raw)))
        if want != got:
            problems.append(f"config {raw!r}: expected {want!r}, got {got!r}")
            if len(problems) > 5:
                return problems
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump({"host": "x.eu", "port": 9000, "tags": ["t"]}, f)
    try:
        if n_app.describe(n_config.load_config(path)) != o_app.describe(o_config.load_config(path)):
            problems.append("load_config + describe differs from the original")
    except Exception as e:
        problems.append(f"load_config failed: {type(e).__name__}: {e}")
    finally:
        os.remove(path)
    return problems


def structure():
    problems = []
    try:
        config = importlib.import_module("svc.config")
    except Exception as e:
        return [f"cannot import svc.config: {type(e).__name__}: {e}"]
    S = getattr(config, "Settings", None)
    if S is None or not dataclasses.is_dataclass(S):
        return ["svc.config.Settings is missing or not a dataclass"]
    if not S.__dataclass_params__.frozen:
        problems.append("Settings is not frozen")
    names = [f.name for f in dataclasses.fields(S)]
    if sorted(names) != sorted(FIELDS):
        problems.append(f"Settings fields are {names}, expected {FIELDS}")
    try:
        cfg = config.parse_config({"tags": ["b", "a"]})
        if not isinstance(cfg, S):
            problems.append(f"parse_config returns {type(cfg).__name__}, not Settings")
        elif not isinstance(cfg.tags, tuple):
            problems.append("Settings.tags is not a tuple")
        else:
            try:
                cfg.port = 1
                problems.append("Settings instance can be modified")
            except dataclasses.FrozenInstanceError:
                pass
    except Exception as e:
        problems.append(f"parse_config raised {type(e).__name__}: {e}")
    with open(os.path.join("svc", "app.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
            problems.append(f"svc/app.py still indexes with a string key (line {node.lineno})")
            break
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "cfg"):
            problems.append(f"svc/app.py still calls cfg.get (line {node.lineno})")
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
