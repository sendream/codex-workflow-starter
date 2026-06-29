# Findings

## Active Task
- Active task id: `20260629-agents-thin-root-hardening`
- Status: submitted

## Context
- Trigger: user approved optimizing the project AGENTS layer after multi-agent / best-practice review.
- Boundary: source repo starter-pack only; no business project sync, no global Codex Home writes, no full profile hooks applied to this repo.
- Carried-forward state: previous skill/plugin governance changes remain unsubmitted in the working tree and must not be reverted.

## Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| OpenAI Codex AGENTS / Skills guidance | Persistent project instructions should stay compact; detailed reusable behavior belongs in progressive-disclosure skills / references. | used to justify thin-root enforcement |
| Anthropic effective agents guidance | Prefer simple, composable workflows; add complexity only when it improves reliability. | used to avoid adding runtime or runner behavior |
| Loop / harness engineering practice | Loops need observable state, stop conditions, and validation; they do not require default context bloat. | used to keep AGENTS as routing layer only |
| Local subagent review | Do light AGENTS slimming only: keep triggers, gate IDs, authorization boundaries; move execution detail to `workflow-details.md`. | accepted |
| Local validation subagent | Add smoke assertions so AGENTS slimming cannot accidentally remove G14/G16/G18 / Policy-Auto / Release Source anchors. | accepted |
| Post-fix multi-agent review | Semantic review found no issues; validation review requested smoke anchors for the new Push / Commit detail section and clearer carried-forward attribution. | fixed |
| Business project sync | 9 known local project paths were synced with full profile and audited; remote cloud target could not use key auth. | local sync complete; remote requires interactive/password auth |
| Multi-agent sync review | Two read-only reviewers found no S0/S1/S2 sync defects; hooks and fast smoke were valid across all 9 local projects. | accepted |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Keep `starter-pack/project/AGENTS.md` as the top-level authority, but enforce a 28 KiB thin-root budget. | Prevents slow context creep while preserving canonical routing. |
| D2 | Move Push Gate execution details to `workflow-details.md#Push / Commit / Delivery Cleanup`. | AGENTS should carry blocker principles, not command-level procedure. |
| D3 | Add smoke assertions for key AGENTS routing anchors. | Validators can otherwise pass even if the root trigger text is accidentally removed. |
| D4 | Avoid changing Role Reviewer / Release Source / Structural Index semantics in this task. | The request is convergence and cleanup, not behavior expansion. |
| D5 | Add smoke anchors for `workflow-details.md#Push / Commit / Delivery Cleanup`. | If the section is deleted later, AGENTS can stay thin but lose the detail owner; smoke should catch that drift. |
| D6 | Do not put cloud password into shell command/logs for remote sync. | SSH key auth failed for `msq@119.29.105.45`; remote sync should be retried with an interactive or safer credential path. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Thin-root cleanup could weaken high-risk triggers. | Preserve G14/G16/G18, Policy-Auto, Release Source, no-auto-index, Push Gate and Review boundary anchors in AGENTS; add smoke checks. | mitigated |
| Details moved from AGENTS could become hard to find. | Add a named `workflow-details.md` section for Push / Commit / Delivery Cleanup and keep Strong Routing references. | mitigated |
| New smoke hard budget could fail legitimate future changes. | This is intentional for thin-root governance; future details should move to references / skills. | accepted |
| Previous unsubmitted skill/plugin work could be overwritten. | Treat it as carried-forward baseline; only append thin-root changes. | monitored |
| Smoke file mixes carried-forward skill/plugin anchors with thin-root anchors. | `progress.md` now documents the split attribution; no file split is needed for this task. | mitigated |
| Remote cloud project remains unsynced in this run. | BatchMode SSH failed with `Permission denied`; no password was written into commands. | open |
| Existing business dirty state was not assessed. | `kxslyy` and `fish_asr` had tracked dirty files per reviewer; this task only synced workflow overlay, not business changes. | accepted |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updates | thin-root routing hardening | current task | high | project AGENTS routing changes | Keeps project AGENTS as concise canonical router. |
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | push/commit detail ownership | current task | high | Push Gate changes | Moves command-level Push Gate details out of AGENTS. |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | promote | updates | route-anchor smoke checks | current task | high | AGENTS budget / routing changes | Prevents silent root routing drift. |
