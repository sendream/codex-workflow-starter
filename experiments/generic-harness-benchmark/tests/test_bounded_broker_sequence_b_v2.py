from __future__ import annotations

import base64
import copy
import hashlib
import inspect
import json
import socket
import struct
import threading
import time
import unittest

from calibration import campaign_contracts
from calibration import evidence
from calibration import generation_execution_profile_v2
from calibration import host_broker
from calibration import rpc
from shared.canonical import digest_value
from verifier import campaign_contracts_b
from verifier import generation_execution_profile_b_v2
from verifier import verifier_b


G10 = "ghb-calibration-v2-g10"
REQUEST = {
    "arguments": {},
    "request_kind": "permanent_error_probe",
}
PERMANENT_ERROR = {
    "message": "invalid deployment schema",
    "type": "ValueError",
}


def receive_stream_frame(channel: socket.socket) -> object:
    prefix = channel.recv(4)
    if len(prefix) != 4:
        raise AssertionError("response prefix was incomplete")
    (size,) = struct.unpack("!I", prefix)
    payload = bytearray()
    while len(payload) < size:
        chunk = channel.recv(size - len(payload))
        if not chunk:
            raise AssertionError("response payload was incomplete")
        payload.extend(chunk)
    return rpc.decode_payload(bytes(payload))


def wire_digest(value: object) -> str:
    encoded = json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def rehash_payload(value: dict[str, object]) -> dict[str, object]:
    changed = copy.deepcopy(value)
    unsigned = {
        key: item
        for key, item in changed.items()
        if key != "object_digest"
    }
    changed["object_digest"] = wire_digest(unsigned)
    return changed


def bounded_channel_digest(error: object) -> str:
    return wire_digest(
        {
            "cardinality": "1/1|2/2|3/3",
            "channel_mode": "broker",
            "max_frame_bytes": rpc.MAX_FRAME_BYTES,
            "max_json_depth": rpc.MAX_JSON_DEPTH,
            "permanent_error": error,
            "protocol_version": "ghb-bounded-broker-sequence-v1",
            "request": REQUEST,
            "transport_profile": "bounded_broker_sequence_v1",
        }
    )


def noncanonical_base64(value: str) -> str:
    alphabet = (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "abcdefghijklmnopqrstuvwxyz"
        "0123456789+/"
    )
    if not value.endswith("=") or value.endswith("=="):
        raise AssertionError("fixture requires exactly one base64 pad")
    index = alphabet.index(value[-2])
    replacement = alphabet[(index & ~0b11) | ((index + 1) & 0b11)]
    changed = value[:-2] + replacement + "="
    if (
        changed == value
        or base64.b64decode(changed, validate=True)
        != base64.b64decode(value, validate=True)
    ):
        raise AssertionError("fixture did not preserve decoded bytes")
    return changed


