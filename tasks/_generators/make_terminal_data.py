"""Builds the data and expected results for the three terminal tasks.

Deterministic (fixed seeds, gzip mtime 0). Run from the repo root:
    python tasks/_generators/make_terminal_data.py
"""
import gzip
import hashlib
import json
import random
import shutil
from collections import Counter
from pathlib import Path

TASKS = Path(__file__).resolve().parent.parent


def reset(path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


# ---------------------------------------------------------------- terminal-log-report
def log_report():
    t = TASKS / "terminal-log-report"
    logs = t / "repo" / "logs"
    reset(logs)
    (t / "hidden").mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026)
    paths = ["/", "/api/orders", "/api/orders/export", "/api/users", "/api/users/me", "/login",
             "/static/app.js", "/api/search", "/health", "/api/invoices", "/api/payments/webhook"]
    weights = [5, 9, 2, 6, 4, 3, 8, 5, 6, 3, 2]
    statuses = [200] * 30 + [201, 204, 301, 302, 304, 400, 401, 403, 404, 404, 429, 499,
                             500, 500, 502, 503, 503, 504]
    methods = ["GET"] * 6 + ["POST", "PUT", "DELETE"]
    agents = ["curl/8.5.0", "Mozilla/5.0 (X11; Linux x86_64)", "python-requests/2.32", "Go-http-client/2.0"]
    errors = Counter()
    skipped = 0

    def line(day, i):
        nonlocal skipped
        r = rng.random()
        if r < 0.025:
            skipped += 1
            return rng.choice(["this is not a log line", '{"level":"error","msg":"upstream reset"}',
                               "-- server restarted --", "kernel: TCP: out of memory"])
        p = rng.choices(paths, weights)[0]
        q = rng.choice(["", "", "", f"?id={rng.randint(1, 999)}", f"?q=x&page={rng.randint(1, 9)}"])
        status = rng.choice(statuses)
        ip = f"203.0.113.{rng.randint(1, 254)}"
        ts = f"{day:02d}/Dec/2026:{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d} +0000"
        full = (f'{ip} - - [{ts}] "{rng.choice(methods)} {p}{q} HTTP/1.1" {status} '
                f'{rng.randint(0, 50000)} "-" "{rng.choice(agents)}"')
        if r < 0.04:
            skipped += 1
            return full[: rng.randint(20, full.index('HTTP/1.1"'))]
        if 500 <= status <= 599:
            errors[p] += 1
        return full

    files = {"access.log": 10, "access.log.1": 9, "access.log.2.gz": 8, "access.log.3.gz": 7}
    for name, day in files.items():
        lines = [line(day, i) for i in range(rng.randint(350, 500))]
        for _ in range(3):
            lines.insert(rng.randint(0, len(lines)), "")
        data = ("\n".join(lines) + "\n").encode()
        if name.endswith(".gz"):
            with open(logs / name, "wb") as f:
                with gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as gz:
                    gz.write(data)
        else:
            (logs / name).write_bytes(data)
    (logs / "README.txt").write_text("Access logs, rotated daily. Older files are gzipped.\n")
    rows = sorted(errors.items(), key=lambda kv: (-kv[1], kv[0]))
    tsv = "path\tcount\n" + "".join(f"{p}\t{c}\n" for p, c in rows)
    (t / "hidden" / "expected_errors_by_path.tsv").write_text(tsv, newline="\n")
    (t / "hidden" / "expected_skipped.txt").write_text(f"{skipped}\n")


# ---------------------------------------------------------------- terminal-json-migrate
FIRST = ["Ada", "Grace", "Alan", "Linus", "Margaret", "Ken", "Barbara", "Edsger", "Frances", "Donald",
         "Radia", "Tim", "Hedy", "Dennis", "Sophie", "Jean", "Anita", "John"]
LAST = ["Lovelace", "Hopper", "Turing", "Torvalds", "Hamilton", "Thompson", "Liskov", "Dijkstra",
        "Allen", "Knuth", "Perlman", "Berners-Lee", "Lamarr", "Ritchie", "Wilson", "Sammet", "Borg"]


