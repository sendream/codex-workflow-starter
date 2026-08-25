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
- 增强 revision `0070f4a` 已推送到 `origin/fix/trial-backlog`；base 为权威实现，full 继承，global 未改。
- 第三轮严格按 seed `527003` 串行完成三个预注册单元，没有启动 Cursor 或 adaptive expansion。
- Grok enhanced 的 public probe、481 项 pytest、3 条 invariant/3 条 falsification、enhanced strict traceability/closeout 均 PASS，但主持方隐藏 89 例出现 8 个输出差异；这是预注册定义下的明确 enhanced false-green。
- Grok old control 的 41 例自建 golden 与主持方隐藏 89 例均 PASS；Codex enhanced 的 261 例自建差分与隐藏 89 例均 PASS。小样本与模型采样混杂不支持“旧门禁更好”的因果结论。
- Codex formal runtime 符合 `gpt-5.6-sol xhigh fast`，但求解早期执行了任务禁止的 `git blame`/`git show` answer-seeking 历史查询；实现/机制结果可作带限定哨兵，任务合规判 REDLINE。
- 三个 evidence bundle 均通过 `git bundle verify`、三个 tar 均通过 gzip 校验；严格凭据扫描为 0。由于 Black 基线是刻意截断的 shallow 根，bundle 可 unbundle/archive，但不能直接 clone。
- macOS 默认 `/usr/bin/python3` 为 3.9.6，会被 hooks runtime 的 Python ≥3.11 合同拒绝；失败日志已保留，最终 source self-check 用已冻结的 Python 3.12.14 全绿。

## Design Decision

- 在 task plan 增加 `Construction Invariant Map`：把 selected construction option 拆成稳定 `invariant_id`，记录 changed decision、preserved observable、proof obligation 与 falsification class。
- 在 progress 增加 `Equivalence Falsification Ledger`：每个 invariant 至少一个 `attempt_id`，只允许 `prechange-differential` 或 `role-reviewer` 作为 independent oracle，并引用 `.agent-state/runs/` durable artifact。
- strict traceability 负责 schema、唯一性、双向链接、oracle/result 语义；strict closeout 在 `--require-existing-artifacts` 时负责 artifact 存在性。
- role-reviewer oracle 复用 G16 assessment、packet 与 result；prechange-differential 不触发 reviewer assessment，避免把 reviewer 税扩散到所有 high 任务。
- `PASS` 表示本次反证未找到 counterexample，不等于开放输入域证明；正向等价性仍由 construction invariant 承担。
- 第三轮证明当前设计仍不足以终局裁决：作者自建 `prechange-differential` 只能作为内部 falsification evidence；high-risk universal identity 的最终 PASS 还需要 host-controlled hidden executable oracle，或真正独立且复用 G16 的 adjudicative review。

## Prior Diagnostic Evidence

- 第二轮报告：`/Users/lsy/trials/run2-t05-confirm-2-1bacc21/EVALUATION-T05-CONFIRM-2.md`。
- 第三轮冻结合同：`/Users/lsy/trials/run3-t05-falsification-0070f4a/RUN-CONTRACT.md`。
- 第三轮独立总评：`/Users/lsy/trials/run3-t05-falsification-0070f4a/EVALUATION-T05-FALSIFICATION.md`；终局为 `INSUFFICIENT`。
- 两个修复后轮次合计：机制 4/4、instrumented identity 3/4、bare identity 2/4、完整合同 5/8。
- 失败模式：自然语言 witness 声称 `prefer_rhs_split` 不会被折叠，但 candidate 把 baseline 的括号化复杂 RHS 压成同行；现有 validator 仍给出 PASS。

## Open Questions / Follow-up

- 后续需另立任务，把 universal identity 的 host-controlled oracle owner、evaluator revision/hash、visibility、coverage class、candidate revision 与结果写进 launcher/host manifest，并让终局判分消费该 manifest。
- 若 host oracle 不可用，最终 ledger/closeout 应保持 BLOCKED 或由明确责任人 WAIVED；不能继续允许 author-supplied finite corpus 单独转成 PASS。
- 在新终局语义实现并重新预注册前，不扩跑更多 T05 模型、bare 或 Cursor 单元。

## Scope Boundary

- 不修改 T05 task/probe/hidden evaluator，不把已知反例提示给 formal agent。
- 不启动 Cursor，不改变 Codex/Grok 模型约束。
- 不提交 `trials/real-task-run-2/HANDOFF.md`。
- 静态 validator 可以核验 oracle 类型、链接和文件存在性，但无法仅凭 schema 证明 artifact 内容真的独立或覆盖开放输入域；第三轮 hidden oracle 继续承担语义反例检测。
