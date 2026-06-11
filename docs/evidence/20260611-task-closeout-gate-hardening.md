# Evidence: 20260611 Task Closeout Gate Hardening

## Scope
- Active task id: `20260611-task-closeout-gate-hardening`
- Repository: `/home/lsy/code/codex-workflow`
- Scope: starter-pack base workflow validators, evals, smoke, templates, references, ship-check, and root three-file handoff.
- Business project sync: not requested and not performed.

## Multi-Agent Review
| reviewer | focus | verdict | disposition |
|---|---|---|---|
| Volta | validator / eval completeness | blocking finding on artifact-only run evidence bypassing manifest validation | accepted and fixed |
| Pasteur | archive / manifest / context hygiene | S1 manifest-first bypass; S2 release artifact signal too broad; S2 weak fixture sha256 | accepted and fixed |
| Hume | workflow architecture / process tax | S2 release artifact over-trigger; S2 missing low-risk fixture; S3 `task_closeout=waived` ambiguity | accepted and fixed |

## Commands
| command | exit_code | result |
|---|---:|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/validate-task-closeout.py starter-pack/project/.agents/scripts/validate-run-manifest.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass |
| `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass |
| `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass |
| `(cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh)` | 0 | pass |
| `(cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh)` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-evidence-waivers.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --require-existing-artifacts --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-knowledge-promotion.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --strict-trigger --format json` | 0 | pass |
| `python3 starter-pack/project/.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json` | 0 | pass |
| `git diff --check` | 0 | pass |

## Regression Coverage Added
| check | evidence |
|---|---|
| valid high-risk closeout with manifest evidence passes | Python behavior eval |
| ordinary evidence artifact does not trigger release artifact source gate | Python behavior eval |
| low-risk task does not force full closeout bundle | Python behavior eval |
| missing high-risk Final Evidence Ledger fails | Python behavior eval |
| unresolved `BLOCKED` ledger row fails closeout | Python behavior eval |
| explicit run manifest reference without manifest fails | Python behavior eval |
| artifact-only run evidence without manifest fails | Python behavior eval |

## Final Notes
- `validate-task-closeout.py` only orchestrates existing deterministic validators.
- It does not create a runner, start reviewers, write task state, or create a second state source.
- Release artifact detection now follows release-source semantics: ordinary evidence artifacts are not release artifacts.
- `validate-run-manifest.py --strict-current` now requires `sha256` to be a 64-hex digest or a non-empty map of 64-hex digests.
