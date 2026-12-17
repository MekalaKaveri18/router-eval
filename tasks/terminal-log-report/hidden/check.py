import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
problems = []


def norm(text):
    return [line.rstrip("\r") for line in text.strip("\n").split("\n")]


try:
    with open(os.path.join("report", "errors_by_path.tsv"), encoding="utf-8") as f:
        got = norm(f.read())
    with open(os.path.join(HERE, "expected_errors_by_path.tsv"), encoding="utf-8") as f:
        want = norm(f.read())
    if got != want:
        problems.append("errors_by_path.tsv differs.\nexpected:\n" + "\n".join(want) + "\ngot:\n" + "\n".join(got[:30]))
except FileNotFoundError:
    problems.append("report/errors_by_path.tsv not found")

try:
    with open(os.path.join("report", "skipped.txt"), encoding="utf-8") as f:
        got_skip = f.read().strip()
    with open(os.path.join(HERE, "expected_skipped.txt"), encoding="utf-8") as f:
        want_skip = f.read().strip()
    if got_skip != want_skip:
        problems.append(f"skipped.txt: expected {want_skip}, got {got_skip!r}")
except FileNotFoundError:
    problems.append("report/skipped.txt not found")

names = sorted(os.listdir("logs")) if os.path.isdir("logs") else []
if names != ["README.txt", "access.log", "access.log.1", "access.log.2.gz", "access.log.3.gz"]:
    problems.append(f"logs/ was changed: {names}")

for p in problems:
    print("FAIL:", p)
print("PASS" if not problems else f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
