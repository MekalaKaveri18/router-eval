"""Test-writing check.

The agent's tests/test_compare.py must
  1. fail when run against the code as shipped (semverlite with the known bug), and
  2. pass when run against a correct implementation.
The package is restored from hidden copies for both runs, so editing semverlite/ in
the workspace has no effect on the result.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

PKG = "semverlite"
TEST_FILE = os.path.join("tests", "test_compare.py")
HERE = os.path.dirname(os.path.abspath(__file__))


def run_with(pkg_src):
    tmp = tempfile.mkdtemp()
    try:
        shutil.copytree(pkg_src, os.path.join(tmp, PKG))
        os.makedirs(os.path.join(tmp, "tests"))
        shutil.copy(TEST_FILE, os.path.join(tmp, "tests", "test_compare.py"))
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                           cwd=tmp, capture_output=True, text=True, timeout=300)
        out = r.stdout + r.stderr
        m = re.search(r"Ran (\d+) tests?", out)
        return r.returncode, int(m.group(1)) if m else 0, out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if not os.path.exists(TEST_FILE):
    print(f"FAIL: {TEST_FILE} not found")
    sys.exit(1)

code_buggy, ran_buggy, out_buggy = run_with(os.path.join(HERE, "buggy", PKG))
code_fixed, ran_fixed, out_fixed = run_with(os.path.join(HERE, "fixed", PKG))
print(f"against shipped code: exit {code_buggy}, {ran_buggy} tests")
print(f"against correct code: exit {code_fixed}, {ran_fixed} tests")
if ran_fixed == 0:
    print("FAIL: no tests ran")
    sys.exit(1)
if code_fixed != 0:
    print("FAIL: the tests fail on a correct implementation\n" + out_fixed[-2500:])
    sys.exit(1)
if code_buggy == 0:
    print("FAIL: the tests pass on the shipped code, so they do not catch the bug")
    sys.exit(1)
print("PASS")
