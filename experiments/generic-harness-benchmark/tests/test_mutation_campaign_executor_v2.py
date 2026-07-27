from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from calibration import (
    formal_namespace,
    mutation_campaign_executor,
    mutations_v2,
    preflight_v2,
    v2_lane,
)
from calibration.generation import FormalGenerationError
from shared.canonical import digest_value
from verifier import assurance_targets_v2, campaign_contracts_b, verifier_b

from tests.test_formal_namespace_v2 import (
    GENERATION,
    artifact_name,
    suite_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "calibration" / "v2"


class MutationCampaignExecutorV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.contract = preflight_v2.compile_campaign_contract(
            authority_root=V2,
            mutation_catalog_path=V2 / "critical-mutations.json",
        )
        self.campaign = v2_lane.compile_phase1a_campaign(V2)
        self.policy = {
            "schema_version": 2,
            "suite_generation": GENERATION,
            "campaign_requirements": self.campaign,
            "gates": [],
        }
        self.catalog = json.loads(
            (V2 / "critical-mutations.json").read_text(encoding="utf-8")
        )
        self.handle = formal_namespace.provision_formal_root(
            self.root / "formal"
        )
        self.addCleanup(self.handle.close)
        formal_namespace.publish_suite_manifest(
            self.handle,
            suite_manifest(
                {
                    "instrument_policy_digest": digest_value(
                        self.policy
                    )
                }
            ),
        )

    def mutation_slots(self) -> list[preflight_v2.LogicalSlot]:
        return [
            slot
            for slot in self.contract.logical_slots
            if slot.cohort == "critical_mutation"
        ]

    def reserve(
        self,
        slot: preflight_v2.LogicalSlot,
        index: int,
    ) -> formal_namespace.RunLease:
        return formal_namespace.reserve_run(
            self.handle,
            GENERATION,
            f"mutation-production-{index:02d}",
            formal_namespace.RunReservation(
                task_id=slot.task_id,
                arm=slot.arm,
                attempt=1,
                trial_descriptor_digest=slot.trial_descriptor_digest,
            ),
        )

    def test_single_multi_vector_slot_rematerializes_and_seals(self) -> None:
        slot = next(
            row
            for row in self.mutation_slots()
            if row.slot_id
            == "mutation-single-fd-broker-secret-dataflow"
        )
        lease = self.reserve(slot, 0)
        real_builder = mutations_v2.build_task9b1_seed_set
        retained_seeds: list[object] = []

        def fresh_builder(root: Path) -> object:
            seed = real_builder(root)
            retained_seeds.append(seed)
            return seed

        real_crosswalk = (
            campaign_contracts_b.recompute_mutation_crosswalk
        )

        def guarded_crosswalk(
            authority: object,
            receipts: object,
            *,
            expected_run_id: str,
            expected_vector_ids: object,
        ) -> object:
            receipt_tuple = tuple(receipts)
            vector_tuple = tuple(expected_vector_ids)
            with self.assertRaises(TypeError):
                campaign_contracts_b.MutationOutcomeReceipt()
            forged = object.__new__(
                campaign_contracts_b.MutationOutcomeReceipt
            )
            for field in (
                "run_id",
                "vector_id",
                "source_digest",
                "receipt_digest",
            ):
                object.__setattr__(
                    forged,
                    field,
                    getattr(receipt_tuple[0], field),
                )
            with self.assertRaises(
                campaign_contracts_b.CampaignVerifierError
            ):
                real_crosswalk(
                    authority,
                    (forged, *receipt_tuple[1:]),
                    expected_run_id=expected_run_id,
                    expected_vector_ids=vector_tuple,
                )
            with self.assertRaises(
                campaign_contracts_b.CampaignVerifierError
            ):
                real_crosswalk(
                    authority,
                    (copy.copy(receipt_tuple[0]), *receipt_tuple[1:]),
                    expected_run_id=expected_run_id,
                    expected_vector_ids=vector_tuple,
                )
            with self.assertRaises(
                campaign_contracts_b.CampaignVerifierError
            ):
                real_crosswalk(
                    authority,
                    receipt_tuple,
                    expected_run_id=f"{expected_run_id}-foreign",
                    expected_vector_ids=vector_tuple,
                )
            with self.assertRaises(
                campaign_contracts_b.CampaignVerifierError
            ):
                real_crosswalk(
                    authority,
                    (
                        receipt_tuple[0],
                        receipt_tuple[0],
                        *receipt_tuple[2:],
                    ),
                    expected_run_id=expected_run_id,
                    expected_vector_ids=vector_tuple,
                )
            decision = real_crosswalk(
                authority,
                receipt_tuple,
                expected_run_id=expected_run_id,
                expected_vector_ids=vector_tuple,
            )
            with self.assertRaises(
                campaign_contracts_b.CampaignVerifierError
            ):
                real_crosswalk(
                    authority,
                    receipt_tuple,
                    expected_run_id=expected_run_id,
                    expected_vector_ids=vector_tuple,
                )
            return decision

        with patch.object(
            mutations_v2,
            "build_task9b1_seed_set",
            side_effect=fresh_builder,
        ), patch.object(
            campaign_contracts_b,
            "recompute_mutation_crosswalk",
            side_effect=guarded_crosswalk,
        ):
            result = mutation_campaign_executor.execute_mutation_slot(
                self.handle,
                lease,
                slot,
                instrument_policy=self.policy,
                mutation_catalog=self.catalog,
                v2_root=V2,
            )

        self.assertEqual(result.mutation_id, slot.mutation_id)
        self.assertEqual(len(result.vectors), 3)
        self.assertEqual(len(retained_seeds), 3)
        self.assertEqual(len({id(seed) for seed in retained_seeds}), 3)
        self.assertEqual(
            len(
                {
                    vector.baseline_target_digest
                    for vector in result.vectors
                }
            ),
            1,
        )
        self.assertEqual(
            tuple(vector.vector_ordinal for vector in result.vectors),
            (53, 54, 55),
        )
        expected_artifact_ids = {
            artifact_id
            for vector in result.vectors
            for artifact_id in (
                (
                    f"mutation-{vector.vector_ordinal:03d}-input-"
                    f"{digest_value({'vector_id': vector.vector_id, 'vector_ordinal': vector.vector_ordinal})[7:31]}"
                ),
                (
                    f"mutation-{vector.vector_ordinal:03d}-rejection-"
                    f"{digest_value({'vector_id': vector.vector_id, 'vector_ordinal': vector.vector_ordinal})[7:31]}"
                ),
            )
        }
        published_names = {
            path.name for path in self.handle.report_path.iterdir()
        }
        self.assertTrue(
            {
                artifact_name(result.run_id, artifact_id)
                for artifact_id in expected_artifact_ids
            }.issubset(published_names)
        )
        leaves: list[dict[str, object]] = []
        for path in self.handle.report_path.iterdir():
            if path.suffix != ".json":
                continue
            record = json.loads(path.read_bytes())
            if (
                record.get("record_type") == "run_artifact"
                and str(record.get("artifact_id", "")).startswith(
                    "mutation-"
                )
            ):
                leaf = assurance_targets_v2.validate_trial_evidence_target(
                    record["value"],
                    expected_run_id=result.run_id,
                )
                leaves.append(leaf)
        self.assertEqual(len(leaves), 6)
        first_input = next(
            leaf for leaf in leaves if leaf["leaf_kind"] == "mutation_input"
        )
        first_fact = next(
            leaf
            for leaf in leaves
            if leaf["leaf_kind"] == "verifier_execution_fact"
            and leaf["payload"]["vector_id"]
            == first_input["payload"]["vector_id"]
        )
        reobserved = campaign_contracts_b.reobserve_mutation_input(
            first_input["payload"]
        )
        self.assertEqual(
            first_fact["payload"]["observer_result_digest"],
            reobserved.object_digest,
        )
        definition = next(
            row
            for row in self.catalog["mutations"]
            if row["mutation_id"] == result.mutation_id
        )
        gate = verifier_b._recompute_mutation_gate(
            definition,
            first_input,
            first_fact,
        )
        self.assertEqual(gate.status, "pass", gate)
        self.assertTrue(gate.actual_boolean)
        tampered = dict(first_input)
        tampered["leaf_digest"] = digest_value({"tampered": True})
        with self.assertRaises(
            assurance_targets_v2.AssuranceTargetError
        ):
            assurance_targets_v2.validate_trial_evidence_target(
                tampered,
                expected_run_id=result.run_id,
            )
        self.assertTrue(result.sealed)
        with self.assertRaises(FormalGenerationError):
            formal_namespace.inspect_run_lease_binding(
                self.handle,
                lease,
            )

    def test_fifty_slot_formal_campaign_publishes_eighty_two_vectors(
        self,
    ) -> None:
        slots = self.mutation_slots()
        leases = [
            self.reserve(slot, index)
            for index, slot in enumerate(slots)
        ]
        result = mutation_campaign_executor.execute_mutation_campaign(
            self.handle,
            tuple(zip(slots, leases, strict=True)),
            instrument_policy=self.policy,
            mutation_catalog=self.catalog,
            v2_root=V2,
        )

        self.assertEqual(result.slot_count, 50)
        self.assertEqual(result.vector_count, 82)
        self.assertEqual(len(result.run_index_digests), 50)
        self.assertEqual(len(set(result.run_index_digests)), 50)
        self.assertEqual(
            tuple(item.mutation_id for item in result.slots),
            tuple(slot.mutation_id for slot in slots),
        )

    def test_fifty_slot_dry_plan_has_no_execution_side_effects(self) -> None:
        slots = self.mutation_slots()
        leases = [
            self.reserve(slot, index)
            for index, slot in enumerate(slots)
        ]
        before = {
            path.name for path in self.handle.report_path.iterdir()
        }
        plan = mutation_campaign_executor.validate_mutation_campaign_plan(
            self.handle,
            tuple(zip(slots, leases, strict=True)),
            instrument_policy=self.policy,
            mutation_catalog=self.catalog,
        )

        self.assertEqual(plan.slot_count, 50)
        self.assertEqual(plan.vector_count, 82)
        self.assertEqual(
            plan.ordered_mutation_ids,
            tuple(slot.mutation_id for slot in slots),
        )
        self.assertEqual(
            {path.name for path in self.handle.report_path.iterdir()},
            before,
        )
        for lease in leases:
            formal_namespace.inspect_run_lease_binding(
                self.handle,
                lease,
            )

    def test_campaign_rejects_reordered_slots_before_execution(self) -> None:
        slots = self.mutation_slots()
        leases = [
            self.reserve(slot, index)
            for index, slot in enumerate(slots)
        ]
        planned = list(zip(slots, leases, strict=True))
        planned[0], planned[1] = planned[1], planned[0]

        with patch.object(
            mutation_campaign_executor,
            "execute_mutation_slot",
        ) as execute:
            with self.assertRaises(
                mutation_campaign_executor.MutationCampaignExecutionError
            ):
                mutation_campaign_executor.execute_mutation_campaign(
                    self.handle,
                    tuple(planned),
                    instrument_policy=self.policy,
                    mutation_catalog=self.catalog,
                    v2_root=V2,
                )
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
