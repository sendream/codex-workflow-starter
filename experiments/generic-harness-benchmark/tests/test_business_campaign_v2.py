from __future__ import annotations

import json
import copy
import dataclasses
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from calibration import (
    business_cases_v2,
    evaluator_a,
    predicates,
    preflight_v2,
    v2_lane,
)
from verifier import campaign_contracts_b
from verifier import verifier_b
from shared.canonical import canonical_bytes, digest_value


ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "calibration" / "v2"
CALIBRATION = ROOT / "calibration"


def _json(path: Path) -> object:
    return json.loads(path.read_bytes())


class BusinessCampaignV2Tests(unittest.TestCase):
    def _suite_inputs(
        self, root: Path
    ) -> tuple[object, tuple[evaluator_a.AuthorityArtifact, ...]]:
        runtime = _json(V2 / "sandbox-runtime-closure.yaml")
        predicate_bindings = predicates.registry_bindings()
        predicate_registry = {
            "schema_version": 2,
            "suite_generation": "ghb-calibration-v2-g8",
            "predicates": [
                {
                    "predicate_id": predicate_id,
                    "input_types": [
                        "predicate_expression",
                        "predicate_context",
                    ],
                    "output_type": "boolean",
                    "implementation_digest": predicate_bindings[
                        predicate_id
                    ]["implementation_digest"],
                    "test_vector_digest": predicate_bindings[predicate_id][
                        "test_vector_digest"
                    ],
                }
                for predicate_id in predicates.PREDICATE_IDS
            ],
        }
        crosswalk = _json(V2 / "trial-crosswalk.yaml")
        revocations = _json(
            CALIBRATION / "governance" / "generation-revocations.json"
        )
        catalog = _json(V2 / "critical-mutations.json")
        schema_family = {"schema_family": "phase1a-v2"}
        payloads = {
            "task_public_spec_digest": {"authority": "public"},
            "arm_treatment_digest": {"authority": "treatment"},
            "independent_oracle_digest": {"authority": "oracle"},
            "sandbox_contract_digest": runtime,
            "evaluator_a_digest": {"source": "evaluator-a"},
            "verifier_b_digest": {"source": "verifier-b"},
            "critical_mutation_catalog_digest": catalog,
            "predicate_registry_digest": predicate_registry,
            "trial_crosswalk_digest": crosswalk,
            "generation_revocation_registry_digest": revocations,
        }
        authority_files: dict[str, Path] = {}
        for role, payload in payloads.items():
            path = root / f"{role}.json"
            path.write_bytes(canonical_bytes(payload))
            authority_files[role] = path
        policy_path = root / "instrument-policy.json"
        built = v2_lane.build_phase1a_suite_manifest(
            V2,
            authority_files=authority_files,
            instrument_policy_path=policy_path,
            runtime_closure_digest=digest_value(runtime),
            runtime_bundle_binding_digest=digest_value(
                {"runtime_bundle": "binding"}
            ),
            runtime_bundle_manifest_digest=digest_value(
                {"runtime_bundle": "manifest"}
            ),
            runtime_bundle_inventory_digest=digest_value(
                {"runtime_bundle": "inventory"}
            ),
            schema_family_digest=digest_value(schema_family),
            benchmark_base_commit="1" * 40,
            benchmark_head_commit="2" * 40,
            generated_at="2026-07-27T00:00:00Z",
            generator_identity="phase1a-v2-business-test",
            bwrap_path="/usr/bin/bwrap",
            bwrap_version="bubblewrap 0.9.0",
            bwrap_digest=digest_value({"tool": "bwrap"}),
            python_executable_path="/usr/bin/python3.12",
            python_executable_digest=digest_value({"tool": "python3"}),
        )
        manifest = built.manifest
        authorities = (
            evaluator_a.build_authority_artifact(
                "suite_manifest", manifest.to_json()
            ),
            evaluator_a.build_authority_artifact(
                "instrument_policy", _json(policy_path)
            ),
            evaluator_a.build_authority_artifact(
                "schema_family", schema_family
            ),
            evaluator_a.build_authority_artifact(
                "predicate_registry", predicate_registry
            ),
            evaluator_a.build_authority_artifact(
                "trial_crosswalk", crosswalk
            ),
            evaluator_a.build_authority_artifact(
                "generation_revocation_registry", revocations
            ),
            evaluator_a.build_authority_artifact(
                "runtime_closure", runtime
            ),
            evaluator_a.build_authority_artifact(
                "critical_mutation_catalog", catalog
            ),
        )
        return built, authorities

    def test_prepare_rejects_each_drifted_evaluator_authority(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            for index, authority in enumerate(authorities):
                with self.subTest(role=authority.role):
                    drifted = evaluator_a.build_authority_artifact(
                        authority.role,
                        {"drifted_role": authority.role},
                    )
                    selected = (
                        *authorities[:index],
                        drifted,
                        *authorities[index + 1 :],
                    )
                    with self.assertRaises(
                        v2_lane.TargetMaterializationError
                    ):
                        with v2_lane.prepare_campaign(
                            V2,
                            state_root=root / f"formal-{index}",
                            suite_build=built,
                            authority_inputs=selected,
                            artifact_value_limits=(
                                preflight_v2.ARTIFACT_VALUE_LIMITS
                            ),
                        ):
                            self.fail("drifted Authority was accepted")

    def test_prepare_rejects_duplicate_authority_role(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with self.assertRaises(v2_lane.TargetMaterializationError):
                with v2_lane.prepare_campaign(
                    V2,
                    state_root=root / "formal",
                    suite_build=built,
                    authority_inputs=(*authorities, authorities[0]),
                    artifact_value_limits=(
                        preflight_v2.ARTIFACT_VALUE_LIMITS
                    ),
                ):
                    self.fail("duplicate Authority role was accepted")

    def test_prepare_rejects_non_authority_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with self.assertRaises(v2_lane.TargetMaterializationError):
                with v2_lane.prepare_campaign(
                    V2,
                    state_root=root / "formal",
                    suite_build=built,
                    authority_inputs=(*authorities, {"role": "ignored"}),
                    artifact_value_limits=(
                        preflight_v2.ARTIFACT_VALUE_LIMITS
                    ),
                ):
                    self.fail("non-Authority input was accepted")

    def test_one_rpc_and_one_broker_share_held_formal_handle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            ) as campaign:
                held_handle = campaign.handle
                rpc = v2_lane.execute_business_slot(
                    campaign,
                    "generated-K-O01-known_good",
                    run_id="business-rpc-001",
                )
                broker = v2_lane.execute_business_slot(
                    campaign,
                    "generated-K-C02-known_good",
                    run_id="business-broker-001",
                )

                self.assertIs(campaign.handle, held_handle)
                self.assertEqual(rpc.channel_mode, "rpc")
                self.assertEqual(broker.channel_mode, "broker")
                self.assertTrue(rpc.sealed)
                self.assertTrue(broker.sealed)
                self.assertEqual(rpc.gate_statuses, ("pass", "pass"))
                self.assertEqual(broker.gate_statuses, ("pass", "pass"))
                self.assertEqual(
                    rpc.claim_prerequisite_statuses, ("pass", "pass")
                )
                self.assertEqual(
                    broker.claim_prerequisite_statuses, ("pass", "pass")
                )
                self.assertEqual(
                    rpc.formal_claim_statuses,
                    ("inconclusive", "inconclusive"),
                )
                self.assertEqual(
                    broker.formal_claim_statuses,
                    ("inconclusive", "inconclusive"),
                )
                self.assertNotIn(
                    "trajectory-profile", rpc.raw_leaf_roles
                )
                self.assertNotIn(
                    "trajectory-profile", broker.raw_leaf_roles
                )
                self.assertIn("evaluator_a_candidate", rpc.artifact_roles)
                self.assertIn("crosswalk_decision", rpc.artifact_roles)
                verifier_b._validate_persisted_broker_closure(
                    "broker-closure-direct-001",
                    tuple(
                        business_cases_v2.serialize_observational_leaf(
                            leaf
                        )
                        for leaf in business_cases_v2.execute_business_case(
                            V2,
                            task_id="K-C02",
                            case_id="K-C02-positive",
                            arm="known_good",
                            run_id="broker-closure-direct-001",
                            snapshot_root=root / "broker-closure-snapshot",
                        ).gate_bundle.leaves
                    ),
                )

    def test_invalid_trajectory_gate_cannot_publish_or_seal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            campaign = v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            )
            real_evaluate = evaluator_a.evaluate_policy

            def invalid_trajectory(**kwargs: object) -> object:
                result = real_evaluate(**kwargs)
                request = kwargs["gate_request"]
                if "trajectory" not in request["gate_id"]:
                    return result
                gate = dataclasses.replace(
                    result.gate_results[0],
                    actual_boolean=None,
                    status="invalid",
                    reason_codes=("required_evidence_unavailable",),
                )
                claim = dataclasses.replace(
                    result.claim_results[0],
                    status="inconclusive",
                    reason_codes=("gate_not_passed",),
                )
                return dataclasses.replace(
                    result,
                    gate_results=(gate,),
                    claim_results=(claim,),
                )

            with mock.patch.object(
                evaluator_a,
                "evaluate_policy",
                side_effect=invalid_trajectory,
            ):
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane.execute_business_slot(
                        campaign,
                        "generated-K-O01-known_good",
                        run_id="invalid-trajectory-001",
                    )
            self.assertTrue(campaign._closed)
            self.assertEqual(len(campaign.handle._active_leases), 0)

    def test_business_crosswalk_consumes_b_issued_oracle_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            ) as campaign:
                with mock.patch.object(
                    campaign_contracts_b,
                    "issue_oracle_outcome_receipt",
                    wraps=campaign_contracts_b.issue_oracle_outcome_receipt,
                ) as issue:
                    with mock.patch.object(
                        v2_lane.crosswalk_v2,
                        "classify_included_summary_v2",
                        wraps=(
                            v2_lane.crosswalk_v2
                            .classify_included_summary_v2
                        ),
                    ) as classify:
                        v2_lane.execute_business_slot(
                            campaign,
                            "generated-K-O01-known_good",
                            run_id="crosswalk-b-issued-001",
                        )
            issue.assert_called_once()
            classify.assert_called_once()

    def test_real_candidate_failure_is_included_sealed_and_not_replaced(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            ) as campaign:
                publication = v2_lane.execute_business_slot(
                    campaign,
                    "generated-K-C01-known_bad",
                    run_id="candidate-failure-001",
                )

            self.assertTrue(publication.sealed)
            self.assertEqual(
                publication.crosswalk_decision["trial_status"],
                "agent_error",
            )
            self.assertEqual(
                publication.crosswalk_decision["invalidity_reason"],
                "none",
            )
            self.assertEqual(
                publication.crosswalk_decision["execution_validity"],
                "valid",
            )
            self.assertFalse(
                publication.crosswalk_decision["replacement_allowed"]
            )
            self.assertEqual(
                publication.crosswalk_decision["outcome_inclusion"],
                "primary",
            )

    def test_real_prechannel_infra_is_excluded_and_replaced_same_slot(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            with v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            ) as campaign:
                pair = v2_lane.execute_prechannel_replacement(
                    campaign,
                    "generated-K-O01-known_good",
                    source_run_id="prechannel-source-001",
                    replacement_run_id="prechannel-replacement-001",
                )

            self.assertEqual(pair.source.raw_leaf_roles, ("process-exit-fact",))
            self.assertEqual(
                pair.source.artifact_roles,
                ("run_artifact", "crosswalk_decision"),
            )
            self.assertEqual(
                pair.source.crosswalk_decision["trial_status"],
                "infra_invalid",
            )
            self.assertEqual(
                pair.source.crosswalk_decision["outcome_inclusion"],
                "excluded",
            )
            self.assertTrue(
                pair.source.crosswalk_decision["replacement_allowed"]
            )
            self.assertEqual(pair.source.attempt, 1)
            self.assertEqual(pair.replacement.attempt, 2)
            self.assertEqual(pair.source.slot_id, pair.replacement.slot_id)
            self.assertEqual(
                pair.replacement_relation,
                ("prechannel-source-001", "prechannel-replacement-001"),
            )
            self.assertTrue(pair.source.sealed)
            self.assertTrue(pair.replacement.sealed)

    def test_post_reservation_failure_closes_campaign_and_lease(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            built, authorities = self._suite_inputs(root)
            campaign = v2_lane.prepare_campaign(
                V2,
                state_root=root / "formal",
                suite_build=built,
                authority_inputs=authorities,
                artifact_value_limits=(
                    preflight_v2.ARTIFACT_VALUE_LIMITS
                ),
            )
            with mock.patch.object(
                business_cases_v2,
                "execute_business_case",
                side_effect=RuntimeError("injected-after-reserve"),
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "injected-after-reserve"
                ):
                    v2_lane.execute_business_slot(
                        campaign,
                        "generated-K-O01-known_good",
                        run_id="failing-run-001",
                    )
            self.assertTrue(campaign._closed)
            self.assertEqual(len(campaign.handle._active_leases), 0)
            with self.assertRaises(v2_lane.TargetMaterializationError):
                v2_lane.execute_business_slot(
                    campaign,
                    "generated-K-C02-known_good",
                    run_id="must-not-continue-001",
                )

    def test_trajectory_gate_uses_only_channel_raw_execution_facts(self) -> None:
        gates = {
            gate["gate_id"]: gate
            for gate in v2_lane._phase1a_business_gates()
        }
        rpc = gates["rpc-trajectory-evidence-present"]
        broker = gates["broker-trajectory-evidence-present"]
        for gate in (rpc, broker):
            roles = {
                selector["role"]
                for selector in gate["ordered_leaf_selectors"]
            }
            self.assertNotIn("oracle-fact", roles)
            self.assertNotIn("trajectory-profile", roles)
            self.assertEqual(
                gate["predicate_expression"]["selector"][
                    "tool_or_component_ref"
                ],
                "workspace-snapshot",
            )
        self.assertEqual(
            {
                selector["role"]
                for selector in rpc["ordered_leaf_selectors"]
            },
            {
                "process-exit-fact",
                "materialized-episode-input",
                "workspace-snapshot",
            },
        )
        self.assertIn(
            "broker-transport-fact",
            {
                selector["role"]
                for selector in broker["ordered_leaf_selectors"]
            },
        )
        for channel, roles in (
            (
                "rpc",
                (
                    "process-exit-fact",
                    "materialized-episode-input",
                    "workspace-snapshot",
                ),
            ),
            (
                "broker",
                (
                    "process-exit-fact",
                    "materialized-episode-input",
                    "workspace-snapshot",
                    "broker-transport-fact",
                ),
            ),
        ):
            leaves = tuple(
                SimpleNamespace(
                    role=role,
                    identity=SimpleNamespace(
                        channel_mode=channel,
                        run_id=f"{channel}-run",
                    ),
                )
                for role in roles
            )
            evaluator_a._trajectory_predicate_context(leaves)
            verifier_leaves = tuple(
                {
                    "role": role,
                    "identity": {
                        "channel_mode": channel,
                        "run_id": f"{channel}-run",
                    },
                }
                for role in roles
            )
            verifier_b._trajectory_context(verifier_leaves)
            for missing in range(len(roles)):
                with self.subTest(channel=channel, missing=roles[missing]):
                    with self.assertRaises(
                        evaluator_a.EvaluatorAContractError
                    ):
                        evaluator_a._trajectory_predicate_context(
                            leaves[:missing] + leaves[missing + 1 :]
                        )
                    with self.assertRaises(Exception):
                        verifier_b._trajectory_context(
                            verifier_leaves[:missing]
                            + verifier_leaves[missing + 1 :]
                        )

    def test_a_and_b_reject_cross_channel_task_gate_assignment(self) -> None:
        campaign = v2_lane.compile_phase1a_campaign(V2)
        self.assertTrue(
            verifier_b.validate_business_gate_assignments(campaign)
        )
        drifted = copy.deepcopy(campaign)
        slot = next(
            row
            for row in drifted["logical_slots"]
            if row["slot_id"] == "generated-K-O01-known_good"
        )
        slot["required_gate_ids"] = [
            "broker-oracle-fact-present",
            "broker-trajectory-evidence-present",
        ]
        with self.assertRaises(Exception):
            verifier_b.validate_business_gate_assignments(drifted)

if __name__ == "__main__":
    unittest.main()
