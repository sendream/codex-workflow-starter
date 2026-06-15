# Progress

## Current Status
- Active task id: `20260615-workflow-routing-parser-hardening`

| item | value |
|---|---|
| active_task_id | `20260615-workflow-routing-parser-hardening` |
| phase | completed |
| status | implementation, module rechecks, and final multi-agent review complete |
| last_updated | 2026-06-15 |
| summary | Added shared structured workflow routing parser, wired validators/tooling-router to it, removed remaining full-text strict triggers, and added positive/negative behavior coverage. |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| risk_tier | high | task_plan.md#Risk Tier | workflow source repo change |
| subagent_precheck | pass | read-only reviewer | shared parser recommended |
| parser_implementation | pass | `workflow_routing.py` | structured routing parser added |
| validator_integration | pass | changed validators/tooling-router | shared parser used |
| smoke_eval_wiring | pass | smoke/eval updates | helper copied/required in temp/overlay contexts |
| post_review_1 | pass-with-fixes | read-only reviewer | smoke helper copy S1 fixed |
| post_review_2 | pass-with-fixes | read-only reviewer | parser prose and overlay S2 fixed |
| post_review_3 | pass-with-fixes | read-only reviewer | execution/knowledge keyword S2 fixed |
| validation | pass | commands below | behavior eval, workflow eval, smoke, py_compile, diff check passed |
| final_multi_agent_review | pass-with-fixes | subagent reports | untracked helper S2 fixed with intent-to-add; conflicting-source S2 fixed; final targeted review found no remaining S0/S1/S2 |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user request to implement fixes with module-by-module subagent checks |
| Allowed write scope | workflow source repo starter-pack scripts/evals and root three files |
| Prohibited actions | business project writes / deploy / push / global Codex Home modification |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | High-risk workflow-source change; user explicitly requested read-only subagent checks, but no formal Role Review Packet was required because this was not release/external-system delivery. |
| Authorization scope | not-needed |
| Authorization source | not-needed |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | inherited current session for informal review agents |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Runtime-enforced budget | not-needed |
| Input package | not-created |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Review focus | routing-parser / validator-consistency / install-boundary / flow-tax |
| Secret handling | not-needed |
| Verdict | no remaining S0/S1/S2 |
| Disposition | accepted |
| Fallback | deterministic py_compile, behavior eval, workflow eval, smoke, self-check, diff check |

## Multi-Agent Review Summary
| stage | role / focus | verdict | disposition |
|---|---|---|---|
| Pre-check | parser/routing drift | accepted | shared parser implemented |
| Post-check A | smoke/eval helper availability | S1 found | fixed |
| Post-check B | parser false positives and overlay boundary | S2 found | fixed |
| Post-check C | remaining validator keyword strict triggers | S2 found | fixed |
| Post-check D | final targeted module review | no S0/S1/S2; S3 coverage noted | S3 fixed with extra fixtures |
| Final review | independent full diff review | pass-with-fixes | final targeted review found no remaining S0/S1/S2; remaining S3 is commit-time staging reminder |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| `starter-pack/project/.agents/scripts/workflow_routing.py` | added | shared structured parser for Risk Tier / Impact Scope |
| `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-task-closeout.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-release-artifact-source.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-evidence-waivers.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-active-task-migration.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-traceability.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py` | modified | use shared routing parser and remove full-text strict trigger |
| `starter-pack/project/.agents/scripts/validate-execution-loop-health.py` | modified | remove full-text strict trigger |
| `starter-pack/project/.agents/scripts/tooling-router.py` | modified | use shared routing parser |
| `starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py` | modified | require shared helper in overlay |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | modified | copy helper into eval temp context |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | modified | smoke-check helper and copy it in temp context |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | modified | parser, strict-trigger, overlay, and smoke coverage |
| `task_plan.md`, `findings.md`, `progress.md` | modified | current task state |

## Validation
| command | exit_code | result | artifact |
|---|---:|---|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/workflow_routing.py starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | terminal output observed |
| `python3 -m py_compile starter-pack/project/.agents/scripts/validate-execution-loop-health.py starter-pack/project/.agents/scripts/validate-knowledge-promotion.py starter-pack/project/.agents/scripts/workflow_routing.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | terminal output observed |
| parser smoke for structured good / negative keyed / negative table | 0 | pass | terminal output observed |
| `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | `/tmp/codex-workflow-behavior-rerun3.out` |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | `/tmp/codex-workflow-evals.out` |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass with existing AGENTS size warning | `/tmp/codex-workflow-smoke.out` |
| `git diff --check` | 0 | pass | terminal output observed |
| `git add -N starter-pack/project/.agents/scripts/workflow_routing.py && git status --short` | 0 | pass | helper is visible as intent-to-add, not hidden untracked |
| `starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass | `/tmp/codex-workflow-final2-self-check.out`; includes expected negative-eval failure output |
| final targeted subagent review | 0 | pass | no remaining S0/S1/S2; intent-to-add noted as S3 commit-time reminder |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| durable run manifests for short local validation | Workflow source editing task with short local outputs; no release artifact or external-system deploy. | command + exit code in Validation table and temp logs | yes | future release/external-system tasks should capture durable run manifests |

## Final Evidence Ledger
| acceptance id | scenario id | case class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | PASS | parser and validator behavior evals passed | PASS | `/tmp/codex-workflow-behavior-rerun3.out` | structured routing recognized |
| R2 | S2, S3 | negative | PASS | parser and validator false-positive evals passed | PASS | `/tmp/codex-workflow-behavior-rerun3.out` | enum/prose not misread as routing |
| R3 | S4 | boundary | PASS | workflow eval and smoke passed | PASS | `/tmp/codex-workflow-evals.out`, `/tmp/codex-workflow-smoke.out` | helper included in required/copy checks |
| R4 | S5 | boundary | PASS | final multi-agent review completed and S2/S3 dispositioned | MANUAL | subagent reports in current Codex session | final targeted review reports no remaining S0/S1/S2 |

## Execution Loop Health
| item | value |
|---|---|
| exit_reason | completed |
| failed_command_or_tool | behavior eval assertion mismatch |
| failure_signature | wrong JSON field assertion `strict_required` vs `strict_trigger_required` |
| retry_count | 1 |
| changed_strategy | yes |
| blocker | none |

## Handoff
- Current phase: completed.
- Current goal: final verification after root-state cleanup.
- Scope: workflow source repo only.
- Prohibited: business project writes, deploy, push, global Codex Home writes.
- Commit note: `starter-pack/project/.agents/scripts/workflow_routing.py` is new and visible in diff via intent-to-add.
