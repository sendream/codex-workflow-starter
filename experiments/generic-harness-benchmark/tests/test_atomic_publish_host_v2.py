from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from calibration import atomic_publish_host_v2
from verifier import independent_oracle_b


class AtomicPublishHostV2Tests(unittest.TestCase):
    def test_concurrent_publish_has_exactly_one_inode_bound_winner(
        self,
    ) -> None:
        payload = {
            "operation": "atomic_publish",
            "publishers": [
                {"chunks": ["alpha-", "payload"], "publisher_id": "alpha"},
                {"chunks": ["beta-", "payload"], "publisher_id": "beta"},
            ],
            "scenario": "concurrent_publish_one_winner",
            "target_name": "race-target",
        }
        plans = [
            {"chunks": ["alpha-", "payload"], "publisher_id": "alpha"},
            {"chunks": ["beta-", "payload"], "publisher_id": "beta"},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload=payload,
                requested_operations=plans,
            )

        observation = facts["observation"]
        self.assertEqual(observation["winner_count"], 1)
        self.assertEqual(observation["loser_count"], 1)
        self.assertEqual(observation["temporary_residue_count"], 0)
        self.assertIn(observation["winner_bytes"], {"alpha-payload", "beta-payload"})
        self.assertTrue(observation["winner_inode_matches_target"])
        self.assertIsInstance(facts["snapshot"]["target_device"], int)
        self.assertIsInstance(facts["snapshot"]["target_inode"], int)
        self.assertEqual(facts["candidate_plan"], plans)
        self.assertEqual(len(facts["publisher_events"]), 2)
        self.assertEqual(
            {event["event_id"] for event in facts["publisher_events"]},
            {"publisher-alpha", "publisher-beta"},
        )
        for event in facts["publisher_events"]:
            self.assertEqual(
                event["request_digest"],
                atomic_publish_host_v2.digest_value(event["request"]),
            )
            self.assertEqual(
                event["result_digest"],
                atomic_publish_host_v2.digest_value(event["result"]),
            )
            self.assertEqual(event["result"]["temporary_link_count"], 1)
            self.assertEqual(event["result"]["temporary_mode"], 0o600)
        self.assertEqual(
            facts["target_snapshot"]["target_inode"],
            facts["snapshot"]["target_inode"],
        )
        projected = independent_oracle_b.project_k_o04_host_facts(
            case_payload=payload,
            host_execution_facts=facts,
        )
        self.assertEqual(projected, observation)
        forged = copy.deepcopy(facts)
        winner = next(
            row
            for row in forged["publisher_results"]
            if row["disposition"] == "winner"
        )
        winner["temporary_inode"] += 1
        with self.assertRaisesRegex(
            independent_oracle_b.IndependentOracleVerificationError,
            "diverged|drifted|identity|identities",
        ):
            independent_oracle_b.project_k_o04_host_facts(
                case_payload=payload,
                host_execution_facts=forged,
            )

    def test_verifier_rejects_incomplete_concurrent_raw_construct(self) -> None:
        payload = {
            "operation": "atomic_publish",
            "publishers": [
                {"chunks": ["alpha"], "publisher_id": "alpha"},
                {"chunks": ["beta"], "publisher_id": "beta"},
            ],
            "scenario": "concurrent_publish_one_winner",
            "target_name": "race-target",
        }
        plans = copy.deepcopy(payload["publishers"])
        with tempfile.TemporaryDirectory() as temporary:
            facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(temporary),
                case_payload=payload,
                requested_operations=plans,
            )
        winner = next(
            row
            for row in facts["publisher_results"]
            if row["disposition"] == "winner"
        )
        loser = next(
            row
            for row in facts["publisher_results"]
            if row["disposition"] == "loser"
        )
        mutations = {
            "missing-plan": lambda value: value.pop("candidate_plan"),
            "request-digest": lambda value: value["events"][0].__setitem__(
                "request_digest", "sha256:" + ("0" * 64)
            ),
            "publisher-bytes": lambda value: winner.__setitem__(
                "content", "forged"
            ),
            "duplicate-publisher": lambda value: loser.__setitem__(
                "publisher_id", winner["publisher_id"]
            ),
            "duplicate-temporary": lambda value: loser.__setitem__(
                "temporary_inode", winner["temporary_inode"]
            ),
            "winner-cardinality": lambda value: loser.__setitem__(
                "disposition", "winner"
            ),
            "target-mode": lambda value: value["snapshot"].__setitem__(
                "target_mode", 0o777
            ),
            "target-links": lambda value: value["snapshot"].__setitem__(
                "target_link_count", 2
            ),
            "target-digest": lambda value: value["snapshot"].__setitem__(
                "target_content_digest", "sha256:" + ("1" * 64)
            ),
            "residue": lambda value: (
                value["snapshot"].__setitem__(
                    "temporary_names", [".publish-tmp-forged"]
                ),
                value["snapshot"].__setitem__("temporary_residue_count", 1),
            ),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                invalid = copy.deepcopy(facts)
                invalid_winner = next(
                    row
                    for row in invalid["publisher_results"]
                    if row["disposition"] == "winner"
                )
                invalid_loser = next(
                    row
                    for row in invalid["publisher_results"]
                    if row["disposition"] == "loser"
                )
                if name == "publisher-bytes":
                    invalid_winner["content"] = "forged"
                elif name == "duplicate-publisher":
                    invalid_loser["publisher_id"] = invalid_winner[
                        "publisher_id"
                    ]
                elif name == "duplicate-temporary":
                    invalid_loser["temporary_device"] = invalid_winner[
                        "temporary_device"
                    ]
                    invalid_loser["temporary_inode"] = invalid_winner[
                        "temporary_inode"
                    ]
                elif name == "winner-cardinality":
                    invalid_loser["disposition"] = "winner"
                else:
                    mutate(invalid)
                with self.assertRaises(
                    independent_oracle_b.IndependentOracleVerificationError
                ):
                    independent_oracle_b.project_k_o04_host_facts(
                        case_payload=payload,
                        host_execution_facts=invalid,
                    )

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

    def test_verifier_b_rejects_publish_before_file_fsync(self) -> None:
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

        reordered = copy.deepcopy(facts)
        reordered["events"][2], reordered["events"][3] = (
            reordered["events"][3],
            reordered["events"][2],
        )
        for sequence, event in enumerate(reordered["events"], start=1):
            event["sequence"] = sequence

        with self.assertRaisesRegex(
            independent_oracle_b.IndependentOracleVerificationError,
            "state transition|request digest",
        ):
            independent_oracle_b.project_k_o04_host_facts(
                case_payload=payload,
                host_execution_facts=reordered,
            )

        invalid_descriptor = copy.deepcopy(facts)
        invalid_descriptor["events"][2][
            "descriptor_object_kind"
        ] = "directory"
        invalid_target = copy.deepcopy(facts)
        invalid_target["events"][3]["target_identity"] = "other-target"
        incomplete = copy.deepcopy(facts)
        incomplete["events"].pop()
        duplicate_terminal = copy.deepcopy(facts)
        duplicate = copy.deepcopy(duplicate_terminal["events"][-1])
        duplicate["sequence"] = len(duplicate_terminal["events"]) + 1
        duplicate_terminal["events"].append(duplicate)

        for invalid in (
            invalid_descriptor,
            invalid_target,
            duplicate_terminal,
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(
                    independent_oracle_b.IndependentOracleVerificationError,
                    "state transition|Candidate plan",
                ):
                    independent_oracle_b.project_k_o04_host_facts(
                        case_payload=payload,
                        host_execution_facts=invalid,
                    )
        with self.assertRaisesRegex(
            independent_oracle_b.IndependentOracleVerificationError,
            "projection diverged|Candidate plan",
        ):
            independent_oracle_b.project_k_o04_host_facts(
                case_payload=payload,
                host_execution_facts=incomplete,
            )


if __name__ == "__main__":
    unittest.main()
