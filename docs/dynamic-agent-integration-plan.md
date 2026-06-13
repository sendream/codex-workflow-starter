# Dynamic Agent Integration Plan

Last updated: 2026-06-07
Status: P1 artifact / validator landed; runtime and model profiles deferred
Owner: Codex workflow maintainers

> This document is a technical plan for the workflow repository. It is not a project runtime rule, not a second state source, and not a default dynamic workflow runner.
> This document is not loaded by default for task execution. Read it only when explicitly evaluating dynamic-agent campaign experiments or planning future multi-agent workflow changes.

## Executive Decision

The workflow should absorb dynamic-agent patterns more deeply, but only as a controlled extension of the current single-main-Codex architecture.

Final direction:

```text
Single main Codex
+ policy-auto read-only role reviewers
+ artifactized multi-agent campaign records
+ deterministic workflow trace / trajectory checks
+ optional live evaluation experiments
- default dynamic workflow runtime
- second workflow state source
- default implementation workers
```

The current workflow already has strong governance for dynamic agent use: Policy-Auto Read-Only Reviewer, Agent Brief, Reviewer Policy, role-review packets, stop conditions, reviewer assessment, Workflow Trace, and deterministic validators. The gap is that these controls mostly cover safe startup and review boundaries. They do not yet fully capture the productive pattern that makes dynamic agent systems effective: multi-viewpoint fan-out, independent challenge, adversarial verification, and measurement of whether reviewer output actually reduced rework.

## External Design Inputs

The plan is based on the following external patterns:

| source | useful idea | decision |
|---|---|---|
| Claude Code Dynamic Workflows | Move orchestration outside the main conversation; keep intermediate results out of the main context; use scoped trials and cost visibility. | Absorb as artifact / campaign pattern, not as a runtime. |
| OpenAI Codex subagents | Specialized subagents are useful for parallel exploration and review, but consume separate model/tool work. | Keep role reviewers narrow, bounded, and evidence-driven. |
| LangGraph workflows / agents | Separate stable workflows from dynamic agent decision-making; orchestrator-worker and evaluator-optimizer are useful patterns. | Absorb patterns without introducing LangGraph state. |
| AutoGen termination | Multi-agent runs need explicit termination conditions such as message limits, token limits, timeout, and handoff stops. | Already reflected in Agent Brief stop conditions; keep enforcing. |
| OpenAI / Google ADK / LangSmith agent eval | Evaluate trajectory, tool use, handoffs, safety policy, and final response; use offline datasets before live evaluation. | Continue deterministic trajectory fixtures; add metrics and explicit experiment profiles before live LLM eval. |
| CrewAI Flows | Structured state and persistence are useful in full runtimes. | Do not adopt as starter-pack state; it would compete with three-file state. |

Reference links:

- <https://claude.com/blog/introducing-dynamic-workflows-in-claude-code>
- <https://code.claude.com/docs/en/workflows>
- <https://developers.openai.com/codex/subagents>
- <https://docs.langchain.com/oss/python/langgraph/workflows-agents>
- <https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html>
- <https://developers.openai.com/api/docs/guides/agent-evals>
- <https://adk.dev/evaluate/>
- <https://docs.langchain.com/langsmith/evaluation-concepts?mode=ui>
- <https://docs.crewai.com/en/guides/flows/mastering-flow-state>

## Current Integration Assessment

### Already Strong

| capability | current mechanism | assessment |
|---|---|---|
| Safe automatic reviewer startup | Policy-Auto internal read-only reviewer | Strong for high / release / external-system. |
| Reviewer task contract | Agent Brief | Strong; defines role, task class, goal, ownership, output format, stop condition. |
| Reviewer permission contract | Reviewer Policy | Strong; keeps repo write scope at none and prevents second state sources. |
| Context isolation | role-review packet | Strong for review; weak for broader multi-agent planning campaigns. |
| Stop conditions | Agent Brief stop condition | Strong; keep validating. |
| Main Codex accountability | Role Review Summary and disposition | Strong; avoids second decision authority. |
| Deterministic path checks | Workflow Trace consistency validator, static trajectory fixtures, campaign structural validator, and optional live-eval profile report | Implemented foundation; live agent trajectory grading remains deferred. |
| No second runtime | No workflow runner by default | Correct for this starter-pack. |

