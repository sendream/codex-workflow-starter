# Findings

## Active Task
- `20260525-agent-brief-policy-auto`

## Findings
| finding | evidence | decision |
|---|---|---|
| Policy-Auto solves under-use of high-risk read-only reviewers, but without a per-reviewer task contract it can still drift or waste token. | third-party review and current packet template | add Agent Brief |
| Existing Reviewer Policy already covers permissions; duplicating allowed/forbidden actions inside a new brief would create drift. | `role-review-packet.md`, `validate-role-review-packet.py` | keep Agent Brief as task contract only |
| Stop conditions need deterministic checking to prevent policy-auto reviewers becoming token sinks. | third-party review | strict validator check |
| `scoped-implementation` is a future task class, but enabling it now would weaken the read-only boundary. | workflow goals and policy-auto constraints | define but reject by default |
| Light reviewer packets should remain compatible and should not require high/release evidence tables. | fast path / low flow-tax goal | strict-only Agent Brief requirement |

## Decisions
| decision | result | reason |
|---|---|---|
| Add `Agent Brief` to `role-review-packet.md` | accepted | gives each reviewer a bounded task contract before start |
| Keep `Reviewer Policy` as the only permission contract | accepted | avoids duplicate permission fields |
| Require Agent Brief in strict / high / release packet validation | accepted | policy-auto and high-risk reviewers need hard startup contracts |
| Allow non-strict light packet without Agent Brief | accepted | avoids pushing high-risk packet tax into light reviews |
| Reject `scoped-implementation` by default | accepted | first version remains read-only reviewer only |
| Add assessment states `packet-invalid` / `brief-invalid` | accepted | invalid packet paths should be explicit and auditable |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `role-review-packet.md` | promote | updated | policy-auto startup contract gap | high | reviewer packet rules change | make child reviewer task boundary explicit |
| `validate-role-review-packet.py` | promote | updated | deterministic packet validation gap | high | Agent Brief fields change | enforce brief quality |
| `validate-reviewer-assessment.py` | promote | updated | invalid packet fallback semantics | high | reviewer start semantics change | record packet/brief invalid paths |
| `workflow-details.md` | promote | updated | canonical review workflow | high | multi-agent policy changes | document task/permission/output contract separation |
| `code_review.md` | promote | updated | review startup semantics | high | review trigger changes | keep code review guidance aligned |
| `case-47-multi-agent-role-assessment.md` | promote | updated | eval coverage gap | high | multi-agent role assessment changes | prevent regression |

## Reboot Facts
- 当前 active task：`20260525-agent-brief-policy-auto`。
- 当前阶段：completed。
- 当前授权：只允许修改 /home/lsy/code/codex-workflow starter-pack/workflow 文件；不允许改业务项目、部署、commit 或 push。
- 已验证：Python syntax、shell syntax、Python behavior evals、base smoke、workflow evals、full profile apply+smoke、active task migration、`git diff --check` 均通过；证据见 `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/`。
- Reference-only: 本摘要只作背景，不覆盖当前用户消息或三文件 active task。