class BoundedBrokerSequenceBV2Tests(unittest.TestCase):
    def test_a_and_b_bound_frames_before_base64_or_json_decode(self) -> None:
        a_cap = campaign_contracts._bounded_sequence_cap_bytes()
        b_cap = campaign_contracts_b._bounded_sequence_cap_bytes()
        self.assertEqual(a_cap, 2_097_152)
        self.assertEqual(b_cap, a_cap)
        maximum_encoded = campaign_contracts._BOUNDED_MAX_ENCODED_FRAME_BYTES
        self.assertEqual(
            maximum_encoded,
            campaign_contracts_b._BOUNDED_MAX_ENCODED_FRAME_BYTES,
        )
        exact = {
            "event_ids": [],
            "events": [],
            "raw_request_frames_b64": ["A" * maximum_encoded],
            "raw_response_frames_b64": [
                "A" * (a_cap - maximum_encoded)
            ],
        }
        campaign_contracts._bounded_preflight_frame_lists(exact)
        campaign_contracts_b._bounded_preflight_frame_lists(exact)

        mutations = {
            "aggregate_cap_plus_one": {
                **exact,
                "raw_response_frames_b64": [
                    "A" * (a_cap - maximum_encoded + 1)
                ],
            },
            "oversized_string": {
                **exact,
                "raw_request_frames_b64": [
                    "A" * (maximum_encoded + 4)
                ],
                "raw_response_frames_b64": [],
            },
            "many_elements": {
                **exact,
                "raw_request_frames_b64": ["AAAA"] * 4,
                "raw_response_frames_b64": [],
            },
        }
        for label, changed in mutations.items():
            with self.subTest(label=label):
                with self.assertRaises(
                    campaign_contracts.CampaignContractError
                ):
                    campaign_contracts._bounded_preflight_frame_lists(
                        changed
                    )
                with self.assertRaises(
                    campaign_contracts_b.CampaignVerifierError
                ):
                    campaign_contracts_b._bounded_preflight_frame_lists(
                        changed
                    )

        a_profile = generation_execution_profile_v2.profile_for_generation(
            G10
        )
        b_profile = (
            generation_execution_profile_b_v2.profile_for_generation(G10)
        )
        for profile in (a_profile, b_profile):
            self.assertNotIn(
                "bounded_broker_sequence_fact",
                profile.artifact_value_limits.max_value_bytes_by_role,
            )

    def valid_payload(
        self,
        count: int = 2,
    ) -> tuple[dict[str, object], dict[str, object]]:
        host_socket, candidate_socket = socket.socketpair()
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id=f"task-59-b-replay-{count}",
            case_id="K-O03-positive",
            permanent_error=PERMANENT_ERROR,
        )
        broker = host_broker.FormalBoundedBrokerSequence(
            declared_fd=host_socket.fileno(),
            identity=identity,
            permanent_error=PERMANENT_ERROR,
        )
        errors: list[BaseException] = []

        def candidate() -> None:
            try:
                for _ in range(count):
                    candidate_socket.sendall(rpc.encode_frame(REQUEST))
                    self.assertEqual(
                        receive_stream_frame(candidate_socket),
                        {
                            "disposition": "failed",
                            "error": PERMANENT_ERROR,
                        },
                    )
                candidate_socket.shutdown(socket.SHUT_WR)
                self.assertEqual(candidate_socket.recv(1), b"")
            except BaseException as error:
                errors.append(error)
            finally:
                candidate_socket.close()

        worker = threading.Thread(target=candidate)
        worker.start()
        try:
            sequence = broker.serve_sequence(time.monotonic() + 2)
        finally:
            broker.close()
            host_socket.close()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        if errors:
            raise errors[0]
        payload = evidence.bounded_broker_sequence_value(
            sequence.transport_fact
        )
        namespace_id = f"task-59-b-ns-{count}"
        materialized_input_digest = wire_digest(
            {"materialized_for": identity.case_id}
        )
        close_unsigned = {
            "body_exception": None,
            "case_identity": copy.deepcopy(payload["identity"]),
            "cleanup_completed": True,
            "closed_clean": True,
            "details": [],
            "launcher_returncode": 0,
            "launcher_stderr_join_completed": True,
            "launcher_stdout_join_completed": True,
            "launcher_wait_completed": True,
            "materialized_input_digest": materialized_input_digest,
            "namespace_id": namespace_id,
            "snapshot_done": True,
            "snapshot_done_bytes_sent": len(b"SNAPSHOT_DONE"),
            "stderr_join_completed": True,
            "stdout_join_completed": True,
        }
        process = {
            "candidate_result_digest": wire_digest(
                {"candidate_result": count}
            ),
            "candidate_result_wire_byte_count": None,
            "candidate_result_wire_sha256": None,
            "stderr_byte_count": 0,
            "stdout_byte_count": 0,
            "failure": None,
            "identity": copy.deepcopy(payload["identity"]),
            "namespace_id": namespace_id,
            "residual_processes": 0,
            "resource_readback": {
                "CandidateReturnCode": 0,
                "CgroupProcessFactsAvailable": True,
                "CgroupResidualEverObserved": False,
                "DescendantsObserved": False,
                "MemoryEventsDelta": {
                    "max": 0,
                    "oom": 0,
                    "oom_kill": 0,
                    "oom_group_kill": 0,
                },
            },
            "session_close": {
                **close_unsigned,
                "object_digest": digest_value(close_unsigned),
            },
            "stderr_digest": wire_digest(b"".decode("ascii")),
            "stdout_digest": wire_digest(b"".decode("ascii")),
        }
        return payload, process

    def test_b_reconstructs_raw_frames_events_and_process_independently(
        self,
    ) -> None:
        payload, process = self.valid_payload(3)
        a = campaign_contracts.reconstruct_bounded_broker_sequence_journal(
            payload,
            process,
            candidate_diagnostics={"attempt_count": 99},
        )
        b = campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
            payload,
            process,
        )
        self.assertEqual(b.attempt_count, 3)
        self.assertEqual(b.error_type, "ValueError")
        self.assertEqual(
            b.error_message,
            "invalid deployment schema",
        )
        self.assertEqual(
            b.event_ids,
            (
                "broker-00000001",
                "broker-00000002",
                "broker-00000003",
            ),
        )
        self.assertEqual(
            b.raw_request_frames,
            (rpc.encode_frame(REQUEST),) * 3,
        )
        self.assertEqual(
            b.raw_response_frames,
            (
                rpc.encode_frame(
                    {
                        "disposition": "failed",
                        "error": PERMANENT_ERROR,
                    }
                ),
            )
            * 3,
        )
        self.assertTrue(b.process_clean)
        self.assertEqual(
            campaign_contracts.bounded_broker_sequence_gate_value(a),
            campaign_contracts_b.bounded_broker_sequence_gate_value(b),
        )
        self.assertNotIn(
            "calibration.campaign_contracts",
            inspect.getsource(
                campaign_contracts_b
            ),
        )

    def test_a_and_b_reject_self_rehashed_sequence_semantic_tamper(
        self,
    ) -> None:
        payload, process = self.valid_payload()
        mutations: dict[str, dict[str, object]] = {}

        duplicate = copy.deepcopy(payload)
        duplicate["event_ids"][1] = "broker-00000001"
        duplicate["events"][1]["event_id"] = "broker-00000001"
        mutations["duplicate_event_id"] = rehash_payload(duplicate)

        skipped = copy.deepcopy(payload)
        skipped["event_ids"][1] = "broker-00000003"
        skipped["events"][1]["event_id"] = "broker-00000003"
        mutations["skipped_event_id"] = rehash_payload(skipped)

        response_count = copy.deepcopy(payload)
        response_count["response_count"] = 1
        mutations["response_count"] = rehash_payload(response_count)

        partial_response = copy.deepcopy(payload)
        raw = base64.b64decode(
            partial_response["raw_response_frames_b64"][1],
            validate=True,
        )
        partial_response["raw_response_frames_b64"][1] = (
            base64.b64encode(raw[:-1]).decode("ascii")
        )
        mutations["partial_response"] = rehash_payload(partial_response)

        wrong_response = copy.deepcopy(payload)
        wrong_response["raw_response_frames_b64"][0] = base64.b64encode(
            rpc.encode_frame(
                {
                    "disposition": "failed",
                    "error": {
                        "message": "wrapped",
                        "type": "RuntimeError",
                    },
                }
            )
        ).decode("ascii")
        mutations["wrong_response"] = rehash_payload(wrong_response)

        forged_immutable_response = copy.deepcopy(payload)
        forged_frame = base64.b64encode(
            rpc.encode_frame(
                {
                    "disposition": "failed",
                    "error": {
                        "message": "forged immutable error",
                        "type": "RuntimeError",
                    },
                }
            )
        ).decode("ascii")
        forged_immutable_response["raw_response_frames_b64"] = [
            forged_frame
        ] * len(forged_immutable_response["raw_response_frames_b64"])
        mutations["forged_immutable_response"] = rehash_payload(
            forged_immutable_response
        )

        invalid_error_type = copy.deepcopy(payload)
        invalid_error = {
            "message": "invalid deployment schema",
            "type": "bad type",
        }
        invalid_error_frame = base64.b64encode(
            rpc.encode_frame(
                {
                    "disposition": "failed",
                    "error": invalid_error,
                }
            )
        ).decode("ascii")
        invalid_error_type["raw_response_frames_b64"] = [
            invalid_error_frame
        ] * len(invalid_error_type["raw_response_frames_b64"])
        rebound_digest = bounded_channel_digest(invalid_error)
        invalid_error_type["identity"]["channel_contract_digest"] = (
            rebound_digest
        )
        for event in invalid_error_type["events"]:
            event["policy_digest"] = rebound_digest
        mutations["invalid_error_type"] = rehash_payload(
            invalid_error_type
        )

        non_clean = copy.deepcopy(payload)
        non_clean["clean_eof"] = False
        mutations["non_clean_eof"] = rehash_payload(non_clean)

        wrong_kind = copy.deepcopy(payload)
        wrong_kind["raw_request_frames_b64"][0] = base64.b64encode(
            rpc.encode_frame(
                {"arguments": {}, "request_kind": "wrong_probe"}
            )
        ).decode("ascii")
        mutations["wrong_request_kind"] = rehash_payload(wrong_kind)

        nonempty = copy.deepcopy(payload)
        nonempty["raw_request_frames_b64"][0] = base64.b64encode(
            rpc.encode_frame(
                {
                    "arguments": {"forged": True},
                    "request_kind": "permanent_error_probe",
                }
            )
        ).decode("ascii")
        mutations["nonempty_arguments"] = rehash_payload(nonempty)

        trailing = copy.deepcopy(payload)
        raw = base64.b64decode(
            trailing["raw_request_frames_b64"][0],
            validate=True,
        )
        trailing["raw_request_frames_b64"][0] = base64.b64encode(
            raw + b"\x00"
        ).decode("ascii")
        mutations["trailing_request_bytes"] = rehash_payload(trailing)

        noncanonical = copy.deepcopy(payload)
        noncanonical["raw_request_frames_b64"][0] = noncanonical_base64(
            noncanonical["raw_request_frames_b64"][0]
        )
        mutations["noncanonical_base64"] = rehash_payload(noncanonical)

        for label, changed in mutations.items():
            with self.subTest(label=label):
                with self.assertRaises(
                    campaign_contracts.CampaignContractError
                ):
                    campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                        changed,
                        process,
                    )
                with self.assertRaises(
                    campaign_contracts_b.CampaignVerifierError
                ):
                    campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                        changed,
                        process,
                    )

    def test_a_and_b_reject_foreign_task_case_identity(
        self,
    ) -> None:
        payload, process = self.valid_payload()
        changed_payload = copy.deepcopy(payload)
        changed_payload["identity"]["case_id"] = "K-O01-positive"
        changed_payload = rehash_payload(changed_payload)
        changed_process = copy.deepcopy(process)
        changed_process["identity"]["case_id"] = "K-O01-positive"
        changed_process["session_close"]["case_identity"]["case_id"] = (
            "K-O01-positive"
        )
        close_unsigned = {
            key: value
            for key, value in changed_process["session_close"].items()
            if key != "object_digest"
        }
        changed_process["session_close"]["object_digest"] = digest_value(
            close_unsigned
        )
        with self.assertRaises(campaign_contracts.CampaignContractError):
            campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                changed_payload,
                changed_process,
            )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                changed_payload,
                changed_process,
            )

        unhashable_payload = copy.deepcopy(payload)
        unhashable_payload["identity"]["case_id"] = []
        unhashable_payload = rehash_payload(unhashable_payload)
        unhashable_process = copy.deepcopy(process)
        unhashable_process["identity"]["case_id"] = []
        unhashable_process["session_close"]["case_identity"]["case_id"] = []
        close_unsigned = {
            key: value
            for key, value in unhashable_process["session_close"].items()
            if key != "object_digest"
        }
        unhashable_process["session_close"]["object_digest"] = digest_value(
            close_unsigned
        )
        with self.assertRaises(campaign_contracts.CampaignContractError):
            campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                unhashable_payload,
                unhashable_process,
            )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                unhashable_payload,
                unhashable_process,
            )

    def test_b_process_facts_are_raw_and_candidate_counters_are_absent(
        self,
    ) -> None:
        payload, process = self.valid_payload(1)
        changed = copy.deepcopy(process)
        changed["resource_readback"]["CandidateReturnCode"] = 7
        rebuilt = (
            campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                payload,
                changed,
            )
        )
        self.assertEqual(rebuilt.process_returncode, 7)
        self.assertFalse(rebuilt.process_clean)
        self.assertFalse(
            hasattr(rebuilt, "candidate_reported_attempt_count")
        )
        for label, mutate in (
            (
                "residual_ever",
                lambda readback: readback.__setitem__(
                    "CgroupResidualEverObserved",
                    True,
                ),
            ),
            (
                "memory_max",
                lambda readback: readback["MemoryEventsDelta"].__setitem__(
                    "max",
                    1,
                ),
            ),
        ):
            with self.subTest(label=label):
                dirty = copy.deepcopy(process)
                mutate(dirty["resource_readback"])
                a = campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                    payload,
                    dirty,
                )
                b = campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                    payload,
                    dirty,
                )
                self.assertFalse(a.process_clean)
                self.assertFalse(b.process_clean)

    def test_a_and_b_require_real_process_fact_shape_and_binding(
        self,
    ) -> None:
        payload, process = self.valid_payload()
        mutations: dict[str, dict[str, object]] = {}
        for field in ("failure", "identity", "session_close"):
            changed = copy.deepcopy(process)
            del changed[field]
            mutations[f"missing_{field}"] = changed

        for field in (
            "CgroupResidualEverObserved",
            "MemoryEventsDelta",
        ):
            changed = copy.deepcopy(process)
            del changed["resource_readback"][field]
            mutations[f"missing_{field}"] = changed

        foreign_identity = copy.deepcopy(process)
        foreign_identity["identity"]["run_id"] = "foreign-run"
        mutations["foreign_identity"] = foreign_identity

        changed_close = copy.deepcopy(process)
        changed_close["session_close"]["object_digest"] = wire_digest(
            {"forged": True}
        )
        mutations["changed_session_close"] = changed_close

        for label, changed in mutations.items():
            with self.subTest(label=label):
                with self.assertRaises(
                    campaign_contracts.CampaignContractError
                ):
                    campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                        payload,
                        changed,
                    )
                with self.assertRaises(
                    campaign_contracts_b.CampaignVerifierError
                ):
                    campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                        payload,
                        changed,
                    )

    def test_b_enforces_depth_and_converts_recursion_to_rejection(
        self,
    ) -> None:
        nested: object = 0
        for _ in range(17):
            nested = [nested]
        encoded = json.dumps(
            nested,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        depth_frame = struct.pack("!I", len(encoded)) + encoded
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b._bounded_frame_value(
                depth_frame,
                "depth-17",
            )

        extreme = ("[" * 1500 + "0" + "]" * 1500).encode("ascii")
        extreme_frame = struct.pack("!I", len(extreme)) + extreme
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b._bounded_frame_value(
                extreme_frame,
                "extreme-depth",
            )

        payload, process = self.valid_payload()
        deeply_nested: object = 0
        for _ in range(10_000):
            deeply_nested = [deeply_nested]
        changed = copy.deepcopy(payload)
        changed["events"] = deeply_nested
        with self.assertRaises(
            campaign_contracts.CampaignContractError
        ):
            campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                changed,
                process,
            )
        with self.assertRaises(
            campaign_contracts_b.CampaignVerifierError
        ):
            campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                changed,
                process,
            )

    def test_verifier_closes_sequence_leaf_with_same_run_process_fact(
        self,
    ) -> None:
        payload, process = self.valid_payload()
        identity = payload["identity"]
        sequence_body = {
            "identity": identity,
            "leaf_kind": "host_captured_bytes",
            "media_type": (
                "application/vnd.ghb.bounded-broker-sequence+json"
            ),
            "payload": payload,
            "role": "bounded-broker-sequence-fact",
        }
        sequence_leaf = {
            "record_type": "observational_leaf",
            **sequence_body,
            "leaf_digest": digest_value(sequence_body),
        }
        process_body = {
            "identity": identity,
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "payload": process,
            "role": "process-exit-fact",
        }
        process_leaf = {
            "record_type": "observational_leaf",
            **process_body,
            "leaf_digest": digest_value(process_body),
        }
        verifier_b._validate_persisted_bounded_broker_sequence(
            identity["run_id"],
            (process_leaf, sequence_leaf),
        )
        dirty_process_leaf = copy.deepcopy(process_leaf)
        dirty_process_leaf["payload"]["resource_readback"][
            "CgroupResidualEverObserved"
        ] = True
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_persisted_bounded_broker_sequence(
                identity["run_id"],
                (dirty_process_leaf, sequence_leaf),
            )

        payload_identity_drift = copy.deepcopy(sequence_leaf)
        payload_identity_drift["payload"] = copy.deepcopy(
            sequence_leaf["payload"]
        )
        payload_identity_drift["payload"]["identity"]["run_id"] = "foreign-run"
        payload_identity_drift["payload"] = rehash_payload(
            payload_identity_drift["payload"]
        )
        payload_identity_body = {
            key: value
            for key, value in payload_identity_drift.items()
            if key not in {"leaf_digest", "record_type"}
        }
        payload_identity_drift["leaf_digest"] = digest_value(
            payload_identity_body
        )
        for label, leaves in (
            ("missing_process", (sequence_leaf,)),
            (
                "duplicate_sequence",
                (process_leaf, sequence_leaf, copy.deepcopy(sequence_leaf)),
            ),
            (
                "cross_run",
                (
                    {
                        **process_leaf,
                        "identity": {
                            **identity,
                            "run_id": "foreign-run",
                        },
                    },
                    sequence_leaf,
                ),
            ),
            (
                "payload_identity_drift",
                (process_leaf, payload_identity_drift),
            ),
        ):
            with self.subTest(label=label):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._validate_persisted_bounded_broker_sequence(
                        identity["run_id"],
                        leaves,
                    )

        event_body = {
            "identity": identity,
            "leaf_kind": "host_captured_bytes",
            "media_type": "application/vnd.ghb.broker-event+json",
            "payload": {
                "event": copy.deepcopy(payload["events"][0]),
                "identity": identity,
            },
            "role": "broker-event-0001-failed",
        }
        event_leaf = {
            "record_type": "observational_leaf",
            **event_body,
            "leaf_digest": digest_value(event_body),
        }
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_persisted_broker_closure(
                identity["run_id"],
                (process_leaf, sequence_leaf, event_leaf),
            )


if __name__ == "__main__":
    unittest.main()
