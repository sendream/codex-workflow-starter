# Skill Evolution and Skill Management Plan

Status: design proposal / deferred implementation
Runtime authority: none
Default loading: no
Canonical runtime sources:
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/references/validator-map.md`
- `starter-pack/project/.agents/templates/findings.md`
- `starter-pack/project/.agents/templates/progress.md`

This document records the technical plan for repo-local skill evolution and skill management. It is not a runner, not a second state source, not an automatic skill installer, and not an authorization to modify global Codex Home, starter-pack runtime rules, hooks, or business projects.

## Executive Verdict

The workflow should evolve from manual skill candidate logging to a controlled Skill Evolution Loop:

```text
real task evidence
-> report-only skill curator
-> candidate / update / reject / human-needed classification
-> bounded candidate patch
-> deterministic validation and negative-transfer checks
-> active closeout question when human judgment is required
-> explicit user approval before create / update / promote / install
```

Automation should happen in evidence collection, candidate extraction, scoring, report generation, and validation. It should not automatically write, install, promote, or globalize skills.

The target is lower human burden without weakening safety:

- Low-risk cases can be auto-classified as `none`, `candidate`, `defer`, or `reject`.
- High-risk cases must be surfaced to the user at task closeout with concrete options.
- No high-risk skill decision should depend on the user remembering to ask.

## Current Workflow Baseline

The current workflow already has a conservative skill evolution layer:

- `Local Skill Promotion / Update Assessment` in `workflow-details.md` defines `none`, `candidate`, `update-needed`, `recommend-create`, `recommend-promote`, and `defer`.
- `findings.md#Local Skill Candidate Log` requires invocation evidence, silent-bypass check, overfit check, and trigger eval guard before strong recommendations.
- `validate-local-skills.py` validates repo-local skill shape: frontmatter, name, description, folder-name match, and disallowed auxiliary docs. Its `--strict-quality` mode also checks trigger breadth, forbidden actions, validation, references boundary, and project-specific literals.
- `validate-knowledge-promotion.py` checks knowledge and skill candidate rows, including execution-lapse attribution and strong recommendation evidence.
- `skill-curator-report.py` is report-only and now emits a versioned classification artifact with `human_needed`, evidence score, missing evidence, de-projectization risk, semantic supply-chain risk, and closeout question hints.
- `validate-skill-curator-report.py` validates that curator output remains report-only and cannot authorize skill creation, update, promotion, installation, global enablement, or permission changes.

This is safer than automatic self-update, but still intentionally bounded: curator output is a derived artifact and must not become a runner, backlog, installer, or authorization source.

## Research Inputs

### SkillOpt

`SkillOpt: Executive Strategy for Self-Evolving Agent Skills` treats skill text as an external trainable state for a frozen agent. A separate optimizer model proposes bounded add / delete / replace edits from scored rollouts. Edits are accepted only if they improve held-out validation. Failed edits are retained in a rejected-edit buffer.

Source: https://arxiv.org/abs/2605.23904

Useful principles:

- Skill edits must be based on real rollouts, not stylistic preference.
- Skill update size should be bounded.
- Validation must be independent from the examples used to propose the edit.
- Rejected edits should be remembered to avoid repeated bad proposals.

### SkillLens

`From Raw Experience to Skill Consumption: A Systematic Study of Model-Generated Agent Skills` studies the full lifecycle from raw experience to generated skill to skill consumption. It finds model-generated skills are often useful but can create negative transfer. It also shows that judging skill quality by readability is unreliable.

Source: https://arxiv.org/abs/2605.23899

Useful quality rubric:

- Failure mechanism encoding: the skill explains why failures happen.
- Actionable specificity: the skill gives concrete corrective actions.
- High-risk action blacklist: the skill names actions that must not be taken.

### Related Agent Learning Work

