# Dynamic Agent Campaign

> Template file: `.agents/templates/multi-agent-campaign.md`.
> Generated campaign file: `.agent-state/runs/<run_id>/multi-agent-campaign/campaign.md`.
> Derived artifact only. Generated campaign artifacts must live under `.agent-state/runs/<run_id>/multi-agent-campaign/`.
> This is not a runner, not a second state source, and not authorization to start reviewers, run tools, edit files, deploy, push, or change task state.
> Authoritative task state remains `task_plan.md`, `findings.md`, and `progress.md`.

## Campaign Metadata
| field | value |
|---|---|
| campaign_id | 待填写 |
| active_task_id | 待填写 |
| run_id | 待填写 |
| risk_tier | high / release |
| impact_scope | external-system / cross-package / visible / file-linked |
| trigger | 2+ reviewers / explicit experiment / metrics collection / broad audit |
| selected_roles | release, security / qa / architecture / requirements |
| non_selected_roles | role + reason |
| created_by | main Codex |

## Campaign Boundary
- Campaign phases organize evidence only; they do not execute a workflow.
- Reviewer startup still follows Policy-Auto / task authorization, valid Agent Brief, valid Reviewer Policy, packet validation, runtime tool policy, and main Codex disposition.
- Do not create this artifact for a single reviewer unless collecting campaign metrics, running an explicit dynamic-agent experiment, or documenting broad-audit slices.
- External reviewer packets require standing / explicit opt-in and sanitizer-pass evidence before anything is sent to Gemini, Claude, or another third-party model.

## Hard Budgets
| field | value |
|---|---|
| max_reviewers | 2 |
| max_turns_or_messages | 3 turns / 10 messages |
| max_files_per_reviewer | 12 |
| max_findings_per_reviewer | 10 |
| max_elapsed_minutes | 20 |
| token_budget_class | low / medium / high / exact-if-available |
| stop_conditions | packet insufficient; secret suspicion; timeout; token budget reached |
| runtime_enforced_budget | hard-timeout / hard-turn-limit / hard-file-limit / prompt-soft-limit / manual-fallback |

## Role Reviews
| role | packet | packet validator artifact | result | linked_acceptance_ids | linked_scenario_ids | linked_slice_ids | main disposition |
|---|---|---|---|---|---|---|---|
| release | role-review/release/ | role-review/release/packet-validation.json | role-review/release/role-review-result.json | A1 / not-needed | S1 / not-needed | slice-1 / not-needed | accepted / rejected / needs-more-evidence / deferred |

## Disposition Summary
| finding / role | severity | evidence level | linked_acceptance_id | linked_scenario_id | linked_slice_id | case_class | main disposition | disposition_target |
|---|---|---|---|---|---|---|---|---|
| 待填写 | S0 / S1 / S2 / S3 | direct / indirect / unverified | A1 / not-needed | S1 / not-needed | slice-1 / not-needed | positive / negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract / not-needed | accepted / rejected / needs-more-evidence / deferred | progress.md#Role Review Summary / task_plan acceptance id / waiver id / evidence id |

## Metrics
Write machine-readable metrics to `metrics.json`. Do not hand-maintain metrics as task state.

## State Link
- Progress reference: `progress.md#Role Review Summary`
- Campaign disposition rows are derived copies / links only; final closure remains in the current task state.

## Validation
Run:

```sh
.agents/scripts/validate-dynamic-agent-campaign.py --root . --campaign .agent-state/runs/<run_id>/multi-agent-campaign --format json
```
