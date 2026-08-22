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
- `validate-role-review-packet.py`
- `validate-reviewer-assessment.py`
- `validate-workflow-trace-consistency.py`
- `validate-knowledge-promotion.py`
- `validate-dynamic-agent-campaign.py`
- `validate-task-archive-hygiene.py`
- `skill-curator-report.py`
- `tool-surface-budget-report.py`

These cover command routing, risk routing, Final Evidence Ledger, Verification Waivers, Behavior Scenarios, Verification Matrix, traceability rows, Release Artifact Source Gate rows, closeout task tables, command catalog configuration, docs fact-drift rows, reviewer packets and assessments, workflow traces, knowledge promotion, dynamic campaigns, task archives, and report-only skill/tool surfaces.

## Migration Rules

- Migrate one validator family at a time.
- Add or reuse a failing fixture before changing parser behavior.
- Prefer `parse_markdown_tables(..., strict=False)` for populated task files unless the validator is intentionally validating config shape.
- Use `strict=True` only for configuration-like files where malformed tables should fail closed.
- Preserve each script's existing key normalization unless the task explicitly changes that contract.
- Do not turn parser migration into a broad refactor or a new runtime dependency.

## Candidate Order

No candidate is currently scheduled. Add a new row only after confirming the script still has an active local Markdown table splitter; do not re-add `skill-curator-report.py` solely for removed dead helpers.

## Done Criteria Per Migration

- A fixture demonstrates the pre-existing parser drift or malformed-table behavior.
- The script uses `markdown_table.py` for table row parsing.
- Existing placeholder/template behavior is preserved.
- `verify-workflow-smoke.sh` or behavior eval covers the changed path.
- Root three files record the migration if it is part of a complex workflow-source task.