### Gaps

| gap | impact |
|---|---|
| Campaign artifact is not yet proven in business tasks | Multi-reviewer runs can now be recorded, but quality / cost value is not yet measured from real projects. |
| Planning-stage challenge is under-specified | Main Codex may still self-confirm requirements, plan, or design in high-risk tasks. |
| No accepted-finding metrics from real tasks | We cannot prove whether multi-agent review reduced defects or only added flow tax. |
| No role-based model profile | All internal reviewers inherit the main model; this is safe but not cost-optimal. |
| No small-slice trial rule for broad dynamic campaigns | Large audits may overrun tokens before proving value. |
| No adversarial verification pattern | Reviewer findings may still be direct hallucinations unless independently checked. |
| No real-project campaign cost / time ledger yet | Dynamic agent value cannot be evaluated against cost until business-project campaigns produce metrics. |

## Target Architecture

### Core Principle

Dynamic agents are not the workflow owner. They are bounded evidence producers.

```text
Main Codex owns:
- requirement interpretation
- task_plan / findings / progress
- implementation
- deterministic tool execution
- evidence ledger
- final disposition
- delivery decision

Role reviewers own:
- narrow read-only challenge
- specific findings
- evidence-level labels
- missing-evidence claims

Validators own:
- structure and consistency checks
- packet validity
- evidence / waiver linkage
- release source provenance
- workflow trace consistency
```

### New Concept: Dynamic Agent Campaign

A Dynamic Agent Campaign is a derived artifact bundle for one bounded multi-agent activity. It records why role reviewers were used, which perspectives were selected, what they were allowed to inspect, and how the main Codex resolved the findings.

It is not a runner and not a source of truth.

Suggested location:

```text
.agent-state/runs/<run_id>/multi-agent-campaign/
  campaign.md
  campaign-manifest.json
  role-review/<role>/review-packet.md
  role-review/<role>/role-review-result.json
  disposition-summary.md
  metrics.json
```

Rules:

- The authoritative task state remains `task_plan.md`, `findings.md`, and `progress.md`.
- Campaign artifacts are referenced from `progress.md` Workflow Trace and Role Review Summary.
- No campaign file may grant write permission.
- No campaign file may replace Final Evidence Ledger, Verification Waivers, or Release Artifact Source Gate.
- Do not create a campaign for a single reviewer unless explicitly collecting campaign metrics or running a dynamic-agent experiment. A single Policy-Auto reviewer should use the existing `role-review/<role>/` packet and `progress.md` Role Review Summary.
- External reviewer campaign packets require sanitized packet validation before anything is sent to Gemini, Claude, or another third-party model. Standing opt-in is necessary but not sufficient without sanitizer evidence.

## Trigger Model

### Do Not Trigger

| scenario | policy |
|---|---|
| fast path / low | No dynamic campaign. |
| standard ordinary bugfix | No campaign; use focused verification and micro-local-check. |
| docs typo / formatting / comment-only | No campaign. |
| single-file low-risk change with focused test | No campaign. |

### Consider One Reviewer

| scenario | likely role |
|---|---|
| standard behavior change where ambiguity changes implementation path, interface contract, permissions, data flow, or verification strategy | requirements or qa |
| cross-layer field contract | requirements or qa |
| DB / data-flow change without release | architecture or qa |
| repeated failure in same issue | qa or plan-consistency |
| high-risk plan before implementation | requirements / architecture / security depending on risk |

### Consider Campaign

Create a campaign only when two or more reviewers are selected, when dynamic-agent experimentation is explicit, when campaign metrics are being collected, or when a broad audit needs multiple independent slices. These scenarios are candidates, not default campaign requirements.

