# M16 Durable Knowledge Ceremony Result

Date: 2026-08-17  
Status: implemented on this branch; default-path ceremony retirement only  
Architecture: `docs/2026-08-17-minimal-ledger-architecture.md`

## Decision

Keep durable knowledge. Retire the promotion table as a default recovery
path.

Known-bad and project conventions still land in `common-pitfalls.md` /
`project-conventions.md`. That is the recovery path. A Knowledge Promotion
table is optional and only when this slice actually promotes a conclusion
into those files.

`validate-knowledge-promotion.py` stays installed for explicit use
(`--source-closeout` or a filled table). It is no longer part of default
closeout or default root-state self-check.

## What changed

- Root-state self-check no longer runs the promotion validator.
- Context-memory and lifecycle-recovery no longer say closeout must fill a
  promotion decision.
- Validator map trigger is explicit promotion / a filled table, not every
  high/release task.

## Preserved

- `common-pitfalls.md`, `project-conventions.md`, and the other reference
  files.
- The promotion validator, templates, archive field, and case-41 as an
  explicit tool.
- `--source-closeout` can still run the validator.

## Not claimed

No hosted-model token, latency, or business-quality saving.  
Does not delete durable knowledge. Does not authorize three-file migration.

## Next

Mechanical M09: PASS/COMPLETE bound to a run manifest or explicit incomplete.
