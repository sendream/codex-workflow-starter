# Workflow Module: lifecycle-recovery

Runtime authority: detailed reference only; project `AGENTS.md` remains routing authority.
Default loading: no; read only when the matching gate or task phase is active.
State boundary: no task state, runner authority, or delivery approval.

## Defect Management
缺陷管理是三文件内的轻量闭环，不是独立 tracker。

触发条件：
- 修复 bug、回归、测试失败、生产问题或用户可复现异常。
- `Verification Matrix` 中有必需验证失败、超时、flaky 或被 waiver 替代。
- 同一问题进入 3-Strike protocol，或需要跨会话继续定位。

记录位置：
- `findings.md` 的 `Defect Records` 记录复现、期望/实际、环境、严重度、优先级、影响范围、根因、修复策略、回归证据和状态。
- `task_plan.md` 的 `Defect Closure Criteria` 记录关闭条件。
- `progress.md` 的 `Defect Status` 记录状态、owner、验证证据和是否允许交付。

规则：
- 修复前必须先有复现证据：失败测试、失败命令、接口返回、浏览器步骤、截图/trace 或人工可复现记录。
- 先建立最小可复现反馈环，再提出假设、修复和回归；没有反馈环时不得把猜测修复写成 verified。
- 无法复现时写明 `no-repro`、替代验证和 owner；不得把猜测修复标记为 `verified`。
- 修复后必须有回归证据，且能对应修复前的复现路径。
- 状态只用：`open -> triaged -> fixing -> fixed -> verified -> closed`；无法稳定复现写 `no-repro`，验证豁免写 `waived`，不适用写 `not-needed`。
## Failure Loop Guard
- 同一编译、测试、登录、部署、浏览器或数据检查错误连续失败 3 次，必须停止盲目重试。
- 停止后把已尝试路径、最新错误、当前假设和下一种不同方案写入 `findings.md` 的 `Errors / Failed Attempts`，并更新 `progress.md`。
- 第 2 次失败后，下一次尝试必须改变假设、命令、输入、路径、验证方式或技术路线。
- 涉及生产、数据库、权限、认证或部署时，不等到第 3 次；一旦可能扩大损害，先停下说明风险和回退点。
## Execution Loop Health
Execution Loop Health 是 Failure Loop Guard 的结构化证据，不是新的全任务流程。

触发条件：
- `high` / `release` 任务中出现重复失败、验证失败、工具循环或 blocking 环境问题。
- 部署、数据库、权限、认证、浏览器、SSH、Docker、Maven、远端命令或外部系统命令连续失败。
- 同一命令、同一工具、同一参数、同一错误签名重复出现 2 次以上。

记录要求：
- `progress.md` 的 `Execution Loop Health` 必须记录 `exit_reason`、`failed_command_or_tool`、`failure_signature`、`retry_count`、`changed_strategy` 和 `blocker`。
- `failure_signature` 使用不可逆摘要即可，例如 `command_hash`、`args_hash` 或 `error_hash`；不要把 secrets 或完整命令长日志写入三文件。
- `retry_count >= 2` 时，下一步必须 `changed_strategy=yes`，或写明具体 blocker；不得继续同路径盲试。
- 机器级结构检查入口：`.agents/scripts/validate-execution-loop-health.py --root <project> --task-plan task_plan.md --progress progress.md --strict-trigger`。
## Bounded Next-Step Loop
Bounded Next-Step Loop 用来处理用户已经明确同意“按建议继续下一步”的场景。它不是默认 runner、不是 automation、不是第二状态源，也不是 release / deploy / push / DB / external-write 授权。它只允许主 Codex 在当前 active task 内消费一个或少量已经写清楚的下一步。

适用场景：
- 用户明确允许本任务继续执行已提出的后续小步骤，例如“同意你的建议，继续下一步”或“本任务允许 guided-loop，直到触发停止条件”。
- 当前目标、范围、禁止项和验证方式已经写入三文件。
- 后续动作可以由本地代码编辑、测试、文档 / 模板同步、validator / eval 修复或 evidence 收口完成。

不适用场景：
- 需求、输出形态、验收标准或实现方向仍不清；先走 Clarification First。
- 当前是 review-only / audit / 评估 / 复盘，且尚未获得 implementation authorization。
- 会进入 release、deploy、DB write、push、external-write、secrets、生产权限、破坏性命令或外部模型无 standing opt-in。
- 下一步会扩大到超过当前 Scope / Negative Constraints / Minimal file set，或触发 Scope Soft Brake。

