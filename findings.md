# Findings

## Active Task
- Active task id: `20260615-audit-hardening-p0-p1`
- Status: completed

## Context
- Source: third-party technical audit report and second-round feedback, followed by independent research and multi-agent verification.
- Boundary: workflow source repo only.
- Decision: implement accepted starter-pack P0/P1 hardening without converting this project into an enterprise runtime.

## Resolved Audit Findings
| id | finding | severity | final disposition | evidence |
|---|---|---|---|---|
| A1 | `tooling-router.py` read Markdown commands and executed them through the shell. | S1/P0 | accepted and fixed | `tooling-router.py` now parses argv, rejects shell metacharacters/re-entry, and uses `subprocess.run(..., shell=False)`. |
| A2 | Markdown table parsing was duplicated with ad hoc `split('|')` logic. | S2/P1 | accepted and partially standardized | Added shared `markdown_table.py`; migrated tooling-router and workflow routing paths with escaped pipe/code-span tests. |
| A3 | Run manifest observability fields were incomplete. | S2/P1 | accepted with low-tax scope | Tooling-router manifests now include duration/tool runtime/block/redaction/token/cost placeholders; validator warns, not blocks. |
| A4 | CI/eval/supply-chain hardening had targeted gaps. | S2/P1 | accepted and fixed in targeted form | Added malicious command fixtures and pinned GitHub Actions to full commit SHAs. |
| A5 | `apply-starter-pack.sh` had no backup/rollback manifest. | S2/P1 | accepted and fixed | Added backup manifest, rollback, root/path validation, force-safe behavior, and global rollback support with explicit `--global-dir`. |
| A6 | Enterprise runtime concerns such as fail-closed hooks, typed runtime state, tool broker, reviewer runner, and external tracing. | S3/P2 | deferred | Kept out of default starter-pack to preserve low-dependency workflow harness scope. |

## Multi-Agent Findings Disposition
| stage | reviewer perspective | finding | severity | disposition |
|---|---|---|---|---|
| Pre-check | tooling security | P0 shell execution risk existed and was exploitable with command chaining. | S1 | accepted and fixed. |
| Pre-check | parser reliability | Table parsing drift existed across tooling/router paths. | S2 | accepted; first-phase shared parser added. |
| Pre-check | CI/apply/observability | Floating CI actions, missing rollback, and low observability were real starter-pack gaps. | S2 | accepted and fixed in scoped form. |
| Post-check | tooling security | `env -S` and wrapper shell re-entry were not fully blocked. | S1 | accepted and fixed. |
| Post-check | apply rollback | Rollback trusted manifest roots too much and global rollback needed explicit handling. | S1/S2 | accepted and fixed. |
| Post-check 2 | tooling security | `Tool Registry` malformed/missing coverage could fail-open, and interpreter inline eval such as `python3 -c` could re-enter execution. | S0/S1/S2 | accepted and fixed with strict registry parse, coverage blockers, inline-eval rejection, and new smoke/eval fixtures. |
| Final review | tooling security | Post-check 2 re-review found no remaining S0/S1/S2; `node -e` was also verified by temporary probe. | none | pass. |
| Final review | apply/rollback and boundary | No remaining S0/S1/S2; no second state source or default runner introduced. | none | pass. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | P0 focuses on safe argv execution and fail-closed unsafe command handling in `tooling-router.py`. | This is the only confirmed starter-pack-level hard security risk from the audit. |
| D2 | Keep the three Markdown files as active task source of truth. | Root canonical JSON would create a second state source and heavier runtime dependency. |
| D3 | Add derived observability only under run artifacts. | Improves auditability without changing workflow authority. |
| D4 | Preserve default soft-hook posture. | Fail-closed hooks belong in a future enterprise profile, not the base/full starter-pack path. |
| D5 | Add rollback safety to starter-pack application instead of a new runtime. | It reduces adoption risk without changing the workflow execution model. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `tooling-router` safe argv execution | promote | updates | implemented in source and evals | A1 | high | tooling execution policy changes | Security-critical starter-pack behavior. |
| shared Markdown table parser | promote | new | implemented for high-impact paths; broader migration can remain incremental | A2 | high | parser semantics change | Reduces validator/tooling drift. |
| low-tax run manifest observability | promote | updates | implemented as optional/warning-level fields | A3 | medium | run manifest schema changes | Improves auditability without fast-path tax. |
| apply rollback manifest | promote | new | implemented in apply script and behavior fixtures | A5 | high | apply script behavior changes | Reduces starter-pack deployment risk. |
| enterprise runtime features | defer | not-needed | keep as future enterprise profile only | A6 | medium | project positioning changes | Avoids negative scope creep in starter-pack. |

## Reboot Facts
- Active task `20260615-audit-hardening-p0-p1` is completed.
- Scope was limited to this workflow source repository.
- No business project, deploy target, database, or global Codex Home was modified by this task.
- Changes are implemented and validated locally, but not committed unless the user requests commit/push.
