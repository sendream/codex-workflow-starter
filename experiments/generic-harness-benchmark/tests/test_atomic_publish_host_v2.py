from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from calibration import atomic_publish_host_v2
from verifier import independent_oracle_b


class AtomicPublishHostV2Tests(unittest.TestCase):
    def test_candidate_requested_operations_drive_host_state_machine(
        self,
    ) -> None:
        requests = [
            {"arguments": {}, "request_kind": "open_temp_exclusive"},
            {
                "arguments": {"chunk": "replacement"},
                "request_kind": "write_chunk",
            },
            {"arguments": {}, "request_kind": "fsync_file"},
            {"arguments": {}, "request_kind": "publish_noreplace"},
            {"arguments": {}, "request_kind": "abort_and_cleanup"},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload={
                    "attempted_chunks": ["replacement"],
                    "existing_target_bytes": "sentinel",
                    "operation": "atomic_publish",
                    "scenario": "existing_target_no_overwrite",
                    "target_name": "publish-target",
                },
                requested_operations=requests,
            )

        observation = facts["observation"]
        self.assertEqual(
            observation["publish_disposition"],
            "target_exists_no_overwrite",
        )
        self.assertEqual(observation["target_bytes"], "sentinel")
        self.assertTrue(observation["target_preserved"])
        self.assertEqual(observation["temporary_residue_count"], 0)
        self.assertEqual(observation["observation_authority"], "host_broker")
        self.assertEqual(
            [event["request_kind"] for event in facts["events"]],
            [request["request_kind"] for request in requests],
        )
        self.assertEqual(
            [event["sequence"] for event in facts["events"]],
            [1, 2, 3, 4, 5],
        )
        self.assertEqual(
            facts["events"][2]["descriptor_object_kind"],
            "regular_file",
        )
        self.assertEqual(
            facts["snapshot"]["target_content"],
            "sentinel",
        )

    def test_durability_facts_bind_order_and_descriptor_types(self) -> None:
        requests = [
            {"arguments": {}, "request_kind": "open_temp_exclusive"},
            {
                "arguments": {"chunk": "durable"},
                "request_kind": "write_chunk",
            },
            {"arguments": {}, "request_kind": "fsync_file"},
            {"arguments": {}, "request_kind": "publish_noreplace"},
            {
                "arguments": {},
                "request_kind": "fsync_parent_directory",
            },
        ]
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload={
                    "chunks": ["durable"],
                    "operation": "atomic_publish",
                    "scenario": "file_and_directory_fsync_observation",
                    "target_name": "durable-target",
                },
                requested_operations=requests,
            )

        observation = facts["observation"]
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

    def test_missing_directory_fsync_cannot_fabricate_durability(self) -> None:
        requests = [
            {"arguments": {}, "request_kind": "open_temp_exclusive"},
            {
                "arguments": {"chunk": "durable"},
                "request_kind": "write_chunk",
            },
            {"arguments": {}, "request_kind": "fsync_file"},
            {"arguments": {}, "request_kind": "publish_noreplace"},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload={
                    "chunks": ["durable"],
                    "operation": "atomic_publish",
                    "scenario": "file_and_directory_fsync_observation",
                    "target_name": "durable-target",
                },
                requested_operations=requests,
            )

        observation = facts["observation"]
        self.assertEqual(
            observation["durability_sequence"],
            ["write_complete", "temporary_file_fsync", "atomic_publish"],
        )
        self.assertEqual(observation["directory_fsync_count"], 0)

    def test_out_of_order_fsync_is_rejected_by_host_state_machine(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(
                atomic_publish_host_v2.AtomicPublishHostError,
                "state",
            ):
                atomic_publish_host_v2.execute_atomic_publish_requests(
                    root=Path(temporary),
                    case_payload={
                        "chunks": ["durable"],
                        "operation": "atomic_publish",
                        "scenario": "file_and_directory_fsync_observation",
                        "target_name": "durable-target",
                    },
                    requested_operations=[
                        {
                            "arguments": {},
                            "request_kind": "open_temp_exclusive",
                        },
                        {
                            "arguments": {},
                            "request_kind": "fsync_parent_directory",
                        },
                    ],
                )

    def test_verifier_b_reprojects_raw_host_facts(self) -> None:
        payload = {
            "chunks": ["durable"],
            "operation": "atomic_publish",
            "scenario": "file_and_directory_fsync_observation",
            "target_name": "durable-target",
        }
        requests = [
            {"arguments": {}, "request_kind": "open_temp_exclusive"},
            {
                "arguments": {"chunk": "durable"},
                "request_kind": "write_chunk",
            },
            {"arguments": {}, "request_kind": "fsync_file"},
            {"arguments": {}, "request_kind": "publish_noreplace"},
            {
                "arguments": {},
                "request_kind": "fsync_parent_directory",
            },
        ]
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload=payload,
                requested_operations=requests,
            )

        projected = independent_oracle_b.project_k_o04_host_facts(
            case_payload=payload,
            host_execution_facts=facts,
        )
        self.assertEqual(projected, facts["observation"])

        forged = copy.deepcopy(facts)
        forged["observation"]["directory_fsync_count"] = 99
        with self.assertRaisesRegex(
            independent_oracle_b.IndependentOracleVerificationError,
            "projection diverged",
        ):
            independent_oracle_b.project_k_o04_host_facts(
                case_payload=payload,
                host_execution_facts=forged,
            )


if __name__ == "__main__":
    unittest.main()
