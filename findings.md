# Findings

## Active Task
- Active task id: `20260611-reviewer-closeout-hardening`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| RC-F1 | `Trigger decision` mixed assessment intent with runtime outcomes (`started`, `unavailable`, `packet-invalid`), making reviewer state ambiguous. | S1 | accepted-fixed | Template/docs/eval/validator now use `Trigger decision=not-needed/assessment-only/preferred`; typed outcomes live in `Start result`. |
| RC-F2 | Policy-Auto could be represented in low-risk fixtures without a direct hard failure. | S1 | accepted-fixed | Reviewer assessment validator now rejects policy-auto outside high/release/external-system; behavior eval covers low policy-auto started. |
| RC-F3 | Task closeout trusted progress rows for started reviewers without validating referenced packet artifacts. | S1 | accepted-fixed | Closeout extracts role-review/legacy isolated-review packet paths and runs `validate-role-review-packet.py`; missing packet fixture fails. |
| RC-F4 | Root routing phrase “准备代码 review” could over-route ordinary work to `code_review.md`. | S2 | accepted-fixed | Changed to “准备正式代码 review” while keeping commit/push and standard behavior paths intact. |
| RC-F5 | Current runtime exposes subagent tooling but its tool contract still requires explicit user subagent/delegation request. | S2 | accepted-as-runtime-boundary | Not fixed in repo rules because tool contract is higher priority; recorded fallback rather than spawning subagents. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| RC-D1 | Keep `Trigger decision` as assessment-only and move all start/non-start details to `Start result`. | Prevents one field from becoming a second state machine. |
| RC-D2 | Reject legacy trigger outcomes in strict high/release/external checks while leaving non-strict compatibility warnings. | Protects current high-risk tasks without retroactively breaking every legacy low/standard record. |
| RC-D3 | Validate referenced role-review packets in closeout, but do not let closeout start reviewers. | Keeps closeout deterministic and avoids runner/authorization creep. |
| RC-D4 | Do not spawn a subagent in this turn. | Current tool contract requires explicit user request for subagents/delegation; deterministic validators provide adequate fallback. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | RC-F1 / RC-F2 | high | when reviewer assessment semantics change | Canonical reviewer state semantics. |
| `starter-pack/project/.agents/templates/progress.md` | promote | updates | updated | RC-F1 | high | when progress reviewer fields change | Keeps new tasks from writing mixed trigger decisions. |
| `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py` | promote | updates | updated | RC-F1 / RC-F2 | high | when reviewer start authority changes | Deterministic enforcement of reviewer assessment semantics. |
| `starter-pack/project/.agents/scripts/validate-task-closeout.py` | promote | updates | updated | RC-F3 | high | when closeout evidence validation changes | Packet provenance is part of high-risk closeout. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | notes |
|---|---|---|---|---|---|
| workflow miss | eval-candidate | behavior eval | RC-F1 / RC-F2 | `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | implemented as deterministic fixtures for reviewer assessment validator |
| workflow miss | eval-candidate | behavior eval | RC-F3 | `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | implemented as missing role packet fixture |

## Reboot Facts
- Current active task is `20260611-reviewer-closeout-hardening`.
- Scope is starter-pack base workflow source and root three files only.
- No business projects are modified in this task.
- Next step is root strict validator pass, then mark completed if clean.
