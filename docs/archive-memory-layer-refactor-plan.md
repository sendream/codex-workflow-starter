# Archive And Memory Layer Refactor Plan

Status: implemented baseline / reference-only plan
Date: 2026-06-08
Runtime authority: none
Default loading: no
Scope: `starter-pack/project` base workflow, with later opt-in migration for business repositories

> This document records a design decision and implementation direction for the workflow repository. It is not a project runtime rule, not a memory runtime, not a second state source, and not loaded by default for task execution. Runtime authority lives in `starter-pack/project/AGENTS.md`, `.agents/references/workflow-details.md`, `.agents/references/validator-map.md`, and the relevant validators/templates.

## Executive Decision

The workflow should receive a focused structural refactor for completed task archives, run evidence manifests, history search, and knowledge promotion. It should not receive a new memory runtime, vector database, remote memory service, dynamic workflow runner, or second task state source.

Final architecture:

```text
Active Task State       root task_plan.md / findings.md / progress.md
Task Archive            .agents/tasks/<task-id>/
Run Evidence            .agent-state/runs/<run_id>/
Long-Term Knowledge     .agents/references/*
Derived Search Index    optional .agent-state/... artifact only
```

The root three files remain the only current task state. Historical completed tasks should be complete and recoverable, but they must be read summary-first. Runtime evidence should be manifest-first. Stable project knowledge should be promoted deliberately into references.

## Why This Is A Refactor

This is not a patch because real projects show repeated structural drift:

- Completed tasks can remain in root three files after validation.
- Historical archives can be complete in raw three-file form but invisible to default search because `summary.md` is missing.
- Run evidence can exist without a top-level manifest, making later review and evidence lookup unreliable.
- Knowledge promotion can stay as `defer` or `candidate` forever without a sweep.
- Validators currently protect active task gates better than completed-task retention.

This is also not a full memory-system rewrite. MemPalace and Supermemory-like ideas are useful only as design pressure: summary-first retrieval, explicit recall, derived metadata, and fact freshness. The workflow must not adopt remote memory, vector search as default context, automatic session-start memory injection, or any hidden source of truth.

## Current Evidence

Local starter-pack review:

- `.agents/tasks/README.md` already says completed task archives should include `summary.md`, `task_plan.md`, `findings.md`, and `progress.md`.
- `search-workflow-history.py` already uses an allowlist of `summary.md` and run `manifest.json` / `summary.md`.
- `workflow-details.md` already states archived summaries are reference-only and current active task comes only from consistent root three files.
- `validator-map.md` has strong active task, release, evidence, reviewer, overlay, and knowledge validators, but no task archive hygiene validator.

Business project signal from `~/quant`:

- `.agents/tasks` contains many completed task archives, but a substantial subset lacks `summary.md`.
- `.agent-state/runs` contains many run directories with sparse or missing top-level manifests.
- Root three files can have matching active task id while phase/status details drift.
- References contain useful knowledge, but many placeholders remain and historical promotion decisions are inconsistent.

## Target Model

### Active Task State

Authoritative source:

```text
task_plan.md
findings.md
progress.md
```

Rules:

- Only one current active task id may be active.
- Completed tasks should leave root three files by archive or explicit reset.
- Root three files must not become a cumulative project history.
- Archived task summaries are reference-only and cannot override current task instructions.

### Task Archive

Path:

```text
.agents/tasks/<task-id>/
  summary.md
  task_plan.md
  findings.md
  progress.md
```

Rules:

- `summary.md` is mandatory for new archives.
- `summary.md` must be the default historical entry point.
- Full archived three files are retained for audit, not default context.
- Archive directories must not contain logs, traces, browser artifacts, dependency caches, packages, DB dumps, or generated release assets.
- Legacy archives can be warning-only until migrated.

### Run Evidence

Path:

```text
.agent-state/runs/<run_id>/
  manifest.json
  outputs/
  artifacts/
```

Rules:

- High, release, and any artifact-bearing run should have a top-level `manifest.json`.
- Nested manifests may exist, but a top-level manifest must index child manifests.
- Evidence ledger entries should point to manifest or durable artifact paths.
- Raw logs and large outputs stay out of root three files.

### Long-Term Knowledge

Path:

```text
.agents/references/project-conventions.md
.agents/references/architecture-notes.md
.agents/references/common-pitfalls.md
.agents/references/requirements-index.md
.agents/references/feature-index.md
.agents/references/tooling-map.md
```