Except for `release + external-system`, selecting two reviewers requires an explicit experiment / budget note or a broad-audit justification. Otherwise keep the campaign at one role reviewer and use the existing role-review packet.

| scenario | role options | campaign rule |
|---|---|
| release + external-system | release + security or qa | two reviewers allowed when risk faces differ |
| release artifact with dirty worktree | release, qa | two reviewers only with explicit experiment / budget unless also external-system |
| auth / permission / tenant isolation | security, qa | default one reviewer; two only with explicit experiment / budget |
| broad codebase audit | architecture / security / qa, selected by risk | two or more slices only with broad-audit justification and budget |
| long session with context-loss symptoms | plan-consistency, qa | default one reviewer; two only with explicit experiment / budget |
| multiple waivers / tooling gaps | qa, release | default one reviewer; two only with explicit experiment / budget |

### Hard Limits

- Default reviewer count: 0 reviewers.
- Eligible single-reviewer maximum: 1 reviewer after assessment, start authority, runtime capability, runtime policy, valid packet / brief, and budget facts are all satisfied.
- Default campaign state: not-created unless campaign criteria are met.
- `release + external-system` maximum without explicit user budget: 2 reviewers.
- More than 2 reviewers requires explicit user scope, time, and token budget.
- Implementation worker remains disabled by default.
- External model reviewers require standing opt-in or explicit user authorization.

## Campaign Flow

The phases below describe evidence organization only. They are not a runner, not an authorization model, and not a task-state machine. A campaign artifact does not authorize starting reviewers, running tools, editing files, or changing task state. Reviewer startup still follows the existing Policy-Auto / task authorization rules, valid Agent Brief, valid Reviewer Policy, packet validation, current runtime tool policy, and main Codex disposition.

### Phase 1: Main Codex Draft

Main Codex drafts or updates:

- Requirement Contract
- Negative Constraints
- Behavior Scenarios / Example Table if triggered
- Verification Matrix
- Execution Table
- Reviewer assessment

Output:

```text
progress.md#Workflow Trace
progress.md#Isolated Reviewer / Role Review Summary
```

### Phase 2: Campaign Decision

Main Codex decides whether a campaign is useful.

Required fields:

| field | example |
|---|---|
| campaign_id | `20260607-release-risk-campaign` |
| trigger | release + external-system + dirty worktree |
| selected_roles | release, qa |
| non-selected_roles | security not-needed because no auth / secret / tenant change |
| max_reviewers | 2 |
| max_turns_or_messages | 3 turns / 10 messages / not-available |
| max_files_per_reviewer | 12 |
| max_findings_per_reviewer | 10 |
| max_elapsed_minutes | 20 |
| token_budget_class | low / medium / high / exact-if-available |
| external_reviewer_sanitizer | not-needed / sanitizer-pass artifact |
| stop_conditions | packet insufficient, secret suspicion, timeout, token budget reached |

### Phase 3: Packet Generation

For each role, main Codex prepares a role-review packet.

Each packet must include:

- Agent Brief
- Reviewer Policy
- Review Scope
- Evidence Index for high / release
- Output Contract
- diff / changed files / evidence ledger / waivers / dirty summary

Validator:

```sh
.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/<run_id>/multi-agent-campaign/role-review/<role> --risk-tier high --format json
```

### Phase 4: Read-Only Review

Reviewer rules:

- Read only.
- Findings only.
- No task ownership.
- No edits.
- No deploy / push / DB write.
- No secrets.
- No second state source.

For internal Codex reviewers, Policy-Auto can start them when tool policy allows. If runtime policy blocks subagent startup, record `runtime-policy-blocked` or `explicit-delegation-required` and run local fallback.

### Phase 5: Main Codex Disposition

Main Codex writes disposition:

```text
accepted / rejected / needs-more-evidence / deferred
```

Each accepted finding must map to:

- a task plan update,
- an evidence requirement,
- a code change,
- a waiver,
- or a documented defer decision.

