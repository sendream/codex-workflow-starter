# Parser Migration Follow-Up

Status: follow-up checklist, not a gate.

This document tracks the remaining incremental migration from local Markdown table splitters to `starter-pack/project/.agents/scripts/markdown_table.py`. It is a source-repo maintenance checklist only. It is not a delivery gate, not a project runtime rule, and not a second workflow state source.

## Current Baseline

Already migrated shared-parser paths:

- `tooling-router.py`
- `workflow_routing.py`
- `validate-evidence-waivers.py`
- `validate-traceability.py`
- `validate-release-artifact-source.py`
- `validate-task-closeout.py`
- `validate-command-catalog.py`
- `validate-doc-fact-drift.py`

These cover command routing, risk routing, Final Evidence Ledger, Verification Waivers, Behavior Scenarios, Verification Matrix, traceability rows, Release Artifact Source Gate rows, closeout task tables, command catalog configuration, and docs fact-drift rows.

## Migration Rules

- Migrate one validator family at a time.
- Add or reuse a failing fixture before changing parser behavior.
- Prefer `parse_markdown_tables(..., strict=False)` for populated task files unless the validator is intentionally validating config shape.
- Use `strict=True` only for configuration-like files where malformed tables should fail closed.
- Preserve each script's existing key normalization unless the task explicitly changes that contract.
- Do not turn parser migration into a broad refactor or a new runtime dependency.

## Candidate Order

| priority | candidate | reason | suggested strictness |
|---|---|---|---|
| 1 | `validate-role-review-packet.py` | High-risk reviewer packets contain policy/evidence tables and should parse escaped pipes consistently. | strict for packet policy/config tables; non-strict for narrative evidence rows |
| 2 | `validate-reviewer-assessment.py` | Reviewer start authority and Role Review Summary parsing is high-impact for Policy-Auto behavior. | non-strict for task files |
| 3 | `validate-workflow-trace-consistency.py` | Workflow Trace rows are evidence-routing metadata and should handle escaped pipes. | non-strict for task files |
| 4 | `validate-knowledge-promotion.py` | Knowledge rows may include references, refresh notes, and relation text. | non-strict for task files |
| 5 | `validate-dynamic-agent-campaign.py` | Campaign artifacts are derived metadata and should be validated consistently when used. | strict for manifests/config, non-strict for summaries |
| 6 | `validate-task-archive-hygiene.py` | Archive summaries should be summary-first and parser-consistent, but legacy archives must warn rather than block unrelated work. | non-strict by default; strict for new archives |
| 7 | report-only helpers such as `skill-curator-report.py` and `tool-surface-budget-report.py` | Lower-risk reports should migrate last because parser drift here is less likely to block delivery. | non-strict / report-only |

## Done Criteria Per Migration

- A fixture demonstrates the pre-existing parser drift or malformed-table behavior.
- The script uses `markdown_table.py` for table row parsing.
- Existing placeholder/template behavior is preserved.
- `verify-workflow-smoke.sh` or behavior eval covers the changed path.
- Root three files record the migration if it is part of a complex workflow-source task.
