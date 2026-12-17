import json
import math

import pytest

from harness.agent import Limits, run_agent
from harness.config import cost_usd, load_models
from harness.providers import ScriptedProvider, StepResult, ToolCall
from harness.report import build_labels, write_report
from harness.sandbox import LocalSandbox
from harness.stats import beta_ppf, betainc, wilson
from harness.tasks import load_tasks, score
from router.features import classify, extract
from router.policy import LabelStore, Router, load_router_config
from router.simulate import simulate

MODELS = load_models()
ROUTER_CFG = load_router_config()


# ---------------------------------------------------------------- stats
def test_wilson_known_values():
    lo, hi = wilson(8, 10)
    assert math.isclose(lo, 0.4902, abs_tol=1e-3) and math.isclose(hi, 0.9433, abs_tol=1e-3)
    assert wilson(0, 0) == (0.0, 1.0)


def test_beta_quantiles():
    assert math.isclose(beta_ppf(0.5, 1, 1), 0.5, abs_tol=1e-9)
    assert math.isclose(beta_ppf(0.1, 10, 1), 0.1 ** (1 / 10), abs_tol=1e-6)
    assert math.isclose(betainc(2, 2, 0.5), 0.5, abs_tol=1e-9)
    assert math.isclose(beta_ppf(0.3, 3, 7), beta_ppf(0.3, 3, 7))


# ---------------------------------------------------------------- pricing
def test_cost_uses_cache_and_long_context_rates():
    opus = MODELS["models"]["opus-5.5-high"]
    c = cost_usd(opus, {"input": 1_000_000, "output": 0, "cache_read": 1_000_000, "cache_write": 0})
    assert math.isclose(c, 4.0 + 0.2)
    haiku = MODELS["models"]["haiku-5.5"]
    short = cost_usd(haiku, {"input": 50_000, "output": 1000, "prompt_total": 50_000})
    long = cost_usd(haiku, {"input": 150_000, "output": 1000, "prompt_total": 150_000})
    assert math.isclose(short, (50_000 * 0.10 + 1000 * 0.50) / 1e6)
    assert math.isclose(long, (150_000 * 0.50 + 1000 * 2.50) / 1e6)


def test_eur_conversion_applied_once():
    qwen = MODELS["models"]["scaleway-qwen3.5-397b"]
    assert math.isclose(cost_usd(qwen, {"input": 1_000_000}), 0.60 * 1.05)


# ---------------------------------------------------------------- agent loop + scoring (local sandbox)
TASKS = {t.id: t for t in load_tasks("tasks")}


@pytest.mark.parametrize("script,expect", [("oracle", True), ("noop", False)])
def test_agent_loop_end_to_end_local(script, expect):
    task = TASKS["bugfix-ttl-cache"]
    spec = MODELS["models"][script]
    sb = LocalSandbox()
    try:
        sb.start(task.repo)
        prov = ScriptedProvider(spec)
        prov.solution_path = sb.put_solution(task.solution)
        res = run_agent(prov, sb, task, spec, Limits())
        passed, _ = score(sb, task)
    finally:
        sb.close()
    assert res["status"] == "completed"
    assert passed is expect


class _LoopingProvider:
    """Never stops calling tools; used to test the caps."""

    def __init__(self, tokens_per_step=1000, bad_command=False):
        self.n = 0
        self.tokens = tokens_per_step
        self.bad = bad_command
        self.results = []

    def start(self, system, prompt):
        pass

    def step(self):
        self.n += 1
        cmd = None if self.bad else "echo hi"
        # The context grows by `tokens` each step, as a real conversation does.
        return StepResult("", [ToolCall(f"c{self.n}", cmd)], "tool_use",
                          {"input": self.tokens, "output": 0, "cache_read": 0, "cache_write": 0,
                           "prompt_total": self.tokens * self.n})

    def add_tool_results(self, results):
        self.results.extend(results)


def test_step_and_token_caps():
    task = TASKS["bugfix-ttl-cache"]
    spec = MODELS["models"]["opus-5.5-high"]
    sb = LocalSandbox()
    try:
        sb.start(task.repo)
        r = run_agent(_LoopingProvider(10), sb, task, spec, Limits(max_steps=3))
        assert r["status"] == "step_cap" and r["steps"] == 3
        r = run_agent(_LoopingProvider(150_000), sb, task, spec, Limits(max_steps=40, max_tokens=200_000))
        assert r["status"] == "token_cap" and r["steps"] == 2
        assert math.isclose(r["cost_usd"], 300_000 * 4 / 1e6)
        r = run_agent(_LoopingProvider(5_000), sb, task, spec, Limits(max_steps=30, max_tokens=200_000))
        assert r["status"] == "step_cap"  # 30 calls add up past 200k, but no single call gets near it
        p = _LoopingProvider(10, bad_command=True)
        run_agent(p, sb, task, spec, Limits(max_steps=1))
        assert p.results[0][2] is True  # invalid tool input is reported as an error
    finally:
        sb.close()


