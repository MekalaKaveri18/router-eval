"""Task loading and scoring.

Layout of one task:
    tasks/<id>/task.json        id, type, title, prompt, optional start_must_pass
    tasks/<id>/repo/            the starting snapshot the agent sees
    tasks/<id>/hidden/check.py  the check; exit code 0 means pass. Copied in at scoring only.
    tasks/<id>/solution/        reference solution: files/ overlay and/or apply.sh
"""
import json
from dataclasses import dataclass
from pathlib import Path

TASK_TYPES = ("bugfix", "tests", "refactor", "terminal")
CHECK_COMMAND = "python .hidden/check.py"


@dataclass
class Task:
    id: str
    type: str
    title: str
    prompt: str
    dir: Path
    start_must_pass: list

    @property
    def repo(self):
        return self.dir / "repo"

    @property
    def hidden(self):
        return self.dir / "hidden"

    @property
    def solution(self):
        return self.dir / "solution"


def load_tasks(tasks_dir, only=None):
    tasks = []
    for p in sorted(Path(tasks_dir).iterdir()):
        meta = p / "task.json"
        if not meta.exists():
            continue
        with open(meta, encoding="utf-8") as f:
            d = json.load(f)
        if d["type"] not in TASK_TYPES:
            raise ValueError(f"{p.name}: unknown type {d['type']!r}")
        if d["id"] != p.name:
            raise ValueError(f"{p.name}: id in task.json is {d['id']!r}")
        tasks.append(Task(d["id"], d["type"], d["title"], d["prompt"], p, d.get("start_must_pass", [])))
    if only:
        wanted = set(only)
        missing = wanted - {t.id for t in tasks}
        if missing:
            raise ValueError(f"unknown task ids: {sorted(missing)}")
        tasks = [t for t in tasks if t.id in wanted]
    return tasks


def score(sandbox, task, timeout=600):
    """Copy the hidden check in and run it. Returns (passed, output)."""
    sandbox.put_hidden(task.hidden)
    r = sandbox.exec(CHECK_COMMAND, timeout=timeout)
    return (r.exit_code == 0 and not r.timed_out), r.output


def apply_solution(sandbox, task):
    sol = sandbox.put_solution(task.solution)
    sandbox.exec(f'if [ -d "{sol}/files" ]; then cp -r "{sol}/files/." . ; fi', timeout=120)
    r = sandbox.exec(f'if [ -f "{sol}/apply.sh" ]; then bash "{sol}/apply.sh"; fi', timeout=300)
    return r


def validate_task(task, make_sandbox):
    """Prove the check is sound: it fails on the starting snapshot and passes on the solution.

    Returns a dict with ok plus per-step detail.
    """
    detail = {"task": task.id, "type": task.type}

    sb = make_sandbox()
    try:
        sb.start(task.repo)
        passed, out = score(sb, task)
        detail["start_fails"] = not passed
        detail["start_output"] = out[-1500:]
        extra_ok = True
        for cmd in task.start_must_pass:
            r = sb.exec(cmd, timeout=600)
            if r.exit_code != 0:
                extra_ok = False
                detail["start_must_pass_output"] = r.output[-1500:]
        detail["start_must_pass_ok"] = extra_ok
    finally:
        sb.close()

    sb = make_sandbox()
    try:
        sb.start(task.repo)
        apply_solution(sb, task)
        passed, out = score(sb, task)
        detail["solution_passes"] = passed
        detail["solution_output"] = out[-1500:]
    finally:
        sb.close()

    detail["ok"] = detail["start_fails"] and detail["solution_passes"] and detail["start_must_pass_ok"]
    return detail
