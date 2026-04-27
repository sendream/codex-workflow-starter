# Task Plan

## Task
优化 starter-pack 的新会话接手、知识沉淀、多人协作和架构影响记录，但保持低流程税。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-27

## Goal
- [x] 增加可选项目 README/onboarding 模板，避免覆盖真实项目 README
- [x] 让 `project-context` 只在新会话、陌生项目或用户询问时条件读取 README
- [x] 把 `findings.md` 的 Rule candidates 升级为轻量 Knowledge Promotion 表
- [x] 扩展 `Changed Files Manifest`，覆盖 repo/branch/base 与协作备注，不新增 SCM 文件
- [x] 在 `task_plan.md` 增加条件式 `Architecture Impact`
- [x] 更新 `ship-check`、`planning-with-files`、`code_review` 和 smoke/eval，确保新规则按需触发

## Traceability
- Requirement ID：workflow-handoff-collaboration-lightweight
- Feature ID：starter-pack-long-running-project-support
- Issue ID：optional
- PR ID：optional
- Release note：建议：增强长期项目交接、协作和架构影响治理

## Risk Tier
- Tier：high
- 理由：修改 starter-pack 主流程模板、skills 和合同测试，会影响所有后续初始化项目。
- 流程强度：full complex path

## Requirement Contract
- 需求来源：用户要求评估并实施必要优化，明确避免负优化和流程税过高。
- 目标：补齐长期项目的新会话接手、知识沉淀、多人协作和架构清晰缺口。
- 非目标：不新增独立 SCM/Knowledge 文件；不强制每次任务更新 README；不新增自动 hook；不改全局 Codex Home；不改业务项目。
- 验收标准：base smoke、eval、脚本语法、starter contract、diff check 通过；模板不引入强制重流程。
- 变更边界：starter-pack base、方案 README、根三文件；如 full profile smoke 受影响再同步 full profile。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 新增独立 README/SCM/Knowledge/Architecture 流程：覆盖完整，但流程税高且和三文件重复
  2. 不优化：流程最轻，但长期项目新会话和多人协作风险继续存在
  3. 条件触发的模板增强：复用三文件和 ship-check，只补缺口
- Decision：采用方案 3
- Trade-offs：模板字段略增，但避免新增平行流程和默认阻断。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/.agents/templates/project-readme.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/findings.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/AGENTS.md`
- smoke/eval/README 中必要合同说明
- 根目录三文件

本次不改：
- 不改 `starter-pack/global/AGENTS.md`
- 不新增自动 hooks
- 不新增独立 `scm-manifest.md` / `knowledge-promotion.md`

同步追加：
- Codex Home：全局 `AGENTS.md` 与 starter-pack/global 一致，无需覆盖
- 业务项目：同步 workflow skills/templates/eval/code_review，并补丁合并项目 `AGENTS.md` 和 smoke 脚本，保留项目特化内容

## Architecture Impact
- Impact：yes
- 影响边界：只影响工作流模板和 repo-local workflow skills，不影响业务代码结构。
- 决策：把新增治理能力并入既有三文件、ship-check 和 code review，不新增平行流程。
- 是否更新 `architecture-notes.md`：not-needed，本仓库暂无项目级 architecture-notes；本轮会更新 starter-pack README 和模板合同。

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/skills/*/SKILL.md`
- `starter-pack/project/.agents/templates/*.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/evals/`
- `starter-pack/README.md`

> 如果文件集合明显扩张，先更新计划并拆阶段。

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming(light)、planning-with-files(manual)、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：not-needed
- Tooling router：not-needed

## Assumptions
- 新规则应作为条件触发，不进入 fast path。
- README 只能做导航入口，不能取代 `AGENTS.md` 或 `.agents/references/`。
- 协作治理应扩展 `Changed Files Manifest`，不新增文件。

## Constraints
- 不引入 fallback / 降级 / 补丁式兜底
- 不新增依赖
- 不改 hook 自动化边界
- 保持 UTF-8（无 BOM）
- 优先最小改动，必要时升级为标准化改造

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| templates / skills | base smoke、eval | none | diff review | block |
| docs | starter contract、diff check | none | 内容一致性复核 | warn |
| shell scripts | `sh -n` / `bash -n` 按 shebang | none | none | block |

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| 三文件 | 归档旧任务并建立本轮任务 | `.agents/tasks/20260426-release-hygiene/` 存在 | done |
| templates / skills | 轻量增强 README、Knowledge Promotion、Changed Files Manifest、Architecture Impact | base/full smoke、eval | done |
| docs / eval | 补合同说明和回归案例 | smoke/eval/contract | done |

## Acceptance criteria
- [x] 简单任务不新增必填项
- [x] README 不自动覆盖真实项目
- [x] Knowledge Promotion 不新增独立文件
- [x] SCM 协作信息并入 Changed Files Manifest
- [x] Architecture Impact 是条件触发
- [x] ship-check 只检查触发条件，不要求所有任务填满

## Evidence required before done
- [x] base smoke 通过
- [x] eval 通过
- [x] 语法检查通过
- [x] starter contract 通过
- [x] full profile 临时初始化 smoke 通过
- [x] `git diff --check` 通过
- [x] 业务项目 workflow smoke/eval 通过
- [x] Codex Home 全局 `AGENTS.md` 一致性确认
- [x] 三文件已同步更新

## Risks
- 风险 1：模板字段过多导致复杂任务启动成本上升；通过默认 `not-needed/none` 和条件触发控制。
- 风险 2：README 入口过期误导新会话；通过只做导航、不做权威规则控制。
- 风险 3：ship-check 和 code_review 重叠；通过“交付条件 vs 代码质量”分工控制。

## Open questions
- 无。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