def test_spend_tracker_soft_warning_and_hard_stop():
    from harness.agent import SpendTracker
    task = TASKS["bugfix-ttl-cache"]
    spec = MODELS["models"]["opus-5.5-high"]
    logs = []
    tracker = SpendTracker(0.0, soft_usd=0.1, hard_usd=1.0, log=logs.append)
    sb = LocalSandbox()
    try:
        sb.start(task.repo)
        r = run_agent(_LoopingProvider(150_000), sb, task, spec, Limits(max_steps=40, max_tokens=10_000_000),
                      tracker)
    finally:
        sb.close()
    assert r["status"] == "budget_cap" and r["steps"] == 1  # call 1 costs $0.60; call 2 could pass $1
    assert math.isclose(tracker.spent, 0.6) and tracker.spent <= 1.0
    assert sum("BUDGET WARNING" in m for m in logs) == 1
    assert not tracker.can_start_attempt()


# ---------------------------------------------------------------- report
def _att(task, ttype, model, k, passed, cost=0.01, status="completed"):
    return {"task_id": task, "task_type": ttype, "model": model, "attempt": k, "passed": passed,
            "cost_usd": cost, "steps": 3, "status": status, "error": None}


def test_labels_match_set_and_statuses():
    atts = [
        _att("t1", "bugfix", "ref", 1, True), _att("t1", "bugfix", "ref", 2, True),
        _att("t1", "bugfix", "cheap", 1, True), _att("t1", "bugfix", "cheap", 2, False),
        _att("t2", "bugfix", "ref", 1, True), _att("t2", "bugfix", "ref", 2, False),
        _att("t2", "bugfix", "cheap", 1, True), _att("t2", "bugfix", "cheap", 2, True),
        _att("t3", "bugfix", "cheap", 1, False, status="error"),
    ]
    rows = {(r["task_id"], r["model"]): r for r in build_labels(atts, "ref")}
    assert rows[("t1", "ref")]["status"] == "solved" and rows[("t1", "ref")]["matches_reference"] is True
    assert rows[("t1", "cheap")]["status"] == "flaky" and rows[("t1", "cheap")]["matches_reference"] is False
    assert rows[("t2", "cheap")]["matches_reference"] is None  # reference did not solve t2
    assert ("t3", "cheap") not in rows  # infrastructure errors are not scored


def test_write_report(tmp_path):
    run = tmp_path / "run"
    for a in [_att("t1", "bugfix", "opus-5.5-high", 1, True), _att("t1", "bugfix", "sonnet-5.5", 1, False)]:
        p = run / "attempts" / a["model"] / a["task_id"] / f"a{a['attempt']}.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(a))
    write_report(run, "opus-5.5-high")
    md = (run / "results.md").read_text()
    assert "opus-5.5-high" in md and "sonnet-5.5" in md
    assert len((run / "labels.jsonl").read_text().strip().splitlines()) == 2


# ---------------------------------------------------------------- router
def test_classifier_basics():
    assert classify("Please write unit tests for the parser")[0] == "tests"
    assert classify("Refactor the billing module into smaller functions")[0] == "refactor"
    assert classify("Fix the bug: the function returns the wrong total")[0] == "bugfix"
    assert classify("Count 5xx errors per path in the gzip log files and write a tsv")[0] == "terminal"
    assert classify("hello")[0] == "other"


def test_features_formats_and_tool_loop():
    anth = {"messages": [{"role": "user", "content": [{"type": "text", "text": "Fix the bug in auth.py"}]},
                         {"role": "assistant", "content": [{"type": "tool_use", "id": "x", "name": "bash", "input": {}}]},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}],
            "tools": [{"name": "bash"}]}
    f = extract(anth)
    assert f.turn == "tool_loop" and f.task_type == "bugfix" and f.has_tools and "security" in f.risk_flags
    oai = {"messages": [{"role": "system", "content": "be brief"}, {"role": "user", "content": "write tests for x.py"}]}
    f = extract(oai)
    assert f.turn == "new_task" and f.task_type == "tests" and f.files_mentioned == 1


