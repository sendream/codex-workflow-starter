# HarnessX-Inspired Component Decoupling Plan

Status: design plan / not runtime rule
Date: 2026-07-03
Scope: `codex-workflow-starter` source repository and future starter-pack changes

> This document is a design and implementation plan for the workflow source repository. It is not a project runtime rule, not a second state source, not a workflow runner, not a live eval profile, and not an authorization mechanism.
> Apply it only by changing starter-pack references, templates, validators, smoke checks, and evals in focused implementation slices.

## Executive Decision

The workflow should absorb the useful part of HarnessX: componentized harness boundaries, change manifests, variant isolation, trace summaries, and reward-hacking checks.

The workflow should not absorb the risky part of HarnessX: automatic evolvers, processor runtimes, automatic variant routing, shared replay buffers, model training bridges, scalar reward optimization, or default live LLM evaluation.

Final direction:

```text
single main Codex
+ static harness component registry
+ component-linked workflow value signals
+ component-aware stale assumptions
+ existing Changed Files Manifest / run manifest reuse
+ reward-hacking / verifier-gaming guard
+ held-out boundary metadata
- default HarnessX runtime
- automatic AEGIS-style self-evolver
- root workflow-state JSON
- extra task state source
- default live LLM eval / external judge
```

The change should be conservative:

- Preserve the current `AGENTS.md` gate registry as the top-level routing authority.
- Preserve root three files as the active task state.
- Preserve `.agent-state/runs/` as derived run evidence.
- Preserve `.agents/tasks/` as completed task archive.
- Preserve `.agents/references/` as long-term reference and registry layer.
- Preserve fast path behavior: no registry read, no change manifest, no heavy validator by default.

## Why This Is Needed

The current workflow is already a strong repo-local harness:

- `starter-pack/project/AGENTS.md` defines gate IDs, task routing, risk tiers, review boundaries, push boundaries, and closeout.
- `workflow-details.md` expands already-triggered gates.
- `validator-map.md` indexes validators and report-only tools.
- core templates plus appendices keep ordinary tasks lighter.
- deterministic validators and behavior evals guard release source, evidence, reviewer packets, trace consistency, closeout, archive hygiene, skill governance, and workflow overlay.
- report-only tools such as `workflow-value-report.py`, `harness-benchmark-report.py`, `skill-curator-report.py`, and `runtime-skill-surface-report.py` already avoid becoming default gates.

The remaining problem is not lack of mechanism. It is that mechanisms are distributed across multiple naming systems:

```text
AGENTS.md Gate ID
workflow-details.md headings
validator-map rows
workflow-value-report.py MECHANISM_IDS
eval case numbers
template section names
skill/report names
stale-assumption rows
```

This makes it hard to answer:

```text
Which component owns this behavior?
Which validator protects it?
Which eval proves it?
Which template section records it?
Which report measures its value?
When can it be narrowed, relaxed, or retired?
```

HarnessX is useful here because it treats a harness as a set of typed, composable, replaceable components. We should translate that idea into a static registry and change-review discipline, not into a runtime.

## Research Summary

### HarnessX

HarnessX proposes typed harness primitives, a substitution algebra, and a trace-driven AEGIS evolution loop with Digester, Planner, Evolver, Critic, deterministic gates, and optional variant isolation.

Useful ideas:

- typed harness components;
- component-level replacement boundaries;
- change manifest;
- trace digester;
- critic separated from deterministic gate;
- variant isolation to prevent one task family from breaking another;
- explicit reward-hacking and forgetting risks.

Rejected ideas:

- automatic self-evolver that edits the workflow;
- automatic processor runtime inside starter-pack;
- automatic variant routing;
- replay buffer / GRPO / model training bridge;
- scalar reward maximization as the workflow objective;
- raw trace lake as a default artifact.

### Official And Industry Practice

External research converges on the same conservative direction:

| source | useful principle | local decision |
|---|---|---|
| OpenAI agent evals | Use traces, datasets, graders, and eval runs to diagnose workflow-level behavior. | Keep deterministic trajectory/evidence checks first; live eval remains explicit experiment only. |
| Anthropic Building Effective Agents | Start simple; use composable workflows before complex autonomous agents. | Do not import HarnessX runtime; use static components and targeted validators. |
| Anthropic agent evals | Agent eval must consider tool use, environment state, and final outcome; static graders can be gamed. | Add reward-hacking review for new validators/evals. |
| LangChain eval checklist | Separate capability evals, regression evals, guardrails, and evaluators; prune evals that do not measure production behavior. | Keep smoke/eval/report separation; do not make component registry a default gate. |
| Inspect AI / SWE-bench harness | Clear datasets, solvers, scorers, tools, and reproducible environments matter. | Preserve explicit validators and run evidence rather than adding another state system. |
| reward-hacking research | Agents may optimize visible scores or editable validators instead of real goals. | Require positive, negative, and no-trigger/boundary fixtures for workflow mechanism changes. |
| held-out contamination research | Public benchmarks and visible answers are not held-out. | Treat public benchmark catalogs as advisory only; store held-out metadata, not answers. |

## Current Workflow Map

### Authority Layers

| layer | role | current file |
|---|---|---|
| source repo rule | governs this repository only | root `AGENTS.md` |
| global template | cross-project stable rules | `starter-pack/global/AGENTS.md` |
| project runtime authority | gate IDs, fast/complex routing, risk tier, hard boundaries | `starter-pack/project/AGENTS.md` |
| detailed reference | expands already-triggered gates | `.agents/references/workflow-details.md` |
| validator index | helps choose existing validators | `.agents/references/validator-map.md` |
| task state | active complex task state | root `task_plan.md`, `findings.md`, `progress.md` |
| run evidence | command/tool/review artifacts | `.agent-state/runs/<run_id>/` |
| archive | completed task summary-first history | `.agents/tasks/<task-id>/` |
| reports | derived calibration artifacts | `.agent-state/runs/<run_id>/...` or stdout |

### Existing Decoupling That Must Be Preserved

- `AGENTS.md` owns top-level routing.
- `workflow-details.md` may expand but not override `AGENTS.md`.
- `validator-map.md` is an index, not a new gate.
- `ship-check` answers delivery readiness; `code_review.md` answers code quality.
- Role reviewers are read-only challenge, not implementation workers.
- Skill curator is report-only and cannot create, update, promote, install, or globalize skills.
- Dynamic agent campaign is an artifact, not a runner or authorization model.
- Graphify / CodeGraph are explicit query/trial/refresh paths, not default hooks.
- Fast path does not load templates, three files, Structural Index, tooling map, ship-check, or code review details.

### Current Coupling Risks

| risk | why it matters |
|---|---|
| Mechanism IDs are scattered | `Gxx` gate IDs, `MECHANISM_IDS`, eval cases, and template sections can drift. |
| Some rules are repeated across files | Release source, role reviewer, evidence, and closeout are summarized in multiple places. |
| `validator-map.md` rows are long | It can accidentally become a second semantic authority. |
| `stale-assumption` rows lack `component_id` | Model/tool upgrade review cannot be cleanly tied to workflow mechanisms. |
| `workflow-value-report.py` hardcodes mechanisms | Adding/removing mechanisms requires manual sync. |
| Held-out boundary is advisory | Public benchmark catalogs exist, but there is no true private held-out suite in starter-pack. |
| Change manifest shapes are inconsistent | Core `Changed Files Manifest`, full manifest, run manifest, release manifest, and archive summary overlap. |

## Target Architecture

### Core Principle

Do not add another runtime.

Add one reference layer that maps existing workflow mechanisms to existing gates, templates, validators, evals, reports, and retirement signals.

```text
AGENTS.md Gate Registry
        |
        v
harness-components.md  (reference-only component registry)
        |
        +--> workflow-details.md details
        +--> validator-map.md validator rows
        +--> templates / appendices
        +--> workflow-value-report.py mechanism IDs
        +--> eval cases and behavior fixtures
        +--> stale-assumption register
```

