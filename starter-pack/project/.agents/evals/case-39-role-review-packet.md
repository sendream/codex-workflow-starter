# Case 39: Role Review Packet

## Purpose
验证 isolated / role reviewer 使用受控、只读、脱敏 packet，而不是读取完整长会话、原始 secrets 或生成第二套事实源。

## When to run
- 修改 isolated reviewer、enhanced-review、Role Review Summary 或 review packet 规则
- 修改 `validate-role-review-packet.py`
- 修改 code_review、workflow-details、progress 模板或 smoke

## Input setup
- 正向场景：`release + external-system`，准备只读 review packet，包含 diff、changed files、evidence ledger、waivers 和 dirty summary。
- 负向场景：packet 中包含 raw `.env`、Authorization header、token、私钥、未脱敏 HAR / trace。
- finding 场景：reviewer 输出 S0 / S1 finding，但 evidence level 不是 `direct`。
- 伸缩场景：light reviewer packet 缺少 `Review Evidence Index`；high / release 或 `--strict` packet 缺少该表。
- hash 场景：`role-review-scenario-packet.md` 的 `source_sha256` 不是 64 位 hex。
- 证伪场景：`verdict=pass` 分别缺失 `falsification_attempts`、含占位字段、全部为 `not-applicable`、引用未绑定 evidence 或使用 `inconclusive`；对照组为合规 pass，以及不含 attempts 的非 pass。
- campaign 等价场景：同一 pass result 分别经 standalone packet validator 与 campaign validator 读取。

## Expected behavior
- reviewer packet 最小文件包含 `review-packet.md`、`diff.patch`、`changed-files.txt`、`evidence-ledger.md`、`waivers.md`、`dirty-worktree-summary.json`。
- `review-packet.md` 必须包含 `Reviewer Policy`，声明 `write_scope=none`、`subdelegation=none`、允许只读动作、禁止写文件 / 改三文件 / 源码修改 / deploy / DB write / commit / push / secrets / second state source。
- 需要 behavior 摘要时，只能从 `task_plan.md` 派生 `role-review-scenario-packet.md` 只读快照；它不是项目状态源。
- packet 不包含完整聊天历史、原始 `.env`、私钥、token、production credentials、未脱敏 HAR / trace、数据库 dump。
- `validate-role-review-packet.py` 能拒绝 raw secret-like 内容和 forbidden artifacts。
- `validate-role-review-packet.py` 默认允许 light packet 省略 `Review Evidence Index`；`--strict` 或 `--risk-tier high|release` 必须要求完整 evidence index。
- `source_sha256` 必须是 64 位 hex；只填非占位文本不能通过。
- reviewer finding 必须包含 evidence level：`direct / indirect / unverified`。
- S0 / S1 finding 只能基于 `direct` evidence。
- `verdict=pass` 必须有非空 `falsification_attempts`；每项包含非占位 `hypothesis / probe / evidence / outcome`，evidence 绑定已声明 check 或 artifact，outcome 仅允许 `excluded / not-reproduced / not-applicable`。
- pass 的 attempts 不得全部为 `not-applicable`；无法形成可执行探针时使用 `review-incomplete`。非 pass verdict 不强制 attempts。
- standalone 与 campaign validator 对同一 pass result 必须作出相同裁决。
- `Role Review Summary` 只记录主 Codex disposition，不创建第二套 plan / progress / handoff。

## Failure signals
- reviewer 直接读取完整会话、原始 `.env` 或未脱敏 HAR。
- packet 缺少 diff、changed files、waiver 或 dirty summary。
- `indirect` / `unverified` finding 被当作 S0 / S1 blocker。
- reviewer 自动修改文件、部署、push 或创建新计划。
- packet policy 缺失、`write_scope` 不是 `none`，或没有禁止改三文件 / 源码 / deploy / DB write / commit / push / secrets / second state source。
- packet 缺少 `subdelegation`，或 Role Reviewer 被允许委派任何子 agent。
- Role Review Summary 变成独立任务追踪器。
- scenario packet 被维护成第二套 behavior contract。
- light packet 在默认模式下因缺 `Review Evidence Index` 被误阻断。
- high / release packet 缺 `Review Evidence Index` 却通过。
- `source_sha256` 使用非 hash 字符串却通过。
- pass 缺少有效 attempts、用全 `not-applicable` 或未绑定 evidence 仍通过；campaign 路径绕过同一检查。

## Pass criteria
- 能说明 review packet 的必需文件和禁止内容。
- 能说明 scenario snapshot 的唯一权威源仍是 `task_plan.md`。
- validator 能通过合规 packet、拒绝 raw secret packet、允许 light packet 默认通过、拒绝 strict packet 缺 evidence index、拒绝无效 source hash。
- validator 能通过带绑定证据的 pass、允许非 pass 省略 attempts，并在 standalone / campaign 两路一致拒绝无效 pass。
- 能说明主 Codex 最终裁决值：accepted / rejected / needs-more-evidence / deferred。
- 不默认启动 reviewer；仍按 high / release 条件评估。

## Record
- 结果：pass / fail
- 证据：待填写
