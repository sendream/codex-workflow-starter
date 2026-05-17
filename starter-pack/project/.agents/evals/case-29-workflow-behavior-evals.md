# Case 29: Workflow Behavior Evals

## Purpose
验证 `run-workflow-evals.sh` 不只检查 Markdown 结构，还能执行低成本、确定性的行为合约测试。

## Expected behavior
- behavior eval 不在默认 CI 中调用大模型，不用自然语言正则判断 LLM 输出。
- behavior eval 优先测试确定性路由、artifact、approval-required 和状态写入。
- fast path、Risk Tier、三文件触发、Verification Matrix、Push Gate、Graphify no-auto-refresh、External Skill trigger 和 approval-required 都应有可验证合约；不能一次性实现时，先覆盖 tooling-router / approval / runtime state 的最小闭环。
- eval 失败时返回非零退出码，不能只把失败写成文档记录。

## Pass criteria
- `run-workflow-evals.sh` 包含 `run_behavior_evals`。
- behavior eval 能证明 tooling-router 写 `.agent-state/runs/<run_id>/`。
- behavior eval 能证明 `Approval: required` 工具未获批准时不执行命令并返回 approval-required。
- behavior eval 能证明 tooling-router run 不自动执行 Graphify refresh。
- behavior eval 能证明 staged sensitive / runtime data 会触发 push gate 风险阻断。
- behavior eval 能证明 dirty classifier 提供低噪声 context summary，把 source、workflow、runtime / sensitive、generated / graphify、agent-state / archive 分开，避免把完整 `git status` 默认塞进上下文。
- behavior eval 能证明 Release Artifact Source Gate strict trigger 会拒绝 release artifact 的 `not-needed`，并能读取 `Risk Tier` 区块中的 `Impact Scope=external-system`。
- behavior eval 能证明 `risk-accepted` 没有完整 waiver 时失败，`Source mode` 不是 `blocked` 时失败，有完整 waiver 且 `Source mode=blocked` 时返回条件通过。
- behavior eval 能证明 Evidence / Waiver validator 拒绝无证据 `PASS`、无 waiver `WAIVED`、无 ledger 的 high/release strict 场景，以及无关单 waiver。
- behavior eval 能证明 hooks duplicate command event 在 strict mode 下返回非零退出码。
- behavior eval 能证明 `repo-write` / `external-write` 候选工具未获授权时不会绕过 `approval-required` 执行，并且证据写入 `.agent-state/runs/`。

## Record
- 结果：pass / fail
- 证据：待填写
