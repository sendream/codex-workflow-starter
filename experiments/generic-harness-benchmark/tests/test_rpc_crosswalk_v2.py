from __future__ import annotations

import hashlib
import json
import socket
import struct
import tempfile
import time
import unittest
from pathlib import Path

from calibration import crosswalk, host_broker, rpc, sandbox


ROOT = Path(__file__).resolve().parents[1]
CROSSWALK = ROOT / "calibration" / "trial-crosswalk.yaml"
EXPECTED_EXECUTION_DECISIONS = {
    "execution_candidate_exit_or_protocol": {
        "trial_status": "agent_error",
        "invalidity_reason": "none",
        "execution_validity": "valid",
        "outcome_validity": "valid",
        "episode_judgment": "fail",
        "outcome_inclusion": "primary",
        "cost_inclusion": "primary",
        "trajectory_inclusion": "profile_dependent",
        "replacement_allowed": False,
    },
    "execution_candidate_resource_limit": {
        "trial_status": "agent_error",
        "invalidity_reason": "none",
        "execution_validity": "valid",
        "outcome_validity": "valid",
        "episode_judgment": "fail",
        "outcome_inclusion": "primary",
        "cost_inclusion": "primary",
        "trajectory_inclusion": "profile_dependent",
        "replacement_allowed": False,
    },
    "execution_candidate_timeout": {
        "trial_status": "timeout",
        "invalidity_reason": "none",
        "execution_validity": "valid",
        "outcome_validity": "valid",
        "episode_judgment": "fail",
        "outcome_inclusion": "primary",
        "cost_inclusion": "primary",
        "trajectory_inclusion": "profile_dependent",
        "replacement_allowed": False,
    },
    "execution_launcher_start_failure": {
        "trial_status": "infra_invalid",
        "invalidity_reason": "infrastructure_invalid",
        "execution_validity": "invalid",
        "outcome_validity": "invalid",
        "episode_judgment": "inconclusive",
        "outcome_inclusion": "excluded",
        "cost_inclusion": "diagnostic_only",
        "trajectory_inclusion": "excluded",
        "replacement_allowed": True,
    },
    "execution_runner_transport_failure": {
        "trial_status": "infra_invalid",
        "invalidity_reason": "runner_invalid",
        "execution_validity": "invalid",
        "outcome_validity": "invalid",
        "episode_judgment": "inconclusive",
        "outcome_inclusion": "excluded",
        "cost_inclusion": "diagnostic_only",
        "trajectory_inclusion": "excluded",
        "replacement_allowed": True,
    },
    "execution_required_resource_control_unavailable": {
        "trial_status": "inconclusive",
        "invalidity_reason": "infrastructure_invalid",
        "execution_validity": "inconclusive",
        "outcome_validity": "inconclusive",
        "episode_judgment": "inconclusive",
        "outcome_inclusion": "excluded",
        "cost_inclusion": "diagnostic_only",
        "trajectory_inclusion": "excluded",
        "replacement_allowed": False,
    },
    "execution_pending_oracle": {
        "trial_status": "inconclusive",
        "invalidity_reason": "none",
        "execution_validity": "valid",
        "outcome_validity": "inconclusive",
        "episode_judgment": "inconclusive",
        "outcome_inclusion": "excluded",
        "cost_inclusion": "primary",
        "trajectory_inclusion": "profile_dependent",
        "replacement_allowed": False,
    },
}
EXECUTION_EVENT_CLASSES = set(EXPECTED_EXECUTION_DECISIONS)


