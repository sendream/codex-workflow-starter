# M14 Closeout Orchestrator Tax Result

Date: 2026-08-17  
Status: implemented on this branch; distribution/maintenance reduction only  
Architecture: `docs/2026-08-17-minimal-ledger-architecture.md`  
Baseline: C02 smoke split on this branch

## Decision

`validate-task-closeout.py` remains the high/release/external explicit closeout
entry. It no longer re-runs mechanisms that have their own owners:

- Knowledge Promotion → M16 / `validate-knowledge-promotion.py`
- Docs fact drift → `validate-doc-fact-drift.py` when a documented future-work
  claim is actually implemented

Those validators stay installed and independently invokable. Closeout does not
delete them and does not become a second state source.

## What changed

- Removed `knowledge_promotion` and `doc_fact_drift` from the default strict
  fact-domain list. Remaining default children: traceability, workflow_trace,
  evidence_waivers, reviewer_assessment, review_authorization. Conditional
  children (release, external-content, role packet, campaign, run manifest,
  archive) are unchanged and still referenced-only.
- Closeout child-validator inventory: 14 → 12.
- Case 52, validator map, and lifecycle-recovery no longer claim those two
  domains are part of the closeout bundle.
- Behavior eval asserts the two names are absent from `fact_domain_execution`.

## Preserved

- high/release/external still fail-closed for ledger, manifest, lifecycle,
  traceability, Workflow Trace, waivers, reviewer assessment, and review
  authorization.
- R5-M14 post-commit wording stays deleted.
- M26 execution-loop governance stays deleted.
- Workflow Trace and Final Evidence Ledger are still not retired.

## Not claimed

No hosted-model token, latency, or business-quality saving.  
Does not authorize three-file migration. The 2026-08-15 Minimal VERIFY
result is historical / oracle-invalid and is not cited here.

## Verification

- Valid high-risk closeout fixture: pass; executed
  `traceability`, `workflow_trace`, `evidence_waivers`,
  `reviewer_assessment`, `review_authorization`.
- Coverage-map inventory refreshed for the 12 remaining closeout invocations
  and the new behavior expectation.

## Next

M16: keep known-bad / conventions; retire promotion-table ceremony from the
default recovery path. Then mechanical M09.
