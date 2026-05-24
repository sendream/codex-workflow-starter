---
name: ship-check
description: "按功能清单、验收标准、测试结果和手工 QA 项核对当前改动是否具备交付条件。仅在显式点名 `ship-check` 或项目 `AGENTS.md` 明确要求执行此步骤时使用。"
---

# Ship Check

## Purpose
只在显式触发时使用。

这个 skill 只回答“当前改动能不能交付”，不替代代码评审。

默认先执行 `core ship-check`。只有 `high / release`、`external-system`、构建 jar / dist / container / 部署包、多个 waiver / tooling gap、脏工作区影响交付、用户明确要求完整发布核对时，才展开 `release extension`。不要把 standard 任务拖入完整 release 检查。

## Inputs
- `.agents/references/feature-index.md`
- 相关 `Requirement ID` / `Feature ID`
- 可选 `Issue ID` / `PR ID` / `Release note`
- `task_plan.md` 的 `Risk Tier`、`Requirement Contract` 和 `Verification Matrix`
- `task_plan.md` 的 `Behavior Scenarios`、`Example Table` 和 `Interface / Domain Contract Delta`，仅当本次触发 Behavior / Example Contract、字段契约、权限、导入导出、需求易误解、负向 / 边界不清、high / release；普通单点 bugfix 不默认读取
- `task_plan.md` 的 `Impact Scope` 和 `Execution Table` slice 验证状态
- `task_plan.md` 的 `Negative Constraints` 和 `Acceptance Evidence Map`
- `task_plan.md` 的 `Architecture Impact`
- `.agents/references/tooling-map.md`，仅当 `Verification Matrix` 或当前风险要求工具检查时读取
- `.agents/references/project-conventions.md` 和 `.agents/references/common-pitfalls.md`，仅当任务涉及环境、构建、测试、部署、SSH、浏览器、外部命令或失败路径沉淀时读取
- 改动文件列表或 diff 摘要
- 测试结果
- 手工 QA 记录，若有
- 需要同步的文档或配置项，若有
- `progress.md` 的 `Changed Files Manifest`、`Dirty Worktree Summary`、`Release Artifact Source Gate`、`Verification Waivers`、`Tooling Gaps` 和 `Browser / UI Evidence`
- `progress.md` 的 `Run Evidence`，以及 `.agent-state/runs/<run_id>/manifest.json` 和关键 artifact（如存在）；旧 `.agents/runs/<run_id>/...` 只做兼容读取
- `progress.md` 的 `Acceptance Evidence`、`Diff-to-Plan` 和 `Failure Loop Guard`
- `progress.md` 的 `Environment Debt Status`，仅当已知坏环境、稳定替代方案或环境修复边界影响交付
- `progress.md` 的 `Grill Check`、`Test Evidence Gate` 和 `External Skill Intake`
- `progress.md` 的 `Review / Audit Boundary`，仅当本次任务来自审查 / 评估 / 核查 / 复盘，或从 reviewer finding 转入实现。
- `progress.md` 的 `Isolated Reviewer` assessment，`high / release` 必须记录；这不等于必须启动 reviewer
- `progress.md` 的 `Active Task Migration Check`，仅当最近同步 / 升级过 workflow 资产且当前三文件仍为 active complex/high/release 任务
- `progress.md` 的 `Defect Status`，仅当本次是 bugfix、回归、测试失败、生产问题或用户可复现异常
- `findings.md` 的 `Defect Records`
- `findings.md` 的 `Knowledge Promotion`
- Local Workflow Overlay Boundary 检查：准备交付清理、commit / push 或源码打包时，确认 workflow overlay 只从 tracking / staging / package 排除，不从本地工作树删除。

## Output
`core ship-check` 产出：
1. 已实现项
2. 未完成项
3. 测试覆盖状态
4. 手工验证清单
5. 文档 / 配置 / 发布前置项缺口
6. 剩余风险
7. Release note 建议：无需 / 建议内容 / 待补
8. 交付建议：yes / no / yes with conditions
9. Dirty / sensitive risk：无 / 已隔离 / 待清理 / 阻断
10. Verification waiver：无 / 条件接受 / 不可接受
11. Handoff：complete / missing / stale

`release extension` 额外产出：
- Tooling gaps、Final Evidence Ledger、Script capture、Known-bad path guard、Environment debt、Release artifact source、Rollback / deploy / red-team readiness。

