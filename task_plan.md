# Task Plan

## Active Task Snapshot
- Active task id: `20260705-workflow-sync-audit`
- Current task: add a read-only sync audit so workflow issues found in real projects can be separated from already-fixed-but-not-yet-synced starter-pack drift.
- User request: proceed with the next repair/optimization, follow the established repair process, and avoid repeatedly fixing issues that the latest workflow already fixed but business projects have not synced yet.
- Current phase: completed.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Adds a starter-pack source-level audit helper, README guidance, contract coverage, and root three-file state. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Detect unsynced workflow-controlled files before judging mechanism quality. | A read-only script reports missing / changed starter-pack files for selected profiles without copying or writing. | contract; sample project audit |
| R2 | Separate current hook risks from historical hook failures. | Audit identifies git-root hooks on non-Git targets and optional external Superpowers `CLAUDE_PLUGIN_ROOT` hook risk, while leaving current valid project hooks alone. | contract; kxslyy_2 sample audit |
| R3 | Avoid treating old run/archive debt as the same as current sync failure. | Referenced run manifest and archive summary gaps are reported as diagnostics/warnings, not automatic strict sync blockers. | sample project audit |
| R4 | Include Source Root / Structural Index drift because CodeGraph pilot issues recur in real projects. | Audit reports Source Root Registry problems and dirty `.codegraph` / Graphify / CodeGraph directories under child Git roots. | kxxwpt and kxslyy_2 sample audit |
| R5 | Keep the new capability low-tax and non-runtime. | Script is report-only, not a runner, not a state source, does not scan business source contents, and does not modify Codex Home or projects. | script review; contract |

## Scope
- In scope:
  - `starter-pack/scripts/workflow-sync-audit.py`
  - contract coverage for unsynced non-Git target and external hook env risk
  - README guidance for running the audit before / after sync
  - root three-file update
  - targeted real-project read-only samples for `kxxwpt` and `kxslyy_2`
- Out of scope:
  - syncing business projects
  - modifying `/home/lsy/.codex` or Superpowers plugin files
  - repairing business project Source Root Registry rows
  - generating missing legacy run manifests or archive summaries
  - changing starter-pack apply semantics

## Negative Constraints
- Do not let this script become a hidden sync runner, installer, hook fixer, or second state source.
- Do not scan business source file contents for product logic.
- Do not mark all historical missing run manifests as current workflow regressions.
- Do not claim a business project is up to date unless the audit and sync command were actually run against it.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | contract + sample audit | `verify-starter-pack-contract.sh`; `workflow-sync-audit.py --project-dir /home/lsy/kxxwpt --profile full` | pass |
| R2 | contract + sample audit | synthetic non-Git hook fixture; `--codex-home /home/lsy/.codex` sample | pass |
| R3 | sample audit | referenced run gaps appear as warnings / diagnostics | pass |
| R4 | sample audit | kxxwpt CodeGraph dirty issue and kxslyy_2 Source Root issue are reported | pass |
| R5 | syntax / diff / script review | `py_compile`, contract checks, source review | pass |
