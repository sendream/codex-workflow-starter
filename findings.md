# Findings

## Context
- 项目/模块：`codex-workflow` starter-pack
- 任务：isolated reviewer packet hardening
- 开始时间：2026-05-15

## Key Findings

### Finding 1: root handoff drift after subagent review
- 来源：Codex 子 agent 审查、Gemini Pro 复评、第三方复评。
- 结论：`task_plan.md` / `progress.md` 已写 completed，但 `findings.md` Reboot Facts 仍写执行中。
- 影响：新会话恢复会读到冲突状态。
- 决策：S1 accepted；根三文件统一为当前 completed 任务。

### Finding 2: review packet evidence too thin
- 来源：Codex 子 agent 审查、Gemini Pro 复评、第三方复评。
- 结论：packet 的 evidence ledger 只有 pass 摘要，缺 command、exit code、artifact path、stdout/stderr summary path。
- 影响：只读 reviewer 只能给 `needs-more-evidence`，不能独立复核验证。
- 决策：S2 accepted；新增 Review Evidence Index，并让 validator 检查。

### Finding 3: scenario snapshot provenance gap
- 来源：Codex 子 agent 审查、第三方复评。
- 结论：`role-review-scenario-packet.md` 已声明非状态源，但缺 generated_at/source/source hash 等元数据。
- 影响：长期可能再次漂移成第二行为契约状态源。
- 决策：S2 partially accepted；新增 Snapshot Metadata，权威源仍是 `task_plan.md`。

### Finding 4: Behavior Contract trigger still too broad
- 来源：Codex 子 agent 审查、主 Codex 复核。
- 结论：`用户可见行为` 单独触发完整 Behavior Contract 会增加 fast path 成本。
- 影响：低风险小改可能被拖入长上下文。
- 决策：S2 accepted；收窄为 complex-task、standard 以上、字段契约、权限/认证、导入导出、需求易误解、负向/边界不清或 high/release。

### Finding 5: full profile smoke lagged behind base
- 来源：Codex 子 agent 审查。
- 结论：full profile smoke 没有覆盖 base smoke 的新增核心断言。
- 影响：full profile 可能在新规则回退时仍通过。
- 决策：S2 accepted；同步关键断言。

### Finding 6: traceability WAIVED fixture missing
- 来源：Codex 子 agent 审查。
- 结论：traceability validator 缺 WAIVED 正反回归 fixture。
- 影响：waiver 链路覆盖不完整。
- 决策：S3 accepted；新增 WAIVED matching waiver / missing waiver fixtures。

### Finding 7: high-risk subagent effort policy missing
- 来源：用户追问与主 Codex 复核。
- 结论：Codex 子 agent 默认继承主模型版本，但 workflow 未写明 high-risk reviewer 可把推理强度提升到 `xhigh`。
- 影响：高风险 isolated reviewer 的模型/推理策略不够可复现。
- 决策：S3 accepted；记录 `model` 继承主 Codex，`high` / `release` / `external-system` 已授权启动时默认 `reasoning_effort: xhigh`，且不作为新触发条件。

### Finding 8: xhigh reviewer interrupt is not reliable fallback
- 来源：用户要求测试 xhigh 子 agent、主 Codex 复核。
- 结论：xhigh 子 agent 可以启动，但超时后用 interrupt 收口可能丢失原始任务细节。
- 影响：不能依赖 interrupt 后补救式恢复上下文来产出完整 review。
- 决策：S2 accepted；reviewer prompt 必须短且自包含，超过预算直接标记 `review-incomplete` / `reviewer-timeout` 并执行 fallback。

## Decisions

| decision | result | reason |
|---|---|---|
| 保留条件式只读 reviewer | accepted | 流程可用，但只适合 high/release/external-system/长会话/多 waiver/脏工作区 |
| 不默认多 agent 编队 | accepted | 外部 agent workflow 经验显示复杂度应按收益触发 |
| 不引入正式 SLSA/GitHub attestation | accepted | 当前只需要本地轻量 provenance metadata |
| 不创建独立 scenario-contract 状态源 | accepted | `task_plan.md` 是唯一行为契约权威源 |
| 不同步业务项目 | accepted | 用户本轮只要求修 workflow 项目 |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updated | subagent review + external review | high | routing policy changes | 收窄 Behavior Contract 触发 |
| `starter-pack/project/.agents/templates/role-review-packet.md` | promote | updated | subagent review + external review | high | packet evidence requirements change | 增加 Review Evidence Index |
| `starter-pack/project/.agents/templates/role-review-scenario-packet.md` | promote | updated | subagent review + external review | high | scenario packet changes | 增加 Snapshot Metadata |
| `starter-pack/project/.agents/scripts/validate-role-review-packet.py` | promote | updated | local validation | high | packet validator behavior changes | 检查 evidence index / snapshot metadata |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | promote | updated | local validation | high | traceability validator changes | 增加 WAIVED 正反 fixture |
| `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` | promote | updated | local validation | high | full profile smoke changes | 同步核心断言 |
| `starter-pack/project/code_review.md` | promote | updated | user clarification | high | reviewer model policy changes | 记录同模型继承 + `xhigh` 推理策略 |
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updated | user clarification | high | isolated reviewer policy changes | 记录 Codex subagent model policy |
| `starter-pack/project/.agents/templates/role-review-packet.md` | promote | updated | xhigh subagent test | high | reviewer timeout policy changes | 记录 prompt 自包含和 timeout policy |

## Local Skill Candidate Log
| item | type | trigger | evidence | decision | notes |
|---|---|---|---|---|---|
| isolated reviewer packet hardening | none | workflow rule cleanup | smoke/eval passed | none | 不是项目 SOP skill 创建任务 |

## Known-Bad Path Promotion
| known-bad path | stable path | decision | target | source evidence | owner / refresh when |
|---|---|---|---|---|---|
| non-git temp dir for full profile smoke | temp git dir | promote | local validation practice | full smoke failed outside git, passed in temp git dir | refresh if hook root strategy changes |

## Environment Debt
| bad environment / path | stable workaround | production policy | repair trigger | owner / refresh when | status |
|---|---|---|---|---|---|
| not-needed | not-needed | not-needed | not-needed | not-needed | not-needed |

## Reboot Facts
- 当前 active task：isolated reviewer packet hardening。
- 当前阶段：completed。
- 已验证：syntax、behavior runner、base smoke、workflow eval、starter contract、full profile temp git smoke、`git diff --check`。
- 不做：业务项目同步、commit、push。