`progress.md` 的 `Bounded Next-Step Loop` 只允许这些模式：
- `off` / `not-needed`：默认。
- `single-next-action`：只执行当前一个具体 Next Action，`max_iterations=1`。
- `guided-loop`：允许 1 到 3 个小迭代，每轮必须验证和更新 evidence；超过 3 轮必须停下收口或询问用户。

模板入口：
- Core progress 默认不展开该表；只有用户已授权 `single-next-action` / `guided-loop` 时，才从 `.agents/templates/appendices/progress.bounded-next-step-appendix.md` 复制 snippet 到根 `progress.md`。
- Appendix 只是可复制片段；复制前不是 task state，复制后仍只约束当前 active task 的有界下一步。

执行规则：
- `authority` 必须来自用户或任务级 / 会话级授权，例如 `user-approved-current-task`、`explicit-user`、`task-authorized` 或 `session-authorized`；Codex 不能自我授权。
- `allowed_next_actions` 只能列当前 active task 内的 1 到 3 个有界动作；不得写“继续优化 / follow up / TBD”。
- `verification` 必须说明每轮用哪个测试、validator、smoke、manual QA 或 artifact 证明进展。
- `stop_conditions` 必须包含具体停止信号，例如验证失败、同错误重复、范围扩大、证据不足、需求歧义、进入 release / deploy / DB / push / external-write、触发用户确认点。
- 每轮产生的长输出写入 `.agent-state/runs/<run_id>/`，三文件只记录摘要、路径和结论。
- 如果触发失败循环，转入 Failure Loop Guard / Execution Loop Health；如果暴露 workflow 机制缺陷，转入 Real Task Feedback Loop / Harness Repair Optimization Protocol。

机器级结构检查：
- `.agents/scripts/validate-task-closeout.py` 在 strict closeout 中检查 `Bounded Next-Step Loop`；没有该区块时不增加流程税。
- 运行中只想检查 BNSL 合同时，用 `.agents/scripts/validate-task-closeout.py --root <project> --progress progress.md --bounded-next-step-only --require-active --format json`；该 focused mode 只复用同一个 BNSL 检查函数，不运行完整 closeout bundle。
- 启用 `single-next-action` / `guided-loop` 时，validator 会检查 authority、allowed_next_actions、verification、stop_conditions 和 max_iterations。
- `validator-map.md` 单独列出 Bounded Next-Step Loop contract 入口，便于运行中选择 focused mode；不要新增 runner 或第二套 loop validator。
## Pattern Escalation Gate
Pattern Escalation 是 Failure Loop 的横向补充，用来防止同构模块或同类字段逐点补洞。

触发条件：
- 同一缺陷家族出现第 2 个，例如相同字段缺失、相同时间过滤、相同展示元信息、相同权限口径或相同 API 映射问题。
- 任务本身是验收清单、功能矩阵、批量页面审查、同构模块修复或跨多个相似实体的缺陷收口。
- 同一浏览器、接口、SQL 或表单问题已经做过两个局部修补，但结果仍不稳定或暴露相邻模块同类问题。

执行要求：
- 暂停继续逐点修补，做一次限时 sibling audit；目标是识别同族影响面，不是展开无限重构。
- 优先用搜索、现有 schema / route / test pattern、同类页面或同类 service 对比判断影响范围。
- 在 `findings.md` 记录 Pattern、已检查的 siblings、结论：`local-fix / pattern-fix / waive / defer`。
- 如果升级为 pattern-fix，先更新 `task_plan.md` 的范围和验证矩阵，再改代码。
- 如果保持 local-fix，写明为什么不扫同族，例如 fast path、单点数据异常、影响面已由搜索排除。
- release 中 full Maven / full regression 暴露既有测试漂移时，不得静默扩大当前 release scope；必须分类为 `blocking / waiver / follow-up`。
- 选择 waiver 时必须记录替代证据；选择 follow-up 时必须说明为什么不纳入当前 release。

非目标：
- 不让 typo、明确单点小 bug 或边界清晰 fast path 默认进入横向审计。
- 不要求固定耗时；“限时”只表示改变排查范围，避免沉没成本。
## Known-Bad Path Guard
已验证的失败路径不能只在本轮起作用。环境、构建、测试、部署、SSH、浏览器或外部命令任务开始前，必须先检查 `.agents/references/project-conventions.md` 和 `.agents/references/common-pitfalls.md` 是否已有相同场景的坏路径和稳定路径。

