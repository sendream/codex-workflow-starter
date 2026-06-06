# Findings

## Active Task
- Active task id: `20260606-policy-auto-reviewer-runtime-policy-hardening`

## Findings
| finding | evidence | decision |
|---|---|---|
| Project-level `policy-auto` was still easy to misread as requiring per-turn user authorization. | Docs and eval text still mentioned explicit user approval or legacy no-auth fallback language. | Treat `policy-auto` as start authority for internal read-only reviewer on high / release / external-system. |
| Runtime tool policy is a different blocker from missing project authorization. | Current Codex runtime may require explicit delegation for subagent tool calls. | Add `runtime-policy-blocked` / `explicit-delegation-required` typed results and fallback requirements. |
| No-authorization fallback was still a positive behavior fixture. | `release-preferred-no-auth` fixture previously accepted no-auth fallback. | Convert to negative behavior eval and add workflow trace no-auth rejection. |
| Reviewer packet write boundary was ambiguous. | Packet allowed reviewer result artifacts while using `write_scope=none`. | Split into `repo_write_scope=none` and packet-scoped `artifact_write_scope`. |
| Smoke test label taught the old model. | Smoke label said explicit approval was required for subagent review. | Change smoke to assert Policy-Auto reviewer start authority instead. |

## Decisions
| decision | result | reason |
|---|---|---|
| Keep Policy-Auto for internal read-only reviewers | accepted | solves under-use of multi-agent review in high / release / external-system without broadening write permissions |
| Let Policy-Auto override system/developer/tool policy | rejected | project workflow cannot supersede runtime/tool policy |
| Record runtime policy blockers as tool-unavailable | rejected | tool exists but policy blocks use; conflating these hides the real failure mode |
| Keep external model reviewers under Policy-Auto | rejected | external model review can transmit code/diff/evidence and still needs standing opt-in or task/session authorization |
| Allow low / fast path Policy-Auto reviewers | rejected | would increase flow tax and token use on small tasks |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `AGENTS.md` Policy-Auto rule | promote | updated | multi-agent audit + user concern | high | reviewer routing changes | source of root routing behavior |
| `workflow-details.md` Multi-Agent Role Assessment | promote | updated | multi-agent audit + user concern | high | reviewer state machine changes | detailed semantics for policy-auto/runtime-policy |
| `code_review.md` enhanced-review policy | promote | updated | multi-agent audit + user concern | high | review gate semantics changes | keeps review gate aligned with policy-auto |
| `validate-reviewer-assessment.py` | promote | updated | deterministic eval failure mode | high | reviewer assessment state changes | blocks no-auth skip and enforces typed fallbacks |
| `validate-role-review-packet.py` | promote | updated | packet boundary review | high | packet policy schema changes | splits repo write from packet result artifacts |
| `case-47` / behavior evals / smoke | promote | updated | regression need | high | multi-agent routing changes | prevents old authorization drift from returning |

## Reboot Facts
- 当前 active task：`20260606-policy-auto-reviewer-runtime-policy-hardening`。
- 当前阶段：completed pending final report.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 文件；不允许改业务项目、Codex Home、部署、commit 或 push。
- 已验证：Python py_compile、shell syntax、behavior eval、workflow eval、base smoke、starter contract、残留术语扫描均通过。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
