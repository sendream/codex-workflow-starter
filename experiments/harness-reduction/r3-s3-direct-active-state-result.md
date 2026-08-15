# R3-S3 Direct Active-State Maintenance Result

Date: 2026-08-15  
Status: candidate retained for Minimal Harness A/B; causal net benefit not yet claimed

## Decision

Retire `planning-with-files` as an active policy-wrapper route while preserving
the current three-file task-state model. New complex tasks now reach the active
snapshot, root task files, core templates, and triggered workflow references
directly from `AGENTS.md` and `context-select.py`.

This slice does **not** reverse the D1 result. `task_plan.md`, `findings.md`, and
`progress.md` remain the active representation until a replacement passes the
absolute quality and recovery oracles.

## Impact boundary

- Base: active route, templates, references, cases, and compatibility Skill.
- Full: one smoke assertion follows the compatibility-only contract.
- Global: unchanged.
- GHB: frozen and untouched.

## What changed

- Removed the conditional `planning-with-files` read from complex, planning,
  and handoff selection.
- Replaced the active Skill procedure with a compatibility-only pointer for
  older installed routes. It is not selected for new tasks.
- Removed `planning-with-files mode` and the retired `project-context` /
  `planning-with-files` Workflow Trace rows from new full templates.
- Reworded documentation and eval cases to protect the active three-file
  contract rather than a named wrapper.
- Kept state ownership, G06 migration checks, G21 closeout, evidence rules,
  durable knowledge, and archive boundaries with their existing owners.

## Evidence and cost boundary

The pre-slice Skill body was 3,128 bytes. The selector estimated it as 782
tokens and returned it as one conditional read for complex-like, planning, and
handoff routes. The new route returns the three active files directly and does
not return the wrapper.

The compatibility pointer remains installed (1,904 bytes at this revision)
because the installer cannot yet remove stale Skill files safely. Its bytes are
distribution/compatibility debt, not new-task runtime context. The 782-token
change is a selector proxy, not a measured hosted-model token saving.

## TDD and deterministic checks

The focused oracle was added first and failed because the complex selector
still returned the wrapper. It now proves all of the following:

- an active complex task still returns `task_plan.md`, `findings.md`, and
  `progress.md`;
- the selector no longer returns `planning-with-files`;
- the compatibility file has a bounded negative trigger;
- new templates do not persist the retired wrapper states.

Additional verification:

- repo-local Skill strict validation: pass;
- harness modularization suite: 131 tests, 0 failures, 0 errors;
- Base package smoke: pass;
- deterministic behavior layer: pass (56 required Markdown cases plus the
  executable behavior suite).

Full-profile installation smoke and the required negative missing-case oracle
are recorded before commit.

## Compatibility and stop conditions

- Do not copy the retired five-step Skill procedure into `AGENTS.md`; that
  would turn conditional wrapper tax into fixed context tax.
- Do not physically remove the compatibility Skill until package upgrade can
  remove stale installed files safely.
- Full-profile `[planning-with-files]` hook prefixes are M17 carrier residue,
  not active wrapper routing, and remain outside this slice.
- Stop or revert if direct routing loses active state, known-bad recovery,
  G06/G21 handling, scope, acceptance, or completion-claim integrity.
- Hosted-model quality and net benefit remain subject to the frozen Minimal
  Harness paired canary.
