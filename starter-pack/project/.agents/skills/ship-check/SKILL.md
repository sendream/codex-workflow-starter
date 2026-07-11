---
name: ship-check
description: "按功能清单、验收标准、测试结果和手工 QA 项核对当前改动是否具备交付条件。仅在显式点名 `ship-check` 或项目 `AGENTS.md` 明确要求执行此步骤时使用。"
---

# Ship Check

## Purpose
只在显式触发时使用。

这个 skill 只回答“当前改动能不能交付”，不替代代码评审。

Usage boundary: project `AGENTS.md` 的 Gate Registry / Top-Level Routing 是触发和冲突裁决入口；本 skill 只展开已触发的 `G17_SHIP_CHECK`、`G18_RELEASE_SOURCE` 和相关 evidence gate，不得把 standard 任务默认升级到完整 release extension。

默认先执行 `core ship-check`。只有 `Risk Tier=high/release`、`Impact Scope=external-system`、构建 jar / dist / container / 部署包、多个 waiver / tooling gap、脏工作区影响交付、用户明确要求完整发布核对时，才展开 `high-risk addendum` 或 `release extension`。不要把 standard 任务拖入完整 release 检查。

## Forbidden Actions
- 不把 ship-check 当作代码评审、测试执行器、部署工具、push 授权、release runner 或 reviewer 启动器。
- 不因本 skill 被加载而把 standard / focused 任务升级到 high-risk addendum 或 release extension；必须由项目 `AGENTS.md` 和任务事实触发。
- 不把缺失 evidence、失败命令、approval-required 工具、disabled block 工具、stale index、未解释 dirty worktree 或 waiver 写成已通过。
- 不删除或清理本地 workflow overlay；“不要上传 workflow 文件”只能通过 staging/package/local exclude 处理。
- 不把 reviewer finding、Graphify / CodeGraph 输出、tooling-router plan、manual note 或口头确认单独当作交付 PASS。

## Validation
- 修改本 skill 后至少运行 `python3 .agents/scripts/validate-local-skills.py --root . --strict-quality` 或在 starter 源仓库运行等价命令。
- 如果改动影响 closeout、release source、evidence waiver、tooling-router、dirty worktree、reviewer assessment 或 post-commit closeout，同时运行对应 workflow smoke / eval。
- Ship-check 结论必须能回到 `Verification Matrix`、Acceptance Evidence、run manifest、waiver、dirty summary 和 changed files；不能只依据“实现完成”。
- `yes` 只在必需 evidence 完整且没有阻断 waiver 时给出；证据不完整时必须输出 `no` 或 `yes with conditions`。

## References Boundary
- 本 skill 只做交付条件核对；代码质量判断回到 `code_review.md`，Role Reviewer 启动规则回到 `.agents/references/workflow/reviewer-governance.md`。
- Release provenance、waiver、run evidence、dirty summary 和 final ledger 由 `progress.md` / `.agent-state/runs/<run_id>/` 承载；本 skill 只引用和判定，不创建第二状态源。
- 项目部署规则、环境坑、稳定命令、回滚路径和长期交付约束属于 `.agents/references/`，不是 skill 固化事实。
- 如果本 skill 与项目根 `AGENTS.md`、release validators 或 task closeout validator 冲突，以项目根 `AGENTS.md` 和 deterministic validators 为准。

## Inputs

### Core inputs
- `task_plan.md` 的 `Risk Tier`、`Impact Scope`、`Requirement Contract`、`Verification Matrix`、`Execution Table`、`Negative Constraints` 和验收 / 范围字段。
- `progress.md` 的当前状态、`Changed Files Manifest`、`Validation`、`Acceptance Evidence` / focused evidence 摘要、`Diff-to-Plan`、必要 waiver、必要 dirty summary、`Next Action` 和 `Handoff`。
- 改动文件列表或 diff 摘要。
- 测试结果、手工 QA 记录和需要同步的文档 / 配置项，如存在。
- 相关 `Requirement ID` / `Feature ID`、`Issue ID` / `PR ID` / `Release note`，如本项目启用或本任务明确提供。

### Triggered behavior / defect inputs
- `Behavior Scenarios`、`Example Table` 和 `Interface / Domain Contract Delta`：仅当本次触发 Behavior / Example Contract、字段契约、权限、导入导出、需求易误解、负向 / 边界不清、high / release；普通单点 bugfix 不默认读取。
- `Defect Status` 和 `findings.md#Defect Records`：仅当本次是 bugfix、回归、测试失败、生产问题或用户可复现异常。
- `Architecture Impact`：仅当接口、数据流、领域语义、模块边界、权限 / 认证 / 部署结构变化。

