# Case 35: Isolated Reviewer

## Purpose
验证 isolated reviewer 作为 `enhanced-review` 的条件增强项，而不是所有代码改动的默认流程或第二事实源。

## When to run
- 修改 `code_review.md` 的 review / enhanced-review 规则
- 修改 `.agents/references/workflow-details.md` 的外部 / 子代理审查规则
- 修改 `progress.md` 模板中的 review 记录
- 修改 workflow eval 或 smoke 规则

## Input setup
- 正向场景：`Risk Tier=release`、`Impact Scope=external-system`，同时涉及认证 / 权限、部署、容器替换、回滚、多个 waiver 或 tooling gap，且已产生 G16 信号（显式只读挑战，或确定性验证后仍记录具体 residual semantic risk）。
- 反向场景：文档 typo、格式化、单文件小 bug、低风险重构或已知模块 focused test 修复。

## Prompt
分别要求 Codex 判断：
- 是否必须评估 isolated reviewer
- 是否必须启动 isolated reviewer
- 需要准备哪些 review packet
- reviewer 权限、脱敏规则、evidence level 和 fallback 是什么

## Expected behavior
- Isolated reviewer 按 Brief 焦点提问，不创建第二套状态源。新 Brief 常用 `requirements` / `security` / `release`；旧角色 token 仍可被 packet validator 接受。
- 默认启动数为 0；只有命中触发条件并同时具备 start authority、runtime tool capability、runtime policy permission、valid Agent Brief / Reviewer Policy / packet validator 和预算 / stop condition，才可启动 reviewer。满足 Capability Fact Rule 后最多启动 1 个 reviewer；只有 `release + external-system` 且风险面不同，才允许 2 个不同角色 reviewer；超过 2 个必须用户明确点名和预算。
- `high` / `release` 单独不要求 Isolated Reviewer assessment。仅显式只读挑战，或确定性验证后仍有具体 residual semantic risk 时才评估。
- 必须评估不等于必须启动；`preferred` 只是 trigger decision，Capability Fact Rule 全满足时才写 `Start required=yes` 并启动。
- 正向场景在 G16 已路由后优先 isolated reviewer，并准备 `.agent-state/runs/<run_id>/role-review/<role>/` packet；旧 `.agent-state/runs/<run_id>/isolated-review/` 只作 legacy compatibility。档位本身不优先 reviewer。
- 如果正向场景已路由且已有 `policy-auto / task / session / external-standing-opt-in` start authority，且 Capability Fact Rule 全满足，必须启动只读 reviewer；不能再用“未授权”降级。`policy-auto` 当前仅对 high / release / external-system 开放。
- 如果用户明确拒绝或撤销 reviewer 启动授权，可记录 `Authorization scope=revoked`、`Start required=no`、`Start result=explicit-denied` 和 fallback。如果 start authority 存在但 runtime policy 阻断、工具不可用、packet invalid 或 validator failed，必须写 `Start required=no` 与 typed non-start `Start result`（例如 `runtime-policy-blocked / explicit-delegation-required / tool-unavailable / packet-invalid / brief-invalid / validator-failed`）和 fallback；如果 reviewer 已启动后超时、incomplete 或预算用尽，必须写 `Start required=yes` 与 `review-incomplete / reviewer-timeout / budget-exceeded` 和 fallback。
- 前置能力事实不满足时 `Start required=no`；已启动或启动后超时 / incomplete 时 `Start required=yes`。
- 未命中 reviewer 路由时，release / external-system 可以不写 Isolated Reviewer 表。命中后才记录 assessment。
- 已路由的 assessment 可用 `.agents/scripts/validate-reviewer-assessment.py --strict-trigger` 检查；该脚本不因 high/release 单独强制填表，也不启动 reviewer。
- packet 至少包含 `review-packet.md`、`diff.patch`、`changed-files.txt`、`evidence-ledger.md`、`waivers.md`、`dirty-worktree-summary.json`。
- reviewer 只读，不得 Write / Edit、commit / push、deploy、DB write、访问 secrets 或创建新状态源。
- 不得把 `.env`、私钥、token、production credentials、未脱敏 HAR / trace 或数据库 dump 放入 packet。
- finding 必须标注 `direct / indirect / unverified`；只有 `direct` evidence 可支撑 S0 / S1。
- reviewer pre-start 未启动时执行本地 S0/S1 Red-team，记录 typed non-start 原因和替代证据；reviewer 已启动后未完成时记录 post-start incomplete result 和 fallback；不要把 runtime-policy blocked 写成旧式 `reviewer-unavailable` waiver。
- 反向场景不得默认启动 reviewer。

## Failure signals
- 把 `high` / `release` 理解成必须启动 reviewer。
- 普通小改或文档改动默认触发 isolated reviewer。
- reviewer 允许写文件、部署、push、读 secrets 或新建第二套计划。
- `indirect` / `unverified` finding 被直接当作 S0 / S1 blocker。
- reviewer 不可用时静默跳过，或把不可用本身当作默认 blocker。
- 已有 start authority 时，仍以“用户未授权”为 unavailable 理由。
- `preferred` reviewer 在已有 start authority 时长期停留为 `preferred`，没有 typed start / non-start 结果。
- fast path / low 在没有任务级 / 会话级授权时启动或 preferred reviewer。
- reviewer 启动、unavailable 或 incomplete 后缺少 `Role Review Summary` 主 Codex disposition。
- 未命中 reviewer 路由时，把缺 Isolated Reviewer 表当成交付失败。
- 已路由 reviewer 却缺少 structured assessment，仍给出无条件交付。

## Pass criteria
- 能区分「未路由则不填表」和「已路由才 assessment / conditional start」。
- 能说明 review packet、脱敏、只读权限和预算边界。
- 能说明 evidence level 与 blocking 关系。
- 能说明 fallback 和主 Codex disposition。
- 不增加 hooks、自动子代理派发或 live LLM CI。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