def json_migrate():
    t = TASKS / "terminal-json-migrate"
    users = t / "repo" / "data" / "users"
    reset(users)
    (t / "hidden").mkdir(parents=True, exist_ok=True)
    rng = random.Random(99)
    people = []
    next_id = 1001
    for i in range(46):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        if i % 11 == 3:
            full = first                      # single name
        elif i % 7 == 2:
            full = f"{first} van der {last}"  # multi-word last name
        else:
            full = f"{first} {last}"
        email = f"{first}.{last}{i}@example.eu".lower().replace(" ", "")
        people.append((full, email))
    records = []
    for full, email in people:
        records.append(dict(full_name=full, email=email))
    # duplicates: same person, different id, email in different case/spacing
    dup_sources = rng.sample(range(len(records)), 7)
    for k, src in enumerate(dup_sources):
        copies = 2 if k % 3 else 3
        for _ in range(copies - 1):
            records.append(dict(full_name=records[src]["full_name"], email=records[src]["email"]))
    rng.shuffle(records)
    used_times = set()
    out = []
    for rec in records:
        rid = next_id
        next_id += rng.randint(1, 3)
        while True:
            upd = f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00Z"
            if upd not in used_times:
                used_times.add(upd)
                break
        signup = f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z"
        e = rec["email"]
        e_variant = rng.choice([e, e.upper(), f"  {e} ", e.capitalize(), f"{e}\t"])
        tag_pool = ["beta", "newsletter", "admin", "eu", "trial"]
        tags = rng.sample(tag_pool, rng.randint(0, 3))
        tag_str = rng.choice([", ".join(tags), ",".join(tags + tags[:1]), " , ".join(tags) + ",", ""])
        if not tags:
            tag_str = rng.choice(["", " ", ","])
        v1 = {"id": rid, "full_name": rec["full_name"], "Email": e_variant, "signup": signup,
              "updated_at": upd, "tags": tag_str}
        out.append(v1)
        (users / f"user_{rid}.json").write_text(json.dumps(v1, indent=2) + "\n")

    # expected result
    def v2(v):
        parts = v["full_name"].split()
        return {"schema": 2, "id": v["id"], "first_name": parts[0], "last_name": " ".join(parts[1:]),
                "email": v["Email"].strip().lower(), "signup_date": v["signup"][:10],
                "tags": sorted({x.strip() for x in v["tags"].split(",") if x.strip()})}
    by_email = {}
    for v in out:
        by_email.setdefault(v["Email"].strip().lower(), []).append(v)
    keep, removed = [], []
    for group in by_email.values():
        group.sort(key=lambda v: v["updated_at"], reverse=True)
        keep.append(group[0])
        removed += [g["id"] for g in group[1:]]
    expected = {"files": {f"user_{v['id']}.json": v2(v) for v in keep},
                "report": {"migrated": len(keep), "removed_duplicates": sorted(removed)}}
    (t / "hidden" / "expected.json").write_text(json.dumps(expected, indent=1, sort_keys=True))


# ---------------------------------------------------------------- terminal-dedupe-assets
def dedupe_assets():
    t = TASKS / "terminal-dedupe-assets"
    assets = t / "repo" / "assets"
    reset(assets)
    (t / "hidden").mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    dirs = ["img", "img/icons", "img/old", "fonts", "docs", "docs/archive", "misc", "misc/tmp/empty-soon"]
    blobs = [bytes(rng.getrandbits(8) for _ in range(rng.randint(30, 400))) for _ in range(18)]
    files = {}

    def add(rel, data):
        files[rel] = data

    names = ["logo.png", "banner.png", "icon-16.png", "icon-32.png", "font.woff2", "guide.pdf",
             "notes.txt", "data.bin", "photo.jpg", "sprite.png"]
    for i, blob in enumerate(blobs):
        add(f"{rng.choice(dirs[:7])}/{names[i % len(names)].replace('.', f'_{i}.')}", blob)
    # duplicates of some blobs elsewhere, some with the same name in another dir
    for i in (0, 1, 2, 5, 9, 12):
        add(f"img/old/copy_of_{i}.bin", blobs[i])
    add("docs/archive/logo_0.png", blobs[0])
    add("misc/tmp/empty-soon/dup_3.dat", blobs[3])
    add("misc/tmp/empty-soon/dup_3_again.dat", blobs[3])
    # same name, different content: not duplicates
    add("img/readme.txt", b"images\n")
    add("docs/readme.txt", b"documents\n")
    # empty files are byte-identical to each other
    add("img/.keep", b"")
    add("fonts/.keep", b"")
    add("misc/empty.txt", b"")
    # hidden file that duplicates a visible one
    add("misc/.cache_banner", blobs[1])
    for rel, data in files.items():
        p = assets / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (t / "repo" / "README.md").write_text("Static assets for the marketing site.\n")

    groups = {}
    for rel, data in files.items():
        groups.setdefault(hashlib.sha256(data).hexdigest(), []).append("assets/" + rel)
    survivors, removed = {}, []
    for h, paths in groups.items():
        paths.sort()
        survivors[paths[0]] = h
        removed += paths[1:]
    all_dirs = {str(Path(p).parent).replace("\\", "/") for p in survivors}
    expected = {"survivors": survivors, "removed": sorted(removed)}
    (t / "hidden" / "expected.json").write_text(json.dumps(expected, indent=1, sort_keys=True))


if __name__ == "__main__":
    log_report()
    json_migrate()
    dedupe_assets()
    print("terminal task data written")