Rules:

- References hold stable project facts, not active task progress.
- Promotion requires source, trust level, and refresh condition.
- `defer` must have a reason and refresh condition.
- Relation metadata may be used when useful: `new`, `confirms`, `updates`, `supersedes`, `invalidates`.

### Derived Search Index

Allowed only as an optional derived artifact:

```text
.agent-state/tasks/archive-index.json
.agent-state/index/*
```

Rules:

- It is cache-like and safe to delete.
- It must record source paths and hashes.
- It must not become a status tracker, issue tracker, plan, or progress source.
- It must never be generated automatically at session start.

## P0 Implementation

### 1. Add `validate-task-archive-hygiene.py`

Purpose: deterministic guard for completed-task archive quality.

Checks:

- Archive contains `summary.md`, `task_plan.md`, `findings.md`, and `progress.md`.
- `summary.md` includes a reference-only marker.
- `summary.md` contains required fields:
  - task_id
  - status
  - risk_tier
  - impact_scope
  - changed_modules
  - acceptance_or_scenario_ids
  - evidence_manifests
  - waivers
  - knowledge_promotion
  - next_task_or_follow_up
- Archived `progress.md` does not claim to be the active root task.
- Archive does not contain raw logs, HAR, traces, screenshots, DB dumps, dependency caches, packages, generated release assets, or large runtime files.
- `.agent-state/tasks/archive-ready/` is treated as a fallback staging area, not a formal archive.

Modes:

```text
--archive .agents/tasks/<task-id>
--all-archives
--strict-new
--legacy-warn
--format json
```

Policy:

- New archives fail in strict mode.
- Legacy archives warn unless explicitly checked with strict migration mode.
- `next_task_or_follow_up` and `status=deferred/blocked` are reference-only archive metadata; they must not become backlog, issue tracker, or active task state.
- CLI note: `--archive <task-id>` is strict by default for new archives. When inspecting old project history, pass `--legacy-warn`; use `--all-archives --legacy-warn` for migration reports.

### 2. Add `validate-run-manifest.py`

Purpose: validate normal run evidence manifests without conflating them with release source provenance.

Checks:

- `manifest.json` exists for required runs.
- Required fields:
  - run_id
  - created_at
  - command or command_ref
  - exit_code
  - status
  - summary
  - stdout_path or stdout_summary
  - stderr_path or stderr_summary
  - artifacts
  - sha256 where applicable
  - acceptance_id or scenario_id when linked to evidence
- Paths are repo-relative or under `.agent-state/runs/<run_id>/`.
- Referenced artifacts exist, unless marked `external` with reason.
- Manifest does not reference secrets, raw `.env`, private keys, DB dumps, raw HAR, or production data.

Non-goal: release artifact source validation stays in `validate-release-artifact-source.py`.

CLI policy:

```text
--strict-current
--legacy-warn
--require-existing-artifacts
--no-require-existing-artifacts
```

Legacy policy:

- Current high/release or artifact-bearing runs may be strict.
- Old run directories without top-level `manifest.json` are warning-only unless explicitly checked with `--strict-current`.
- Existing `tooling-router.py` manifests with `ids.run_id` are accepted; new manifests should prefer top-level `run_id` while keeping compatibility.
- Local artifact existence checks apply only when explicitly requested for current evidence.

### 3. Strengthen Task Archive Template

Add / update `.agents/templates/task_archive.md` to include the mandatory `summary.md` schema. The base profile must include this template; the full profile must stay in sync.

Suggested summary structure:

```markdown
# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| task_id | ... |
| status | completed / deferred / blocked |
| task_path | fast path / complex-task path / focused verification / full complex path / release gate |
| risk_tier | low / standard / high / release |
| impact_scope | ... |
| completed_at | ... |
| commit_or_push | ... |
| changed_modules | ... |
| acceptance_or_scenario_ids | ... |
| evidence_manifests | ... |
| waivers | none / ... |
| knowledge_promotion | promote / defer / none / already-promoted |
| next_task_or_follow_up | ... |

## Summary

## Key Decisions

## Evidence Index

## Knowledge Promotion

## Boundaries
```

### 4. Enhance `search-workflow-history.py`

Keep the existing allowlist-first behavior.

Add:

- `--strict-archive`: fail when archive summaries are missing.
- `--include-child-manifests`: search child manifests referenced by top-level manifests.
- filters:
  - `--task-id`
  - `--risk-tier`
  - `--impact-scope`
  - `--status`
  - `--topic`
  - `--after`
  - `--before`