def _labels(model, ttype, k, n, cost, tasks=4):
    rows = []
    for i in range(tasks):
        att = n // tasks
        rows.append({"task_id": f"{ttype}{i}", "task_type": ttype, "model": model, "attempts": att,
                     "pass_count": min(att, max(0, k - i * att)), "status": "x",
                     "cost_per_attempt_usd": [cost] * att, "matches_reference": True})
    return rows


def test_router_needs_evidence_then_routes_cheaper():
    router = Router(MODELS, ROUTER_CFG)
    req = {"messages": [{"role": "user", "content": "Write unit tests for the slug module"}]}
    assert router.route(req)["model"] == "opus-5.5-high"  # no evidence -> reference

    rows = _labels("opus-5.5-high", "tests", 16, 16, 0.50) + _labels("sonnet-5.5", "tests", 16, 16, 0.10)
    d = router.with_labels(LabelStore(rows)).route(req)
    assert d["model"] == "sonnet-5.5", d["candidates"]

    weak = _labels("opus-5.5-high", "tests", 16, 16, 0.50) + _labels("sonnet-5.5", "tests", 10, 16, 0.10)
    assert router.with_labels(LabelStore(weak)).route(req)["model"] == "opus-5.5-high"


def test_router_hard_rules():
    rows = _labels("opus-5.5-high", "bugfix", 16, 16, 0.50) + _labels("sonnet-5.5", "bugfix", 16, 16, 0.10)
    router = Router(MODELS, ROUTER_CFG, LabelStore(rows))
    risky = {"messages": [{"role": "user", "content": "Fix the bug in the password reset flow"}]}
    d = router.route(risky)
    assert d["model"] == "opus-5.5-high" and "security" in d["reason"]
    plain = {"messages": [{"role": "user", "content": "Fix the bug: totals are wrong"}]}
    assert router.route(plain)["model"] == "sonnet-5.5"
    # Tier A only allows the EU-hosted model; it has no evidence, so it is the best available.
    d = router.route(plain, {"max_tier": "A"})
    assert d["model"] == "scaleway-qwen3.5-397b" and "not allowed at tier A" in d["reason"]
    loop = {"messages": [{"role": "user", "content": "Fix the bug"}, {"role": "assistant", "content": "x"},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": "y"}]}]}
    assert router.route(loop, {"sticky_model": "haiku-5.5"})["model"] == "haiku-5.5"


def test_simulate_leave_one_out(tmp_path):
    run = tmp_path / "run"
    atts = []
    for t in TASKS.values():
        for k in (1, 2):
            atts.append(_att(t.id, t.type, "opus-5.5-high", k, True, cost=0.50))
            atts.append(_att(t.id, t.type, "sonnet-5.5", k, True, cost=0.10))
    for a in atts:
        p = run / "attempts" / a["model"] / a["task_id"] / f"a{a['attempt']}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(a))
    sim = simulate(run, "tasks", Router(MODELS, ROUTER_CFG))
    ref = sim["results"]["always-reference"]["match"][False]
    mine = sim["results"]["this router (leave-one-task-out)"]["match"][False]
    assert ref["saving"] == 0 and ref["pass_rate"] == 1.0
    # With 2 tasks x 2 attempts of evidence per type left after holding one out, the bound
    # is still below tau, so the router stays on the reference: conservative by design.
    assert mine["pass_rate"] == 1.0
    best = sim["results"]["cheapest-that-passed (upper bound)"]["match"][False]
    assert math.isclose(best["saving"], 0.8)


# ---------------------------------------------------------------- providers, with real SDK response types
def test_anthropic_provider_parses_sdk_message(monkeypatch):
    import anthropic
    from harness.providers import AnthropicProvider

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    prov = AnthropicProvider(MODELS["models"]["opus-5.5-high"])
    msg = anthropic.types.Message.model_validate({
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": "Looking."},
                    {"type": "tool_use", "id": "tu_1", "name": "bash", "input": {"command": "ls"}}],
        "stop_reason": "tool_use", "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 1000,
                  "cache_creation_input_tokens": 50},
    })
    sent = {}

    def fake_create(**kw):
        sent.update(kw)
        return msg
    monkeypatch.setattr(prov.client.messages, "create", fake_create)
    prov.start("sys", "do it")
    r = prov.step()
    assert sent["output_config"] == {"effort": "high"} and sent["thinking"] == {"type": "adaptive"}
    assert "fallbacks" not in sent
    assert r.tool_calls[0].command == "ls" and r.text == "Looking."
    assert r.usage == {"input": 100, "output": 20, "cache_read": 1000, "cache_write": 50, "prompt_total": 1150}
    prov.add_tool_results([("tu_1", "file.txt", False)])
    assert prov.messages[-1]["content"][0]["tool_use_id"] == "tu_1"
    assert prov.messages[1]["content"] is msg.content  # assistant content passed back unchanged


