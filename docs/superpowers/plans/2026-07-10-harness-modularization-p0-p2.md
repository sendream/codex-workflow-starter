# Harness Modularization P0-P2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans`. Every slice uses test-first implementation and independent post-review.

**Goal:** Decouple the starter-pack into bounded static harness modules, remove proven flow tax, add attributable evidence, and close the safe between-run evolution loop without creating a runtime or second state source.

**Architecture:** Keep `AGENTS.md` as routing authority and root three files as active state. Split detailed guidance into seven budget-bounded canonical reference modules, share parser/result boundary code, model architecture modules separately from evolvable mechanisms, and store all experiment evidence as optional derived artifacts under `.agent-state/runs/<run_id>/`.

**Tech Stack:** Python 3 standard library, POSIX shell, Markdown/JSON/YAML templates, existing smoke and behavior-eval infrastructure.

## Global Constraints
- No new dependency, branch, worktree, business-project change, global Codex Home change, or external system action.
- No workflow runner, graph runtime, second state source, automatic self-modification, automatic promotion, default live LLM eval, or stored held-out answers.
- Preserve legacy CLI paths, H2 anchors, v1 manifests, and direct full-smoke behavior unless a regression test explicitly narrows them.
- Tests must fail for the intended missing behavior before implementation.

### Task 1: Source Closeout and Validation Ownership
**Files:** `validate-task-closeout.py`, `verify-workflow-self-check.sh`, `verify-workflow-smoke.sh`, `verify-workflow-smoke-full.sh`, `.github/workflows/workflow-contract.yml`, behavior fixtures.

- Add failing fixtures for stale submitted state and suite invocation counts.
- Add explicit focused/source-closeout validation without changing ordinary pre-commit `--all` semantics.
- Keep full smoke as owner of its base prerequisite; remove duplicate parent invocations.
- Make CI delegate to canonical wrappers and include root-state/source-closeout checks appropriate to detached checkout.
- Run focused fixtures, shell syntax, source self-check modes, and independent post-review.

### Task 2: Context Reference Modules
**Files:** `workflow-details.md`, four new `.agents/references/workflow/*.md`-equivalent canonical files, `context-select.py`, AGENTS/README/smoke/eval references.

- Add failing real-starter budget, missing-file, and display-consistency tests.
- Extract existing H2 sections into `routing-planning`, `context-memory`, `reviewer-governance`, `verification-evidence`, `lifecycle-recovery`, `tooling-safety`, and `evolution-experiments` without rewriting semantics.
- Replace `workflow-details.md` body with compatibility H2 stubs pointing to exactly one owner file.
- Select concrete module paths/stages; a required missing file is unresolved, never zero-cost success.
- Verify complex/workflow/release must-read stages fit budgets and legacy anchors remain discoverable.

### Task 3: Shared Document and Validator Contracts
**Files:** new `markdown_document.py`, new `validator_result.py`, high-risk consumers, behavior tests.

- Characterize headings, nested sections, escaped/code pipes, malformed tables, child validator rc/payload mismatch, invalid JSON, and timeout.
- Implement focused shared APIs; keep table lexical parsing in `markdown_table.py`.
- Migrate `validate-task-closeout.py` and `validate-review-authorization.py` first; retain status/exit compatibility.
- Do not mechanically migrate every validator in this task.

### Task 4: Architecture, Attribution, and Value Evidence
**Files:** `harness-components.md`, `capture-run-command.py`, `validate-run-manifest.py`, `workflow-value-report.py`, fixtures and docs.

- Add failing tests for fake outcome evidence, unknown component, attribution mismatch, and legacy v1 compatibility.
- Split registry into architecture modules, evolvable mechanisms, and signal classes.
- Add optional `workflow_attribution` manifest object with candidate/component/phase/epoch validation.
- Count outcome-positive only when referenced evidence exists, validates, and matches attribution; downgrade editable text to candidate/self-reported.
- Preserve report-only behavior and do not make missing attribution a business-task gate.

### Task 5: Portable Hooks and Compatibility Convergence
**Files:** POSIX helper, full hook/Graphify scripts, archive legacy script, manifest/CI/smoke fixtures.

- Add BSD date/stat, stale-lock, legacy flag idempotency, freshness precedence, and read-only dry-run failing fixtures.
- Use portable UTC and GNU/BSD mtime helpers; fail closed when mtime cannot be read.
- Current successful derived results retire corresponding legacy derived flags, but never user opt-in strict/catchup flags.
- Make dry-run write only to system temporary storage.
- Add an assist hook preset by selecting existing hooks/scripts, not copying a third overlay.

### Task 6: Safe Evolution Evidence Chain
**Files:** workflow-source appendix, new evolution contract validator/report, held-out metadata schema, registry/validator map, behavior fixtures.

- Add failing fixtures for adopt-without-pilot, rollback-without-rollback-check, candidate mismatch, and valid defer/reject/adopt chains.
- Define derived candidate, validation, pilot, decision, and rollback references bound by one candidate/component ID.
- Keep decision authority in `progress.md`; manifests remain evidence only.
- Held-out references are metadata-only and explicit-run; samples/answers remain private and external to starter-pack.
- No automatic apply or default CI/live evaluator.

### Task 7: Final Integration and Review
- Run Python/shell syntax, starter contract, base smoke, workflow evals, full-profile temporary apply/smoke, and source self-check.
- Dispatch independent reviewers for architecture, compatibility/security, eval integrity, and flow-tax regression.
- Fix all S0/S1 findings, rerun affected tests, then rerun the full verification set.
- Update root verification matrix and closeout evidence; do not commit or push unless explicitly requested.