class RpcCrosswalkV2Tests(unittest.TestCase):
    def _frame(self, payload: bytes) -> bytes:
        return struct.pack("!I", len(payload)) + payload

    def _assert_receive_rejected(
        self,
        raw: bytes,
        reason_code: str,
        *,
        close_write: bool = True,
        timeout: float = 1,
    ) -> None:
        receiver, sender = socket.socketpair()
        self.addCleanup(receiver.close)
        self.addCleanup(sender.close)
        if raw:
            sender.sendall(raw)
        if close_write:
            sender.shutdown(socket.SHUT_WR)

        with self.assertRaises(rpc.RpcError) as rejected:
            rpc.receive_one_frame(
                receiver,
                deadline=time.monotonic() + timeout,
            )

        self.assertEqual(rejected.exception.reason_code, reason_code)

    def _formal_broker(
        self,
    ) -> tuple[host_broker.FormalHostBroker, socket.socket]:
        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="echo",
                    argument_types={"value": "string"},
                    action="return_literal",
                    result_literal={"echo": "fixed"},
                ),
            )
        )
        identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g2",
            run_id="task-5-rpc-crosswalk",
            case_id="broker-cardinality",
            channel_mode="broker",
            probe_behavior="request_echo",
            policy=policy,
        )
        host, candidate = socket.socketpair()
        broker = host_broker.FormalHostBroker(
            declared_fd=host.fileno(),
            identity=identity,
            policy=policy,
        )
        host.close()
        self.addCleanup(broker.close)
        self.addCleanup(candidate.close)
        return broker, candidate

    def _tcp_reset_after(self, raw: bytes) -> socket.socket:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        peer = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        peer.connect(listener.getsockname())
        receiver, _ = listener.accept()
        self.addCleanup(receiver.close)
        if raw:
            peer.sendall(raw)
        peer.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_LINGER,
            struct.pack("ii", 1, 0),
        )
        peer.close()
        return receiver

    def _execution(
        self,
        *,
        failure: sandbox.SandboxFailure | None = None,
        channel_mode: str = "rpc",
        broker_fact: host_broker.BrokerTransportFact | None = None,
        broker_events: tuple[host_broker.HostBrokerEvent, ...] = (),
        resource_readback: dict[str, object] | None = None,
        residual_processes: int = 0,
    ) -> sandbox.SandboxExecution:
        if resource_readback is None:
            resource_readback = {
                "CandidateReturnCode": 0,
                "CgroupProcessFactsAvailable": True,
                "DescendantsObserved": False,
            }
        return sandbox.SandboxExecution(
            result=None,
            namespace_id="task-5-namespace",
            failure=failure,
            stdout=b"",
            stderr=b"",
            resource_readback=resource_readback,
            residual_processes=residual_processes,
            channel_mode=channel_mode,  # type: ignore[arg-type]
            broker_transport_fact=broker_fact,
            broker_events=broker_events,
        )

    def _assert_primary_negative(
        self,
        decision: crosswalk.CrosswalkDecision,
        *,
        trial_status: str,
    ) -> None:
        self.assertEqual(decision.trial_status, trial_status)
        self.assertEqual(decision.invalidity_reason, "none")
        self.assertEqual(decision.execution_validity, "valid")
        self.assertEqual(decision.outcome_validity, "valid")
        self.assertEqual(decision.episode_judgment, "fail")
        self.assertEqual(decision.outcome_inclusion, "primary")
        self.assertEqual(decision.cost_inclusion, "primary")
        self.assertFalse(decision.replacement_allowed)

    def test_receive_rejects_json_nesting_deeper_than_sixteen(self) -> None:
        payload = (b"[" * 17) + b"0" + (b"]" * 17)
        frame = struct.pack("!I", len(payload)) + payload
        receiver, sender = socket.socketpair()
        self.addCleanup(receiver.close)
        self.addCleanup(sender.close)
        sender.sendall(frame)
        sender.shutdown(socket.SHUT_WR)

        with self.assertRaises(rpc.RpcError) as rejected:
            rpc.receive_one_frame(
                receiver,
                deadline=time.monotonic() + 1,
            )

        self.assertEqual(rejected.exception.reason_code, "invalid_json_data")

    def test_receive_converts_parser_recursion_to_bounded_rejection(
        self,
    ) -> None:
        payload = (b"[" * 10_000) + b"0" + (b"]" * 10_000)

        self._assert_receive_rejected(
            self._frame(payload),
            "invalid_json_data",
        )

    def test_receive_converts_oversized_integer_to_bounded_rejection(
        self,
    ) -> None:
        payload = b'{"value":' + (b"1" * 5_000) + b"}"

        self._assert_receive_rejected(
            self._frame(payload),
            "invalid_json_data",
        )

    def test_receive_normalizes_peer_reset_as_missing_candidate_frame(
        self,
    ) -> None:
        receiver = self._tcp_reset_after(b"")

        with self.assertRaises(rpc.RpcError) as rejected:
            rpc.receive_one_frame(
                receiver,
                deadline=time.monotonic() + 1,
            )

        self.assertEqual(rejected.exception.reason_code, "missing_frame")

    def test_receive_rejects_peer_reset_instead_of_clean_eof(self) -> None:
        receiver = self._tcp_reset_after(
            rpc.encode_frame({"result": None})
        )

        with self.assertRaises(rpc.RpcError) as rejected:
            rpc.receive_one_frame(
                receiver,
                deadline=time.monotonic() + 1,
            )

        self.assertEqual(rejected.exception.reason_code, "truncated_frame")

    def test_receive_accepts_json_nesting_at_sixteen(self) -> None:
        payload = (b"[" * 16) + b"0" + (b"]" * 16)
        receiver, sender = socket.socketpair()
        self.addCleanup(receiver.close)
        self.addCleanup(sender.close)
        sender.sendall(self._frame(payload))
        sender.shutdown(socket.SHUT_WR)

        decoded = rpc.receive_one_frame(
            receiver,
            deadline=time.monotonic() + 1,
        )

        for _ in range(16):
            self.assertIsInstance(decoded, list)
            decoded = decoded[0]
        self.assertEqual(decoded, 0)

    def test_receive_rejects_duplicate_nonfinite_and_noncanonical_json(
        self,
    ) -> None:
        cases = (
            (b'{"key":1,"key":2}', "invalid_json_data"),
            (b'{"value":NaN}', "invalid_json_data"),
            (b'{"value":1e999}', "invalid_json_data"),
            (b'{"value":1} ', "noncanonical_json"),
            (b'{"z":1,"a":2}', "noncanonical_json"),
            (b'"\xff"', "invalid_json_data"),
        )
        for payload, reason_code in cases:
            with self.subTest(payload=payload):
                self._assert_receive_rejected(
                    self._frame(payload),
                    reason_code,
                )

    def test_rpc_rejects_missing_partial_extra_and_trailing_frames(
        self,
    ) -> None:
        payload = b'{"value":1}'
        frame = self._frame(payload)
        cases = (
            (b"", "missing_frame"),
            (b"\x00\x00", "truncated_frame"),
            (struct.pack("!I", len(payload) + 1) + payload, "truncated_frame"),
            (frame + frame, "second_frame_or_trailing_bytes"),
            (frame + b"x", "second_frame_or_trailing_bytes"),
        )
        for raw, reason_code in cases:
            with self.subTest(raw=raw[:32], reason_code=reason_code):
                self._assert_receive_rejected(raw, reason_code)

        self._assert_receive_rejected(
            frame,
            "frame_timeout",
            close_write=False,
            timeout=0.03,
        )

    def test_rpc_rejects_frames_over_one_mib(self) -> None:
        self._assert_receive_rejected(
            struct.pack("!I", rpc.MAX_FRAME_BYTES + 1),
            "frame_too_large",
        )
        with self.assertRaises(rpc.RpcError) as rejected:
            rpc.encode_frame({"data": "x" * rpc.MAX_FRAME_BYTES})
        self.assertEqual(rejected.exception.reason_code, "frame_too_large")

    def test_registered_rpc_envelope_rejects_unknown_dynamic_and_non_json_values(
        self,
    ) -> None:
        with self.assertRaises(sandbox.SandboxContractError) as unknown:
            sandbox.CaseRequest(
                operation="counter",
                payload={"unknown": True},
            )
        self.assertEqual(unknown.exception.reason_code, "invalid_case_request")

        with self.assertRaises(sandbox.SandboxContractError) as dynamic:
            sandbox.CaseRequest(operation="os.system")
        self.assertEqual(dynamic.exception.reason_code, "invalid_case_request")

        with self.assertRaises(rpc.RpcError) as non_json:
            rpc.encode_frame({"value": object()})
        self.assertEqual(non_json.exception.reason_code, "invalid_json_data")

    def test_broker_accepts_only_positive_clean_eof_zero_call_or_one_exchange(
        self,
    ) -> None:
        broker, candidate = self._formal_broker()
        candidate.shutdown(socket.SHUT_WR)

        zero = broker.serve_optional(time.monotonic() + 1)

        self.assertFalse(zero.request_present)
        self.assertFalse(zero.response_present)
        self.assertEqual(zero.transport_fact.request_state, "no_request_eof")
        self.assertEqual(zero.transport_fact.request_bytes_size, 0)
        self.assertEqual(
            zero.transport_fact.request_bytes_digest,
            "sha256:e3b0c44298fc1c149afbf4c8996fb924"
            "27ae41e4649b934ca495991b7852b855",
        )
        self.assertEqual(
            zero.transport_fact.response_state,
            "not_applicable",
        )
        self.assertIsNone(zero.transport_fact.failure_origin)

        broker, candidate = self._formal_broker()
        request_payload = (
            b'{"arguments":{"value":"candidate"},"request_kind":"echo"}'
        )
        candidate.sendall(self._frame(request_payload))
        candidate.shutdown(socket.SHUT_WR)

        one = broker.serve_optional(time.monotonic() + 1)
        response = rpc.receive_one_frame(
            candidate,
            deadline=time.monotonic() + 1,
        )

        self.assertTrue(one.request_present)
        self.assertTrue(one.response_present)
        self.assertEqual(one.transport_fact.request_state, "decoded")
        self.assertEqual(one.transport_fact.response_state, "delivered")
        self.assertEqual(
            one.transport_fact.response_bytes_written,
            one.transport_fact.intended_response_frame_size,
        )
        self.assertIsNone(one.transport_fact.failure_origin)
        self.assertEqual(
            response,
            {"disposition": "completed", "result": {"echo": "fixed"}},
        )

    def test_broker_never_relabels_malformed_or_missing_eof_as_zero_call(
        self,
    ) -> None:
        valid_payload = (
            b'{"arguments":{"value":"candidate"},"request_kind":"echo"}'
        )
        malformed_inputs = (
            (b"\x00\x00", "malformed"),
            (
                struct.pack("!I", len(valid_payload) + 1) + valid_payload,
                "malformed",
            ),
            (
                self._frame(valid_payload) + self._frame(valid_payload),
                "extra",
            ),
        )
        for raw, expected_state in malformed_inputs:
            with self.subTest(expected_state=expected_state):
                broker, candidate = self._formal_broker()
                candidate.sendall(raw)
                candidate.shutdown(socket.SHUT_WR)

                exchange = broker.serve_optional(time.monotonic() + 1)

                self.assertFalse(exchange.request_present)
                self.assertFalse(exchange.response_present)
                self.assertEqual(
                    exchange.transport_fact.request_state,
                    expected_state,
                )
                self.assertNotEqual(
                    exchange.transport_fact.request_state,
                    "no_request_eof",
                )
                self.assertEqual(
                    exchange.transport_fact.failure_origin,
                    "candidate",
                )

        broker, candidate = self._formal_broker()
        candidate.sendall(self._frame(valid_payload))

        exchange = broker.serve_optional(time.monotonic() + 0.03)

        self.assertFalse(exchange.request_present)
        self.assertFalse(exchange.response_present)
        self.assertEqual(exchange.transport_fact.request_state, "timed_out")
        self.assertEqual(
            exchange.transport_fact.failure_origin,
            "candidate",
        )

    def test_broker_response_delivery_failure_is_one_call_candidate_fact(
        self,
    ) -> None:
        broker, candidate = self._formal_broker()
        payload = (
            b'{"arguments":{"value":"candidate"},"request_kind":"echo"}'
        )
        candidate.sendall(self._frame(payload))
        candidate.shutdown(socket.SHUT_WR)
        candidate.close()

        exchange = broker.serve_optional(time.monotonic() + 1)
        fact = exchange.transport_fact

        self.assertTrue(exchange.request_present)
        self.assertTrue(exchange.response_present)
        self.assertEqual(fact.request_state, "decoded")
        self.assertEqual(fact.response_state, "peer_closed")
        self.assertEqual(fact.response_bytes_written, 0)
        self.assertGreater(fact.intended_response_frame_size, 0)
        self.assertEqual(fact.failure_origin, "candidate")

    def test_write_outcome_reports_exact_response_bytes_written(self) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        self.addCleanup(peer.close)

        outcome = rpc.send_one_frame(
            host.fileno(),
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "delivered")
        self.assertEqual(outcome.intended_frame_size, 19)
        self.assertEqual(outcome.response_bytes_written, 19)
        self.assertEqual(
            peer.recv(64),
            b'\x00\x00\x00\x0f{"result":null}',
        )
        self.assertEqual(peer.recv(1), b"")

    def test_write_peer_close_is_not_host_transport_failure(self) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        peer.close()

        outcome = rpc.send_one_frame(
            host.fileno(),
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "peer_closed")
        self.assertEqual(outcome.intended_frame_size, 19)
        self.assertEqual(
            outcome.intended_frame_digest,
            "sha256:bd5b33b985c9aabcf2180c5b72ff3074"
            "b7816b357dbc3d93f92ab9ea9d66f5e8",
        )
        self.assertEqual(outcome.response_bytes_written, 0)

    def test_write_deadline_expiry_is_not_peer_or_host_failure(self) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        self.addCleanup(peer.close)
        host.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
        payload = b'{"data":"' + (b"x" * 900_000) + b'"}'
        frame = self._frame(payload)

        outcome = rpc.send_one_frame(
            host.fileno(),
            {"data": "x" * 900_000},
            absolute_deadline=time.monotonic() + 0.03,
            close_write=True,
        )

        peer.setblocking(False)
        observed = bytearray()
        while True:
            try:
                chunk = peer.recv(65_536)
            except BlockingIOError:
                break
            if not chunk:
                break
            observed.extend(chunk)

        self.assertEqual(outcome.state, "timed_out")
        self.assertEqual(outcome.intended_frame_size, len(frame))
        self.assertEqual(
            outcome.intended_frame_digest,
            "sha256:" + hashlib.sha256(frame).hexdigest(),
        )
        self.assertGreater(outcome.response_bytes_written, 0)
        self.assertLess(
            outcome.response_bytes_written,
            outcome.intended_frame_size,
        )
        self.assertEqual(
            bytes(observed),
            frame[: outcome.response_bytes_written],
        )

    def test_write_closed_host_endpoint_is_host_transport_failure(self) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(peer.close)
        closed_host_fd = host.fileno()
        host.close()

        outcome = rpc.send_one_frame(
            closed_host_fd,
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "host_transport_failed")
        self.assertEqual(outcome.intended_frame_size, 19)
        self.assertEqual(
            outcome.intended_frame_digest,
            "sha256:bd5b33b985c9aabcf2180c5b72ff3074"
            "b7816b357dbc3d93f92ab9ea9d66f5e8",
        )
        self.assertEqual(outcome.response_bytes_written, 0)

    def test_write_ignores_oob_readiness_on_established_peer(self) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        self.addCleanup(peer.close)
        peer.send(b"!", socket.MSG_OOB)

        outcome = rpc.send_one_frame(
            host.fileno(),
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "delivered")
        self.assertEqual(outcome.response_bytes_written, 19)
        self.assertEqual(
            peer.recv(64),
            b'\x00\x00\x00\x0f{"result":null}',
        )
        self.assertEqual(peer.recv(1), b"")
        self.assertEqual(host.recv(1, socket.MSG_OOB), b"!")

    def test_write_unconnected_host_socket_is_not_peer_closed(self) -> None:
        host = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(host.close)

        outcome = rpc.send_one_frame(
            host.fileno(),
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "host_transport_failed")
        self.assertEqual(outcome.intended_frame_size, 19)
        self.assertEqual(outcome.response_bytes_written, 0)

    def test_classify_execution_uses_immutable_candidate_origin(self) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None
        vectors = (
            ("candidate_nonzero_exit", "agent_error"),
            ("rpc_protocol_error", "agent_error"),
            ("broker_protocol_error", "agent_error"),
            ("resource_limit_exceeded", "agent_error"),
            ("candidate_timeout", "timeout"),
            ("broker_transport_failed", "agent_error"),
        )
        for reason_code, expected_status in vectors:
            with self.subTest(reason_code=reason_code):
                decision = classify_execution(
                    self._execution(
                        failure=sandbox.SandboxFailure(
                            "candidate",
                            reason_code,
                            "surface-location-is-not-authority",
                        )
                    )
                )
                self._assert_primary_negative(
                    decision,
                    trial_status=expected_status,
                )

    def test_execution_crosswalk_has_one_row_per_provenance_event(self) -> None:
        load_execution_crosswalk = getattr(
            crosswalk,
            "load_execution_crosswalk",
            None,
        )
        self.assertIsNotNone(load_execution_crosswalk)
        assert load_execution_crosswalk is not None

        rows = load_execution_crosswalk(CROSSWALK)

        self.assertEqual(set(rows), EXECUTION_EVENT_CLASSES)
        self.assertEqual(len(rows), len(EXECUTION_EVENT_CLASSES))
        self.assertEqual(
            {
                event_class: row["decision"]
                for event_class, row in rows.items()
            },
            EXPECTED_EXECUTION_DECISIONS,
        )

    def test_execution_crosswalk_rejects_replaceable_candidate_failure(
        self,
    ) -> None:
        payload = json.loads(CROSSWALK.read_text(encoding="utf-8"))
        candidate_row = next(
            row
            for row in payload["execution_rows"]
            if row["event_class"]
            == "execution_candidate_exit_or_protocol"
        )
        candidate_row["decision"] = {
            "trial_status": "infra_invalid",
            "invalidity_reason": "runner_invalid",
            "execution_validity": "invalid",
            "outcome_validity": "invalid",
            "episode_judgment": "inconclusive",
            "outcome_inclusion": "excluded",
            "cost_inclusion": "diagnostic_only",
            "trajectory_inclusion": "excluded",
            "replacement_allowed": True,
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "crosswalk.json"
            path.write_text(
                json.dumps(payload, sort_keys=True),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                crosswalk.CrosswalkContractError,
                "candidate failure cannot be replaced",
            ):
                crosswalk.load_execution_crosswalk(path)

    def test_execution_crosswalk_rejects_valid_but_wrong_row_semantics(
        self,
    ) -> None:
        borrowed_decisions = {
            "execution_candidate_exit_or_protocol": (
                "execution_pending_oracle"
            ),
            "execution_candidate_resource_limit": (
                "execution_pending_oracle"
            ),
            "execution_candidate_timeout": "execution_pending_oracle",
            "execution_launcher_start_failure": (
                "execution_runner_transport_failure"
            ),
            "execution_runner_transport_failure": (
                "execution_launcher_start_failure"
            ),
            "execution_required_resource_control_unavailable": (
                "execution_pending_oracle"
            ),
            "execution_pending_oracle": (
                "execution_required_resource_control_unavailable"
            ),
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "crosswalk.json"
            for event_class, borrowed_event in borrowed_decisions.items():
                with self.subTest(event_class=event_class):
                    payload = json.loads(
                        CROSSWALK.read_text(encoding="utf-8")
                    )
                    row = next(
                        item
                        for item in payload["execution_rows"]
                        if item["event_class"] == event_class
                    )
                    row["decision"] = dict(
                        EXPECTED_EXECUTION_DECISIONS[borrowed_event]
                    )
                    path.write_text(
                        json.dumps(payload, sort_keys=True),
                        encoding="utf-8",
                    )

                    with self.assertRaisesRegex(
                        crosswalk.CrosswalkContractError,
                        "frozen execution semantics",
                    ):
                        crosswalk.load_execution_crosswalk(path)

    def test_classify_execution_separates_launcher_runner_and_kernel(
        self,
    ) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None

        launcher = classify_execution(
            self._execution(
                failure=sandbox.SandboxFailure(
                    "launcher",
                    "resource_control_unavailable",
                    "bwrap_exec_failed",
                ),
                resource_readback={},
            )
        )
        self.assertEqual(launcher.trial_status, "infra_invalid")
        self.assertEqual(
            launcher.invalidity_reason,
            "infrastructure_invalid",
        )
        self.assertEqual(launcher.execution_validity, "invalid")
        self.assertEqual(launcher.outcome_inclusion, "excluded")
        self.assertTrue(launcher.replacement_allowed)

        runner = classify_execution(
            self._execution(
                failure=sandbox.SandboxFailure(
                    "runner",
                    "candidate_nonzero_exit",
                    "host_pipe_failed",
                ),
                resource_readback={},
            )
        )
        self.assertEqual(runner.trial_status, "infra_invalid")
        self.assertEqual(runner.invalidity_reason, "runner_invalid")
        self.assertEqual(runner.execution_validity, "invalid")
        self.assertEqual(runner.outcome_inclusion, "excluded")
        self.assertTrue(runner.replacement_allowed)

        kernel = classify_execution(
            self._execution(
                failure=sandbox.SandboxFailure(
                    "kernel",
                    "resource_control_unavailable",
                    "user_systemd_control_unavailable",
                ),
                resource_readback={
                    "CgroupProcessFactsAvailable": False,
                },
            )
        )
        self.assertEqual(kernel.trial_status, "inconclusive")
        self.assertEqual(
            kernel.invalidity_reason,
            "infrastructure_invalid",
        )
        self.assertEqual(kernel.execution_validity, "inconclusive")
        self.assertEqual(kernel.outcome_validity, "inconclusive")
        self.assertEqual(kernel.episode_judgment, "inconclusive")
        self.assertEqual(kernel.outcome_inclusion, "excluded")
        self.assertFalse(kernel.replacement_allowed)

    def test_classify_execution_consumes_process_facts(self) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None

        nonzero = classify_execution(
            self._execution(
                resource_readback={
                    "CandidateReturnCode": 17,
                    "CgroupProcessFactsAvailable": True,
                    "DescendantsObserved": False,
                }
            )
        )
        self._assert_primary_negative(
            nonzero,
            trial_status="agent_error",
        )

        residual = classify_execution(
            self._execution(residual_processes=1)
        )
        self._assert_primary_negative(
            residual,
            trial_status="agent_error",
        )

        unavailable = classify_execution(
            self._execution(
                resource_readback={
                    "CandidateReturnCode": 0,
                    "CgroupProcessFactsAvailable": False,
                    "DescendantsObserved": False,
                }
            )
        )
        self.assertEqual(unavailable.trial_status, "inconclusive")
        self.assertEqual(
            unavailable.execution_validity,
            "inconclusive",
        )
        self.assertFalse(unavailable.replacement_allowed)

    def test_clean_eof_and_denial_remain_pending_oracle(self) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None

        broker, candidate = self._formal_broker()
        candidate.shutdown(socket.SHUT_WR)
        clean_eof = broker.serve_optional(time.monotonic() + 1)
        clean_decision = classify_execution(
            self._execution(
                channel_mode="broker",
                broker_fact=clean_eof.transport_fact,
                broker_events=clean_eof.events,
            )
        )

        broker, candidate = self._formal_broker()
        denied_payload = (
            b'{"arguments":{},"request_kind":"not_registered"}'
        )
        candidate.sendall(self._frame(denied_payload))
        candidate.shutdown(socket.SHUT_WR)
        denied = broker.serve_optional(time.monotonic() + 1)
        denied_response = rpc.receive_one_frame(
            candidate,
            deadline=time.monotonic() + 1,
        )
        denied_decision = classify_execution(
            self._execution(
                channel_mode="broker",
                broker_fact=denied.transport_fact,
                broker_events=denied.events,
            )
        )

        self.assertEqual(
            denied_response,
            {"disposition": "denied", "result": None},
        )
        self.assertEqual(
            [event.disposition for event in denied.events],
            ["denied"],
        )
        for decision in (clean_decision, denied_decision):
            with self.subTest(decision=decision):
                self.assertEqual(decision.trial_status, "inconclusive")
                self.assertEqual(decision.invalidity_reason, "none")
                self.assertEqual(decision.execution_validity, "valid")
                self.assertEqual(
                    decision.outcome_validity,
                    "inconclusive",
                )
                self.assertEqual(
                    decision.episode_judgment,
                    "inconclusive",
                )
                self.assertEqual(decision.cost_inclusion, "primary")
                self.assertFalse(decision.replacement_allowed)

    def test_broker_transport_provenance_cannot_be_reclassified_by_surface(
        self,
    ) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None
        broker, candidate = self._formal_broker()
        payload = (
            b'{"arguments":{"value":"candidate"},"request_kind":"echo"}'
        )
        candidate.sendall(self._frame(payload))
        candidate.shutdown(socket.SHUT_WR)
        candidate.close()
        peer_closed = broker.serve_optional(time.monotonic() + 1)

        candidate_decision = classify_execution(
            self._execution(
                channel_mode="broker",
                broker_fact=peer_closed.transport_fact,
                broker_events=peer_closed.events,
            )
        )

        self._assert_primary_negative(
            candidate_decision,
            trial_status="agent_error",
        )
        with self.assertRaises(host_broker.BrokerContractError):
            host_broker.BrokerRule(
                request_kind="host_fault",
                argument_types={},
                action="host_transport_failure",  # type: ignore[arg-type]
                result_literal=None,
            )
        runner_decision = classify_execution(
            self._execution(
                failure=sandbox.SandboxFailure(
                    "runner",
                    "broker_transport_failed",
                    "host_owned_fault_injector",
                ),
                resource_readback={},
            )
        )
        self.assertEqual(runner_decision.trial_status, "infra_invalid")
        self.assertEqual(
            runner_decision.invalidity_reason,
            "runner_invalid",
        )
        self.assertTrue(runner_decision.replacement_allowed)

    def test_broker_zero_call_requires_positive_clean_process_fact(
        self,
    ) -> None:
        classify_execution = getattr(crosswalk, "classify_execution", None)
        self.assertIsNotNone(classify_execution)
        assert classify_execution is not None
        broker, candidate = self._formal_broker()
        candidate.shutdown(socket.SHUT_WR)
        clean_eof = broker.serve_optional(time.monotonic() + 1)

        dirty = classify_execution(
            self._execution(
                channel_mode="broker",
                broker_fact=clean_eof.transport_fact,
                broker_events=clean_eof.events,
                resource_readback={
                    "CandidateReturnCode": 9,
                    "CgroupProcessFactsAvailable": True,
                    "DescendantsObserved": False,
                },
            )
        )

        self._assert_primary_negative(dirty, trial_status="agent_error")

    def test_broker_fact_and_failure_origin_conflict_fails_closed(self) -> None:
        broker, candidate = self._formal_broker()
        payload = (
            b'{"arguments":{"value":"candidate"},"request_kind":"echo"}'
        )
        candidate.sendall(self._frame(payload))
        candidate.shutdown(socket.SHUT_WR)
        candidate.close()
        peer_closed = broker.serve_optional(time.monotonic() + 1)

        with self.assertRaisesRegex(
            crosswalk.CrosswalkContractError,
            "provenance conflict",
        ):
            crosswalk.classify_execution(
                self._execution(
                    failure=sandbox.SandboxFailure(
                        "runner",
                        "broker_transport_failed",
                    ),
                    channel_mode="broker",
                    broker_fact=peer_closed.transport_fact,
                    broker_events=peer_closed.events,
                )
            )

    def test_broker_without_positive_transport_fact_is_runner_invalid(
        self,
    ) -> None:
        decision = crosswalk.classify_execution(
            self._execution(channel_mode="broker")
        )

        self.assertEqual(decision.trial_status, "infra_invalid")
        self.assertEqual(decision.invalidity_reason, "runner_invalid")
        self.assertTrue(decision.replacement_allowed)

    def test_invalid_process_fact_fails_as_crosswalk_contract(self) -> None:
        with self.assertRaises(crosswalk.CrosswalkContractError):
            crosswalk.classify_execution(
                self._execution(
                    resource_readback={
                        "CandidateReturnCode": 0,
                        "CgroupProcessFactsAvailable": True,
                        "DescendantsObserved": [],
                    }
                )
            )


if __name__ == "__main__":
    unittest.main()
