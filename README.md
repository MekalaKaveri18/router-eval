# Coding eval + router

Two parts:

1. **Eval harness**: runs coding tasks on several models with the same agent loop, scores each attempt with hidden tests, and writes `results.md` plus `labels.jsonl` (per task and model: passes, cost, whether it matched Opus 5.5).
2. **Router**: picks a model per request. It only moves a request off the reference (Opus 5.5 high) when the eval labels show a cheaper model passes that task type often enough. With no labels it sends everything to the reference. It ships with a simulator that scores any router's choices, including yours, on the same eval run.

## Results so far

Two real runs are in `runs/`, with the full trace of every attempt.

**Claude 5.5 family** (`runs/anthropic-5usd/`, 12 tasks x 1 attempt, Docker sandbox, $2.18 total):

| Model | Passed | $ per attempt | Total $ | Mean steps |
|---|---|---|---|---|
| Opus 5.5 high (reference) | 12/12 | $0.131 | $1.57 | 4.8 |
| Sonnet 5.5 | 12/12 | $0.033 | $0.40 | 3.8 |
| Haiku 5.5 | 11/12 | $0.003 | $0.04 | 5.6 |

- Haiku's one fail is real: on `bugfix-csv-parser` its parser raises "unterminated quoted field" on one of the hidden cases.
- Refactor tasks are where Opus costs the most: $0.25 per attempt and 6.7 steps, vs $0.04 and 3.7 steps for Sonnet.
- Sonnet found a bug in my own task: in `tests-slugify` the reference "fixed" version still trimmed a multi-character separator with `str.strip`, so Sonnet's correct test failed against it. I fixed the reference and reran that task for all three models (all pass). The three attempts graded before the fix are kept in `runs/anthropic-5usd/superseded/`. The $2.18 includes them.
- Costs are token counts x list price, so they can differ slightly from the bill.

**Gemini 3.5 Flash-Lite, free tier** (`runs/gemini-all12/`, 12 tasks x 1 attempt, $0): 8/12. It failed `bugfix-csv-parser` (same mid-field quote), `bugfix-split-amount` (crashes on float weights), `refactor-extract-pricing` (changed the order errors are raised in) and `tests-token-bucket` (its own test was wrong). It took 14.5 steps on average, about three times Opus. This run was graded before the slugify fix.

**Router on the Claude run** (`runs/anthropic-5usd/router_eval.md`):

| Policy | Pass rate | Cost | Saving |
|---|---|---|---|
| always Opus | 100% | $1.57 | 0% |
| this router (leave-one-task-out) | 100% | $1.57 | 0% |
| cheapest model that passed (upper bound) | 100% | $0.07 | 96% |

The router kept everything on Opus, and that's the rule working, not a bug. Leave-one-task-out means each task is routed using only the other 2 tasks of its type, so with 1 attempt per task a cheaper model has at most 2/2 passes. To qualify it needs 7/7 (the 30% quantile of Beta(1+k, 1+n-k) has to reach 0.85). 4 attempts per task gets there, about $6 more for the three Claude models. The upper bound shows how much is on the table: Haiku would have handled 11 of 12 tasks.

## What has been verified

- All 12 task checks are verified in Docker: each check fails on the starting repo and passes on the reference solution (`python -m harness validate`).
- Test doubles run the full pipeline: `oracle` applies the reference solution and passes 24/24, `noop` changes nothing and passes 0/24.
- The sandbox has no network and no `.git`, and long commands are killed at the timeout.
- 19 unit tests (`python -m pytest`) cover stats, pricing, caps, the budget guard, labels, router rules, leave-one-out simulation, and both providers' parsing of real SDK responses.

## Quick start

Needs Python 3.12, Docker running, and the SDKs:

```
pip install -r requirements.txt
python -m harness doctor          # Docker, tasks, which API keys are set
python -m harness validate        # proves every check fails before the fix and passes after
```

Put API keys in `.env` (copy `.env.example`, keep the example blank). `.env` is git-ignored, and variables already set in your shell win. Anthropic models use `ANTHROPIC_API_KEY` (or an `ant auth login` profile). Others use the env var named in `config/models.json`.

The Claude run above was:

```
python -m harness run --models opus-5.5-high,sonnet-5.5,haiku-5.5 --attempts 1 --run runs/anthropic-5usd --budget-usd 4.5 --hard-budget-usd 5 --parallel 1
python -m router simulate --run runs/anthropic-5usd
```

Two budget limits, both counted on everything the run folder has spent (kept in `spend.json`, updated after every model call, so reruns never hide money already spent):

- `--budget-usd` (soft): once crossed, it logs a warning and starts no new attempts. Running ones finish.
- `--hard-budget-usd` (hard): no model call starts if its worst case (full context at the highest input rate plus a full `max_tokens` of output) could push the total past it. The attempt stops as `budget_cap`.

Rerun the same command to resume: finished attempts are skipped, and attempts that hit an API error or the hard cap are retried. Output:

- `results.md`: tables per task type and per task
- `labels.jsonl`: one row per task x model
- `attempts/<model>/<task>/a<k>.json`: the full trace of every attempt (every model call, tool call, output, token count and cost), plus the check's output

## Tasks

12 tasks, 3 per type, written for this eval, so no model has seen them. All are small Python repos that use only the standard library, so the container needs no network.