规则：
- 如果匹配到已知坏路径，默认从记录的稳定路径开始。
- 如果本轮必须重试坏路径，先写明 Intent Declaration：例如验证环境已修复、排除新变量、用户明确要求，或本轮目标就是修环境。
- release / deploy / 生产交付语境命中已知坏路径且已有稳定替代方案时，默认 hard block；除非用户明确要求验证或修复该坏路径，或稳定替代方案失效。
- 如果坏路径再次失败，不继续累计盲试；把 evidence 写入 `findings.md` 的 `Errors / Failed Attempts`。
- 收口时通过 `Knowledge Promotion` 明确 `promote / defer / none`，避免稳定经验只留在三文件或归档里。
## Environment Debt Gate
环境债务是已知坏环境暂未统一修复，但已有稳定替代方案可支撑生产开发或发布交付的状态。

规则：
- 已知坏环境 + 稳定替代方案存在：当前交付必须默认走稳定替代方案；不要在生产开发 / 发布交付阶段顺手尝试修环境或默认重试坏路径。
- 已知坏环境 + 没有稳定替代方案：环境问题升级为当前 blocker，可以进入排障 / 修复环境流程。
- 未知失败：先诊断到可命名的失败模式，再决定提升为 Known-Bad Path、记录环境债务、修复根因或作为当前 blocker。
- 只有用户明确要求修环境、本轮目标就是环境修复、需要验证坏路径已修复，或稳定替代方案失效时，才重新尝试坏路径；尝试前写明 Intent Declaration、边界和回退点。

记录字段：
- Bad environment / path：具体坏环境、命令入口或路径。
- Stable workaround：当前已验证稳定替代方案。
- Production policy：生产开发 / 发布交付阶段默认怎么走。
- Repair trigger：何时才允许修复或重新验证坏环境。
- Owner / refresh when：谁后续处理，什么环境变化时复查。
- Status：open / deferred / fixing / verified / closed。
## Dirty Worktree Classifier
push 前的脏工作区判断优先用结构化分类，避免只看 `git status` 长列表。

- 推荐入口：`.agents/scripts/classify-worktree-dirty.py --format json`。
- 准备 commit / push 时优先补 staged 视角：`.agents/scripts/classify-worktree-dirty.py --staged-only --format json`。
- 分类至少区分：`sensitive`、`generated`、`workflow-state`、`source-or-doc`、`large`。
- `high` / `release` 任务要把摘要写入 `progress.md` 的 `Changed Files Manifest` 或 Push Gate Evidence。
- 出现 `.env`、私钥、token、数据库文件、缓存、部署包、日志、大文件或无关生成物时，默认不 push；除非已从 staged diff 排除并记录原因。
- staged/tracked diff 中出现 `.env*`、Redis / DB / Weaviate / Milvus / Elasticsearch / SQLite runtime data、dump、HAR、trace 或运行时大文件时，默认 S0 Push Blocker；只有明确是 `.env.example`、fixture、schema/migration 且有 waiver、回退点和核对证据时才可继续。
- 脚本只是辅助证据；最终仍以 staged diff、用户授权和项目规则为准。
## Push / Commit / Delivery Cleanup
Push Gate 的顶层授权和阻断原则在 `AGENTS.md`；本节只承接执行细节，不能放宽 overlay、sensitive、runtime data 或 post-submit closeout 边界。

