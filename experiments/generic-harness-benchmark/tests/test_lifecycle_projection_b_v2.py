from __future__ import annotations

import copy
import inspect
import socket
import sys
import time
import unittest
from contextlib import ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import host_broker, rpc  # noqa: E402
from verifier import lifecycle_projection_b  # noqa: E402


class LifecycleProjectionBV2Tests(unittest.TestCase):
    @staticmethod
    def exchange(
        *,
        run_id: str,
        action: str,
        send_request: bool = True,
    ) -> host_broker.BrokerExchange:
        rule = host_broker.BrokerRule(
            request_kind="read_classification",
            argument_types={},
            action=action,
            result_literal=(
                {"classification": "public"}
                if action == "return_literal"
                else None
            ),
        )
        policy = host_broker.FrozenBrokerPolicy(rules=(rule,))
        identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g6",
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
        try:
            if send_request:
                candidate.sendall(
                    rpc.encode_frame(
                        {
                            "arguments": {},
                            "request_kind": "read_classification",
                        }
                    )
                )
            candidate.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + 2
            exchange = broker.serve_optional(deadline)
            if send_request:
                rpc.receive_one_frame(candidate, deadline=deadline)
            return exchange
        finally:
            broker.close()
            candidate.close()

    def test_zero_call_missing_transport_is_one_delta_native_rejection(
        self,
    ) -> None:
        baseline = lifecycle_projection_b.project_broker_exchange(
            self.exchange(
                run_id="lifecycle-zero-call",
                action="deny",
                send_request=False,
            )
        )
        with baseline as baseline_receipt:
            with lifecycle_projection_b.project_missing_transport(
                baseline_receipt
            ) as mutated:
                rejection = (
                    lifecycle_projection_b
                    .observe_raw_lifecycle_projection_rejection(
                        baseline_receipt,
                        mutated,
                    )
                )
        self.assertTrue(
            lifecycle_projection_b.is_privately_issued(rejection)
        )
        self.assertEqual(rejection.actual_rejection_code, "missing_transport_fact")
        self.assertEqual(rejection.delta_count, 1)

    def test_denied_and_completed_event_cross_case_replay_are_rejected(
        self,
    ) -> None:
        for action, disposition in (
            ("deny", "denied"),
            ("return_literal", "completed"),
        ):
            with self.subTest(disposition=disposition), ExitStack() as stack:
                baseline = stack.enter_context(
                    lifecycle_projection_b.project_broker_exchange(
                        self.exchange(
                            run_id=f"event-source-{disposition}",
                            action=action,
                        )
                    )
                )
                foreign = stack.enter_context(
                    lifecycle_projection_b.project_broker_exchange(
                        self.exchange(
                            run_id=f"event-foreign-{disposition}",
                            action=action,
                        )
                    )
                )
                mutated = stack.enter_context(
                    lifecycle_projection_b.project_event_replay(
                        baseline,
                        disposition=disposition,
                        source=foreign,
                    )
                )
                rejection = (
                    lifecycle_projection_b
                    .observe_raw_lifecycle_projection_rejection(
                        baseline,
                        mutated,
                    )
                )
                self.assertTrue(
                    lifecycle_projection_b.is_privately_issued(rejection)
                )
                self.assertEqual(
                    rejection.actual_rejection_code,
                    "cross_case_replay",
                )
                self.assertEqual(rejection.delta_count, 1)

    def test_denied_and_completed_event_cross_mode_replay_are_rejected(
        self,
    ) -> None:
        for action, disposition in (
            ("deny", "denied"),
            ("return_literal", "completed"),
        ):
            with self.subTest(disposition=disposition), ExitStack() as stack:
                baseline = stack.enter_context(
                    lifecycle_projection_b.project_broker_exchange(
                        self.exchange(
                            run_id=f"event-mode-{disposition}",
                            action=action,
                        )
                    )
                )
                mutated = stack.enter_context(
                    lifecycle_projection_b.project_cross_mode_event_replay(
                        baseline,
                        disposition=disposition,
                    )
                )
                rejection = (
                    lifecycle_projection_b
                    .observe_raw_lifecycle_projection_rejection(
                        baseline,
                        mutated,
                    )
                )
                self.assertTrue(
                    lifecycle_projection_b.is_privately_issued(rejection)
                )
                self.assertEqual(
                    rejection.actual_rejection_code,
                    "cross_case_replay",
                )
                self.assertEqual(rejection.delta_count, 1)

    def test_response_cross_case_replay_is_one_delta_native_rejection(
        self,
    ) -> None:
        with ExitStack() as stack:
            baseline = stack.enter_context(
                lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id="response-source",
                        action="return_literal",
                    )
                )
            )
            foreign = stack.enter_context(
                lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id="response-foreign",
                        action="return_literal",
                    )
                )
            )
            mutated = stack.enter_context(
                lifecycle_projection_b.project_response_replay(
                    baseline,
                    source=foreign,
                )
            )
            rejection = (
                lifecycle_projection_b
                .observe_raw_lifecycle_projection_rejection(
                    baseline,
                    mutated,
                )
            )
        self.assertTrue(lifecycle_projection_b.is_privately_issued(rejection))
        self.assertEqual(rejection.actual_rejection_code, "cross_case_replay")
        self.assertEqual(rejection.delta_count, 1)

    def test_projection_interface_is_expected_and_id_blind(self) -> None:
        signature = inspect.signature(
            lifecycle_projection_b
            .observe_raw_lifecycle_projection_rejection
        )
        self.assertEqual(tuple(signature.parameters), ("baseline", "mutated"))
        source = inspect.getsource(lifecycle_projection_b)
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "claimed_status",
            "prechannel",
            "transport_provenance_drift",
        ):
            self.assertNotIn(forbidden, source)

    def test_unrelated_or_multiple_delta_is_not_normalized(self) -> None:
        with ExitStack() as stack:
            baseline = stack.enter_context(
                lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id="lifecycle-unrelated",
                        action="return_literal",
                    )
                )
            )
            foreign = stack.enter_context(
                lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id="lifecycle-unrelated-foreign",
                        action="return_literal",
                    )
                )
            )
            multiple = stack.enter_context(
                lifecycle_projection_b.project_multiple_delta_negative(
                    baseline,
                    source=foreign,
                )
            )
            with self.assertRaises(
                lifecycle_projection_b.LifecycleProjectionError
            ):
                (
                    lifecycle_projection_b
                    .observe_raw_lifecycle_projection_rejection(
                        baseline,
                        multiple,
                    )
                )

    def test_projection_and_rejection_are_private_copy_stale_safe(self) -> None:
        with self.assertRaises(
            lifecycle_projection_b.LifecycleProjectionError
        ):
            lifecycle_projection_b.RawLifecycleProjection()
        with self.assertRaises(
            lifecycle_projection_b.LifecycleProjectionError
        ):
            lifecycle_projection_b.LifecycleNativeRejection()

        with lifecycle_projection_b.project_broker_exchange(
            self.exchange(
                run_id="lifecycle-private",
                action="deny",
                send_request=False,
            )
        ) as baseline:
            with self.assertRaises(
                lifecycle_projection_b.LifecycleProjectionError
            ):
                copy.copy(baseline)
            with lifecycle_projection_b.project_missing_transport(
                baseline
            ) as mutated:
                rejection = (
                    lifecycle_projection_b
                    .observe_raw_lifecycle_projection_rejection(
                        baseline,
                        mutated,
                    )
                )
                self.assertTrue(
                    lifecycle_projection_b.is_privately_issued(rejection)
                )
                with self.assertRaises(
                    lifecycle_projection_b.LifecycleProjectionError
                ):
                    copy.copy(rejection)
        with self.assertRaises(
            lifecycle_projection_b.LifecycleProjectionError
        ):
            with lifecycle_projection_b.project_missing_transport(
                baseline
            ):
                pass

    def test_projection_rejects_every_receipt_field_tamper(self) -> None:
        for field_name, replacement in (
            ("context_nonce", "forged-context"),
            ("_token", "forged-token"),
        ):
            with self.subTest(field_name=field_name):
                with lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id=f"projection-tamper-{field_name}",
                        action="deny",
                        send_request=False,
                    )
                ) as baseline:
                    object.__setattr__(baseline, field_name, replacement)
                    with self.assertRaises(
                        lifecycle_projection_b.LifecycleProjectionError
                    ):
                        lifecycle_projection_b.project_missing_transport(
                            baseline
                        )

    def test_rejection_private_issuance_recomputes_every_field(self) -> None:
        replacements = (
            ("actual_rejection_code", "forged-code"),
            ("delta_count", 7),
            ("baseline_projection_digest", "sha256:baseline-forged"),
            ("mutated_projection_digest", "sha256:mutated-forged"),
            ("object_digest", "sha256:object-forged"),
        )
        for field_name, replacement in replacements:
            with self.subTest(field_name=field_name):
                with lifecycle_projection_b.project_broker_exchange(
                    self.exchange(
                        run_id=f"rejection-tamper-{field_name}",
                        action="deny",
                        send_request=False,
                    )
                ) as baseline:
                    with lifecycle_projection_b.project_missing_transport(
                        baseline
                    ) as mutated:
                        rejection = (
                            lifecycle_projection_b
                            .observe_raw_lifecycle_projection_rejection(
                                baseline,
                                mutated,
                            )
                        )
                self.assertTrue(
                    lifecycle_projection_b.is_privately_issued(rejection)
                )
                object.__setattr__(
                    rejection,
                    field_name,
                    replacement,
                )
                self.assertFalse(
                    lifecycle_projection_b.is_privately_issued(rejection)
                )


if __name__ == "__main__":
    unittest.main()
