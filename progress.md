# Progress

## Current Status
- 当前阶段：浏览器流程优化回归完成
- 最后更新时间：2026-04-26
- 当前 owner：Codex
- 当前负责事项：浏览器处理流程优化
- Graphify：skipped
- 三文件状态：active
- Next Action：等待用户确认是否提交 / 推送
- Blocked By：业务前端子仓库存在既有 `.env` diff-check 尾随空白噪声，不影响本轮触及文件

## Summary
已在不引入 `chrome-devtools-mcp` 的前提下优化浏览器流程：runner 增加默认诊断摘要和显式 strict flags，文档澄清 `explorer.exe` 与 CDP 自动化边界，新增浏览器产物忽略片段，并同步到业务项目。

## Delivery Metadata
- Requirement ID：workflow-tooling-router
- Feature ID：starter-pack-quality-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议：新增按需自动工具路由器

## Workflow Trace
| step | status | evidence |
|---|---|---|
| Superpowers | used | 读取 `using-superpowers` 和 `brainstorming`；本轮按用户明确同意继续实施 |
| brainstorming | light | 已评估三种方案，采用 tooling router |
| risk_tier | high | starter-pack 自动化和交付门禁选择逻辑改造 |
| project-context | used | 读取当前 starter-pack 规则、tooling-map、smoke/eval |
| requirements-to-plan | not-needed | 本轮不是业务 PRD 映射 |
| planning-with-files | manual | 根目录三文件已更新为第二阶段任务 |
| tooling-map | read | 以第一阶段 tooling-map 为输入 |
| tooling-router | run | 已实现 plan/run/validate，并通过 smoke 验证 |
| verification_matrix | checked | 已在 `task_plan.md` 记录 |
| Graphify | disabled | 不涉及图谱刷新 |
| ship-check | not-needed | 本轮不是业务交付，但已更新 ship-check 使用 router |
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

### 未验证
- 内容：尚未完成第二阶段提交和推送
- 原因：当前 `.git` 只读，需要临时仓库提交；GitHub DNS 仍可能失败
- 风险：远端仓库可能暂时没有本轮变更

## Reboot Check
| question | answer |
|---|---|
| 当前在哪个阶段？ | 收口中 |
| 当前目标是什么？ | 实现 tooling router，让工具按需自动启用 |
| 已经学到什么？ | 自动化边界必须是“自动路由已登记工具”，不是“自动安装和全量运行” |
| 已经完成什么？ | router、文档接入、smoke/eval 验证 |
| 下一步是什么？ | 提交到临时仓库并尝试推送 |

## Handoff
- 当前阶段：收口中
- 已完成：第二阶段实现和主要验证
- 正在做：提交推送
- 下一步：网络恢复后推送远端，必要时同步到 Codex Home / 业务项目
- 必须先读的文件：`task_plan.md`、`starter-pack/project/.agents/scripts/tooling-router.py`、`starter-pack/project/.agents/references/tooling-map.md`
- 归档建议：完成后复制三文件到 `.agents/tasks/20260425-tooling-router/`
- 当前最大风险：GitHub DNS 阻塞导致远端未更新
