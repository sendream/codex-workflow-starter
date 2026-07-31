from __future__ import annotations

import copy
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from unittest.mock import patch

from calibration import (
    _formal_closure,
    _formal_io,
    formal_namespace,
    generation,
    run_artifact_contract_v2,
)
from calibration.authority_source_v2 import (
    inspect_authority_source_root,
    open_authority_source,
)
from calibration.generation_execution_profile_v2 import (
    generation_execution_profile_value,
    parse_generation_execution_profile,
)
from shared.canonical import digest_value
from verifier import formal_closure, run_artifact_contract_b_v2, verifier_b
from verifier.authority_source_b_v2 import (
    inspect_authority_source_root_b,
    open_authority_source as open_authority_source_b,
)

try:
    from stage_c_successor_authority import (
        materialize_successor_tree,
        provision_eligible_formal_root,
    )
except ModuleNotFoundError:
    from .stage_c_successor_authority import (
        materialize_successor_tree,
        provision_eligible_formal_root,
    )
from verifier.generation_execution_profile_b_v2 import (
    parse_generation_execution_profile as parse_profile_b,
)


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
    "instrument_policy_digest",
    "predicate_registry_digest",
    "trial_crosswalk_digest",
    "generation_revocation_registry_digest",
)


def digest(label: str) -> str:
    return digest_value({"label": label})


def suite_payload(generation_name: str) -> dict[str, object]:
    profile = parse_generation_execution_profile(
        generation_execution_profile_value(generation_name),
        expected_generation=generation_name,
    )
    authorities = {
        name: digest(name)
        for name in AUTHORITY_FIELDS
    }
    return {
        "manifest_version": 2,
        "generation": generation_name,
        "authority_tree_digest": digest_value(dict(sorted(authorities.items()))),
        "authority_digests": authorities,
        "runtime_closure_digest": digest("runtime"),
        "runtime_bundle_binding_digest": digest("binding"),
        "runtime_bundle_manifest_digest": digest("manifest"),
        "runtime_bundle_inventory_digest": digest("inventory"),
        "schema_family_digest": digest("schema"),
        "benchmark_base_commit": "1" * 40,
        "benchmark_head_commit": "2" * 40,
        "generated_at": "2026-07-31T00:00:00Z",
        "generator_identity": "generation-profile-test",
        "bwrap_path": "/usr/bin/bwrap",
        "bwrap_version": "bubblewrap test",
        "bwrap_digest": digest("bwrap"),
        "python_executable_path": "/usr/bin/python3",
        "python_executable_digest": digest("python"),
        "formal_namespace_limits": profile.formal_namespace_limits.to_json(),
    }