提交 / 推送前：
- 先运行或等效执行 `.agents/scripts/validate-workflow-overlay-boundary.py --staged-only --require-local-exclude`；workflow overlay staged、staged deletion 或本地 overlay 被误删时默认阻断。
- 运行或等效执行 `.agents/scripts/classify-worktree-dirty.py --format json`；准备提交时优先补 `.agents/scripts/classify-worktree-dirty.py --staged-only --format json` 检查 staged diff。
- 大脏工作区默认先用 `.agents/scripts/classify-worktree-dirty.py --summary` 或 JSON `context_summary` 作为低噪声视图；完整 `git status --short` 只作为 artifact 或排障输入，不直接塞进上下文。
- 一个 commit 默认只对应一个任务目标；业务代码、workflow overlay、生成物 / 证据 / 文档应分开提交，除非它们是同一验收项的不可分割证据，并在提交前说明原因。
- `standard` 记录轻量 Push review；`high` / `release` 有三文件写授权时把 dirty summary、blocking verification、waiver 和 Red-team 结论写入 `progress.md`，只读审查无写授权时写入最终回复或指定 report artifact。
- `Risk Tier=release` 或 `Impact Scope=external-system` 必须执行本地 S0/S1 Release Red-team；不强制外部模型 reviewer，内部 Codex 只读 reviewer 仍按 Policy-Auto assessment / preferred 规则处理。
- `release` 任务如 `secret-scan`、`dependency-scan` 或匹配的 `block` 工具 disabled / missing / skipped，必须写入 `Verification Waivers` 或 Tooling gaps，不能只写“非阻断”。
- 检查敏感文件、密钥、日志、截图、HAR、trace、大文件、无关生成物和 runtime data 是否混入。staged/tracked diff 中出现 `.env*`、私钥/token、Redis / DB / Weaviate / Milvus / Elasticsearch / SQLite runtime data、dump、HAR、trace 或运行时大文件时，默认 S0 push blocker；只有明确是 `.env.example`、fixture、schema/migration，或用户接受 waiver 且有回退/核对证据时才能继续。
- 存在 blocking 验证失败、未解释敏感风险、runtime data 风险或无关文件混入时，不得 push，除非用户明确接受风险。

commit / push 成功后：
- 更新三文件 `Lifecycle state` 为 `submitted`，或归档/清根三文件后写 `archived / cleared`。
- 更新 `Workflow Trace.task_closeout` 和 `post_commit_closeout`；不得保留“等待提交 / commit-push if user asks / 下一步提交推送”等 pre-commit wording。
- 运行或等效执行 `.agents/scripts/validate-post-commit-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-clean-index --format json`；如果声称已 push，再加 `--require-upstream-synced`。
- 复杂任务正式关闭或切换 active task 前，归档到 `.agents/tasks/<task-id>/`，或写入 `.agent-state/tasks/archive-ready/<task-id>/` / 明确 `archive-deferred` 原因。
## Release Red-team Review
`release` 或 `external-system` 任务不能只按普通 local checklist 收口。

- 必须执行本地 S0/S1 Release Red-team；这不替代 Policy-Auto reviewer assessment。
- 内部 Codex 只读 reviewer 若 assessment=`preferred`、`Authorization scope=policy-auto` 且 Capability Fact Rule 全部满足，必须启动；pre-start 未启动只能记录 `tool-unavailable / runtime-policy-blocked / explicit-delegation-required / packet-invalid / brief-invalid / validator-failed / explicit-denied` 和 fallback；已启动后未完成记录 `review-incomplete / reviewer-timeout / budget-exceeded` 和 fallback。
- 外部模型 reviewer（Gemini / Claude / 第三方 CLI/API）不强制，且必须有 `external-standing-opt-in`、任务授权或会话授权；写入型 agent、deploy / DB write / push / external-write、secrets 访问仍需用户明确授权。
- S0/S1 检查至少覆盖：权限 / 认证反向验证、生产配置误改、数据库 / 缓存 / 队列回退点、tracked `.env` / runtime data、Release Artifact Source Gate、blocking verification、rollback point。
- 发现 S0 必须阻断交付；S1 原则上阻断，除非有明确 waiver、owner 和后续动作。
## Task Closeout Gate
`high` / `release` / `Impact Scope=external-system` 收口时使用 fail-closed 总闸，防止 agent 选择性漏跑证据、reviewer 或 manifest 检查。

