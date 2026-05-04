# Progress

## Status
- 当前阶段：已完成
- 更新时间：2026-05-04
- 结论：已基于真实复杂任务、Gemini 复核和高热 AI 工程项目调研，完成多轮轻量优化；本轮已落地 External Skill Intake、Grill Check 和 Test Evidence Gate，保持外部 skill 不默认安装、不污染 fast path。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | 已读取当前可用 `using-superpowers` |
| brainstorming | light | 本轮是流程设计评估与优化，不展开 full spec |
| risk_tier | standard | 修改 starter-pack 规则和模板，不改业务项目 |
| impact_scope | file-linked | 影响 AGENTS、skills、templates、smoke/eval/docs |
| read_before_decide | done | 已读取根三文件、真实项目三文件、starter AGENTS/skills/templates |
| project-context | used | 按本仓库 AGENTS 约束执行 |
| requirements-to-plan | not-needed | 非业务需求转换 |
| planning-with-files | manual | 已切换根三文件 |
| tooling-map | not-needed | 本轮不新增外部工具 |
| tooling-router | not-needed | 本轮不运行业务工具 |
| verification_matrix | drafted | 已写入 `task_plan.md` |
| defect_management | drafted | 采用 Defect Records / Defect Closure Criteria / Defect Status，不新增独立 tracker |
| evidence_guard | done | 新增 Acceptance Evidence、Negative Constraints、Diff-to-Plan，避免“已测试”式伪验证 |
| failure_loop_guard | done | 同一错误 3 次失败停止盲试，第 2 次后必须改变路径 |
| thin_root_routing | done | `AGENTS.md` 从 328 行降到 109 行，细节迁到 `workflow-details.md` 并保留强路由 |
| gemini_strict_review | done | 已修复 code review 强路由过宽、Step 7 填表税反弹、高危失败止损、no-repro 状态、主方案列表缩进和 sensitive guard 生命周期 |
| Graphify | disabled | 不涉及刷新 |
| ship-check | used | 缺陷闭环验证通过，未发现交付阻断 |
| code_review | local-checklist | 已检查缺陷管理没有引入独立 tracker 或默认重流程 |
| red_team | done | 已检查流程税、重复 defect 流程和默认 hook 扩张 |
| sensitive_guard | done | full profile 已改为窄 `PreToolUse Bash` 事前检查；strict 才 block |
| release_evidence_hygiene | done | 已落地 run manifest、dirty classifier、Tooling Gaps、Phase Change Gate 和 Knowledge Promotion Decision |
| external_skill_intake | done | 外部 skill catalog 仅作为候选；repo-local 优先，CLI/CI/Sentry/Web 探针走 tooling-router |
| grill_check | done | high / release 且需求或边界不清时轻量触发，不强制完整外部 grill skill |
| test_evidence_gate | done | high / release 行为变化、bugfix、核心逻辑或跨层改动要求证据或 waiver，不强制全局 TDD |
| push_gate | not-needed | 用户未要求提交/推送 |

## Evidence Summary
| source | finding | implication |
|---|---|---|
| `kxslyy` current release task | release 验收证据完整，33 页面 / 93 API / 三端链路记录充分 | 保留证据化交付，不重构主流程 |
| `kxslyy` current release task | `brainstorming=not-needed` 后任务转代码修复/部署 | 增加阶段变化时 Design Gate 重判 |
| historical task stats | light/full brainstorming 任务有更清晰 Design Checkpoint | 强化触发边界，不全量强制 |
| `kxdjd` open service tasks | TDD、构建、浏览器回归、waiver 已成熟 | 把测试选择模板化为测试阶梯 |
| multiple release tasks | findings/progress 膨胀、远程 compact 失败、归档压缩出现 | 提前压缩触发，降低长会话失败率 |
| external research | 缺陷管理最小核心是复现、期望/实际、环境、严重度/优先级、owner、验证关闭 | 用三文件轻量承载，不新增缺陷系统 |
| hot AI workflow projects | 高热 skills 项目强调 think before coding、simplicity first、surgical changes、goal-driven verification | 吸收原则，不复制非 Codex 文件名，不引入多主流程 |
| agent PR research | AI PR 失败常见于大 diff、CI 不过、需求错位 | 用 Negative Constraints、Diff-to-Plan 和 evidence map 控制返工 |
| long-context evidence | OpenAI/Claude 官方文档和 long-context 研究支持 concise root + on-demand topic files | 对项目 AGENTS 做 thin-root，不删除能力，只迁移细节 |
| Gemini strict review | 挑出 code review 路由过宽、Step 7 与模板伸缩冲突、状态枚举不清等问题 | 接受成立项并修复；模板区块缺失判断不成立 |
| Gemini final acceptance | 挑出 sensitive guard 挂在 PostToolUse 造成伪阻断 | 已改为窄 PreToolUse Bash，只运行 sensitive guard，不做路径改写或长上下文注入 |
| Gemini negative-ROI review | 大多数外部 skill 优化为正收益，`grill` / `TDD` 全局强制会负收益 | 只做高风险轻量 gate，不默认安装外部 skill |

