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


def run_agent(provider, sandbox, task, spec, limits):
    """Run one attempt. Returns a summary dict that includes the full trace."""
    provider.start(SYSTEM_PROMPT, task.prompt)
    totals = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    cost = 0.0
    trace = []
    status, error, final_text = "step_cap", None, ""
    started = time.monotonic()

    for step in range(1, limits.max_steps + 1):
        t0 = time.monotonic()
        try:
            r = provider.step()
        except ProviderError as e:
            status, error = "error", str(e)
            trace.append({"step": step, "error": error})
            break
        call_cost = cost_usd(spec, r.usage)
        cost += call_cost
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
