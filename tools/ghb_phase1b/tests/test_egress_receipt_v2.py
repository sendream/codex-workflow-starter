from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.egress_guard import HostEgressGuard, egress_guard_record
from tools.ghb_phase1b.egress_receipt import (
    EGRESS_RECEIPT_RECORD_TYPE,
    EgressAttemptBinding,
    EgressReceiptError,
    EgressReceiptValidation,
    derive_egress_receipt_status,
    validate_egress_receipt_v2,
)


def _digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _self_digest(value: dict[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _route() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "1" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": (
            "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
        ),
        "provider_home_digest": "sha256:" + "2" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": (
            "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a"
        ),
    }


def _binding() -> EgressAttemptBinding:
    return EgressAttemptBinding(
        experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        authorization_id="user-approval-1",
        authorization_scope_digest=_digest("scope"),
        single_use_nonce_digest=_digest("nonce-super-secret"),
        boundary_digest=_digest("boundary"),
        auth_route_contract_digest=str(_route()["self_digest"]),
    )


def _limits() -> dict[str, int]:
    return {
        "max_connections": 8,
        "max_concurrent_connections": 4,
        "max_bytes_per_connection": 16 * 1024 * 1024,
        "max_total_bytes": 64 * 1024 * 1024,
        "max_connection_seconds": 900,
        "shutdown_grace_seconds": 1,
    }


def _zero_counters() -> dict[str, int]:
    return {
        "connections_admitted": 0,
        "connections_completed": 0,
        "active_connections": 0,
        "peak_active_connections": 0,
        "connections_rejected": 0,
        "total_connection_rejections": 0,
        "concurrency_rejections": 0,
        "total_byte_rejections": 0,
        "shutdown_rejections": 0,
        "requests_denied": 0,
        "tunnels_established": 0,
        "upstream_failures": 0,
        "bytes_client_to_upstream": 0,
        "bytes_upstream_to_client": 0,
        "bytes_total": 0,
        "max_connection_bytes": 0,
        "per_connection_byte_terminations": 0,
        "total_byte_terminations": 0,
        "connection_duration_terminations": 0,
        "shutdown_terminations": 0,
        "workers_alive": 0,
    }


def _counters(status: str) -> dict[str, int]:
    counters = _zero_counters()
    if status == "positive":
        counters.update(
            connections_admitted=1,
            connections_completed=1,
            peak_active_connections=1,
            tunnels_established=1,
            bytes_client_to_upstream=3,
            bytes_upstream_to_client=4,
            bytes_total=7,
            max_connection_bytes=7,
        )
    elif status == "policy_denied":
        counters.update(
            connections_admitted=1,
            connections_completed=1,
            peak_active_connections=1,
            requests_denied=1,
        )
    elif status == "guard_rejected":
        counters.update(
            connections_rejected=1,
            total_connection_rejections=1,
        )
    elif status == "upstream_failure":
        counters.update(
            connections_admitted=1,
            connections_completed=1,
            peak_active_connections=1,
            upstream_failures=1,
        )
    elif status == "no_connection":
        pass
    elif status == "mixed":
        counters.update(
            connections_admitted=2,
            connections_completed=2,
            peak_active_connections=1,
            requests_denied=1,
            upstream_failures=1,
        )
    elif status == "invalid":
        counters.update(
            connections_admitted=1,
            connections_completed=1,
            peak_active_connections=1,
        )
    else:  # pragma: no cover - test fixture invariant
        raise AssertionError(status)
    return counters


def _receipt(status: str = "no_connection") -> dict[str, object]:
    binding = _binding()
    value: dict[str, object] = {
        "record_type": EGRESS_RECEIPT_RECORD_TYPE,
        "guard_id": "stage-d-chatgpt-egress-guard-v2",
        "guard_instance_id": _digest("guard-instance"),
        "experiment_generation": binding.experiment_generation,
        "authorization_id": binding.authorization_id,
        "authorization_scope_digest": binding.authorization_scope_digest,
        "single_use_nonce_digest": binding.single_use_nonce_digest,
        "boundary_digest": binding.boundary_digest,
        "auth_route_contract_digest": binding.auth_route_contract_digest,
        "policy_digest": str(egress_guard_record(auth_route_contract=_route())["self_digest"]),
        "state": "closed",
        "limits": _limits(),
        "counters": _counters(status),
    }
    value["self_digest"] = _self_digest(value)
    return value


def _resign(value: dict[str, object]) -> dict[str, object]:
    value["self_digest"] = _self_digest(value)
    return value