- Self-Refine: iterative feedback and refinement at test time. Source: https://arxiv.org/abs/2303.17651
- Reflexion: textual reflection memory from task feedback. Source: https://arxiv.org/abs/2303.11366
- ExpeL: extracts natural-language insights from success and failure trajectories. Source: https://arxiv.org/html/2308.10144v2
- Voyager: grows an executable skill library from environment feedback. Source: https://arxiv.org/abs/2305.16291
- A-MEM: organizes agent memory with dynamic indexing and linking. Source: https://arxiv.org/abs/2502.12110

Common lesson: useful self-improvement is grounded in evidence and feedback. Pure self-judgment is not enough.

### Official and Industry Practices

- OpenAI Codex Skills use progressive disclosure: metadata first, detailed skill content on demand. Source: https://developers.openai.com/codex/skills
- OpenAI Agent Evals emphasizes traces, graders, datasets, and eval runs for workflow-level behavior. Source: https://developers.openai.com/api/docs/guides/agent-evals
- Anthropic Skills and Claude Code follow file-based skill packages and warn that skills can carry powerful instructions and code. Source: https://docs.anthropic.com/en/docs/claude-code/skills
- LangSmith and Google ADK distinguish final-response evaluation from trajectory / tool-use evaluation. Sources: https://docs.langchain.com/langsmith/evaluation-approaches and https://google.github.io/adk-docs/evaluate/

Common lesson: skill discovery and skill use can be automatic, but installing, trusting, or promoting skills requires boundaries, provenance, and evaluation.

### Source Authority and Compatibility

Do not treat all skill ecosystems as identical.

| source kind | examples | workflow use |
|---|---|---|
| `official-doc` | OpenAI Codex Skills, Anthropic Claude Code Skills | Strong implementation input, but still product-specific. |
| `standard-spec` | Agent Skills spec | Format baseline and portability reference. |
| `paper-preprint` | SkillOpt, SkillLens, MUSE-Autoskill, SkillX | Design inspiration and eval ideas, not production proof. |
| `community/unknown` | public catalogs, blog posts, ad hoc skills | Candidate source only; requires provenance and semantic supply-chain review. |

Compatibility notes:

- Codex, Claude, and Agent Skills all use `SKILL.md`, but their metadata and runtime semantics differ.
- Claude-only fields such as `context: fork`, `agent`, `hooks`, or model-invocation controls must not be copied into starter-pack skills without explicit compatibility review.
- `allowed-tools` is a declaration, not a cross-platform security boundary.
- Hosted or live LLM evals are optional external evaluation surfaces; the default workflow uses local deterministic validators, positive / negative trigger fixtures, and report artifacts.

## Design Principles

1. Evidence first

   Skill evolution must be grounded in completed tasks, run manifests, validator results, user corrections, reviewer findings, or repeated SOPs.

2. Report-only by default

   Curator scripts may classify, score, and recommend. They must not write skills, install external skills, modify hooks, update Codex Home, or promote starter-pack content automatically.

3. Active human handoff for high risk

   When human judgment is required, the workflow must ask at closeout with options. It must not wait for the user to remember to ask.

4. Skills are SOP, references are facts

   Project facts, paths, hosts, credentials, deployment details, and one-off findings belong in `.agents/references/` or task archives, not in skill instructions.

5. Bounded updates

   Candidate patches should be small, structured, and reviewable. Full-skill rewrites require explicit user approval.

6. Negative-transfer guard

   A candidate skill must show it does not make common or low-risk workflows worse.

7. Progressive disclosure

   Skill metadata and descriptions should be concise. Long examples, scripts, and reference materials should live in separate files loaded on demand.

8. Semantic supply-chain distrust

   External skill names, descriptions, trigger examples, bodies, scripts, and references are operational text, not trusted documentation. They may influence discovery, selection, governance, and execution. External skill intake and curator reports must classify semantic supply-chain risk before any trial, install, promotion, or global recommendation.