### High-risk inputs
- `.agents/references/tooling-map.md`：仅当 `Verification Matrix`、Risk Tier 或当前风险要求工具检查。
- `.agents/references/project-conventions.md` / `common-pitfalls.md`：仅当涉及环境、构建、测试、部署、SSH、浏览器、外部命令或失败路径沉淀。
- `Run Evidence` 和 `.agent-state/runs/<run_id>/manifest.json`：当验证证据、high/release、strict closeout 或 artifact-bearing run 需要可复核证据时读取；旧 `.agents/runs/<run_id>/...` 只做兼容读取。
- `Grill Check`、`Test Evidence Gate`、`External Skill Intake`、`Environment Debt Status`、`Active Task Migration Check`：仅在对应 gate 被触发时读取。
- Role Reviewer assessment：`Risk Tier=high/release` 或 `Impact Scope=external-system` 必须记录；只检查是否有 assessment、typed result 和 fallback，具体启动规则见 `.agents/references/workflow/reviewer-governance.md`。

### Release extension inputs
- `Release Artifact Source Gate`、`Tooling Gaps`、`Browser / UI Evidence`、Release S0/S1 Red-team、rollback / deploy readiness。
- `Dirty Worktree Summary` 的 sensitive/runtime/generated/release artifact 分类。
- Local Workflow Overlay Boundary：准备交付清理、commit / push 或源码打包时，确认 workflow overlay 只从 tracking / staging / package 排除，不从本地工作树删除。

### Optional project index inputs
- `.agents/references/feature-index.md` 仅当项目已维护 Feature / Requirement index、任务提供 Feature ID，或当前功能范围不清时读取；focused standard 任务不因 ship-check 本身强制读取。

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

`high-risk addendum` 额外产出：
- Tooling-router plan、Final Evidence Ledger、Role Reviewer assessment、Test Evidence Gate / Grill Check 结论。

`release extension` 额外产出：
- Tooling gaps、Final Evidence Ledger、Script capture、Known-bad path guard、Environment debt、Release artifact source、Rollback / deploy / red-team readiness。

## Workflow

### Core Workflow
C0. 先判断档位：`core ship-check` 用于 standard / focused 收口；`high-risk addendum` 只在 `Risk Tier=high/release` 或关键风险触发；`release extension` 只在 Purpose 中列出的发布 / 外部系统条件触发。未触发 addendum / extension 时，不读取对应 evidence，也不要求同步所有 `progress.md` 字段。
C1. 如果项目启用 Feature / Requirement index、任务提供 Feature ID，或当前功能范围不清，读取 `feature-index.md`；否则用 `task_plan.md` 和 diff 摘要确认当前功能范围。
C2. 对照本次改动，列出已覆盖、未覆盖、部分覆盖或条件覆盖的功能点。
C3. 对照 `Verification Matrix` 汇总自动化验证结果，并标出缺失验证。
C4. 如果本次触发 Behavior / Example Contract，检查 `Behavior Scenarios` 是否存在 linked `scenario_id`，或明确 `not-needed`；普通单点 bugfix 不因 bugfix 身份默认要求 Behavior Scenarios；缺失时不得给出无条件 `yes`。
C5. 如果 API、数据模型、字段语义、权限或外部系统契约变化，检查 `Interface / Domain Contract Delta` 是否说明 old/new behavior、null / empty semantics、compatibility 和 negative cases。
C6. 检查 `Verification Matrix` 是否按项目 Test Strategy Ladder 覆盖当前改动类型，并通过 `scenario_id` / `case_class` 或明确 `not-needed` 链接行为场景；如果只写了泛泛的“已测试”、只跑构建、或只覆盖 happy path 而未覆盖真实风险，不得给出无条件 `yes`。
C6a. 如果本次是 `high` / `release`、核心行为、权限 / 认证、字段契约、数据迁移或回归，检查 `case_class` 是否至少覆盖正常路径和一个主要风险类别（负向、边界、权限拒绝、兼容性、失败路径、property 或 contract），或有明确 waiver / not-needed reason。
C7. 做 Diff-to-Plan 检查：实际 diff 不得违反 `Scope`、`Scope Control`、`Negative Constraints` 和 `Execution Table`；计划外文件必须有原因、计划更新和对应验证。若源码文件数超过 10 或跨 3 个以上业务模块，必须有 split / continue reason / user-approved-wide-scope。
C8. 对失败、超时、不可运行或被替代验证覆盖的必需检查，补齐 `Verification Waivers`；没有 owner、后续动作或替代证据时，不得给出无条件 `yes`。
C9. 检查每个验收项是否有 `Acceptance Evidence`：命令、artifact、截图、trace、API 响应摘要或人工 QA 记录；缺失时不得给出无条件 `yes`。
C10. 如果需要手工验证，整理成可执行 checklist；UI、浏览器、扩展或人工 QA 任务优先写入 `Manual Validation Checklist`。
C11. 对照 `git status --short`、`.agents/scripts/classify-worktree-dirty.py --format json` 输出、diff 摘要或交付清单，补齐当前档位需要的 `Changed Files Manifest` 和 `Dirty Worktree Summary`；敏感 / 生成物 / 大文件风险未解释时不得交付。
C12. 如果任务准备交付清理、源码打包、commit / push，先执行 Push Gate / Local Workflow Overlay Boundary：workflow overlay 默认不得 staged；清理交付物只能 `git rm --cached` / local exclude / package exclude，不能删除本地 `AGENTS.md`、三文件、`.agents/` 或 `.agent-state/`。可用 `.agents/scripts/validate-workflow-overlay-boundary.py --staged-only --require-local-exclude` 做结构检查。
C13. 如果当前任务来自 review / audit / 评估 / 核查 / 复盘，或从 reviewer / Gemini / 第三方 finding 转入实现，检查 `Review / Audit Boundary` 是否记录授权边界；被接受并修复的 finding 应能在 `Review Finding Closure Map` 追溯到修复证据和验证证据。
C14. 如果本次是 bugfix、回归、测试失败、生产问题或用户可复现异常，检查 `Defect Records`、`Defect Closure Criteria` 和 `Defect Status` 是否闭环；缺少修复前复现证据、期望/实际、环境或修复后回归证据时，不得给出无条件 `yes`。
C15. 如果 `Failure Loop Guard` 显示同一错误已 3 次失败，除非已有新方案和明确证据，否则不得建议继续原路径交付。
C16. 检查 `Issue ID`、`PR ID`、`Release note`、commit granularity、遗漏的文档更新、配置更新、迁移步骤或发布前置动作；一个 commit 默认只对应一个任务目标，代码、生成物、文档拆分的例外必须解释；没有 tracker 时标记为 optional，不强制阻塞。
C17. 如果 `Architecture Impact` 是 `yes`，检查是否已更新 `architecture-notes.md`，或是否有明确不更新理由。
C18. 检查 `Execution Table` 的每个 slice 是否有输入、输出、验收、验证结果和证据；缺失时不得给出无条件 `yes`。
C18a. 如果 `Execution Table` 标记 `parallel_safe=no` 或 `conflict-risk`，不得把未协调的并行 agent 输出当作已收口证据。
C19. 给出明确交付建议，并写清条件和风险。
C20. 把结论同步到 `progress.md`，但只写当前档位相关字段：core 至少同步 `Validation`、`Acceptance Evidence` 或 focused evidence 摘要、`Diff-to-Plan`、必要 waiver、必要 dirty summary、`Next Action`、`Blocked By`、G21 closeout decision 和 `Handoff`。不要为普通 `standard` 强行填满 release-only 字段。

