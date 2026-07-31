from __future__ import annotations

import copy
import unittest
from pathlib import Path
from unittest import mock

from calibration import generation_execution_profile_v2 as producer_profile
from shared.canonical import digest_value
from verifier import generation_execution_profile_b_v2 as verifier_profile


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
G10_TASKS = (
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
)
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
G9_FORMAL_ROOT = (
    REPOSITORY_ROOT
    / ".agent-state"
    / "experiments"
    / "ghb-calibration-v2-g9-task55-state"
)


class GenerationExecutionProfileV2Tests(unittest.TestCase):
    def _parse_both(self, generation: str):
        value = producer_profile.generation_execution_profile_value(generation)
        return (
            producer_profile.parse_generation_execution_profile(
                value,
                expected_generation=generation,
            ),
            verifier_profile.parse_generation_execution_profile(
                value,
                expected_generation=generation,
            ),
        )

    def test_complete_g10_profile_freezes_routing_and_cardinality(self) -> None:
        for profile in self._parse_both(G10):
            self.assertEqual(profile.generation, G10)
            self.assertEqual(profile.ordered_task_ids, G10_TASKS)
            self.assertEqual(profile.i1_task_ids, G10_TASKS)
            self.assertEqual(
                profile.candidate_channel_by_task["K-O03"],
                "bounded_broker_sequence_v1",
            )
            self.assertEqual(profile.generated_slot_count, 40)
            self.assertEqual(profile.adversarial_slot_count, 64)
            self.assertEqual(profile.mutation_row_count, 63)
            self.assertEqual(profile.mutation_vector_count, 95)
            self.assertEqual(profile.total_slot_count, 167)
            self.assertEqual(
                profile.formal_namespace_limits.max_root_entries,
                1536,
            )
            self.assertEqual(
                profile.formal_namespace_limits.max_total_bytes,
                536870912,
            )
            self.assertEqual(
                profile.formal_namespace_limits.max_single_artifact_bytes,
                4194304,
            )
            self.assertLessEqual(profile.expected_capacity.root_entries, 1418)
            self.assertGreaterEqual(
                profile.expected_capacity.remaining_root_entries,
                118,
            )
            self.assertEqual(
                profile.raw_case_facts_maximum_witness_bytes,
                1633805,
            )
            self.assertEqual(
                profile.artifact_value_limits.max_value_bytes_by_role[
                    "raw_case_facts"
                ],
                2097152,
            )
            self.assertEqual(
                profile.artifact_value_limits.max_value_bytes_by_role[
                    "workspace_capture_failure_fact"
                ],
                131072,
            )
            self.assertEqual(
                profile.expected_capacity.total_bytes,
                394177257,
            )
            self.assertEqual(
                profile.expected_capacity.largest_artifact_bytes,
                2097886,
            )
            self.assertGreater(
                profile.expected_capacity.largest_artifact_bytes,
                profile.artifact_value_limits.max_value_bytes_by_role[
                    "raw_case_facts"
                ],
            )
            self.assertEqual(
                profile.eligible_root_entries,
                len(profile.eligible_entry_ids),
            )
            self.assertEqual(
                profile.eligible_entry_set_digest,
                digest_value(sorted(profile.eligible_entry_ids)),
            )

    def test_g9_profile_preserves_the_historical_capacity_envelope(self) -> None:
        captured_entry_ids = frozenset(
            path.name for path in G9_FORMAL_ROOT.iterdir() if path.is_file()
        )
        for profile in self._parse_both(G9):
            self.assertEqual(profile.generated_slot_count, 40)
            self.assertEqual(profile.adversarial_slot_count, 32)
            self.assertEqual(profile.mutation_row_count, 50)
            self.assertEqual(profile.mutation_vector_count, 82)
            self.assertEqual(profile.total_slot_count, 122)
            self.assertEqual(profile.expected_capacity.root_entries, 985)
            self.assertEqual(
                profile.formal_namespace_limits.max_root_entries,
                1024,
            )
            self.assertEqual(
                profile.formal_namespace_limits.max_total_bytes,
                268435456,
            )
            self.assertEqual(
                profile.formal_namespace_limits.max_single_artifact_bytes,
                4194304,
            )
            self.assertEqual(profile.eligible_root_entries, 984)
            self.assertEqual(
                profile.eligible_entry_ids,
                captured_entry_ids,
            )

    def test_generation_limits_caps_and_eligible_digest_cannot_be_mixed(
        self,
    ) -> None:
        g9 = producer_profile.generation_execution_profile_value(G9)
        g10 = producer_profile.generation_execution_profile_value(G10)
        invalid_values = []
        for field in (
            "formal_namespace_limits",
            "artifact_value_limits",
            "raw_case_facts_limits",
        ):
            mixed = copy.deepcopy(g10)
            mixed[field] = copy.deepcopy(g9[field])
            invalid_values.append(mixed)
        substituted = copy.deepcopy(g10)
        substituted["eligible_entry_ids"][0] = "equal-count-substitution.json"
        invalid_values.append(substituted)

        for value in invalid_values:
            with self.subTest(field=next(
                key for key in value if value[key] != g10.get(key)
            )):
                with self.assertRaises(
                    producer_profile.GenerationExecutionProfileError
                ):
                    producer_profile.parse_generation_execution_profile(
                        value,
                        expected_generation=G10,
                    )
                with self.assertRaises(
                    verifier_profile.GenerationExecutionProfileBError
                ):
                    verifier_profile.parse_generation_execution_profile(
                        value,
                        expected_generation=G10,
                    )

    def test_a_and_b_parsers_do_not_call_each_other(self) -> None:
        value = producer_profile.generation_execution_profile_value(G10)
        with mock.patch.object(
            producer_profile,
            "parse_generation_execution_profile",
            side_effect=AssertionError("A parser reached"),
        ):
            parsed = verifier_profile.parse_generation_execution_profile(
                value,
                expected_generation=G10,
            )
        self.assertEqual(parsed.generation, G10)


if __name__ == "__main__":
    unittest.main()
