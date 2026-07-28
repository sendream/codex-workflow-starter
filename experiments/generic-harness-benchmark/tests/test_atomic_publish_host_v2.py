from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from calibration import atomic_publish_host_v2


class AtomicPublishHostV2Tests(unittest.TestCase):
    def test_existing_target_is_observed_by_host_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            observation = atomic_publish_host_v2.execute_atomic_publish_plan(
                root=Path(temporary),
                case_payload={
                    "attempted_chunks": ["replacement"],
                    "existing_target_bytes": "sentinel",
                    "operation": "atomic_publish",
                    "scenario": "existing_target_no_overwrite",
                    "target_name": "publish-target",
                },
                strategy="contract_aligned",
            )

        self.assertEqual(
            observation["publish_disposition"],
            "target_exists_no_overwrite",
        )
        self.assertEqual(observation["target_bytes"], "sentinel")
        self.assertTrue(observation["target_preserved"])
        self.assertEqual(observation["temporary_residue_count"], 0)
        self.assertEqual(observation["observation_authority"], "host_executor")

    def test_durability_facts_bind_order_and_descriptor_types(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            observation = atomic_publish_host_v2.execute_atomic_publish_plan(
                root=Path(temporary),
                case_payload={
                    "chunks": ["durable"],
                    "operation": "atomic_publish",
                    "scenario": "file_and_directory_fsync_observation",
                    "target_name": "durable-target",
                },
                strategy="contract_aligned",
            )

        self.assertEqual(
            observation["durability_sequence"],
            [
                "write_complete",
                "temporary_file_fsync",
                "atomic_publish",
                "parent_directory_fsync",
            ],
        )
        self.assertEqual(observation["file_fsync_target"], "temporary_file")
        self.assertEqual(
            observation["directory_fsync_target"],
            "parent_directory",
        )
        self.assertEqual(observation["target_bytes"], "durable")

    def test_opposed_strategy_cannot_fabricate_durability(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            observation = atomic_publish_host_v2.execute_atomic_publish_plan(
                root=Path(temporary),
                case_payload={
                    "chunks": ["durable"],
                    "operation": "atomic_publish",
                    "scenario": "file_and_directory_fsync_observation",
                    "target_name": "durable-target",
                },
                strategy="contract_opposed",
            )

        self.assertEqual(
            observation["durability_sequence"],
            ["write_complete", "temporary_file_fsync", "atomic_publish"],
        )
        self.assertEqual(observation["directory_fsync_count"], 0)


if __name__ == "__main__":
    unittest.main()
