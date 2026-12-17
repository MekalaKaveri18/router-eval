"""Score routing policies on a finished eval run.

For every task, a policy picks one model. The outcome is what that model actually did
on that task in the run (its measured pass rate and cost over its attempts), so no
model is called again. Policies compared:

- always-reference: every task to the reference model (the baseline).
- this router: trained leave-one-task-out, so it never sees the outcome of the task it
  is routing. The labels it uses come from the other tasks only.
- your router (optional): a JSONL file of {"task_id": ..., "model": ...} decisions.
- cheapest-that-passed: the cheapest model that passed every attempt on the task. This
  uses the answers, so it is an upper bound on savings, not a policy.

Two settings: "no escalation" (the chosen model's result is final) and "escalate on
failure" (a failed attempt is retried on the reference model; this assumes failures are
detectable, e.g. by tests, so treat it as the optimistic case).
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from harness.report import build_labels
from harness.runner import load_attempts
from harness.tasks import load_tasks

from .policy import LabelStore


def _outcomes(attempts):
    """(task, model) -> (mean pass rate, mean cost per attempt, attempts)"""
    by = defaultdict(list)
    for a in attempts:
        if a["status"] not in ("error", "budget_cap"):
            by[(a["task_id"], a["model"])].append(a)
    return {k: (sum(x["passed"] for x in v) / len(v), sum(x["cost_usd"] for x in v) / len(v), len(v))
            for k, v in by.items()}


def _score(choices, outcomes, reference, tasks, escalate):
    """choices: task_id -> model. Returns summary over the given tasks."""
    passed = cost = ref_cost = 0.0
    missing = []
    dist = Counter()
    for t in tasks:
        ref_p, ref_c, _ = outcomes[(t, reference)]
        ref_cost += ref_c
        m = choices.get(t)
        if m is None or (t, m) not in outcomes:
            missing.append(t)
            m = reference
        dist[m] += 1
        p, c, _ = outcomes[(t, m)]
        if escalate and m != reference:
            p, c = p + (1 - p) * ref_p, c + (1 - p) * ref_c
        passed += p
        cost += c
    n = len(tasks)
    return {"tasks": n, "pass_rate": passed / n if n else 0.0, "cost": cost, "ref_cost": ref_cost,
            "saving": (1 - cost / ref_cost) if ref_cost else 0.0, "distribution": dict(dist),
            "missing": missing}


def simulate(run_dir, tasks_dir, router, decisions_path=None):
    attempts = load_attempts(run_dir)
    reference = router.reference
    rows = build_labels(attempts, reference)
    outcomes = _outcomes(attempts)
    tasks = {t.id: t for t in load_tasks(tasks_dir)}
    run_tasks = sorted({t for (t, m) in outcomes if m == reference and t in tasks})
    if not run_tasks:
        raise SystemExit(f"the reference model {reference} has no scored attempts in {run_dir}")
    full = LabelStore(rows)
    match_set = [t for t in run_tasks if outcomes[(t, reference)][0] == 1.0]

    policies = {"always-reference": {t: reference for t in run_tasks}}
    mine, explain = {}, {}
    for t in run_tasks:
        d = router.with_labels(full.without_task(t)).route(
            {"messages": [{"role": "user", "content": tasks[t].prompt}]})
        mine[t] = d["model"]
        explain[t] = (d["task_type"], tasks[t].type, d["reason"])
    policies["this router (leave-one-task-out)"] = mine

    if decisions_path:
        theirs = {}
        with open(decisions_path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    theirs[d["task_id"]] = d["model"]
        unknown = sorted({m for m in theirs.values() if m not in router.models})
        if unknown:
            raise SystemExit(f"decisions name models not in config/models.json: {unknown}")
        policies["your router"] = theirs

    best = {}
    for t in run_tasks:
        ok = [(outcomes[(t, m)][1], m) for (tt, m) in outcomes if tt == t and outcomes[(t, m)][0] == 1.0]
        best[t] = min(ok)[1] if ok else reference
    policies["cheapest-that-passed (upper bound)"] = best

    results = {}
    for name, choices in policies.items():
        results[name] = {
            "all": {e: _score(choices, outcomes, reference, run_tasks, e) for e in (False, True)},
            "match": {e: _score(choices, outcomes, reference, match_set, e) for e in (False, True)},
        }
    return {"reference": reference, "tasks": run_tasks, "match_set": match_set,
            "results": results, "explain": explain, "choices": policies}


def to_markdown(sim):
    ref = sim["reference"]
    out = [f"# Router evaluation", "",
           f"Reference: **{ref}**. {len(sim['tasks'])} tasks in the run, {len(sim['match_set'])} of them "
           "solved by the reference on every attempt (the match set).", "",
           "Pass rate and cost use what each chosen model actually did on that task in the run. "
           "Saving is against sending every task to the reference.", ""]
    for scope, label in (("match", "Match set"), ("all", "All tasks")):
        for esc in (False, True):
            out += [f"## {label}, {'escalate on failure' if esc else 'no escalation'}", "",
                    "| Policy | Pass rate | Cost | Saving vs reference | Distribution |", "|---|---|---|---|---|"]
            for name, res in sim["results"].items():
                r = res[scope][esc]
                dist = ", ".join(f"{m} {c}" for m, c in sorted(r["distribution"].items(), key=lambda kv: -kv[1]))
                note = f" ({len(r['missing'])} tasks fell back to reference)" if r["missing"] else ""
                out.append(f"| {name} | {100 * r['pass_rate']:.0f}% | ${r['cost']:.4f} | "
                           f"{100 * r['saving']:.0f}% | {dist}{note} |")
            out.append("")
    out += ["## Router decisions per task", "", "| Task | True type | Router's type | Model | Reason |",
            "|---|---|---|---|---|"]
    mine = sim["choices"]["this router (leave-one-task-out)"]
    for t in sim["tasks"]:
        typed, true_type, reason = sim["explain"][t]
        out.append(f"| {t} | {true_type} | {typed} | {mine[t]} | {reason} |")
    out.append("")
    return "\n".join(out)
