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

### Finding 9
- 时间：2026-05-03
- 来源：Gemini 反方辩论、OpenAI Prompt Caching、Claude Code Memory、Anthropic Advanced Patterns、Lost in the Middle、Google Found in the Middle
- 结论：Prompt caching 能降低成本和延迟，但不能消除长上下文的注意力稀释、指令依从度下降和常驻噪音；官方/优秀实践更支持 concise root + topic files 按需读取。
- 影响：项目 `AGENTS.md` 应从“大百科”改为“宪法 + 强路由”，细节进入 `.agents/references/workflow-details.md`、skills、templates 和 review/ship-check 文件。
- 是否需要调整计划：是

### Finding 10
- 时间：2026-05-03
- 来源：`gemini-3.1-pro-preview` 对 thin-root 未提交 diff 的严格审查 + 本地核对
- 结论：Gemini 指出的 `code_review.md` 强路由过宽、Step 7 与 Template Scaling 冲突、高危失败止损未上提、`no-repro` 状态不清和主方案列表缩进错误成立；“模板缺少 Defect / Browser / Waiver 区块”不成立，模板已具备对应区块。
- 影响：已收窄 code review 强路由、把 Step 7 改为按风险填写必要字段、将 review 档位抽象为 `enhanced-review`、补高危立即止损、补 `no-repro / waived` 状态并修正方案文档。
- 是否需要调整计划：是

### Finding 11
- 时间：2026-05-03
- 来源：Gemini CLI Plan 最终验收 + 本地核对 `workflow.manifest.yaml`、full profile `.codex/hooks.json`、`hook-dispatch.sh`、`sensitive-command-guard.py`
- 结论：Gemini 指出的 sensitive guard 生命周期问题成立：原先通过 `PostToolUse Bash` 调用 guard，strict mode 即使返回 `decision:block` 也只能在 Bash 命令执行后生效，属于“事后阻断后续扩散”，不能宣称为事前阻断。
- 影响：必须把 sensitive guard 移到窄 `PreToolUse Bash`，并明确不启用 broad PreToolUse、路径改写或长上下文注入。
- 是否需要调整计划：是

### Finding 12
- 时间：2026-05-03
- 来源：`kxslyy` release 任务三文件、`git status`、`.agents/runs/*`、Gemini CLI Plan 只读评审
- 结论：三文件和证据矩阵有效，但 release 任务中证据仍散在 `progress.md`、`findings.md` 和 `.codex-tmp`；工作区存在大量既有脏文件、生成物和敏感路径风险；tooling-router 能识别 secret/dependency scan，但 disabled 时容易被写成“非阻断”而不是显式 waiver。
- 影响：starter-pack 应补结构化 run manifest、dirty classifier、Tooling Gaps、Phase Change Gate 和 Knowledge Promotion Decision；不应把 tooling-router 放入 hook 或新增动态模板引擎。
- 是否需要调整计划：是

### Finding 13
- 时间：2026-05-04
- 来源：`mattpocock/skills`、`ComposioHQ/awesome-codex-skills` 本地克隆抽样、Gemini CLI 两轮评估
- 结论：外部 skill 仓库适合作为 catalog / marketplace，不适合作为 starter-pack 默认依赖。`create-plan`、`to-prd`、`to-issues`、`issue-triage` 等规划 / 流转类能力与三文件和 `requirements-to-plan` 重复；`gh-fix-ci`、`sentry-triage`、`webapp-testing` 等更适合作为按需工具或 repo-local skill。
- 影响：需要补 External Skill Intake，但不安装外部 skill，不批量复制到 Codex Home 或 starter-pack。
- 是否需要调整计划：是

### Finding 14
- 时间：2026-05-04
- 来源：Gemini negative-ROI 评估 + 本地复核
- 结论：`grill` 和 `TDD` 如果全局强制会产生负收益：小任务被拖慢、遗留项目测试基建不足时陷入假测试、普通需求进入长轮次讨论。但在 `high` / `release` 且需求/边界不清或核心行为变化时，轻量 Grill Check 和 Test Evidence Gate 有助于减少需求偏差和后期返工。
- 影响：只做高风险轻量 gate，并允许 waiver；不强制完整外部 skill 流程。
- 是否需要调整计划：是

## Decisions

### Decision 1
- 决策内容：不新增新工具或新默认 hook。
- 原因：真实任务已证明现有脚本、三文件、浏览器回归、tooling-router 足够承载复杂任务；问题在规则细化。
- 备选方案为什么不用：新增编排层或强制自动 hook 会提高流程税。

### Decision 2
- 决策内容：把优化落在三个轻量点：Design Gate 重判、测试阶梯、上下文压缩触发。
- 原因：三点都来自真实任务痛点，且能通过模板和 smoke 验证。
- 备选方案为什么不用：把所有任务强制 full brainstorming / TDD / enhanced-review 会拖慢明确 bugfix 和纯验证任务。

### Decision 3
- 决策内容：缺陷管理采用条件触发的三文件闭环：`Defect Records`、`Defect Closure Criteria`、`Defect Status`。
- 原因：补齐缺陷生命周期，同时复用现有 `findings.md`、`task_plan.md`、`progress.md`，流程税低。
- 备选方案为什么不用：新增独立缺陷系统、强制绑定外部 Issue 或每个任务都建 defect 会和现有三文件重复。

