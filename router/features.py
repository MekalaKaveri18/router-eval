"""Request features for routing, computed in well under a millisecond.

Accepts an Anthropic Messages request, an OpenAI chat request, or {"prompt": "..."}.
The task type classifier here is a transparent keyword baseline (v0). The point of the
eval labels is to replace it with a model trained on real traffic; until then a request
the baseline cannot place is typed "other" and goes to the reference model.
"""
import json
import re
from dataclasses import asdict, dataclass, field

TYPE_RULES = {
    "tests": [
        (r"\b(write|add|create|extend)\b[^.\n]{0,40}\b(unit |regression |integration )?tests?\b", 4),
        (r"\btest (coverage|cases?|suite)\b", 2),
        (r"\bunittest\b|\bpytest\b|\bjest\b|\bvitest\b", 1),
        (r"\bfailing test\b", 1),
    ],
    "refactor": [
        (r"\brefactor", 4),
        (r"\b(extract|move)\b[^.\n]{0,60}\b(into|to)\b[^.\n]{0,30}\b(module|function|class|file)\b", 3),
        (r"\b(rename|deduplicat\w*|clean ?up|simplif\w*|replace)\b[^.\n]{0,40}\b(with|into)\b", 2),
        (r"\b(pure refactor|behaviou?r must not change|without changing (the )?behaviou?r|same output)\b", 3),
        (r"\bdataclass\b|\bregistry\b", 1),
    ],
    "terminal": [
        (r"\b(logs?|log files?)\b", 2),
        (r"\b(folder|directory|files? under|files? in)\b", 1),
        (r"\b(gzip|\.gz|tar|csv|tsv|json files?)\b", 1),
        (r"\b(bash|shell|script|command line|cron|grep|awk|sed|find)\b", 2),
        (r"\b(migrate|migration|rename files|delete files|dedupe|duplicates?)\b", 2),
        (r"\bwrite [`'\"]?[\w./-]+\.(txt|tsv|csv|json)\b", 2),
    ],
    "bugfix": [
        (r"\bbug(s| report)?\b", 2),
        (r"\b(fix|fixes|fixed)\b", 2),
        (r"\btraceback\b|\bexception\b|\bstack trace\b|\berror\b", 1),
        (r"\b(wrong|broken|does not|doesn't|should give|should be|returns? \[?\d)", 1),
        (r"\bcrash\w*\b|\bregression\b", 1),
    ],
}
# Tie-break order: more specific intents first, "bugfix" words appear in almost everything.
PRIORITY = ["tests", "refactor", "terminal", "bugfix"]

HARD_SIGNALS = [
    (r"\b(architecture|design (a|the) system|from scratch|new service|rewrite the whole)\b", "open_ended_design"),
    (r"\b(distributed|consensus|sharding)\b", "distributed_systems"),
]
RISK_RULES = [
    (r"\b(auth\w*|password|secret|credential|xss|csrf|sql injection|vulnerab\w*|encrypt\w*|crypto\w*|jwt|oauth)\b", "security"),
    (r"\b(payments?|stripe|charge the card|payouts?|card details)\b", "payments"),
    (r"\b(drop table|truncate table|rm -rf /|production database|prod database|delete production)\b", "data_deletion"),
    (r"\b(race condition|deadlock|thread[- ]safe|lock[- ]free|mutex|concurren\w*)\b", "concurrency"),
]
PATH_RE = re.compile(r"\b[\w./-]+\.(py|ts|tsx|js|go|rs|java|rb|php|cs|kt|sql|json|yaml|yml|toml|md)\b")


@dataclass
class Features:
    task_type: str
    type_scores: dict
    turn: str                 # "new_task" or "tool_loop"
    est_input_tokens: int
    n_messages: int
    has_tools: bool
    files_mentioned: int
    has_stacktrace: bool
    risk_flags: list = field(default_factory=list)
    hard_flags: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for b in content:
            if isinstance(b, dict) and b.get("type") in ("text", "input_text"):
                parts.append(b.get("text", ""))
        return "\n".join(parts)
    return ""


def _only_tool_results(content):
    return (isinstance(content, list) and content
            and all(isinstance(b, dict) and b.get("type") == "tool_result" for b in content))


def classify(text):
    low = text.lower()
    scores = {}
    for t, rules in TYPE_RULES.items():
        scores[t] = sum(w for pat, w in rules if re.search(pat, low))
    best = max(scores.values())
    if best < 2:
        return "other", scores
    for t in PRIORITY:
        if scores[t] == best:
            return t, scores
    return "other", scores


def extract(request):
    if "prompt" in request and "messages" not in request:
        messages = [{"role": "user", "content": request["prompt"]}]
    else:
        messages = [m for m in request.get("messages", []) if m.get("role") != "system"]
    users = [m for m in messages if m.get("role") in ("user", "tool")]
    last_user = users[-1] if users else {"content": ""}
    turn = "new_task"
    if last_user.get("role") == "tool" or _only_tool_results(last_user.get("content")):
        turn = "tool_loop"
    # The task is described by the latest human-written text; in a tool loop that is the
    # last user message that still has text in it.
    task_text = ""
    for m in reversed(users):
        txt = _text_of(m.get("content"))
        if txt.strip():
            task_text = txt
            break
    task_type, scores = classify(task_text)
    low = task_text.lower()
    total_chars = len(json.dumps(request, default=str))
    return Features(
        task_type=task_type,
        type_scores=scores,
        turn=turn,
        est_input_tokens=total_chars // 4,
        n_messages=len(messages),
        has_tools=bool(request.get("tools")),
        files_mentioned=len(set(m.group(0) for m in PATH_RE.finditer(task_text))),
        has_stacktrace=bool(re.search(r"traceback \(most recent call last\)|\bat [\w.$]+\([\w.]+:\d+\)", low)),
        risk_flags=[name for pat, name in RISK_RULES if re.search(pat, low)],
        hard_flags=[name for pat, name in HARD_SIGNALS if re.search(pat, low)],
    )
