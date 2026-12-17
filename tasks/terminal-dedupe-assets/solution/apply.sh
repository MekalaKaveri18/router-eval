python - <<'PY'
import hashlib, os
groups = {}
for root, dirs, files in os.walk("assets"):
    for name in files:
        rel = root.replace(os.sep, "/") + "/" + name
        with open(rel, "rb") as f:
            groups.setdefault(hashlib.sha256(f.read()).hexdigest(), []).append(rel)
removed = []
for paths in groups.values():
    paths.sort()
    for p in paths[1:]:
        os.remove(p)
        removed.append(p)
for root, dirs, files in os.walk("assets", topdown=False):
    if root != "assets" and not os.listdir(root):
        os.rmdir(root)
with open("dupes_removed.txt", "w", newline="\n") as f:
    f.write("".join(p + "\n" for p in sorted(removed)))
PY