9. Utility over readability

   Readable skill text is not enough evidence. Strong recommendations require observed utility, positive and negative trigger checks, no meaningful negative-transfer signal, and a validation path.

## Skill Lifecycle

The workflow should use the following lifecycle labels in report artifacts and closeout summaries:

| state | meaning | write authority |
|---|---|---|
| `discovered` | external or internal skill observed as potentially useful | report-only |
| `candidate` | reusable pattern exists but evidence is incomplete | report-only |
| `trial` | candidate may be tested in a bounded project scope | explicit user approval |
| `validated` | deterministic checks and eval guards passed | still not promoted automatically |
| `adopted` | user approved creation or update in repo-local skills | explicit user approval |
| `update-needed` | existing skill appears stale or incomplete | explicit user approval before edit |
| `deprecated-candidate` | skill appears stale, unused, duplicated, or harmful | report-only until approved |
| `rejected` | candidate failed validation or is out of scope | report-only |

These labels must not become a backlog, issue tracker, owner table, due-date table, or second task state.

## Skill Evolution Loop

### 1. Experience Intake

Inputs:

- `task_plan.md`, `findings.md`, `progress.md`
- `.agents/tasks/*/summary.md`
- `.agent-state/runs/*/manifest.json`
- validator outputs
- behavior eval outputs
- role-review findings and dispositions
- user corrections

Rules:

- Prefer summary-first and manifest-first inputs.
- Do not load raw logs by default.
- Do not include secrets, account data, deployment hosts, private tokens, or raw production data.
- Mark sample epoch as `legacy`, `migration`, `current`, or `unknown` before using real-project evidence.

### 2. Candidate Extraction

The curator may extract candidates when it sees:

- repeated SOP at least twice
- repeated failure signature
- repeated validation waiver
- repeated reviewer finding
- high-value user correction
- silent-bypass evidence for a skill that should have triggered
- a successful manual workflow that is stable enough to encode

Candidate extraction must identify:

- trigger
- repeated evidence
- failure mechanism
- actionable steps
- forbidden actions
- verification command or evidence
- whether facts belong in references first
- whether the skill would overlap an existing skill

### 3. Skill Utility Rubric

Each candidate should receive a report-only score:

| dimension | required evidence |
|---|---|
| failure mechanism | explains what went wrong and why |
| actionable specificity | includes concrete commands, checks, or steps |
| high-risk blacklist | states what not to do |
| trigger clarity | includes should-trigger and should-not-trigger examples |
| validation path | has deterministic validator, smoke, or eval guard |
| de-projectization | removes project path, host, account, and one-off assumptions |
| negative-transfer risk | states where the skill must not trigger |
| external risk | states network, credentials, install, license, and data exposure risks |

Strong recommendations require all critical dimensions. Missing dimensions should downgrade the decision to `candidate` or `defer`.

### 4. Bounded Candidate Patch

Candidate patches should be represented as structured artifacts, not direct edits:

```json
{
  "schema_version": 1,
  "target": ".agents/skills/example-skill/SKILL.md",
  "decision": "candidate",
  "patch_type": "append|replace|delete|new-skill",
  "edit_budget": {
    "max_sections": 2,
    "max_lines": 40
  },
  "rationale": "...",
  "evidence": ["..."],
  "risk": ["..."],
  "validation_plan": ["..."]
}
```

Automatic bounded patches may be generated, but they must not be applied without explicit approval when they create, update, promote, install, or globalize a skill.

### 5. Validation Gates

Minimum gates for repo-local skill changes:

- `validate-local-skills.py`
- `validate-knowledge-promotion.py` when skill candidates are tied to Knowledge Promotion
- workflow smoke
- at least one positive trigger fixture
- at least one negative / should-not-trigger fixture
- de-projectization check
- no forbidden actions or new permissions

Additional gates for starter-pack or global promotion:

- full profile temp apply and smoke
- behavior evals
- source overlay boundary validation
- human approval

### 6. Rejected-Edit Buffer

