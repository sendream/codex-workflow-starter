# M09 Mechanical Claim Bound Result

Date: 2026-08-17  
Status: implemented on this branch; quality-invariant interlock only  
Architecture: `docs/2026-08-17-minimal-ledger-architecture.md`

## Decision

A command PASS / COMPLETE claim is not a self-report. It must cite
`.agent-state/runs/<run_id>/manifest.json` (or a durable run artifact), or
use an explicit incomplete / waived / manual / not-applicable status.

This is a script, not an AGENTS.md paragraph. The 2026-08-15 prompt-only
VERIFY canary is historical / oracle-invalid and does not prove prompt
failure. Claim integrity still needs a mechanical bind or an external
oracle; this slice is that bind, not a rescoring of the old canary.

## What changed

- Added `.agents/scripts/validate-claim-evidence.py`.
- High/release closeout invokes it once as the `claim_evidence` fact domain.
- The same script can run on any `progress.md` without `--strict-trigger`.
- G10 and the validator map point at the script. No new always-on prose.

## Preserved

- Final Evidence Ledger still exists in the three files until a new D1
  freeze is authorized after this interlock is in use.
- Reviewer remains optional / not default because there is no positive
  benefit evidence for a default path. The 2026-08-15 reviewer-shadow
  result is historical / oracle-invalid and is not that proof.
- D1 state migration is still not authorized. This slice does not change the three
  files' shape.

## Not claimed

No hosted-model token or quality win until a new hidden-oracle study uses
this check. File presence is not that study.

## Verification

- Valid closeout fixture still passes and executes `claim_evidence`.
- Manual-note command PASS fixture fails the standalone validator.
- Local Skill digest refresh after Gate Card / context-memory edits: pass.

## Next

A new D1 freeze is now *allowed to be designed*. It is not authorized by
this slice. Do not migrate state until a hosted hidden-oracle study uses
this mechanical bound.