def test_openai_provider_parses_sdk_completion(monkeypatch):
    from openai.types.chat import ChatCompletion
    from harness.providers import OpenAIProvider

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    prov = OpenAIProvider(MODELS["models"]["gpt-6.2-sol"])
    comp = ChatCompletion.model_validate({
        "id": "c1", "object": "chat.completion", "created": 0, "model": "gpt-6.2-sol",
        "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None,
            "tool_calls": [{"id": "call_1", "type": "function",
                            "function": {"name": "bash", "arguments": "{\"command\": \"pwd\"}"}},
                           {"id": "call_2", "type": "function",
                            "function": {"name": "bash", "arguments": "not json"}}]}}],
        "usage": {"prompt_tokens": 500, "completion_tokens": 40, "total_tokens": 540,
                  "prompt_tokens_details": {"cached_tokens": 300}},
    })
    sent = {}

    def fake_create(**kw):
        sent.update(kw)
        return comp
    monkeypatch.setattr(prov.client.chat.completions, "create", fake_create)
    prov.start("sys", "do it")
    r = prov.step()
    assert "max_completion_tokens" in sent
    assert [c.command for c in r.tool_calls] == ["pwd", None]
    assert r.usage["input"] == 200 and r.usage["cache_read"] == 300 and r.usage["output"] == 40
    prov.add_tool_results([("call_1", "/work", False), ("call_2", "error", True)])
    assert [m["role"] for m in prov.messages] == ["system", "user", "assistant", "tool", "tool"]


def test_openai_provider_echoes_provider_extras_back(monkeypatch):
    """Gemini's OpenAI-compatible API needs each tool call's thought_signature (in
    extra_content) sent back on the next request, or it returns 400."""
    from openai.types.chat import ChatCompletion
    from harness.providers import OpenAIProvider

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    prov = OpenAIProvider(MODELS["models"]["gemini-free"])
    comp = ChatCompletion.model_validate({
        "id": "c1", "object": "chat.completion", "created": 0, "model": "gemini",
        "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None,
            "tool_calls": [{"id": "call_1", "type": "function",
                            "function": {"name": "bash", "arguments": "{\"command\": \"ls\"}"},
                            "extra_content": {"google": {"thought_signature": "SIG123"}}}]}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    })
    monkeypatch.setattr(prov.client.chat.completions, "create", lambda **kw: comp)
    prov.start("sys", "do it")
    prov.step()
    sent_back = prov.messages[2]["tool_calls"][0]
    assert sent_back["extra_content"] == {"google": {"thought_signature": "SIG123"}}
    assert sent_back["function"]["arguments"] == "{\"command\": \"ls\"}"


def test_openai_provider_waits_out_rate_limits(monkeypatch):
    """Free tiers limit requests per minute and ask for a ~50 s wait. The provider must
    wait and retry instead of failing the attempt after the SDK's short retries."""
    import httpx
    import openai
    from openai.types.chat import ChatCompletion
    from harness import providers
    from harness.providers import OpenAIProvider

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    spec = dict(MODELS["models"]["gemini-free"])
    prov = OpenAIProvider(spec)
    ok = ChatCompletion.model_validate({
        "id": "c1", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "done"}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    req = httpx.Request("POST", "https://example.invalid")
    body = [{"error": {"code": 429, "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "50s"}]}}]
    calls = {"n": 0}

    def create(**kw):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise openai.RateLimitError("quota", response=httpx.Response(429, request=req), body=body)
        return ok
    slept = []
    monkeypatch.setattr(prov.client.chat.completions, "create", create)
    monkeypatch.setattr(providers.time, "sleep", lambda s: slept.append(s))
    prov.start("sys", "x")
    r = prov.step()
    assert r.text == "done" and calls["n"] == 3
    assert [s for s in slept if s >= 50] == [51, 51]  # Google's retryDelay plus 1 s, twice