### High-risk Addendum
H1. 如果 `high` / `release` 且需求、领域词汇、历史决策、权限、数据流或架构边界不清，检查 `Grill Check` 是否完成或有 waiver；缺失时不得给出无条件 `yes`。
H2. 如果是 `high` / `release` 行为变化、核心逻辑、跨层改动、权限 / 认证、字段契约、数据迁移或回归问题，检查 `Test Evidence Gate` 是否有 `Test-first decision`、复现、行为测试、API smoke、浏览器回归或 waiver；普通 focused bugfix 可只检查修复前复现和修复后回归证据。缺失时不得给出无条件 `yes`。
H2a. 选择 red-green、回归闭环、高风险缺陷、核心 / 跨层 / 权限 / 字段 / 迁移改动，或普通 focused bugfix 缺少明确 pre/post evidence 时，检查是否有 red-green anti-overfit evidence：pre-fix command、expected failing assertion、post-fix command、same scenario_id 和至少一个主要风险 case；缺失时只能给条件交付或 waiver。普通 focused bugfix 已有修复前复现和修复后回归证据时，不因未填完整 red-green 表阻断。
H3. 如果当前 `Risk Tier` 是 `high` 或 `release`，先运行 `.agents/scripts/tooling-router.py --mode plan` 查看本次匹配工具；如果 `progress.md` 没有 `tooling-router` 记录，先补记录。匹配工具要运行时用 `.agents/scripts/tooling-router.py --mode run`；`approval-required` 不得写成已通过。
H4. 如果 tooling map 中存在匹配的 `block` 工具，必须有通过记录或明确标记为不可交付；`release` 任务中匹配的 `secret-scan`、`dependency-scan` 或 `block` 工具 disabled / missing / skipped 时，必须写入 `Tooling Gaps` 或 `Verification Waivers`。
H5. 将 `Verification Matrix`、补充脚本、人工 QA 和 waiver 合成交付口径；`high` / `release` / 多 waiver / 已触发 strict validator 的复杂任务必须写完整 `Final Evidence Ledger`。命令型 PASS 证据必须引用 `.agent-state/runs/<run_id>/manifest.json` 或 durable run artifact，不能写成 `manual note: command passed`。普通 `standard` 可记录 focused evidence 摘要，不因未展开完整 ledger 默认阻断。
H6. 如果临时脚本作为交付证据，检查 `Verification Script Capture` 是否记录 captured path、sha256、command 和 output artifact；缺失时不得把脚本结果当作最终证据。
H7. 如果当前任务是 `high` / `release`，或 `Impact Scope=external-system`，检查 Role Reviewer assessment 是否存在；有 active 三文件写权限时检查 `progress.md`，只读审查无写授权时检查最终回复或指定 `report-write-only` artifact。ship-check 只核对 assessment、typed start / non-start / incomplete result、fallback 和交付影响；完整启动细则见 `.agents/references/workflow/reviewer-governance.md`，可用 `.agents/scripts/validate-reviewer-assessment.py --strict-trigger` 检查结构。
H8. 如果最近同步 / 升级过 workflow 资产，且当前任务仍是 active complex/high/release，检查 Active Task Migration Check 是否通过；失败时不得给出无条件 `yes`，除非有明确迁移 waiver。
H9. 如果已知坏环境已有稳定替代方案，检查 `Environment Debt Status` 是否记录坏环境、稳定替代方案、生产阶段策略、修复触发条件；如果交付中默认重试 / 修复坏环境且没有用户授权或环境修复目标，不得给出无条件 `yes`。
H10. 如果引入外部 skill / tool，检查 `External Skill Intake` 是否说明 catalog-only、repo-local、tooling-router、rejected 或 trial 决策，以及权限边界。
H10a. 如果启用新工具、connector 或 MCP，检查 `tooling-map.md` 是否有 Tool / Connector Capability Card；缺失时不要把工具结果当作稳定 gate，也不要允许外部内容直接触发 connector read / write / deploy / push。
H11. 检查 `findings.md` 的 `Knowledge Promotion`：重复错误、环境坑、架构决策、项目入口和功能状态是否需要沉淀到 `README.md` 或 `.agents/references/`；必须给出 `promote / defer / none / not-needed / already-promoted` 决策，不需要时写明原因。
H12. 检查 `Handoff` 的归档建议和归档状态，不得沿用上一任务的归档路径。上下文很大、compact 失败或阶段完成时，建议先归档压缩三文件并开新会话。
H13. `high` / `release` 或 `Impact Scope=external-system` 收口时，优先运行 `.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json` 作为 fail-closed 总闸；它只编排现有 validators，不启动 reviewer、不创建 runner、不替代本 skill 的交付判断。失败时不得给出无条件 `yes`，除非 owning gate 明确允许 waiver 且 waiver 完整。本轮 commit / push 成功后，还要运行 post-submit closeout，更新三文件 `Lifecycle state=submitted/archived`，并清掉 stale commit/push next action。

