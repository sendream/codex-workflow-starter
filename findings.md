# Findings

## Active Task
- Active task id: `20260615-parser-inline-hardening`
- Status: completed

## Context
- Source: follow-up from the previous audit hardening work and current user approval to apply the recommended fixes.
- Boundary: workflow source repo only.
- Decision: make the small confirmed hardening changes now; do not broaden into a runtime, broad parser rewrite, or business project sync.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | `validate-evidence-waivers.py` and `validate-traceability.py` still used local table splitting that dropped rows containing escaped pipes. | S2 | accepted and fixed | RED temp fixture showed `ledger_rows=0` / `scenario_rows=0`; behavior eval now passes with escaped pipe fixtures. |
| F2 | Shell smoke/eval covered Python inline eval, but Node inline eval needed explicit regression coverage. | S2 | accepted and fixed | Added `node -e` smoke/eval cases for normal and `--approved` runs; command is rejected as `inline-eval`. |
| F3 | `--approved` could still be misread as approval for a high-permission tooling-map row that declared `Approval: none`. | S1 | accepted and fixed | Tool selection now marks high-permission Approval misconfiguration as `approval-policy-invalid` before execution, even with `--approved`. |
| F4 | Broadly migrating every remaining ad hoc Markdown parser would be a risky cleanup, not required for this fix. | S3 | accepted as deferred | Subagent parser precheck recommended only the highest-value first-phase validators. |
| F5 | Root three files still described the previous completed audit-hardening task. | S2 | accepted and fixed | This task now has a separate active task id and scoped evidence chain. |

## Multi-Agent Findings Disposition
| stage | reviewer perspective | finding | severity | main disposition |
|---|---|---|---|---|
| Pre-check | parser migration | First migrate `validate-evidence-waivers.py` and `validate-traceability.py`; avoid broad validator churn. | S2 | accepted |
| Pre-check | tooling safety | Explicitly test `node -e`, `--approved` unsafe-command rejection, and high-permission approval misconfiguration. | S1/S2 | accepted |
| Final review | workflow-source diff | No S0/S1/S2; S3 handoff text and unused helpers were cleaned up. | S3 | accepted and fixed |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Use the existing shared `markdown_table.py` for evidence/traceability table extraction with non-strict populated-task behavior. | It fixes escaped pipe handling without breaking flexible task Markdown. |
| D2 | Treat high-permission `Approval: none` as a configuration error, not something `--approved` can override. | `--approved` should only satisfy required approval for valid high-permission rows, not repair an unsafe policy declaration. |
| D3 | Keep inline interpreter eval blocked by default. | Inline eval is a shell-bypass equivalent for workflow-managed commands; explicit scripts are the safer route. |
| D4 | Defer broader parser cleanup. | The highest-risk paths are covered; wider migration should be its own low-risk cleanup task. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| shared parser adoption for evidence/traceability | promote | updates | implemented in validators and behavior evals | F1 | high | parser semantics change | Reduces row-loss risk in task evidence checks. |
| inline eval blocking fixtures | promote | updates | added Python behavior, Node smoke/eval, and approval-bypass coverage | F2/F3 | high | tooling command policy changes | Prevents unsafe command execution from silently regressing. |
| broad parser migration | defer | not-needed | keep as future targeted cleanup | F4 | medium | another validator proves parser drift causes real failures | Avoids churn and negative workflow maintenance cost. |

## Reboot Facts
- Active task `20260615-parser-inline-hardening` is completed.
- Scope is limited to this workflow source repository.
- No business project, deploy target, database, or global Codex Home was modified by this task.
- Current implementation is not committed.
