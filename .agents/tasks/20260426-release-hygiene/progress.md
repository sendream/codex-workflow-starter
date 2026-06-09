# Progress

## Current Status
- 当前阶段：发布治理优化验证完成
- 最后更新时间：2026-04-26
- 当前 owner：Codex
- 当前负责事项：从业务复杂任务复盘结果反向优化 starter-pack
- Graphify：skipped
- 三文件状态：archived
- Archive note：reference-only historical progress; do not treat as current task state.
- Next Action：远端 `main` 需要先集成未知提交 `ef7c895`，当前已推送到分支 `codex/release-hygiene-20260426`
- Blocked By：GitHub SSH pack fetch/push main 不稳定；main 非 fast-forward，不能安全直接推送

## Summary
已完成发布治理优化：修复 tooling-map 占位符对 router 的误判，新增 release hygiene 三个状态区块，并让 ship-check / smoke / eval 覆盖 dirty worktree、验证豁免、UI 回归证据和归档路径一致性。

## Delivery Metadata
- Requirement ID：workflow-release-hygiene
- Feature ID：starter-pack-quality-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议：新增发布级任务变更清单、验证豁免和 UI 证据治理

## Workflow Trace
| step | status | evidence |
|---|---|---|
| Superpowers | used | 读取 `using-superpowers`、`brainstorming`、`test-driven-development`；沿用上一轮设计确认后实施 |
| brainstorming | light | 上轮评估提出 release hygiene 优化点，用户确认开始优化 |
| risk_tier | high | starter-pack 交付门禁、模板和 router 行为变更 |
| project-context | used | 读取当前 starter-pack 规则、router、模板、skills、smoke/eval |
| requirements-to-plan | not-needed | 本轮不是业务 PRD 映射 |
| planning-with-files | manual | 根目录三文件已更新发布治理优化 addendum |
| tooling-map | read | 修复默认候选工具占位符策略 |
| tooling-router | run | smoke 覆盖 plan/run/block/validate 和 legacy placeholder safe behavior |
| verification_matrix | checked | 本轮验证见 Release Hygiene 优化验证 |
| Graphify | disabled | 不涉及图谱刷新 |
| ship-check | not-needed | 本轮不是业务交付，但已更新 ship-check 发布治理规则 |
| code_review | local-checklist | 已按 diff 和验证收口，未升级 Superpowers review |

## Completed
- [x] 重试推送第一阶段提交
- [x] 确认推送失败仍为 DNS 解析问题
- [x] 形成第二阶段设计：router 自动选择/运行，不自动安装，不默认全量
- [x] 更新根目录三文件为第二阶段任务
- [x] 新增 `tooling-router.py`
- [x] 新增 `case-18-tooling-router.md`
- [x] 更新 AGENTS、code_review、skills、templates、tooling-map、README、方案总文档
- [x] 完成 base/full/eval/负向/contract 主要验证
- [x] 完成浏览器流程优化红灯验证
- [x] 完成 runner 诊断、strict flags、截图路径和 URL 脱敏验证
- [x] 同步业务项目 browser regression 文件和前端子仓库 `.gitignore`
- [x] 完成 starter / 业务项目 browser smoke 与真实 Windows Chrome 启停验证
- [x] 完成 release hygiene 红灯验证
- [x] 修复 tooling-map 占位符安全默认值和 router legacy placeholder 行为
- [x] 新增 `Changed Files Manifest`、`Verification Waivers`、`Browser / UI Evidence`
- [x] 新增 `case-19-release-hygiene.md`
- [x] 完成 base/full/eval/负向/contract/diff 验证

## In Progress
- [ ] 无

## Next
- [ ] 用户确认后提交 / 推送

## Validation

### 已验证
| command / check | result | conclusion |
|---|---|---|
| `git -C /tmp/codex-workflow-commit.mKjxqz push origin main` | exit 128，DNS 解析失败 | 第一阶段暂不能推送，非认证问题 |
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`（红灯阶段） | exit 1 | 新断言能捕获缺失 router |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`（红灯阶段） | exit 1，缺少 case-18 | eval 能捕获缺失 router case |
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | exit 0 | base smoke 通过，覆盖 router plan/run/block/validate |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | exit 0 | eval 通过 |
| full profile 临时 git repo smoke | exit 0 | full profile 叠加后通过 |
| 删除临时项目 case-18 后运行 eval | exit 1 | 负向 eval 有效 |
| `python3 -m py_compile ... && bash -n ... && sh -n ...` | exit 0 | 脚本语法通过 |
| `bash starter-pack/scripts/verify-starter-pack-contract.sh` | exit 0 | starter hook 合同通过 |

### WSL / Windows 兼容性修复验证
| command / check | result | conclusion |
|---|---|---|
| full smoke 红灯 | 失败于 `hook dispatcher runs bash smoke runner` | 回归断言能捕获 Stop hook 用 `sh` 跑 Bash runner 的问题 |
| browser smoke 红灯 | 失败于 Chrome stop 参数内联和 `--playwright-dir` | 回归断言能捕获 WSL env 传递和 runner 依赖策略问题 |
| starter contract 红灯 | 失败于 pycache 过滤断言 | 回归断言能捕获初始化污染问题 |
| `bash starter-pack/scripts/verify-starter-pack-contract.sh` | `Starter pack contract passed` | apply 脚本 pycache 过滤合同通过 |
| full profile 临时初始化 + smoke | `Smoke passed`, `pycache_in_init=0` | full 初始化不再复制 Python 缓存，hook-dispatch 回归通过 |
| windows-browser-regression profile smoke | `Windows browser regression smoke passed` | Chrome stop 参数内联和 `--playwright-dir` 断言通过 |
| 业务项目 `bash .agents/scripts/verify-workflow-smoke.sh` | `Smoke passed` | 已同步业务项目 workflow，并通过 smoke |
| 业务项目 `sh .agents/scripts/hook-dispatch.sh stop` | `latest_smoke_tail=Smoke passed`, `dirty_flag=no` | 真实 Stop hook 自动 smoke 路径已修复 |
| Windows Chrome 9334 启动 / CDP / stop | stop 后 `cdp_9334_after_stop_rc=28` | 独立端口 Chrome 可启动、可检查、可停止 |
| `--playwright-dir` fake runner | 报 `fetch failed` 而不是 `playwright dependency is missing` | runner 已能从独立目录解析 Playwright，失败点推进到 CDP 连接 |

