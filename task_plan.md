# Task Plan

## Active Task Snapshot
- Active task id: `20260615-audit-hardening-p0-p1`
- Current task: implement accepted starter-pack audit hardening for command execution, Markdown parsing, run manifests, CI pinning, and apply rollback.
- User request: use multi-agent research/review, verify each issue before fixing, implement with module-by-module checks, and run final multi-agent review.
- Current phase: completed.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect starter-pack scripts, evals, CI, and workflow overlay deployment safety. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Harden `tooling-router.py` command execution so repo-local Markdown cannot execute shell strings. | No `shell=True`; safe argv commands still run; shell metacharacter, pipe, redirect, command substitution, env assignment, newline, direct shell, `env`, `env -S`, and wrapper shell re-entry fail closed. | smoke/eval malicious tooling-map fixtures and final security reviewer pass |
| R2 | Improve Markdown table parsing reliability without replacing Markdown as the active task source of truth. | Shared parser supports escaped pipe / inline-code pipe and strict column mismatch errors; `tooling-router` uses strict registry parsing; `workflow_routing` keeps legacy routing-table compatibility. | parser assertions, smoke/eval, final review |
| R3 | Add low-tax observability fields to run manifests without making external tracing mandatory. | Manifests include optional duration/runtime/approval/block/redaction/token/cost fields with `unavailable` allowed; validator warns but does not block old fast-path evidence. | tooling-router run fixtures and run manifest validation |
| R4 | Improve CI/eval supply-chain posture without turning starter-pack into an enterprise runtime. | GitHub Actions uses pinned action SHAs and fixed Ubuntu runner; adversarial fixtures cover command/parser/rollback cases; no default live LLM eval or OTel dependency. | CI workflow diff, smoke/eval |
| R5 | Add safer starter-pack apply behavior for overwrite/hook merge operations. | Apply writes backup manifests and supports rollback for project/global files; rollback refuses tampered roots, outside targets, and `--force` outside-target masking. | behavior eval rollback fixtures and final reviewer pass |
| R6 | Use multi-agent precheck/postcheck for major modules. | Precheck findings were dispositioned; post-fix reviewers passed P0/P1 boundaries. | subagent reports |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/tooling-router.py`
  - `starter-pack/project/.agents/scripts/markdown_table.py`
  - `starter-pack/project/.agents/scripts/workflow_routing.py`
  - `starter-pack/project/.agents/scripts/validate-run-manifest.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `.github/workflows/workflow-contract.yml`
  - `starter-pack/scripts/apply-starter-pack.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - enterprise runtime, `workflowctl`, tool broker, sandbox runner
  - root canonical `workflow.state.json`
  - default reviewer-runner or live LLM eval
  - business project source changes or global Codex Home writes

## Negative Constraints
- Do not make JSON snapshots the task source of truth.
- Do not introduce new runtime dependencies for default starter-pack use.
- Do not default hooks to fail-closed in base/full profiles.
- Do not enable external reviewers or live eval by default.
- Do not overwrite business project references or tracked `.gitignore`.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | tooling-router | required/block tool command is `printf ok` | run router | command executes via argv and manifest records pass | positive | R1/R3 | smoke/eval | JSON assertions | pass |
| S2 | tooling-router | command contains shell metacharacters, command substitution, env assignment, direct shell, `env`, `env -S`, shell wrapper re-entry, or interpreter inline eval | run router | command is rejected before execution with reason code and non-zero exit | negative | R1 | smoke/eval | malicious fixtures | pass |
| S3 | tooling-router | Markdown table has escaped pipe or inline-code pipe | parse registry | cell remains intact and command selection is stable | boundary | R2 | smoke/eval | parser assertions | pass |
| S4 | tooling-router | Tool Registry table has invalid separator, missing required columns, column mismatch, or missing coverage for required classes | validate/run | strict parser and coverage gate reject instead of silently skipping config | negative | R2 | behavior eval | parser assertions | pass |
| S5 | run manifest | router run creates artifacts | validate manifest | low-tax observability fields are present or explicitly unavailable | positive | R3 | smoke/eval | manifest assertions | pass |
| S6 | apply script | `--overwrite`, hook merge, or `--global-dir` changes existing files | apply then rollback | backup manifest restores original project/global files and refuses tampered/outside rollback | positive/negative | R5 | behavior eval | temp repo check | pass |
| S7 | workflow source | module fixes complete | run validation and multi-agent review | no remaining S0/S1/S2 | boundary | R6 | subagent review | reviewer reports | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1, S2 | positive/negative | smoke/eval | safe argv pass, unsafe shell syntax/re-entry/inline eval blocked, `shell=True` absent | block | pass |
| R2 | S3, S4 | boundary/negative | behavior eval | shared parser handles escaped pipe and rejects malformed registry rows / missing coverage | block | pass |
| R3 | S5 | positive | manifest validator | observability fields are compatible and low-tax | block | pass |
| R4 | S2, S4 | negative | CI/eval diff | adversarial fixtures cover high-risk parser/execution paths | block | pass |
| R5 | S6 | positive/negative | temp repo apply fixture | backup/rollback manifest handles project/global and rejects tampering | block | pass |
| R6 | S7 | boundary | multi-agent reports | module precheck/postcheck completed | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | research/precheck | audit report, official docs, subagents | verified findings and final repair shape | R6 | subagent reports | pass | yes |
| E2 | tooling security | `tooling-router.py`, evals, smoke | removed shell execution and added malicious fixtures | R1/R4 | smoke/eval | pass | yes |
| E3 | parser reliability | shared parser + routing/tooling parser usage | centralized parser for high-impact paths | R2 | smoke/eval | pass | yes |
| E4 | observability | manifest writer/validator | added low-tax fields | R3 | smoke/eval | pass | yes |
| E5 | apply/CI safety | apply script, workflow CI | backup/rollback and CI hardening | R4/R5 | script fixture + smoke | pass | yes |
| E6 | final review | subagents | final multi-agent review | R6 | reviewer reports | pass | yes |

## Risks
- Existing project `tooling-map.md` rows that intentionally use shell composition, `env`, or wrappers must migrate to explicit scripts or future command-contracts.
- The shared Markdown parser is only first-phase integrated into high-impact paths; lower-risk validators may still use local parsers until a later cleanup.
