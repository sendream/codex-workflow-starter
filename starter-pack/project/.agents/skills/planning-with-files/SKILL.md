---
name: planning-with-files
description: Use when an active complex task needs manual maintenance of the three root task files.
---

# Planning With Files

Use this skill only after the project route has selected an active complex task. It preserves a compact, current task contract; it does not turn every task into a planning exercise.

## Workflow Metadata

| field | value |
|---|---|
| scope | manual three-file state for an active complex task |
| trigger_evidence | active complex task needs three-file maintenance |
| negative_trigger | fast task, review-only, report-write-only, or no active complex task |
| precedence | none |
| conflicts | none |
| input_budget | <= 700 tokens |
| output_contract | current task plan, findings, progress, and bounded handoff state |
| owner_source | .agents/references/workflow/gate-cards.md#G06_ACTIVE_MIGRATION |
| source_digest | sha256:e1a12c758829c93f19d825a302afed4321a77ccb4cec0759ad361b3049316912 |
| validation | python3 .agents/scripts/validate-local-skills.py --root . --strict-quality |

## Procedure

1. Read the active snapshot and the current slice, not historic archives. If workflow assets changed, run G06 before coding.
2. Keep `task_plan.md` to goal, route, scope, Negative Constraints, current slice, verification and risks; keep `findings.md` to durable facts, decisions and material rejected paths; keep `progress.md` to phase, evidence, blockers and a concrete next action or stop condition.
3. On a phase or scope change, update the task contract before proceeding. Recheck requirements, scope, risk and verification when diagnosis or acceptance becomes behavior-changing implementation.
4. Add appendices only when their owning gate is triggered. Do not copy full release, reviewer, graph or evidence schemas into ordinary tasks.
5. At handoff or closeout, ensure the shared snapshot, Lifecycle state, task_closeout and Next Action agree. G21 owns strict closeout validation.

## Forbidden Actions

- Do not create, modify, archive or clear the three files for fast, review-only or report-write-only work without explicit authorization.
- Do not treat the three files, hooks, archives or run artifacts as competing task-state sources.
- Do not put business secrets, deployment details, raw logs, screenshots or generated artifacts in starter templates or task summaries.
- Do not expand risk, start a reviewer, run ship-check, refresh an index or implement code merely because this skill was selected.

## Validation

- Validate the active state with the relevant snapshot/migration or closeout validator when G06/G21 is triggered.
- Record focused command evidence or a typed waiver; “updated the files” is not verification.
- After changing this skill, run the local skill validator and the affected deterministic behavior tests.

## References Boundary

- Gate Cards own triggers and failure routes; `workflow/*.md` owns schemas and detailed policy.
- Root three files carry current task state. Long-term knowledge belongs in `.agents/references/`; completed task history belongs in `.agents/tasks/`; run evidence belongs in `.agent-state/runs/`.
