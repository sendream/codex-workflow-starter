# Task Plan

## Active Task Snapshot
- Current task: `20260527-clarification-slice-hygiene`
- User request: absorb useful workflow lessons from `~/taobao`, after Graphify-assisted duplicate check.
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: changes project workflow templates, skills, references, smoke checks, and ignore boundaries.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| CSH-A1 | Add lightweight clarification-first guidance for unclear requirements. | AGENTS, workflow-details, requirements-to-plan, and task_plan template require optionized blocking questions with recommended defaults. | smoke / grep |
| CSH-A2 | Add long-plan and checkbox hygiene without creating a second state source. | planning-with-files and task_plan template mark long/code-heavy/unchecked plans as reference-only scaffold unless maintained. | smoke / grep |
| CSH-A3 | Add manual validation artifact support for UI/browser/extension tasks. | progress template and ship-check include Manual Validation Checklist. | smoke / grep |
| CSH-A4 | Track accepted review findings through hardening evidence. | progress template, code_review, and ship-check include Review Finding Closure Map. | smoke / grep |
| CSH-A5 | Keep Graphify output out of default Git tracking and context. | root and starter ignore nested graphify-out. | git status / smoke |
| CSH-A6 | Clean up ship-check workflow numbering. | ship-check uses Core Workflow / Release Extension sections instead of duplicate numeric steps. | smoke / grep |

## Clarification Check
| item | value |
|---|---|
| Requirement clarity | clear |
| Blocking questions asked | not-needed |
| Options provided | not-needed |
| Recommended defaults marked | not-needed |
| User answers captured | yes |
| Assumptions accepted | not-needed |
| Impact on scope / acceptance | user accepted the optimization list before implementation |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| CSH-S1 | main Codex receives vague product request | missing output shape / acceptance | prepares plan | asks 1-3 optionized questions before coding | no open-ended-only clarification | CSH-A1 | docs/smoke | grep | pass |
| CSH-S2 | long generated implementation plan exists | checkboxes not maintained | task resumes later | plan is marked reference-only scaffold or current state is summarized elsewhere | unchecked plan mistaken for active state | CSH-A2 | docs/smoke | grep | pass |
| CSH-S3 | browser extension / UI task needs manual checks | automated tests are insufficient | ship-check runs | manual checklist rows capture step status and evidence | manual checklist remains only README text | CSH-A3 | docs/smoke | grep | pass |
| CSH-S4 | review finding is accepted and fixed | hardening commit exists | reviewer/auditor checks closure | finding maps to fix evidence and verification evidence | hardening commit cannot be traced to finding | CSH-A4 | docs/smoke | grep | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| CSH-A1 clarification rules | CSH-S1 | smoke | base smoke requires Clarification Check / optionized wording | block | pass: `verify-workflow-smoke.sh` |
| CSH-A2 long plan / checkbox hygiene | CSH-S2 | smoke | base smoke requires Plan hygiene and Checkbox hygiene wording | block | pass: `verify-workflow-smoke.sh` |
| CSH-A3 manual validation artifact | CSH-S3 | smoke | base smoke requires Manual Validation Checklist in template / ship-check | block | pass: `verify-workflow-smoke.sh` |
| CSH-A4 review closure mapping | CSH-S4 | smoke | base smoke requires Review Finding Closure Map | block | pass: `verify-workflow-smoke.sh` |
| CSH-A5 graphify ignore | CSH-S2 | smoke / full apply guard | `.gitignore` contains nested graphify-out and generated graphify output is not copied by starter apply | block | pass: smoke + full profile apply guard |
| CSH-A6 ship-check numbering | CSH-S3 | smoke | ship-check has Core Workflow / Release Extension | block | pass: `verify-workflow-smoke.sh` |

## Negative Constraints
- Do not add a new mandatory validator or gate.
- Do not force fast path / low tasks into full templates.
- Do not make all tasks TDD, multi-agent, or Graphify-backed.
- Do not modify business projects, Codex Home, deploy targets, or external systems.
- Do not commit or push unless explicitly requested.

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving the optimization |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack files and root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance edit with deterministic smoke/eval coverage; no release artifact, production system, auth/DB, or business code write.
- Fallback: local smoke / eval checks.