### 浏览器流程优化验证
| command / check | result | conclusion |
|---|---|---|
| browser smoke 红灯 | 失败 13 项：缺 runner 诊断、strict flags、截图、文档边界和产物策略 | 新断言能捕获本轮目标缺口 |
| gitignore snippet 红灯 | 失败 4 项：缺 `.agents/templates/browser-regression-gitignore.md` | 新断言能捕获产物忽略策略缺口 |
| `bash starter-pack/profiles/windows-browser-regression/project/.agents/scripts/verify-windows-browser-regression-smoke.sh` | `Windows browser regression smoke passed` | starter browser profile 通过 |
| 业务项目 `bash .agents/scripts/verify-windows-browser-regression-smoke.sh` | `Windows browser regression smoke passed` | 业务项目 browser profile 同步通过 |
| fake CDP + fake Playwright runner | `default_rc_zero`、`strict_rc_nonzero`、诊断四类、截图、URL 脱敏均 pass | runner 行为不是只靠 grep 验证 |
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | `Smoke passed` | base workflow 未被破坏 |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | `Workflow evals passed` | eval 未被破坏 |
| `bash starter-pack/scripts/verify-starter-pack-contract.sh` | `Starter pack contract passed` | starter 合同未被破坏 |
| full + browser profile 临时初始化后 smoke | `Smoke passed` / `Windows browser regression smoke passed` | full 与 browser profile 可叠加 |
| 业务项目 `bash .agents/scripts/verify-workflow-smoke.sh` | `Smoke passed` | 业务项目 workflow 未被破坏 |
| 业务项目 `sh .agents/scripts/run-workflow-evals.sh` | `Workflow evals passed` | 业务项目 eval 未被破坏 |
| Windows Chrome 9337 start / cdp-check / stop | stop 后 CDP 不可访问 | 真实 WSL -> Windows Chrome 链路可用 |
| `git diff --check` | exit 0 | 方案仓库本轮 diff 无空白错误 |
| 业务前端 `git diff --check -- .gitignore` | exit 0 | 本轮触及 `.gitignore` 无空白错误 |
| 业务前端全量 `git diff --check` | exit 2，既有 `.env` 尾随空白 / BOM | 历史噪声，不属于本轮改动 |

### Release Hygiene 优化验证
| command / check | result | conclusion |
|---|---|---|
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`（红灯阶段） | exit 1，9 项失败 | 新断言能捕获 tooling-map 占位符、三文件发布治理字段和 router legacy placeholder 缺口 |
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | `Smoke passed` | base smoke 通过，覆盖 legacy placeholder safe behavior |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | `Workflow evals passed` | eval 正向通过，包含 `case-19-release-hygiene.md` |
| 删除临时项目 `case-19-release-hygiene.md` 后运行 eval | exit 1，缺少 case-19 | 负向 eval 有效 |
| `python3 -m py_compile ... && bash -n ... && sh -n ...` | exit 0 | router 和 smoke/eval 脚本语法通过 |
| `bash starter-pack/scripts/verify-starter-pack-contract.sh` | `Starter pack contract passed` | starter 合同未被破坏 |
| full profile 临时 git repo 初始化后 smoke | `Smoke passed` | full overlay 后仍保留 release hygiene 和 router 断言 |
| `git diff --check` | exit 0 | 本轮 diff 无空白错误 |

### 未验证
- 内容：远端 `main` 尚未更新到本轮提交
- 原因：远端 `main` 当前为 `ef7c895`，本地 `main` 不是 fast-forward；fetch 该远端提交时 SSH pack 传输超时，不能安全 merge/rebase
- 风险：GitHub 默认 `main` 暂时没有本轮变更；已推送备份分支 `codex/release-hygiene-20260426`

## Reboot Check
| question | answer |
|---|---|
| 当前在哪个阶段？ | 收口中 |
| 当前目标是什么？ | 把业务复杂任务复盘暴露出的发布治理缺口固化到 starter-pack |
| 已经学到什么？ | release 任务最容易漏的是 dirty worktree 归因、验证豁免、UI 证据和 stale archive path |
| 已经完成什么？ | router 占位符修复、release hygiene 模板、skills/rules/smoke/eval 和文档更新 |
| 下一步是什么？ | 网络稳定后 fetch 远端 `main`，再 merge/rebase 本轮分支并快进 main |

## Handoff
- 当前阶段：收口中
- 已完成：release hygiene 优化、主要验证、业务项目同步、远端分支推送
- 正在做：等待远端 main 可安全集成
- 下一步：网络稳定后 fetch 远端 `main`，再 merge/rebase 本轮分支并快进 main
- 必须先读的文件：`task_plan.md`、`progress.md`、`starter-pack/project/.agents/templates/progress.md`、`starter-pack/project/.agents/skills/ship-check/SKILL.md`
- 归档建议：完成后复制三文件到 `.agents/tasks/20260426-release-hygiene/`
- 归档状态：not-archived
- 当前最大风险：远端 `main` 未更新；本轮变更在远端分支 `codex/release-hygiene-20260426`
