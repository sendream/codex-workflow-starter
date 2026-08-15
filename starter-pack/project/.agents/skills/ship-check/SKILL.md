---
name: ship-check
description: Use when an explicit delivery, ship-check, release handoff, or conditional go/no-go recommendation is requested.
---

# Ship Check

Provide a proportionate delivery recommendation from existing scope and evidence. `core ship-check` is the standard path; high-risk and release extensions activate only through their Gates.

## Workflow Metadata

| field | value |
|---|---|
| scope | delivery recommendation and handoff completeness |
| trigger_evidence | explicit delivery decision ship-check or release handoff |
| negative_trigger | implementation in progress with no delivery decision requested |
| precedence | none |
| conflicts | none |
| input_budget | <= 650 tokens |
| output_contract | yes/no/conditional delivery recommendation, evidence gaps, risks, and handoff |
| owner_source | .agents/references/workflow/gate-cards.md#G17_SHIP_CHECK |
| source_digest | sha256:b3c1d508d9392c4e89f2bc7aed29f412c320292b7015ae19fe21be64c9174552 |
| validation | python3 .agents/scripts/validate-local-skills.py --root . --strict-quality |

## Procedure

1. Compare delivered scope and changed files with acceptance, Negative Constraints, current risk and focused verification evidence.
2. For `core ship-check`, report implemented items, verification status, remaining manual checks, documentation/configuration gaps, residual risk and a yes/no/conditional recommendation.
3. Route `high` / `release` / `external-system` work to G10, G16, G18, G20 and G21 as applicable; do not load their release-only schemas for ordinary standard work.
4. A required check that failed, timed out or did not run remains unverified unless a complete typed waiver gives scope, owner, substitute evidence and follow-up.
5. In commit/push/release paths, verify overlay boundary, dirty-worktree disposition, artifact provenance where applicable, rollback point and closeout state before a positive recommendation.

## Forbidden Actions

- Do not declare a release ready because code exists, a build passes, or a reviewer suggests approval.
- Do not treat this skill as code review, reviewer start authority, deployment authorization, artifact generation, commit/push permission or a second evidence ledger.
- Do not require release extension, all tools or all templates for a standard focused delivery decision.

## Validation

- Use the routed deterministic validator for evidence, release source, overlay or closeout whenever its Gate is triggered.
- After changing this skill, run the local skill validator and affected ship-check behavior tests.

## References Boundary

- G17 owns the delivery trigger; G19 owns review quality; G18 owns provenance; G21 owns closeout.
- Detailed release packets, reviewer mechanics in `.agents/references/workflow/reviewer-governance.md`, and project deployment facts remain in their routed references and run artifacts.
