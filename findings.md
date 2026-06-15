# Findings

## Active Task
- Active task id: `20260615-quant-feedback-closeout-hardening`
- Status: validation complete

## Context
- Source: recent quant project practice review plus multi-agent audit of current workflow mechanisms.
- Boundary: workflow source repo only.
- Decision: implement generic workflow hardening only; do not patch quant-specific behavior into starter templates.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Started reviewer could be represented as started while strict closeout only checked packet existence, not reviewer result artifact. | S1 | accepted and fixed | `validate-role-review-packet.py --require-result`, normal and campaign role-review closeout behavior eval |
| F2 | Repeated waivers could remain normal risk acceptance without forcing same-class Tooling Gap Debt. | S1 | accepted and fixed | repeated waiver same-class and unrelated-debt behavior eval |
| F3 | External-content-derived command usage needed closeout proof that the boundary artifact was generated and validated from both progress evidence and task plan contracts. | S2 | accepted and fixed | external content closeout behavior eval |
| F4 | release UI/browser work needed a closeout guard for passing durable UI/browser evidence or ship-accepted waiver. | S2 | accepted and fixed | release UI/browser closeout behavior eval |
| F5 | CodeGraph trial output needed explicit pilot effect metrics before being used as workflow evidence. | S2 | accepted and fixed | workflow trace CodeGraph trial metrics behavior eval |
| F6 | full profile active task detection only handled older key-value style and could miss `# Active Task:` headings. | S2 | accepted and fixed | full profile temp apply smoke |
| F7 | run manifest observability should stay low-tax warning-only. | S3 | confirmed and covered | run manifest behavior eval |
| F8 | Campaign reviewer closeout could miss `campaign-manifest.json` paths and skip campaign result validation. | S1 | accepted and fixed | dynamic campaign manifest closeout behavior eval |
| F9 | release UI/browser and external-content artifacts needed root-bound path checks and broader UI signal sources. | S2 | accepted and fixed | UI outside-artifact, Behavior Scenario signal, and escaped boundary behavior evals |
| F10 | CodeGraph query-only trial evidence needed explicit authorization in addition to metrics/source confirmation. | S2 | accepted and fixed | CodeGraph query-only metrics-without-auth behavior eval |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Require reviewer result artifact only when reviewer is typed as started, including campaign packet paths. | Avoids making assessment-only / not-started reviewer paths heavier while making started reviewer output auditable. |
| D2 | Treat repeated waiver threshold as strict-trigger and require debt to match the repeated waiver class. | Prevents unrelated Tooling Gap Debt from masking repeated release/high risk acceptance. |
| D3 | Enforce external-content boundary at closeout, not at every command table row. | Catches risky delivery claims while keeping planning flexible. |
| D4 | Narrow release artifact signal wording in Workflow Trace validator. | Prevents false positives such as reviewer `Input package`. |
| D5 | Keep CodeGraph as trial-first with metrics, not a default core gate. | Measures value/cost before increasing daily workflow tax. |
| D6 | Validate referenced campaign manifests in strict closeout, but do not introduce a campaign runner. | Keeps dynamic-agent campaign as derived artifact while making started campaign reviews auditable. |
| D7 | Reject root-escaping UI/browser artifacts and external-content boundary paths. | Evidence must be durable and replayable from the project evidence boundary. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| closeout reviewer result artifact | promote | new | validator + template rule | F1 | high | reviewer result contract changes | Started reviewer claims must be auditable. |
| repeated waiver Tooling Gap Debt | promote | new | validator rule | F2 | high | waiver policy changes | Prevents repeated risk acceptance from becoming normal. |
| external content closeout boundary | promote | confirms | validator + template rule | F3 | high | external-content boundary changes | External tool text cannot authorize commands. |
| CodeGraph trial metrics | promote | updates | trace validator rule | F5 | medium | CodeGraph trial policy changes | Keeps CodeGraph value measured before broader adoption. |
| dynamic campaign closeout validation | promote | new | validator rule | F8 | medium | dynamic-agent campaign policy changes | Campaign artifacts stay derived but must be validated when cited at closeout. |

## Reboot Facts
- Active task `20260615-quant-feedback-closeout-hardening` is validation complete.
- Scope is limited to this workflow source repository.
- Latest local verification after final multi-agent review fixes: py_compile, behavior evals, workflow evals, base smoke, full profile temp apply smoke, self-check, strict closeout, and active migration passed on 2026-06-15.
- No business project, deploy target, database, or global Codex Home was modified by this task.
- Current implementation passed local validation and is ready for commit / push.
