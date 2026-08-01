from __future__ import annotations

import base64
import copy
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path


RUNNER = Path(__file__).resolve().parents[1] / "runner"
sys.path.insert(0, str(RUNNER / "calibration"))

from calibration import campaign_contracts
from calibration import authority_source_v2
from calibration import evidence
from calibration import generation_execution_profile_v2
from calibration import host_broker
from calibration import rpc
from calibration import sandbox
from calibration import sandbox_supervisor
from calibration import snapshot
from calibration import v2_authorities
from calibration.runtime_closure import validate_runtime_closure
from shared.canonical import canonical_bytes, digest_value

try:
    from stage_c_successor_authority import (
        BENCHMARK_ROOT,
        materialize_successor_tree,
    )
except ModuleNotFoundError:
    from .stage_c_successor_authority import (
        BENCHMARK_ROOT,
        materialize_successor_tree,
    )


G10 = "ghb-calibration-v2-g10"
REQUEST = {
    "arguments": {},
    "request_kind": "permanent_error_probe",
}
PERMANENT_ERROR = {
    "message": "invalid deployment schema",
    "type": "ValueError",
}
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CLOSURE_PATH = (
    REPOSITORY_ROOT
    / "experiments/generic-harness-benchmark/calibration/v2"
    / "sandbox-runtime-closure.yaml"
)


def receive_stream_frame(channel: socket.socket) -> tuple[object, bytes]:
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
    raw = prefix + bytes(payload)
    return rpc.decode_payload(bytes(payload)), raw


