# Evidence: reviewer closeout hardening

Date: 2026-06-11

## Summary
- Split reviewer assessment intent from runtime result:
  - `Trigger decision`: `not-needed / assessment-only / preferred`
  - `Start result`: typed started / unavailable / invalid / timeout / budget outcomes
- Hardened reviewer assessment validation:
  - strict high/release/external checks reject legacy trigger outcomes
  - policy-auto is invalid outside high/release/external-system
  - started / invalid packet paths require role packet validator command/artifact and concrete packet path
- Hardened task closeout:
  - referenced role-review / legacy isolated-review packet paths are validated by `validate-role-review-packet.py`
  - missing referenced packet artifacts fail when existing artifacts are required
- Added deterministic regressions for low policy-auto misuse and missing role-review packet.

## Commands
| command | exit_code | result |
|---|---:|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/validate-reviewer-assessment.py starter-pack/project/.agents/scripts/validate-task-closeout.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass |
| `git diff --check` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-evidence-waivers.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --require-existing-artifacts --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-knowledge-promotion.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json` | 0 | pass |

## Notes
- Subagent tool availability was checked, but the current runtime tool policy only permits spawning when the user explicitly asks for subagents/delegation. This turn did not explicitly request that, so no subagent was started.
- Root strict validator results are recorded in `progress.md` after three-file sync.
