"""Command line for the eval harness.

    python -m harness doctor
    python -m harness validate [--tasks id,id] [--sandbox docker|local]
    python -m harness run --models opus-5.5-high,sonnet-5.5 --run runs/first [--attempts 2]
                          [--tasks id,id] [--budget-usd 50] [--parallel 4] [--sandbox docker]
    python -m harness report --run runs/first
"""
import argparse
import json
import sys

from .agent import Limits
from .config import DEFAULT_TASKS, api_key, load_models
from .report import write_report
from .runner import run
from .sandbox import DockerSandbox, make_sandbox
from .tasks import load_tasks, validate_task


def _csv(s):
    return [x.strip() for x in s.split(",") if x.strip()] if s else None


def cmd_doctor(args, cfg):
    problems = 0
    msg = DockerSandbox.check()
    print(f"docker: {'ok' if msg is None else msg}")
    problems += msg is not None
    tasks = load_tasks(args.tasks_dir)
    by_type = {}
    for t in tasks:
        by_type[t.type] = by_type.get(t.type, 0) + 1
    print(f"tasks: {len(tasks)} {by_type}")
    for key, spec in cfg["models"].items():
        if spec["provider"] == "scripted":
            state = "test double, no key needed"
        elif spec["provider"] == "anthropic":
            state = "uses ANTHROPIC_API_KEY or an `ant auth login` profile"
        else:
            state = f"{spec['key_env']} {'set' if api_key(spec) else 'NOT set'}"
        print(f"model {key:<24} {state}")
    return 1 if problems else 0


def cmd_validate(args, cfg):
    tasks = load_tasks(args.tasks_dir, _csv(args.tasks))
    if args.sandbox == "docker":
        msg = DockerSandbox.check()
        if msg:
            print(msg)
            return 1
    bad = 0
    results = []
    for t in tasks:
        d = validate_task(t, lambda: make_sandbox(args.sandbox))
        results.append(d)
        flag = "ok " if d["ok"] else "BAD"
        print(f"{flag} {t.id:<26} {t.type:<9} start fails: {d['start_fails']}  "
              f"solution passes: {d['solution_passes']}  start_must_pass: {d['start_must_pass_ok']}")
        if not d["ok"]:
            bad += 1
            if args.verbose:
                print(json.dumps(d, indent=1))
    print(f"\n{len(tasks) - bad}/{len(tasks)} task checks verified")
    return 1 if bad else 0


def cmd_run(args, cfg):
    models = list(dict.fromkeys(_csv(args.models) or []))  # drop duplicates, keep order
    unknown = [m for m in models if m not in cfg["models"]]
    if unknown:
        print(f"unknown models: {unknown}. Known: {sorted(cfg['models'])}")
        return 2
    no_key = [m for m in models if cfg["models"][m]["provider"] == "openai" and not api_key(cfg["models"][m])]
    if no_key:
        print("missing API keys: " + ", ".join(f"{m} needs {cfg['models'][m]['key_env']}" for m in no_key))
        return 2
    if args.sandbox == "local":
        real = [m for m in models if cfg["models"][m]["provider"] != "scripted"]
        if real and not args.unsafe_local:
            print(f"refusing: --sandbox local would run commands from {real} directly on this machine "
                  "with no isolation. Use Docker, or add --unsafe-local if you really mean it.")
            return 2
        print("WARNING: local sandbox has no network isolation or resource limits. Dev use only.")
    else:
        msg = DockerSandbox.check()
        if msg:
            print(msg)
            return 1
    tasks = load_tasks(args.tasks_dir, _csv(args.tasks))
    limits = Limits(max_steps=args.max_steps, max_tokens=args.max_tokens)
    run(cfg, models, tasks, args.attempts, args.sandbox, args.run, budget_usd=args.budget_usd,
        parallel=args.parallel, limits=limits, hard_budget_usd=args.hard_budget_usd)
    write_report(args.run, cfg["reference"], models)
    print(f"\nwrote {args.run}/results.md and {args.run}/labels.jsonl")
    return 0


def cmd_report(args, cfg):
    write_report(args.run, cfg["reference"])
    print(f"wrote {args.run}/results.md and {args.run}/labels.jsonl")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m harness")
    p.add_argument("--models-config", default=None)
    p.add_argument("--tasks-dir", default=str(DEFAULT_TASKS))
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor")

    v = sub.add_parser("validate")
    v.add_argument("--tasks")
    v.add_argument("--sandbox", default="docker", choices=["docker", "local"])
    v.add_argument("-v", "--verbose", action="store_true")

    r = sub.add_parser("run")
    r.add_argument("--models", required=True)
    r.add_argument("--run", required=True, help="output folder, e.g. runs/first")
    r.add_argument("--tasks")
    r.add_argument("--attempts", type=int, default=2)
    r.add_argument("--sandbox", default="docker", choices=["docker", "local"])
    r.add_argument("--budget-usd", type=float, default=None,
                   help="soft limit: warn and start no new attempts once the run folder has spent this")
    r.add_argument("--hard-budget-usd", type=float, default=None,
                   help="hard limit: no model call starts if its worst case could pass this")
    r.add_argument("--parallel", type=int, default=1)
    r.add_argument("--max-steps", type=int, default=40)
    r.add_argument("--max-tokens", type=int, default=200_000, help="stop when one call's context reaches this")
    r.add_argument("--unsafe-local", action="store_true", help=argparse.SUPPRESS)

    rep = sub.add_parser("report")
    rep.add_argument("--run", required=True)

    args = p.parse_args(argv)
    cfg = load_models(args.models_config)
    return {"doctor": cmd_doctor, "validate": cmd_validate, "run": cmd_run,
            "report": cmd_report}[args.cmd](args, cfg)


if __name__ == "__main__":
    sys.exit(main())
