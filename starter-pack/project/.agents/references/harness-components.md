# Harness Components

Status: reference-only component registry
Runtime authority: none
Default loading: no

This file is not a gate, not a runner, not a state source, not a validator, and not delivery approval. It gives stable names to workflow harness mechanisms so validators, evals, reports, stale assumptions, and future cleanup work can point at the same component without copying the component rules.

Do not use this file to authorize reviewer startup, deploy, push, plugin or MCP enablement, global skill install, external writes, DB writes, secret access, hook changes, or workflow state changes. Fast path and ordinary standard tasks do not need to read this registry.

## Architecture Modules

Architecture module IDs describe stable harness responsibilities. They are not report recommendations and cannot be adopted, retired, or scored as mechanisms.

| architecture_id | responsibility | owner_contracts | default_loading |
|---|---|---|---|
| task-spec-routing | classify work and bind requirements to an execution path | `AGENTS.md`; `workflow/routing-planning.md` | routed only |
| context-knowledge | select bounded context and preserve project knowledge boundaries | `workflow/context-memory.md`; `context-select.py` | routed only |
| capability-execution | expose safe tools, skills, hooks, and structural queries | `workflow/tooling-safety.md`; `tooling-map.md` | explicit or routed |
| lifecycle-recovery | maintain active-task continuity, failure recovery, archive, and closeout | `workflow/lifecycle-recovery.md` | phase-routed |
| observation-evidence | capture run observations and replayable evidence without becoming task state | `workflow/verification-evidence.md`; `validate-run-manifest.py` | evidence-producing tasks |
| verification-eval | check behavior, contracts, regressions, and evidence claims | `validator-map.md`; workflow eval scripts | routed validation |
| governance-human | enforce authorization boundaries and surface bounded human decisions | `workflow/reviewer-governance.md`; human-decision appendix | risk-routed |
| evolution-experiment | evaluate, pilot, adopt, narrow, roll back, or reject harness changes | `workflow/evolution-experiments.md`; `workflow-value-report.py` | explicit experiment only |

## Mechanism Registry

| component_id | status | owner_files | gate_or_alias | validators_or_reports | eval_cases | boundary | value_signal | retirement_signal |
|---|---|---|---|---|---|---|---|---|
| evidence-governance | active | `AGENTS.md`; `workflow/verification-evidence.md`; `progress.md`; `validate-evidence-waivers.py` | Final Evidence Ledger / Verification Waivers | `validate-evidence-waivers.py`; `workflow-value-report.py` | case-24; case-48; behavior evidence fixtures | evidence artifact only; not task state | PASS/WAIVED claims bind to replayable evidence or explicit waiver | repeated low-risk tasks show ledger cost with no missed evidence reduction |
| release-provenance | active | `AGENTS.md`; `workflow/verification-evidence.md`; `validate-release-artifact-source.py`; release appendices | G18_RELEASE_SOURCE | `validate-release-artifact-source.py`; `workflow-value-report.py` | case-37; release-source behavior fixtures | provenance artifact only; not delivery approval | release artifacts bind to intended source files, source manifest, and artifact hash | clean-source/current-cohort evidence proves simpler path has no provenance loss |
| task-closeout | active | `AGENTS.md`; `workflow/lifecycle-recovery.md`; `validate-task-closeout.py`; `validate-post-commit-closeout.py` | G21_TASK_CLOSEOUT / post-submit closeout | `validate-task-closeout.py`; `validate-post-commit-closeout.py`; `workflow-value-report.py` | case-52; closeout behavior fixtures | closeout check only; not new work authorization | completed/submitted task has bounded next action and no stale handoff | closeout repeatedly adds no safety signal for a task class |
| role-reviewer | active | `AGENTS.md`; `workflow/reviewer-governance.md`; `code_review.md`; `role-review-packet.md` | G16_ROLE_REVIEWER / Policy-Auto | `validate-reviewer-assessment.py`; `validate-role-review-packet.py`; `validate-task-closeout.py`; `workflow-value-report.py` | case-35; case-39; case-47 | read-only challenge; not implementation authorization | accepted findings or risk reductions exceed reviewer flow tax | high/release cohort shows low accepted finding rate and high incompletion |
| dynamic-agent-campaign | optional | `workflow/reviewer-governance.md`; `validate-dynamic-agent-campaign.py`; campaign templates | dynamic multi-reviewer campaign | `validate-dynamic-agent-campaign.py`; `workflow-value-report.py` | case-49; campaign behavior fixtures | derived campaign artifact only; not runner/state source | multi-reviewer campaign changes main plan or catches severe issue | campaign metrics show repeated low value or excessive cost |
| structural-index | explicit-trial | `AGENTS.md`; `workflow/tooling-safety.md`; `project-conventions.md`; `tooling-map.md` | G14_STRUCTURAL_INDEX / CodeGraph / Graphify | `validate-workflow-trace-consistency.py`; `workflow-value-report.py` | case-31; case-57 | read-only query or explicit trial; not automatic index/watch | query changes decision, finds tests/files, or prevents wrong edit | repeated empty/false-negative outputs or costly refresh without decision change |
| skill-governance | active | `validate-local-skills.py`; `skill-curator-report.py`; `validate-skill-curator-report.py`; skill references | skill evolution / curator | `validate-local-skills.py`; `skill-curator-report.py`; `validate-skill-curator-report.py`; `workflow-value-report.py` | case-21; case-36; case-58 | report-only unless explicit user approval; no auto install/update/globalize | observed skill utility, reduced misses, low negative transfer | stale/false-trigger/maintenance signals outweigh observed use |
| archive-memory | active | `.agents/tasks/README.md`; `create-task-archive.py`; `validate-task-archive-hygiene.py`; `search-workflow-history.py` | summary-first archive / manifest-first history | `validate-task-archive-hygiene.py`; `validate-run-manifest.py`; `search-workflow-history.py`; `workflow-value-report.py` | case-50; archive behavior fixtures | completed-task archive and derived search only; not active task state | history can be recovered through summary/manifests without raw-log reads | archives repeatedly add noise without retrieval or recovery value |

## Signal Classes

Signal classes calibrate mechanisms; they are not adoptable components and cannot be used as workflow attribution targets.

| signal_id | signal_class | owner_files | boundary |
|---|---|---|---|
| flow-tax | cost | `workflow-value-report.py`; `workflow/evolution-experiments.md`; `validator-map.md` | report-only calibration signal; not a gate, task state, or delivery approval |

## Rules

- Add a new component only when at least two workflow surfaces need a shared ID.
- Keep detailed rules in owner files; this registry only links to them.
- Public benchmarks, advisory catalogs, visible behavior fixtures, and smoke checks are not held-out evidence.
- Unknown `component_id` values in workflow-source attribution are handled by explicit workflow-source validators or evals; this registry only lists stable component IDs.
