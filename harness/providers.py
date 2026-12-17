"""Model providers behind one interface, so the agent loop is identical for every model.

Each provider keeps its own conversation in its native wire format:
- AnthropicProvider: official `anthropic` SDK, Messages API, adaptive thinking, effort.
- OpenAIProvider: official `openai` SDK, chat completions; covers OpenAI and any
  OpenAI-compatible endpoint (Scaleway, Gemini, OpenRouter, Mistral, ...).
- ScriptedProvider: test doubles (oracle / noop), no network.

No server-side fallbacks are enabled on purpose: a fallback would let a different
model answer and the eval would score the wrong model. A refusal is recorded as its
own status instead.
"""
import re
import threading
import time
from dataclasses import dataclass, field

from .config import api_key

_PACE_LOCK = threading.Lock()
_LAST_CALL = {}  # model id -> monotonic time of the last request, shared across threads


def _pace(spec):
    """Keep at least spec['min_seconds_between_calls'] between requests to one model,
    so free tiers with a requests-per-minute limit are not tripped in the first place."""
    gap = spec.get("min_seconds_between_calls")
    if not gap:
        return
    with _PACE_LOCK:
        key = spec["model"]
        wait = _LAST_CALL.get(key, -1e9) + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[key] = time.monotonic()


def _retry_delay(err, default=60.0):
    """Seconds the provider asked us to wait (Google: RetryInfo.retryDelay)."""
    m = re.search(r"retryDelay['\"]?\s*:\s*['\"](\d+(?:\.\d+)?)s", str(getattr(err, "body", "")) + str(err))
    return float(m.group(1)) if m else default

BASH_DESCRIPTION = (
    "Run a bash command in the repository root and return its combined stdout and stderr. "
    "Each call starts a new shell in the repository root, so `cd` and exported variables do "
    "not carry over between calls. There is no network access."
)
BASH_PARAMS = {
    "type": "object",
    "properties": {"command": {"type": "string", "description": "The bash command to run."}},
    "required": ["command"],
    "additionalProperties": False,
}


class ProviderError(Exception):
    """The API call failed after the SDK's own retries."""


@dataclass
class ToolCall:
    id: str
    command: object  # str when valid; anything else is reported back as an error


@dataclass
class StepResult:
    text: str
    tool_calls: list
    stop_reason: str
    usage: dict
    raw: object = None
    extra: dict = field(default_factory=dict)


class AnthropicProvider:
    def __init__(self, spec, max_tokens=16000):
        import anthropic
        self._anthropic = anthropic
        self.spec = spec
        self.client = anthropic.Anthropic(max_retries=5)
        self.max_tokens = max_tokens
        self.messages = []
        self.system = ""

    def start(self, system, prompt):
        self.system = system
        self.messages = [{"role": "user", "content": prompt}]

    def step(self):
        a = self._anthropic
        kwargs = dict(
            model=self.spec["model"],
            max_tokens=self.max_tokens,
            system=self.system,
            tools=[{"name": "bash", "description": BASH_DESCRIPTION, "input_schema": BASH_PARAMS}],
            messages=self.messages,
            thinking={"type": "adaptive"},
            cache_control={"type": "ephemeral"},
        )
        if self.spec.get("effort"):
            kwargs["output_config"] = {"effort": self.spec["effort"]}
        try:
            resp = self.client.messages.create(**kwargs)
        except a.NotFoundError as e:
            raise ProviderError(f"model not found: {e}") from e
        except a.RateLimitError as e:
            raise ProviderError(f"rate limited after retries: {e}") from e
        except a.APIStatusError as e:
            raise ProviderError(f"API error {e.status_code}: {e}") from e
        except a.APIConnectionError as e:
            raise ProviderError(f"connection error: {e}") from e

        # Pass the full content back unchanged (thinking blocks included).
        self.messages.append({"role": "assistant", "content": resp.content})
        u = resp.usage
        usage = {
            "input": u.input_tokens or 0,
            "output": u.output_tokens or 0,
            "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
            "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
        }
        usage["prompt_total"] = usage["input"] + usage["cache_read"] + usage["cache_write"]
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(b.id, (b.input or {}).get("command") if isinstance(b.input, dict) else None)
                 for b in resp.content if b.type == "tool_use"]
        return StepResult(text, calls, resp.stop_reason or "", usage,
                          raw=[b.model_dump() for b in resp.content])

    def add_tool_results(self, results):
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": out, "is_error": is_err}
            for cid, out, is_err in results
        ]})


