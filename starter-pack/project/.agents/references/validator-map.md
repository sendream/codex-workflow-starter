# Validator Map

Last updated: 待填写
Owner: 待填写
Source of truth: project `AGENTS.md` + individual validator scripts
Refresh when: validators, gates, templates, ship-check, reviewer policy, or release-source rules change.

> This file is an index, not a new gate. It helps choose the right deterministic validator without loading every workflow detail. Each validator remains authoritative for its own fields and failure conditions.

## Use Rules
- Do not run every validator by default.
- Choose validators from the scenario table below based on `Risk Tier`, `Impact Scope`, changed files, and current phase.
- For `fast path / low`, prefer direct focused verification; run a validator only when the matching risk is present.
- For `high / release`, prefer strict modes where listed.
- If a validator fails, fix the active task evidence / packet / waiver / boundary, or record a specific waiver where the owning gate permits it.
- Raw `.agents/templates/` are placeholders; template-aware validators skip them by default unless `--check-template` is explicitly used.

## Scenario Map
| scenario | validator / command | strict mode | primary inputs | notes |
|---|---|---|---|---|
| Workflow sync / starter-pack upgrade while an active complex/high/release task continues | `.agents/scripts/validate-active-task-migration.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --format json` | use for active high/release | `task_plan.md`, `progress.md`, `findings.md` | Checks active task id consistency, phase drift, evidence, reviewer assessment, and traceability. |
| Behavior scenarios / acceptance / evidence traceability | `.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | `--strict-trigger` for high/release or behavior-contract tasks | `task_plan.md`, `progress.md` | Structural only; does not judge business correctness. |
| Workflow Trace consistency / trajectory fixtures | `.agents/scripts/validate-workflow-trace-consistency.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | high/release, workflow-rule changes, or policy-auto reviewer tasks | `task_plan.md`, `progress.md`, optional `.agent-state/runs/<run_id>/workflow-trace.json` | Checks that recorded workflow path matches existing sections/artifacts; deterministic only, no live LLM eval, no runner, no second state source. |
| Final Evidence Ledger and Verification Waivers | `.agents/scripts/validate-evidence-waivers.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | `--strict-trigger` for high/release; add `--require-existing-artifacts` for current runs that claim replayable local artifacts | `task_plan.md`, `progress.md` | Prevents evidence-free PASS and unmatched / incomplete WAIVED rows; optional artifact existence check should not be used to retroactively fail legacy archives. |
| Release artifact source provenance | `.agents/scripts/validate-release-artifact-source.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | required for release/external-system artifact builds | `task_plan.md`, `progress.md`, `.agent-state/runs/<run_id>/release-source/` | Checks clean/source-manifest/allowed-diff/blocked source modes and intended source files. |
| Reviewer assessment / policy-auto reviewer startup | `.agents/scripts/validate-reviewer-assessment.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | high/release | `task_plan.md`, `progress.md` | Checks assessment, start authority, reviewer count, preferred/start/fallback, and disposition. |
| Role reviewer packet / Agent Brief / read-only boundary | `.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/<run_id>/role-review/<role> --risk-tier high` | `--strict` or `--risk-tier high|release` | role-review packet directory | Checks required files, redaction, Agent Brief, Reviewer Policy, Output Contract, evidence index, and findings. |
| Dynamic Agent Campaign artifact | `.agents/scripts/validate-dynamic-agent-campaign.py --root . --campaign .agent-state/runs/<run_id>/multi-agent-campaign --format json` | use only when a campaign artifact exists | `.agent-state/runs/<run_id>/multi-agent-campaign/` | Structural only; checks campaign is a derived artifact, not a runner/state source; enforces reviewer count, hard budgets, external reviewer sanitizer evidence, metrics, and main disposition. |
| Review / audit finding transitions into implementation | `.agents/scripts/validate-review-authorization.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | use when review-only context shows implementation evidence | `task_plan.md`, `progress.md` | Prevents accepted findings from becoming write authorization. |
| Local workflow overlay staged / delivery cleanup / push | `.agents/scripts/validate-workflow-overlay-boundary.py --staged-only --require-local-exclude` | staged-only before commit/push | git staged diff + local excludes | Prevents AGENTS/.agents/.agent-state workflow overlay from leaking into business commits or being physically deleted by cleanup. |
| Repeated failures / tool loops / high-risk command retry | `.agents/scripts/validate-execution-loop-health.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger` | high/release or repeated failure | `task_plan.md`, `progress.md` | Checks failure signature, retry count, changed strategy, and blocker fields. |
| Knowledge Promotion rows in findings | `.agents/scripts/validate-knowledge-promotion.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --strict-trigger --format json` | high/release, known-bad, architecture, defect, failure-loop, or knowledge-bearing tasks | `task_plan.md`, `progress.md`, `findings.md` | Checks explicit promote/defer/none decision rows and source/trust/refresh metadata; does not decide whether promotion is semantically valuable. |
| Repo-local skill create/update | `.agents/scripts/validate-local-skills.py --root . --format json` | use for skill changes | `.agents/skills/` | Checks local skill naming, description, and unwanted auxiliary docs. |
| Sensitive / destructive command preflight | `.agents/scripts/sensitive-command-guard.py --strict -- <command...>` | strict for high-risk commands | shell command | Hardline-blocks irreversible patterns and warns/blocks sensitive operations. Defense-in-depth only. |
| Dirty worktree / staged push risk classification | `.agents/scripts/classify-worktree-dirty.py --staged-only --format json` | staged-only before commit/push | git worktree / index | Separates sensitive, generated, workflow-state, source/doc, and large files. |
| Tooling map selection / configured external tools | `.agents/scripts/tooling-router.py --mode plan` then `--mode run` when authorized | high/release should at least plan | `task_plan.md`, `progress.md`, `.agents/references/tooling-map.md` | The only default route for deterministic external tools; does not auto-install tools. |
| Workflow smoke / required files / low-cost consistency | `.agents/scripts/verify-workflow-smoke.sh` | after starter-pack base changes | starter-pack project files | Required after base project changes. |
| Deterministic behavior evals | `.agents/scripts/run-workflow-evals.sh` | after eval, validator, or smoke changes | eval cases + behavior runner | Covers critical positive/negative workflow behavior; no live LLM eval by default. |

## Non-Goals
- This map does not replace `ship-check`, `code_review.md`, `workflow-details.md`, or validator help output.
- This map does not make validators mandatory for fast path tasks.
- This map does not authorize writes, deployment, push, external-write, reviewer startup, or risk acceptance.
- This map does not create a second evidence ledger; validator results still belong in `progress.md` / `.agent-state/runs/<run_id>/`.
