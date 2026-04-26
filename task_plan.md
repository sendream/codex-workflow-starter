# Task Plan

## Task
第二阶段优化：实现按需自动工具路由，让 `tooling-map.md` 能驱动工具选择、验证和阻断策略。

## Current phase
- 阶段：收口中
- 最近计划同步时间：2026-04-26

## Goal
- [x] 新增 repo-local `tooling-router.py`，自动读取 `task_plan.md` 和 `tooling-map.md`
- [x] 支持 `plan / run / validate` 三种模式
- [x] 按 `Risk Tier`、`Verification Matrix`、工具状态和阻断策略自动选择工具
- [x] 不自动安装工具，不默认运行所有工具，不自动扩张 hooks
- [x] 更新 `ship-check`、`code_review.md`、`AGENTS.md` 使用 router
- [x] 新增 smoke/eval 覆盖 router 正向和负向行为
- [x] 更新方案文档和 README

## Traceability
- Requirement ID：workflow-tooling-router
- Feature ID：starter-pack-quality-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议：新增按需自动工具路由器

## Risk Tier
- Tier：high
- 理由：该改动会影响长期项目验证和交付门禁选择。
- 流程强度：full complex path

## Requirement Contract
- 需求来源：用户要求“第二阶段优化”，重点是“全自动化按需启用各个工具”，并要求深度评估融合方案。
- 目标：让工具启用从人工判断变为自动路由，同时保持低流程税。
- 非目标：不自动安装第三方工具；不默认跑全量扫描；不把工具接入 `.codex/hooks.json`；不修改 Codex Home 或业务项目。
- 验收标准：base/full smoke、eval、router 单元场景、负向场景、diff check 通过。
- 变更边界：starter-pack base + full profile smoke + 文档；global 不改。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. hooks 自动运行所有工具：最自动，但流程税高、误阻断风险高
  2. 只靠文档提示手动运行工具：流程轻，但长期项目容易漏检
  3. 新增 tooling router：自动选择并运行已登记工具，按阻断策略收口
- Decision：采用 tooling router
- Trade-offs：增加一个脚本和一组测试，但把自动化集中到单点，避免 hooks 和 skills 到处重复工具逻辑
- User approval：explicit

