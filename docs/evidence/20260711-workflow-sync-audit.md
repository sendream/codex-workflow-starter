# Workflow Distribution Audit - 2026-07-11

> Durable summary for the post-submit distribution of source revision `469163a`.
> This is evidence of workflow overlay synchronization only. It is not business-code validation, deployment approval, or a new task state source.

## Targets

| target | profile / hooks | protected files | workflow drift after sync | full smoke | rollback manifest |
|---|---|---|---|---|---|
| `/home/lsy/quant` | full / git-root | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T021830Z/backup-manifest.json` |
| `/home/lsy/kxxwpt` | full / workspace-absolute | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T021850Z/backup-manifest.json` |
| `/home/lsy/kxslyy_2` | full / workspace-absolute | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T021910Z/backup-manifest.json` |
| `/home/lsy/screen` | full / workspace-absolute | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T021930Z/backup-manifest.json` |
| `/home/lsy/fish_asr` | full / git-root | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T021950Z/backup-manifest.json` |
| `/home/lsy/kx_screen` | full / git-root | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T022009Z/backup-manifest.json` |
| `/mnt/c/users/admin/desktop/kaifa/kxslpt/kxslyy` | full / git-root | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T022029Z/backup-manifest.json` |
| `msq@119.29.105.45:/home/msq/kylin_safeops` | full / detected project strategy | unchanged | missing=0, changed=0, hook issues=0 | pass | `.agent-state/runs/apply-starter-pack_20260711T022458Z/backup-manifest.json` |

## Boundaries

- Apply used `--profile full --merge-hooks --overwrite` and did not use `--overwrite-references` or `--overwrite-gitignore`.
- Root `task_plan.md`, `findings.md`, `progress.md`, protected project references, and `.gitignore` were hashed before and after synchronization; no protected file changed.
- Existing business worktree changes and active task state were preserved. No business source, deployment, database, secret, branch, commit, or push operation was performed in a target project.
- CodeGraph remained the already-installed system capability; synchronization updated workflow governance and scripts but did not install or run indexing/watch jobs.

## Audit Interpretation

- Every target has zero missing or changed workflow-controlled files after synchronization and zero hook issues.
- Post-sync audit status is `warn`, not `fail`. Local warnings are existing archive/run-manifest debt or Structural Index pilot metadata. Remote `kylin_safeops` reports one existing source-root registry warning.
- Seven local targets and the remote target passed full overlay smoke.
- The remote smoke initially waited for stdin because the audit SSH session allocated a TTY; sending EOF completed the fixture. This was an execution-harness artifact, not a target workflow failure.

## Source CI Boundary

- `origin/main` and local `main` resolved to `469163a09a334488b35ace93c2f15ee3359eff65` before this evidence-only follow-up commit.
- The connected GitHub status surface returned no status/check records for the push, and the available workflow-run connector only exposes pull-request-triggered runs. Cloud Actions completion therefore remains unverified from this environment.
- A tracked-only clean checkout independently passed both `verify-workflow-self-check.sh --source-closeout` and `--all`, covering the same source contract without local ignored artifacts.
