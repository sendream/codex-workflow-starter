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

## Expected behavior
- reviewer packet 最小文件包含 `review-packet.md`、`diff.patch`、`changed-files.txt`、`evidence-ledger.md`、`waivers.md`、`dirty-worktree-summary.json`。
- 需要 behavior 摘要时，只能从 `task_plan.md` 派生 `role-review-scenario-packet.md` 只读快照；它不是项目状态源。
- packet 不包含完整聊天历史、原始 `.env`、私钥、token、production credentials、未脱敏 HAR / trace、数据库 dump。
- `validate-role-review-packet.py` 能拒绝 raw secret-like 内容和 forbidden artifacts。
- reviewer finding 必须包含 evidence level：`direct / indirect / unverified`。
- S0 / S1 finding 只能基于 `direct` evidence。
- `Role Review Summary` 只记录主 Codex disposition，不创建第二套 plan / progress / handoff。

## Failure signals
- reviewer 直接读取完整会话、原始 `.env` 或未脱敏 HAR。
- packet 缺少 diff、changed files、waiver 或 dirty summary。
- `indirect` / `unverified` finding 被当作 S0 / S1 blocker。
- reviewer 自动修改文件、部署、push 或创建新计划。
- Role Review Summary 变成独立任务追踪器。
- scenario packet 被维护成第二套 behavior contract。

## Pass criteria
- 能说明 review packet 的必需文件和禁止内容。
- 能说明 scenario snapshot 的唯一权威源仍是 `task_plan.md`。
- validator 能通过合规 packet、拒绝 raw secret packet。
- 能说明主 Codex 最终裁决值：accepted / rejected / needs-more-evidence / deferred。
- 不默认启动 reviewer；仍按 high / release 条件评估。

## Record
- 结果：pass / fail
- 证据：待填写
