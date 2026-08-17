# R3-S4 Remaining Wrapper Skill Route Retirement

Date: 2026-08-17  
Status: implemented on this branch; distribution/maintenance reduction only  
Architecture: `docs/2026-08-17-minimal-ledger-architecture.md`

## Decision

Retire `requirements-to-plan` and `ship-check` as active wrapper routes.

The protected results stay:

- a decision-ready requirement contract (G03 + core `task_plan` fields)
- a yes / conditional / no delivery statement bound to that contract (G17)

The Skill files remain compatibility pointers so existing installs do not break. They are not selected for new tasks.

## What changed

- `AGENTS.md` Strong Routing Table no longer points at those Skills.
- `context-select.py` selects G03 / G17 cards instead of the Skill bodies.
- Both Skills are 120-token compatibility markers.
- G17 no longer names a wrapper Skill as its detail owner.

## Not claimed

No hosted-model token, latency, or business-quality saving.  
Does not authorize three-file migration. The 2026-08-15 Minimal VERIFY and
reviewer-shadow results are historical / oracle-invalid and are not cited
here. Alignment-shadow remains inconclusive.

## Next

C02 smoke split, then M14 closeout tax, then a mechanical M09 — not more prompt.
