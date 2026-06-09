# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| task_id | 20260609-source-workflow-self-check |
| status | completed |
| task_path | full complex path |
| risk_tier | standard |
| impact_scope | workflow-source-repo |
| completed_at | 2026-06-09 |
| commit_or_push | committed and pushed: `cb5ef99` |
| changed_modules | source self-check wrapper, starter-pack contract check, root AGENTS boundary, legacy archive hygiene |
| acceptance_or_scenario_ids | SC-A1, SC-A2, SC-A3, SC-A4, SC-A5 |
| evidence_manifests | manual note: terminal evidence not persisted for the completed source self-check task |
| waivers | none |
| knowledge_promotion | promote |
| next_task_or_follow_up | none |

## Summary

Added a source-repository self-check wrapper that validates starter-pack behavior without installing the full business-project workflow overlay into the workflow source repository root.

## Key Decisions

- Keep source self-check explicit and validation-only.
- Do not create root `.agents/scripts`, `.agents/templates`, `.agents/references`, or `.codex/hooks.json` in the workflow source repository.
- Archive completed task state before starting the next workflow maintenance task.

## Evidence Index

- Archived `task_plan.md`, `findings.md`, and `progress.md` in this directory.
- Latest commit at archive time: `cb5ef99 Add source workflow self-check`.

## Knowledge Promotion

- Root `AGENTS.md` documents that this repository is workflow source, not a business project overlay target.

## Boundaries

- This archive is reference-only.
- It is not a current task, backlog, or active instruction source.
