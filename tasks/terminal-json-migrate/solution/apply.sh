python - <<'PY'
import json, os
folder = "data/users"
recs = []
for name in sorted(os.listdir(folder)):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        recs.append((name, json.load(f)))
groups = {}
for name, v in recs:
    groups.setdefault(v["Email"].strip().lower(), []).append((name, v))
removed, kept = [], 0
for email, group in groups.items():
    group.sort(key=lambda nv: nv[1]["updated_at"], reverse=True)
    (name, v), rest = group[0], group[1:]
    parts = v["full_name"].split()
    v2 = {"schema": 2, "id": v["id"], "first_name": parts[0], "last_name": " ".join(parts[1:]),
          "email": email, "signup_date": v["signup"][:10],
          "tags": sorted({t.strip() for t in v["tags"].split(",") if t.strip()})}
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump(v2, f, indent=2)
    kept += 1
    for rname, rv in rest:
        os.remove(os.path.join(folder, rname))
        removed.append(rv["id"])
with open("data/migration_report.json", "w", encoding="utf-8") as f:
    json.dump({"migrated": kept, "removed_duplicates": sorted(removed)}, f)
PY
