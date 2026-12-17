import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "expected.json"), encoding="utf-8") as f:
    expected = json.load(f)
problems = []
folder = os.path.join("data", "users")
names = sorted(n for n in os.listdir(folder)) if os.path.isdir(folder) else []
want_names = sorted(expected["files"])
if names != want_names:
    extra = sorted(set(names) - set(want_names))
    missing = sorted(set(want_names) - set(names))
    problems.append(f"files in data/users differ. extra: {extra[:10]} missing: {missing[:10]}")
for name in want_names:
    p = os.path.join(folder, name)
    if not os.path.exists(p):
        continue
    try:
        with open(p, encoding="utf-8") as f:
            got = json.load(f)
    except ValueError as e:
        problems.append(f"{name}: not valid JSON ({e})")
        continue
    if got != expected["files"][name]:
        problems.append(f"{name}: expected {expected['files'][name]}, got {got}")
    if len(problems) > 8:
        break
try:
    with open(os.path.join("data", "migration_report.json"), encoding="utf-8") as f:
        report = json.load(f)
    if report != expected["report"]:
        problems.append(f"migration_report.json: expected {expected['report']}, got {report}")
except FileNotFoundError:
    problems.append("data/migration_report.json not found")
except ValueError as e:
    problems.append(f"data/migration_report.json is not valid JSON ({e})")
for p in problems:
    print("FAIL:", p)
print("PASS" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
