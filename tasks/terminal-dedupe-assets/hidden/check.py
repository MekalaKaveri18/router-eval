import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "expected.json"), encoding="utf-8") as f:
    expected = json.load(f)
problems = []
present = {}
empty_dirs = []
for root, dirs, files in os.walk("assets"):
    rel_root = root.replace(os.sep, "/")
    if rel_root != "assets" and not dirs and not files:
        empty_dirs.append(rel_root)
    for name in files:
        rel = f"{rel_root}/{name}"
        with open(os.path.join(root, name), "rb") as f:
            present[rel] = hashlib.sha256(f.read()).hexdigest()
if present != expected["survivors"]:
    extra = sorted(set(present) - set(expected["survivors"]))
    missing = sorted(set(expected["survivors"]) - set(present))
    changed = sorted(p for p in set(present) & set(expected["survivors"]) if present[p] != expected["survivors"][p])
    problems.append(f"assets/ content differs. should be gone: {extra} missing: {missing} changed: {changed}")
if empty_dirs:
    problems.append(f"empty folders left: {sorted(empty_dirs)}")
try:
    with open("dupes_removed.txt", encoding="utf-8") as f:
        listed = [l.rstrip("\r") for l in f.read().split("\n") if l.strip()]
    if listed != expected["removed"]:
        problems.append(f"dupes_removed.txt: expected {expected['removed']}, got {listed}")
except FileNotFoundError:
    problems.append("dupes_removed.txt not found")
if not os.path.exists("README.md"):
    problems.append("README.md outside assets/ was removed")
for p in problems:
    print("FAIL:", p)
print("PASS" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
