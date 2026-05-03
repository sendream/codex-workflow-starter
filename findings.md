# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：真实复杂任务流程复盘与优化
- 开始时间：2026-05-02
- 复盘范围：
  - `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`
  - `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
  - `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/`

## Key Findings

### Finding 1
- 时间：2026-05-02
- 来源：`kxslyy/progress.md`、`kxslyy/.agents/tasks/**`
- 结论：最新三端验收任务证据非常完整，包含 release 风险、三端页面/API、生产部署回退点、浏览器证据、tooling-router plan、ship-check 和 code review。
- 影响：当前工作流的“证据化交付”有效，不应推翻。
- 是否需要调整计划：是

### Finding 2
- 时间：2026-05-02
- 来源：`kxslyy/progress.md`
- 结论：三端验收任务最初把 `brainstorming` 记为 `not-needed` 合理；但任务中途从验收/定位转为登记端后端 ABI 写链修复和生产部署后，没有明确记录 Design Gate 重判。
- 影响：需要新增“阶段变化 / 验证转代码修复时重判 Design Gate”的轻量规则。
- 是否需要调整计划：是

### Finding 3
- 时间：2026-05-02
- 来源：历史任务统计
- 结论：`kxslyy` 8 个 progress 中 7 个记录了 brainstorming，分布为 `not-needed` 5、`full` 2；`kxdjd` 18 个 progress 中 10 个记录了 brainstorming，分布为 `full` 1、`light` 3、`not-needed` 2。使用 light/full 的任务通常有 Design Checkpoint 和方案取舍记录。
- 影响：不能说 brainstorming 没用；问题是触发边界和阶段重判不够显式。
- 是否需要调整计划：是

### Finding 4
- 时间：2026-05-02
- 来源：`kxdjd/.agents/tasks/20260426-openservice-feedback-release/progress.md`、`kxslyy/.agents/tasks/20260502-three-terminal-acceptance/progress.before.md`
- 结论：真实任务已经大量使用软件测试概念：TDD 红灯、focused Maven tests、Vitest、SFC 编译、build-only、curl、Windows Chrome CDP、生产 strict 回归、Verification Waivers。
- 影响：测试理念已经融入，但测试选择规则仍分散在任务里，starter 应提供“测试阶梯”模板降低临场设计成本。
- 是否需要调整计划：是

### Finding 5
- 时间：2026-05-02
- 来源：`kxslyy/progress.md`、`kxdjd` 归档
- 结论：长期项目的最大流程风险不是三文件本身，而是脏工作区、多子仓库、生成物、部署包和超长上下文。现有 `Changed Files Manifest` 有帮助，但上下文压缩触发仍偏晚。
- 影响：需要把 findings/progress 膨胀、远程 compact 失败、阶段切换和 release 收口前压缩写得更明确。
- 是否需要调整计划：是

### Finding 6
- 时间：2026-05-02
- 来源：Atlassian bug triage、ISTQB severity glossary、TechTarget defect report、Google Testing Blog flaky tests 资料
- 结论：成熟缺陷管理的最小核心是识别/报告、分类/优先级、分配、跟踪到解决，并保留复现步骤、期望/实际、环境、严重度、优先级和回归/验证证据。
- 影响：适合融入三文件，但不适合新增独立 tracker 或强制所有任务建缺陷单。
- 是否需要调整计划：是

### Finding 7
- 时间：2026-05-03
- 来源：`forrestchang/andrej-karpathy-skills`、`addyosmani/agent-skills`、`zilliztech/claude-context`、agentic PR / skills benchmark 研究
- 结论：高热 AI 工程项目的共性是窄技能、少改动、目标驱动验证、证据化 review 和按需上下文检索；研究也提示 agentic PR 失败常见于大 diff、CI 不过和需求错位，skills 并非越多越好，只有上下文匹配的专门技能才稳定增益。
- 影响：本轮只吸收原则和轻量 guard，不复制 `CLAUDE.md` / `GEMINI.md`，不引入多 agent 主流程，不默认启用全局索引。
- 是否需要调整计划：是

### Finding 8
- 时间：2026-05-03
- 来源：`gemini-3.1-pro-preview` 两轮评审 + 本地二次筛选
- 结论：可落地项收敛为缺陷复现证据、验收证据映射、Negative Constraints、Diff-to-Plan、Failure Loop Guard、Hybrid Local Review 和三文件伸缩化；不落地全局细则污染、强制全 shell 验证、强 hooks 拦截、findings.draft、默认 UI 人工阻断。
- 影响：优化集中在现有 AGENTS / templates / skills / smoke / eval，不新增重型状态层或默认自动工具。
- 是否需要调整计划：是

## Decisions

### Decision 1
- 决策内容：不新增新工具或新默认 hook。
- 原因：真实任务已证明现有脚本、三文件、浏览器回归、tooling-router 足够承载复杂任务；问题在规则细化。
- 备选方案为什么不用：新增编排层或强制自动 hook 会提高流程税。

### Decision 2
- 决策内容：把优化落在三个轻量点：Design Gate 重判、测试阶梯、上下文压缩触发。
- 原因：三点都来自真实任务痛点，且能通过模板和 smoke 验证。
- 备选方案为什么不用：把所有任务强制 full brainstorming / TDD / superpowers-review 会拖慢明确 bugfix 和纯验证任务。

### Decision 3
- 决策内容：缺陷管理采用条件触发的三文件闭环：`Defect Records`、`Defect Closure Criteria`、`Defect Status`。
- 原因：补齐缺陷生命周期，同时复用现有 `findings.md`、`task_plan.md`、`progress.md`，流程税低。
- 备选方案为什么不用：新增独立缺陷系统、强制绑定外部 Issue 或每个任务都建 defect 会和现有三文件重复。

### Decision 4
- 决策内容：落地 evidence/diff guard 的轻量组合：`Negative Constraints`、`Acceptance Evidence`、`Diff-to-Plan`、`Failure Loop Guard`、Hybrid Local Review。
- 原因：这些能力直接对应高热 skills 项目的少改动/可验证原则和 agentic PR 失败风险，同时能复用现有三文件与 review/ship-check，不增加默认重流程。
- 备选方案为什么不用：行数/文件数硬限制、全 shell 验证、强制 hooks、全局索引和多 agent 编排都会明显增加流程税或破坏 Codex-only 主线。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `starter-pack/project/AGENTS.md` | yes | done | 复杂任务阶段变化与测试阶梯规则 |
| `task_plan.md` template | yes | done | 内置测试阶梯字段 |
| `progress.md` template | yes | done | 压缩触发和 test strategy 记录 |
| defect management templates | yes | done | 补齐缺陷记录、关闭条件和状态 |
| evidence/diff guard templates | yes | done | 补齐负向约束、验收证据、Diff-to-Plan 和失败止损 |
| `README.md` | yes | done | 说明本次轻量优化 |
| `codex_multi_project_final_total_v5.md` | yes | done | 同步设计原则 |

## Reboot facts
- 当前阶段：已完成。
- 目标：基于真实复杂任务复盘优化 starter-pack。
- 已学到的关键事实：brainstorming 有价值，但需要阶段重判；测试已经融入，但需要模板化测试阶梯；缺陷管理需要轻量闭环；证据和 diff 边界比硬性行数限制更能减少返工；上下文压缩需要提前触发。
- 已完成的事项：归档上一任务；读取真实任务证据；完成统计和优化方向判断；已落地 Design Gate 重判、Test Strategy Ladder、缺陷闭环、Acceptance Evidence、Negative Constraints、Diff-to-Plan、Failure Loop Guard、上下文压缩触发并通过验证。
- 下一步：等待用户决定是否提交/推送并同步到 Codex Home / 业务项目。
