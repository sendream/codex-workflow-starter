# Task Plan

## Active Task Snapshot
- Active task id: `20260628-skill-curator-v2`
- Current task: implement the approved report-only skill evolution curator and validation hardening.
- User request: start implementing the agreed skill evolution optimizations, following the fixed repair flow and using multi-agent review where useful.
- Current phase: validation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates starter-pack scripts, templates, docs, and evals for report-only skill governance; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Upgrade skill curator from inventory-only to report-only risk classification. | `skill-curator-report.py` emits schema_version, classifications, human_needed, auto_safe, semantic supply-chain risk, and no writes. | behavior eval |
| R2 | Add deterministic validation for curator report boundaries. | `validate-skill-curator-report.py` rejects auto-write/install/promotion, high-risk auto_safe, and missing human_needed summaries. | behavior eval |
| R3 | Strengthen repo-local skill quality checks without breaking default compatibility. | `validate-local-skills.py --strict-quality` checks trigger breadth, required safety/validation sections, references boundary, and project-specific literals. | behavior eval |
| R4 | Update templates/docs/eval map for external skill intake and skill governance. | Templates include semantic risk / permission exposure fields; validator map and case-58 cover the new workflow. | smoke / workflow eval |
| R5 | Bring starter-pack repo-local skills up to strict quality shape. | Each repo-local `SKILL.md` has `Forbidden Actions`, `Validation`, and `References Boundary` sections without becoming a second AGENTS or project fact source. | strict local skill validator |

## Scope
- In scope:
  - `docs/skill-evolution-management-plan.md`
  - `starter-pack/project/.agents/scripts/skill-curator-report.py`
  - `starter-pack/project/.agents/scripts/validate-skill-curator-report.py`
  - `starter-pack/project/.agents/scripts/validate-local-skills.py`
  - skill evolution templates, validator map, smoke/eval cases
  - repo-local `SKILL.md` quality sections
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - external skill installation
  - business project sync
  - global Codex Home changes
  - automatic skill creation / update / promotion

## Negative Constraints
- Do not turn the design into a runner or second state source.
- Do not authorize automatic skill self-update, automatic install, or automatic global promotion.
- Do not copy third-party skill content into the starter pack.
- Do not write business project facts, hosts, accounts, or deployment details into the plan.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | behavior eval | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | pass |
| R2 | behavior eval | curator report validator positive/negative cases | pass |
| R3 | behavior eval | strict-quality positive and negative fixtures | pass |
| R4 | workflow smoke/eval | `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`; `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | pass |
| R5 | strict skill quality validator | `python3 starter-pack/project/.agents/scripts/validate-local-skills.py --root starter-pack/project --strict-quality --format json` | pass |