## Scope
本次已改：
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/evals/case-18-tooling-router.md`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根目录三文件

本次未改：
- 未修改全局 Codex Home
- 未修改业务项目
- 未新增工具安装依赖
- 未改 `.codex/hooks.json`
- 未接入自动 Graphify / Repomix 生成

## Minimal file set
当前阶段最小相关文件集合：
- tooling-map / tooling-router / ship-check / code_review / smoke / eval / README

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、test-driven-development、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：read
- Tooling router：implemented

## Assumptions
- 自动按需启用应以项目已经登记并确认的工具为准。
- router 可以执行项目 owner 写入 tooling-map 的命令，但不负责安装工具。
- `block` 工具失败才阻断；`warn` 工具失败只记录风险。

## Constraints
- 只用 Python 标准库。
- 不让未配置的候选工具阻断交付。
- 不把 router 接入 Stop / PostToolUse hooks。
- 模板字段保持稳定，不引入动态状态到常驻规则。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| tooling router | py_compile、router plan/run/validate 临时场景 | none | diff review | block |
| skills/rules/templates | base smoke、eval | none | diff review | block |
| full profile smoke | apply full 到临时 git repo 后 smoke | none | diff review | block |
| docs | diff check、内容一致性复核 | none | diff review | warn |

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| smoke/eval | 先加入 router 断言和 case，制造红灯 | 红灯：缺少 router、case-18、文档接入 | done |
| tooling-router | 实现 plan/run/validate | base smoke 覆盖 router plan/run/block/validate | done |
| skills/docs | 接入 router 语义 | base/full smoke 通过 | done |
| final verification | base/full/eval/负向/contract/diff | 全部完成；推送仍受 DNS 阻塞 | done |

## Acceptance criteria
- [x] router 能从 `Verification Matrix` 显式工具类选择工具
- [x] router 能按 high/release + change type 推断必要工具类
- [x] router 只运行 `available / required` 且命令已配置的工具
- [x] `block` 失败导致非零退出，`warn` 失败不阻断
- [x] validate 能发现 `block` 工具缺少真实命令或 owner
- [x] smoke/eval 覆盖 router 行为

## Evidence required before done
- [x] 红灯验证
- [x] router 正向 plan/run/validate
- [x] router 负向 block
- [x] base smoke
- [x] eval
- [x] full smoke
- [x] contract
- [x] diff check

## Risks
- 风险 1：router 自动推断过强会误跑工具；当前通过 `Verification Matrix` 显式工具类优先、high/release 才推断来控制。
- 风险 2：项目把候选工具设成 `block` 但没有稳定命令，会造成假阻断；`validate` 已覆盖该风险。
- 风险 3：工具命令本身由项目维护，执行前需要信任项目内 `tooling-map.md`。

## Open questions
- GitHub 推送依赖 shell DNS 恢复；当前仍无法解析 `github.com`。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-25 | 重试推送第一阶段提交 | `Could not resolve hostname github.com` | 保留临时提交，继续本地第二阶段 |

## Compatibility Fix Addendum
- 时间：2026-04-25
- 触发：用户要求完整修复 WSL/Windows 兼容性。
- Risk Tier：high
- 需求来源：用户直接要求；本轮不是业务 PRD。
- 修复范围：
  - full profile `hook-dispatch.sh` Stop hook 自动 smoke 路径
  - Windows Chrome stop 的 WSL -> PowerShell 参数传递
  - browser regression runner 的独立 Playwright 目录解析
  - starter apply 脚本过滤 `__pycache__` / `*.pyc`
  - starter 与业务项目对应脚本同步
- 验收标准：
  - full profile smoke 能捕获并通过真实 hook Stop 路径
  - Windows Chrome start/check/stop 在独立端口可运行，且 stop 后端口不可访问
  - browser smoke 覆盖 stop 参数内联和 `--playwright-dir`
  - starter contract 覆盖 pycache 过滤
  - 业务项目 smoke/eval/browser-smoke 通过

## Browser Flow Optimization Addendum
- 时间：2026-04-26
- 触发：用户确认不集成 `chrome-devtools-mcp`，要求优化现有浏览器处理流程并做回归。
- Risk Tier：high
- 需求来源：用户直接要求；本轮不是业务 PRD。
- 设计决策：
  - 继续以 Windows Chrome CDP + Playwright runner 作为主流程，不引入 `chrome-devtools-mcp`
  - runner 默认只输出诊断摘要，不默认写截图、trace、视频或 report
  - console error、request failure、HTTP 5xx 只在显式 strict flags 下阻断，避免流程税过高
  - `explorer.exe "<url>"` 只作为人工查看入口，自动回归必须用 `windows-chrome-start.sh`
  - 提供浏览器产物 `.gitignore` 片段模板，不自动覆盖项目现有 `.gitignore`
- 修复范围：
  - browser regression runner 诊断输出与 strict flags
  - browser regression reference / README / eval / smoke
  - browser regression gitignore snippet
  - 业务项目同步文件与前端子仓库 `.gitignore`
- 验收标准：
  - browser smoke 红灯能捕获诊断、边界和产物忽略缺口
  - starter / 业务项目 browser smoke 通过
  - fake CDP + fake Playwright 能验证诊断输出、URL 脱敏、截图和 strict failure
  - starter base smoke、eval、contract 通过
  - full + browser profile 临时初始化后 smoke 通过
  - 真实 Windows Chrome start / cdp-check / stop 通过

## Release Hygiene Optimization Addendum
- 时间：2026-04-26
- 触发：用户要求审核 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd` 完成的一次复杂任务，判断是否有值得反向优化工作流的地方，并确认开始优化。
- Risk Tier：high
- 需求来源：用户直接要求；本轮不是业务 PRD。
- 设计决策：
  - 修复 `tooling-map.md` 默认占位符导致 router 把候选工具误判成 block 的问题。
  - `high` / `release` 任务必须至少记录一次 `tooling-router --mode plan` 结果。
  - 发布级任务增加 `Changed Files Manifest`、`Verification Waivers`、`Browser / UI Evidence`，防止长期 dirty worktree、替代验证和 UI 回归证据只停留在口头说明。
  - `ship-check` 增加归档路径一致性和 references 沉淀检查，避免沿用上一任务归档路径或丢失长期项目经验。
- 修复范围：
  - `tooling-router.py`
  - `tooling-map.md`
  - 三文件模板
  - `requirements-to-plan`、`planning-with-files`、`ship-check`
  - `AGENTS.md`、`code_review.md`
  - base / full smoke
  - eval case `case-19-release-hygiene.md`
  - `starter-pack/README.md`
  - `codex_multi_project_final_total_v5.md`
- 验收标准：
  - base smoke 通过并覆盖 legacy 占位符安全处理。
  - eval 正向通过，删除 `case-19-release-hygiene.md` 的负向场景失败。
  - full profile 临时初始化后 smoke 通过。
  - 脚本语法、starter contract、diff check 通过。

## Submit / Sync Addendum
- 时间：2026-04-26
- 本地提交：
  - `677698c feat: add release hygiene workflow gates`
- 远端同步：
  - 已推送分支：`codex/release-hygiene-20260426`
  - `main` 未强推；远端 `main` 为未知提交 `ef7c89526dc993380b69296aa18a18b78e61fb9b`，需要 fetch 后再安全集成。
- Codex Home：
  - `/mnt/d/WSL/codex-home/AGENTS.md` 与 starter global `AGENTS.md` 一致，本轮无需覆盖。
- 业务项目同步：
  - 目标：`/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
  - 备份：`.agents/state/sync-backup-20260426-112106/`
  - 已同步 workflow scripts / skills / templates / eval / `code_review.md` / `tooling-map.md`
  - `AGENTS.md` 保留业务定制，仅补 release hygiene 规则。
- 同步验证：
  - 业务项目 workflow smoke 通过。
  - 业务项目 eval 通过。
  - 业务项目 Windows browser regression smoke 通过。
