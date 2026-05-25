# Findings

## Active Task
- `20260525-validator-map`

## Findings
| finding | evidence | decision |
|---|---|---|
| Validator count has grown enough that agents may not know which deterministic check to run. | third-party critique, current validator list | add lightweight map |
| A validator map can reduce token spend if it remains an index, but can increase flow tax if treated as a new gate. | current fast path goals | explicitly mark as index-only / not a gate |
| Full structural splits are useful but riskier than a single reference index. | prior convergence review | defer large split; add map first |

## Decisions
| decision | result | reason |
|---|---|---|
| Add `.agents/references/validator-map.md` | accepted | centralizes validator selection without copying gate logic |
| Add root routing row to `AGENTS.md` | accepted | exposes the map when validator choice is unclear or workflow validators change |
| Add workflow-details pointer | accepted | keeps validator selection near tooling integration |
| Protect with base/full smoke | accepted | prevents missing or stale map in starter-pack profiles |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `validator-map.md` | promote | created | validator selection ambiguity | high | validators/gates/templates change | index deterministic checks without adding a gate |
| `AGENTS.md` | promote | updated | strong routing needs validator map pointer | high | routing changes | keep discovery cheap |
| `workflow-details.md` | promote | updated | tooling integration needs validator index pointer | high | validator map changes | avoid duplicating validator rules |
| `verify-workflow-smoke.sh` | promote | updated | reference must be protected in base/full | high | map entries change | keep starter-pack copy consistent |

## Reboot Facts
- 当前 active task：`20260525-validator-map`。
- 当前阶段：validation complete。
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` starter-pack/workflow 文件；不允许改业务项目、部署、commit 或 push。
- 已验证：shell syntax、base smoke、workflow evals、full profile apply+smoke、active task migration、`git diff --check` 均通过；证据见 `.agent-state/runs/20260525-validator-map/outputs/`。
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