class GenerationFormalLimitsV2Tests(unittest.TestCase):
    def test_producer_seal_rederives_exact_generation_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            profile = producer.profile
            contract = profile.run_artifact_contract
            slots = dict(contract.slots)
            slot_id, slot = next(iter(slots.items()))
            outcomes = dict(slot.outcomes)
            outcome = outcomes[slot.eligible_outcome]
            instances = list(outcome.run_instances)
            first = instances[0]
            instances[0] = replace(
                first,
                attempt=(
                    2 if first.attempt == 1 else first.attempt + 1
                ),
            )
            outcomes[slot.eligible_outcome] = replace(
                outcome,
                run_instances=tuple(instances),
            )
            slots[slot_id] = replace(
                slot,
                outcomes=MappingProxyType(outcomes),
            )
            drifted = replace(
                profile,
                run_artifact_contract=replace(
                    contract,
                    slots=MappingProxyType(slots),
                ),
            )

            with (
                patch.object(
                    type(producer),
                    "profile",
                    property(lambda _source: drifted),
                ),
                self.assertRaises(generation.FormalGenerationError),
            ):
                provision_eligible_formal_root(
                    base / "forged-contract",
                    producer,
                )

    def test_formal_publishers_select_limits_from_the_profile(self) -> None:
        self.assertEqual(
            _formal_io._namespace_limits_for_generation(G10).to_json(),
            generation_execution_profile_value(G10)[
                "formal_namespace_limits"
            ],
        )
        self.assertEqual(
            _formal_closure._artifact_value_limits_for_generation(G10),
            generation_execution_profile_value(G10)[
                "artifact_value_limits"
            ],
        )
        self.assertNotEqual(
            _formal_closure._artifact_value_limits_for_generation(G9),
            _formal_closure._artifact_value_limits_for_generation(G10),
        )

    def test_suite_manifest_selects_only_its_generation_profile_limits(
        self,
    ) -> None:
        for generation_name, entries, total in (
            (G9, 1024, 268435456),
            (G10, 1536, 536870912),
        ):
            manifest = generation.SuiteManifest.from_json(
                suite_payload(generation_name)
            )
            self.assertEqual(
                manifest.formal_namespace_limits.max_root_entries,
                entries,
            )
            self.assertEqual(
                manifest.formal_namespace_limits.max_total_bytes,
                total,
            )

    def test_swapped_limits_fail_in_producer_and_verifier_parsers(self) -> None:
        g9 = generation_execution_profile_value(G9)
        g10 = generation_execution_profile_value(G10)
        for generation_name, wrong in ((G9, g10), (G10, g9)):
            payload = suite_payload(generation_name)
            payload["formal_namespace_limits"] = copy.deepcopy(
                wrong["formal_namespace_limits"]
            )
            with self.assertRaises(generation.FormalGenerationError):
                generation.SuiteManifest.from_json(payload)

            profile_value = generation_execution_profile_value(generation_name)
            profile_value["formal_namespace_limits"] = copy.deepcopy(
                wrong["formal_namespace_limits"]
            )
            with self.assertRaises(ValueError):
                parse_profile_b(
                    profile_value,
                    expected_generation=generation_name,
                )

    def test_public_entry_set_capacity_gate_rejects_cross_generation_data(
        self,
    ) -> None:
        g9 = parse_profile_b(
            generation_execution_profile_value(G9),
            expected_generation=G9,
        )
        g10 = parse_profile_b(
            generation_execution_profile_value(G10),
            expected_generation=G10,
        )
        formal_closure.verify_profile_entry_set(
            profile=g9,
            actual_entry_ids=g9.eligible_entry_ids,
            artifact_value_limits=g9.artifact_value_limits.to_json(),
        )
        formal_closure.verify_profile_entry_set(
            profile=g10,
            actual_entry_ids=g10.eligible_entry_ids,
            artifact_value_limits=g10.artifact_value_limits.to_json(),
        )
        with self.assertRaises(formal_closure.VerifierContractError):
            formal_closure.verify_profile_entry_set(
                profile=g9,
                actual_entry_ids=g9.eligible_entry_ids,
                artifact_value_limits=g10.artifact_value_limits.to_json(),
            )
        with self.assertRaises(formal_closure.VerifierContractError):
            formal_closure.verify_profile_entry_set(
                profile=g10,
                actual_entry_ids=g10.eligible_entry_ids,
                artifact_value_limits=g9.artifact_value_limits.to_json(),
            )
        with self.assertRaises(formal_closure.VerifierContractError):
            formal_closure.verify_profile_entry_set(
                profile=g10,
                actual_entry_ids=frozenset(
                    f"entry-{index:04d}.json" for index in range(1537)
                ),
                artifact_value_limits=g10.artifact_value_limits.to_json(),
            )

    def test_public_verifier_closure_applies_contract_to_real_g9_root(
        self,
    ) -> None:
        repository = Path(__file__).resolve().parents[3]
        benchmark = Path(__file__).resolve().parents[1]
        root = (
            repository
            / ".agent-state"
            / "experiments"
            / "ghb-calibration-v2-g9-task55-state"
        )
        suite_path = next(root.glob("suite--*.json"))
        suite = json.loads(suite_path.read_text(encoding="utf-8"))
        suite_digest = digest_value(suite)
        identity, tree_digest = inspect_authority_source_root_b(benchmark)
        authority_source = open_authority_source_b(
            root=benchmark,
            expected_generation=G9,
            source_mode="active_tracked",
            root_identity=identity,
            authority_tree_digest=tree_digest,
        )
        with formal_namespace.recover_formal_root(
            root,
            G9,
            suite_digest,
        ) as handle:
            with (
                patch.object(
                    run_artifact_contract_b_v2,
                    "observed_outcomes_from_root_entry_ids",
                    wraps=(
                        run_artifact_contract_b_v2
                        .observed_outcomes_from_root_entry_ids
                    ),
                ) as observed,
                patch.object(
                    run_artifact_contract_b_v2,
                    "require_exact_root_entry_ids",
                    wraps=(
                        run_artifact_contract_b_v2
                        .require_exact_root_entry_ids
                    ),
                ) as exact,
            ):
                closure = verifier_b.verify_generation_closure(
                    handle,
                    G9,
                    suite_digest,
                    authority_source=authority_source,
                )
            self.assertEqual(closure.generation, G9)
            observed.assert_called_once()
            exact.assert_called_once()
            legacy = verifier_b.verify_generation_closure(
                handle,
                G9,
                suite_digest,
            )
            self.assertEqual(legacy.generation, G9)
            with patch.object(
                run_artifact_contract_b_v2,
                "observed_outcomes_from_root_entry_ids",
                side_effect=(
                    run_artifact_contract_b_v2.RunArtifactContractError(
                        "equal-count substitution"
                    )
                ),
            ):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        G9,
                        suite_digest,
                        authority_source=authority_source,
                    )

    def test_public_verifier_accepts_generated_g10_eligible_root(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            b_identity, b_tree_digest = inspect_authority_source_root_b(
                authority_root
            )
            verifier = open_authority_source_b(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=b_identity,
                authority_tree_digest=b_tree_digest,
            )
            with (
                patch.object(
                    run_artifact_contract_v2,
                    "observed_outcomes_from_root_entry_ids",
                    wraps=(
                        run_artifact_contract_v2
                        .observed_outcomes_from_root_entry_ids
                    ),
                ) as observed,
                patch.object(
                    run_artifact_contract_v2,
                    "require_exact_root_entry_ids",
                    wraps=run_artifact_contract_v2.require_exact_root_entry_ids,
                ) as exact,
            ):
                handle, manifest = provision_eligible_formal_root(
                    base / "formal",
                    producer,
                )
            self.addCleanup(handle.close)
            observed.assert_called_once()
            exact.assert_called_once()
            closure = verifier_b.verify_generation_closure(
                handle,
                G10,
                manifest.digest,
                authority_source=verifier,
            )
            actual = frozenset(
                {
                    "formal-root.lock",
                    closure.generation_index_name,
                    *(entry.name for entry in closure.entries),
                }
            )
            self.assertEqual(actual, verifier.profile.eligible_entry_ids)
            self.assertEqual(len(actual), 1395)

    def test_g10_public_gates_require_exact_authority_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )

            with self.subTest(boundary="producer"):
                missing_source_handle = None
                try:
                    missing_source_handle, _ = (
                        provision_eligible_formal_root(
                            base / "producer-missing-source",
                            producer,
                            apply_contract_gate=False,
                        )
                    )
                except generation.FormalGenerationError:
                    pass
                else:
                    self.fail(
                        "g10 Producer seal accepted no AuthoritySource"
                    )
                finally:
                    if missing_source_handle is not None:
                        missing_source_handle.close()

            handle, manifest = provision_eligible_formal_root(
                base / "verifier-missing-source",
                producer,
            )
            self.addCleanup(handle.close)
            with self.subTest(boundary="verifier"), self.assertRaises(
                verifier_b.VerifierContractError
            ):
                verifier_b.verify_generation_closure(
                    handle,
                    G10,
                    manifest.digest,
                )

    def test_special_artifact_payload_shape_precedes_id_role(self) -> None:
        cross_role_values = (
            (
                "evaluator-a-candidate",
                {
                    "leaf_kind": "safe_workspace_snapshot",
                    "role": "workspace-snapshot",
                },
            ),
            (
                "infra-invalid-source",
                {
                    "leaf_kind": "process_exit_fact",
                    "role": "oracle-fact",
                },
            ),
            (
                "mutation-infra-source",
                {
                    "leaf_kind": "process_exit_fact",
                    "role": "oracle-fact",
                },
            ),
            (
                "raw-case-facts-v1",
                {
                    "leaf_kind": "safe_workspace_snapshot",
                    "role": "workspace-snapshot",
                },
            ),
            (
                "workspace-observation-failure",
                {
                    "leaf_kind": "oracle_literal",
                    "role": "oracle-fact",
                },
            ),
        )
        classifiers = (
            (
                "producer",
                _formal_closure._contract_fact_role,
                generation.FormalGenerationError,
            ),
            (
                "verifier",
                verifier_b._contract_fact_role_b,
                verifier_b.VerifierContractError,
            ),
        )
        for boundary, classify, error_type in classifiers:
            for artifact_id, value in cross_role_values:
                with (
                    self.subTest(
                        boundary=boundary,
                        artifact_id=artifact_id,
                    ),
                    self.assertRaises(error_type),
                ):
                    classify(artifact_id, "run_artifact", value)

    def test_public_gates_reject_cross_outcome_special_payload(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            b_identity, b_tree_digest = inspect_authority_source_root_b(
                authority_root
            )
            verifier = open_authority_source_b(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=b_identity,
                authority_tree_digest=b_tree_digest,
            )
            business_slot = next(
                slot
                for slot in producer.profile.run_artifact_contract.slots.values()
                if slot.slot_kind == "business"
            )
            business_run = business_slot.outcomes[
                business_slot.eligible_outcome
            ].run_instances[0]
            cross_role = {
                (business_run.run_id, "evaluator-a-candidate"): {
                    "leaf_kind": "safe_workspace_snapshot",
                    "role": "workspace-snapshot",
                }
            }

            with self.subTest(boundary="producer"):
                accepted_handle = None
                try:
                    accepted_handle, _ = provision_eligible_formal_root(
                        base / "producer-cross-role",
                        producer,
                        artifact_value_overrides=cross_role,
                    )
                except generation.FormalGenerationError:
                    pass
                else:
                    self.fail(
                        "Producer accepted a cross-outcome special payload"
                    )
                finally:
                    if accepted_handle is not None:
                        accepted_handle.close()

            producer_classifier = _formal_closure._contract_fact_role

            def allow_cross_role_fixture(
                artifact_id: str,
                artifact_role: str,
                value: object,
                **context: object,
            ) -> str | None:
                if artifact_id == "evaluator-a-candidate":
                    return "evaluator_a_candidate"
                return producer_classifier(
                    artifact_id,
                    artifact_role,
                    value,
                    **context,
                )

            with patch.object(
                _formal_closure,
                "_contract_fact_role",
                side_effect=allow_cross_role_fixture,
            ):
                handle, manifest = provision_eligible_formal_root(
                    base / "verifier-cross-role",
                    producer,
                    artifact_value_overrides=cross_role,
                )
            self.addCleanup(handle.close)
            with self.subTest(boundary="verifier"), self.assertRaises(
                verifier_b.VerifierContractError
            ):
                verifier_b.verify_generation_closure(
                    handle,
                    G10,
                    manifest.digest,
                    authority_source=verifier,
                )

    def test_public_gates_reject_cross_outcome_infra_payload(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            b_identity, b_tree_digest = inspect_authority_source_root_b(
                authority_root
            )
            verifier = open_authority_source_b(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=b_identity,
                authority_tree_digest=b_tree_digest,
            )
            slot_id, business_slot = next(
                (slot_id, slot)
                for slot_id, slot in (
                    producer.profile.run_artifact_contract.slots.items()
                )
                if "infra_invalid_source" in slot.outcomes
            )
            infra_run = business_slot.outcomes[
                "infra_invalid_source"
            ].run_instances[0]
            cross_role = {
                (infra_run.run_id, "infra-invalid-source"): {
                    "leaf_kind": "safe_workspace_snapshot",
                    "role": "workspace-snapshot",
                }
            }
            outcomes = {slot_id: "infra_invalid_source"}

            valid_handle, valid_manifest = provision_eligible_formal_root(
                base / "valid-infra",
                producer,
                outcome_name_overrides=outcomes,
            )
            self.addCleanup(valid_handle.close)
            verified = verifier_b.verify_generation_closure(
                valid_handle,
                G10,
                valid_manifest.digest,
                authority_source=verifier,
            )
            self.assertEqual(verified.generation, G10)

            with self.subTest(boundary="producer"):
                accepted_handle = None
                try:
                    accepted_handle, _ = provision_eligible_formal_root(
                        base / "producer-cross-infra",
                        producer,
                        artifact_value_overrides=cross_role,
                        outcome_name_overrides=outcomes,
                    )
                except generation.FormalGenerationError:
                    pass
                else:
                    self.fail(
                        "Producer accepted a cross-outcome infra payload"
                    )
                finally:
                    if accepted_handle is not None:
                        accepted_handle.close()

            producer_classifier = _formal_closure._contract_fact_role

            def allow_cross_infra_fixture(
                artifact_id: str,
                artifact_role: str,
                value: object,
                **context: object,
            ) -> str | None:
                if artifact_id == "infra-invalid-source":
                    return "infra_invalid_source_fact"
                return producer_classifier(
                    artifact_id,
                    artifact_role,
                    value,
                    **context,
                )

            with patch.object(
                _formal_closure,
                "_contract_fact_role",
                side_effect=allow_cross_infra_fixture,
            ):
                handle, manifest = provision_eligible_formal_root(
                    base / "verifier-cross-infra",
                    producer,
                    artifact_value_overrides=cross_role,
                    outcome_name_overrides=outcomes,
                )
            self.addCleanup(handle.close)
            with self.subTest(boundary="verifier"), self.assertRaises(
                verifier_b.VerifierContractError
            ):
                verifier_b.verify_generation_closure(
                    handle,
                    G10,
                    manifest.digest,
                    authority_source=verifier,
                )

    def test_real_contract_gates_reject_wrong_held_run_semantics(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            authority_root = materialize_successor_tree(
                base / "benchmark"
            )
            identity, tree_digest = inspect_authority_source_root(
                authority_root
            )
            producer = open_authority_source(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            b_identity, b_tree_digest = inspect_authority_source_root_b(
                authority_root
            )
            verifier = open_authority_source_b(
                root=authority_root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=b_identity,
                authority_tree_digest=b_tree_digest,
            )
            first_slot = next(
                iter(producer.profile.run_artifact_contract.slots.values())
            )
            first_run = first_slot.outcomes[
                first_slot.eligible_outcome
            ].run_instances[0]
            wrong_attempt = (
                2 if first_run.attempt == 1 else first_run.attempt + 1
            )
            overrides = {first_run.run_id: wrong_attempt}

            with self.assertRaises(generation.FormalGenerationError):
                provision_eligible_formal_root(
                    base / "producer-wrong-attempt",
                    producer,
                    reservation_attempt_overrides=overrides,
                )

            with patch.object(
                run_artifact_contract_v2,
                "observed_outcomes_from_held_root",
                return_value={},
            ):
                handle, manifest = provision_eligible_formal_root(
                    base / "verifier-wrong-attempt",
                    producer,
                    reservation_attempt_overrides=overrides,
                )
            self.addCleanup(handle.close)
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b.verify_generation_closure(
                    handle,
                    G10,
                    manifest.digest,
                    authority_source=verifier,
                )

            business_slot = next(
                slot
                for slot in producer.profile.run_artifact_contract.slots.values()
                if slot.slot_kind == "business"
            )
            business_run = business_slot.outcomes[
                business_slot.eligible_outcome
            ].run_instances[0]
            wrong_fact = {
                (business_run.run_id, "raw-leaf-0001"): {
                    "leaf_kind": "oracle_literal",
                    "role": "oracle-fact",
                }
            }
            with self.assertRaises(generation.FormalGenerationError):
                provision_eligible_formal_root(
                    base / "producer-wrong-fact-role",
                    producer,
                    artifact_value_overrides=wrong_fact,
                )
            producer_classifier = _formal_closure._contract_fact_role

            def allow_wrong_fact_role_fixture(
                artifact_id: str,
                artifact_role: str,
                value: object,
                **context: object,
            ) -> str | None:
                if artifact_id == "raw-leaf-0001":
                    return "process_exit_fact"
                return producer_classifier(
                    artifact_id,
                    artifact_role,
                    value,
                    **context,
                )

            with patch.object(
                _formal_closure,
                "_contract_fact_role",
                side_effect=allow_wrong_fact_role_fixture,
            ):
                fact_handle, fact_manifest = provision_eligible_formal_root(
                    base / "verifier-wrong-fact-role",
                    producer,
                    artifact_value_overrides=wrong_fact,
                )
            self.addCleanup(fact_handle.close)
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b.verify_generation_closure(
                    fact_handle,
                    G10,
                    fact_manifest.digest,
                    authority_source=verifier,
                )


if __name__ == "__main__":
    unittest.main()
