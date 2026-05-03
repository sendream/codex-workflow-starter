# Progress

## Status
- 当前阶段：已完成
- 更新时间：2026-05-03
- 结论：已基于真实复杂任务、Gemini 复核和高热 AI 工程项目调研，轻量补强 Design Gate 阶段重判、Test Strategy Ladder、缺陷闭环、证据矩阵、Diff-to-Plan、Failure Loop Guard 和 Hybrid Local Review。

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
| Graphify | disabled | 不涉及刷新 |
| ship-check | used | 缺陷闭环验证通过，未发现交付阻断 |
| code_review | local-checklist | 已检查缺陷管理没有引入独立 tracker 或默认重流程 |
| red_team | done | 已检查流程税、重复 defect 流程和默认 hook 扩张 |
| sensitive_guard | not-needed | 不执行敏感操作 |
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

## Completed
- [x] 归档上一任务三文件到 `.agents/tasks/20260429-markitdown-document-ingestion/`。
- [x] 读取真实项目当前三文件和任务归档。
- [x] 统计 workflow trace：brainstorming、ship-check、code_review、tooling-router、Graphify、测试证据。
- [x] 确认不需要新增重型工具或默认 hook。
- [x] 用 `gemini-3.1-pro-preview` 两轮复核候选建议，并剔除全局细则污染、强 hooks、全 shell 验证等负优化。
- [x] 调研 high-heat skills / code retrieval / agent PR 研究并映射到 starter-pack。
- [x] 落地 case-24 与 smoke 断言，覆盖 evidence/diff guard。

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

## Verification Waivers
- none。

## Browser / UI Evidence
- not-needed。

## Next Action
- 等待用户决定是否提交/推送，或是否同步到 Codex Home / 业务项目。

## Handoff
- 当前阶段：已完成。
- 已完成：真实任务复盘、优化方向选择、Design Gate / 测试阶梯 / 缺陷闭环 / 证据矩阵 / Diff-to-Plan / 失败止损 / 上下文压缩补强和验证。
- 正在做：none。
- 下一步：如用户要求，执行提交/推送和同步。
- 必须先读的文件：`task_plan.md`、`starter-pack/project/AGENTS.md`、`starter-pack/project/.agents/templates/task_plan.md`。
- 归档建议：完成后复制三文件到 `.agents/tasks/20260502-real-task-workflow-retrospective/`。
- 归档状态：not-archived
- 当前最大风险：尚未提交/推送；业务项目和 Codex Home 尚未同步本轮改动。
