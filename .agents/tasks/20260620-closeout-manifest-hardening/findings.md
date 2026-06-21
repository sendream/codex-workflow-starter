# Findings

## Active Task
- Active task id: `20260620-closeout-manifest-hardening`
- Status: completed

## Context
- Source: user observed that completed-task archive and run manifest gaps repeatedly reappeared in real projects, especially quant.
- Evidence basis: multi-agent review found the failure was structural: closeout/archive expectations were mostly documented but not routed hard enough, command PASS evidence allowed unreplayable manual notes, and the workflow lacked a low-friction command capture helper.
- Boundary: workflow source repo only; no business project files, default dynamic runner, auto hook, or external dependency changes.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Closeout/archive was treated as a late optional discipline, so completed tasks could stay active or skip archive-ready/archive-deferred decisions. | S1 | accepted / added G21 closeout routing, post-submit checks, and stricter closeout trigger detection | subagent closeout review + diff |
| F2 | Command PASS evidence could be recorded as `manual note: ... exit 0`, making later review unable to replay or inspect raw output. | S1 | accepted / evidence validator now rejects command-like manual notes; progress template and skills require manifest-backed command evidence | behavior eval + manifest-backed validation |
| F3 | The workflow lacked a lightweight safe command capture path, so asking for manifests without a helper would add friction and encourage bypassing. | S1 | accepted / added `capture-run-command.py` with safe argv execution and manifest output | generated manifests + strict run-manifest validator |
| F4 | A broad closeout fix could accidentally tax fast path and ordinary standard tasks. | S2 | accepted / strict closeout remains trigger-based; ordinary standard no-trigger fixture passes | behavior eval |
| F5 | Existing smoke did not assert the new command-capture helper was part of the starter pack. | S2 | accepted / smoke now checks `capture-run-command.py` exists | smoke manifest |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Fix the recurring issue at routing, template, validator, helper, and eval levels. | Repeated misses indicate a harness gap rather than a one-off operator mistake. |
| D2 | Keep closeout strictness conditional. | Protects fast path and ordinary standard tasks from release-grade process tax. |
| D3 | Treat command PASS evidence differently from true manual QA. | Command execution can and should be replayably captured; human visual/manual checks may still be recorded as manual evidence or MANUAL status. |
| D4 | Add a safe argv capture helper instead of shell-based capture. | Avoids reintroducing shell execution risks recently removed from tooling-router. |
| D5 | Use deterministic eval/smoke coverage rather than a hook that auto-runs closeout. | Maintains low-dependency starter-pack boundaries and avoids hidden automation. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `AGENTS.md` | promote | updates | updated | F1 | high | closeout routing changes | Adds G21 closeout and post-submit routing as workflow hard rules. |
| `workflow-details.md` | promote | updates | updated | F1-F3 | high | closeout/evidence policy changes | Documents closeout, post-submit, and command evidence capture policy. |
| `progress.md` template | promote | updates | updated | F2-F3 | high | evidence ledger schema changes | Guides future tasks away from manual-note command PASS evidence. |
| `capture-run-command.py` | promote | new | added | F3 | high | command evidence capture changes | Provides low-friction manifest-backed command evidence. |
| `validate-task-closeout.py` | promote | updates | updated | F1,F4 | high | closeout trigger changes | Makes post-submit and lifecycle-triggered closeout auditable. |
| `validate-evidence-waivers.py` | promote | updates | updated | F2 | high | evidence policy changes | Rejects unreplayable command PASS manual notes. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| workflow miss | already-covered | validator | routing-gap | quant project review + subagent closeout audit | completed tasks leave root active state or record archive-ready/archive-deferred | misses repeated after prior doc-only fixes | current | task-closeout-gate | 2026-06-20 | current task | G21 closeout routing | already-covered:case-52-task-closeout-gate.md | not-needed | fixed in routing/template/validator/eval |
| evidence gap | already-covered | behavior eval | validator-gap | quant project review + subagent evidence audit | command PASS cites run manifest or durable artifact | manual-note command evidence kept recurring | current | command-evidence-manifest | 2026-06-20 | current task | evidence validator | already-covered:case-24 + behavior eval | not-needed | fixed with validator + capture helper |

## Reboot Facts
- Current active task is `20260620-closeout-manifest-hardening`.
- Scope is workflow source repo only.
- The repair adds G21 closeout routing, post-submit closeout checks, strict command PASS evidence requirements, and a safe run manifest capture helper.
- It intentionally does not add default hooks, runners, business-project migration, or fast path closeout tax.
- Validation evidence is captured under `.agent-state/runs/20260620-closeout-*`.
- Source changes were pushed to `origin/main`; latest workflow overlay was synced to all known business projects and non-git hook roots were corrected to `workspace-absolute`.
