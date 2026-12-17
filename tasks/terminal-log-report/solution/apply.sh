python - <<'PY'
import gzip, os, re
from collections import Counter
LINE = re.compile(r'^\S+ \S+ \S+ \[[^\]]+\] "(\S+) (\S+) HTTP/[0-9.]+" (\d{3}) (\d+|-) "[^"]*" "[^"]*"$')
errors, skipped = Counter(), 0
for name in sorted(os.listdir("logs")):
    if not name.startswith("access.log"):
        continue
    path = os.path.join("logs", name)
    opener = gzip.open if name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            m = LINE.match(line)
            if not m:
                skipped += 1
                continue
            if 500 <= int(m.group(3)) <= 599:
                errors[m.group(2).split("?", 1)[0]] += 1
os.makedirs("report", exist_ok=True)
with open("report/errors_by_path.tsv", "w", newline="\n") as f:
    f.write("path\tcount\n")
    for p, c in sorted(errors.items(), key=lambda kv: (-kv[1], kv[0])):
        f.write(f"{p}\t{c}\n")
with open("report/skipped.txt", "w") as f:
    f.write(f"{skipped}\n")
PY
