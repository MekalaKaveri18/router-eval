# Results: gemini-all12

Reference model: **opus-5.5-high**. 12 tasks, 1 models, 12 scored attempts, total spend $0.0000.

Match rate = of the tasks the reference solved on every attempt, the share this model also solved on every attempt. Brackets are 95% Wilson intervals. With this few tasks per type, read the numbers as directions, not proof.

**The reference model was not run, so match rates are empty.**

## All task types

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| gemini-free | 67% (39%-86%, n=12) | 8 / 0 / 4 | n=0 | $0.0000 | $0.0000 | 14.5 |

## bugfix (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| gemini-free | 33% (6%-79%, n=3) | 1 / 0 / 2 | n=0 | $0.0000 | $0.0000 | 16.0 |

## tests (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| gemini-free | 67% (21%-94%, n=3) | 2 / 0 / 1 | n=0 | $0.0000 | $0.0000 | 12.7 |

## refactor (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| gemini-free | 67% (21%-94%, n=3) | 2 / 0 / 1 | n=0 | $0.0000 | $0.0000 | 17.3 |

## terminal (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| gemini-free | 100% (44%-100%, n=3) | 3 / 0 / 0 | n=0 | $0.0000 | $0.0000 | 12.0 |

## Per task

| Task | Type | gemini-free |
|---|---|---|
| bugfix-csv-parser | bugfix | 0/1 |
| bugfix-split-amount | bugfix | 0/1 |
| bugfix-ttl-cache | bugfix | 1/1 |
| refactor-exporter-registry | refactor | 1/1 |
| refactor-extract-pricing | refactor | 0/1 |
| refactor-settings-dataclass | refactor | 1/1 |
| terminal-dedupe-assets | terminal | 1/1 |
| terminal-json-migrate | terminal | 1/1 |
| terminal-log-report | terminal | 1/1 |
| tests-semver | tests | 1/1 |
| tests-slugify | tests | 1/1 |
| tests-token-bucket | tests | 0/1 |
