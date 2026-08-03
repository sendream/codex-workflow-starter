# G10 Semantic Fixture Compatibility Specification

## Scope

The formal r20 handoff is immutable. This successor task only repairs the checked-in semantic test fixture that still targets revoked G9 contracts. The formal implementation closure remains the existing G10 Runner/Authority/Schema/Verifier source; tests are characterization assets, not qualification evidence.

## Active contract

`ghb-calibration-v2-g10` is the only active fixture generation. The fixture must derive its ordered task IDs, slot counts, mutation row/vector counts, Formal limits, and mutation target bindings from `generation_execution_profile_v2` and the checked-in G10 catalog. It must use factory-issued G10 `AuthoritySource` objects whenever it executes business cases.

Expected G10 profile values are 8 tasks, 40 generated slots, 64 adversarial slots, 63 mutation rows, 95 mutation vectors, 167 total slots, and Formal limits of 1536 root entries, 536870912 total bytes, and 4194304 bytes per artifact.

## Historical boundary

G9 is revoked. A historical G9 test may remain for characterization only, but it must be explicitly labeled historical and cannot set any current-generation gate, M0, Attestation, or Phase 1B flag. A current semantic test must never call an unparameterized helper that defaults to G9.

## Evidence boundary

This task can establish only that the checked-in semantic fixture is compatible with the active G10 contracts. It cannot establish global M0, Critical Oracle I2, Attestation validity, Phase 1B readiness, model quality, or production safety. A new independent reviewer must consume any successor handoff before those claims are reconsidered.
