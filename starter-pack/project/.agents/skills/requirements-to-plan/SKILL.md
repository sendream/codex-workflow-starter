---
name: requirements-to-plan
description: Use when supplied requirements, PRD, feature change, or decision-changing ambiguity must become an executable plan.
---

# Requirements To Plan

Turn supplied requirements into a bounded contract only when they influence implementation. The intended output is a decision-ready plan, not a longer document.

## Workflow Metadata

| field | value |
|---|---|
| scope | requirements interpretation, clarification, and executable acceptance contract |
| trigger_evidence | supplied requirements or decision-changing implementation ambiguity |
| negative_trigger | mechanical rename, clear localized fix, or no requirement decision to make |
| precedence | none |
| conflicts | none |
| input_budget | <= 700 tokens |
| output_contract | goal, non-goals, acceptance, risks, minimal file set, and verification matrix |
| owner_source | .agents/references/workflow/gate-cards.md#G03_CLARIFICATION |
| source_digest | sha256:e1a12c758829c93f19d825a302afed4321a77ccb4cec0759ad361b3049316912 |
| validation | python3 .agents/scripts/validate-local-skills.py --root . --strict-quality |

## Procedure

1. Extract goal, observable output, non-goals, acceptance, data/permission constraints, scope and validation from supplied evidence.
2. Ask only decision-changing questions. When practical, offer 2-4 mutually exclusive options with a recommended default; otherwise record a conservative, reversible assumption.
3. Define Minimal file set, Negative Constraints, Risk Tier, Impact Scope, expected failure modes and a proportional Verification Matrix.
4. Add Behavior Scenarios / Example Table only for G09 triggers: high/release, contract, permission, cross-layer or unclear boundary work. For a focused bugfix, use pre-fix reproduction and post-fix regression when sufficient.
5. Ensure each acceptance claim has an independent oracle and a test, artifact, QA step or explicit waiver before handing off to implementation.

## Forbidden Actions

- Do not invent product requirements, permissions, data access, interfaces or acceptance criteria.
- Do not use clarification to expand scope or delay a clear fast-path task.
- Do not treat a plan, test name or implementation-derived expected value as independent evidence.
- Do not write business-specific requirements into this reusable skill.

## Validation

- Check that the chosen option or assumption lands in the plan, scope, negative constraints and verification route.
- After changing this skill, run the local skill validator and the affected requirement/traceability behavior tests.

## References Boundary

- G03 owns clarification; G04 owns scope expansion; G09 owns behavior contracts; G10 owns evidence and waivers.
- Detailed schema lives in routed workflow references and root task templates, not in this skill.