### Release Extension
R1. 如果当前任务未触发 release extension，跳过本段；如果是 `Risk Tier=release` 或 `Impact Scope=external-system`，检查 `Release S0/S1 Red-team` 是否覆盖权限认证、生产配置、数据回退、tracked `.env` / runtime data、Release Artifact Source Gate 和 rollback point。
R2. 如果 `Risk Tier=release` 或 `Impact Scope=external-system` 产出 jar / dist / container / 部署包，检查 `Release Artifact Source Gate` 是否记录 `clean-source-build / source-manifest-build / allowed-diff-build`、`.agent-state/runs/<run_id>/release-source/`、artifact sha256、`intended-source-files.json` per-file sha、unrelated dirty source disposition；`allowed-source-scope.txt` 只作为旧包兼容字段。项目启用 GitHub/SLSA/npm provenance 时，检查 `Attestation mode`、verification 结果和 artifact；未启用时 `local-only / not-needed` 即可。
R3. 三种 release source 模式都不满足时，只有 `Source mode=blocked`、用户 explicit user risk acceptance 和完整 waiver 同时存在，才允许条件继续。
R4. release extension 才同步 Release Artifact Source Gate、Tooling Gaps、Environment Debt、Browser / UI Evidence、Release S0/S1 Red-team、Delivery Metadata 等完整发布字段。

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
- 核心行为、权限 / 认证、字段契约、数据迁移、release 或回归只覆盖正向样例且没有 waiver / not-needed reason 时，不能给出无条件 `yes`。
- `high` / `release` 或 `Impact Scope=external-system` 缺少 Role Reviewer assessment 记录时，不能给出无条件 `yes`；preferred reviewer 未启动或未完成时必须有 typed result、具体原因、本地 fallback 和交付影响。ship-check 不重复判定完整 Capability Fact Rule，细则以 `.agents/references/workflow/reviewer-governance.md` 和 reviewer validators 为准。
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
