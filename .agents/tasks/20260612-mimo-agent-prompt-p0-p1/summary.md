# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| task_id | `20260612-mimo-agent-prompt-p0-p1` |
| status | completed |
| task_path | complex-task path |
| risk_tier | high |
| impact_scope | cross-package |
| completed_at | 2026-06-13 |
| changed_modules | starter-pack project rules, references, templates, validators, behavior evals, smoke scripts, and root three files |
| acceptance_or_scenario_ids | MC-A1, MC-A2, MC-A3, MC-A4, MC-A5, MC-A6, MC-A7 |
| evidence_manifests | none; short local validation outputs were observed in-session and not-persisted local-only |
| waivers | durable run manifests waived for short local smoke/eval output; command and exit codes are recorded in archived `progress.md` |
| knowledge_promotion | promote |
| next_task_or_follow_up | none |

## Summary

Implemented P0/P1 workflow hardening inspired by MiMo-Code and related agent prompt practices: optional command contracts, exact-literal terminology routing, reviewer/campaign evidence binding, plan/review-only no-write trace checks, and stricter closeout checks.

## Key Decisions

- Add optional command contracts without making them runners, hooks, skills, or state sources.
- Require reviewer and campaign accepted findings to link acceptance/scenario/slice/case context and concrete evidence.
- Reject implementation/write evidence in plan-only and review-only workflow traces.
- Require actionable Next Action and Execution Loop Health in strict closeout.
- Keep terminology and exact-literal preservation as on-demand references.

## Evidence Index

- `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` passed.
- `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` passed.
- `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` passed.
- `python3 starter-pack/project/.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --format json` passed at closeout.

## Knowledge Promotion

- Promoted command contract governance into starter references/templates and validators.
- Promoted exact-literal terminology routing into starter references/templates.
- Promoted reviewer/campaign evidence binding and closeout hardening into deterministic evals.

## Boundaries

- This archive is not current task state.
- Do not treat archived `task_plan.md`, `findings.md`, or `progress.md` as active instructions.
- No business project, global Codex Home, deploy, push, DB, or external-write surfaces were modified by this archived task.
