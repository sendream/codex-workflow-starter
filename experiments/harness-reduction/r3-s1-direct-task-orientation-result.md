# R3-S1 Direct Task Orientation Result

> Status: ADOPTED as a bounded R3 semantic simplification  
> Baseline: `0db5b9e8`  
> Scope: retire `G01_TASK_ROUTE` as a Runtime Gate and stop active routing through the `project-context` wrapper  
> Excluded: task-state representation, requirement/verification semantics, reviewer, release, Structural Index, hooks, installer deletion, GHB

## Result

Fast/complex orientation is now owned directly by project `AGENTS.md`. An unfamiliar module uses `context-select.py`, `context-memory.md`, and targeted project/reference/source/test reads. The wrapper Skill remains only as a 120-token-budget compatibility pointer because the current installer does not yet remove retired files from existing projects.

The change removes one active Gate selection and one conditional wrapper read without moving their prose into the always-visible root instructions:

| Probe | Baseline selected gates / conditional reads | R3-S1 | Preserved route |
|---|---:|---:|---|
| fast no-trigger | 0 / 0 | 0 / 0 | no workflow module |
| unfamiliar standard complex | 1 / 10 | 0 / 9 | routing-planning + context-memory |
| cross-package high | 5 / 10 | 4 / 9 | G04/G09/G10/G16 remain |
| known-bad history | 1 / 10 | 0 / 9 | context-memory + history query remain |

Selector estimates are advisory proxies, not measured model tokens. For the standard complex probe, initial selected context changed from 5,351 to 5,350 estimated tokens and cumulative forecast from 25,843 to 25,194. The fast probe changed from 1,760 to 1,755. Root `AGENTS.md` changed from 7,043 to 7,021 bytes; Gate Cards from 12,790 to 12,099 bytes; the compatibility Skill from 2,630 to 1,738 bytes.

## Product boundary preserved

- fast tasks still avoid workflow modules;
- complex tasks still receive the matching planning/verification/review/closeout module;
- scope, behavior, test-evidence, reviewer, and release Gates remain independently selected;
- known-bad paths remain discoverable through durable project references;
- no task-state field or implementation authorization changed.

## Verification

- new selector regression first failed against the baseline, then passed after the route change;
- local Skill metadata/digest validation passed for all four installed Skills;
- Harness modularization suite passed, including the new direct-orientation assertion;
- Base package smoke passed;
- deterministic workflow behavior suite passed;
- deleting required `case-04-unknown-module-read.md` in a temporary copy made the eval runner fail with exit `1`, proving the changed oracle remains active.

## Residual

The compatibility Skill file and the legacy `progress.md` trace row remain until installer-safe stale-file removal and task-state representation are handled. They are not active routing evidence and must not be counted as a completed physical retirement. No task-token or business-quality saving is claimed from file size alone.