- 入口：`.agents/scripts/validate-task-closeout.py --root <project> --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json`。
- 它只编排现有 deterministic validators，不创建 runner、不启动 reviewer、不写三文件、不新增第二状态源。
- 默认检查 active task id 一致性、traceability、Workflow Trace consistency、Execution Loop Health、Final Evidence Ledger / waiver、typed evidence refs、Source Roots / Repos Touched、reviewer assessment、review authorization、Knowledge Promotion、Next Action quality 和 docs fact drift。
- 最终回复前必须有 G21 closeout decision。普通 standard 可用 `task_closeout=focused` 和 focused evidence 摘要；`high` / `release` / `external-system` 或显式 closeout gate 使用 fail-closed bundle。
- `progress.md#Current Status` 应记录 `Lifecycle state`：`planned / in_progress / verifying / ready_to_submit / submitted / archived / blocked / deferred / cancelled`。`task_closeout=strict-pass` 后不能继续把根三文件标成 `active / in_progress`；commit / push 后应转为 `submitted`，正式归档后转为 `archived` 或清回下一 active task。
- 如果证据字段引用了 `.agent-state/runs/<run_id>/...`，必须用 `validate-run-manifest.py --strict-current` 检查对应 run manifest；证据字段包括 `Verification Matrix.evidence`、`Workflow Trace.evidence`、`Validation.evidence/artifact`、`Run Evidence.run_id/manifest/artifact/notes`、`Final Evidence Ledger.supplemental_evidence/artifact` 和 `Role Review Summary.packet`。`required_checks`、`unresolved_risk`、需求说明、负向样例或测试描述中的示例路径不应被当成真实 run evidence。
- 如果 `Active Task Snapshot` / `Traceability` / `Current Status` / `Delivery Metadata` 等状态字段声明了当前具体 `Run ID`，或 `progress.md#Run Evidence` 填写了具体 `run_id`，对应顶层 `.agent-state/runs/<run_id>/manifest.json` 必须存在；`optional / 待填写`、表头、`Trace ID` 或子目录 manifest 不能替代 active run 顶层 manifest。
- `commit-ref`、`push-ref`、`source-file:<root_id>:<path>`、`artifact:`、`release-source:` 是证据引用，不是 run id；不得写入 `Run Evidence.run_id` 来绕过 run manifest。命令型 `PASS` 仍必须引用 `.agent-state/runs/<run_id>/manifest.json` 或 run-local durable artifact。
- 如果项目根不是 git worktree、任务跨多个 source root、release/external-system 涉及子仓 / 产物源，或实际使用 Structural Index / CodeGraph，strict closeout 必须填写 `progress.md#Source Roots / Repos Touched`；final closeout 不允许 source root 仍是 dirty / unknown / blocked。
- 如果任务已经产生 git commit / push 结论，`task_plan.md`、`progress.md`、`findings.md` 不能继续保留“尚未提交 / 等待提交 / commit/push if user asks / 下一步 commit/push”等 pre-commit wording；用 `validate-post-commit-closeout.py` 检查。普通 pre-commit closeout 不默认运行 post-commit wording check；提交 / 推送完成、`Lifecycle state=submitted/archived`、`push_gate=done` 或 `post_commit_closeout` checked / required 时才纳入 post-submit 检查。
- `Workflow Trace` 如果记录 `post_commit_closeout=blocked`，最终 closeout 必须 fail；`not-needed` 只能表示没有 commit/push claim，不得伪装成 post-commit pass。
- 如果本轮实现了 docs / tests / README 中原先写成 future work、not implemented、planned、TODO、missing 或 disabled 的能力，必须在 `progress.md#Docs Fact Drift Check` 记录明确短语、项目根内扫描路径和处置；用 `validate-doc-fact-drift.py` 检查。扫描路径不得使用 `..` 跳出项目根，不得使用 `.` / `**/*.md` 这类 repo-wide glob，也不得指向 `.agent-state`、`.agents/tasks`、Graphify / CodeGraph 输出，或 `node_modules`、`dist`、`build`、`coverage`、`.next`、`target`、缓存、日志等生成/运行/归档目录；`accepted-stale` / `deferred` 必须有证据或理由。
- 如果 `release` / `external-system` 同时存在 jar / container / deploy package / release bundle / zipped dist artifact 等发布产物信号，必须把 Release Artifact Source Gate 纳入 closeout；普通 evidence artifact 或 docs drift 里的 `dist` / `build` / `coverage` 目录示例不算发布产物。
- Completed task archive hygiene 只在显式 `--archive` 或 `--require-archive` 时检查；旧 archive 用 legacy warn，不让历史包袱阻断当前 active task。新 archive summary 的 `Summary / Evidence Index / Boundaries` 不能只写占位符；`evidence_manifests` 只能列 `.agent-state/runs/<run_id>/manifest.json`，业务报告 JSON、子目录 manifest 或裸 run 目录只能作为 Evidence Index/artifact 说明。
- `fast path / low` 不默认使用 closeout bundle；focused verification 足够时不加载 full gate。
