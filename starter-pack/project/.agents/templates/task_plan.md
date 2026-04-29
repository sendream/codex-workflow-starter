# Task Plan

## Task
一句话说明这次任务要解决什么问题。

## Current phase
- 阶段：理解中 / 规划中 / 执行中 / 验证中 / 收口中 / 已完成
- 最近计划同步时间：待填写

## Goal
- [ ] 目标 1
- [ ] 目标 2
- [ ] 目标 3

## Traceability
- Task ID：optional / 待填写
- Run ID：optional / 待填写
- Trace ID：optional / 待填写
- Requirement ID：optional / 待填写
- Feature ID：optional / 待填写
- Issue ID：optional / 待填写
- PR ID：optional / 待填写
- Release note：optional / 待填写

## Risk Tier
- Tier：low / standard / high / release
- Impact Scope：visible / file-linked / cross-package / external-system
- 理由：待填写
- 流程强度：fast path / focused verification / full complex path / release gate

> `Impact Scope` 只辅助判断，不替代 `Risk Tier`。

## Requirement Contract
- 需求来源：待填写
- 目标：待填写
- 非目标：待填写
- 验收标准：待填写
- 变更边界：待填写

## Design Checkpoint
- Brainstorming：not-needed / light / full
- Options：
  1. 待填写
  2. 待填写
  3. 待填写
- Decision：待填写
- Trade-offs：待填写
- User approval：explicit / inherited / pending / not-needed

## Scope
本次会改：
- `待填写`

本次不改：
- 不改无关模块
- 不做未确认的大规模重构
- 不新增非必要抽象
- 不擅自扩大范围

## Minimal file set
当前阶段最小相关文件集合：
- `待填写`

> 如果文件集合明显扩张，先更新计划并拆阶段。

## Architecture Impact
- Impact：none / yes
- 影响边界：not-needed / 待填写
- 决策：not-needed / 待填写
- 是否更新 `architecture-notes.md`：not-needed / updated / deferred-with-reason

> 只有接口、数据流、领域语义、模块边界、权限 / 认证 / 部署结构变化时填写 `yes`；普通文案、样式、小 bug 默认 `none`。

## Workflow routing
- Task type：fast path / complex-task path
- Required skills：待填写
- planning-with-files mode：hook / manual / unavailable
- Graphify status：disabled / missing / enabled-fresh / enabled-stale
- Graphify action：不使用 / 读取现有图谱 / 提出刷新决策 / 已刷新
- Tooling map：not-needed / read / missing / unavailable
- Tooling router：not-needed / planned / run / validate-only / skipped-with-reason

## Assumptions
当前计划成立依赖的默认前提：
- 假设 1：待填写
- 假设 2：待填写
- 假设 3：待填写

> 如果任何一个假设不成立，先更新计划，再继续执行。

## Constraints
- 保持现有行为兼容：待填写
- 不引入 fallback / 降级 / 补丁式兜底
- 生产代码禁止 Mock
- 保持 UTF-8（无 BOM）
- 优先最小改动，必要时升级为标准化改造

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| 待填写 | 待填写 | none / 待填写 | none / 待填写 | none / warn / block | command / artifact / manual note |

> 按 `Risk Tier` 选择最小必要验证；不默认运行 `.agents/references/tooling-map.md` 里的所有工具。
> `optional tooling` 优先写工具类：`secret-scan`、`sast`、`semantic-search`、`dependency-scan`、`modernization`、`context-pack`。
> `high` / `release` 任务至少运行 `.agents/scripts/tooling-router.py --mode plan`，或在 `progress.md` 记录无法运行的原因。
> 证据可以是命令、exit code、`.agents/runs/<run_id>/...` artifact、截图路径或人工 QA 记录；没有证据的必需验证不能标记为完成。

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| `待填写` | 待填写 | 待填写 | 待填写 | 待填写 | 待填写 | 待填写 |

> Drift rule：如果实际文件集合、动作或验证方式与表格不一致，先更新本表，再继续执行。
> Micro-Spec rule：每一行都是一个可独立验证的 slice；优先机器验证，不可机器验证时写明人工 QA 或 waiver。

## Acceptance criteria
- [ ] 验收项 1
- [ ] 验收项 2

## Evidence required before done
- [ ] 每个验收项都有对应验证记录
- [ ] 每个 `Execution Table` 行都有 `verify` 结果
- [ ] 每个必需验证都有 `evidence`
- [ ] 写代码或扩大范围前已完成 Read-Before-Decide
- [ ] 未验证内容已写入 `progress.md` 的未验证部分
- [ ] `high` / `release`：`tooling-router` 的 plan/run/skip reason 已写入 `progress.md`
- [ ] `high` / `release`：`Changed Files Manifest` 已写入 `progress.md`
- [ ] `high` / `release`：Red-team checklist 结论已写入 `progress.md`
- [ ] 必需验证失败、超时或被替代时：`Verification Waivers` 已写入 `progress.md`
- [ ] `release` 级 UI / 浏览器改动：`Browser / UI Evidence` 已写入 `progress.md`，或已写明跳过原因
- [ ] `Architecture Impact: yes`：已更新 `architecture-notes.md`，或已写明不更新理由

## Risks
- 风险 1：待填写
- 风险 2：待填写

## Open questions
- 问题 1：待填写
- 问题 2：待填写

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 待填写 | 待填写 | 待填写 | 待填写 |
