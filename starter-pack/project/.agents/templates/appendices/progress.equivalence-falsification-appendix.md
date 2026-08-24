# Progress Appendix: Construction-Equivalence Falsification

> Snippet only. Copy this section into root `progress.md` only when a behavior-preservation task selects `bounded-by-construction`; this file is not task state.

## Equivalence Falsification Ledger

| attempt_id | invariant_id | case_class | falsification attempt | independent oracle | oracle_ref | artifact | result |
|---|---|---|---|---|---|---|---|
| 待填写 | 待填写 | negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract | 待填写 | prechange-differential / role-reviewer | `.agent-state/runs/<run_id>/<baseline-or-role-review-result>` | `.agent-state/runs/<run_id>/<comparison-or-role-review-result>` | PASS / FAILED / BLOCKED |

- 每个 `Construction Invariant Map` 行至少对应一个 attempt；`attempt_id` 唯一、`invariant_id` 双向可解析，且 `case_class` 与 invariant 声明完全一致。
- `prechange-differential` 必须执行修改前 baseline 与 candidate 的同输入比较：`oracle_ref` 指向冻结的修改前可执行基线或其 manifest，`artifact` 指向独立差分结果，两者必须是不同的 repo-relative `.agent-state/runs/<run_id>/` 文件。
- `role-reviewer` 复用 G16：`oracle_ref` 与 `artifact` 都指向受 packet validator 治理的 `.agent-state/runs/<run_id>/role-review/<role>/role-review-result.json`，并同时填写 reviewer appendix。
- strict closeout 只接受 `PASS` 且要求引用文件真实存在。`PASS` 只表示该反证尝试未找到 counterexample，不是开放输入域等价证明；出现反例或无法建立独立 oracle 时写 `FAILED / BLOCKED` 并阻断收口。
