"""The agent loop. Identical for every model: same system prompt, one bash tool,
the same step cap and token cap. Only the model changes."""
import time
from dataclasses import dataclass

from .config import cost_usd
from .providers import ProviderError

SYSTEM_PROMPT = """You are a software engineer working in a code repository.
You have one tool, bash, which runs a command in the repository root. Use it to read files, edit files, and run code and tests. Python 3.12 is installed. There is no network access, so you cannot install packages.
Work until the task is done, then reply with a short summary of what you changed and no tool call. Do not ask questions; there is nobody to answer them."""


@dataclass
class Limits:
    max_steps: int = 40
    max_tokens: int = 200_000      # context cap: stop once one call's prompt + output reaches this
    command_timeout: int = 120


class SpendTracker:
    """Shared money counter for a run (thread-safe).

    soft_usd: once crossed, a warning is logged and no new attempts start.
    hard_usd: no model call starts if its worst case could push the total past this.
    """

    def __init__(self, already_spent=0.0, soft_usd=None, hard_usd=None, log=print):
        import threading
        self.spent = already_spent
        self.soft = soft_usd
        self.hard = hard_usd
        self.log = log
        self.warned = soft_usd is not None and already_spent >= soft_usd
        self._lock = threading.Lock()

    def can_start_attempt(self):
        with self._lock:
            return self.soft is None or self.spent < self.soft

    def can_spend(self, worst_case_usd):
        with self._lock:
            return self.hard is None or self.spent + worst_case_usd <= self.hard

    def add(self, usd):
        with self._lock:
            self.spent += usd
            crossed = self.soft is not None and not self.warned and self.spent >= self.soft
            if crossed:
                self.warned = True
        if crossed:
            self.log(f"BUDGET WARNING: spent ${self.spent:.4f}, past the ${self.soft:.2f} soft limit. "
                     "No new attempts will start.")


def worst_case_call_usd(spec, last_context_tokens, max_output_tokens):
    """Upper bound for the next call: the whole context billed as fresh input at the
    highest input rate, plus a full max_tokens of output."""
    price = spec["price"]
    prompt = last_context_tokens + 12_000  # room for the next tool output and the instructions
    in_rate = max(price["in"], price.get("cache_write", price["in"]))
    out_rate = price["out"]
    lc = price.get("long_context")
    if lc:
        in_rate, out_rate = max(in_rate, lc["in"]), max(out_rate, lc["out"])
    return (prompt * in_rate + max_output_tokens * out_rate) / 1e6 * spec.get("eur_to_usd", 1.0)


def run_agent(provider, sandbox, task, spec, limits, tracker=None):
    """Run one attempt. Returns a summary dict that includes the full trace."""
    provider.start(SYSTEM_PROMPT, task.prompt)
    last_context = 0
    max_out = getattr(provider, "max_tokens", 16000) or 0
    totals = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    cost = 0.0
    trace = []
    status, error, final_text = "step_cap", None, ""
    started = time.monotonic()

    for step in range(1, limits.max_steps + 1):
        if tracker is not None and not tracker.can_spend(worst_case_call_usd(spec, last_context, max_out)):
            status, error = "budget_cap", "stopped: the next call could pass the hard budget limit"
            break  # no call was made, so nothing goes in the trace
        t0 = time.monotonic()
        try:
            r = provider.step()
        except ProviderError as e:
            status, error = "error", str(e)
            trace.append({"step": step, "error": error})
            break
        call_cost = cost_usd(spec, r.usage)
        cost += call_cost
        if tracker is not None:
            tracker.add(call_cost)
        last_context = r.usage.get("prompt_total", 0) + r.usage.get("output", 0)
        for k in totals:
            totals[k] += r.usage.get(k, 0)
        entry = {"step": step, "stop_reason": r.stop_reason, "text": r.text, "usage": r.usage,
                 "cost_usd": round(call_cost, 6), "model_seconds": round(time.monotonic() - t0, 2),
                 "assistant": r.raw, "tools": []}
        trace.append(entry)

        if r.stop_reason == "refusal":
            status = "refusal"
            break
        if not r.tool_calls:
            status, final_text = "completed", r.text
            break

        results = []
        for call in r.tool_calls:
            if not isinstance(call.command, str) or not call.command.strip():
                out, is_err = "error: the bash tool needs a non-empty string 'command'", True
                entry["tools"].append({"id": call.id, "command": call.command, "output": out,
                                       "exit_code": None})
            else:
                ex = sandbox.exec(call.command, timeout=limits.command_timeout)
                out = ex.output if ex.output.strip() else f"(no output, exit code {ex.exit_code})"
                if ex.exit_code != 0 and ex.output.strip():
                    out += f"\n(exit code {ex.exit_code})"
                is_err = False
                entry["tools"].append({"id": call.id, "command": call.command, "output": ex.output,
                                       "exit_code": ex.exit_code, "timed_out": ex.timed_out,
                                       "seconds": round(ex.seconds, 2)})
            results.append((call.id, out, is_err))
        provider.add_tool_results(results)

        context = r.usage.get("prompt_total", 0) + r.usage.get("output", 0)
        if context >= limits.max_tokens:
            status = "token_cap"
            break

    return {
        "status": status,
        "error": error,
        "steps": len(trace),
        "tokens": totals,
        "cost_usd": round(cost, 6),
        "agent_seconds": round(time.monotonic() - started, 1),
        "final_text": final_text,
        "trace": trace,
    }
