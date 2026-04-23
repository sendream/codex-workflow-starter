# Task Plan

## Task
把 code review 分级固化进 starter-pack，让普通改动走本地 checklist，高风险改动才升级 Superpowers review。

## Current phase
- 阶段：收口中
- 最近计划同步时间：2026-04-23

## Goal
- [x] `AGENTS.md` 增加 `not-needed / local-checklist / superpowers-review` 分级规则
- [x] `code_review.md` 明确三档使用边界和输出要求
- [x] `progress.md` 模板能记录 code review 档位
- [x] 新增 code review 分级 eval case
- [x] base/full smoke 覆盖 code review 分级
- [x] 不把每次代码改动都强制升级为 Superpowers 子代理 review

## Scope
本次会改：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/evals/`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/references/common-pitfalls.md`
- `starter-pack/README.md`
- `starter-pack/project/code_review.md`
- 根目录三文件

本次不改：
- 不修改业务项目
- 不修改 Codex Home
- 不改 hooks 行为
- 不自动派发 Superpowers code-reviewer 子代理
- 不把所有代码改动都升级成重 review

## Minimal file set
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、test-driven-development、verification-before-completion
- brainstorming：light
- planning-with-files mode：manual
- Graphify status：skipped
- Graphify action：不使用

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 每次代码改动都强制 Superpowers review：质量高但流程税和子代理消耗高
  2. 只保留 `code_review.md`：轻量但关键改动可能缺少独立视角
  3. 分级 review：普通改动本地 checklist，高风险或合并前升级 Superpowers review
- Decision：采用 code review 分级
- Trade-offs：默认降低流程税，但对跨模块、高风险、合并前场景保留强 review 门槛
- User approval：explicit

## Assumptions
- starter-pack 需要定义 review 分级，而不是依赖每次会话临场判断。
- Superpowers `requesting-code-review` 有价值，但在当前 Codex 规则下 dispatch 子代理需要用户明确授权。
- 普通代码改动至少应有本地 checklist；文档/typo 等无行为改动可以 not-needed。

## Constraints
- 不破坏 `requirements-to-plan` 与 `ship-check` 的显式触发风格。
- 不加入 hooks 自动触发 code review。
- 不默认创建 subagent 或 worktree。
- 不引入新依赖。

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| smoke/eval | 先加入 code review 分级断言和 case，制造红灯 | base smoke 失败 8 项，eval 缺 case-14 失败 | done |
| `AGENTS.md` / `code_review.md` | 增加 review 三档和升级条件 | base/full smoke 通过 | done |
| 模板 | `progress.md` 记录 review 档位 | base/full smoke 通过 | done |
| common pitfalls / README / bootstrap | 记录避免过重或漏审 | diff 复核通过 | done |
| final verification | base/full smoke、eval、full apply、diff check、负向 case | 全部通过，缺失 case-14 会失败 | done |

## Acceptance criteria
- [x] base smoke 能检查 code review 三档规则
- [x] full smoke 能检查 code review 三档规则
- [x] eval runner 要求 code review 分级 case 存在
- [x] `progress.md` 模板能记录 review 档位
- [x] README 说明不是每次代码改动都强制 Superpowers review
- [x] fresh base/full/eval 验证通过

## Evidence required before done
- [x] 红灯结果已确认
- [x] 每个 `Execution Table` 行都有验证结果
- [x] 未验证内容已写入 `progress.md`

## Risks
- 风险 1：规则过重会让小改动流程税过高。
- 风险 2：规则过松会让高风险改动缺少独立审查。
- 风险 3：Superpowers review 涉及子代理，不能在未授权情况下自动触发。

## Open questions
- 是否需要后续提交并推送本次 starter-pack 同步。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-23 | 先加入 smoke/eval 断言后运行 base smoke | 预期失败 8 项，并缺少 case-14 | 补 starter-pack 规则、模板和 eval 后重跑 |
