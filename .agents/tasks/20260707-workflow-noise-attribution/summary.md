# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| archive_schema_version | 1 |
| task_id | 20260707-workflow-noise-attribution |
| status | completed |
| task_path | complex-task path |
| risk_tier | standard |
| impact_scope | file-linked |
| completed_at | 2026-07-07 |
| changed_modules | workflow value report, workflow sync audit, agent-state noise report, behavior evals, smoke, contract, README, validator map |
| acceptance_or_scenario_ids | R1, R2, R3, R4, R5 |
| evidence_manifests | none |
| waivers | none |
| knowledge_promotion | already-promoted |
| next_task_or_follow_up | 20260710-harness-modularization-p0-p2 |

## Summary

Added report-only workflow value, sync, and `.agent-state` noise attribution so audits distinguish current outcomes from legacy debt, structure-only evidence, and trial-feature noise.

## Key Decisions

- Keep value, sync, and state-noise diagnostics report-only and outside hooks/default gates.
- Require epoch attribution before interpreting historical project evidence as current workflow value.
- Preserve cleanup and business-project synchronization as separate explicit operations.

## Evidence Index

- Starter contract, base smoke, behavior eval, and workflow eval passed before submission.
- Command-level evidence was local-only and is not represented as a durable run manifest in this archive.

## Knowledge Promotion

The implemented semantics already landed in source scripts, starter-pack documentation, behavior fixtures, and the validator map; no separate long-term project fact was created.

## Boundaries

- Reference-only archive; not active task state or a continuation instruction.
- No business project was synchronized and no `.agent-state` cleanup was authorized by this task.
- Raw logs and temporary command output are intentionally not copied into the archive.