The workflow should keep rejected edits as derived artifacts:

```text
.agent-state/runs/<run_id>/skill-evolution/rejected-edits.json
```

Purpose:

- prevent repeated bad recommendations
- record why a candidate was unsafe or low value
- distinguish negative transfer from insufficient evidence

This buffer is not a task tracker and not a source of truth.

## Human Escalation Policy

The workflow should actively ask the user at closeout when a skill decision is high risk.

Human input is required for:

- `recommend-create`
- `recommend-promote`
- `update-needed` that edits a skill
- external skill install or enablement
- global / user-level / starter-pack skill promotion
- any skill that changes hooks, permissions, tools, network, deploy, DB, push, secrets, or external services
- any candidate with project-specific facts that need de-projectization
- any candidate whose validation indicates possible negative transfer

Recommended closeout prompt:

```text
发现一个 skill 演进候选，需要你裁决：

A. 创建 / 更新 repo-local skill
B. 只作为 candidate 保留，继续观察
C. 拒绝这个方向，并记录 rejected-edit
D. 只更新 references，不创建 skill
E. 推广到 starter-pack / global（高风险，需要额外验证）
```

Low-risk cases do not need a blocking user question. The curator can classify them as `none`, `candidate`, `defer`, or `rejected` and record the reason.

## External Skill Radar

External skill discovery is valuable, but it must remain opt-in/report-only.

Sources to monitor when explicitly requested or during a skill management task:

- official OpenAI Codex skills documentation
- Anthropic skills and cookbook repositories
- Superpowers
- Agent Skills community specification and curated directories
- high-quality GitHub repositories containing `SKILL.md`
- vetted company or framework-specific skill packs

External candidate fields:

| field | purpose |
|---|---|
| source_url | provenance |
| skill_name | candidate identity |
| trigger | when it might help |
| overlap | existing local/global skill overlap |
| dependencies | packages, services, runtime assumptions |
| data exposure | whether code, prompts, logs, or credentials leave the machine |
| write scope | none / repo-write / external-write |
| install risk | manual / package manager / plugin / MCP |
| license | reuse constraints |
| validation path | how to test before use |
| recommendation | reject / catalog-only / trial / repo-local candidate |

External skill radar must not:

- install external skills automatically
- modify Codex Home automatically
- enable MCP servers or plugins automatically
- copy third-party skill content into starter-pack without review
- send private code or project artifacts to external services by default

## Good Skill Authoring Standard

A high-quality skill should include:

- concise `name`
- trigger-oriented `description`
- should-trigger examples
- should-not-trigger examples
- step-by-step procedure
- failure mechanisms
- actionable checks
- forbidden / high-risk actions
- validation loop
- expected output format
- references to project facts instead of copying facts into the skill
- scripts for deterministic work where useful
- clear boundaries for permissions, network, secrets, deploy, push, and DB write

Bad skill signals:

- generic advice that applies to every task
- hidden project facts
- broad "always use this" wording
- duplicate rules from `AGENTS.md`
- no validation path
- no negative trigger examples
- install or network side effects
- hardcoded project paths, hosts, users, or accounts

## Proposed Artifacts

When explicitly running a skill evolution assessment, store derived artifacts under:

```text
.agent-state/runs/<run_id>/skill-evolution/
  experience-pool.json
  curator-report.json
  candidate-patch.json
  validation-result.json
  rejected-edits.json
  skill-evolution-summary.md
```

Artifact rules:

- derived only
- safe to delete
- not a second state source
- do not replace `findings.md`, `progress.md`, `task_plan.md`, `.agents/references/`, or `.agents/skills/`

### Curator Report Schema

`skill-curator-report.py --format json` emits a derived report-only object:

