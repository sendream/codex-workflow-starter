from __future__ import annotations

import hashlib
import json
import os
import stat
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
from tools.ghb_phase1b import egress_receipt as egress_receipt_module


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
    def test_historical_e3_binding_does_not_follow_a_future_live_alias(self) -> None:
        constructor_globals = EgressAttemptBinding.__post_init__.__globals__
        with mock.patch.dict(
            constructor_globals,
            {
                "LIVE_SOL_HIGH_GENERATION": (
                    "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
                )
            },
        ):
            try:
                historical = _binding()
            except EgressReceiptError:
                historical = None
            self.assertEqual(
                getattr(historical, "experiment_generation", None),
                "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
            )
            with self.assertRaises(EgressReceiptError):
                EgressAttemptBinding(
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_id="user-approval-1",
                    authorization_scope_digest=_digest("scope"),
                    single_use_nonce_digest=_digest("nonce-super-secret"),
                    boundary_digest=_digest("boundary"),
                    auth_route_contract_digest=str(_route()["self_digest"]),
                )

    def test_receipt_v2_record_type_remains_distinct_from_v3(self) -> None:
        self.assertNotEqual(
            EGRESS_RECEIPT_RECORD_TYPE,
            egress_receipt_module.EGRESS_RECEIPT_V3_RECORD_TYPE,
        )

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