| Task | Type | What it takes |
|---|---|---|
| bugfix-ttl-cache | bug fix | three reported bugs in an LRU cache with TTL |
| bugfix-split-amount | bug fix | weighted money split that loses cents; exact rounding rules |
| bugfix-csv-parser | bug fix | escaped quotes, trailing empty field, CRLF; checked against Python's `csv` module |
| tests-semver | test writing | tests that catch a SemVer prerelease bug |
| tests-token-bucket | test writing | tests that catch a missing capacity cap |
| tests-slugify | test writing | tests that catch a truncation bug |
| refactor-extract-pricing | refactor | merge duplicated pricing into one module |
| refactor-exporter-registry | refactor | if/elif chain to a registry with a decorator |
| refactor-settings-dataclass | refactor | dict config to a frozen dataclass |
| terminal-log-report | terminal | 5xx counts per path across plain and gzipped logs |
| terminal-json-migrate | terminal | migrate JSON records to a new schema, drop duplicates |
| terminal-dedupe-assets | terminal | delete byte-identical files, keep the first by path |

How each type is checked:

- **Bug fix:** hidden tests plus a copy of the original tests, so editing the visible tests doesn't help.
- **Test writing:** the model's tests must fail against the shipped (buggy) code and pass against a correct version. The package is restored from hidden copies for both runs, so editing the source doesn't help.
- **Refactor:** behavior must match the original code on hundreds of generated inputs, errors and messages included. A structure check (AST and runtime) confirms the refactor was actually done.
- **Terminal:** the end state is compared with expected results built by `tasks/_generators/make_terminal_data.py` (deterministic, can be rebuilt).

## How results are counted

- Same agent loop for every model: one `bash` tool, at most 40 steps, stop when one call's context reaches 200k tokens, 120 s per command.
- Scoring runs in a fresh container that only gets a copy of the workspace, so changes the agent made outside the repo (system Python, background processes) can't affect the check.
- Solved = every attempt passed; flaky = some did; failed = none.
- Match set = tasks the reference solved on every attempt. Match rate = share of the match set the model also solved.
- Cost per accepted result = all spend / passing attempts, so retries count.
- 95% Wilson intervals everywhere. With 3 tasks per type these are directions, not proof.
- Attempts that hit an API or Docker error, or the hard budget cap, are left out of every number and listed separately.
- No server-side fallbacks: if a model refuses, that's recorded as a refusal, because a fallback model answering would score the wrong model.

## The router

```
python -m router route --request req.json --labels runs/anthropic-5usd/labels.jsonl
python -m router distribution --requests requests.jsonl --labels runs/anthropic-5usd/labels.jsonl --out decisions.jsonl
python -m router simulate --run runs/anthropic-5usd [--decisions your_router.jsonl]
python -m router serve --labels runs/anthropic-5usd/labels.jsonl --port 8787     # POST /route, GET /models
```

How it decides, per request:

1. **Features** (`router/features.py`): task type, whether this turn is a new task or a tool-loop turn, size, files mentioned, stack traces, risk words. The task-type classifier is a keyword baseline. It types 11 of the 12 eval prompts correctly; the 12th (`bugfix-split-amount`) falls to "other", which goes to the reference. I didn't tune it on the eval prompts. The next step is to replace it with a model trained on your traffic.
2. **Hard rules:** GDPR tier limit (`"routing": {"max_tier": "A"}`), context window, risk flags (security, payments, data deletion, concurrency) and unknown task types all force the reference. A tool-loop turn stays on the session's model when `sticky_model` is given, because prompt cache and thinking blocks are model-scoped.
3. **Evidence:** for each candidate and task type, k passing attempts out of n, counted only on tasks the reference solved. With a uniform prior, the posterior is Beta(1+k, 1+n-k). A candidate qualifies when it has at least 4 attempts and the 30% quantile of that posterior is at least 0.85 (`router/config.json`). In practice that means 7 passes in a row.
4. **Choice:** the cheapest expected cost among qualifying models, where expected cost = measured cost + (1 - p) x reference cost (the escalation when it fails).

The simulator trains leave-one-task-out, so it never routes a task using that task's own outcome. It compares: always-reference, this router, your router (if you pass decisions), and cheapest-that-passed (uses the answers, so it's the upper bound on savings). Each comparison is reported with and without escalation on failure.

**To compare with your router:** send your router the 12 task prompts and save its choices as JSONL lines of `{"task_id": "...", "model": "<key from config/models.json>"}`, then pass that file with `--decisions`. Or point your harness at `POST /route`.

## Known limits

- 12 tasks, not the 30 in the plan, and all in Python. Adding a task means adding a folder with `task.json`, `repo/`, `hidden/check.py` and `solution/`, then running `validate`.
- 1 attempt per task so far. That's enough to see that Sonnet and Haiku hold up on these tasks, not enough for the router to move traffic.
- GPT-6.2 Sol, Scaleway Qwen and Opus medium are configured but not run yet. Check their model ids and prices against the providers before a paid run.
- `--sandbox local` exists only for developing the harness. It has no isolation and refuses real models.
- The checks trust Python code inside the workspace, because that code is what's being tested. A model that deliberately planted a module shadowing the standard library (for example its own `unittest`) could fool a check. The traces would show it.
- The keyword classifier is a baseline, not the product.

## Layout

```
config/models.json      models, prices, GDPR tier, context
harness/                agent loop, providers, sandbox, runner, report, budget guard
router/                 features, policy, simulator, HTTP server, config.json
tasks/<id>/             task.json, repo/, hidden/, solution/
tasks/_generators/      rebuilds terminal task data
runs/                   real runs: anthropic-5usd/, gemini-all12/
tests/                  unit tests
```
