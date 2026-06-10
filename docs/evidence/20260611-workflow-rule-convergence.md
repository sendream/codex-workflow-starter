# Evidence Summary: 20260611-workflow-rule-convergence

> Tracked evidence summary. Raw local stdout/stderr captures were written under `.agent-state/runs/20260611-workflow-rule-convergence/` during this run, but `.agent-state/` is intentionally ignored. Re-run the commands below to reproduce.

## Commands

| check | command | exit_code | result |
|---|---|---:|---|
| Python compile + behavior eval | `python3 -m py_compile starter-pack/project/.agents/scripts/validate-role-review-packet.py starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py starter-pack/project/.agents/scripts/validate-evidence-waivers.py starter-pack/project/.agents/scripts/validate-reviewer-assessment.py starter-pack/project/.agents/scripts/validate-review-authorization.py starter-pack/project/.agents/scripts/validate-knowledge-promotion.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py && (cd starter-pack/project && python3 .agents/evals/behavior/run_behavior_evals.py)` | 0 | pass |
| Shell syntax | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh && sh -n starter-pack/profiles/full/project/.agents/scripts/check-workflow-dirty.sh && bash -n starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass |
| Base smoke | `(cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh)` | 0 | pass |
| Workflow evals | `(cd starter-pack/project && bash .agents/scripts/run-workflow-evals.sh)` | 0 | pass |
| Full profile smoke | `apply-starter-pack.sh --profile full` into a temp project, then `bash .agents/scripts/verify-workflow-smoke.sh` and `bash .agents/scripts/verify-workflow-smoke-full.sh` | 0 | pass |
| Source self-check | `bash starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass; includes stale full-profile fork rejection |
| Root validators | `validate-evidence-waivers.py`, `validate-traceability.py`, `validate-workflow-trace-consistency.py`, `validate-reviewer-assessment.py`, `validate-review-authorization.py`, `validate-active-task-migration.py`, and `validate-knowledge-promotion.py` against root three files | 0 | pass |
| Clean-copy evidence check | Copy current tree excluding `.git` and `.agent-state`, then run `validate-evidence-waivers.py --strict-trigger --require-existing-artifacts` against root three files | 0 | pass |
| Whitespace | `git diff --check` | 0 | pass |

## Local Raw Captures

Local raw outputs were captured during implementation at:

```text
.agent-state/runs/20260611-workflow-rule-convergence/
```

These files are intentionally not tracked. This summary is the committed, durable evidence pointer.
