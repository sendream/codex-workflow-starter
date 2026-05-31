# Progress

## Current Status
- Active task id: `20260531-agent-harness-etclovg-hardening`
- Task: harden workflow harness boundaries identified by ETCLOVG / Agent Harness review.
- Status: completed.
- Current phase: validated.
- Last updated: 2026-06-01.

> Active task hard rule: `task_plan.md`、`progress.md`、`findings.md` 的 active task id 必须一致；不一致时不得继续 coding、deploy 或 ship-check。

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving optimization |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack files and root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Reboot Check
| item | answer |
|---|---|
| 当前在哪个阶段？ | validation complete |
| 当前目标是什么？ | close workflow harness defects: approval boundary, sensitive hook path, release/evidence validators, overlay boundary, active task id |
| 当前范围 / 禁止项是什么？ | only codex-workflow starter/root files; no business repo, Codex Home, deploy, commit, push |
| 已经学到什么？ | several controls existed but needed deterministic enforcement or fixture alignment |
| 已经完成什么？ | scripts/templates/docs/evals/smoke/root three files updated |
| 下一步是什么？ | user review / optional commit if requested |
| 下一步验证是什么？ | not-needed unless more edits are requested |

## Workflow Trace
| step | status | evidence |
|---|---|---|
| review findings triage | completed | accepted P0/P1 fixes; skipped runtime/memory expansion |
| implementation | completed | router, sensitive guard, hook dispatch, evidence/release/overlay/active-id validators updated |
| eval fixture alignment | completed | active task and overlay fixtures updated for stricter validators |
| validation | completed | py_compile, shell syntax, sensitive CLI, Python behavior runner, base smoke, workflow eval, full profile smoke in temp git repo, root validators, starter contract, diff whitespace passed |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| tool execution boundary | `tooling-router.py`, `tooling-map.md`, `run-workflow-evals.sh` | updated | high-permission fields imply approval-required even if registry forgot `Approval: required` |
| sensitive command boundary | `sensitive-command-guard.py`, full `hook-dispatch.sh`, `validator-map.md` | updated | manual CLI mode works; pre-bash no longer loses guard behind hook lock |
| release/evidence validators | `validate-release-artifact-source.py`, `validate-evidence-waivers.py` | updated | artifact signal strict trigger and stronger PASS evidence |
| active task / overlay | `validate-active-task-migration.py`, `validate-workflow-overlay-boundary.py`, templates, `.rgignore` | updated | active task id prioritized; required overlay files and sensitive ignore patterns expanded |
| behavior wording | `AGENTS.md`, `workflow-details.md`, planning / requirements skills, README | updated | behavior contract trigger stays complex-task scoped |
| behavior eval fixtures | shell runner + Python behavior runner | updated | new negative fixtures and stricter overlay/active fixtures |
| root three files | `task_plan.md`, `findings.md`, `progress.md` | updated | active task switched to current harness hardening |

## Validation
| check | result | command | exit code | artifact / log |
|---|---|---|---|---|
| python syntax | PASS | `python3 -m py_compile starter-pack/project/.agents/scripts/tooling-router.py starter-pack/project/.agents/scripts/sensitive-command-guard.py starter-pack/project/.agents/scripts/validate-active-task-migration.py starter-pack/project/.agents/scripts/validate-evidence-waivers.py starter-pack/project/.agents/scripts/validate-release-artifact-source.py starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | manual note: py_compile output empty |
| shell syntax | PASS | `sh -n starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh && sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | manual note: shell syntax output empty |
| sensitive guard CLI | PASS | `python3 starter-pack/project/.agents/scripts/sensitive-command-guard.py --strict -- 'rm -rf /'` and hook stdin compatibility command | 0 | manual note: both returned hardline block JSON |
| Python behavior runner | PASS | `PYTHONDONTWRITEBYTECODE=1 python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | manual note: all behavior eval checks passed, including generic artifact non-trigger, ordinary evidence zip non-trigger, weak PASS artifact rejection, high-permission approval matrix including remote, Task ID-only rejection, and `--root --strict` CLI order |
| base smoke | PASS | `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | manual note: `Smoke passed` |
| workflow evals | PASS | `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | manual note: `Workflow evals passed` |
| full profile smoke | PASS | `apply-starter-pack.sh --profile full --merge-hooks` into temp git repo, `git init`, then `verify-workflow-smoke.sh` | 0 | manual note: `Smoke passed` |
| root active migration | PASS | `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --format json` | 0 | manual note: status pass |
| root evidence / traceability / reviewer validators | PASS | `validate-evidence-waivers.py --strict-trigger`; `validate-traceability.py --strict-trigger`; `validate-reviewer-assessment.py --strict-trigger` | 0 | manual note: all returned status pass with 7 scenario / matrix / ledger rows |
| starter contract | PASS | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | 0 | manual note: `Starter pack contract passed` |
| diff whitespace | PASS | `git diff --check` | 0 | manual note: no whitespace errors |

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| AHE-A1 tooling approval boundary | AHE-S1 | PASS | manual note: workflow eval and Python behavior matrix passed | PASS | manual note: not-persisted terminal output | repo-write / external-write / internet / remote / ci approval omissions did not execute |
| AHE-A2 sensitive guard paths | AHE-S2 | PASS | manual note: strict CLI, `--root --strict` CLI, base smoke, and full smoke passed | PASS | manual note: not-persisted terminal output | hook and manual modes covered |
| AHE-A3 release-source strict trigger | AHE-S3 | PASS | manual note: explicit dist package fixture failed strict trigger | PASS | manual note: not-persisted terminal output | closes self-reported not-needed bypass |
| AHE-A3 generic artifact false-positive guard | AHE-S6 | PASS | manual note: generic artifact wording and ordinary evidence zip did not trigger release-source gate | PASS | manual note: not-persisted terminal output | protects evidence bundles from release flow tax |
| AHE-A4 evidence strength | AHE-S4 | PASS | manual note: weak PASS fixtures rejected | PASS | manual note: not-persisted terminal output | command-only and weak artifact evidence rejected |
| AHE-A5 overlay/search boundary | AHE-S5 | PASS | manual note: overlay fixture and smoke ignore checks passed | PASS | manual note: not-persisted terminal output | required overlay and ignore scope updated |
| AHE-A6 active id consistency | AHE-S7 | PASS | manual note: active migration fixture, Task ID-only negative fixture, and root validator passed | PASS | manual note: not-persisted terminal output | active task id is canonical |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow governance edit; prior multi-perspective review already produced findings; deterministic smoke/eval coverage is primary evidence |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | deterministic smoke/eval validators |

## Handoff
- 当前阶段：completed.
- 已完成：Agent Harness/ETCLOVG hardening and validation.
- 正在做：none.
- 下一步：user review / optional commit if requested.
- 必须先读的文件：`task_plan.md`, `findings.md`, `progress.md`.
- 继续前重述：active task id `20260531-agent-harness-etclovg-hardening`; goal is harness boundary hardening; scope is starter workflow files only; forbidden items are business repos, Codex Home, deploy, commit, push.
- 当前最大风险：no blocking risk; validation output is terminal-only, not persisted into `.agent-state`, and is recorded as manual evidence.
