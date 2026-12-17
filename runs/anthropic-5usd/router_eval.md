# Router evaluation

Reference: **opus-5.5-high**. 12 tasks in the run, 12 of them solved by the reference on every attempt (the match set).

Pass rate and cost use what each chosen model actually did on that task in the run. Saving is against sending every task to the reference.

## Match set, no escalation

| Policy | Pass rate | Cost | Saving vs reference | Distribution |
|---|---|---|---|---|
| always-reference | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| this router (leave-one-task-out) | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| cheapest-that-passed (upper bound) | 100% | $0.0689 | 96% | haiku-5.5 11, sonnet-5.5 1 |

## Match set, escalate on failure

| Policy | Pass rate | Cost | Saving vs reference | Distribution |
|---|---|---|---|---|
| always-reference | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| this router (leave-one-task-out) | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| cheapest-that-passed (upper bound) | 100% | $0.0689 | 96% | haiku-5.5 11, sonnet-5.5 1 |

## All tasks, no escalation

| Policy | Pass rate | Cost | Saving vs reference | Distribution |
|---|---|---|---|---|
| always-reference | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| this router (leave-one-task-out) | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| cheapest-that-passed (upper bound) | 100% | $0.0689 | 96% | haiku-5.5 11, sonnet-5.5 1 |

## All tasks, escalate on failure

| Policy | Pass rate | Cost | Saving vs reference | Distribution |
|---|---|---|---|---|
| always-reference | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| this router (leave-one-task-out) | 100% | $1.5739 | 0% | opus-5.5-high 12 |
| cheapest-that-passed (upper bound) | 100% | $0.0689 | 96% | haiku-5.5 11, sonnet-5.5 1 |

## Router decisions per task

| Task | True type | Router's type | Model | Reason |
|---|---|---|---|---|
| bugfix-csv-parser | bugfix | bugfix | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| bugfix-split-amount | bugfix | other | opus-5.5-high | reference model forced: task type not recognized |
| bugfix-ttl-cache | bugfix | bugfix | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| refactor-exporter-registry | refactor | refactor | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| refactor-extract-pricing | refactor | refactor | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| refactor-settings-dataclass | refactor | refactor | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| terminal-dedupe-assets | terminal | terminal | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| terminal-json-migrate | terminal | terminal | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| terminal-log-report | terminal | terminal | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| tests-semver | tests | tests | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| tests-slugify | tests | tests | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
| tests-token-bucket | tests | tests | opus-5.5-high | no cheaper model has enough measured evidence for this task type |
