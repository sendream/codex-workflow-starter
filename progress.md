# Progress

## Current Status
- Active task id: `20260615-harness-context-routing-hardening`

| item | value |
|---|---|
| active_task_id | `20260615-harness-context-routing-hardening` |
| phase | ready-to-commit-and-sync |
| status | implementation, validation, and final multi-agent review complete |
| last_updated | 2026-06-15 |
| summary | Added bounded context selection, shared workflow constants, fail-closed tooling-router run behavior, history date-filter tests, and flow-tax regressions for fast/doc-only tasks. |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| risk_tier | high | `task_plan.md#Workflow Routing` | workflow source repo change |
| external_research | completed | official/best-practice review in current session | absorbed context engineering, harness, and eval patterns without adding runner |
| subagent_precheck | completed | prompt/schema, context, harness reviewers | S1/S2 findings accepted |
| implementation | completed | changed files manifest | starter-pack only |
| post_review | completed | technical, flow-tax, eval reviewers | S1/S2 fixed |
| validation | pass | commands below | smoke/eval/py_compile/diff check passed |
| final_multi_agent_review | pass | confirmation reviewers | no remaining S0/S1/S2; S3 staging reminder handled at commit time |
| commit_push | pending | user requested | next action |
| business_sync | pending | user requested | after source push |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user request to implement fixes, then commit/push and sync business projects |
| Allowed write scope | workflow source repo starter-pack/root workflow files; later known business project workflow overlay sync |
| Prohibited actions | business source code changes, deploy, database write, global Codex Home modification |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | High-risk workflow-source task was reviewed with informal read-only subagents requested by the user; no formal Role Review Packet was required because this was not release/external-system delivery and no reviewer output is a second state source. |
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
| Review focus | schema drift / context flow tax / eval coverage / final confirmation |
| Secret handling | no secrets in packet |
| Verdict | assessment-only; supplemental multi-agent review passed after fixes |
| Disposition | accepted |
| Fallback | deterministic smoke/eval/py_compile/diff check |

## Multi-Agent Review Summary
| stage | role / focus | verdict | disposition |
|---|---|---|---|
| Pre-check | prompt/schema | S2 enum drift | accepted; shared constants added |
| Pre-check | context | S1 missing context selector | accepted; `context-select.py` added |
| Pre-check | harness | S1 tooling-router fail-open | accepted; run blockers added |
| Post-check | technical | pass with S2 release-review inference note | fixed |
| Post-check | flow-tax | conditional; doc-only/fast/gate-id issues | fixed |
| Post-check | eval | conditional; history date coverage gap | fixed |
| Final confirmation | flow-tax closure | conditional only on staging new file | accepted; commit step will stage |
| Final confirmation | eval coverage | pass; S3 code_review assertion suggested | fixed |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| `starter-pack/project/.agents/scripts/context-select.py` | added | report-only bounded context selector |
| `starter-pack/project/.agents/scripts/workflow_routing.py` | modified | shared constants for validator enums and routing |
| `starter-pack/project/.agents/scripts/tooling-router.py` | modified | run blockers for selected unconfigured required/block tools |
| `starter-pack/project/.agents/scripts/search-workflow-history.py` | modified | real `--after/--before` filtering |
| `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/validate-release-artifact-source.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/validate-evidence-waivers.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/validate-traceability.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/validate-task-closeout.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py` | modified | shared constants |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | modified | context-select and tooling-router behavior fixtures |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | modified | context-select smoke and tooling-router negative smoke |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | modified | history date-filter fixtures |
| `starter-pack/project/.agents/references/workflow-details.md` | modified | context selection docs and gate id alignment |
| `starter-pack/project/.agents/references/validator-map.md` | modified | context selector map row |
| `starter-pack/project/.agents/templates/progress.md` | modified | enum-source note |
| `starter-pack/project/AGENTS.md` | modified | context selector and enum-source routing notes |
| `starter-pack/project/code_review.md` | modified | packet result wording |
| `task_plan.md`, `findings.md`, `progress.md` | modified | current task state |

## Validation
| command | exit_code | result | artifact |
|---|---:|---|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/*.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | terminal output observed |
| `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | terminal output observed |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | `/tmp/codex-workflow-evals.log` |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass with existing AGENTS soft-budget warning | `/tmp/codex-workflow-smoke.log` |
| `git diff --check` | 0 | pass | terminal output observed |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| durable run manifests for short local validation | Workflow source editing task with short local outputs; no release artifact or external-system deploy from source repo. | command + exit code in Validation table and temp logs | yes | future release/external-system tasks should capture durable run manifests |

## Final Evidence Ledger
| acceptance id | scenario id | case class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| R1 | S1 | positive | PASS | context-select release-review smoke/eval passed | PASS | `/tmp/codex-workflow-evals.log`, `/tmp/codex-workflow-smoke.log` | report-only selector verified |
| R2 | S7 | boundary | PASS | py_compile and smoke/eval passed | PASS | terminal output observed | shared constants compile and run |
| R3 | S4, S5 | negative/compatibility | PASS | tooling-router negative and disabled structural index fixtures passed | PASS | `/tmp/codex-workflow-evals.log`, `/tmp/codex-workflow-smoke.log` | fail-closed without auto-index regression |
| R4 | S6 | positive/negative | PASS | history date-filter fixtures passed | PASS | `/tmp/codex-workflow-evals.log` | dated/undated behavior covered |
| R5 | S2, S3 | negative | PASS | fast stale/doc-only smoke/eval passed | PASS | `/tmp/codex-workflow-evals.log`, `/tmp/codex-workflow-smoke.log` | flow-tax regressions closed |
| R6 | S8 | boundary | PASS | final multi-agent review completed | MANUAL | subagent reports in current Codex session | no remaining S0/S1/S2 |

## Execution Loop Health
| item | value |
|---|---|
| exit_reason | completed |
| failed_command_or_tool | workflow eval context-select assertion |
| failure_signature | stale active task high risk outranked prompt release |
| retry_count | 1 |
| changed_strategy | yes |
| blocker | none |

## Handoff
- Current phase: ready-to-commit-and-sync.
- Next action: stage all intended files including new `context-select.py`, commit, push, sync known business projects, then review sync status.
- Scope: workflow source repo and workflow overlay sync only.
- Prohibited: business source code changes, deploy, DB writes, global Codex Home writes.