## Completed
- [x] 归档上一任务三文件到 `.agents/tasks/20260429-markitdown-document-ingestion/`。
- [x] 读取真实项目当前三文件和任务归档。
- [x] 统计 workflow trace：brainstorming、ship-check、code_review、tooling-router、Graphify、测试证据。
- [x] 确认不需要新增重型工具或默认 hook。
- [x] 用 `gemini-3.1-pro-preview` 两轮复核候选建议，并剔除全局细则污染、强 hooks、全 shell 验证等负优化。
- [x] 调研 high-heat skills / code retrieval / agent PR 研究并映射到 starter-pack。
- [x] 落地 case-24 与 smoke 断言，覆盖 evidence/diff guard。
- [x] 落地 case-25 与 smoke 行数预算，覆盖 thin-root routing。
- [x] 根据 Gemini 二次挑刺修复 thin-root 路由和 review 档位命名，并重跑回归。
- [x] 根据 Gemini 最终验收修复 sensitive guard 生命周期，新增窄 `PreToolUse Bash` 和回归断言。
- [x] 读取 `kxslyy` release 任务三文件、git 状态、run artifacts，并让 Gemini CLI 只读评审。
- [x] 与 Gemini 复核 `awesome-codex-skills` 作为 catalog 的可行性、重复风险和负收益边界。

## In Progress
- none。

## Blocked By
- none。

## Changed Files Manifest
| repo | branch | base | path | type | notes |
|---|---|---|---|---|---|
| codex-workflow | main | 301dc21 | 根三文件 | workflow state | 切换到真实任务复盘优化 |
| codex-workflow | main | 301dc21 | `.agents/tasks/20260429-markitdown-document-ingestion/*` | archive | 归档上一任务三文件 |
| codex-workflow | main | 301dc21 | `starter-pack/project/AGENTS.md` / skills / templates / smoke / eval | workflow rules | 已落地 Design Gate 重判、测试阶梯、上下文压缩 |
| codex-workflow | main | 301dc21 | `starter-pack/README.md` / `codex_multi_project_final_total_v5.md` / contract | docs + verification | 已同步方案说明和合同断言 |
| codex-workflow | main | 301dc21 | defect management 相关模板 / skills / eval / smoke | workflow rules | 条件触发缺陷闭环，不强制 tracker |
| codex-workflow | main | 301dc21 | `case-24-evidence-and-diff-guard.md` / smoke / templates / review / ship-check | workflow rules | 证据映射、负向约束、Diff-to-Plan、失败止损和混合本地审查 |
| codex-workflow | main | 9763dec | `starter-pack/project/AGENTS.md` / `workflow-details.md` / smoke / eval | workflow structure | thin-root 常驻规则瘦身，细节按需加载 |
| codex-workflow | main | ecdb1ac | external skill intake / grill / test evidence 相关 starter 文件 | workflow rules | 外部 skill 只作为 catalog；高风险轻量 gate；不安装外部 skill |

## Validation
| check | result | evidence |
|---|---|---|
| real task evidence scan | pass | Python/rg 统计真实任务 progress/task_plan |
| shell syntax | pass | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/scripts/verify-starter-pack-contract.sh` |
| diff whitespace | pass | `git diff --check` |
| base smoke | pass | `(cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh)` |
| workflow eval | pass | `(cd starter-pack/project && bash .agents/scripts/run-workflow-evals.sh)` |
| starter contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` |
| full profile apply + smoke | pass | 临时 git 仓库 `apply-starter-pack.sh --profile full --merge-hooks --hook-root-strategy git-root` 后运行 smoke |
| defect management regression | pass | case-23 纳入 workflow eval；base/full smoke 检查 `Defect Records`、`Defect Closure Criteria`、`Defect Status` |
| evidence/diff guard regression | pass | case-24 纳入 workflow eval；base/full smoke 检查 `Negative Constraints`、`Acceptance Evidence`、`Diff-to-Plan`、`Failure Loop Guard` |
| thin-root routing regression | pass | case-25 纳入 workflow eval；base/full smoke 检查 `AGENTS.md` 109 行、`workflow-details.md` 存在和关键能力未丢失 |
| Gemini strict review follow-up | pass | `gemini-3.1-pro-preview` 挑刺后修复；`bash .agents/scripts/verify-workflow-smoke.sh`、`sh .agents/scripts/run-workflow-evals.sh`、`bash starter-pack/scripts/verify-starter-pack-contract.sh`、full profile apply+smoke 均通过 |
| sensitive guard lifecycle | pass | base smoke、eval、contract、full profile apply+smoke 通过；Gemini 定向复审结论为 Critical 已关闭 |
| release evidence hygiene | pass | `python3 -m py_compile ...classify-worktree-dirty.py ...tooling-router.py`、base smoke、eval、contract、full profile apply+smoke、`git diff --check` 均通过 |
| external skill intake gates | pass | `bash -n`、base smoke、workflow eval、contract、full profile apply+smoke、`git diff --check` 均通过 |

## Verification Waivers
- none。

## Browser / UI Evidence
- not-needed。

## Next Action
- 等待用户决定是否提交/推送并同步到 Codex Home / 业务项目。

## Handoff
- 当前阶段：已完成。
- 已完成：真实任务复盘、优化方向选择、Design Gate / 测试阶梯 / 缺陷闭环 / 证据矩阵 / Diff-to-Plan / 失败止损 / thin-root 常驻上下文瘦身 / 上下文压缩补强和验证；外部 skill catalog 可行性和负收益评估。
- 正在做：none。
- 下一步：如用户要求，提交/推送并同步。
- 必须先读的文件：`task_plan.md`、`starter-pack/project/AGENTS.md`、`starter-pack/project/.agents/templates/task_plan.md`。
- 归档建议：完成后复制三文件到 `.agents/tasks/20260502-real-task-workflow-retrospective/`。
- 归档状态：not-archived
- 当前最大风险：尚未提交/推送；Codex Home 和业务项目尚未同步本轮改动。