class EgressReceiptV2Tests(unittest.TestCase):
    def _validate(
        self,
        value: dict[str, object],
        *,
        artifact_bytes: bytes | None = None,
    ) -> EgressReceiptValidation:
        return validate_egress_receipt_v2(
            value,
            expected_binding=_binding(),
            expected_policy_digest=str(
                egress_guard_record(auth_route_contract=_route())["self_digest"]
            ),
            expected_limits=_limits(),
            artifact_bytes=artifact_bytes,
        )

    def test_complete_seven_state_table_is_total_and_exact(self) -> None:
        for expected in (
            "positive",
            "policy_denied",
            "guard_rejected",
            "upstream_failure",
            "no_connection",
            "mixed",
            "invalid",
        ):
            with self.subTest(expected=expected):
                value = _receipt(expected)
                result = self._validate(value)
                self.assertIs(type(result), EgressReceiptValidation)
                self.assertEqual(result.status, expected)
                self.assertEqual(result.self_digest, value["self_digest"])
                self.assertIsNone(result.artifact_file_digest)

    def test_negative_categories_positive_activity_and_zero_boundary_are_exhaustive(self) -> None:
        rows = (
            ("policy_denied", "requests_denied", "policy_denied"),
            ("guard_rejected", "connections_rejected", "guard_rejected"),
            ("upstream_failure", "upstream_failures", "upstream_failure"),
        )
        for _name, field, expected in rows:
            with self.subTest(field=field):
                counters = _counters(expected)
                self.assertEqual(derive_egress_receipt_status(counters), expected)

                with_positive = dict(counters)
                with_positive.update(
                    tunnels_established=1,
                    bytes_client_to_upstream=1,
                    bytes_total=1,
                    max_connection_bytes=1,
                )
                if field == "connections_rejected":
                    with_positive.update(
                        connections_admitted=1,
                        connections_completed=1,
                        peak_active_connections=1,
                    )
                self.assertEqual(
                    derive_egress_receipt_status(with_positive), "mixed"
                )

        pairs = (
            ("requests_denied", "connections_rejected"),
            ("requests_denied", "upstream_failures"),
            ("connections_rejected", "upstream_failures"),
        )
        for left, right in pairs:
            with self.subTest(left=left, right=right):
                counters = _zero_counters()
                counters[left] = 1
                counters[right] = 1
                if left != "connections_rejected" or right != "connections_rejected":
                    counters.update(
                        connections_admitted=2,
                        connections_completed=2,
                        peak_active_connections=1,
                    )
                if "connections_rejected" in (left, right):
                    counters["connections_rejected"] = 1
                    counters["total_connection_rejections"] = 1
                self.assertEqual(derive_egress_receipt_status(counters), "mixed")

        self.assertEqual(derive_egress_receipt_status(_zero_counters()), "no_connection")
        unexplained = _zero_counters()
        unexplained.update(
            connections_admitted=1,
            connections_completed=1,
            peak_active_connections=1,
        )
        self.assertEqual(derive_egress_receipt_status(unexplained), "invalid")

    def test_guard_rejected_includes_each_rejection_and_termination_counter(self) -> None:
        rejection_fields = (
            "total_connection_rejections",
            "concurrency_rejections",
            "total_byte_rejections",
            "shutdown_rejections",
        )
        for field in rejection_fields:
            with self.subTest(field=field):
                counters = _zero_counters()
                counters["connections_rejected"] = 1
                counters[field] = 1
                self.assertEqual(
                    derive_egress_receipt_status(counters), "guard_rejected"
                )
        for field in (
            "per_connection_byte_terminations",
            "total_byte_terminations",
            "connection_duration_terminations",
            "shutdown_terminations",
        ):
            with self.subTest(field=field):
                counters = _zero_counters()
                counters.update(
                    connections_admitted=1,
                    connections_completed=1,
                    peak_active_connections=1,
                )
                counters[field] = 1
                self.assertEqual(
                    derive_egress_receipt_status(counters), "guard_rejected"
                )

    def test_exact_closed_schema_rejects_missing_extra_and_forbidden_legacy_counter(self) -> None:
        for mutation, expected_error in (
            (lambda value: value.pop("guard_id"), "receipt fields are not closed"),
            (
                lambda value: value.__setitem__("extra", "forbidden"),
                "receipt fields are not closed",
            ),
            (
                lambda value: value["counters"].__setitem__(  # type: ignore[union-attr]
                    "connections_accepted", 1
                ),
                "receipt counters are not closed",
            ),
        ):
            with self.subTest(expected_error=expected_error):
                value = _receipt()
                mutation(value)
                _resign(value)
                with self.assertRaisesRegex(EgressReceiptError, f"^{expected_error}$"):
                    self._validate(value)

    def test_closed_schema_rejects_string_subclass_keys_at_every_layer(self) -> None:
        class StringKey(str):
            pass

        for layer, field, expected_error in (
            ("receipt", "guard_id", "receipt fields are not closed"),
            ("limits", "max_connections", "receipt limits are not closed"),
            ("counters", "workers_alive", "receipt counters are not closed"),
        ):
            with self.subTest(layer=layer):
                value = _receipt()
                target = value if layer == "receipt" else value[layer]
                assert type(target) is dict
                target[StringKey(field)] = target.pop(field)
                _resign(value)
                with self.assertRaisesRegex(EgressReceiptError, f"^{expected_error}$"):
                    self._validate(value)

    def test_counter_conservation_mutations_fail_before_status_derivation(self) -> None:
        mutations = (
            ("connections_completed", 1, "receipt connection counters diverged"),
            ("active_connections", 1, "closed receipt still has live work"),
            ("workers_alive", 1, "closed receipt still has live work"),
            ("peak_active_connections", 5, "receipt concurrency counters diverged"),
            ("connections_rejected", 1, "receipt rejection counters diverged"),
            ("bytes_total", 1, "receipt byte counters diverged"),
            (
                "per_connection_byte_terminations",
                1,
                "receipt termination counters diverged",
            ),
            ("requests_denied", 1, "receipt outcome counters diverged"),
        )
        for field, replacement, expected_error in mutations:
            with self.subTest(field=field):
                value = _receipt("positive") if field in {
                    "active_connections",
                    "workers_alive",
                    "peak_active_connections",
                    "connections_rejected",
                    "bytes_total",
                } else _receipt()
                counters = value["counters"]
                assert type(counters) is dict
                counters[field] = replacement
                if field == "active_connections":
                    counters["connections_completed"] = 0
                _resign(value)
                with mock.patch(
                    "tools.ghb_phase1b.egress_receipt.derive_egress_receipt_status"
                ) as derive:
                    with self.assertRaisesRegex(
                        EgressReceiptError, f"^{expected_error}$"
                    ):
                        self._validate(value)
                derive.assert_not_called()

    def test_positive_receipt_rejects_impossible_peak_and_connection_byte_facts(self) -> None:
        mutations = (
            (
                lambda counters: counters.__setitem__("peak_active_connections", 0),
                "receipt concurrency counters diverged",
            ),
            (
                lambda counters: counters.__setitem__("max_connection_bytes", 0),
                "receipt connection byte counters diverged",
            ),
        )
        for mutate, expected_error in mutations:
            with self.subTest(expected_error=expected_error):
                value = _receipt("positive")
                counters = value["counters"]
                assert type(counters) is dict
                mutate(counters)
                _resign(value)
                with mock.patch(
                    "tools.ghb_phase1b.egress_receipt.derive_egress_receipt_status"
                ) as derive:
                    with self.assertRaisesRegex(
                        EgressReceiptError, f"^{expected_error}$"
                    ):
                        self._validate(value)
                derive.assert_not_called()

    def test_binding_policy_route_limits_and_closed_state_drift_are_layered(self) -> None:
        mutations = (
            (
                "experiment_generation",
                "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
                "receipt experiment generation drifted",
            ),
            ("authorization_id", "different", "receipt authorization id drifted"),
            (
                "authorization_scope_digest",
                _digest("different-scope"),
                "receipt authorization scope digest drifted",
            ),
            (
                "single_use_nonce_digest",
                _digest("different-nonce"),
                "receipt single-use nonce digest drifted",
            ),
            ("boundary_digest", _digest("different-boundary"), "receipt boundary digest drifted"),
            (
                "auth_route_contract_digest",
                _digest("different-route"),
                "receipt Auth Route digest drifted",
            ),
            ("policy_digest", _digest("different-policy"), "receipt policy digest drifted"),
            ("state", "running", "receipt state is not closed"),
        )
        for field, replacement, expected_error in mutations:
            with self.subTest(field=field):
                value = _receipt("positive")
                value[field] = replacement
                _resign(value)
                with mock.patch(
                    "tools.ghb_phase1b.egress_receipt.derive_egress_receipt_status"
                ) as derive:
                    with self.assertRaisesRegex(
                        EgressReceiptError, f"^{expected_error}$"
                    ):
                        self._validate(value)
                derive.assert_not_called()

        value = _receipt("positive")
        limits = value["limits"]
        assert type(limits) is dict
        limits["max_connections"] = 7
        _resign(value)
        with self.assertRaisesRegex(EgressReceiptError, "^receipt limits drifted$"):
            self._validate(value)

    def test_invalid_instance_id_self_digest_and_artifact_bytes_are_rejected_in_order(self) -> None:
        value = _receipt("positive")
        value["guard_instance_id"] = "0" * 32
        _resign(value)
        with self.assertRaisesRegex(EgressReceiptError, "^receipt guard instance id is invalid$"):
            self._validate(value)

        value = _receipt("positive")
        value["self_digest"] = _digest("stale")
        with self.assertRaisesRegex(EgressReceiptError, "^receipt self digest is invalid$"):
            self._validate(value)

        value = _receipt("positive")
        canonical = _canonical(value)
        result = self._validate(value, artifact_bytes=canonical)
        self.assertEqual(
            result.artifact_file_digest,
            "sha256:" + hashlib.sha256(canonical).hexdigest(),
        )
        with self.assertRaisesRegex(EgressReceiptError, "^receipt artifact bytes are invalid$"):
            self._validate(value, artifact_bytes=canonical + b"\n")

    def test_exact_builtin_boundaries_reject_behavior_objects_without_callbacks(self) -> None:
        callbacks: list[str] = []

        class BehaviorMapping(dict[str, object]):
            def keys(self):  # type: ignore[override]
                callbacks.append("keys")
                return super().keys()

            def __getitem__(self, key: str) -> object:
                callbacks.append("getitem")
                return super().__getitem__(key)

        with self.assertRaisesRegex(EgressReceiptError, "^receipt must be an exact object$"):
            validate_egress_receipt_v2(
                BehaviorMapping(_receipt()),
                expected_binding=_binding(),
                expected_policy_digest=str(
                    egress_guard_record(auth_route_contract=_route())["self_digest"]
                ),
                expected_limits=_limits(),
            )
        self.assertEqual(callbacks, [])

        value = _receipt()
        value["counters"] = BehaviorMapping(value["counters"])  # type: ignore[arg-type]
        _resign(value)
        with self.assertRaisesRegex(EgressReceiptError, "^receipt counters must be an exact object$"):
            self._validate(value)
        self.assertEqual(callbacks, [])

        value = _receipt()
        counters = value["counters"]
        assert type(counters) is dict
        counters["workers_alive"] = False
        _resign(value)
        with self.assertRaisesRegex(EgressReceiptError, "^receipt counter is invalid$"):
            self._validate(value)

    def test_attempt_binding_and_validation_are_frozen_and_secret_safe(self) -> None:
        binding = _binding()
        validation = self._validate(_receipt())
        with self.assertRaises(FrozenInstanceError):
            binding.authorization_id = "replacement"  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            validation.status = "positive"  # type: ignore[misc]

        secret_nonce = "nonce-super-secret"
        serialized = json.dumps(_receipt(), sort_keys=True)
        self.assertNotIn(secret_nonce, serialized)
        for invalid in (
            lambda: EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id=True,  # type: ignore[arg-type]
                authorization_scope_digest=_digest("scope"),
                single_use_nonce_digest=_digest(secret_nonce),
                boundary_digest=_digest("boundary"),
                auth_route_contract_digest=str(_route()["self_digest"]),
            ),
            lambda: EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="approval",
                authorization_scope_digest=_digest("scope"),
                single_use_nonce_digest=secret_nonce,
                boundary_digest=_digest("boundary"),
                auth_route_contract_digest=str(_route()["self_digest"]),
            ),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(EgressReceiptError) as raised:
                    invalid()
                self.assertNotIn(secret_nonce, str(raised.exception))

    def test_guard_receipt_uses_fresh_128_bit_token_only_through_sha256_identifier(self) -> None:
        tokens = [bytes.fromhex("01" * 16), bytes.fromhex("02" * 16)]
        receipts: list[dict[str, object]] = []
        with tempfile.TemporaryDirectory() as raw, mock.patch(
            "tools.ghb_phase1b.egress_guard.secrets.token_bytes",
            side_effect=tokens,
            create=True,
        ) as token_bytes:
            for index in range(2):
                guard = HostEgressGuard(
                    Path(raw) / f"guard-{index}.sock",
                    auth_route_contract=_route(),
                    attempt_binding=_binding(),
                    connector=lambda *_: self.fail("connector must not run"),
                )
                guard.close()
                receipts.append(guard.receipt())
        self.assertEqual(token_bytes.call_args_list, [mock.call(16), mock.call(16)])
        self.assertEqual(
            [receipt["guard_instance_id"] for receipt in receipts],
            ["sha256:" + hashlib.sha256(token).hexdigest() for token in tokens],
        )
        for token, receipt in zip(tokens, receipts):
            self.assertNotIn(token.hex(), json.dumps(receipt, sort_keys=True))
            self.assertEqual(self._validate(receipt).status, "no_connection")


if __name__ == "__main__":
    unittest.main()