### Decision 4
- 决策内容：落地 evidence/diff guard 的轻量组合：`Negative Constraints`、`Acceptance Evidence`、`Diff-to-Plan`、`Failure Loop Guard`、Hybrid Local Review。
- 原因：这些能力直接对应高热 skills 项目的少改动/可验证原则和 agentic PR 失败风险，同时能复用现有三文件与 review/ship-check，不增加默认重流程。
- 备选方案为什么不用：行数/文件数硬限制、全 shell 验证、强制 hooks、全局索引和多 agent 编排都会明显增加流程税或破坏 Codex-only 主线。

### Decision 5
- 决策内容：采用 thin-root `AGENTS.md`：保留任务分流、Risk Tier、复杂任务路由、Strong Routing Table、Always-On Guardrails、环境/敏感/Push Gate；把缺陷、验证、测试阶梯、tooling、handoff、Graphify 细节迁到 `workflow-details.md`。
- 原因：降低每次会话基础上下文，同时保留明确的 `IF -> read/use` 强触发，避免按需加载漏读。
- 备选方案为什么不用：继续把所有细节常驻会增加常驻 token 税和注意力噪音；完全删除细节会降低中大型项目质量控制。

### Decision 6
- 决策内容：接受 Gemini 对 thin-root 的修正建议，但不接受“模板缺区块”的误判；保持模板现有区块，只调整状态枚举和路由措辞。
- 原因：成立的问题会导致流程税反弹或状态漂移；误判项如果继续追加模板会产生重复。
- 备选方案为什么不用：把所有普通代码改动都强制提前加载 `code_review.md` 会击穿 Context Budget；把所有 review 命名绑定 Superpowers 会降低无插件项目的可移植性。

### Decision 7
- 决策内容：为 full profile 增加窄 `PreToolUse Bash`，只运行 `sensitive-command-guard.py`；保留 `PostToolUse Bash` 给 planning-hook 做执行后验证记录提醒。
- 原因：只有 PreToolUse 才能提供 Bash 命令执行前的 warning / strict block；PostToolUse 不能承诺事前安全防护。
- 备选方案为什么不用：把文档降级为“事后审计”虽然可行，但会降低 sensitive guard 的实际价值；启用 broad PreToolUse 自动注入会增加流程税和上下文污染风险。

### Decision 8
- 决策内容：接受 `kxslyy` release 复盘中的结构化证据和脏工作区优化，但拒绝把 tooling-router 自动放入 hooks、拒绝动态模板注入。
- 原因：run manifest、dirty classifier 和 Tooling Gaps 能直接降低长期项目的提交污染和证据散落；hook 重工具化和动态模板引擎会增加默认流程税和维护成本。
- 备选方案为什么不用：只靠提示词要求“检查 git status”不够稳定；把所有检查自动化到 hooks 会让普通命令变慢且难以调试。

### Decision 9
- 决策内容：把 `awesome-codex-skills` 等外部 skill 仓库定位为 catalog，不作为默认依赖；项目需要时优先 repo-local skill，确定性 CLI / CI / Sentry / Web 探针走 tooling-router。
- 原因：保留按需扩展能力，同时避免默认触发面扩大、状态源分裂和权限边界变宽。
- 备选方案为什么不用：批量安装外部 skill 会污染 fast path；完全禁止外部 skill 会损失专项自动化和项目自选能力。

### Decision 10
- 决策内容：高风险任务增加轻量 Grill Check 和 Test Evidence Gate；不强制所有任务完整 grill / TDD。
- 原因：高风险时提前澄清需求和拿到行为证据能降低返工；全局强制会增加流程税和假测试风险。
- 备选方案为什么不用：完整外部 grill / TDD 流程太重；完全不吸收会错过减少需求偏差和回归的高收益点。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `starter-pack/project/AGENTS.md` | yes | done | 复杂任务阶段变化与测试阶梯规则 |
| `task_plan.md` template | yes | done | 内置测试阶梯字段 |
| `progress.md` template | yes | done | 压缩触发和 test strategy 记录 |
| defect management templates | yes | done | 补齐缺陷记录、关闭条件和状态 |
| evidence/diff guard templates | yes | done | 补齐负向约束、验收证据、Diff-to-Plan 和失败止损 |
| `workflow-details.md` | yes | done | 承接从 `AGENTS.md` 迁出的按需细节 |
| release evidence hygiene | yes | done | 补 run manifest、dirty classifier、Tooling Gaps 和 Knowledge Promotion Decision |
| external skill intake | yes | done | 补 catalog 定位、准入 checklist、repo-local/tooling-router 分流和外部写授权边界 |
| grill / test evidence gates | yes | done | 仅 high / release 条件触发，避免 fast path 负收益 |
| `README.md` | yes | done | 说明本次轻量优化 |
| `codex_multi_project_final_total_v5.md` | yes | done | 同步设计原则 |

## Reboot facts
- 当前阶段：已完成。
- 目标：基于真实复杂任务复盘优化 starter-pack。
- 已学到的关键事实：brainstorming 有价值，但需要阶段重判；测试已经融入，但需要模板化测试阶梯；缺陷管理需要轻量闭环；证据和 diff 边界比硬性行数限制更能减少返工；常驻规则要 thin-root，按需细节要有强路由；上下文压缩需要提前触发。
- 已完成的事项：归档上一任务；读取真实任务证据；完成统计和优化方向判断；已落地 Design Gate 重判、Test Strategy Ladder、缺陷闭环、Acceptance Evidence、Negative Constraints、Diff-to-Plan、Failure Loop Guard、thin-root routing、上下文压缩触发、release evidence hygiene 并通过验证；已确认外部 skill catalog 的可行边界。
- 下一步：等待用户决定是否提交/推送并同步。