- optional derived index output:

```text
--write-derived-index .agent-state/tasks/archive-index.json
```

Rules:

- Raw logs and full archived progress are not searched by default.
- Missing summaries produce diagnostics.
- Derived index is never authoritative.

### 5. Extend Knowledge Promotion

Update templates and validator behavior:

- Normalize decisions to `promote`, `defer`, `none`, `already-promoted`.
- `promote` and `defer` require source, trust level, and refresh condition.
- `defer` requires reason.
- Optional relation field:

```text
new / confirms / updates / supersedes / invalidates
```

Anti-patterns:

- Do not turn Knowledge Promotion into a task tracker.
- Reject due-date, status-flow, issue-owner, or backlog-table semantics in strict mode.

### 6. Fix Active Task Migration Heuristics

Improve active task checks:

- Compare structured active task id across three files.
- Compare structured phase/status where present.
- Do not infer external-system solely from Negative Constraints text.
- Reviewer assessment triggers should read structured Risk Tier, Impact Scope, and reviewer sections first.

## P1 Implementation

### 1. Add Behavior Evals

Add deterministic fixtures for:

- valid archive passes
- archive missing `summary.md` fails in strict mode
- archive missing one of the three files fails
- archived `progress.md` still marked active fails
- archive containing raw log or large artifact fails
- history search does not match raw-only content
- missing summary appears in diagnostics
- run manifest missing required fields fails
- manifest path escaping `.agent-state/runs/<run_id>/` fails
- knowledge promotion `defer` without reason or refresh condition fails
- knowledge promotion tracker-like table fails

### 2. Update `validator-map.md`

Add rows:

```text
Completed task archive hygiene -> validate-task-archive-hygiene.py
Run evidence manifest schema -> validate-run-manifest.py
History summary search boundary -> search-workflow-history.py + behavior eval
Knowledge promotion sweep -> validate-knowledge-promotion.py
```

### 3. Update Smoke

`verify-workflow-smoke.sh` should verify:

- new scripts exist and compile
- archive template contains `reference-only`
- search script still uses allowlisted summary/manifest paths
- validator-map includes archive and run manifest validators

### 4. Optional Migration Helper

Add a non-destructive helper only if needed:

```text
generate-task-archive-summary.py
```

Rules:

- Generates `migration-generated` summaries from existing archive three files.
- Never deletes or rewrites original archived three files.
- Never promotes facts automatically.
- Requires explicit target archive or `--all --dry-run` first.

## P2 Business Repository Migration

For each real project, run in this order:

1. Sync updated starter-pack.
2. Run archive hygiene in legacy warning mode.
3. Generate missing summaries only when authorized.
4. Generate top-level run manifests for old runs only when useful.
5. Run knowledge promotion sweep as a report.
6. Promote stable facts into `.agents/references/*` manually or with explicit confirmation.

For `~/quant`, recommended first migration:

- Generate summaries for missing task archives.
- Add top-level manifests for old run directories with durable evidence.
- Leave dependency caches and runtime data untouched, but mark them as non-evidence cache in diagnostics.
- Sweep recurring operational knowledge into references after review.

## Non-Goals

Do not implement:

- remote memory service
- vector DB as default workflow dependency
- automatic session-start memory injection
- automatic stop-time indexing
- root `memory.md`
- root `workflow-plan.json`
- root `workflow-run.json`
- root archive index
- hidden dynamic workflow runner
- second plan/progress/status source
- automatic knowledge promotion
- live LLM eval as default CI gate

## Validation Strategy

Required for implementation:

```text
python3 -m py_compile new_or_changed_python_scripts
sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh
bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
cd starter-pack/project && .agents/evals/behavior/run_behavior_evals.py
cd starter-pack/project && .agents/scripts/verify-workflow-smoke.sh
cd starter-pack/project && .agents/scripts/run-workflow-evals.sh
git diff --check
```

If full profile files change:

```text
starter-pack/scripts/apply-starter-pack.sh --profile full ...
cd <tmp-project> && .agents/scripts/verify-workflow-smoke.sh
```

## Rollout Decision

Implement this as a base starter-pack workflow refactor. Do not modify business repositories in the same commit unless the user explicitly requests sync or migration.

After base implementation lands, use `~/quant` as the first observation project because it already exposes missing summaries, uneven manifests, and knowledge promotion drift.
