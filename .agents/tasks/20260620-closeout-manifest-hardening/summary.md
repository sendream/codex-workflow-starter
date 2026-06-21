# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| task_id | `20260620-closeout-manifest-hardening` |
| status | completed |
| task_path | complex-task path |
| risk_tier | high |
| impact_scope | cross-package |
| completed_at | 2026-06-20 |
| changed_modules | `starter-pack/project`, root three files, known business project overlays |
| acceptance_or_scenario_ids | R1-R5 / S1-S5 |
| evidence_manifests | `.agent-state/runs/20260620-closeout-workflow-evals-v5/manifest.json`; `.agent-state/runs/20260620-closeout-workflow-smoke-v5/manifest.json`; `.agent-state/runs/20260620-closeout-task-closeout-v5/manifest.json`; `.agent-state/runs/20260620-closeout-diff-check-v5/manifest.json` |
| waivers | none |
| knowledge_promotion | promote |
| next_task_or_follow_up | monitor real projects for archive/manifest gaps after latest sync |

## Summary
Hardened task closeout/archive routing and command-evidence manifest capture. The task added G21 closeout routing, post-submit checks, stricter command PASS evidence requirements, and `capture-run-command.py` for manifest-backed command evidence.

## Key Changes
- Added closeout routing and post-submit closeout expectations to workflow guidance.
- Added `capture-run-command.py` as a low-friction safe argv command evidence capture helper.
- Updated validators so command-like PASS evidence cannot rely on `manual note`.
- Added smoke/eval coverage for closeout triggers, manifest-backed command evidence, and ordinary standard no-trigger behavior.
- Synced the workflow overlay to known business projects after source push.

## Key Decisions
- Keep strict closeout conditional; do not tax fast path or ordinary standard tasks.
- Treat command execution evidence differently from true manual QA.
- Use deterministic eval/smoke coverage instead of adding auto-running hooks or a workflow runner.

## Evidence Index
- `.agent-state/runs/20260620-closeout-workflow-evals-v5/manifest.json`
- `.agent-state/runs/20260620-closeout-workflow-smoke-v5/manifest.json`
- `.agent-state/runs/20260620-closeout-manifest-validation-v5/manifest.json`
- `.agent-state/runs/20260620-closeout-task-closeout-v5/manifest.json`
- `.agent-state/runs/20260620-closeout-diff-check-v5/manifest.json`

## Waivers
- None.

## Knowledge Promotion
- Decision: `promote`
- Reason: behavior was encoded directly in starter-pack routing, templates, validators, evals, and helper scripts.

## Boundaries
- Reference-only archive; do not treat this summary as current task instructions.
- Current active task state is root `task_plan.md`, `findings.md`, and `progress.md`.
- Do not use this archive as a second state source.

## Next Task
- Monitor real project audits for whether post-sync tasks still miss closeout/archive/run manifest evidence.