class OpenAIProvider:
    def __init__(self, spec, max_tokens=16000):
        import openai
        self._openai = openai
        key = api_key(spec)
        if not key:
            raise ProviderError(f"set {spec.get('key_env')} to use {spec['model']}")
        self.spec = spec
        self.client = openai.OpenAI(api_key=key, base_url=spec.get("base_url"), max_retries=5)
        self.max_tokens = max_tokens
        self.messages = []

    def start(self, system, prompt):
        self.messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]

    def step(self):
        o = self._openai
        kwargs = dict(
            model=self.spec["model"],
            messages=self.messages,
            tools=[{"type": "function", "function": {
                "name": "bash", "description": BASH_DESCRIPTION, "parameters": BASH_PARAMS}}],
        )
        kwargs[self.spec.get("max_tokens_param", "max_tokens")] = self.max_tokens
        if self.spec.get("reasoning_effort"):
            kwargs["reasoning_effort"] = self.spec["reasoning_effort"]
        resp = None
        for wait_round in range(self.spec.get("rate_limit_waits", 6) + 1):
            _pace(self.spec)
            try:
                resp = self.client.chat.completions.create(**kwargs)
                break
            except o.RateLimitError as e:
                # The SDK's own retries back off for seconds; per-minute quotas need ~1 min.
                if wait_round == self.spec.get("rate_limit_waits", 6):
                    raise ProviderError(f"rate limited after retries: {e}") from e
                time.sleep(_retry_delay(e) + 1)
            except o.NotFoundError as e:
                raise ProviderError(f"model not found: {e}") from e
            except o.APIStatusError as e:
                raise ProviderError(f"API error {e.status_code}: {e}") from e
            except o.APIConnectionError as e:
                raise ProviderError(f"connection error: {e}") from e
        if not resp.choices:
            raise ProviderError("empty response (no choices)")

        choice = resp.choices[0]
        msg = choice.message
        # Send the assistant turn back exactly as the provider returned it. Providers put
        # required state in extra fields (Gemini: extra_content.google.thought_signature on
        # each tool call); rebuilding the message from known fields would drop it.
        assistant = msg.model_dump(exclude_none=True)
        assistant["role"] = "assistant"
        calls = []
        if msg.tool_calls:
            import json
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    cmd = args.get("command") if isinstance(args, dict) else None
                except json.JSONDecodeError:
                    cmd = None
                calls.append(ToolCall(tc.id, cmd))
        self.messages.append(assistant)

        u = resp.usage
        prompt = (u.prompt_tokens or 0) if u else 0
        cached = 0
        if u and getattr(u, "prompt_tokens_details", None):
            cached = getattr(u.prompt_tokens_details, "cached_tokens", 0) or 0
        usage = {"input": prompt - cached, "cache_read": cached,
                 "output": (u.completion_tokens or 0) if u else 0, "cache_write": 0,
                 "prompt_total": prompt}
        stop = choice.finish_reason or ""
        if stop == "content_filter":
            stop = "refusal"
        return StepResult(msg.content or "", calls, stop, usage, raw=assistant)

    def add_tool_results(self, results):
        for cid, out, _ in results:
            self.messages.append({"role": "tool", "tool_call_id": cid, "content": out})


class ScriptedProvider:
    """Deterministic test double. 'oracle' applies the reference solution; 'noop' does nothing."""

    needs_solution = True

    def __init__(self, spec, max_tokens=0):
        self.spec = spec
        self.solution_path = None
        self._queue = []
        self.log = []

    def start(self, system, prompt):
        self.log = [{"role": "user", "content": prompt}]
        if self.spec["script"] == "oracle":
            sol = self.solution_path
            self._queue = [
                f'if [ -d "{sol}/files" ]; then cp -r "{sol}/files/." . ; fi',
                f'if [ -f "{sol}/apply.sh" ]; then bash "{sol}/apply.sh"; fi',
            ]
        else:
            self._queue = []

    def step(self):
        usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "prompt_total": 0}
        if self._queue:
            cmd = self._queue.pop(0)
            return StepResult("", [ToolCall(f"call_{len(self.log)}", cmd)], "tool_use", usage)
        return StepResult("done", [], "end_turn", usage)

    def add_tool_results(self, results):
        self.log.append({"role": "tool", "results": [list(r) for r in results]})


def make_provider(spec, max_tokens=16000):
    kind = spec["provider"]
    if kind == "anthropic":
        return AnthropicProvider(spec, max_tokens)
    if kind == "openai":
        return OpenAIProvider(spec, max_tokens)
    if kind == "scripted":
        return ScriptedProvider(spec)
    raise ValueError(f"unknown provider {kind!r}")
