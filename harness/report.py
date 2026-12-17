"""Turns attempt files into labels.jsonl (one row per task x model) and results.md.

Definitions:
- attempt pass rate: passing attempts / attempts
- solved: every attempt passed; failed: none passed; flaky: anything in between
- match set: tasks the reference model solved
- match rate: share of the match set the model also solved
- cost per accepted result: total spend over all attempts / passing attempts
Attempts with status "error" are infrastructure failures (API down, Docker problem).
They are left out of every number and listed separately so they can be rerun.
"""
import json
from collections import defaultdict
from pathlib import Path

from .runner import load_attempts
from .stats import wilson
from .tasks import TASK_TYPES


def build_labels(attempts, reference):
    by = defaultdict(list)
    for a in attempts:
        if a["status"] in ("error", "budget_cap"):
            continue
        by[(a["task_id"], a["model"])].append(a)

    status_of = {}
    rows = []
    for (task_id, model), atts in sorted(by.items()):
        atts.sort(key=lambda a: a["attempt"])
        passes = sum(1 for a in atts if a["passed"])
        status = "solved" if passes == len(atts) else ("failed" if passes == 0 else "flaky")
        status_of[(task_id, model)] = status
        costs = [a["cost_usd"] for a in atts]
        rows.append({
            "task_id": task_id, "task_type": atts[0]["task_type"], "model": model,
            "attempts": len(atts), "pass_count": passes, "status": status,
            "cost_per_attempt_usd": costs, "mean_cost_usd": round(sum(costs) / len(costs), 6),
            "mean_steps": round(sum(a["steps"] for a in atts) / len(atts), 1),
            "attempt_statuses": [a["status"] for a in atts],
        })
    for r in rows:
        ref = status_of.get((r["task_id"], reference))
        if ref is None or ref != "solved":
            r["matches_reference"] = None
        else:
            r["matches_reference"] = r["status"] == "solved"
    return rows


def _pct(x):
    return f"{100 * x:.0f}%"


def _ci(k, n):
    if n == 0:
        return "n=0"
    lo, hi = wilson(k, n)
    return f"{_pct(k / n)} ({_pct(lo)}-{_pct(hi)}, n={n})"


def _table(rows, models):
    lines = ["| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | "
             "Mean $ per attempt | $ per accepted result | Mean steps |",
             "|---|---|---|---|---|---|---|"]
    for m in models:
        rs = [r for r in rows if r["model"] == m]
        if not rs:
            continue
        att = sum(r["attempts"] for r in rs)
        k = sum(r["pass_count"] for r in rs)
        solved = sum(r["status"] == "solved" for r in rs)
        flaky = sum(r["status"] == "flaky" for r in rs)
        failed = sum(r["status"] == "failed" for r in rs)
        in_set = [r for r in rs if r["matches_reference"] is not None]
        matched = sum(1 for r in in_set if r["matches_reference"])
        spend = sum(sum(r["cost_per_attempt_usd"]) for r in rs)
        per_acc = f"${spend / k:.4f}" if k else "no passes"
        steps = sum(r["mean_steps"] * r["attempts"] for r in rs) / att
        lines.append(f"| {m} | {_ci(k, att)} | {solved} / {flaky} / {failed} | {_ci(matched, len(in_set))} | "
                     f"${spend / att:.4f} | {per_acc} | {steps:.1f} |")
    return "\n".join(lines)


def write_report(run_dir, reference, model_order=None):
    run_dir = Path(run_dir)
    attempts = load_attempts(run_dir)
    if not attempts:
        raise SystemExit(f"no attempts found in {run_dir}")
    rows = build_labels(attempts, reference)

    with open(run_dir / "labels.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    present = sorted({r["model"] for r in rows})
    models = [m for m in (model_order or []) if m in present] + [m for m in present if m not in (model_order or [])]
    if reference in models:
        models.remove(reference)
        models.insert(0, reference)
    tasks = sorted({r["task_id"] for r in rows})
    errors = [a for a in attempts if a["status"] in ("error", "budget_cap")]
    total = sum(a["cost_usd"] for a in attempts)
    ledger = run_dir / "spend.json"
    if ledger.exists():
        total = max(total, json.loads(ledger.read_text(encoding="utf-8")).get("spent_usd", 0.0))

    out = [f"# Results: {run_dir.name}", "",
           f"Reference model: **{reference}**. {len(tasks)} tasks, {len(models)} models, "
           f"{sum(r['attempts'] for r in rows)} scored attempts, total spend ${total:.4f}.", "",
           "Match rate = of the tasks the reference solved on every attempt, the share this model also "
           "solved on every attempt. Brackets are 95% Wilson intervals. With this few tasks per type, "
           "read the numbers as directions, not proof.", ""]
    if reference not in models:
        out += ["**The reference model was not run, so match rates are empty.**", ""]

    out += ["## All task types", "", _table(rows, models), ""]
    for t in TASK_TYPES:
        rs = [r for r in rows if r["task_type"] == t]
        if rs:
            n_tasks = len({r["task_id"] for r in rs})
            out += [f"## {t} ({n_tasks} tasks)", "", _table(rs, models), ""]

    out += ["## Per task", "", "| Task | Type | " + " | ".join(models) + " |",
            "|---|---|" + "---|" * len(models)]
    cell = {(r["task_id"], r["model"]): f"{r['pass_count']}/{r['attempts']}" for r in rows}
    ttype = {r["task_id"]: r["task_type"] for r in rows}
    for t in tasks:
        out.append(f"| {t} | {ttype[t]} | " + " | ".join(cell.get((t, m), "-") for m in models) + " |")
    out.append("")

    not_ref = [t for t in tasks if cell.get((t, reference)) and
               not any(r["task_id"] == t and r["model"] == reference and r["status"] == "solved" for r in rows)]
    if not_ref:
        out += ["## Left out of match rates", "",
                "The reference did not solve these on every attempt: " + ", ".join(not_ref), ""]
    if errors:
        out += ["## Infrastructure errors (not scored, rerun the same command to retry)", ""]
        out += [f"- {a['model']} / {a['task_id']} / a{a['attempt']}: {a['error']}" for a in errors]
        out.append("")

    (run_dir / "results.md").write_text("\n".join(out), encoding="utf-8")
    return rows
