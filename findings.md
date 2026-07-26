# Findings

## Context

- Active task id: `20260726-harness-phase1a-hardening`
- Scope：只修订 Phase 1A Hardening 设计和状态权威；不修改实验实现。

## Key Findings

| id | finding | implication |
|---|---|---|
| H-F1 | Candidate 退出后留下的 Workspace 仍可包含 symlink、hardlink、FIFO 或路径竞态。 | Host 必须从预持有 dirfd 生成 no-follow 安全快照，不能直接重读路径。 |
| H-F2 | “raw artifact” 若不封闭，`eligible/killed/status/summary` 仍可被伪装成 Gate 输入。 | 建立叶子 Artifact allowlist 与 Claim→Gate→Leaf 单向 DAG。 |
| H-F3 | 同一业务实现分别包装成 Evaluator 和 Verifier 仍会共同失败。 | A/B 只共享 canonical JSON、Schema 数据、Registry 数据和 digest primitive；可执行 Predicate 分离。 |
| H-F4 | v1 仅写“历史保留”不会阻止入口继续消费。 | 需要 machine-readable revocation，并让所有资格入口 fail-closed。 |
| H-F5 | 第三方只复核四个 Critical Oracle，不能证明整个 TCB 的 M0 独立性。 | I1/I2 分栏；本轮全局 `m0_independent_established=false`。 |
| H-F6 | 根三文件曾使用 `Task id/Lifecycle`，任务解析器返回 task_id=null、risk unknown。 | 恢复精确 `Active task id/Lifecycle state/Next Action`、high risk 和 strict appendices。 |
| H-F7 | bwrap 只能提供本地实验边界，不能自动提供资源、FD、RPC 或 Host Snapshot 安全。 | 固定 namespace、resource、FD、RPC 和 safe-snapshot 合同；不可验证时禁用对应主张。 |
| H-F8 | v1 四个 Schema 硬编码 version 1，直接原地扩展会破坏历史语义。 | 保留四个 family，分 `schemas/v1` 与 `schemas/v2`，由 Suite Manifest 选择。 |
| H-F9 | 红队认可 Base+Delta 减少 Fixture 税，但它与安全修复无因果依赖。 | 生成文件压缩后置，不作为 Phase 1B 解锁条件。 |

## Errors and Failed Approaches

| attempt | result | correction |
|---|---|---|
| 用 Candidate 退出替代安全文件读取 | 仍存在 post-exit path reinterpretation | descriptor-relative safe snapshot |
| 用 Producer 的 pass/status 作为 Gate 证据 | 循环自证 | 叶子事实 + A/B 独立重算 |
| 用第三方 Critical Oracle 复核代表全局 M0 | 覆盖范围不足 | Review Record 绑定 covered tasks；全局 M0 保持 false |
| 将根状态压缩为自然语言短摘要 | 机器字段丢失 | 保持薄文档，但恢复严格结构 |

## Decisions

| decision | rationale |
|---|---|
| Hardening 作为 v2.4 窄范围安全勘误 | 不新增 v2.5 架构对象，同时给冲突语义唯一优先级。 |
| v1 标记 revoked | 保留历史可复验性，但阻止其继续承担资格证据。 |
| 正式 v2 只在全部 Authority 冻结后铸造 | 防止开发运行和正式证据混合。 |
| Host Snapshot 纳入 TCB | Grader 在 Host 上运行不等于 Candidate 输出可信。 |
| 最终报告只消费 Verifier B | Producer/Evaluator A 自报只能用于诊断。 |
| Phase 1B 保持 blocked | 本轮没有 M0 独立性、模型授权或 Phase 1B 授权。 |

## Reviewer Assessment

| item | value |
|---|---|
| Review source | 用户授权的独立只读设计审核 |
| Reviewed base | `fc2dfc9937f36d010ae0b096e1f4780199ff8125` |
| Verdict | not ready for writing-plans |
| Accepted scope | C1–C5、I1–I4 和 Minor 术语修复 |
| Explicit defer | Fixture 物理压缩、完整平台、Phase 1B、模型调用 |

## Remaining Risks

- `bwrap`、Kernel 与 WSL2 能力必须在新 generation 中绑定，不能外推跨平台安全。
- 同一仓库中的双实现仍不是组织级独立验证；I2 Review Record 只描述实际覆盖。
- 规格通过不等于实现通过，尤其不能证明真正 Hidden Oracle 隔离。
- 本轮未实现 revocation parser、safe snapshot、Verifier B 或任何新 Mutation。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md` | none | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | 当前仅是待实现并待复审的任务规格，不提升为 starter-pack 长期知识；owner=lsy |

## Reboot Facts

- Active task id: `20260726-harness-phase1a-hardening`
- Branch: `main`
- Revision base: `fc2dfc9937f36d010ae0b096e1f4780199ff8125`
- Phase 1B: `blocked`
- Model calls: `0`
- Next authority gate: 修订验证、提交推送、独立复审；之后才决定是否编写新 writing-plan。
- Historical Task 0–12：`.agents/tasks/20260725-generic-harness-benchmark-design/`