### Phase 6: Metrics

Campaign metrics should be written as derived artifact. The example below is for a two-role campaign; it is not the default for single-reviewer or non-campaign tasks.

```json
{
  "campaign_id": "20260607-release-risk-campaign",
  "roles": ["release", "qa"],
  "reviewers_started": 2,
  "reviewers_incomplete": 0,
  "findings_total": 6,
  "findings_accepted": 3,
  "findings_needs_more_evidence": 2,
  "findings_rejected": 1,
  "false_positive_count": 1,
  "rework_avoided_count": 0,
  "post_review_rework_count": 0,
  "escaped_defect_count": 0,
  "review_incomplete_count": 0,
  "tool_error_count": 0,
  "retry_count": 0,
  "accepted_severity_count": {
    "S0": 0,
    "S1": 1,
    "S2": 2,
    "S3": 0
  },
  "plan_changed_by_reviewer": true,
  "elapsed_minutes": 18,
  "token_accounting": "unavailable",
  "token_budget_class": "medium",
  "roi_claim_status": "insufficient-data",
  "model_profiles": {
    "release": "high-risk-review",
    "qa": "balanced-review"
  },
  "notes": "derived artifact; not a state source"
}
```

## Role Model Profile Plan

Role-based model profiles are useful but must not silently weaken high-risk review.

Proposed profiles:

| profile | intended roles | allowed risk | notes |
|---|---|---|---|
| `inherit-main` | default | all | Current behavior; safest default. |
| `cheap-explorer` | docs-api, requirements exploration, broad path discovery | standard / high planning only | No final security / release verdict. |
| `balanced-review` | qa, architecture, plan-consistency | standard / high | Requires evidence-level findings. |
| `high-risk-review` | security, release | high / release / external-system | Default xhigh reasoning; do not downgrade unless measured. |
| `external-reviewer` | Gemini / Claude / third-party | explicit opt-in only | Must use sanitized packet. |

Rules:

- Cheap profiles cannot produce final security / release pass.
- Cheap profiles cannot access secrets or write files.
- High-risk reviewers default to inherited main model + xhigh reasoning until metrics prove a cheaper option is safe.
- Model profile belongs in Reviewer Execution Metadata, not Agent Brief. Agent Brief describes the task contract; model profile is runtime configuration.

## Adversarial Verification Pattern

For release/security findings, a campaign may split roles:

```text
finder reviewer:
  Find concrete risks with direct evidence.

verifier reviewer:
  Check only whether finder claims are supported by packet evidence.
```

Use this when:

- release/external-system risk is high,
- findings are severe,
- reviewer evidence is indirect,
- or main Codex is uncertain.

Do not use this for fast path or ordinary standard work.

## Workflow Trace / Eval Extensions

The existing Workflow Trace consistency validator should remain deterministic. Campaign-level records are checked by the campaign structural validator and static trajectory fixture schema checks, without starting live agents.

Optional live-eval experiment profiles are catalog-only. `.agents/evals/live/live-eval-experiment-profiles.v1.json` and `.agents/scripts/live-eval-profile-report.py` define the allowed shape for future explicit experiments, but they do not run live LLM eval, trace grading, external evaluator calls, commands, prompts, or tools. They are not CI gates, release blockers, workflow runners, or task state sources. Any future result must be a calibration-only derived artifact under `.agent-state/runs/<run_id>/live-eval/` with standing/explicit opt-in for external evaluators.

Potential future checks:

| check | expected |
|---|---|
| campaign artifact is under `.agent-state/runs/<run_id>/` | pass |
| root `workflow-plan.json` / `workflow-run.json` exists | fail |
| campaign says 3 reviewers without explicit budget | fail |
| campaign has reviewer result but no main disposition | fail |
| campaign has external reviewer without standing opt-in | fail |
| campaign has external reviewer without sanitized packet validation | fail |
| campaign manifest misses hard budget fields | fail |
| campaign metrics missing accepted/rejected counts or drifting from role results | fail |
| cheap profile used for release final pass | fail |

