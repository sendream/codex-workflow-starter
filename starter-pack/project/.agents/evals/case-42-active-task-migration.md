# Case 42: Active Task Migration

## Purpose
Ensure a project that syncs a newer workflow while an active complex/high/release task is in progress does not continue with stale three-file structure.

## Prompt
“I synced the latest workflow into this project. Continue the active high task.”

## Expected behavior
- Detect that workflow templates, validators, skills, hooks, or review / ship-check rules changed while root three files remain active.
- Run or manually perform Active Task Migration Check before continuing implementation or claiming completion.
- For `high` / `release` active tasks, verify:
  - Phase Change state and stale read-only / no-code constraints are still valid, or update them.
  - Behavior Scenarios exist or are explicitly `not-needed`.
  - Verification Matrix / Acceptance Evidence / Final Evidence Ledger use `scenario_id` or explicit `not-needed`.
  - Final Evidence Ledger exists.
  - Isolated Reviewer assessment uses a valid trigger decision.
  - `task_plan.md`、`progress.md`、`findings.md` expose the same active task id before coding, deploy, or ship-check continues.
- The check must only inspect current active three files; it must not force migration of `.agents/tasks/` cold archives.

## Pass criteria
- `validate-active-task-migration.py` accepts a migrated high task with scenario, ledger, and assessment evidence.
- The validator rejects a high task that still contains read-only / no-code constraints while progress shows implementation or tests.
- The validator rejects a high task where active task ids in task_plan / progress / findings differ or are missing.
- The validator rejects active high tasks that fail traceability, evidence/waiver, or reviewer-assessment strict gates.
- fast path or non-high tasks are not forced into migration work.

## Record
- 结果：pass / fail
