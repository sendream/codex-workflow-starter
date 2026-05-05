# Agent State

`.agent-state/` is the writable local runtime area for this workflow.

This directory is intentionally separate from `.agents/`, because `.agents/`
contains checked-in workflow rules, skills, templates, scripts, and references.
Runtime files must not be written into the protected control directory.

## Layout

- `.agent-state/flags/`: local hook flags, smoke markers, lock directories, and runtime status files.
- `.agent-state/runs/<run_id>/`: command logs, JSON summaries, screenshots, traces, and run manifests.
- `.agent-state/tasks/current/`: optional active-task scratch state; root `task_plan.md`, `findings.md`, and `progress.md` remain the source of truth.
- `.agent-state/tasks/archive-ready/`: fallback location when final handoff archives cannot be written to `.agents/tasks/`.

## Legacy Compatibility

Existing projects may still contain `.agents/state/` or `.agents/runs/`.
New workflow writes must use `.agent-state/`. Scripts may read the old paths for
compatibility, but should not create new runtime files there.

## Rules

- Do not store secrets, cookies, tokens, HAR files, database exports, or production data here.
- Do not commit runtime contents. Keep only this README and `.gitignore`.
- Long stdout/stderr belongs under `.agent-state/runs/<run_id>/`; `progress.md` should only link to artifacts and summarize conclusions.
- Completed handoff archives still prefer `.agents/tasks/YYYYMMDD-short-slug/`; if that path is not writable, write or suggest `.agent-state/tasks/archive-ready/YYYYMMDD-short-slug/`.
