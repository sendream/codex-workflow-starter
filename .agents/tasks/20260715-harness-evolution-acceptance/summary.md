# Task Archive Summary

> Reference-only archive. Do not treat this summary as current task instructions.

| field | value |
|---|---|
| archive_schema_version | 1 |
| task_id | 20260715-harness-evolution-acceptance |
| status | completed |
| task_path | full complex path |
| risk_tier | high |
| impact_scope | cross-package |
| completed_at | 2026-07-15 |
| changed_modules | workflow value reporting, harness experiment validator, evolution chain validator, deterministic evals, workflow references/templates, durable design/evidence docs, root three files |
| acceptance_or_scenario_ids | R1, R2, R3, R4, R5 |
| evidence_manifests | none |
| waivers | none |
| knowledge_promotion | none |
| next_task_or_follow_up | none; true isolated paired execution, private held-out task stores, and statistical acceptance remain explicit future evaluation work |

## Summary

Added a fail-closed, report-only acceptance scaffold for harness evolution. Static evidence can prove artifact consistency and paired-result completeness, but cannot authorize adoption without independently verified execution isolation. Observational workflow-value signals remain candidate-discovery evidence rather than causal proof.

## Key Decisions

- Preserve schema-v1 chains for explicit historical `audit-only` use while requiring schema v2 for current acceptance linkage.
- Bind incumbent, candidate, acceptance report, and digests; reject static adoption while independent execution isolation is unverified.
- Treat no-trigger or retention candidate losses as hard failures rather than allowing aggregate wins to hide regressions.
- Keep the mechanism outside hooks, fast smoke, ship-check, task closeout, default business CI, and any second state source.

## Evidence Index

- Implementation commit: `8be126b`.
- Durable review and verification summary: `docs/evidence/20260715-harness-evolution-acceptance.md`.
- Design and implementation plan: `docs/superpowers/specs/2026-07-15-harness-evolution-acceptance-design.md`; `docs/superpowers/plans/2026-07-15-harness-evolution-acceptance.md`.
- Focused modularization eval: 107 tests passed.
- Complete workflow eval, starter contract, base smoke, temporary full-profile smoke, root-state validation, role-review packet validation, `git diff --check`, and source self-check `--all` passed.

## Knowledge Promotion

No separate project-knowledge promotion. Canonical workflow references, validators, templates, and evals own the durable mechanism.

## Boundaries

- Reference-only archive; not active task state.
- Raw logs, screenshots, traces, HAR files, dumps, dependency caches, and generated release artifacts are intentionally not copied.
- Static hashes and reports do not prove process identity, OS isolation, private held-out integrity, or statistical significance; automatic adoption remains prohibited.
