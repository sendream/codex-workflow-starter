# Task Plan

## Active Task Snapshot
- Active task id: `20260615-workflow-routing-parser-hardening`
- Current task: unify structured Risk Tier / Impact Scope parsing across workflow validators.
- User request: follow module-by-module flow: subagent pre-check, fix, subagent re-check, final multi-agent review.
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: shared workflow validators, smoke, and behavior evals affect every business project after starter-pack sync.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Validators must read `Risk Tier` / `Impact Scope` from structured workflow routing fields, including `## Workflow Routing`, `## Risk Tier`, `## Impact Scope`, Markdown tables, and Chinese colon syntax. | Structured `release` / `external-system` fixtures trigger the same strict behavior as existing canonical sections. | `workflow_routing.py` parser evals and validator fixtures |
| R2 | Validators must not infer high/release/external-system from enum docs, ambiguous examples, or negative prose. | Negative prose such as "not release work" and "external-system changes require extra review" does not trigger strict gates. | parser negative evals plus validator false-positive fixtures |
| R3 | All scripts that import the shared parser must install, copy, smoke-check, and overlay-check it consistently. | `workflow_routing.py` is required by overlay validator and copied in eval/smoke temp contexts. | smoke/eval and overlay fixture |
| R4 | Module fixes must be reviewed by read-only subagents before and after changes. | Subagent findings are recorded and S0/S1/S2 are fixed or explicitly dispositioned. | `findings.md` and final review output |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/workflow_routing.py`
  - validators and tooling scripts that parse risk tier or impact scope
  - smoke/eval wiring for the shared parser
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - business project sync, commit/push, global Codex Home writes
  - new workflow runtime, new memory system, or business-project-specific rules

## Negative Constraints
- Do not fall back to full-text keyword scanning for `release` or `external-system`.
- Do not make template enum lists look like active routing facts.
- Do not require fast path or low-risk tasks to run high-risk validators because of explanatory prose.
- Do not create a second task state source.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | validator | `## Workflow Routing` with `Risk Tier：release` and `Impact Scope：external-system / ...` | parse routing | risk=`release`, impact=`external-system` | positive | R1 | unit/behavior | parser fixture | pass |
| S2 | validator | template enum lists or ambiguous values such as `high / release` | parse routing | no active risk/impact inferred | negative | R2 | unit/behavior | parser fixture | pass |
| S3 | validator | negative prose mentioning release/external-system | strict-trigger validation runs | strict gate is not triggered by prose alone | negative | R2 | behavior | validator fixtures | pass |
| S4 | installed overlay | validators import `workflow_routing.py` | smoke/eval/temp install runs | helper exists in copied overlay and required-file checks | boundary | R3 | smoke/eval | command output | pass |
| S5 | maintainer | subagent finds remaining S2/S3 | fix and re-review | S0/S1/S2 are closed; S3 coverage gaps addressed | boundary | R4 | subagent review | findings/progress | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | behavior eval | parser and validators recognize structured routing | block | pass |
| R2 | S2, S3 | negative | behavior eval | enum docs, ambiguous values, and prose do not trigger strict gates | block | pass |
| R3 | S4 | boundary | smoke/eval | helper included in overlay, smoke temp dirs, and eval temp dirs | block | pass |
| R4 | S5 | boundary | subagent reports | post-fix reviewers find no S0/S1/S2 | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | parser | `workflow_routing.py` | add shared structured parser | R1/R2 | py_compile + parser eval | pass | yes |
| E2 | validators | reviewer/evidence/release/traceability/knowledge/execution/closeout/tooling scripts | replace local routing parsing with shared parser | R1/R2 | behavior eval + smoke | pass | yes |
| E3 | install/smoke | overlay validator, smoke, eval runner | include helper in required/copy checks | R3 | smoke/eval | pass | yes |
| E4 | review | read-only subagents | pre-check, post-check, fix S2/S3, recheck | R4 | subagent outputs | pass | yes |

## Risks
- `workflow_routing.py` is a new file; it is now marked intent-to-add so it appears in `git diff` before any commit.
- Root-state self-check has to stay green when these three files are edited again.
