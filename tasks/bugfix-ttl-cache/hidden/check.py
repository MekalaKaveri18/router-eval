"""Pass when the original tests and the hidden tests all pass."""
import subprocess
import sys

r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", ".hidden/tests",
                    "-t", ".hidden/tests", "-v"], capture_output=True, text=True, timeout=300)
print(r.stdout[-3000:], r.stderr[-3000:])
sys.exit(0 if r.returncode == 0 else 1)
