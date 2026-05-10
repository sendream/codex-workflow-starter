# Progress

## Status
- 当前阶段：completed
- 更新时间：2026-05-10
- 结论：确定性回归硬化已实现，验证已通过。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | 读取 TDD 与 verification-before-completion；未创建分支或 worktree |
| brainstorming | light | 基于前序 Gemini/Codex 评审后的用户确认方案执行 |
| risk_tier | standard | 修改 workflow 核心脚本、eval、smoke 和 CI contract |
| impact_scope | file-linked | 不改业务项目、不改 Codex Home |
| read_before_decide | done | 已复核 eval runner、hooks runtime、tooling-router、full profile smoke 和 CI workflow |
| TDD red | done | 新增 eval 后先跑失败：Graphify no-auto-refresh、hooks strict 未实现 |
| Graphify | hardened | `tooling-router.py --mode run` 跳过 `graphify` 工具类 |
| hooks_runtime | hardened | 新增 `--fail-on-broken`、`--fail-on-degraded`、`--fail-on-duplicate-command-event` |
| push_gate | not-requested | 本轮用户未要求提交/推送 |
| business_sync | not-requested | 本轮不同步业务项目 |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| workflow scripts | `run-workflow-evals.sh`, `verify-hooks-runtime.sh`, `tooling-router.py`, base/full `verify-workflow-smoke.sh` | modified | 新增 deterministic negative regressions 和 strict mode |
| CI | `.github/workflows/workflow-contract.yml` | modified | 扩展现有 workflow contract，增加 hooks strict regression |
| docs / eval docs | `starter-pack/README.md`, `workflow-details.md`, `case-28`, `case-29`, `codex_multi_project_final_total_v5.md` | modified | 同步新边界和验证覆盖 |
| workflow-state | `task_plan.md`, `findings.md`, `progress.md` | modified | 根三文件同步 |
| generated artifacts | none | checked | `__pycache__` 已删除 |
| business projects | none | unchanged | 本轮未同步业务项目 |

## Validation
| check | result | evidence | conclusion |
|---|---|---|---|
| TDD red | pass | 新增 eval 后运行 `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | 失败符合预期：Graphify no-auto-refresh 与 hooks strict 未实现 |
| shell / python syntax | pass | `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && sh -n starter-pack/project/.agents/scripts/verify-hooks-runtime.sh && python3 -m py_compile starter-pack/project/.agents/scripts/tooling-router.py` | 通过 |
| base workflow eval | pass | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | 通过，含 5 个 behavior eval |
| base smoke | pass | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | 通过 |
| starter contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | 通过 |
| full profile smoke | pass | temp repo apply `--profile full --merge-hooks` 后运行 smoke | 通过 |
| hooks strict direct regression | pass | duplicate Stop command hooks + `--fail-on-duplicate-command-event` | strict mode 返回非零，JSON 显示 duplicate event |
| diff whitespace | pass | `git diff --check` | 通过 |
| dirty classifier | pass | `classify-worktree-dirty.py --format json` | sensitive=0, generated=0, large=0 |

## Final Evidence Ledger
| acceptance id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|
| A1 hooks strict | PASS | workflow eval + direct regression | PASS | `verify-hooks-runtime.sh` | 默认诊断，显式 strict 才阻断 |
| A2 Graphify no-auto-refresh | PASS | workflow eval | PASS | `tooling-router.py` | `graphify` 工具类 run 模式跳过 |
| A3 staged risk blocker | PASS | workflow eval | PASS | `classify-worktree-dirty.py` | staged `.env` 触发 `--fail-on-risk` |
| A4 CI contract | PASS | contract script + direct snippet | PASS | `.github/workflows/workflow-contract.yml` | 现有 CI 增加 hooks strict regression |
| A5 docs consistency | PASS | smoke + diff review | PASS | README / workflow-details / case-28 / case-29 / 总方案 | 脚本与文档一致 |

## Verification Script Capture
| script | captured path | sha256 | command | output artifact | status |
|---|---|---|---|---|---|
| not-needed | none | not-needed | not-needed | not-needed | not-needed |

## Tooling Gap Debt
| tool class | gap | first seen | repeat count | owner | alternative evidence | due / refresh when | status |
|---|---|---:|---:|---|---|---|---|
| none | none | not-needed | 0 | not-needed | not-needed | not-needed | closed |

## Red-Team Review
- 当前结论：未发现阻断项。
- 已守住边界：不引入外置 runner；不默认启用 Graphify；不改业务项目；不改 Codex Home；不新增依赖；不把 external skill 伪装成 router 自动化测试。

## Next Action
- 等待用户决定是否需要提交 / 推送，或是否同步到业务项目。

## Handoff
- 当前阶段：completed。
- 已完成：实现、文档、CI、base/full 验证。
- 下一步：可选 commit / push 或业务项目同步。
- 背景备注：前序业务同步中 `/home/lsy/fish_asr` hooks runtime 仍因 project trust unknown 处于 degraded，本轮未处理全局 trust。