## Workflow
0. 先判断档位：`core ship-check` 用于 standard / focused 收口；`release extension` 只在 Purpose 中列出的高风险条件触发。未触发 release extension 时，不读取 release-only evidence，也不要求同步所有 `progress.md` 字段。
1. 读取 `feature-index.md`，确认当前功能范围、状态、测试入口和手工 QA 入口。
2. 对照本次改动，列出已覆盖的功能点。
3. 明确列出未覆盖、部分覆盖或条件覆盖的功能点。
4. 对照 `Verification Matrix` 汇总自动化验证结果，并标出缺失验证。
5. 如果本次触发 Behavior / Example Contract，检查 `Behavior Scenarios` 是否存在 linked `scenario_id`，或明确 `not-needed`；普通单点 bugfix 不因 bugfix 身份默认要求 Behavior Scenarios；缺失时不得给出无条件 `yes`。
6. 如果 API、数据模型、字段语义、权限或外部系统契约变化，检查 `Interface / Domain Contract Delta` 是否说明 old/new behavior、null / empty semantics、compatibility 和 negative cases。
7. 检查 `Verification Matrix` 是否按项目 Test Strategy Ladder 覆盖了当前改动类型，并通过 `scenario_id` 或明确 `not-needed` 链接行为场景；如果只写了泛泛的“已测试”或只跑构建而未覆盖真实风险，不得给出无条件 `yes`。
8. 如果 `high` / `release` 且需求、领域词汇、历史决策、权限、数据流或架构边界不清，检查 `Grill Check` 是否完成或有 waiver；缺失时不得给出无条件 `yes`。
9. 如果是 `high` / `release` 行为变化、bugfix、核心逻辑或跨层改动，检查 `Test Evidence Gate` 是否有复现、行为测试、API smoke、浏览器回归或 waiver；缺失时不得给出无条件 `yes`。
10. 如果当前 `Risk Tier` 是 `high` 或 `release`，先运行 `.agents/scripts/tooling-router.py --mode plan` 查看本次匹配工具；如果 `progress.md` 没有 `tooling-router` 记录，先补记录。
9. 如果 router 选择了状态为 `available` / `required` 的工具，运行 `.agents/scripts/tooling-router.py --mode run`，并把 `.agent-state/runs/<run_id>/tooling-router-result.json` 或替代证据写入 `progress.md` 的 `Run Evidence`。
10. 如果 router 返回 `approval-required`，不得把对应工具写成已通过；先取得用户确认后再用 `--approved` 执行，或在 `Verification Waivers` 写明跳过原因。
11. 如果 tooling map 中存在匹配的 `block` 工具，必须有通过记录或明确标记为不可交付；`release` 任务中匹配的 `secret-scan`、`dependency-scan` 或 `block` 工具 disabled / missing / skipped 时，必须写入 `Tooling Gaps` 或 `Verification Waivers`。
12. 对照 `git status --short`、`.agents/scripts/classify-worktree-dirty.py --format json` 输出、diff 摘要或交付清单，补齐 `Changed Files Manifest` 和 `Dirty Worktree Summary`；`release` 任务必须区分本任务改动、既有脏文件、敏感文件、生成物、大文件和部署包；多人协作、多子仓库或已有脏文件时，必须记录 `repo / branch / base` 和 `collaboration notes`。
13. 如果任务准备交付清理、源码打包、commit / push，先执行 Local Workflow Overlay Boundary：workflow overlay 默认不得 staged；清理交付物只能 `git rm --cached` / local exclude / package exclude，不能删除本地 `AGENTS.md`、三文件、`.agents/` 或 `.agent-state/`。可用 `.agents/scripts/validate-workflow-overlay-boundary.py --staged-only --require-local-exclude` 验证；失败时不得给出无条件 `yes`。
14. 如果任务准备 commit / push，优先补 `.agents/scripts/classify-worktree-dirty.py --staged-only --format json`；staged diff 中未解释的 `.env*`、runtime data、dump、HAR、trace 或大文件视为 S0 blocker。
15. 做 Diff-to-Plan 检查：实际 diff 不得违反 `Scope`、`Negative Constraints` 和 `Execution Table`；计划外文件必须有原因、计划更新和对应验证。
16. 对失败、超时、不可运行或被替代验证覆盖的必需检查，补齐 `Verification Waivers`；没有 owner、后续动作或替代证据时，不得给出无条件 `yes`。
16. 检查每个验收项是否有 `Acceptance Evidence`：命令、artifact、截图、trace、API 响应摘要或人工 QA 记录；缺失时不得给出无条件 `yes`。
17. 将 `Verification Matrix`、补充脚本、人工 QA 和 waiver 合成 `Final Evidence Ledger`；复杂任务 / release 缺少最终口径时不得给出无条件 `yes`。
18. 如果临时脚本作为交付证据，检查 `Verification Script Capture` 是否记录 captured path、sha256、command 和 output artifact；缺失时不得把脚本结果当作最终证据。
19. 如果是 `release` 级 UI / 浏览器改动，补齐 `Browser / UI Evidence`，至少记录截图、trace、report、CDP check 或明确跳过原因。
19a. 如果当前任务来自 review / audit / 评估 / 核查 / 复盘，或从 reviewer / Gemini / 第三方 finding 转入实现，检查 `Review / Audit Boundary` 是否记录 `Mode`、`Write authorization`、`Authorization source`、`Allowed write scope` 和 `Transition decision`；`Mode=review-only / plan-only` 却出现实现证据时不得给出无条件 `yes`，可用 `.agents/scripts/validate-review-authorization.py --strict-trigger` 检查。
20. 如果当前任务是 `high` / `release`，检查 `progress.md` 的 `Isolated Reviewer` 是否记录 assessment；缺失时不得给出无条件 `yes`。这一步默认只要求评估记录；但当 reviewer 已被评为 `preferred` 且存在任务级 / 会话级授权时，必须看到 `Start required=yes` 和 `started / unavailable / incomplete` 的具体结果，不能用“未授权”作为 fallback。可用 `.agents/scripts/validate-reviewer-assessment.py --strict-trigger` 做结构检查。
20a. 如果最近同步 / 升级过 workflow 资产，且当前任务仍是 active complex/high/release，检查 Active Task Migration Check 是否通过；可用 `.agents/scripts/validate-active-task-migration.py --task-plan task_plan.md --progress progress.md`。失败时不得给出无条件 `yes`，除非有明确迁移 waiver 和后续 owner。
21. 从这里开始属于 `release extension`；若当前任务未触发 release extension，跳到步骤 28 并只保留 core 结论。如果是 `release` / `external-system`，检查 `Release S0/S1 Red-team` 是否覆盖权限认证、生产配置、数据回退、tracked `.env` / runtime data、Release Artifact Source Gate 和 rollback point。
22. 如果 `release` / `external-system` 产出 jar / dist / container / 部署包，检查 `Release Artifact Source Gate` 是否记录 `clean-source-build / source-manifest-build / allowed-diff-build`、`.agent-state/runs/<run_id>/release-source/`、artifact sha256、`intended-source-files.json` per-file sha、unrelated dirty source disposition；`allowed-source-scope.txt` 只作为旧包兼容字段。三种模式都不满足时，只有 `Source mode=blocked`、用户 explicit user risk acceptance 和完整 waiver 同时存在，才允许条件继续。
23. 如果本次是 bugfix、回归、测试失败、生产问题或用户可复现异常，检查 `Defect Records`、`Defect Closure Criteria` 和 `Defect Status` 是否闭环；缺少修复前复现证据、期望/实际、环境或修复后回归证据时，不得给出无条件 `yes`。
24. 如果 `Failure Loop Guard` 显示同一错误已 3 次失败，除非已有新方案和明确证据，否则不得建议继续原路径交付。
25. 如果已知坏环境已有稳定替代方案，检查 `Environment Debt Status` 是否记录坏环境、稳定替代方案、生产阶段策略、修复触发条件和 owner；如果交付中默认重试 / 修复坏环境且没有用户授权或环境修复目标，不得给出无条件 `yes`。
26. 如果已知坏环境没有稳定替代方案，检查是否已作为当前 blocker 处理；不得把环境 blocker 包装成可交付。
27. 如果引入外部 skill / tool，检查 `External Skill Intake` 是否说明 catalog-only、repo-local、tooling-router、rejected 或 trial 决策，以及权限边界。
28. 如果需要手工验证，整理成可执行 checklist。
29. 检查 `Issue ID`、`PR ID`、`Release note` 是否需要同步；没有 tracker 时标记为 optional，不强制阻塞。
30. 检查是否有遗漏的文档更新、配置更新、迁移步骤或发布前置动作。
31. 如果 `Architecture Impact` 是 `yes`，检查是否已更新 `architecture-notes.md`，或是否有明确不更新理由。
32. 检查 `Execution Table` 的每个 slice 是否有输入、输出、验收、验证结果和证据；缺失时不得给出无条件 `yes`。
33. 如果任务准备 commit / push，检查 `progress.md` 是否有 Push Gate、Red-team Review、Diff-to-Plan 和敏感操作记录；普通任务可标记为轻量通过，`high` / `release` 必须写明结论。
34. 检查 `findings.md` 的 `Knowledge Promotion`：重复错误、环境坑、架构决策、项目入口和功能状态是否需要沉淀到 `README.md` 或 `.agents/references/`；必须给出 `promote / defer / none` 决策，不需要时写明原因。若 `Errors / Failed Attempts` 或 `Failure Loop Guard` 记录了稳定坏路径和替代路径，必须单独检查是否已更新 `project-conventions.md` / `common-pitfalls.md`，或写明 defer owner。
35. 检查 `Handoff` 的归档建议和归档状态，不得沿用上一任务的归档路径。
36. 如果上下文已经很大、出现 compact 失败或阶段已完成，建议先归档压缩三文件并开新会话，不要求继续 resume 旧长会话。
37. 给出明确交付建议，并写清条件和风险。
38. 把结论同步到 `progress.md`，但只写当前档位相关字段：core 至少同步 `Validation`、`Acceptance Evidence` 或 `Final Evidence Ledger` 摘要、`Diff-to-Plan`、`Verification Waivers`、`Changed Files Manifest`、`Dirty Worktree Summary`、`Isolated Reviewer` assessment（high/release）、`Next Action`、`Blocked By` 和 `Handoff`；release extension 才同步 Release Artifact Source Gate、Tooling Gaps、Environment Debt、Browser / UI Evidence、Release S0/S1 Red-team、Delivery Metadata 等完整发布字段。

