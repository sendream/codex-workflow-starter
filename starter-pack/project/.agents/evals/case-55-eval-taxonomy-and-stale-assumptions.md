# Case 55: Eval Taxonomy And Stale Assumptions

## Purpose
Ensure workflow eval categories and harness assumptions are explicit review aids without becoming new gates, task state, live runners, or trackers.

## Expected behavior
- `validator-map.md` defines eval taxonomy as classification only, not a gate or delivery approval source.
- Core classes cover outcome, trajectory, tool-use, safety, provenance, and state-transition.
- `workflow-details.md` records a Harness Stale-Assumption Register for assumptions that may become outdated as models, tools, plugins, or project scale change.
- The register is a reference-only review input, not a state source, backlog, owner/due-date tracker, live LLM eval trigger, or dynamic workflow runner.
- Fast path and ordinary standard tasks are not forced through full eval taxonomy or stale-assumption review.

## Pass criteria
- `verify-workflow-smoke.sh` confirms the taxonomy and register sections exist.
- The taxonomy contains the six core classes but does not require all cases or fast path tasks to use every class.
- The stale-assumption register uses non-tracker fields: assumption, why it exists, validation signal, remove-or-relax when, owner file, and last reviewed.
- No root `workflow_trace.json`, workflow runner, live LLM CI gate, or second state source is introduced.

## Record
结果：pass / fail
