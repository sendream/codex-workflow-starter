# Progress

## Status
- 当前阶段：completed
- 更新时间：2026-05-17
- 任务：`20260517-token-context-hygiene`

## Changed Files Manifest
| category | files | status | notes |
|---|---|---|---|
| context hygiene | `starter-pack/project/.rgignore`, `.geminiignore`, `.repomixignore`, `.aiderignore` | added | default exclude generated evidence / archives / sensitive local files |
| dirty classifier | `starter-pack/project/.agents/scripts/classify-worktree-dirty.py` | modified | added context summary mode |
| planning | `starter-pack/project/.agents/skills/planning-with-files/SKILL.md` | modified | ordinary bugfix no longer triggers Behavior Scenarios by itself |
| ship-check | `starter-pack/project/.agents/skills/ship-check/SKILL.md` | modified | core / release extension split |
| context routing | `starter-pack/project/AGENTS.md`, `project-context`, `code_review.md`, `.agents/tasks/README.md` | modified | low-noise search/status and summary-first archive rules |
| eval / smoke | `verify-workflow-smoke.sh`, `run-workflow-evals.sh`, case files | modified | regression coverage |
| workflow-state | `task_plan.md`, `findings.md`, `progress.md` | modified | active handoff updated |

## Validation
| check | result | command | exit code | artifact / log |
|---|---|---|---|---|
| source syntax quick check | pass | `bash -n ... && sh -n ... && python3 -m py_compile ...` | 0 | terminal output |
| source base smoke | pass | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | 0 | terminal output |
| source workflow eval | pass | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | 0 | `.agent-state/runs/20260517-token-context-hygiene/source-workflow-evals.log` |
| kxslyy sync | pass | selective file sync from starter pack; project references patched only for WSL repaired/fallback wording | 0 | business project git status |
| kxslyy smoke | pass | `cd kxslyy && bash .agents/scripts/verify-workflow-smoke.sh` | 0 | `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agent-state/runs/20260517-token-context-hygiene/kxslyy-smoke.log` |
| kxslyy workflow eval | pass | `cd kxslyy && sh .agents/scripts/run-workflow-evals.sh` | 0 | `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy/.agent-state/runs/20260517-token-context-hygiene/kxslyy-workflow-evals.log` |
| kxslyy context hygiene spot check | pass | `rg --files ... | wc -l` and `classify-worktree-dirty.py --summary` | 0 | noisy count `0`; dirty summary saved under business run dir |
| diff whitespace | pass | `git diff --check` for source and synced business workflow files | 0 | source/business diff-check logs |

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| TOK-A1 default context hygiene | TOK-S1 | pass | source smoke/eval + kxslyy noisy count `0` | PASS | source/business run logs | default `rg --files` excludes Graphify, agent-state, task archives, pem paths |
| TOK-A2 dirty summary | TOK-S2 | pass | source eval + kxslyy summary output | PASS | source/business run logs | summary groups workflow/source/runtime/generated/archive noise separately |
| TOK-A3 trigger narrowing | TOK-S3 | pass | source + kxslyy smoke passed | PASS | source/business run logs | ordinary single-point bugfix no longer naked-trigger Behavior Scenarios |
| TOK-A4 ship-check split | TOK-S3 | pass | source + kxslyy smoke passed | PASS | source/business run logs | core / release extension split retained |
| TOK-A5 archive summary-first | TOK-S1 | pass | source + kxslyy smoke passed | PASS | source/business run logs | archive README requires `summary.md` first |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Handoff
- kxslyy 已同步；同步方式为选择性复制通用 workflow 文件，未覆盖项目专属 references。
- kxslyy 项目知识仅 patch 了 WSL OpenSSH section，使其从“永久坏路径”更新为“已验证稳定入口 + fallback”。
- 不删除业务项目历史证据和 runtime 文件；本轮只加默认忽略 / 低噪声视图 / 流程税收窄。
- 剩余风险：业务项目仍有 tracked `.env`、runtime data、Graphify 输出和大量 source dirty；后续如要治理 Git 索引污染，应单独做 staged/tracked cleanup 任务。
