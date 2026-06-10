# Progress

## Current Status
- Active task id: `20260611-workflow-rule-convergence`

| item | value |
|---|---|
| active_task_id | `20260611-workflow-rule-convergence` |
| phase | completed |
| status | completed |
| last_updated | 2026-06-11 |
| summary | Implemented rule convergence, validator hardening, report-only review boundary, knowledge promotion drift fixes, full smoke de-forking, and ship-check tiering fixes from the latest workflow audit. |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| audit_triage | completed | findings.md | accepted S1/S2 issues from prior multi-view audit |
| read_only_prerouting | completed | `AGENTS.md`, `planning-with-files` | review-only / plan-only preempts complex-task writes |
| reviewer_validator_hardening | completed | behavior eval | allowed_actions negative, runtime budget, sanitizer schema/hash, nested forbidden fields |
| evidence_validator_precision | completed | behavior eval | command path no longer counts as durable evidence; templates skip by default |
| full_profile_smoke_defork | completed | temp full install smoke | full adds `verify-workflow-smoke-full.sh`, base smoke remains |
| ship_check_tiering | completed | base smoke | core/high-risk/release split with collaboration/commit/push signals retained |
| report_only_boundary | completed | behavior eval / validator | report-write-only is scoped to report artifacts, not implementation |
| knowledge_promotion_drift | completed | behavior eval / validator | `reason / owner` and `reason` headers parse; none/not-needed decisions are valid |
| reviewer_budget_strictness | completed | behavior eval | explicit multi-reviewer without real budget fails |
| source_self_check_full_smoke | completed | workflow self-check artifact | source self-check now runs base and full-only smoke, and rejects stale full-profile fork |
| external_system_strict_evidence | completed | behavior eval | standard external-system without Final Evidence Ledger fails |
| tracked_evidence_summary | completed | `docs/evidence/20260611-workflow-rule-convergence.md` | root ledger no longer depends on ignored `.agent-state` raw logs |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| `starter-pack/project/AGENTS.md` | modified | review-only / plan-only pre-routing and Impact Scope wording |
| `starter-pack/project/.agents/skills/planning-with-files/SKILL.md` | modified | review-only / plan-only override |
| `starter-pack/project/.agents/skills/ship-check/SKILL.md` | modified | core/high-risk/release split and retained delivery signals |
| `starter-pack/project/.agents/templates/task_plan.md` | modified | placeholder-safe risk tier / impact scope |
| `starter-pack/project/.agents/templates/progress.md` | modified | compact rule and runtime-enforced reviewer budget fields |
| `starter-pack/project/.agents/templates/findings.md` | modified | knowledge promotion relation / already-promoted support |
| `starter-pack/project/.agents/templates/role-review-packet.md` | modified | runtime-enforced budget metadata |
| `starter-pack/project/.agents/templates/multi-agent-campaign.md` | modified | runtime-enforced campaign budget |
| `starter-pack/project/.agents/templates/campaign-manifest.json` | modified | default runtime-enforced campaign budget metadata |
| `starter-pack/project/.agents/references/workflow-details.md` | modified | review-only pre-routing, Impact Scope wording, runtime budget semantics |
| `starter-pack/project/.agents/scripts/validate-role-review-packet.py` | modified | reject prohibited allowed_actions and validate runtime budget metadata |
| `starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py` | modified | recursive forbidden fields, sanitizer schema/hash, runtime budget |
| `starter-pack/project/.agents/scripts/validate-evidence-waivers.py` | modified | template skip and command-text evidence precision |
| `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py` | modified | explicit multi-reviewer experiment / broad-audit allowance |
| `starter-pack/project/.agents/scripts/validate-review-authorization.py` | modified | report-write-only / report-only boundary |
| `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py` | modified | reason header compatibility and none/not-needed decision handling |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | modified | new positive/negative fixtures |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | modified | smoke assertions for runtime budget |
| `starter-pack/scripts/verify-workflow-self-check.sh` | modified | full profile self-check now runs base and full-only smoke |
| `.github/workflows/workflow-contract.yml` | modified | CI full profile smoke now runs base and full-only smoke |
| `docs/evidence/20260611-workflow-rule-convergence.md` | added | tracked evidence summary for clean-checkout review |
| `starter-pack/profiles/full/README.md` | modified | full no longer overrides base smoke |
| `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh` | deleted | remove forked base smoke |
| `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh` | added | full-only additive smoke |
| `starter-pack/profiles/full/project/.agents/templates/task_archive.md` | modified | preserve archive-ready staging rule |
| `task_plan.md` | modified | current task contract and traceability sync |
| `findings.md` | modified | accepted findings and knowledge promotion sync |
| `progress.md` | modified | durable evidence ledger sync |

