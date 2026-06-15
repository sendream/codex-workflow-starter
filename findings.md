# Findings

## Active Task
- Active task id: `20260615-p1-closeout-ci-parser-docs`
- Status: completed

## Context
- Source: third-party follow-up review after commit `60175aa`.
- Boundary: workflow source repo only.
- Decision: accept the still-valid P1 closeout items, while treating the old-commit parser findings as partly superseded by the latest commit.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Review referenced old commit `41470d9`; latest HEAD already includes parser/inline tooling hardening at `60175aa`. | S3 | noted | Git log shows latest commit is `60175aa`. |
| F2 | CI lacked macOS / Windows lightweight smoke coverage. | S2 | accepted and fixed | Added `lightweight-cross-platform` job with `macos-14` and `windows-2022`. |
| F3 | README did not clearly show rollback usage for `apply-starter-pack.sh`. | S3 | accepted and fixed | Added rollback command, `--force`, changed-after-apply, and `--global-dir` notes. |
| F4 | Parser migration remains first-phase, not all validators migrated. | S2 | accepted as follow-up, not fixed broadly | Added `docs/parser-migration-follow-up.md`; did not do risky full migration. |
| F5 | GitHub Actions cloud run status could not be confirmed from this environment. | S3 | accepted as limitation | Local `gh` unavailable; do not claim cloud CI pass. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add lightweight cross-platform CI instead of full cross-platform smoke/eval. | Reduces portability risk without creating high CI cost or brittle Windows/browser claims. |
| D2 | Document rollback in starter-pack README. | The script feature already exists; users need an obvious recovery path. |
| D3 | Track parser migration as a source-repo checklist. | Prevents forgetting the remaining local parsers without turning cleanup into a delivery gate. |
| D4 | Defer all-validator parser migration. | Broad migration has higher regression risk than value for this closeout task. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| cross-platform lightweight CI | promote | new | added workflow job and contract assertions | F2 | medium | CI platform behavior changes | Helps catch portability issues without full matrix cost. |
| starter-pack rollback usage | promote | updates | documented in README | F3 | high | apply script behavior changes | Improves recovery during workflow sync. |
| parser migration follow-up | defer | updates | tracked in source docs, not a gate | F4 | medium | next parser-related validator task | Avoids broad cleanup churn while preserving next-step visibility. |

## Reboot Facts
- Active task `20260615-p1-closeout-ci-parser-docs` is completed.
- Scope is limited to this workflow source repository.
- No business project, deploy target, database, or global Codex Home was modified by this task.
- Current implementation is not committed.
