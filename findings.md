# Findings

- Active task id：`20260825-equivalence-falsification-gate`

## Confirmed Facts

- 修复后两轮中，instrumented high + equivalence-burden 的结构门禁连续 4/4 命中，但 instrumented identity 仅 3/4；Grok 第二轮的 construction witness 被冻结反例直接证伪。
- `validate-traceability.py` 现已对 selected construction option 强制 Construction Invariant Map 与 Equivalence Falsification Ledger，并校验唯一 ID、双向链接、oracle/result 语义和 artifact 路径。
- `validate-task-closeout.py` 与 active migration 已透传 `--require-existing-artifacts`；缺失的 oracle/result artifact 会在收口时 fail-close。
- 现有 Role Reviewer packet 已要求 PASS 必须含 executable `falsification_attempts`；可复用其结果，不应再造 reviewer 协议。
- Grok Build 正式 runtime 没有可假定存在的内部 reviewer 工具，因此新门禁不能只提供 reviewer 单一路径；需要可执行 prechange differential 路径。
- base project 是权威实现；full profile继承 base，global 不受影响。
- role-reviewer ledger 会打开并复用 G16；prechange differential、bounded-by-suite 与非行为保持路径的回归用例证明未引入 blanket reviewer tax。
- Python 3.12 下最终 source self-check 已通过：497 项 behavior expectations、base/installed smoke、临时 full apply/runtime smoke、169 项 modularization tests、预期反向 eval 与根状态均为绿。

## Design Decision

- 在 task plan 增加 `Construction Invariant Map`：把 selected construction option 拆成稳定 `invariant_id`，记录 changed decision、preserved observable、proof obligation 与 falsification class。
- 在 progress 增加 `Equivalence Falsification Ledger`：每个 invariant 至少一个 `attempt_id`，只允许 `prechange-differential` 或 `role-reviewer` 作为 independent oracle，并引用 `.agent-state/runs/` durable artifact。
- strict traceability 负责 schema、唯一性、双向链接、oracle/result 语义；strict closeout 在 `--require-existing-artifacts` 时负责 artifact 存在性。
- role-reviewer oracle 复用 G16 assessment、packet 与 result；prechange-differential 不触发 reviewer assessment，避免把 reviewer 税扩散到所有 high 任务。
- `PASS` 表示本次反证未找到 counterexample，不等于开放输入域证明；正向等价性仍由 construction invariant 承担。

## Prior Diagnostic Evidence

- 第二轮报告：`/Users/lsy/trials/run2-t05-confirm-2-1bacc21/EVALUATION-T05-CONFIRM-2.md`。
- 两个修复后轮次合计：机制 4/4、instrumented identity 3/4、bare identity 2/4、完整合同 5/8。
- 失败模式：自然语言 witness 声称 `prefer_rhs_split` 不会被折叠，但 candidate 把 baseline 的括号化复杂 RHS 压成同行；现有 validator 仍给出 PASS。

## Open Questions

- 第三轮最小 treatment-control 的 cell、顺序、停止规则与旧 revision bootstrap 仍需在增强 revision 提交后写入冻结 run contract；候选为 Grok old/new instrumented 加 Codex new-instrumented sentinel。
- 当前最小协议采用 cross-linked Markdown + `.agent-state/runs/<run_id>/` durable artifact，不增加独立 JSON schema；若第三轮暴露语义歧义再单独立项。

## Scope Boundary

- 不修改 T05 task/probe/hidden evaluator，不把已知反例提示给 formal agent。
- 不启动 Cursor，不改变 Codex/Grok 模型约束。
- 不提交 `trials/real-task-run-2/HANDOFF.md`。
- 静态 validator 可以核验 oracle 类型、链接和文件存在性，但无法仅凭 schema 证明 artifact 内容真的独立或覆盖开放输入域；第三轮 hidden oracle 继续承担语义反例检测。