## Guardrails
- 不把“代码已经写完”当成可交付。
- 未验证项必须单列，不要混在结论里。
- 如果交付条件依赖额外动作，必须写成显式条件。
- 代码质量问题仍然要回到 `code_review.md` 收口，不在这里替代评审。
- 不默认运行 tooling map 里的所有工具；只检查当前风险和改动类型需要的项。
- 未登记或非 `block` 工具缺失时，只记录风险，不自动判定不可交付。
- 不手工实现工具选择逻辑；统一通过 `tooling-router.py` 读取 `Verification Matrix` 和 `tooling-map.md`。
- 没有 evidence 的必需验证不能被写成已通过；只允许写成未验证或 waiver。
- 没有 evidence 的验收项不能被写成已满足；只允许写成未验证或 waiver。
- 高风险 Grill Check 缺失或 Test Evidence Gate 缺少证据时，不能给出无条件 `yes`；只能写条件交付或 waiver。
- `high` / `release` 缺少 Isolated Reviewer assessment 记录时，不能给出无条件 `yes`；preferred reviewer 已获任务级 / 会话级授权时，不能用“未授权”降级，只能记录 started、工具不可用或 review-incomplete。
- 缺陷没有修复前复现证据、期望/实际、环境和修复后回归证据时，不能写成已关闭；最多写成 `waived` 或 `yes with conditions`。
- 实际 diff 违反 `Negative Constraints` 且没有计划更新或用户确认时，不得给出无条件 `yes`。
- `release` 任务没有 `Changed Files Manifest` 时，不得给出无条件 `yes`。
- `release` 任务没有 `Dirty Worktree Summary`，或敏感 / 生成物 / 大文件风险未解释时，不得给出无条件 `yes`。
- `release` / `external-system` 构建产物缺少 `Release Artifact Source Gate`，或 dirty source 未解释且没有 `Source mode=blocked`、用户 explicit user risk acceptance 和完整 waiver 时，不得给出无条件 `yes`。
- `release` / `external-system` 没有 S0/S1 Red-team 结论时，不得给出无条件 `yes`。
- staged diff 中未解释的 `.env*`、runtime data、dump、HAR、trace 或大文件不得交付。
- workflow overlay 文件 staged、workflow overlay deletion staged，或本地 overlay 被交付清理删除时，不得交付；“不要上传 agent 文件”只能解释为排除 Git tracking / staging / delivery package。
- 复杂任务 / release 缺少 `Final Evidence Ledger`，或 ledger 与 Matrix / waiver 互相矛盾时，不得给出无条件 `yes`。
- 同步 / 升级 workflow 后 active high/release 三文件未迁移到当前 gate、三文件 active task id 不一致，或 Active Task Migration Check 失败时，不得给出无条件 `yes`。
- 临时脚本作为最终证据但未捕获到 `.agent-state/runs/<run_id>/scripts/` 时，不得把该脚本结论写成已验证。
- `release` 任务中匹配的安全或依赖扫描 disabled / skipped 且没有 waiver / tooling gap 时，不得给出无条件 `yes`。
- stale archive path、未解释的验证豁免、未隔离的部署产物都必须写成条件或阻断项。
- 不要求所有任务更新 README 或 references；只要求复杂任务收口时明确是否需要沉淀。
- 已知坏路径已经在 `project-conventions.md` 或 `common-pitfalls.md` 中记录时，不能把重试该坏路径后的失败写成“新发现”；必须说明为什么重试、是否仍 defer，以及下次默认稳定路径是什么。
- 已知坏环境已有稳定替代方案时，不能把生产开发 / 发布交付中的环境修复尝试写成正常交付路径；必须记录 Environment Debt，或说明本轮获得了用户授权且目标就是环境修复。