```json
{
  "schema_version": 1,
  "mode": "report-only",
  "source_of_truth": false,
  "classifications": [
    {
      "item": "release-helper",
      "classification": "candidate|defer|reject|human-needed",
      "human_needed_type": "none|create|update|promote|install|globalize|permissions|semantic-review",
      "evidence_score": 0,
      "missing_evidence": [],
      "negative_transfer_risk": "low|medium|high",
      "deprojectization_risk": "low|medium|high",
      "semantic_supply_chain_risk": "low|medium|high|not-applicable",
      "allowed_next_action": "record-only|ask-user"
    }
  ],
  "human_needed": [],
  "auto_safe": [],
  "recommendation": "report-only"
}
```

`human-needed` is not implementation authorization. It only means task closeout should ask a bounded question. Actual skill creation, update, promotion, installation, global change, or permission change still requires explicit user approval with scope.

## Implementation Roadmap

### P0: Lower Human Burden Without Auto-Writes

1. Extend `skill-curator-report.py`.

   Add:

   - `auto-safe`: low-risk `none`, `candidate`, or `reject`; not `defer`, high-risk, or semantic-high
   - `human-needed`: `create`, `update`, `promote`, `install`, `globalize`, `permissions`, `semantic-review`
   - evidence completeness score
   - de-projectization risk
   - silent-bypass status
   - overfit / hardcoded literal risk
   - suggested closeout question when needed

2. Validate curator reports.

   `validate-skill-curator-report.py` checks:

   - report mode remains `report-only`
   - high semantic supply-chain risk cannot be auto-safe
   - external install / globalize / permission candidates require `human-needed`
   - auto-safe cannot contain create / update / promote / install / globalize / permission actions

3. Add closeout wording.

   At task closeout, if the curator reports `human-needed`, the main Codex must surface a concise user choice instead of waiting for the user to ask.

4. Add deterministic eval cases.

   Cover:

   - low-risk candidate does not block closeout
   - high-risk promote requires human-needed
   - execution-lapse cannot directly rewrite skill
   - external skill cannot auto-install
   - missing invocation / silent-bypass / overfit evidence downgrades to candidate/defer

### P1: Skill Quality and Management

1. Strengthen `validate-local-skills.py`.

   Add checks for:

   - trigger-oriented description
   - forbidden actions section or equivalent
   - validation section or equivalent
   - references boundary
   - project-specific path/host/account patterns

2. Add external skill radar as a report-only script.

   It should generate a candidate catalog but never install or enable anything.

3. Add skill ROI metrics.

   Track:

   - observed invocations
   - expected-but-missed trigger signals
   - accepted outcomes
   - rejected outcomes
   - stale / duplicate / low-value candidates

### P2: Experimental SkillOpt-lite

Only after P0/P1 are stable:

- Generate bounded candidate patches.
- Validate them on positive and negative fixtures.
- Store rejected edits.
- Allow repo-local micro-patch trials only with explicit user approval.

Do not add:

- a skill runner
- automatic skill installer
- vector DB
- remote memory service
- live LLM judge in default CI
- automatic global skill promotion

## Negative Controls

The following must remain forbidden:

- automatic skill self-update
- automatic global/user-level skill modification
- automatic external skill installation
- automatic hook modification
- automatic MCP/plugin enablement
- creating a second skill backlog
- turning Local Skill Candidate Log into issue tracking
- using one failed task as proof for a global rule
- copying business paths, hosts, accounts, or deployment facts into starter-pack skills
- accepting a skill because it reads well but lacks utility evidence

## Final Target State

The desired state is:

```text
Skills can be discovered automatically.
Skill candidates can be extracted automatically.
Skill utility can be scored automatically.
Candidate patches can be drafted automatically.
Validation can run automatically.
Low-risk classifications can be recorded automatically.
High-risk decisions are actively surfaced to the user at closeout.
No skill is created, updated, promoted, installed, or globalized without explicit approval.
```

This keeps the workflow aligned with SkillOpt and SkillLens while preserving the repository's core identity: a low-dependency, repo-local, auditable workflow harness rather than an autonomous skill runtime.
