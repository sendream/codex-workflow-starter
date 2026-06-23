# Task Plan

## Active Task Snapshot
- Active task id: `20260622-source-root-typed-evidence-hardening`
- Current task: harden workflow closeout around source-root boundaries, typed evidence references, release-source drift checks, Structural Index / CodeGraph confidence, and active slice rollover.
- User request: implement the agreed repair plan after multi-agent review of recurring archive / manifest / source-root / evidence-governance failures.
- Current phase: validation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates starter-pack templates, workflow references, closeout / release validators, shared routing helpers, smoke, and behavior evals. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Workflow closeout must distinguish real source roots from runtime/generated/archive directories. | Templates and project conventions expose Source Root Registry / Source Roots touched; strict closeout rejects missing or invalid source-root closeout where required. | smoke + behavior eval |
| R2 | Evidence identifiers must be typed so commit refs, source-file refs, waivers, and run manifests are not conflated. | Closeout validator rejects commit refs masquerading as `run_id`, and command PASS evidence still needs a real run manifest where required. | behavior eval |
| R3 | Release-source packets must separate current-worktree validation from historical packet audit. | Default validation detects current source drift; `--historical-packet` only relaxes current-worktree comparison, not packet self-consistency. | behavior eval |
| R4 | Structural Index / Graphify / CodeGraph output must remain candidate evidence until confirmed by source or tests. | Templates and docs require root-bound query plans, per-root freshness, and source confidence; index-only output cannot shrink verification or final-pass release evidence. | smoke |
| R5 | Long tasks need a lightweight active slice / rollover boundary without a new runner or second state source. | `progress.md` template exposes active slice and rollover fields; docs describe rollover as state hygiene, not runtime orchestration. | smoke + diff review |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | main Codex closing a task | project root is not a git worktree or multiple roots are touched | strict closeout runs | missing `Source Roots / Repos Touched` is rejected | negative | R1 | validator | behavior eval | pass |
| S2 | closeout validator | a commit ref is written as a run id | strict closeout runs | typed/non-run evidence ref is rejected as a run manifest | negative | R2 | validator | behavior eval | pass |
| S3 | release reviewer | source file changed after release-source packet capture | release-source validator runs in default mode | current-worktree drift is rejected | negative | R3 | validator | behavior eval | pass |
| S4 | archived release audit | archived packet is no longer checked against current worktree | release-source validator runs with `--historical-packet` | packet schema/self-consistency is still validated | boundary | R3 | validator | behavior eval | pass |
| S5 | developer using CodeGraph / Structural Index | index result is stale or index-only | task planning / closeout uses it | result is treated as candidate, not final evidence | boundary | R4 | smoke | template assertion | pass |
| S6 | long-running task | active slice is too broad or stale | progress is resumed | rollover state is visible and can trigger a clean next active slice | boundary | R5 | smoke | template assertion | pass |

## Affected Source Roots
| root_id | repo_id | source_root | reason | structural_index_provider | evidence expectation |
|---|---|---|---|---|---|
| workflow-source | codex-workflow-starter | `.` | workflow source and starter-pack files updated | not-needed | local validation commands and diff review |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 | S1 | negative | behavior eval / smoke | source-root closeout section and invalid/missing-root fixtures | independent-fixture | block | local eval output |
| R2 | S2 | negative | behavior eval | typed non-run ref cannot satisfy run manifest evidence | independent-fixture | block | local eval output |
| R3 | S3,S4 | negative / boundary | behavior eval | release-source drift fails by default; historical packet mode remains schema/self-consistency only | independent-fixture | block | local eval output |
| R4 | S5 | boundary | smoke / diff | Structural Index query plan, source confidence ladder, per-root CodeGraph freshness docs | template assertion | block | local smoke output |
| R5 | S6 | boundary | smoke / diff | progress template has active slice / rollover fields and docs define rollover semantics | template assertion | block | local smoke output |

## Scope
- In scope:
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/references/project-conventions.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/scripts/workflow_routing.py`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-release-artifact-source.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-57-source-roots-and-typed-evidence.md`
  - root three files
- Out of scope:
  - business project sync
  - default dynamic workflow runner
  - automatic CodeGraph / Graphify rebuild or watch hooks
  - full migration of every legacy Markdown table parser
  - release/deploy execution

## Negative Constraints
- Do not create a new workflow state source, root workflow JSON, runner, memory DB, or campaign runtime.
- Do not treat Structural Index / Graphify / CodeGraph output as final evidence without source/test confirmation.
- Do not let archived release packets silently validate against the current worktree unless explicitly requested.
- Do not make fast path tasks fill source-root / rollover sections unless a trigger is present.

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | templates/docs | task_plan / progress / project-conventions / workflow-details / validator-map | add source-root, typed evidence, Structural Index confidence, rollover guidance | R1,R2,R4,R5 | smoke | done |
| E2 | validators | workflow_routing / validate-task-closeout / validate-release-artifact-source | add source-root parsing, typed evidence parsing, strict closeout, release drift / historical packet mode | R1-R3 | py_compile + eval | done |
| E3 | eval/smoke | behavior runner / case-57 / smoke / eval registry | add deterministic negative and boundary fixtures | R1-R5 | eval + smoke | done |
| E4 | root state | root three files | switch active task and preserve concise handoff | handoff | diff check | in_progress |

## Risks
- The closeout validator now covers source-root closeout and typed evidence refs, but some lower-impact validators still use local Markdown table parsing and should migrate gradually.
- Historical release packet mode is intentionally narrow; using it for current release readiness would be a workflow misuse.
- CodeGraph / Structural Index pilot benefits still need real-project observation before being promoted beyond candidate-evidence policy.
