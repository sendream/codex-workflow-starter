# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：审计后融入证据化验证和轻量策略网关
- 开始时间：2026-04-28
- 外部资料处理规则：第三方建议只作为设计参考；执行依据以用户要求、本仓库 `AGENTS.md` 和 starter-pack 现状为准。

## Key Findings

### Finding 1
- 时间：2026-04-28
- 来源：`starter-pack/project/AGENTS.md`、`starter-pack/project/.agents/templates/*.md`
- 结论：现有工作流已经有 `Risk Tier`、`Impact Scope`、`Verification Matrix`、`Execution Table`、`Changed Files Manifest`、`Verification Waivers`。
- 影响：不需要新增 `.agents/state/workflow.yaml` 或新的主状态层；应在现有三文件上补字段。
- 是否需要调整计划：是

### Finding 2
- 时间：2026-04-28
- 来源：`starter-pack/project/.agents/scripts/tooling-router.py`
- 结论：router 已能按 `Risk Tier + Verification Matrix + tooling-map` 选择和运行工具，但没有审批字段、沙箱/写权限元数据，也不会持久化 evidence artifact。
- 影响：这是本轮最值得补强的实现点。
- 是否需要调整计划：是

### Finding 3
- 时间：2026-04-28
- 来源：`starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- 结论：hooks 当前只做 planning 提醒、sensitive guard、workflow smoke 和 Graphify stale 标记，没有启动重型 runtime。
- 影响：维持现状，不把 LangGraph/CrewAI/OpenHands 接入 hooks。
- 是否需要调整计划：是

### Finding 4
- 时间：2026-04-28
- 来源：`starter-pack/project/.agents/scripts/graphify-refresh.sh`、`graphify-stale-check.sh`
- 结论：Graphify 已是显式刷新、stale 标记、元数据记录模式；本轮不需要改成事实层。
- 影响：仅保持“索引层，不替代源码事实”的现有规则。
- 是否需要调整计划：否

### Finding 5
- 时间：2026-04-28
- 来源：完整回归验证
- 结论：低成本增强通过 base smoke、workflow eval、full profile smoke、Windows browser profile smoke、starter-pack contract、diff check 和旧 tooling-map 表头兼容验证。
- 影响：可以作为当前 starter-pack 合同的一部分保留；不需要升级为独立状态机或运行时。
- 是否需要调整计划：否

## External / Visual Findings
- 本轮没有新增 web/browser/image/PDF 搜索事实；前一轮已核对第三方建议涉及的官方概念。

## Errors / Failed Attempts
- none。

## Decisions

### Decision 1
- 决策内容：不新增 `.agents/state/workflow.yaml`。
- 原因：`.agents/state` 已被定义为本地临时状态并默认 gitignored；把权威状态放进去会和现有三文件职责冲突。
- 备选方案为什么不用：声明式状态文件会增加双写和漂移风险。

### Decision 2
- 决策内容：扩展 tooling-map 表格作为轻量 policy，不新增 OPA/Rego。
- 原因：当前 tooling-router 已是唯一工具入口；在同一入口扩展审批和权限元数据成本最低。
- 备选方案为什么不用：引入 OPA 会增加依赖、策略语言和调试成本。

### Decision 3
- 决策内容：新增 `.agents/runs/` 保存本地运行证据，默认不提交。
- 原因：满足 evidence 闭环，同时避免 `progress.md` 膨胀成日志仓库。
- 备选方案为什么不用：完全生成 `progress.md` 会丢失人工 handoff 和风险解释。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `README.md` | yes | done | 已说明 run evidence 和 tooling policy |
| `project-conventions.md` | no | not-needed | 不改变项目长期约定模板 |
| `architecture-notes.md` | no | not-needed | 不改变架构分层 |
| `common-pitfalls.md` | no | not-needed | 暂无新增稳定坑点 |
| `tooling-map.md` | yes | done | 已扩展轻量策略字段 |

## Reboot facts
- 当前阶段：已完成
- 目标：在不增加重型 runtime 的前提下补强可追踪、可审计、可验证能力。
- 已学到的关键事实：已有工作流主干足够，不应平台化重构。
- 已完成的事项：审计核心文件、实现低成本增强并通过完整本地验证。
- 下一步：等待用户确认是否提交、推送或同步。
