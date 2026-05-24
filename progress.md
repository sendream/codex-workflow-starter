# Progress

## Current Status
- Active task id: `20260525-agent-brief-policy-auto`
- Task: make Agent Brief a strict startup contract for Policy-Auto Read-Only Reviewer.
- Status: completed.
- Current phase: validation complete.
- Last updated: 2026-05-25.

> Active task hard rule: `task_plan.md`、`progress.md`、`findings.md` 的 active task id 必须一致；不一致时不得继续 coding、deploy 或 ship-check。

## Workflow Trace
| step | status | evidence |
|---|---|---|
| project-context | used | packet template, validators, smoke/eval, docs inspected |
| planning-with-files | updated | root three files now track `20260525-agent-brief-policy-auto` |
| implementation | completed | Agent Brief template/docs/validator/eval changes applied |
| code_review | local-checklist | deterministic smoke/eval passed |
| isolated_reviewer | assessment-only | workflow governance change; deterministic validators are primary evidence |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving this optimization and `Implement the plan` |
| Allowed write scope | /home/lsy/code/codex-workflow starter-pack workflow docs, templates, validators, smoke/eval, root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| packet template | `starter-pack/project/.agents/templates/role-review-packet.md` | updated | adds Agent Brief task contract |
| docs / review | `AGENTS.md`, `workflow-details.md`, `code_review.md`, `case-47` | updated | documents Agent Brief / Reviewer Policy separation |
| validators | `validate-role-review-packet.py`, `validate-reviewer-assessment.py` | updated | strict Agent Brief checks and explicit invalid states |
| smoke / eval | base/full `verify-workflow-smoke.sh`, `run_behavior_evals.py` | updated | behavior fixtures for valid/invalid Agent Brief |
| root three files | `task_plan.md`, `findings.md`, `progress.md` | updated | current active task |

## Execution Loop Health
| item | value |
|---|---|
| exit_reason | completed |
| failed_command_or_tool | none |
| failure_signature | none |
| retry_count | 0 |
| changed_strategy | not-needed |
| blocker | none |

## Validation
| check | result | command | exit code | artifact / log |
|---|---|---|---|---|
| Python syntax | PASS | `python3 -m py_compile validate-role-review-packet.py validate-reviewer-assessment.py run_behavior_evals.py` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/py-compile.stdout` |
| shell syntax | PASS | `bash -n verify-workflow-smoke.sh`; full profile smoke syntax | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/shell-syntax.stdout` |
| Python behavior evals | PASS | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` |
| base smoke | PASS | `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/base-smoke.stdout` |
| workflow evals | PASS | `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/workflow-evals.stdout` |
| full profile smoke | PASS | `apply-starter-pack.sh --profile full ...`; then temp-project smoke | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/full-apply.stdout`, `full-smoke.stdout` |
| active task migration | PASS | `validate-active-task-migration.py --root starter-pack/project ...` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/active-task-migration.json` |
| diff whitespace | PASS | `git diff --check` | 0 | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/git-diff-check.stdout` |

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| AB-A1 Agent Brief required | AB-S1 | PASS | behavior eval | PASS | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` | strict validator requires Agent Brief |
| AB-A2 contract separation | AB-S2 | PASS | smoke | PASS | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/base-smoke.stdout`, `full-smoke.stdout` | docs/templates distinguish brief, policy, output contract |
| AB-A3 invalid brief rejection | AB-S3 | PASS | behavior eval | PASS | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` | missing/vague stop, scoped ownership, scoped implementation rejected |
| AB-A4 light packet compatibility | AB-S4 | PASS | behavior eval | PASS | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` | light packet still passes non-strict validator |
| AB-A5 explicit invalid fallback | AB-S5 | PASS | behavior eval | PASS | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` | assessment validator supports packet-invalid / brief-invalid states |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow governance update; no business code, deployment, auth, DB, or release artifact write; deterministic validator/eval coverage is the primary evidence |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | deterministic smoke/eval validators |

## Role Review Summary
| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| not-needed | assessment-only | not-created | not-needed | not-needed | not-needed | none |

## Handoff
- 当前阶段：completed.
- 已完成：Agent Brief template/docs/validator/eval implementation; base/full smoke; workflow eval; active migration; diff check.
- 正在做：none.
- 下一步：commit/push only if requested.
- 必须先读的文件：`task_plan.md`, `findings.md`, `progress.md`.
- 当前最大风险：strict packet checks intentionally do not apply to light reviewer packets; future policy-auto external reviewers still require standing opt-in.
