# R3-S2 — Superpowers Lifecycle Decoupling Result

Date: 2026-08-15  
Baseline: `31bbcb74`  
Scope: Base Starter Pack; full/global unchanged

## Decision

`GO` for lifecycle decoupling.

The Base Starter Pack no longer models `brainstorming` or Superpowers as a
Gate, tiered task state, Workflow Trace row, mandatory spec/plan pipeline, or
dedicated eval case. A method Skill may still be called when it is useful, but
the protected product result is requirement/design alignment—not a particular
Skill name or implementation.

## What changed

- Removed the `not-needed / light / full` Brainstorming Design Gate and its
  dedicated Case 13 oracle.
- Replaced `Design Checkpoint` with bounded `Decision Notes` and replaced the
  phase Gate with a direct requirement/scope/risk/verification recheck.
- Removed Superpowers and brainstorming rows from the full progress trace.
- Removed the default `requesting-code-review` coupling; enhanced review still
  routes to a bounded read-only reviewer when independently justified.
- Kept the legacy Superpowers hook diagnostic and the external Skill/plugin
  surface audit. They are compatibility and inventory seams, not an active
  development lifecycle.

## Evidence and cost boundary

The active routing module decreased from 14,383 to 13,137 bytes, the full
progress template decreased from 50,032 to 49,904 bytes, and the 2,812-byte
Gate-oriented Case 13 was removed. These are distribution and maintenance
signals only. They are not evidence of task token, latency, or quality gains.

The new deterministic regression asserts that no active Base contract contains
the retired Gate/tier/trace markers and that the dedicated Gate oracle is
absent. Existing requirement clarification, decision notes, risk review,
verification, and user-authorization boundaries remain independently owned.

## Verification

- Targeted lifecycle-decoupling regression: pass.
- Repo-local Skill contract validation (`--strict-quality`): pass for all four
  installed workflow Skills.
- Harness modularization behavior suite: 129 tests passed.
- Base source self-check, including starter contract, package smoke, and
  deterministic behavior layer: pass.
- Shell syntax checks for modified smoke/eval/contract entrypoints: pass.

## Residual risk

This slice proves contract consistency, not that any specific brainstorming or
grilling implementation improves outcomes. Requirement Alignment and P1 remain
shadow experiments after the Minimal Harness baseline. No method Skill is
promoted into the default path by this change.