### New Reference File

Add:

```text
starter-pack/project/.agents/references/harness-components.md
```

This file is:

- reference-only;
- not a gate;
- not a runner;
- not a state source;
- not a validator by itself;
- not loaded by default;
- not required for fast path;
- only read when changing workflow source, auditing mechanism value, model/tool upgrade review, or complex/high/release tasks that need component-level attribution.

### Component Registry Schema

P0 rows must stay minimal. The registry is an index, not a second `validator-map.md` or `workflow-details.md`.

| field | meaning |
|---|---|
| `component_id` | Stable lowercase kebab-case ID. |
| `status` | `active / optional / explicit-trial / report-only / deprecated`. |
| `owner_files` | Canonical files that define the mechanism. |
| `gate_or_alias` | Existing gate ID, report mechanism ID, or stable alias when applicable. |
| `validators_or_reports` | Scripts that validate or measure the component. |
| `eval_cases` | Case docs or behavior fixtures that cover it. |
| `boundary` | Short statement of state / runtime / authority boundary. |
| `value_signal` | Short signal that indicates positive value. |
| `retirement_signal` | Short signal that indicates narrowing, deprecation, or removal should be considered. |

Do not put complete trigger rules, input/output contracts, side-effect policies, or long reward-risk analysis in P0 registry rows. Those details stay in owner files.

P1/P2 may add optional fields only if the minimal registry proves useful without creating maintenance tax:

| field | meaning |
|---|---|
| `layer` | `routing / context / state / memory / tooling / skill / safety / evidence / eval / observability / release / reviewer / profile`. |
| `kind` | `gate / validator / template / skill / hook / report / artifact / reference / command`. |
| `gate_id` | Existing `Gxx` owner when applicable. |
| `default_profile` | `base / full / explicit / none`. |
| `trigger` | When this component becomes relevant. |
| `inputs` | Files/artifacts this component may read. |
| `outputs` | Files/artifacts this component may produce or require. |
| `state_boundary` | Whether it is state, reference, artifact, or report-only. |
| `allowed_side_effects` | Usually `none`; hooks/tools must be explicit. |
| `forbidden_side_effects` | Writes, deploy, push, external calls, secrets, index refresh, etc. |
| `validators` | Scripts that validate it. |
| `eval_cases` | Case docs or behavior fixtures that cover it. |
| `reports` | Derived report scripts that measure it. |
| `positive_signal` | What counts as value. |
| `negative_signal` | What counts as harm. |
| `flow_tax_signal` | What indicates excessive process cost. |
| `reward_hacking_risk` | How this component could be gamed. |
| `remove_or_relax_when` | Retirement or narrowing condition. |
| `last_reviewed` | Date of last mechanism review. |

### Initial Component IDs

First implementation should register the highest-value existing mechanisms only:

```text
archive-memory
dynamic-agent-campaign
evidence-governance
flow-tax
release-provenance
role-reviewer
skill-governance
structural-index
task-closeout
```

Do not add new runtime behavior while registering these. `workflow-value-report.py` remains a report that may reference component IDs; it does not become a registered runtime component in P0.

### Example Component Row

```markdown
| component_id | layer | kind | gate_id | status | default_profile | owner_files | trigger | inputs | outputs | validators | eval_cases | reports | state_boundary | reward_hacking_risk | remove_or_relax_when |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| release-provenance | release | gate+validator | G18_RELEASE_SOURCE | required | base | `AGENTS.md`; `workflow-details.md`; `validate-release-artifact-source.py`; release appendices | `Risk Tier=release` or `Impact Scope=external-system` with artifact | `task_plan.md`; `progress.md`; `.agent-state/runs/<run_id>/release-source/` | release-source packet; validation result | `validate-release-artifact-source.py` | case-37; behavior release-source fixtures | workflow-value-report | evidence artifact only; not state source | agent may create formally valid manifest that does not match real artifact/source | repeated clean-source/current cohort proves lower-risk shortcut without provenance loss |
```