class EgressReceiptPersistenceTests(unittest.TestCase):
    def _persist(self, root: Path, receipt: dict[str, object] | None = None):
        return egress_receipt_module.persist_egress_receipt_v2(
            root, receipt or _receipt()
        )

    def _assert_fixed_failure(self, root: Path) -> None:
        with self.assertRaisesRegex(
            EgressReceiptError, "^receipt persistence failed$"
        ) as raised:
            self._persist(root)
        self.assertEqual(str(raised.exception), "receipt persistence failed")
        egress = root / "egress"
        if egress.is_dir():
            self.assertEqual(list(egress.glob("*.tmp")), [])

    def test_persists_exact_canonical_bytes_digest_and_private_modes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "evidence"
            root.mkdir(mode=0o700)
            receipt = _receipt("positive")
            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.secrets.token_hex",
                return_value="a" * 32,
            ) as token_hex:
                path, digest = self._persist(root, receipt)
            expected = _canonical(receipt)
            self.assertEqual(path, root / "egress" / "guard-receipt-v2.json")
            self.assertEqual(path.read_bytes(), expected)
            self.assertEqual(digest, "sha256:" + hashlib.sha256(expected).hexdigest())
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])
            token_hex.assert_called_once_with(16)

    def test_requires_exact_existing_absolute_nonsymlink_root(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            parent = Path(raw)
            real = parent / "real"
            real.mkdir()
            link = parent / "link"
            link.symlink_to(real, target_is_directory=True)
            parent_link = parent / "parent-link"
            parent_link.symlink_to(parent, target_is_directory=True)
            invalid = (
                parent / "missing",
                Path("relative-evidence-root"),
                link,
                parent_link / "real",
            )
            for root in invalid:
                with self.subTest(root=root):
                    self._assert_fixed_failure(root)

    def test_rejects_every_preexisting_final_inode_kind_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            for kind in ("regular", "symlink", "hardlink", "fifo"):
                with self.subTest(kind=kind):
                    root = base / kind
                    egress = root / "egress"
                    egress.mkdir(parents=True, mode=0o700)
                    final = egress / "guard-receipt-v2.json"
                    if kind == "regular":
                        final.write_bytes(b"attacker-regular")
                    elif kind == "symlink":
                        target = root / "target"
                        target.write_bytes(b"attacker-symlink")
                        final.symlink_to(target)
                    elif kind == "hardlink":
                        target = root / "target"
                        target.write_bytes(b"attacker-hardlink")
                        os.link(target, final)
                    else:
                        os.mkfifo(final, 0o600)
                    before = os.lstat(final)
                    self._assert_fixed_failure(root)
                    after = os.lstat(final)
                    self.assertEqual((after.st_dev, after.st_ino), (before.st_dev, before.st_ino))

    def test_completes_short_writes_and_rejects_zero_write(self) -> None:
        real_write = os.write
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "short"
            root.mkdir()
            calls = 0

            def short_write(fd: int, data: bytes | memoryview) -> int:
                nonlocal calls
                calls += 1
                return real_write(fd, bytes(data[:1]))

            with mock.patch("tools.ghb_phase1b.egress_receipt.os.write", side_effect=short_write):
                path, _digest_value = self._persist(root)
            self.assertGreater(calls, 1)
            self.assertEqual(path.read_bytes(), _canonical(_receipt()))

            zero = Path(raw) / "zero"
            zero.mkdir()
            with mock.patch("tools.ghb_phase1b.egress_receipt.os.write", return_value=0):
                self._assert_fixed_failure(zero)

    def test_rejects_file_and_parent_fsync_or_link_failures_and_cleans_tmp(self) -> None:
        real_fsync = os.fsync
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            rows = ("file-fsync", "link", "parent-fsync")
            for row in rows:
                with self.subTest(row=row):
                    root = base / row
                    root.mkdir()
                    if row == "file-fsync":
                        patcher = mock.patch(
                            "tools.ghb_phase1b.egress_receipt.os.fsync",
                            side_effect=OSError("sensitive-fsync-detail"),
                        )
                    elif row == "link":
                        patcher = mock.patch(
                            "tools.ghb_phase1b.egress_receipt.os.link",
                            side_effect=OSError("sensitive-link-detail"),
                        )
                    else:
                        count = 0

                        def fail_second(fd: int) -> None:
                            nonlocal count
                            count += 1
                            if count == 2:
                                raise OSError("sensitive-parent-detail")
                            real_fsync(fd)

                        patcher = mock.patch(
                            "tools.ghb_phase1b.egress_receipt.os.fsync",
                            side_effect=fail_second,
                        )
                    with patcher:
                        self._assert_fixed_failure(root)
                    self.assertFalse(
                        (root / "egress" / "guard-receipt-v2.json").exists()
                    )

    def test_rejects_tmp_hardlink_and_concurrent_destination_insertion(self) -> None:
        real_fstat = os.fstat
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            root = base / "hardlinked-temp"
            root.mkdir()

            def forged_link_count(fd: int):
                value = real_fstat(fd)
                if stat.S_ISREG(value.st_mode):
                    return os.stat_result((*value[:3], 2, *value[4:]))
                return value

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.fstat",
                side_effect=forged_link_count,
            ):
                self._assert_fixed_failure(root)

            concurrent = base / "concurrent"
            concurrent.mkdir()
            real_write = os.write
            real_link = os.link

            def insert_then_link(src: str, dst: str, **kwargs: object) -> None:
                dir_fd = int(kwargs["dst_dir_fd"])
                fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=dir_fd)
                real_write(fd, b"concurrent")
                os.close(fd)
                real_link(src, dst, **kwargs)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.link",
                side_effect=insert_then_link,
            ):
                self._assert_fixed_failure(concurrent)
            self.assertEqual(
                (concurrent / "egress" / "guard-receipt-v2.json").read_bytes(),
                b"concurrent",
            )

    def test_temp_unlink_failure_removes_only_our_published_inode(self) -> None:
        real_unlink = os.unlink
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "unlink-failure"
            root.mkdir()
            failed = False

            def fail_temp(name: str, **kwargs: object) -> None:
                nonlocal failed
                if name.endswith(".tmp") and not failed:
                    failed = True
                    raise OSError("sensitive unlink detail")
                real_unlink(name, **kwargs)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.unlink",
                side_effect=fail_temp,
            ):
                self._assert_fixed_failure(root)
            self.assertFalse(
                (root / "egress" / "guard-receipt-v2.json").exists()
            )

    def test_post_publish_replacement_race_preserves_competitor(self) -> None:
        real_fsync = os.fsync
        real_replace = os.replace
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "replacement-race"
            root.mkdir()
            calls = 0

            def replace_before_directory_fsync(fd: int) -> None:
                nonlocal calls
                calls += 1
                if calls == 2:
                    replacement = root / "egress" / "competitor"
                    replacement.write_bytes(b"competitor")
                    real_replace(
                        replacement,
                        root / "egress" / "guard-receipt-v2.json",
                    )
                    raise OSError("sensitive directory fsync detail")
                real_fsync(fd)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.fsync",
                side_effect=replace_before_directory_fsync,
            ):
                self._assert_fixed_failure(root)
            self.assertEqual(
                (root / "egress" / "guard-receipt-v2.json").read_bytes(),
                b"competitor",
            )

    def test_replacement_after_successful_directory_fsync_fails_closed(self) -> None:
        real_fsync = os.fsync
        real_replace = os.replace
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "post-fsync-replacement"
            root.mkdir()
            calls = 0
            published_inode: tuple[int, int] | None = None

            def replace_after_directory_fsync(fd: int) -> None:
                nonlocal calls, published_inode
                calls += 1
                real_fsync(fd)
                if calls == 2:
                    final = root / "egress" / "guard-receipt-v2.json"
                    value = final.stat()
                    published_inode = (value.st_dev, value.st_ino)
                    replacement = root / "competitor"
                    replacement.write_bytes(b"competitor-after-fsync")
                    real_replace(replacement, final)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.fsync",
                side_effect=replace_after_directory_fsync,
            ):
                self._assert_fixed_failure(root)
            final = root / "egress" / "guard-receipt-v2.json"
            self.assertEqual(final.read_bytes(), b"competitor-after-fsync")
            self.assertEqual(list(final.parent.glob("*.tmp")), [])
            self.assertIsNotNone(published_inode)
            self.assertNotIn(
                published_inode,
                {(entry.stat().st_dev, entry.stat().st_ino) for entry in final.parent.iterdir()},
            )

    def test_post_fsync_stat_failure_removes_own_publication(self) -> None:
        real_fsync = os.fsync
        real_stat = os.stat
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "post-fsync-stat-failure"
            root.mkdir()
            fsync_calls = 0
            fail_post_fsync_stat = False

            def arm_after_directory_fsync(fd: int) -> None:
                nonlocal fsync_calls, fail_post_fsync_stat
                fsync_calls += 1
                real_fsync(fd)
                if fsync_calls == 2:
                    fail_post_fsync_stat = True

            def fail_once_after_fsync(path: object, *args: object, **kwargs: object):
                nonlocal fail_post_fsync_stat
                if path == "guard-receipt-v2.json" and fail_post_fsync_stat:
                    fail_post_fsync_stat = False
                    raise OSError("sensitive post-fsync stat detail")
                return real_stat(path, *args, **kwargs)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.fsync",
                side_effect=arm_after_directory_fsync,
            ), mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.stat",
                side_effect=fail_once_after_fsync,
            ):
                self._assert_fixed_failure(root)
            self.assertEqual(list((root / "egress").iterdir()), [])

    def test_descriptor_walk_rejects_parent_swap_without_writing_attacker(self) -> None:
        real_open = os.open
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            safe = base / "safe"
            root = safe / "evidence"
            attacker = base / "attacker"
            root.mkdir(parents=True)
            attacker.mkdir()
            swapped = False

            def swap_then_open(path: object, flags: int, *args: object, **kwargs: object):
                nonlocal swapped
                if path == "evidence" and kwargs.get("dir_fd") is not None and not swapped:
                    swapped = True
                    root.rename(safe / "moved")
                    root.symlink_to(attacker, target_is_directory=True)
                return real_open(path, flags, *args, **kwargs)

            with mock.patch(
                "tools.ghb_phase1b.egress_receipt.os.open",
                side_effect=swap_then_open,
            ):
                self._assert_fixed_failure(root)
            self.assertFalse((attacker / "egress").exists())


if __name__ == "__main__":
    unittest.main()