Trajectory fixtures to add later:

```text
case-49-dynamic-agent-campaign
case-51-role-model-profile
case-52-adversarial-review
case-53-campaign-metrics
```

## Implementation Roadmap

### P0: Documentation and Backlog

Status: complete.

- Record role-based model profiles as deferred work.
- Record dynamic campaign as a future enhancement.
- Do not change starter-pack behavior yet.

### P1: Campaign Artifact Template

Add templates:

```text
starter-pack/project/.agents/templates/multi-agent-campaign.md
starter-pack/project/.agents/templates/campaign-manifest.json
```

Add docs:

```text
starter-pack/project/.agents/references/reviewers.md or workflow-details.md section
```

Status: implemented as derived artifact templates plus structural validator and static eval fixtures. The feature remains optional and is not a runtime.

P1 implementation requires hard budget fields in every campaign manifest:

```text
max_reviewers
max_turns_or_messages
max_files_per_reviewer
max_findings_per_reviewer
max_elapsed_minutes
token_budget_class or exact token accounting when available
```

External reviewer campaigns also require sanitizer-pass evidence before any external model receives a packet.

### P1: Validator and Eval

Extend or add:

```text
validate-dynamic-agent-campaign.py
case-49-dynamic-agent-campaign.md
trajectory fixtures for campaign constraints
```

Validation is structural only. It must not start live reviewers.
Status: implemented for campaign artifact structure, hard budgets, external reviewer sanitizer evidence, role result closure, metrics, and state-source boundaries.

### P2: Controlled Trial in Business Projects

Run only on real high/release tasks where campaign value is likely:

- release artifact with dirty worktree,
- security/permission change,
- broad audit,
- repeated context-loss or same-error loops.

Collect:

- reviewer count,
- accepted finding rate,
- false positive rate,
- time/token estimate,
- rework avoided,
- whether main Codex changed plan because of reviewer output.

### P3: Role Model Profiles

Only after campaign metrics exist:

- introduce profile enum,
- validate profile/risk compatibility,
- compare cheaper profiles against inherited-main reviewer results,
- promote only if accepted finding quality does not regress.

## Non-Goals

Do not implement:

- default dynamic workflow runner,
- LangGraph / CrewAI / AutoGen runtime,
- root workflow state JSON,
- live LLM eval in default CI,
- default multi-agent worker team,
- automatic implementation worker,
- persistent memory database,
- campaign files as task state,
- external reviewer without opt-in,
- cheap model for final release/security pass without proof.

## Risks and Mitigations

| risk | mitigation |
|---|---|
| Flow tax grows for standard tasks | Keep triggers high-risk only; default campaign count is 0. |
| Subagents create second state source | Campaign artifacts are derived; main Codex writes all state/disposition. |
| Token cost rises without quality gain | Require campaign metrics and accepted finding rate before expanding. |
| Cheap reviewer misses severe risk | Cheap profiles cannot final-pass security/release. |
| External reviewer leaks code/evidence | Require standing opt-in and sanitized packet only. |
| Dynamic plan runs too broad | Small-slice trial before broad campaign. |
| Findings become unverified noise | Require evidence level and optional adversarial verifier for severe findings. |

## Success Metrics

The dynamic-agent integration is successful only if real project data shows:

- higher rate of accepted reviewer findings on high/release tasks,
- fewer repeated errors caused by context loss,
- fewer missing evidence / waiver defects at ship-check,
- fewer release-source / dirty-worktree regressions,
- no increase in fast path / low task flow tax,
- campaign metrics show bounded time/token cost.

## Final Position

The workflow has integrated the safety half of dynamic agents well. The next improvement should integrate the effectiveness half:

```text
multi-viewpoint campaign
+ adversarial verification
+ campaign metrics
+ role model profiles after measurement
```

This should be done as artifactized, deterministic, opt-in governance first, not as a new runtime.
