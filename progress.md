# Progress

## Current Status
- Active task id: `20260606-policy-auto-reviewer-runtime-policy-hardening`
- Task: remove outdated per-turn subagent authorization drift and harden Policy-Auto reviewer runtime-policy handling.
- Status: completed.
- Current phase: validated.
- Last updated: 2026-06-06.

## Workflow Trace
| step | status | evidence |
|---|---|---|
| risk_tier | high | `task_plan.md#Risk Tier` |
| review_boundary | implementation-authorized | user request "全部修复" |
| policy_auto_docs | updated | `AGENTS.md`, `workflow-details.md`, `code_review.md`, total doc |
| runtime_policy_fallback | updated | `progress.md` template, `validate-reviewer-assessment.py`, behavior eval |
| packet_policy | updated | `role-review-packet.md`, `validate-role-review-packet.py` |
| evals | updated | `run_behavior_evals.py`, `case-47`, `verify-workflow-smoke.sh` |
| validation | completed | py_compile, shell syntax, behavior eval, workflow eval, smoke, starter contract |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| routing docs | `starter-pack/project/AGENTS.md`, `workflow-details.md`, `code_review.md`, `codex_multi_project_final_total_v5.md` | checked | Policy-Auto start authority and runtime-policy blocker wording aligned |
| templates | `progress.md`, `task_plan.md`, `findings.md`, `role-review-packet.md` templates | checked | typed non-start states, reviewer start authority, repo/artifact write split |
| validators | `validate-reviewer-assessment.py`, `validate-role-review-packet.py`, `validate-workflow-trace-consistency.py` | checked | no-auth skip rejected; runtime-policy fallback enforced |
| eval/smoke | `run_behavior_evals.py`, `case-47`, `verify-workflow-smoke.sh` | checked | positive runtime-policy fallback and negative no-auth coverage |
| root state | `task_plan.md`, `findings.md`, `progress.md` | checked | active task updated to current remediation |

## Validation
| check | result | command | exit code | evidence |
|---|---|---|---|---|
| python syntax | PASS | `python3 -m py_compile starter-pack/project/.agents/scripts/validate-reviewer-assessment.py starter-pack/project/.agents/scripts/validate-role-review-packet.py starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | terminal output empty |
| shell syntax | PASS | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/project/.agents/scripts/run-workflow-evals.sh starter-pack/scripts/verify-starter-pack-contract.sh` | 0 | terminal output empty |
| behavior evals | PASS | `cd starter-pack/project && .agents/evals/behavior/run_behavior_evals.py` | 0 | behavior eval all pass |
| workflow evals | PASS | `cd starter-pack/project && .agents/scripts/run-workflow-evals.sh` | 0 | `Workflow evals passed` |
| base smoke | PASS | `cd starter-pack/project && .agents/scripts/verify-workflow-smoke.sh` | 0 | `Smoke passed` |
| starter contract | PASS | `starter-pack/scripts/verify-starter-pack-contract.sh` | 0 | `Starter pack contract passed` |
| root workflow validators | PASS | `starter-pack/project/.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json && starter-pack/project/.agents/scripts/validate-evidence-waivers.py --task-plan task_plan.md --progress progress.md --strict-trigger --format json && python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json && starter-pack/project/.agents/scripts/validate-knowledge-promotion.py --findings findings.md --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | all four validators returned `status=pass` |
| residual terminology scan | PASS | `rg -n "explicit-user|Granted by|用户明确同意|未获用户明确同意|用户显式要求子代理|reviewer-unavailable waiver|(^|[^_])write_scope=none" starter-pack/project codex_multi_project_final_total_v5.md` | 1 | no residual matches; exit 1 is expected for no matches |

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| PAR-A1 | PAR-S1, PAR-S4 | PASS | reviewer assessment behavior eval rejects no-auth fallback and low policy-auto start | PASS | manual note: command output recorded above | Policy-Auto is active start authority for high/release/external-system only |
| PAR-A2 | PAR-S2 | PASS | runtime-policy blocked fixture passes with typed fallback | PASS | manual note: command output recorded above | runtime policy is not tool-unavailable |
| PAR-A3 | PAR-S1, PAR-S2 | PASS | validator py_compile and behavior/workflow eval passed | PASS | manual note: command output recorded above | strict assessment hardened |
| PAR-A4 | PAR-S3 | PASS | role packet validator and smoke passed | PASS | manual note: command output recorded above | repo write scope split from packet artifact result |
| PAR-A5 | PAR-S5 | PASS | residual scan and smoke passed | PASS | manual note: command output recorded above | old authorization drift removed from core docs/evals |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow governance edit; prior multi-agent audit supplied independent perspectives; current remediation verified with deterministic validators |
| Authorization scope | none |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Packet validator status | not-needed |
| Review focus | workflow-governance / reviewer-state-machine |
| Fallback | py_compile, shell syntax, behavior eval, workflow eval, base smoke, starter contract, residual scan |

## Handoff
- 当前阶段：completed.
- 已完成：Policy-Auto start authority wording, runtime-policy typed fallback states, reviewer assessment validator hardening, packet repo/artifact write split, case-47/eval/smoke alignment, root three-file update.
- 正在做：none.
- 下一步：user review / optional commit, push, and project sync if requested.
- 继续前重述：active task id `20260606-policy-auto-reviewer-runtime-policy-hardening`; scope is codex-workflow starter-pack/root files only; forbidden items are business repos, Codex Home, deploy, commit, push.
- 当前剩余风险：没有执行 full profile apply smoke；本轮未修改 full profile 资产。validation logs 未持久化到 `.agent-state`，对非 release workflow 仓库维护任务可接受。
