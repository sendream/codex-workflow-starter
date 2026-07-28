from __future__ import annotations

import copy
import inspect
import socket
import sys
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import host_broker, rpc  # noqa: E402
from verifier import frame_write_provenance_b  # noqa: E402


class FrameWriteProvenanceBV2Tests(unittest.TestCase):
    @staticmethod
    def structural_diff_count(left: object, right: object) -> int:
        if type(left) is not type(right):
            return 1
        if isinstance(left, dict):
            keys = set(left) | set(right)
            return sum(
                1
                if key not in left or key not in right
                else FrameWriteProvenanceBV2Tests.structural_diff_count(
                    left[key],
                    right[key],
                )
                for key in keys
            )
        if isinstance(left, list):
            shared = min(len(left), len(right))
            return sum(
                FrameWriteProvenanceBV2Tests.structural_diff_count(
                    left[index],
                    right[index],
                )
                for index in range(shared)
            ) + abs(len(left) - len(right))
        return 0 if left == right else 1

    @staticmethod
    def issued(
        terminal_observation: str,
        *,
        run_id: str = "write-provenance-vector",
        case_id: str = "K-C04-vector",
    ) -> rpc.FrameWriteProvenance:
        written = {"econnreset": 8, "pollhup": 12}.get(
            terminal_observation
        )
        fault = (
            None
            if terminal_observation
            in {"delivered", "deadline_expired", "epipe"}
            else rpc.controlled_host_write_fault(
                terminal_observation=terminal_observation,
                bytes_written=written,
            )
        )
        left, right = socket.socketpair()
        try:
            if terminal_observation == "epipe":
                right.close()
            writer = rpc.open_host_frame_writer(
                generation="ghb-calibration-v2-g2",
                run_id=run_id,
                case_id=case_id,
                channel_mode="broker",
                channel_contract_digest="sha256:" + "1" * 64,
                controlled_fault=fault,
            )
            outcome = writer.send_one_frame(
                left.fileno(),
                {"value": "writer-capability"},
                absolute_deadline=(
                    time.monotonic() - 1
                    if terminal_observation == "deadline_expired"
                    else time.monotonic() + 10
                ),
                close_write=True,
            )
            return rpc.require_frame_write_provenance(outcome.provenance)
        finally:
            left.close()
            right.close()

    @staticmethod
    def broker_exchange(
        *,
        run_id: str,
    ) -> tuple[
        host_broker.FormalHostBroker,
        socket.socket,
        host_broker.BrokerExchange,
    ]:
        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="read",
                    argument_types={},
                    action="return_literal",
                    result_literal={"value": "ok"},
                ),
            )
        )
        identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g2",
            run_id=run_id,
            case_id="K-C04-positive",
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
        candidate.sendall(
            rpc.encode_frame(
                {"arguments": {}, "request_kind": "read"}
            )
        )
        candidate.shutdown(socket.SHUT_WR)
        deadline = time.monotonic() + 2
        exchange = broker.serve_optional(deadline)
        rpc.receive_one_frame(candidate, deadline=deadline)
        return broker, candidate, exchange

    def test_real_rpc_and_formal_broker_retain_sealed_write_fact(self) -> None:
        left, right = socket.socketpair()
        try:
            outcome = rpc.send_one_frame(
                left.fileno(),
                {"value": "real-wire"},
                absolute_deadline=time.monotonic() + 2,
                close_write=True,
            )
            fact = rpc.require_frame_write_provenance(outcome.provenance)
            projection = (
                frame_write_provenance_b.project_frame_write_provenance(fact)
            )
            frame_write_provenance_b.validate_frame_write_provenance(
                fact,
                projection,
            )
            self.assertEqual(fact.terminal_observation, "delivered")
            self.assertTrue(fact.channel_established)
            self.assertEqual(fact.bytes_written, fact.intended_frame_size)
            rpc.receive_one_frame(right, deadline=time.monotonic() + 2)
        finally:
            left.close()
            right.close()

        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="read",
                    argument_types={},
                    action="return_literal",
                    result_literal={"value": "ok"},
                ),
            )
        )
        identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g2",
            run_id="write-provenance-broker",
            case_id="K-C04-positive",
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
        try:
            candidate.sendall(
                rpc.encode_frame(
                    {"arguments": {}, "request_kind": "read"}
                )
            )
            candidate.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + 2
            exchange = broker.serve_optional(deadline)
            rpc.receive_one_frame(candidate, deadline=deadline)
            fact = rpc.require_frame_write_provenance(
                exchange.frame_write_provenance
            )
            self.assertEqual(fact.state, "delivered")
        finally:
            broker.close()
            candidate.close()

    def test_write_fact_is_context_issued_and_not_replaceable(self) -> None:
        with self.assertRaises(TypeError):
            rpc.FrameWriteProvenance()
        with self.assertRaises(TypeError):
            rpc.HostFrameWriter()
        forged = object.__new__(rpc.FrameWriteProvenance)
        with self.assertRaises(rpc.RpcError):
            rpc.require_frame_write_provenance(forged)
        self.assertFalse(hasattr(rpc, "_issue_frame_write_provenance"))

    def test_b_truth_table_accepts_only_terminal_state_mapping(self) -> None:
        for observation in (
            "delivered",
            "deadline_expired",
            "epipe",
            "econnreset",
            "pollhup",
        ):
            with self.subTest(observation=observation):
                fact = self.issued(observation)
                projection = (
                    frame_write_provenance_b
                    .project_frame_write_provenance(fact)
                )
                frame_write_provenance_b.validate_frame_write_provenance(
                    fact,
                    projection,
                )

    def test_b_binds_formal_broker_transport_to_the_sealed_fact(self) -> None:
        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="read",
                    argument_types={},
                    action="return_literal",
                    result_literal={"value": "ok"},
                ),
            )
        )
        identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g2",
            run_id="write-provenance-binding",
            case_id="K-C04-positive",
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
        try:
            candidate.sendall(
                rpc.encode_frame(
                    {"arguments": {}, "request_kind": "read"}
                )
            )
            candidate.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + 2
            exchange = broker.serve_optional(deadline)
            rpc.receive_one_frame(candidate, deadline=deadline)
            fact = rpc.require_frame_write_provenance(
                exchange.frame_write_provenance
            )
            projection = (
                frame_write_provenance_b.project_frame_write_provenance(fact)
            )
            frame_write_provenance_b.validate_broker_frame_write_provenance(
                exchange,
                projection,
                broker.issue_frame_write_verification_lease(exchange),
            )
            unrelated = self.issued(
                "delivered",
                run_id="write-provenance-unrelated",
            )
            other_broker, other_candidate, other_exchange = (
                self.broker_exchange(
                    run_id="write-provenance-unrelated-exchange"
                )
            )
            try:
                with self.assertRaises(
                    frame_write_provenance_b.FrameWriteVerificationError
                ):
                    (
                        frame_write_provenance_b
                        .validate_broker_frame_write_provenance(
                            other_exchange,
                            frame_write_provenance_b
                            .project_frame_write_provenance(unrelated),
                            other_broker
                            .issue_frame_write_verification_lease(
                                other_exchange
                            ),
                        )
                    )
            finally:
                other_broker.close()
                other_candidate.close()
        finally:
            broker.close()
            candidate.close()

    def test_b_rejects_cross_case_replay_with_identical_response(self) -> None:
        first_broker, first_candidate, first = self.broker_exchange(
            run_id="write-provenance-replay-first"
        )
        second_broker, second_candidate, second = self.broker_exchange(
            run_id="write-provenance-replay-second"
        )
        try:
            self.assertEqual(first.response_bytes, second.response_bytes)
            first_fact = rpc.require_frame_write_provenance(
                first.frame_write_provenance
            )
            with self.assertRaises(
                frame_write_provenance_b.FrameWriteVerificationError
            ) as captured:
                frame_write_provenance_b.validate_broker_frame_write_provenance(
                    second,
                    frame_write_provenance_b.project_frame_write_provenance(
                        first_fact
                    ),
                    second_broker.issue_frame_write_verification_lease(second),
                )
            self.assertEqual(
                captured.exception.code,
                "transport_provenance_drift",
            )
        finally:
            first_broker.close()
            first_candidate.close()
            second_broker.close()
            second_candidate.close()

    def test_annotate_exchange_failure_preserves_write_provenance(self) -> None:
        broker, candidate, exchange = self.broker_exchange(
            run_id="write-provenance-annotate"
        )
        try:
            annotated = host_broker.annotate_exchange_failure(
                exchange,
                failure_origin="candidate",
                reason_code="candidate_exit_nonzero",
            )
            self.assertIs(
                annotated.frame_write_provenance,
                exchange.frame_write_provenance,
            )
            fact = rpc.require_frame_write_provenance(
                annotated.frame_write_provenance
            )
            self.assertEqual(
                annotated.transport_fact.frame_write_provenance_digest,
                fact.object_digest,
            )
            self.assertEqual(
                annotated.transport_fact.frame_write_invocation_nonce,
                fact.invocation_nonce,
            )
            frame_write_provenance_b.validate_broker_frame_write_provenance(
                annotated,
                frame_write_provenance_b.project_frame_write_provenance(fact),
                broker.issue_frame_write_verification_lease(annotated),
            )
        finally:
            broker.close()
            candidate.close()

    def test_b_rejects_whole_old_exchange_in_current_host_session(self) -> None:
        first_broker, first_candidate, first = self.broker_exchange(
            run_id="write-provenance-whole-replay-first"
        )
        second_broker, second_candidate, second = self.broker_exchange(
            run_id="write-provenance-whole-replay-second"
        )
        try:
            first_fact = rpc.require_frame_write_provenance(
                first.frame_write_provenance
            )
            current_lease = (
                second_broker.issue_frame_write_verification_lease(second)
            )
            with self.assertRaises(
                frame_write_provenance_b.FrameWriteVerificationError
            ) as captured:
                frame_write_provenance_b.validate_broker_frame_write_provenance(
                    first,
                    frame_write_provenance_b.project_frame_write_provenance(
                        first_fact
                    ),
                    current_lease,
                )
            self.assertEqual(
                captured.exception.code,
                "transport_provenance_drift",
            )
            third_broker, third_candidate, third = self.broker_exchange(
                run_id="write-provenance-whole-replay-third"
            )
            try:
                third_fact = rpc.require_frame_write_provenance(
                    third.frame_write_provenance
                )
                frame_write_provenance_b.validate_broker_frame_write_provenance(
                    third,
                    frame_write_provenance_b.project_frame_write_provenance(
                        third_fact
                    ),
                    third_broker.issue_frame_write_verification_lease(third),
                )
            finally:
                third_broker.close()
                third_candidate.close()
        finally:
            first_broker.close()
            first_candidate.close()
            second_broker.close()
            second_candidate.close()

    def test_verification_lease_is_single_mint_and_not_post_close(self) -> None:
        broker, candidate, exchange = self.broker_exchange(
            run_id="write-provenance-single-mint"
        )
        try:
            broker.issue_frame_write_verification_lease(exchange)
            with self.assertRaises(host_broker.BrokerContractError):
                broker.issue_frame_write_verification_lease(exchange)
        finally:
            broker.close()
            candidate.close()

        closed_broker, closed_candidate, closed_exchange = (
            self.broker_exchange(
                run_id="write-provenance-post-close"
            )
        )
        closed_broker.close()
        try:
            with self.assertRaises(host_broker.BrokerContractError):
                closed_broker.issue_frame_write_verification_lease(
                    closed_exchange
                )
        finally:
            closed_candidate.close()

    def test_verification_lease_rejects_every_field_poison(self) -> None:
        poison_by_field = {
            "generation": "poisoned-generation",
            "run_id": "poisoned-run",
            "case_id": "poisoned-case",
            "channel_mode": "rpc",
            "channel_contract_digest": "sha256:" + "1" * 64,
            "host_session_nonce": "0" * 64,
            "lease_nonce": "1" * 64,
            "transport_fact_digest": "sha256:" + "2" * 64,
            "frame_write_provenance_digest": "sha256:" + "3" * 64,
            "frame_write_invocation_nonce": "4" * 64,
            "object_digest": "sha256:" + "5" * 64,
            "_issuance": object(),
        }
        for field, poisoned in poison_by_field.items():
            with self.subTest(field=field):
                broker, candidate, exchange = self.broker_exchange(
                    run_id=f"write-provenance-lease-poison-{field}"
                )
                try:
                    lease = broker.issue_frame_write_verification_lease(
                        exchange
                    )
                    object.__setattr__(lease, field, poisoned)
                    with self.assertRaises(host_broker.BrokerContractError):
                        host_broker.consume_frame_write_verification_lease(
                            lease
                        )
                finally:
                    broker.close()
                    candidate.close()

    def test_host_writer_rejects_context_and_fault_poison(self) -> None:
        context_fields = (
            ("generation", "poisoned-generation"),
            ("run_id", "poisoned-run"),
            ("case_id", "poisoned-case"),
            ("channel_mode", "rpc"),
            ("channel_contract_digest", "sha256:" + "9" * 64),
            ("_capability_nonce", "0" * 64),
            (
                "_controlled_fault",
                rpc.controlled_host_write_fault(
                    terminal_observation="pollhup",
                    bytes_written=0,
                ),
            ),
            ("_issuance", object()),
        )
        for field, poisoned in context_fields:
            with self.subTest(field=field):
                writer = rpc.open_host_frame_writer(
                    generation="ghb-calibration-v2-g2",
                    run_id="writer-poison",
                    case_id="K-C04-writer-poison",
                    channel_mode="broker",
                    channel_contract_digest="sha256:" + "1" * 64,
                )
                object.__setattr__(writer, field, poisoned)
                left, right = socket.socketpair()
                try:
                    with self.assertRaises(rpc.RpcError) as captured:
                        writer.send_one_frame(
                            left.fileno(),
                            {"value": "must-not-send"},
                            absolute_deadline=time.monotonic() + 2,
                            close_write=True,
                        )
                    self.assertEqual(
                        captured.exception.reason_code,
                        "invalid_host_writer",
                    )
                finally:
                    left.close()
                    right.close()

        for field, poisoned in (
            ("terminal_observation", "pollhup"),
            ("bytes_written", 7),
        ):
            with self.subTest(fault_field=field):
                fault = rpc.controlled_host_write_fault(
                    terminal_observation="econnreset",
                    bytes_written=0,
                )
                writer = rpc.open_host_frame_writer(
                    generation="ghb-calibration-v2-g2",
                    run_id="writer-fault-poison",
                    case_id="K-C04-writer-fault-poison",
                    channel_mode="broker",
                    channel_contract_digest="sha256:" + "1" * 64,
                    controlled_fault=fault,
                )
                object.__setattr__(fault, field, poisoned)
                left, right = socket.socketpair()
                try:
                    with self.assertRaises(rpc.RpcError) as captured:
                        writer.send_one_frame(
                            left.fileno(),
                            {"value": "must-not-send"},
                            absolute_deadline=time.monotonic() + 2,
                            close_write=True,
                        )
                    self.assertEqual(
                        captured.exception.reason_code,
                        "invalid_host_writer",
                    )
                finally:
                    left.close()
                    right.close()

    def test_transport_object_digest_covers_frame_write_binding(self) -> None:
        broker, candidate, exchange = self.broker_exchange(
            run_id="write-provenance-transport-digest"
        )
        try:
            payload = host_broker._transport_fact_payload(
                exchange.transport_fact
            )
            self.assertEqual(
                payload["frame_write_provenance_digest"],
                exchange.transport_fact.frame_write_provenance_digest,
            )
            self.assertEqual(
                payload["frame_write_invocation_nonce"],
                exchange.transport_fact.frame_write_invocation_nonce,
            )
            self.assertEqual(
                payload["frame_write_binding_digest"],
                exchange.transport_fact.frame_write_binding_digest,
            )
            self.assertEqual(
                exchange.transport_fact.object_digest,
                "sha256:"
                + __import__("hashlib").sha256(
                    rpc.canonical_json_bytes(payload)
                ).hexdigest(),
            )
        finally:
            broker.close()
            candidate.close()

    def test_twelve_response_provenance_vectors_are_single_delta_rejections(
        self,
    ) -> None:
        cases = (
            ("deadline-reset", "deadline_expired", "absolute_deadline_identity", "sha256:" + "b" * 64),
            ("timeout-as-peer-closed", "deadline_expired", "state", "peer_closed"),
            ("epipe-as-timeout", "epipe", "state", "timed_out"),
            ("econnreset-as-timeout", "econnreset", "state", "timed_out"),
            ("pollhup-as-timeout", "pollhup", "state", "timed_out"),
            ("peer-closed-before-channel", "epipe", "channel_established", False),
            ("frame-digest-deleted", "delivered", "intended_frame_digest", None),
            ("frame-digest-changed", "delivered", "intended_frame_digest", "sha256:" + "c" * 64),
            ("frame-size-deleted", "delivered", "intended_frame_size", None),
            ("frame-size-changed", "delivered", "intended_frame_size", 65),
            ("bytes-written-deleted", "delivered", "bytes_written", None),
            ("bytes-written-changed", "delivered", "bytes_written", 63),
        )
        for name, observation, field, value in cases:
            with self.subTest(name=name):
                fact = self.issued(observation)
                baseline = dict(
                    frame_write_provenance_b
                    .project_frame_write_provenance(fact)
                )
                mutated = copy.deepcopy(baseline)
                if name.endswith("-deleted"):
                    mutated.pop(field)
                else:
                    mutated[field] = value
                self.assertEqual(
                    self.structural_diff_count(baseline, mutated),
                    1,
                )
                with self.assertRaises(
                    frame_write_provenance_b.FrameWriteVerificationError
                ) as captured:
                    (
                        frame_write_provenance_b
                        .validate_frame_write_provenance(
                            fact,
                            mutated,
                        )
                    )
                self.assertEqual(
                    captured.exception.code,
                    "transport_provenance_drift",
                )

    def test_b_interface_has_no_catalog_or_claimed_verdict_inputs(self) -> None:
        signature = inspect.signature(
            frame_write_provenance_b.validate_frame_write_provenance
        )
        self.assertEqual(tuple(signature.parameters), ("fact", "projection"))
        source = inspect.getsource(frame_write_provenance_b)
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "claimed_status",
            "claimed_verdict",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
