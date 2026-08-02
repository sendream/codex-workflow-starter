# GHB r11 Reproducible Source Binding Design

## Status and decision

This is a bounded Task74 remediation design. The r10 independent global-M0 review failed closed before creating a review record: its held \`source_binding\` included one nonignored, untracked historical review record that was not part of the source bundle. A clean source-bundle recovery therefore reconstructed a different source-binding, Instrument Policy and Suite digest.

The failure is a producer-closure defect, not a verifier or reviewer error. The r10 handoff, its local results and every downstream gate remain stale and must not be reused. This design does not authorize a model trial, M1/M2, Qualification, Attestation publication, Phase 1B, or production activity.

## Decision

For a formal Phase1A source freeze, the repository must contain no nonignored untracked path. Both Producer A and Verifier B apply this rule independently. Ignored runtime state such as \`.agent-state/\` remains outside Git status and does not affect the binding.

The existing \`unrelated_untracked_paths\` field stays in the wire shape for compatibility, but every successful formal binding contains an empty list. It is not a channel for environment-dependent information.

This is intentionally stricter than excluding unrelated files from the digest. The formal source bundle is meant to be portable and reproducible; permitting any visible untracked path lets a producer bind data which a clean consumer cannot reconstruct. The check runs only during the zero-model formal freeze and does not add ordinary workflow tax.

## Scope

The repair has four bounded stages.

1. Add A-side and B-side RED regressions proving that an ignored runtime file is harmless but a visible untracked file makes source observation fail.
2. Make the two independent source binders fail closed for every nonignored untracked path while preserving current tracked-source-drift checks and the compatible empty \`unrelated_untracked_paths\` field.
3. Preserve the known stale r8 review record under ignored historical evidence, remove it from the visible repository root, and record its original path and SHA-256. Nothing is deleted without an archived copy.
4. From the resulting clean implementation commit, create an entirely new r11 runtime bundle, Phase1A state/report, source bundle and handoff; independently reopen/repack and then obtain a new isolated global-M0 review. r10 is retained only as failed historical evidence.

## Non-goals

- No change to task, Arm, Oracle, Candidate, Sandbox, Evaluator, Verifier result semantics, or the g9 immutable baseline.
- No database, service, model call, new dependency, branch, worktree or business-project modification.
- No reuse or mutation of r10 state, report, runtime bundle, source bundle, handoff, review result or Attestation sink.
- No claim that the source-binding repair itself establishes M0. A fresh, independent r11 review remains required.

## Invariants and failure behavior

| Situation | Producer A | Verifier B | Result |
| --- | --- | --- | --- |
| Clean repository | binds committed closure | recomputes same closure | binding may proceed |
| Ignored \`.agent-state/\` artifact | absent from Git status | absent from Git status | binding may proceed |
| Untracked file within benchmark closure | rejects \`untracked source\` | rejects \`untracked benchmark source\` | freeze stops |
| Other nonignored untracked file | rejects \`untracked repository state\` | rejects \`untracked repository state\` | freeze stops |
| Tracked selected source drift | rejects | rejects | freeze stops |
| r10 artifact presented as r11 | digest/source mismatch | rejects | review stops |

The condition is evaluated before Authority, Instrument Policy and Suite digests are constructed. Consequently a successful source-binding contains \`unrelated_untracked_paths=[]\`, and a clean source-bundle recovery observes the same canonical value.

## Evidence and exit criteria

The code repair is complete only when:

- A-side and B-side tests demonstrate RED before implementation and GREEN after it;
- both independent binders reject the same visible untracked file;
- ignored runtime state remains accepted;
- the focused source-binding suite, relevant Phase1A tests, g9 immutable baseline, script syntax checks, repository self-check and \`git diff --check\` have fresh recorded exit status;
- the historical record is present in ignored archival evidence with its source-path and SHA-256 recorded, while \`git status --porcelain=v1 --untracked-files=all\` is empty before r11 freeze;
- r11 uses a new implementation commit and all new formal outputs have new paths and newly calculated digests;
- a fresh isolated reviewer independently verifies the r11 source bundle, reruns Verifier B, and issues a bounded PASS record before Task70 can resume.

Until the last condition holds, the active status remains:

\`\`\`text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
\`\`\`

