"""Command line for the router.

    python -m router route --request req.json [--labels runs/x/labels.jsonl] [--max-tier B]
    python -m router distribution --requests requests.jsonl [--labels ...] [--out decisions.jsonl]
    python -m router simulate --run runs/x [--decisions your_router.jsonl]
    python -m router serve [--labels ...] [--port 8787]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from harness.config import DEFAULT_TASKS, load_models

from .policy import LabelStore, Router, load_router_config
from .server import serve
from .simulate import simulate, to_markdown


def build_router(args):
    models = load_models(args.models_config)
    cfg = load_router_config(args.router_config)
    labels = LabelStore.from_jsonl(args.labels) if getattr(args, "labels", None) else None
    return Router(models, cfg, labels)


def cmd_route(args):
    router = build_router(args)
    with open(args.request, encoding="utf-8") as f:
        req = json.load(f)
    routing = {"max_tier": args.max_tier} if args.max_tier else {}
    print(json.dumps(router.route(req, routing), indent=1))


def cmd_distribution(args):
    router = build_router(args)
    routing = {"max_tier": args.max_tier} if args.max_tier else {}
    decisions = []
    with open(args.requests, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            req = json.loads(line)
            rid = req.pop("id", i)
            d = router.route(req, routing)
            decisions.append({"id": rid, "model": d["model"], "task_type": d["task_type"], "reason": d["reason"]})
    by_model = Counter(d["model"] for d in decisions)
    by_type = Counter(d["task_type"] for d in decisions)
    print(f"{len(decisions)} requests")
    print("by model: " + ", ".join(f"{m} {c} ({100 * c / len(decisions):.0f}%)" for m, c in by_model.most_common()))
    print("by task type: " + ", ".join(f"{t} {c}" for t, c in by_type.most_common()))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for d in decisions:
                f.write(json.dumps(d) + "\n")
        print(f"wrote {args.out}")


def cmd_simulate(args):
    router = build_router(args)
    sim = simulate(args.run, args.tasks_dir, router, args.decisions)
    md = to_markdown(sim)
    out = Path(args.run) / "router_eval.md"
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"wrote {out}")


def cmd_serve(args):
    serve(build_router(args), args.host, args.port)


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m router")
    p.add_argument("--models-config", default=None)
    p.add_argument("--router-config", default=None)
    p.add_argument("--tasks-dir", default=str(DEFAULT_TASKS))
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("route")
    r.add_argument("--request", required=True)
    r.add_argument("--labels")
    r.add_argument("--max-tier", choices=["A", "B", "C"])

    d = sub.add_parser("distribution")
    d.add_argument("--requests", required=True)
    d.add_argument("--labels")
    d.add_argument("--max-tier", choices=["A", "B", "C"])
    d.add_argument("--out")

    s = sub.add_parser("simulate")
    s.add_argument("--run", required=True)
    s.add_argument("--decisions", help="your router's choices: JSONL of {task_id, model}")

    v = sub.add_parser("serve")
    v.add_argument("--labels")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8787)

    args = p.parse_args(argv)
    {"route": cmd_route, "distribution": cmd_distribution, "simulate": cmd_simulate,
     "serve": cmd_serve}[args.cmd](args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
