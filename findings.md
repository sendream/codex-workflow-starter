# Findings

## Active Task
- Active task id: `20260705-workflow-sync-audit`
- Status: completed.

## Context
- Trigger: repeated real-project audits found issues that may be caused by business projects lagging behind the latest starter-pack, not by current source workflow defects.
- Boundary: source repo starter-pack only. This task does not sync business projects, edit global Codex Home, repair project-specific Source Root Registry rows, or generate legacy evidence artifacts.

## Root Cause Notes
| issue | current evidence | interpretation |
|---|---|---|
| Repeated “missing summary / manifest / old hook” findings can be stale. | Business projects may still carry older starter-pack files while source repo has newer fixes. | Need a sync-drift audit before assigning blame to workflow mechanisms. |
| `kxslyy_2` SessionStart exit 127 was not reproduced from current project `.codex/hooks.json`. | Current project hook path is workspace-absolute and reports no project hook issues; optional Codex Home audit flags `superpowers-claude-plugin-root-unset`. | This is an external plugin hook environment risk, not a starter-pack project hook regression. |
| `kxslyy_2` project root is not a Git worktree. | Audit reports `git_root=None` and a child Git worktree under `.worktrees/kxslyy-stage1-integrity`. | Source Root Registry / apply strategy must be judged against actual project topology. |
| `kxxwpt` still has CodeGraph-related project drift. | Audit reports dirty `.codegraph/.gitignore` under child Git roots. | Structural Index cleanup is a current project hygiene issue, but not a reason to rework the starter-pack mechanism again. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add `workflow-sync-audit.py` as a source-level read-only diagnostic. | It gives a repeatable way to separate unsynced starter-pack drift from genuine workflow design defects. |
| D2 | Make strict mode fail only on actionable current sync / hook / external-hook errors. | Historical run manifest gaps and Source Root drift are important diagnostics, but should not be confused with “starter-pack sync failed.” |
| D3 | Document the audit in `starter-pack/README.md` instead of adding it to default hooks. | Keeps it explicit, low-tax, and non-runtime. |
| D4 | Cover the new script in `verify-starter-pack-contract.sh`. | Contract test prevents future removal or weakening of the non-Git hook and external hook diagnostics. |
| D5 | Treat non-protected workflow hash drift as strict sync failure. | A file can exist but still be old; this is the core “source fixed but project not synced” failure mode. |
| D6 | Classify project `.gitignore` drift separately. | Starter apply protects existing project `.gitignore`; normal project-specific drift must not look like workflow-source drift. |
| D7 | Redact raw hook commands in report output. | Hook commands can contain private paths or sensitive shell text; issue kind and command hash are enough for diagnosis. |
| D8 | Run Git queries with `GIT_OPTIONAL_LOCKS=0` and `core.fsmonitor=false`. | Keeps Structural Index dirty checks as close to read-only as Git allows. |

## Risks
| risk | mitigation | status |
|---|---|---|
| The audit could become another workflow gate. | Script declares report-only / not runner / not state source; README describes explicit use only. | mitigated |
| Source Root / Structural Index checks could be noisy. | Placeholder rows are skipped; issues are warnings unless paired with hard sync/hook failures. | mitigated |
| External Superpowers hook issue cannot be fixed from starter-pack. | Audit reports it only when `--codex-home` is supplied; it does not edit global plugin files. | accepted |
| Comparing protected project references could overwrite project knowledge. | Protected references are reported separately as `protected_reference_drift`, not treated as ordinary workflow-controlled file changes. | mitigated |
| Real project sample rows could be mistaken for business project state. | Root three files describe them as local one-time audit samples only, not business source of truth. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/README.md` | promote | updates | updated | current task | high | sync / deployment workflow changes | sync-audit-contract-20260705 | Users need an explicit read-only audit before judging real-project workflow defects. |
| `starter-pack/scripts/workflow-sync-audit.py` | promote | new | added | current task | high | sync drift / hook diagnostics change | sync-audit-contract-20260705 | Encodes repeated audit lessons without turning them into business-project fixes. |