class BoundedBrokerSequenceV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._authority_temporary = tempfile.TemporaryDirectory()
        cls._successor_root = materialize_successor_tree(
            Path(cls._authority_temporary.name) / "benchmark"
        )
        identity, tree_digest = (
            authority_source_v2.inspect_authority_source_root(
                cls._successor_root
            )
        )
        cls.successor_source = authority_source_v2.open_authority_source(
            root=cls._successor_root,
            expected_generation=G10,
            source_mode="successor_staging",
            root_identity=identity,
            authority_tree_digest=tree_digest,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._authority_temporary.cleanup()

    @classmethod
    def bounded_case(
        cls,
        *,
        candidate_behavior: str = "complete_two",
        authority_source=None,
        permanent_error: dict[str, object] | None = None,
        run_id: str | None = None,
    ):
        source = (
            cls.successor_source
            if authority_source is None
            else authority_source
        )
        return sandbox.build_bounded_broker_sequence_case(
            authority_source=source,
            run_id=(
                f"task-59-sandbox-{time.monotonic_ns()}"
                if run_id is None
                else run_id
            ),
            case_id="K-O03-positive",
            task_id="K-O03",
            arm="known_good",
            permanent_error=(
                PERMANENT_ERROR
                if permanent_error is None
                else permanent_error
            ),
            candidate_behavior=candidate_behavior,
        )

    def run_sequence(
        self,
        request_frames: list[tuple[bytes, bool]],
        *,
        trailing: bytes = b"",
        clean_eof: bool = True,
        controlled_write_fault=None,
        deadline_seconds: float = 1.0,
        permanent_error: dict[str, object] | None = None,
        run_id: str | None = None,
    ):
        selected_error = (
            PERMANENT_ERROR
            if permanent_error is None
            else permanent_error
        )
        host_socket, candidate_socket = socket.socketpair()
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id=(
                f"task-59-sequence-{time.monotonic_ns()}"
                if run_id is None
                else run_id
            ),
            case_id="K-O03-positive",
            permanent_error=selected_error,
        )
        broker = sandbox.open_bounded_broker_sequence(
            authority_source=self.successor_source,
            task_id="K-O03",
            declared_fd=host_socket.fileno(),
            identity=identity,
            permanent_error=selected_error,
            controlled_write_fault=controlled_write_fault,
        )
        responses: list[tuple[object, bytes]] = []
        errors: list[BaseException] = []

        def candidate() -> None:
            try:
                for raw_frame, expects_response in request_frames:
                    candidate_socket.sendall(raw_frame)
                    if expects_response:
                        responses.append(
                            receive_stream_frame(candidate_socket)
                        )
                if trailing:
                    candidate_socket.sendall(trailing)
                if clean_eof:
                    candidate_socket.shutdown(socket.SHUT_WR)
                candidate_socket.settimeout(deadline_seconds + 1)
                self.assertEqual(candidate_socket.recv(1), b"")
            except BaseException as error:
                errors.append(error)
            finally:
                candidate_socket.close()

        worker = threading.Thread(target=candidate)
        worker.start()
        try:
            sequence = broker.serve_sequence(
                time.monotonic() + deadline_seconds
            )
        finally:
            broker.close()
            host_socket.close()
        worker.join(deadline_seconds + 2)
        self.assertFalse(worker.is_alive())
        if errors:
            raise errors[0]
        return sequence, responses

    def test_red_case_is_not_bound_to_the_successor_authority_source(
        self,
    ) -> None:
        case = self.bounded_case()
        try:
            self.assertIs(case.authority_source, self.successor_source)
            self.assertEqual(
                case.authority_source.source_mode,
                "successor_staging",
            )
            self.assertEqual(
                case.materialized_input_fact.public_spec_digest,
                digest_value(
                    v2_authorities.load_public_spec(
                        "K-O03",
                        authority_source=self.successor_source,
                    )
                ),
            )
        finally:
            for setup_file in case.setup_files:
                os.close(setup_file.source_fd)

    def test_k_c02_materialization_cannot_be_relabelled_as_k_o03(
        self,
    ) -> None:
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
            authority_source=self.successor_source,
        )
        relabelled = v2_authorities.build_materialized_input_fact(
            case_id="K-O03-positive",
            channel_mode="broker",
            public_spec_digest=inputs.fact.public_spec_digest,
            treatment_bundle_digest=inputs.fact.treatment_bundle_digest,
            files=inputs.fact.files,
            rpc_request_digest=None,
            setup_layout_digest=inputs.fact.setup_layout_digest,
        )
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id="task-59-k-c02-relabel",
            case_id="K-O03-positive",
            permanent_error=PERMANENT_ERROR,
        )
        try:
            with self.assertRaises(sandbox.SandboxContractError):
                sandbox.BoundedBrokerSequenceCase(
                    identity=identity,
                    authority_source=self.successor_source,
                    task_id="K-O03",
                    arm="known_good",
                    permanent_error=PERMANENT_ERROR,
                    candidate_behavior="complete_one",
                    setup_files=inputs.setup_files,
                    materialized_input_fact=relabelled,
                )
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_post_compile_source_drift_is_rejected_before_spawn(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(
                Path(temporary) / "benchmark"
            )
            identity, tree_digest = (
                authority_source_v2.inspect_authority_source_root(root)
            )
            source = authority_source_v2.open_authority_source(
                root=root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            case = self.bounded_case(authority_source=source)
            public_path = (
                root
                / "calibration/v2/public-specs/K-O03.json"
            )
            public_path.write_bytes(public_path.read_bytes() + b"\n")
            try:
                with self.assertRaises(sandbox.SandboxContractError):
                    sandbox.fresh_case(
                        case,
                        validate_runtime_closure(CLOSURE_PATH),
                    )
            finally:
                for setup_file in case.setup_files:
                    os.close(setup_file.source_fd)

    def test_execution_receipt_rejects_authority_source_replacement(
        self,
    ) -> None:
        identity, tree_digest = (
            authority_source_v2.inspect_authority_source_root(
                self._successor_root
            )
        )
        replacement = authority_source_v2.open_authority_source(
            root=self._successor_root,
            expected_generation=G10,
            source_mode="successor_staging",
            root_identity=identity,
            authority_tree_digest=tree_digest,
        )
        pre_session_case = self.bounded_case()
        try:
            object.__setattr__(
                pre_session_case,
                "authority_source",
                replacement,
            )
            with self.assertRaises(sandbox.SandboxContractError):
                sandbox.fresh_case(
                    pre_session_case,
                    validate_runtime_closure(CLOSURE_PATH),
                )
        finally:
            object.__setattr__(
                pre_session_case,
                "authority_source",
                self.successor_source,
            )
            for setup_file in pre_session_case.setup_files:
                os.close(setup_file.source_fd)
        case = self.bounded_case()
        session = sandbox.fresh_case(
            case,
            validate_runtime_closure(CLOSURE_PATH),
        )
        state = sandbox._require_execution_contract_receipt(session)
        receipt = sandbox._execution_contract_payload(state)
        binding = receipt["bounded_broker_authority"]
        self.assertEqual(
            binding["entrypoint_id"],
            "bounded_broker_sequence_v1",
        )
        self.assertEqual(
            receipt["bounded_broker_profile"],
            binding["entrypoint_id"],
        )
        self.assertEqual(binding["issuance_object_id"], id(self.successor_source))
        self.assertEqual(binding["root_identity"], self.successor_source.root_identity)
        self.assertEqual(
            binding["authority_tree_digest"],
            self.successor_source.authority_tree_digest,
        )
        self.assertEqual(binding["permanent_error"], PERMANENT_ERROR)
        self.assertEqual(
            binding["materialized_input_digests"],
            {
                "materialized_input_digest": (
                    case.materialized_input_fact.materialized_input_digest
                ),
                "object_digest": case.materialized_input_fact.object_digest,
                "public_spec_digest": (
                    case.materialized_input_fact.public_spec_digest
                ),
                "setup_layout_digest": (
                    case.materialized_input_fact.setup_layout_digest
                ),
                "treatment_bundle_digest": (
                    case.materialized_input_fact.treatment_bundle_digest
                ),
            },
        )
        self.assertEqual(
            receipt["case_identity"],
            evidence._identity_value(case.identity),
        )
        try:
            object.__setattr__(case, "authority_source", replacement)
            with self.assertRaises(sandbox.SandboxContractError):
                with session:
                    self.fail("replaced source reached Sandbox body")
        finally:
            object.__setattr__(case, "authority_source", self.successor_source)
            for setup_file in case.setup_files:
                os.close(setup_file.source_fd)

    def test_factory_entrypoint_drift_cannot_reach_real_sandbox(
        self,
    ) -> None:
        case = self.bounded_case(candidate_behavior="complete_one")
        object.__setattr__(case, "entrypoint_id", "forged_profile")
        try:
            with self.assertRaises(
                sandbox.SandboxContractError
            ) as captured:
                session = sandbox.fresh_case(
                    case,
                    validate_runtime_closure(CLOSURE_PATH),
                )
                with session:
                    execution = session.run()
                sandbox.require_closed_execution(session, execution)
            self.assertEqual(
                captured.exception.reason_code,
                "invalid_bounded_broker_sequence_case",
            )
        finally:
            object.__setattr__(
                case,
                "entrypoint_id",
                "bounded_broker_sequence_v1",
            )
            for setup_file in case.setup_files:
                os.close(setup_file.source_fd)

    def test_red_real_non_clean_eof_is_exact_on_every_run(self) -> None:
        closure = validate_runtime_closure(CLOSURE_PATH)
        for ordinal in range(8):
            case = self.bounded_case(candidate_behavior="non_clean_eof")
            try:
                session = sandbox.fresh_case(
                    case,
                    closure,
                    resource_policy=sandbox.ResourcePolicy(wall_seconds=1),
                )
                with session:
                    execution = session.run()
                fact = execution.bounded_broker_sequence_fact
                self.assertIsNotNone(fact, ordinal)
                self.assertEqual(
                    (
                        fact.sequence_state,
                        fact.clean_eof,
                        fact.reason_code,
                        fact.request_count,
                        fact.response_count,
                    ),
                    (
                        "candidate_protocol_error",
                        False,
                        "non_clean_eof",
                        1,
                        1,
                    ),
                    ordinal,
                )
                self.assertEqual(len(fact.raw_request_frames), 1, ordinal)
                self.assertEqual(len(fact.raw_response_frames), 1, ordinal)
                close = sandbox.require_closed_execution(session, execution)
                self.assertTrue(close.closed_clean, ordinal)
            finally:
                for setup_file in case.setup_files:
                    os.close(setup_file.source_fd)

    def test_red_host_protocol_deadline_precedes_outer_deadline(self) -> None:
        outer_deadline = time.monotonic() + 1
        host_deadline = sandbox._bounded_broker_host_protocol_deadline(
            outer_deadline,
            wall_seconds=1,
        )
        self.assertLess(host_deadline, outer_deadline)

    def test_red_three_maximum_frames_fit_raw_case_fact_cap(self) -> None:
        maximum_single_frame_error = {
            "message": "x" * (rpc.MAX_FRAME_BYTES - 67),
            "type": "ValueError",
        }
        with self.assertRaises(host_broker.BrokerContractError):
            host_broker.build_bounded_broker_sequence_identity(
                generation=G10,
                run_id="task-59-cap-three-max",
                case_id="K-O03-positive",
                permanent_error=maximum_single_frame_error,
            )
        derived_maximum_error = self.maximum_error_for_run(
            "task-59-cap-three-max"
        )
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id="task-59-cap-three-max",
            case_id="K-O03-positive",
            permanent_error=derived_maximum_error,
        )
        with self.assertRaises(host_broker.BrokerContractError):
            host_broker.build_bounded_broker_sequence_identity(
                generation=G10,
                run_id="task-59-cap-three-max",
                case_id="K-O03-positive",
                permanent_error={
                    "message": (
                        "x" * (len(derived_maximum_error["message"]) + 1)
                    ),
                    "type": "ValueError",
                },
            )
        sequence, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST), True)] * 3,
            permanent_error=derived_maximum_error,
            deadline_seconds=2.0,
            run_id="task-59-cap-three-max",
        )
        leaf = evidence.build_bounded_broker_sequence_leaf(
            sequence.transport_fact
        )
        cap = generation_execution_profile_v2.profile_for_generation(
            G10
        ).raw_case_facts_limits["canonical_bytes"]
        self.assertLessEqual(len(leaf.payload_bytes), cap)
        worst = max(
            len(canonical_bytes(value))
            for value in host_broker._bounded_sequence_capacity_values(
                identity,
                derived_maximum_error,
            )
        )
        self.assertLessEqual(worst, cap)
        self.assertLess(cap - worst, 13)

    @staticmethod
    def process_fact(
        identity: dict[str, object],
        returncode: int = 0,
    ) -> dict[str, object]:
        namespace_id = "task-59-a-process"
        materialized_input_digest = digest_value("task-59-materialized")
        close_unsigned = {
            "body_exception": None,
            "case_identity": dict(identity),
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
        return {
            "candidate_result_digest": digest_value("task-59-result"),
            "candidate_result_wire_byte_count": None,
            "candidate_result_wire_sha256": None,
            "stderr_byte_count": 0,
            "stdout_byte_count": 0,
            "failure": None,
            "identity": dict(identity),
            "namespace_id": namespace_id,
            "residual_processes": 0,
            "resource_readback": {
                "CandidateReturnCode": returncode,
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
            "stderr_digest": digest_value(""),
            "stdout_digest": digest_value(""),
        }

    @staticmethod
    def maximum_error_for_run(run_id: str) -> dict[str, object]:
        lower = 1
        upper = rpc.MAX_FRAME_BYTES - 67
        while lower < upper:
            midpoint = (lower + upper + 1) // 2
            try:
                host_broker.build_bounded_broker_sequence_identity(
                    generation=G10,
                    run_id=run_id,
                    case_id="K-O03-positive",
                    permanent_error={
                        "message": "x" * midpoint,
                        "type": "ValueError",
                    },
                )
            except host_broker.BrokerContractError:
                upper = midpoint - 1
            else:
                lower = midpoint
        return {
            "message": "x" * lower,
            "type": "ValueError",
        }

    def test_two_frames_require_a_separate_bounded_state_machine(self) -> None:
        one_shot_host, one_shot_candidate = socket.socketpair()
        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="permanent_error_probe",
                    argument_types={},
                    action="deny",
                    result_literal=None,
                ),
            )
        )
        one_shot_identity = host_broker.build_case_identity(
            generation=G10,
            run_id="task-59-one-shot-red",
            case_id="K-O03-positive",
            channel_mode="broker",
            probe_behavior="request_echo",
            policy=policy,
        )
        one_shot = host_broker.FormalHostBroker(
            declared_fd=one_shot_host.fileno(),
            identity=one_shot_identity,
            policy=policy,
        )
        try:
            frame = rpc.encode_frame(REQUEST)
            one_shot_candidate.sendall(frame + frame)
            one_shot_candidate.shutdown(socket.SHUT_WR)
            rejected = one_shot.serve_optional(time.monotonic() + 1)
        finally:
            one_shot.close()
            one_shot_host.close()
            one_shot_candidate.close()
        self.assertEqual(
            rejected.transport_fact.reason_code,
            "second_frame_or_trailing_bytes",
        )

        bounded_host, bounded_candidate = socket.socketpair()
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id="task-59-bounded-two",
            case_id="K-O03-positive",
            permanent_error=PERMANENT_ERROR,
        )
        bounded = host_broker.FormalBoundedBrokerSequence(
            declared_fd=bounded_host.fileno(),
            identity=identity,
            permanent_error=PERMANENT_ERROR,
        )
        responses: list[tuple[object, bytes]] = []

        def candidate() -> None:
            try:
                for _ in range(2):
                    bounded_candidate.sendall(rpc.encode_frame(REQUEST))
                    responses.append(receive_stream_frame(bounded_candidate))
                bounded_candidate.shutdown(socket.SHUT_WR)
                self.assertEqual(bounded_candidate.recv(1), b"")
            finally:
                bounded_candidate.close()

        worker = threading.Thread(target=candidate)
        worker.start()
        try:
            sequence = bounded.serve_sequence(time.monotonic() + 2)
        finally:
            bounded.close()
            bounded_host.close()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(sequence.transport_fact.request_count, 2)
        self.assertEqual(sequence.transport_fact.response_count, 2)
        self.assertEqual(
            tuple(event.event_id for event in sequence.events),
            ("broker-00000001", "broker-00000002"),
        )
        self.assertEqual(
            [value for value, _raw in responses],
            [
                {"disposition": "failed", "error": PERMANENT_ERROR},
                {"disposition": "failed", "error": PERMANENT_ERROR},
            ],
        )

    def test_one_two_and_three_complete_exchanges_are_exact(self) -> None:
        for count in (1, 2, 3):
            with self.subTest(count=count):
                sequence, responses = self.run_sequence(
                    [(rpc.encode_frame(REQUEST), True)] * count
                )
                fact = sequence.transport_fact
                self.assertEqual(fact.profile_id, "bounded_broker_sequence_v1")
                self.assertEqual(fact.sequence_state, "complete")
                self.assertEqual(fact.request_count, count)
                self.assertEqual(fact.response_count, count)
                self.assertTrue(fact.clean_eof)
                self.assertIsNone(fact.reason_code)
                self.assertIsNone(fact.failure_origin)
                self.assertEqual(
                    fact.raw_request_frames,
                    (rpc.encode_frame(REQUEST),) * count,
                )
                self.assertEqual(
                    fact.raw_response_frames,
                    (
                        rpc.encode_frame(
                            {
                                "disposition": "failed",
                                "error": PERMANENT_ERROR,
                            }
                        ),
                    )
                    * count,
                )
                self.assertEqual(
                    tuple(event.event_id for event in fact.events),
                    tuple(
                        f"broker-{ordinal:08d}"
                        for ordinal in range(1, count + 1)
                    ),
                )
                self.assertEqual(
                    [value for value, _raw in responses],
                    [
                        {
                            "disposition": "failed",
                            "error": PERMANENT_ERROR,
                        }
                    ]
                    * count,
                )

    def test_zero_and_four_requests_are_candidate_protocol_failures(
        self,
    ) -> None:
        zero, _ = self.run_sequence([])
        self.assertEqual(zero.transport_fact.request_count, 0)
        self.assertEqual(zero.transport_fact.response_count, 0)
        self.assertEqual(
            zero.transport_fact.reason_code,
            "request_count_out_of_bounds",
        )
        self.assertEqual(zero.transport_fact.failure_origin, "candidate")

        four, responses = self.run_sequence(
            [
                (rpc.encode_frame(REQUEST), True),
                (rpc.encode_frame(REQUEST), True),
                (rpc.encode_frame(REQUEST), True),
                (rpc.encode_frame(REQUEST), False),
            ]
        )
        self.assertEqual(four.transport_fact.request_count, 4)
        self.assertEqual(four.transport_fact.response_count, 3)
        self.assertEqual(len(responses), 3)
        self.assertEqual(
            four.transport_fact.reason_code,
            "request_count_out_of_bounds",
        )
        self.assertEqual(
            tuple(event.event_id for event in four.events),
            (
                "broker-00000001",
                "broker-00000002",
                "broker-00000003",
            ),
        )

    def test_maximum_error_preserves_worst_failure_journals_in_sandbox(
        self,
    ) -> None:
        closure = validate_runtime_closure(CLOSURE_PATH)
        cases = (
            (
                "four_requests",
                "task-59-max-four",
                "request_count_out_of_bounds",
                4,
            ),
            (
                "max_malformed_after_three",
                "task-59-max-malformed",
                "trailing_bytes",
                3,
            ),
        )
        for behavior, run_id, reason_code, request_count in cases:
            with self.subTest(behavior=behavior):
                permanent_error = self.maximum_error_for_run(run_id)
                case = self.bounded_case(
                    candidate_behavior=behavior,
                    permanent_error=permanent_error,
                    run_id=run_id,
                )
                try:
                    session = sandbox.fresh_case(
                        case,
                        closure,
                        resource_policy=sandbox.ResourcePolicy(
                            wall_seconds=4
                        ),
                    )
                    with session:
                        execution = session.run()
                    fact = execution.bounded_broker_sequence_fact
                    self.assertIsNotNone(fact)
                    self.assertEqual(
                        (
                            fact.sequence_state,
                            fact.reason_code,
                            fact.failure_origin,
                            fact.request_count,
                            fact.response_count,
                            len(fact.raw_request_frames),
                            len(fact.raw_response_frames),
                        ),
                        (
                            "candidate_protocol_error",
                            reason_code,
                            "candidate",
                            request_count,
                            3,
                            4,
                            3,
                        ),
                    )
                    self.assertEqual(
                        (
                            execution.failure.origin,
                            execution.failure.reason_code,
                            execution.failure.detail,
                        ),
                        (
                            "candidate",
                            "broker_protocol_error",
                            reason_code,
                        ),
                    )
                    leaf = evidence.build_bounded_broker_sequence_leaf(fact)
                    self.assertLessEqual(
                        len(leaf.payload_bytes),
                        host_broker.bounded_broker_sequence_cap_bytes(),
                    )
                    close = sandbox.require_closed_execution(
                        session,
                        execution,
                    )
                    self.assertTrue(close.closed_clean)
                finally:
                    for setup_file in case.setup_files:
                        os.close(setup_file.source_fd)

    def test_partial_request_and_response_are_retained_as_raw_bytes(
        self,
    ) -> None:
        partial_request, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST)[:2], False)]
        )
        self.assertEqual(partial_request.transport_fact.request_count, 0)
        self.assertEqual(
            partial_request.transport_fact.raw_request_frames,
            (rpc.encode_frame(REQUEST)[:2],),
        )
        self.assertEqual(
            partial_request.transport_fact.reason_code,
            "truncated_frame",
        )

        fault = rpc.controlled_host_write_fault(
            terminal_observation="deadline_expired",
            bytes_written=3,
        )
        partial_response, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST), False)],
            controlled_write_fault=fault,
        )
        self.assertEqual(partial_response.transport_fact.request_count, 1)
        self.assertEqual(partial_response.transport_fact.response_count, 0)
        self.assertEqual(
            partial_response.transport_fact.raw_response_frames,
            (
                rpc.encode_frame(
                    {
                        "disposition": "failed",
                        "error": PERMANENT_ERROR,
                    }
                )[:3],
            ),
        )
        self.assertEqual(
            partial_response.transport_fact.reason_code,
            "response_timed_out",
        )

    def test_request_shape_trailing_bytes_and_non_clean_eof_fail_closed(
        self,
    ) -> None:
        bad_requests = (
            {
                "arguments": {},
                "request_kind": "other_probe",
            },
            {
                "arguments": {"attempt_count": 1},
                "request_kind": "permanent_error_probe",
            },
        )
        for request in bad_requests:
            with self.subTest(request=request):
                sequence, responses = self.run_sequence(
                    [(rpc.encode_frame(request), False)]
                )
                self.assertEqual(responses, [])
                self.assertEqual(
                    sequence.transport_fact.reason_code,
                    "invalid_bounded_broker_request",
                )
                self.assertEqual(
                    sequence.transport_fact.failure_origin,
                    "candidate",
                )

        trailing, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST), True)],
            trailing=b"\x7f",
        )
        self.assertEqual(trailing.transport_fact.request_count, 1)
        self.assertEqual(
            trailing.transport_fact.reason_code,
            "trailing_bytes",
        )
        self.assertFalse(trailing.transport_fact.clean_eof)

        non_clean, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST), True)],
            clean_eof=False,
            deadline_seconds=0.1,
        )
        self.assertEqual(
            non_clean.transport_fact.reason_code,
            "non_clean_eof",
        )
        self.assertFalse(non_clean.transport_fact.clean_eof)

    def test_evidence_persists_raw_frames_and_candidate_counter_is_diagnostic(
        self,
    ) -> None:
        sequence, _ = self.run_sequence(
            [(rpc.encode_frame(REQUEST), True)] * 3
        )
        payload = evidence.bounded_broker_sequence_value(
            sequence.transport_fact
        )
        leaf = evidence.build_bounded_broker_sequence_leaf(
            sequence.transport_fact
        )
        self.assertEqual(leaf.role, "bounded-broker-sequence-fact")
        self.assertEqual(
            leaf.media_type,
            "application/vnd.ghb.bounded-broker-sequence+json",
        )
        self.assertEqual(
            json.loads(leaf.payload_bytes),
            payload,
        )
        self.assertEqual(
            tuple(
                base64.b64decode(value, validate=True)
                for value in payload["raw_request_frames_b64"]
            ),
            sequence.transport_fact.raw_request_frames,
        )
        self.assertEqual(
            tuple(
                base64.b64decode(value, validate=True)
                for value in payload["raw_response_frames_b64"]
            ),
            sequence.transport_fact.raw_response_frames,
        )
        derived = campaign_contracts.reconstruct_bounded_broker_sequence_journal(
            payload,
            self.process_fact(payload["identity"]),
            candidate_diagnostics={
                "attempt_count": 1,
                "error": {"message": "forged", "type": "RuntimeError"},
            },
        )
        self.assertEqual(derived.attempt_count, 3)
        self.assertEqual(derived.error_type, "ValueError")
        self.assertEqual(
            derived.error_message,
            "invalid deployment schema",
        )
        self.assertEqual(derived.candidate_reported_attempt_count, 1)
        self.assertNotIn(
            "candidate_reported_attempt_count",
            campaign_contracts.bounded_broker_sequence_gate_value(derived),
        )

    def test_sandbox_profile_selection_requires_exact_g10_authority(
        self,
    ) -> None:
        self.assertEqual(
            sandbox.select_bounded_broker_sequence_profile(
                authority_source=self.successor_source,
                task_id="K-O03",
                case_id="K-O03-positive",
            ),
            "bounded_broker_sequence_v1",
        )
        active_identity, active_digest = (
            authority_source_v2.inspect_authority_source_root(BENCHMARK_ROOT)
        )
        active_g9 = authority_source_v2.open_authority_source(
            root=BENCHMARK_ROOT,
            expected_generation=generation_execution_profile_v2.G9,
            source_mode="active_tracked",
            root_identity=active_identity,
            authority_tree_digest=active_digest,
        )
        for source, task_id, case_id in (
            (None, "K-O03", "K-O03-positive"),
            (active_g9, "K-O03", "K-O03-positive"),
            (self.successor_source, "K-O04", "K-O03-positive"),
            (self.successor_source, "K-O03", "K-O01-positive"),
            (self.successor_source, "K-O03", []),
        ):
            with self.subTest(
                source_mode=getattr(source, "source_mode", None),
                task_id=task_id,
            ):
                with self.assertRaises(sandbox.SandboxContractError):
                    sandbox.select_bounded_broker_sequence_profile(
                        authority_source=source,
                        task_id=task_id,
                        case_id=case_id,
                    )

        with self.assertRaises(TypeError):
            sandbox.select_bounded_broker_sequence_profile(
                profile=(
                    generation_execution_profile_v2.profile_for_generation(
                        G10
                    )
                ),
                task_id="K-O03",
                case_id="K-O03-positive",
            )

        with self.assertRaises(host_broker.BrokerContractError):
            host_broker.build_bounded_broker_sequence_identity(
                generation=G10,
                run_id="task-59-foreign-task",
                case_id="K-O01-positive",
                permanent_error=PERMANENT_ERROR,
            )

    def test_permanent_error_must_fit_the_wrapped_response_frame(
        self,
    ) -> None:
        with self.assertRaises(host_broker.BrokerContractError):
            host_broker.build_bounded_broker_sequence_identity(
                generation=G10,
                run_id="task-59-oversized-error",
                case_id="K-O03-positive",
                permanent_error={
                    "message": "x" * (rpc.MAX_FRAME_BYTES - 66),
                    "type": "ValueError",
                },
            )

    def test_supervisor_uses_the_same_fd_for_all_requests(self) -> None:
        host_socket, candidate_socket = socket.socketpair()
        identity = host_broker.build_bounded_broker_sequence_identity(
            generation=G10,
            run_id="task-59-supervisor",
            case_id="K-O03-positive",
            permanent_error=PERMANENT_ERROR,
        )
        broker = sandbox.open_bounded_broker_sequence(
            authority_source=self.successor_source,
            task_id="K-O03",
            declared_fd=host_socket.fileno(),
            identity=identity,
            permanent_error=PERMANENT_ERROR,
        )
        candidate_results: list[object] = []

        def candidate() -> None:
            candidate_results.append(
                sandbox_supervisor._bounded_broker_sequence_v1(
                    candidate_socket.detach(),
                    request_count=2,
                    absolute_deadline=time.monotonic() + 2,
                )
            )

        worker = threading.Thread(target=candidate)
        worker.start()
        try:
            sequence = broker.serve_sequence(time.monotonic() + 2)
        finally:
            broker.close()
            host_socket.close()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(sequence.transport_fact.request_count, 2)
        self.assertEqual(
            candidate_results,
            [
                {
                    "attempt_count": 2,
                    "error": PERMANENT_ERROR,
                    "outcome": "permanent_failure",
                }
            ],
        )

    def test_real_sandbox_session_persists_the_bounded_sequence_leaf(
        self,
    ) -> None:
        case = self.bounded_case()
        try:
            session = sandbox.fresh_case(
                case,
                validate_runtime_closure(CLOSURE_PATH),
            )
            with tempfile.TemporaryDirectory() as temporary:
                with session:
                    execution = session.run()
                    self.assertIsNone(execution.failure)
                    self.assertIsNone(execution.broker_transport_fact)
                    self.assertIsNotNone(
                        execution.bounded_broker_sequence_fact
                    )
                    self.assertEqual(
                        execution.bounded_broker_sequence_fact.request_count,
                        2,
                    )
                    pending = evidence.capture_pending_workspace_snapshot(
                        session=session,
                        case=case,
                        execution=execution,
                        destination=Path(temporary) / "snapshot",
                        limits=snapshot.SnapshotLimits(),
                    )
                bundle = evidence.build_gate_scoped_leaf_bundle(
                    session=session,
                    case=case,
                    execution=execution,
                    pending_snapshot=pending,
                )
                evidence.validate_gate_scoped_leaf_bundle(bundle)
                process_leaf = next(
                    leaf
                    for leaf in bundle.leaves
                    if leaf.role == "process-exit-fact"
                )
                snapshot_leaf = next(
                    leaf
                    for leaf in bundle.leaves
                    if leaf.role == "workspace-snapshot"
                )
                sequence_leaf = next(
                    leaf
                    for leaf in bundle.leaves
                    if leaf.role == "bounded-broker-sequence-fact"
                )

                dirty_process = copy.deepcopy(process_leaf.payload)
                dirty_process["resource_readback"][
                    "CgroupResidualEverObserved"
                ] = True
                dirty_process_leaf = evidence._new_leaf(
                    identity=case.identity,
                    leaf_kind=process_leaf.leaf_kind,
                    role=process_leaf.role,
                    media_type=process_leaf.media_type,
                    payload=dirty_process,
                    host_owned=True,
                )
                rebound_snapshot = copy.deepcopy(snapshot_leaf.payload)
                rebound_snapshot["process_binding_digest"] = digest_value(
                    dirty_process
                )
                rebound_snapshot_leaf = evidence._new_leaf(
                    identity=case.identity,
                    leaf_kind=snapshot_leaf.leaf_kind,
                    role=snapshot_leaf.role,
                    media_type=snapshot_leaf.media_type,
                    payload=rebound_snapshot,
                    host_owned=True,
                )
                dirty_bundle = evidence.GateScopedLeafBundle(
                    identity=bundle.identity,
                    channel_mode=bundle.channel_mode,
                    materialized_input_digest=(
                        bundle.materialized_input_digest
                    ),
                    leaves=tuple(
                        dirty_process_leaf
                        if leaf is process_leaf
                        else rebound_snapshot_leaf
                        if leaf is snapshot_leaf
                        else leaf
                        for leaf in bundle.leaves
                    ),
                )
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.validate_gate_scoped_leaf_bundle(
                        dirty_bundle
                    )

                sequence_payload = sequence_leaf.payload
                event_leaf = evidence._new_leaf(
                    identity=case.identity,
                    leaf_kind="host_captured_bytes",
                    role="broker-event-0001-failed",
                    media_type="application/vnd.ghb.broker-event+json",
                    payload={
                        "event": sequence_payload["events"][0],
                        "identity": sequence_payload["identity"],
                    },
                    host_owned=True,
                )
                mixed_bundle = evidence.GateScopedLeafBundle(
                    identity=bundle.identity,
                    channel_mode=bundle.channel_mode,
                    materialized_input_digest=(
                        bundle.materialized_input_digest
                    ),
                    leaves=(*bundle.leaves, event_leaf),
                )
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.validate_gate_scoped_leaf_bundle(
                        mixed_bundle
                    )
        finally:
            for setup_file in case.setup_files:
                os.close(setup_file.source_fd)
        bounded = [
            leaf
            for leaf in bundle.leaves
            if leaf.role == "bounded-broker-sequence-fact"
        ]
        self.assertEqual(len(bounded), 1)
        payload = json.loads(bounded[0].payload_bytes)
        self.assertEqual(payload["request_count"], 2)
        self.assertEqual(payload["response_count"], 2)
        self.assertTrue(payload["clean_eof"])

    def test_bounded_protocol_failure_is_not_prechannel_failure(
        self,
    ) -> None:
        case = self.bounded_case(candidate_behavior="zero_requests")
        try:
            session = sandbox.fresh_case(
                case,
                validate_runtime_closure(CLOSURE_PATH),
            )
            with session:
                execution = session.run()
            self.assertIsNotNone(execution.failure)
            self.assertIsNotNone(
                execution.bounded_broker_sequence_fact
            )
            self.assertIsNone(execution.broker_transport_fact)
            self.assertEqual(execution.broker_events, ())
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.build_prechannel_failure_leaf(
                    session=session,
                    case=case,
                    execution=execution,
                )
        finally:
            for setup_file in case.setup_files:
                os.close(setup_file.source_fd)


if __name__ == "__main__":
    unittest.main()
