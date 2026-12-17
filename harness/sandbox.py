"""Where the agent's commands run.

DockerSandbox (default): one fresh container per attempt, network off, CPU and memory
capped. The repo snapshot has no git history. Hidden checks are copied in only at
scoring time.

LocalSandbox: a temp folder on this machine. For developing the harness only: it has
no network isolation and no resource limits. Never use it for a real run.
"""
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

MAX_OUTPUT_CHARS = 10000


def clip(text, limit=MAX_OUTPUT_CHARS):
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half] + f"\n... [{len(text) - limit} characters cut] ...\n" + text[-half:]


@dataclass
class ExecResult:
    output: str
    exit_code: int
    timed_out: bool
    seconds: float


def _run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


class DockerSandbox:
    kind = "docker"

    def __init__(self, image="python:3.12-slim", cpus="2", memory="2g"):
        self.image = image
        self.cpus = cpus
        self.memory = memory
        self.name = None

    @staticmethod
    def check(image="python:3.12-slim"):
        """Return None if Docker and the image are ready, else a message."""
        try:
            r = _run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=30)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"docker not usable: {e}"
        if r.returncode != 0:
            return "docker daemon is not running"
        if _run(["docker", "image", "inspect", image], timeout=30).returncode != 0:
            pull = _run(["docker", "pull", image], timeout=600)
            if pull.returncode != 0:
                return f"could not pull {image}: {pull.stderr.strip()[:300]}"
        return None

    def _create(self):
        self.name = f"flocta-eval-{uuid.uuid4().hex[:12]}"
        r = _run(["docker", "create", "--name", self.name, "--network", "none",
                  "--cpus", self.cpus, "--memory", self.memory, "--pids-limit", "512",
                  "-w", "/work", self.image, "sleep", "infinity"], timeout=120)
        if r.returncode != 0:
            raise RuntimeError(f"docker create failed: {r.stderr.strip()}")
        r = _run(["docker", "start", self.name], timeout=120)
        if r.returncode != 0:
            raise RuntimeError(f"docker start failed: {r.stderr.strip()}")
        _run(["docker", "exec", self.name, "mkdir", "-p", "/work"], timeout=60)

    def start(self, repo_dir):
        self._create()
        self._copy(Path(repo_dir), "/work")

    def export_work(self):
        """The workspace as a tar stream (bytes), symlinks and modes preserved."""
        p = subprocess.run(["docker", "exec", self.name, "tar", "-C", "/work", "-cf", "-", "."],
                           capture_output=True, timeout=300)
        if p.returncode != 0:
            raise RuntimeError(f"exporting the workspace failed: {p.stderr.decode(errors='replace')[:300]}")
        return p.stdout

    def start_from_work(self, tar_bytes):
        """A fresh container holding only a copy of another container's workspace.

        Scoring runs here, so nothing the agent did outside /work (replacing binaries,
        background processes, edits to the system Python) can affect the check."""
        self._create()
        p = subprocess.run(["docker", "exec", "-i", self.name, "tar", "-C", "/work", "-xf", "-"],
                           input=tar_bytes, capture_output=True, timeout=300)
        if p.returncode != 0:
            raise RuntimeError(f"importing the workspace failed: {p.stderr.decode(errors='replace')[:300]}")

    def _copy(self, src, dest):
        _run(["docker", "exec", self.name, "mkdir", "-p", dest], timeout=60)
        r = _run(["docker", "cp", f"{src}{os.sep}.", f"{self.name}:{dest}"], timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"docker cp failed: {r.stderr.strip()}")

    def put_solution(self, solution_dir):
        self._copy(Path(solution_dir), "/opt/solution")
        return "/opt/solution"

    def put_hidden(self, hidden_dir):
        self.exec("rm -rf .hidden", timeout=60)
        self._copy(Path(hidden_dir), "/work/.hidden")

    def exec(self, command, timeout=120):
        start = time.monotonic()
        args = ["docker", "exec", "-w", "/work", self.name,
                "timeout", "-k", "5", str(timeout), "bash", "-c", command]
        try:
            p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout + 60)
            out, code = p.stdout, p.returncode
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") if isinstance(e.stdout, str) else ""
            code = 124
        timed_out = code in (124, 137)
        if timed_out:
            out += f"\n[command timed out after {timeout}s]"
        return ExecResult(clip(out), code, timed_out, time.monotonic() - start)

    def close(self):
        if self.name:
            _run(["docker", "rm", "-f", self.name], timeout=120)
            self.name = None


def _find_bash():
    env = os.environ.get("EVAL_BASH")
    if env:
        return env
    if os.name == "nt":
        # Avoid C:\Windows\System32\bash.exe (WSL); prefer Git Bash.
        for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if os.path.exists(cand):
                return cand
    found = shutil.which("bash")
    if not found:
        raise RuntimeError("bash not found; set EVAL_BASH")
    return found


class LocalSandbox:
    kind = "local"

    def __init__(self):
        self.root = None
        self.work = None
        self.bash = _find_bash()

    @staticmethod
    def check(image=None):
        return None

    def start(self, repo_dir):
        self.root = Path(tempfile.mkdtemp(prefix="flocta-eval-"))
        self.work = self.root / "work"
        shutil.copytree(repo_dir, self.work)

    def put_solution(self, solution_dir):
        dest = self.root / "solution"
        shutil.copytree(solution_dir, dest)
        return dest.as_posix()

    def put_hidden(self, hidden_dir):
        dest = self.work / ".hidden"
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(hidden_dir, dest)

    def exec(self, command, timeout=120):
        start = time.monotonic()
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        try:
            p = subprocess.run([self.bash, "-c", command], cwd=self.work, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout, env=env)
            out, code, timed_out = p.stdout, p.returncode, False
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") if isinstance(e.stdout, str) else ""
            out += f"\n[command timed out after {timeout}s]"
            code, timed_out = 124, True
        return ExecResult(clip(out), code, timed_out, time.monotonic() - start)

    def close(self):
        if self.root:
            shutil.rmtree(self.root, ignore_errors=True)
            self.root = None


def make_sandbox(kind, image="python:3.12-slim"):
    if kind == "docker":
        return DockerSandbox(image=image)
    if kind == "local":
        return LocalSandbox()
    raise ValueError(f"unknown sandbox {kind!r}")