## Validation
| command | exit_code | result | artifact |
|---|---:|---|---|
| `python3 -m py_compile ... && (cd starter-pack/project && python3 .agents/evals/behavior/run_behavior_evals.py)` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh && sh -n starter-pack/profiles/full/project/.agents/scripts/check-workflow-dirty.sh && bash -n starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `(cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh)` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `(cd starter-pack/project && bash .agents/scripts/run-workflow-evals.sh)` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `apply-starter-pack.sh --profile full` into temp dir then base smoke + full-only smoke | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| `git diff --check` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| root active-task validators | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |
| clean-copy evidence validator excluding `.agent-state` | 0 | pass | `docs/evidence/20260611-workflow-rule-convergence.md` |

## Acceptance Evidence
| acceptance_id | scenario_id | case_class | evidence | status |
|---|---|---|---|---|
| WC-A1 | WC-S1 | boundary | base smoke checks AGENTS and planning-with-files rules | pass |
| WC-A3 | WC-S2, WC-S3 | negative | behavior eval rejects unsafe allowed_actions, shallow sanitizer, nested forbidden fields | pass |
| WC-A4 | WC-S4 | negative | behavior eval rejects command text path and skips templates | pass |
| WC-A5 | WC-S5 | regression | full profile temp install smoke passed | pass |
| WC-A6 | WC-S1 | boundary | base smoke checks ship-check split and delivery signals | pass |
| WC-A2 | WC-S1 | boundary | base smoke / diff review confirms Risk Tier and Impact Scope wording stays distinct | pass |
| WC-A7 | not-needed | regression | active migration and root validators passed | pass |
| WC-A8 | WC-S6 | boundary | behavior eval and review authorization validator cover report-write-only | pass |
| WC-A9 | WC-S7 | regression | behavior eval and knowledge promotion validator cover header/decision drift | pass |
| WC-A10 | WC-S8 | negative | behavior eval rejects multi-reviewer explicit user path without real budget | pass |
| WC-A11 | WC-S9 | regression | source self-check and CI definition include base + full-only smoke plus stale fork rejection | pass |
| WC-A12 | WC-S10 | regression | behavior eval covers embedded artifact path and normalized runtime budget | pass |
| WC-A13 | WC-S11 | negative | behavior eval rejects standard external-system task without Final Evidence Ledger | pass |
| WC-A14 | WC-S12 | regression | root Final Evidence Ledger points to tracked evidence summary | pass |

## Final Evidence Ledger
| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| WC-A1 | WC-S1 | boundary | PASS | base smoke command exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | review-only pre-routing covered |
| WC-A2 | WC-S1 | boundary | PASS | base smoke / diff review confirmed wording | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | Risk Tier / Impact Scope kept distinct |
| WC-A3 | WC-S2, WC-S3 | negative | PASS | behavior eval command exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | role packet and dynamic campaign negatives covered |
| WC-A4 | WC-S4 | negative | PASS | behavior eval command exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | evidence validator precision covered |
| WC-A5 | WC-S5 | regression | PASS | full profile temp install smoke exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | base/full smoke de-fork verified |
| WC-A6 | WC-S1 | boundary | PASS | base smoke command exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | ship-check required signals covered |
| WC-A7 | not-needed | regression | PASS | root active task validators exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | three-file sync verified |
| WC-A8 | WC-S6 | boundary | PASS | behavior eval and root validator exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | report-only write boundary covered |
| WC-A9 | WC-S7 | regression | PASS | behavior eval and root validator exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | knowledge promotion drift covered |
| WC-A10 | WC-S8 | negative | PASS | behavior eval exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | multi-reviewer no-budget false pass blocked |
| WC-A11 | WC-S9 | regression | PASS | workflow self-check exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | source self-check and CI cover full profile and stale fork rejection |
| WC-A12 | WC-S10 | regression | PASS | behavior eval exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | embedded artifact path and runtime budget covered |
| WC-A13 | WC-S11 | negative | PASS | behavior eval exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | external-system strict evidence covered |
| WC-A14 | WC-S12 | regression | PASS | root validators exited 0 | PASS | `docs/evidence/20260611-workflow-rule-convergence.md` | tracked evidence summary exists |

## Verification Waivers
| waiver_id | check_id | reason | risk | owner | expires / revisit | substitute evidence |
|---|---|---|---|---|---|---|
| none | not-needed | no waivers currently planned | none | n/a | n/a | n/a |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user request: “开始优化修复这次涉及的所有的问题” |
| Allowed write scope | workflow source repo starter-pack validators/templates/docs/smoke and root three files |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | This implementation follows a prior multi-view workflow audit; changes are deterministic validators/templates/smoke, and no new role-review packet was needed for this implementation turn. |
| Authorization scope | not-needed |
| Authorization source | not-needed |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Review focus | workflow-rule-convergence |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | accepted |
| Fallback | deterministic smoke/eval coverage |

## Role Review Summary
| role | trigger | packet | verdict | evidence level | disposition |
|---|---|---|---|---|---|
| not-needed | assessment-only after prior multi-view audit | not-created | not-needed | direct | accepted |

## Handoff
- Implementation and validation complete.
- Root active task validators passed after three-file sync.
- No business projects were modified.