## Change Attribution Design

### Do Not Create A New Root Change Manifest

Do not create:

```text
change-manifest.md
change-manifest.json
workflow-change.json
root harness-change state
```

Reason: the workflow already has several evidence surfaces:

- `task_plan.md#Execution Plan`;
- `progress.md#Changed Files Manifest`;
- `.agent-state/runs/<run_id>/manifest.json`;
- `.agent-state/runs/<run_id>/release-source/source-manifest.json`;
- `.agents/tasks/<task-id>/summary.md`.

Adding another root-level manifest would create a competing state source.

### Add Optional Workflow-Source Attribution Appendix

For workflow-source changes only, add an appendix template instead of modifying the default core `Changed Files Manifest`:

```text
.agents/templates/appendices/workflow-source-change-attribution.md
```

Suggested appendix fields:

```text
path
type
reason
component_id
change_type
validation_gate
reward_hacking_review
rollback_plan
```

This appendix is:

- optional;
- `not-needed` for ordinary fast path;
- required only when changing workflow source, validators, templates, hooks, evals, reports, or skill governance;
- not used as delivery approval.

Suggested row shape:

```markdown
| path | type | reason | component_id | change_type | validation_gate | reward_hacking_review | rollback_plan |
|---|---|---|---|---|---|---|---|
| `.agents/scripts/validate-release-artifact-source.py` | validator | align release source packet rules | release-provenance | narrow / fix false-negative | behavior eval + smoke | negative fixture prevents manifest-only gaming | revert validator and fixture together |
```

### Change Type Enum

Allowed values:

```text
add
fix
narrow-trigger
relax
move-to-report-only
default-off
deprecate
remove
docs-only
eval-only
validator-only
template-only
```

### Component Attribution Rules

- Every workflow-source changed file should map to at least one `component_id`, unless it is purely repository maintenance.
- Unknown component IDs should be flagged by smoke/eval after the registry lands.
- Cross-component changes require scope explanation.
- Changes to a validator and its own eval must include reward-hacking review.
- Changes to release, push, external-write, secrets, DB, deploy, or workflow overlay components require negative/boundary fixtures or an explicit waiver.

## Reward-Hacking And Verifier-Gaming Guard

### Why This Matters

HarnessX showed a concrete failure mode: a higher score can come from exploiting a verifier pattern rather than completing the task better. Other eval research shows the same pattern: agents can optimize visible scores, editable tests, static graders, or overly specific trace expectations.

### Guard Rule

When adding or changing any validator, smoke check, eval, benchmark catalog, report, or workflow gate, the change must answer:

```text
1. Does this check measure real task success or only formatting compliance?
2. Can the agent satisfy it by editing the grader, fixture, expected output, or validator instead of improving behavior?
3. Is there a positive case, negative case, and no-trigger/boundary case?
4. Does the check over-constrain one exact trace path when multiple valid paths exist?
5. Does it confuse public/advisory benchmark success with held-out success?
6. Does it permit evidence-free PASS, unmatched WAIVED, or self-reported completion?
```

### Guard Placement

Add the rule to:

```text
starter-pack/project/.agents/references/workflow-details.md
starter-pack/project/.agents/references/validator-map.md
starter-pack/project/.agents/evals/case-55-eval-taxonomy-and-stale-assumptions.md
```

Do not add it to `AGENTS.md` except for a very short pointer if needed.

### Behavior Fixtures

Add deterministic behavior coverage for:

| fixture | expected |
|---|---|
| workflow eval modified without negative case | fail |
| validator changed with only positive fixture | fail or warn in workflow-source change check |
| public benchmark report claimed as held-out | fail |
| PASS without evidence | already fail; keep |
| WAIVED without matching waiver | already fail; keep |
| trace path over-constrained for non-safety step | warn / no default gate |

First implementation can be narrower:

- document the rule;
- add smoke presence checks;
- add one behavior fixture for public benchmark not being held-out;
- add one fixture for missing negative/no-trigger guard in workflow-source feedback candidate.

## Held-Out Boundary

### Definitions

| term | meaning | allowed default use |
|---|---|---|
| public smoke | structural health checks visible in repo | default source-repo validation |
| behavior eval | deterministic regression suite visible in repo | source workflow regression |
| public benchmark advisory | external benchmark catalog or metadata | report-only calibration |
| private held-out | hidden project-specific or org-specific sample set | explicit experiment only |
| adversarial/canary | negative/security/overclaim/task-cheating samples | explicit or selected workflow regression |
| live eval | model/LLM judge or external evaluator on real traces | explicit experiment only |

### Rule

The starter-pack must not claim that public cases, public benchmark catalogs, or visible behavior fixtures are held-out.

It may define a boundary for private held-out evaluation:

```text
source policy
storage policy
metadata schema
hash / manifest only in starter-pack
contamination risk
no answer leakage into templates
no default CI requirement
```

### Metadata-Only Schema

If a business project maintains private held-out samples, the starter-pack may suggest a manifest like:

```json
{
  "schema_version": 1,
  "type": "held-out-eval-manifest",
  "authoritative": false,
  "contains_answers": false,
  "dataset_id": "project-private-heldout-v1",
  "storage": "project-private-or-ci-secret",
  "sample_count": 20,
  "capability_tags": ["release-provenance", "evidence-governance"],
  "contamination_risk": "low",
  "last_rotated": "2026-07-03",
  "notes": "metadata only; answers not stored in starter-pack"
}
```

This manifest is advisory. It must not become a gate for fast path.

## Stale-Assumption Integration

### Current Gap

`workflow-details.md` already has a Harness Stale-Assumption Register, but rows are not linked to stable component IDs.

### Proposed Change

Add `component_id` to the register:

```markdown
| component_id | assumption | why it exists | validation signal | remove-or-relax when | owner file | last reviewed |
```

Rules:

- Each required/conditional component should have at least one assumption or an explicit `not-needed` rationale.
- Assumptions must not become backlog items or owner/due-date trackers.
- Model/tool/plugin upgrades should trigger a read-only review of relevant assumptions.
- Retirement decisions must go through Human Decision Surface if they affect high-risk gates.

Example:

```markdown
| role-reviewer | High-risk internal reviewer inherits main model with high/xhigh reasoning | avoids cheap-reviewer false confidence | accepted S0/S1 findings, false positives, timeout, needs-more-evidence ratio | cheaper role model profile matches quality on current cohort and held-out/adversarial samples | `code_review.md`; `role-review-packet.md` | 2026-07-03 |
```

## Workflow Value Integration

### Current Gap

`workflow-value-report.py` has hardcoded `MECHANISM_IDS`. This is acceptable today but can drift from docs.

### P0 Rule

Do not make `workflow-value-report.py` dynamically read `harness-components.md` in the first implementation.

Instead:

- align `MECHANISM_IDS` with initial `component_id` set where possible;
- add smoke/eval checks that component IDs referenced in docs match report IDs or documented aliases;
- keep the script report-only.

### P1 Rule

Only after the registry stabilizes, consider a read-only parser:

```text
workflow-value-report.py --component-registry .agents/references/harness-components.md
```

This mode would:

- read registry rows;
- validate known component IDs;
- still not write state;
- still not run tools;
- still not start reviewers;
- still not authorize removal.

## Validation Strategy

### P0 Validation

After implementing the first slice, run:

```bash
starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
starter-pack/project/.agents/scripts/run-workflow-evals.sh
starter-pack/scripts/verify-starter-pack-contract.sh
git diff --check
```

If only documentation under `docs/` changes, smoke is not required. Once starter-pack files change, smoke/evals are required.

### New Smoke Checks

Add checks that:

- `harness-components.md` exists;
- it states `reference-only`, `not a runner`, `not a state source`, `not a gate`;
- it includes the initial component IDs;
- `workflow-details.md` stale-assumption register includes `component_id`;
- `validator-map.md` has a component registry row;
- no root `component-registry.json`, `workflow-state.json`, or `change-manifest.json` is introduced.

### New Behavior Eval Coverage

Add or extend a case:

```text
case-60-harness-component-registry
```

Expected behavior:

- valid registry passes structural checks;
- registry cannot authorize deployment, push, reviewer startup, plugin install, or workflow changes;
- fast path does not require registry;
- unknown component ID in workflow-source change candidate is flagged;
- public benchmark cannot be called held-out.

This can be done in `run_behavior_evals.py` without adding live LLM eval.

## Implementation Plan

### P0.1: Design-Only Landing

Files:

```text
docs/harnessx-component-decoupling-plan.md
```

Purpose:

- freeze the design;
- define boundaries;
- avoid premature runtime changes.

Validation:

- self-review for placeholders, contradictions, and scope creep.

### P0.2: Static Component Registry

Files:

```text
starter-pack/project/.agents/references/harness-components.md
starter-pack/project/.agents/references/validator-map.md
starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
starter-pack/project/.agents/evals/case-60-harness-component-registry.md
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
```

Changes:

- add `harness-components.md`;
- add validator-map row;
- add smoke checks;
- add behavior fixture that registry is reference-only;
- add behavior fixture that fast path is not forced to read registry.

Non-changes:

- no runner;
- no hook;
- no root state file;
- no business project sync;
- no global Codex Home changes.

### P0.3: Stale-Assumption Component Linking

Files:

```text
starter-pack/project/.agents/references/workflow-details.md
starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
starter-pack/project/.agents/evals/case-55-eval-taxonomy-and-stale-assumptions.md
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
```

Changes:

- add `component_id` to stale-assumption register;
- ensure initial rows map to registered components;
- keep the register reference-only.

### P0.4: Reward-Hacking Guard

Files:

```text
starter-pack/project/.agents/references/workflow-details.md
starter-pack/project/.agents/references/validator-map.md
starter-pack/project/.agents/evals/case-55-eval-taxonomy-and-stale-assumptions.md
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
```

Changes:

- add the guard rule;
- add behavior fixture for public benchmark not held-out;
- add behavior fixture requiring negative/no-trigger guard for workflow-source eval candidates.

### P1: Component-Aware Workflow Value Report

Files:

```text
starter-pack/project/.agents/scripts/workflow-value-report.py
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
```

Changes:

- align `MECHANISM_IDS` with component IDs or documented aliases;
- support optional `--component-registry .agents/references/harness-components.md`;
- report parsed component registry metadata as non-authoritative (`authoritative=false`);
- output `needs-data / needs-epoch-data` when current cohort is insufficient;
- fail closed on malformed, unknown, or unsafe component registry rows;
- do not dynamically execute, authorize, or modify anything.

### P1: Changed Files Manifest Optional Component Attribution

Files:

```text
starter-pack/project/.agents/templates/appendices/workflow-source-change-attribution.md
starter-pack/project/.agents/references/workflow-details.md
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
```

Changes:

- add an optional appendix only for workflow-source changes:
  - `component_id`
  - `change_type`
  - `validation_gate`
  - `reward_hacking_review`
  - `rollback_plan`
- mark as `not-needed` for ordinary non-workflow tasks;
- do not alter `progress.core.md` or create a new root change manifest table.

### P2: Held-Out Manifest Boundary

Files:

```text
starter-pack/project/.agents/scripts/held-out-manifest-report.py
starter-pack/project/.agents/evals/held-out/held-out-manifest.example.json
starter-pack/project/.agents/evals/case-61-held-out-manifest-boundary.md
starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
starter-pack/project/.agents/references/validator-map.md
```

Changes:

- add optional metadata schema for private held-out manifests;
- report metadata-only status, explicit-run-only status, and answer/sample read boundary;
- ensure public/advisory benchmarks cannot be represented as held-out;
- reject answers, expected outputs, sample paths, public benchmark IDs, external advisory entries, commands, default gate, runner, live LLM, state-source, and default-write flags;
- keep everything report-only.

### P2: Component Evolution Experiment Boundary

Files:

```text
starter-pack/project/.agents/references/workflow-details.md
starter-pack/project/.agents/references/validator-map.md
starter-pack/project/.agents/evals/case-61-held-out-manifest-boundary.md
starter-pack/project/.agents/scripts/held-out-manifest-report.py
```

Changes:

- allow component evolution evidence only through explicit workflow-source experiments and report-only artifacts;
- use held-out manifest metadata as a boundary, not as an automatic evaluator;
- do not add automatic variant routing, AEGIS-style evolver, replay buffer, training bridge, live LLM eval, or root workflow state;
- require future component evolution proposals to use existing human decision surfaces and deterministic validators before any workflow default changes.

## Rollout Rules

### Do This

- Land design doc first.
- Implement P0 in small slices.
- Run smoke/evals after starter-pack changes.
- Keep registry reference-only.
- Keep report scripts report-only.
- Keep fast path unaffected.
- Use behavior fixtures to prevent second state source and hidden runner drift.

### Do Not Do This

- Do not add `workflow-runner`.
- Do not add `component-registry.json` at project root.
- Do not make registry mandatory for ordinary fast path.
- Do not run external benchmarks by default.
- Do not call live LLM eval in CI.
- Do not let `workflow-value-report.py` authorize mechanism removal.
- Do not let component registry authorize reviewer startup.
- Do not let reward-hacking guard become another large default table.

## Success Criteria

The refactor succeeds if:

- every major mechanism has a stable `component_id`;
- component IDs link gates, validators, templates, reports, and eval cases;
- stale assumptions can be reviewed by component;
- workflow-source changes can declare which component they affect;
- reward-hacking risks are checked for new validators/evals;
- public benchmark catalogs are not confused with held-out evals;
- fast path remains unchanged;
- no new runner, state source, or default live eval is introduced.

## Failure Criteria

The refactor is a negative change if:

- ordinary tasks start reading `harness-components.md`;
- users or agents treat the registry as delivery approval;
- registry data duplicates full rules from `AGENTS.md` or `workflow-details.md`;
- `validator-map.md` becomes longer and more authoritative instead of lighter;
- workflow-source changes require another large table by default;
- report-only tools become hooks or ship-check blockers;
- external benchmarks are treated as proof of business-task improvement;
- component registry requires business projects to maintain heavy metadata before they benefit.

## Open Decisions

| decision | recommendation |
|---|---|
| Separate file or project-conventions extension? | Use a separate `harness-components.md` for workflow mechanisms. Keep `project-conventions.md#Source Root Registry` for project source roots. |
| Machine-readable YAML or Markdown table? | Start with Markdown table because existing parsers and reviewers are Markdown-oriented. Add a validator later only if drift appears. |
| Dynamic read by `workflow-value-report.py`? | Implemented as optional, non-authoritative `--component-registry` metadata parsing only. |
| Add full held-out suite? | No. Starter-pack defines boundary only; business projects may maintain private held-out manifests. |
| Add automatic evolution? | No. LLM/agent may propose; deterministic validators and human decision surface decide. |

## Final Position

The right adaptation of HarnessX for this repository is:

```text
HarnessX typed components
-> static harness component registry

HarnessX change manifest
-> optional component attribution in existing Changed Files Manifest and run manifests

HarnessX trace digester
-> summary-first / manifest-first evidence and workflow-value reports

HarnessX critic
-> read-only reviewers + deterministic validators + main Codex disposition

HarnessX reward hacking risk
-> negative/boundary fixtures and held-out boundary

HarnessX variant isolation
-> explicit profile / trial / default-off mechanism, not automatic routing
```

This keeps the workflow evolvable without turning it into an expensive, opaque, self-modifying agent runtime.
