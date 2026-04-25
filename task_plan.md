# Task Plan

## Task
第二阶段优化：实现按需自动工具路由，让 `tooling-map.md` 能驱动工具选择、验证和阻断策略。

## Current phase
- 阶段：收口中
- 最近计划同步时间：2026-04-25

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
