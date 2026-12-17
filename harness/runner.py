"""Runs models x tasks x attempts, one fresh sandbox per attempt.

Each attempt is written to runs/<run>/attempts/<model>/<task>/a<k>.json as soon as it
finishes, so a stopped run can be resumed: finished attempts are skipped, attempts
that ended in an API error are retried.
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .agent import Limits, run_agent
from .providers import make_provider
from .sandbox import make_sandbox
from .tasks import score


def attempt_path(run_dir, model, task_id, k):
    return Path(run_dir) / "attempts" / model / task_id / f"a{k}.json"


def load_attempts(run_dir):
    out = []
    for p in sorted((Path(run_dir) / "attempts").glob("*/*/a*.json")):
        with open(p, encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def run_one(model_key, spec, task, k, sandbox_kind, limits, run_dir):
    sb = make_sandbox(sandbox_kind)
    scorer = None
    started = time.time()
    res = None
    try:
        sb.start(task.repo)
        provider = make_provider(spec)
        if getattr(provider, "needs_solution", False):
            provider.solution_path = sb.put_solution(task.solution)
        res = run_agent(provider, sb, task, spec, limits)
        if res["status"] == "error":
            passed, check_out = False, ""
        elif sandbox_kind == "docker":
            # Score in a fresh container that only gets a copy of /work.
            work = sb.export_work()
            sb.close()
            scorer = make_sandbox(sandbox_kind)
            scorer.start_from_work(work)
            passed, check_out = score(scorer, task)
        else:
            passed, check_out = score(sb, task)
    except Exception as e:  # infrastructure failure: record it, retry on resume
        spent = res["cost_usd"] if res else 0.0
        res = {"status": "error", "error": f"{type(e).__name__}: {e}", "steps": res["steps"] if res else 0,
               "tokens": res["tokens"] if res else {}, "cost_usd": spent, "agent_seconds": 0,
               "final_text": "", "trace": res["trace"] if res else []}
        passed, check_out = False, ""
    finally:
        sb.close()
        if scorer:
            scorer.close()

    record = {
        "model": model_key, "model_id": spec.get("model", spec.get("script")),
        "effort": spec.get("effort"), "task_id": task.id, "task_type": task.type,
        "attempt": k, "passed": passed, "sandbox": sandbox_kind,
        "wall_seconds": round(time.time() - started, 1),
        "check_output_tail": check_out[-2000:], **res,
    }
    path = attempt_path(run_dir, model_key, task.id, k)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1, default=str)
    return record


def run(models_cfg, model_keys, tasks, attempts, sandbox_kind, run_dir, budget_usd=None,
        parallel=1, limits=None, log=print):
    limits = limits or Limits()
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    spent = 0.0
    todo = []
    for m in model_keys:
        for t in tasks:
            for k in range(1, attempts + 1):
                p = attempt_path(run_dir, m, t.id, k)
                if p.exists():
                    with open(p, encoding="utf-8") as f:
                        old = json.load(f)
                    spent += old.get("cost_usd", 0.0)  # money spent counts even if the attempt errored
                    if old.get("status") != "error":
                        continue
                todo.append((m, t, k))
    log(f"{len(todo)} attempts to run, {spent:.4f} USD already spent in this run folder")

    lock = threading.Lock()
    state = {"spent": spent, "stopped": False}

    def job(m, t, k):
        with lock:
            if budget_usd is not None and state["spent"] >= budget_usd:
                state["stopped"] = True
                return None
        rec = run_one(m, models_cfg["models"][m], t, k, sandbox_kind, limits, run_dir)
        with lock:
            state["spent"] += rec["cost_usd"]
            log(f"{m:<22} {t.id:<24} a{k}  {rec['status']:<10} "
                f"{'PASS' if rec['passed'] else 'fail'}  ${rec['cost_usd']:.4f}  "
                f"(run total ${state['spent']:.4f})")
        return rec

    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        futures = [pool.submit(job, m, t, k) for m, t, k in todo]
        for f in as_completed(futures):
            f.result()

    meta_path = run_dir / "run.json"
    old = {}
    if meta_path.exists():
        with open(meta_path, encoding="utf-8") as f:
            old = json.load(f)
    meta = {"models": sorted(set(old.get("models", [])) | set(model_keys)),
            "tasks": sorted(set(old.get("tasks", [])) | {t.id for t in tasks}),
            "attempts": max(attempts, old.get("attempts", 0)),
            "sandbox": sandbox_kind, "reference": models_cfg["reference"],
            "limits": vars(limits), "budget_usd": budget_usd}
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    if state["stopped"]:
        log(f"Stopped early: budget of ${budget_usd} reached. Rerun the same command to continue.")
    return state["spent"]
