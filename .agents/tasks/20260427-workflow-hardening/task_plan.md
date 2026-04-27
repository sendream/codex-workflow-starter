# Task Plan

## Task
按已确认的去重式优化建议增强 Codex 多项目工作流 starter-pack。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-27

## Goal
- [x] 显式化 WSL/Windows 路径策略，避免跨环境路径语义断裂。
- [x] 增加敏感操作 guard，默认 warning-first，strict 才阻断。
- [x] 将 Read-Before-Decide 和 3-Strike 从已有 `planning-with-files` 规则引用到项目主流程，不重复实现。
- [x] 增加 `Impact Scope` 辅助 Risk Tier 判断，但不新增第二套风险分级。
- [x] 复用 `Execution Table` 增强 Micro-Spec / slice 字段，不引入强制 `/specs` 体系。
- [x] 将 Red-team checklist 融入 `code_review.md`，并增加 Codex push 前 gate。
- [x] 更新 smoke/eval/README/方案文档，确保优化可回归。

## Traceability
- Requirement ID：workflow-deduplicated-hardening
- Feature ID：starter-pack-long-project-quality
- Issue ID：optional
- PR ID：optional
- Release note：建议记录“增强路径、安全、影响面、红队和 push gate 合同”

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 规则、模板、hook 脚本和回归用例；影响复制到项目后的工作流行为，但不触碰业务项目代码和生产环境。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户确认按建议优化，并要求避免与现有机制重复。
- 目标：在现有 `Risk Tier + 三文件 + Verification Matrix + tooling-router + ship-check + Code Review Gate` 主干上补强路径、安全、影响面、切片、红队和 push 前检查。
- 非目标：不做多模型路由；不做 PreToolUse 自动路径重写；不强制全任务 SDD/TDD；不默认 MCP 连接生产资源；不新增第二套风险分级、审查 gate 或知识文件。
- 验收标准：starter-pack base smoke、eval、full profile smoke、相关脚本语法和 `git diff --check` 通过；diff 中没有新增自动 Graphify、自动路径改写或全量工具默认运行。
- 变更边界：本方案仓库 starter-pack、根三文件和方案文档；不自动同步 Codex Home 或业务项目，除非用户后续明确要求。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 重构为全新 AI-Native SDLC 流程：覆盖面大，但会和现有主干重复并增加流程税。
  2. 只写文档建议：风险低，但缺少 smoke/eval 合同。
  3. 在现有主干上做去重式增强：采用。
- Decision：采用方案 3。
- Trade-offs：需要修改多个 starter-pack 文件和回归用例，但不改变 fast path 的主路径。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/global/AGENTS.md`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/findings.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/references/project-conventions.md`
- `starter-pack/project/.agents/references/common-pitfalls.md`
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/scripts/*`
- `starter-pack/profiles/full/project/.agents/scripts/*`
- `starter-pack/profiles/windows-browser-regression/project/.agents/references/browser-regression.md`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- smoke/eval cases
- 根三文件

本次不改：
- 不改 Codex Home。
- 不改业务项目。
- 不新增默认生产 MCP。
- 不启用 Graphify 自动生成。
- 不新增全局 git hook 强制拦截所有开发者。

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/findings.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- `starter-pack/profiles/full/project/.codex/hooks.json`
- `starter-pack/README.md`

## Architecture Impact
- Impact：none
- 影响边界：增强 starter-pack 工作流合同，不改变仓库分层。
- 决策：not-needed
- 是否更新 `architecture-notes.md`：not-needed

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming(light)、writing-plans(adapted)、planning-with-files、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：not-needed
- Tooling router：not-needed

## Assumptions
- 现有 `planning-with-files` 已包含 Read-Before-Decide 和 3-Strike，应引用而不是重复造。
- 现有 `Code Review Gate` 是审查唯一入口，Red-team 只能作为其子清单。
- 现有 `tooling-map` / `tooling-router` 是质量工具入口，敏感操作 guard 只管安全操作，不替代质量工具。
- full hooks 当前以 dispatcher 为单一入口，新增检查应通过 dispatcher merge，不新增并行 hook 体系。

## Constraints
- 保持 fast path 低流程税。
- 默认 warning-first，strict opt-in。
- 不自动改写用户命令。
- 不新增第三方依赖。
- 保持 UTF-8（无 BOM）。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking |
|---|---|---|---|---|
| shell/python hook scripts | `bash -n` / `sh -n` / `python3 -m py_compile` | none | none | block |
| workflow contracts | base smoke、eval、full profile smoke | none | diff review | block |
| docs/templates | `git diff --check`、内容去重检查 | none | fast path 流程税检查 | warn |

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| rules/templates | 增加路径、Impact Scope、Micro-Spec、Read-Before-Decide、Push Gate | 已确认优化清单 | 更新后的 starter 规则和模板 | 不新增第二套主流程 | base/full smoke + eval passed | done |
| review/skills | 增加 Red-team checklist 和 push 前 gate | code_review / ship-check 现状 | 高风险和 push 前检查合同 | 不强制每次 Superpowers 子代理 | base/full smoke + eval passed | done |
| scripts/hooks | 增加敏感操作 guard warning-first | full hook dispatcher | strict 可选阻断 | 不拦截普通 fast path | syntax + smoke + hook JSON combine test passed | done |
| docs/evals | 更新 README、方案文档、eval | 当前文档 | 可回归的说明和用例 | 不写业务项目细节 | eval + diff check passed | done |

> Drift rule：如果实际文件集合、动作或验证方式与表格不一致，先更新本表，再继续执行。

## Acceptance criteria
- [x] 优化项没有和已有 `planning-with-files`、`Code Review Gate`、`tooling-router`、Graphify 治理重复。
- [x] 敏感操作 guard 默认不阻断普通工作流。
- [x] Push Gate 只约束 Codex 被要求 push 前的行为，不安装全局 pre-push。
- [x] smoke/eval 覆盖新增合同。
- [x] 所有必要验证通过。

## Evidence required before done
- [x] base smoke 通过。
- [x] eval 通过。
- [x] full profile smoke 通过。
- [x] browser regression profile smoke 通过。
- [x] starter-pack contract 通过。
- [x] 新增/修改脚本语法检查通过。
- [x] hook dispatcher sensitive + planning JSON 合并测试通过。
- [x] `git diff --check` 通过。
- [x] `progress.md` 同步验证和风险。

## Risks
- 风险 1：规则补充过多导致 fast path 变重；通过分级触发和 warning-first 控制。
- 风险 2：敏感 guard 误拦截；默认仅提醒，strict 才 block。
- 风险 3：Red-team checklist 和 code review 重叠；只作为 code review 子清单。

## Open questions
- 无。用户已同意按建议优化。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
