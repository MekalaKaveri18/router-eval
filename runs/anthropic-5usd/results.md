# Results: anthropic-5usd

Reference model: **opus-5.5-high**. 12 tasks, 3 models, 36 scored attempts, total spend $2.1791.

Match rate = of the tasks the reference solved on every attempt, the share this model also solved on every attempt. Brackets are 95% Wilson intervals. With this few tasks per type, read the numbers as directions, not proof.

## All task types

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| opus-5.5-high | 100% (76%-100%, n=12) | 12 / 0 / 0 | 100% (76%-100%, n=12) | $0.1312 | $0.1312 | 4.8 |
| sonnet-5.5 | 100% (76%-100%, n=12) | 12 / 0 / 0 | 100% (76%-100%, n=12) | $0.0334 | $0.0334 | 3.8 |
| haiku-5.5 | 92% (65%-99%, n=12) | 11 / 0 / 1 | 92% (65%-99%, n=12) | $0.0033 | $0.0036 | 5.6 |

## bugfix (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| opus-5.5-high | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0758 | $0.0758 | 4.3 |
| sonnet-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0251 | $0.0251 | 4.7 |
| haiku-5.5 | 67% (21%-94%, n=3) | 2 / 0 / 1 | 67% (21%-94%, n=3) | $0.0020 | $0.0030 | 6.3 |

## tests (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| opus-5.5-high | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.1354 | $0.1354 | 3.3 |
| sonnet-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0510 | $0.0510 | 3.0 |
| haiku-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0029 | $0.0029 | 3.0 |

## refactor (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| opus-5.5-high | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.2487 | $0.2487 | 6.7 |
| sonnet-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0358 | $0.0358 | 3.7 |
| haiku-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0059 | $0.0059 | 7.3 |

## terminal (3 tasks)

| Model | Attempt pass rate | Solved / flaky / failed | Match rate vs reference | Mean $ per attempt | $ per accepted result | Mean steps |
|---|---|---|---|---|---|---|
| opus-5.5-high | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0647 | $0.0647 | 5.0 |
| sonnet-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0220 | $0.0220 | 3.7 |
| haiku-5.5 | 100% (44%-100%, n=3) | 3 / 0 / 0 | 100% (44%-100%, n=3) | $0.0023 | $0.0023 | 5.7 |

## Per task

| Task | Type | opus-5.5-high | sonnet-5.5 | haiku-5.5 |
|---|---|---|---|---|
| bugfix-csv-parser | bugfix | 1/1 | 1/1 | 0/1 |
| bugfix-split-amount | bugfix | 1/1 | 1/1 | 1/1 |
| bugfix-ttl-cache | bugfix | 1/1 | 1/1 | 1/1 |
| refactor-exporter-registry | refactor | 1/1 | 1/1 | 1/1 |
| refactor-extract-pricing | refactor | 1/1 | 1/1 | 1/1 |
| refactor-settings-dataclass | refactor | 1/1 | 1/1 | 1/1 |
| terminal-dedupe-assets | terminal | 1/1 | 1/1 | 1/1 |
| terminal-json-migrate | terminal | 1/1 | 1/1 | 1/1 |
| terminal-log-report | terminal | 1/1 | 1/1 | 1/1 |
| tests-semver | tests | 1/1 | 1/1 | 1/1 |
| tests-slugify | tests | 1/1 | 1/1 | 1/1 |
| tests-token-bucket | tests | 1/1 | 1/1 | 1/1 |
