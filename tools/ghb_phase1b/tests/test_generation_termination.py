from __future__ import annotations

import json
import hashlib
import os
import socket
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from tools.ghb_phase1b.generation_contract import (
    validate_generation_name,
    validate_live_generation_name,
)
from tools.ghb_phase1b.generation_termination import (
    GenerationTerminationError,
    GenerationTerminatedError,
    acquire_generation_lease,
    assert_generation_open,
    complete_generation_lease,
    prepare_completion_authority,
    commit_completion_authority,
    abort_completion_authority,
    generation_termination_path,
    generation_state_root_from_boundary,
    record_generation_termination,
    validate_generation_termination_record,
)
import tools.ghb_phase1b.generation_termination as generation_termination


GENERATION = "ghb-stage-d-g10-test-terminal-lock-e1"


class _TestCompletionAuthority:
    _test_only = True
    authority_id = "test-authority"
    algorithm = "test-detached-sha256-v1"
    _secret = b"test-only-completion-authority"

    def sign(self, payload: bytes) -> str:
        return hashlib.sha256(self._secret + payload).hexdigest()

    def verify(self, payload: bytes, signature: str) -> None:
        expected = hashlib.sha256(self._secret + payload).hexdigest()
        if signature != expected:
            raise ValueError("invalid test authority signature")

    def probe(self) -> None:
        return None

    def prepare(self, payload: bytes) -> str:
        if payload != b"binding":
            raise AssertionError("unexpected reservation binding")
        return "reservation-token"

    def commit(self, token: str, payload: bytes) -> str:
        if token != "reservation-token":
            raise AssertionError("unexpected reservation token")
        return self.sign(payload)

    def abort(self, token: str, reason: bytes) -> None:
        if token != "reservation-token" or not reason:
            raise AssertionError("unexpected abort")


class _ForgedExternalCompletionAuthority(generation_termination.ExternalCompletionAuthority):
    _test_only = True

    def __init__(self) -> None:
        pass

    def probe(self) -> None:
        return None

    def sign(self, payload: bytes) -> str:
        return "forged"

    def verify(self, payload: bytes, signature: str) -> None:
        return None


class GenerationTerminationTests(unittest.TestCase):
    def test_e1_and_e2_are_terminal_parse_only_generations(self) -> None:
        for generation in (
            "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
        ):
            self.assertEqual(validate_generation_name(generation), generation)
            with self.assertRaisesRegex(ValueError, "terminal"):
                validate_live_generation_name(generation)

    def test_install_rejects_process_local_authority(self) -> None:
        with self.assertRaises(GenerationTerminationError):
            generation_termination.install_completion_authority(_TestCompletionAuthority())

    def test_install_rejects_external_authority_subclass(self) -> None:
        with self.assertRaises(GenerationTerminationError):
            generation_termination.install_completion_authority(_ForgedExternalCompletionAuthority())

    def test_completion_authority_probe_fails_closed_when_unconfigured(self) -> None:
        with self.assertRaises(GenerationTerminationError):
            generation_termination.ensure_completion_authority_ready()

    def test_external_probe_details_returns_socket_ledger_head(self) -> None:
        authority = object.__new__(generation_termination.ExternalCompletionAuthority)
        with mock.patch.object(
            authority,
            "_request",
            return_value={
                "ready": True,
                "append_only": True,
                "ledger_head": "sha256:" + "f" * 64,
            },
        ):
            details = authority.probe_details()
        self.assertEqual(details["ledger_head"], "sha256:" + "f" * 64)

    def test_external_probe_details_rejects_missing_ledger_head(self) -> None:
        authority = object.__new__(generation_termination.ExternalCompletionAuthority)
        with mock.patch.object(
            authority,
            "_request",
            return_value={"ready": True, "append_only": True},
        ):
            with self.assertRaises(GenerationTerminationError):
                authority.probe_details()

    def test_external_completion_authority_reservation_is_explicit(self) -> None:
        authority = _TestCompletionAuthority()
        token = prepare_completion_authority(b"binding", authority=authority)
        self.assertEqual(token, "reservation-token")
        signature = commit_completion_authority(token, b"completion", authority=authority)
        self.assertTrue(signature)
        abort_completion_authority(token, b"already committed", authority=authority)

    def test_external_socket_parent_owned_by_current_user_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "authority.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            try:
                with self.assertRaises(GenerationTerminationError):
                    generation_termination.ExternalCompletionAuthority(path)
            finally:
                server.close()

    def test_live_authority_root_is_durable_and_not_environment_overridable(self) -> None:
        expected = (
            Path("/var/lib/ghb-stage-d/client-state")
            / str(os.getuid())
            / "termination"
        )
        with tempfile.TemporaryDirectory() as raw:
            with mock.patch.dict(
                os.environ,
                {"GHB_STAGE_D_TERMINATION_ROOT": str(Path(raw) / "attacker-controlled")},
            ):
                self.assertEqual(generation_termination.authority_root(), expected)
                self.assertNotEqual(generation_termination.authority_root(), Path(raw) / "attacker-controlled")

    def test_home_environment_cannot_move_operator_authority_root(self) -> None:
        expected = (
            Path("/var/lib/ghb-stage-d/client-state")
            / str(os.getuid())
            / "termination"
        )
        with mock.patch.dict(os.environ, {"HOME": "/tmp/reviewer-controlled-home"}):
            self.assertEqual(generation_termination.authority_root(), expected)

    def test_authority_root_is_scoped_by_numeric_client_uid_not_passwd_home(self) -> None:
        with mock.patch.object(generation_termination.os, "getuid", return_value=4242):
            self.assertEqual(
                generation_termination.authority_root(),
                Path("/var/lib/ghb-stage-d/client-state/4242/termination"),
            )

    def test_receipt_consumption_path_is_digest_keyed_under_authority(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "authority"
            with mock.patch.object(generation_termination, "authority_root", return_value=root):
                path = generation_termination.receipt_consumption_path("sha256:" + "a" * 64)
                self.assertEqual(path.parent, root / "receipt-consumption")
                self.assertEqual(path.name, "a" * 64 + ".consumed")

    def test_boundary_state_root_uses_fixed_durable_authority(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            with mock.patch.dict(
                os.environ,
                {"GHB_STAGE_D_TERMINATION_ROOT": str(Path(raw) / "packet-root")},
            ):
                state_root = generation_state_root_from_boundary(
                    {"replay_registry_path": str(Path(raw) / "packet-root" / "nonce")}
                )
                self.assertEqual(state_root, generation_termination.authority_root())
                self.assertNotEqual(state_root, Path(raw) / "packet-root")

    def test_path_is_stable_for_a_generation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.assertEqual(
                generation_termination_path(GENERATION, root=root),
                generation_termination_path(GENERATION, root=root),
            )
            self.assertNotEqual(
                generation_termination_path(GENERATION, root=root),
                generation_termination_path(
                    "ghb-stage-d-g10-other-terminal-lock-e1", root=root
                ),
            )

    def test_second_packet_cannot_bypass_terminal_generation_lock(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            assert_generation_open(GENERATION, root=root)
            digest = record_generation_termination(
                GENERATION,
                authorization_id="canary-a",
                failure_event_digest="sha256:" + "a" * 64,
                source_digest="sha256:" + "b" * 64,
                failure_stage="provider",
                failure_code="unknown_nonzero_exit",
                failure_retryable=False,
                started_at_utc="2026-08-04T14:33:59Z",
                finished_at_utc="2026-08-04T14:34:04Z",
                root=root,
            )
            self.assertTrue(digest.startswith("sha256:"))
            with self.assertRaises(GenerationTerminatedError):
                assert_generation_open(GENERATION, root=root)
            record = json.loads(
                generation_termination_path(GENERATION, root=root).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(record["record_type"], "stage_d_generation_termination_v1")
            self.assertEqual(record["failure_event_digest"], "sha256:" + "a" * 64)
            self.assertFalse(record["failure_retryable"])
            self.assertNotIn("nonce", json.dumps(record))

    def test_record_is_atomic_and_rejects_duplicate_terminal_write(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            kwargs = {
                "authorization_id": "canary-a",
                "failure_event_digest": "sha256:" + "a" * 64,
                "source_digest": "sha256:" + "b" * 64,
                "failure_stage": "provider",
                "failure_code": "unknown_nonzero_exit",
                "failure_retryable": False,
                "started_at_utc": "2026-08-04T14:33:59Z",
                "finished_at_utc": "2026-08-04T14:34:04Z",
                "root": root,
            }
            record_generation_termination(GENERATION, **kwargs)
            with self.assertRaises(GenerationTerminatedError):
                record_generation_termination(GENERATION, **kwargs)

    def test_generation_lease_is_single_use_even_with_different_permits(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            acquire_generation_lease(
                GENERATION,
                authorization_id="canary-a",
                source_digest="sha256:" + "b" * 64,
                root=root,
            )
            with self.assertRaises(GenerationTerminatedError):
                acquire_generation_lease(
                    GENERATION,
                    authorization_id="canary-b",
                    source_digest="sha256:" + "b" * 64,
                    root=root,
                )
            complete_generation_lease(
                GENERATION,
                report_digest="sha256:" + "c" * 64,
                report_bytes_digest="sha256:" + "d" * 64,
                egress_receipt_digest="sha256:" + "e" * 64,
                reservation_token="reservation-token",
                authority=_TestCompletionAuthority(),
                root=root,
            )
            with self.assertRaises(GenerationTerminatedError):
                acquire_generation_lease(
                    GENERATION,
                    authorization_id="canary-c",
                    source_digest="sha256:" + "b" * 64,
                    root=root,
                )

    def test_success_completion_requires_external_authority(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            acquire_generation_lease(
                GENERATION,
                authorization_id="canary-a",
                source_digest="sha256:" + "b" * 64,
                root=root,
            )
            with self.assertRaises(GenerationTerminationError):
                complete_generation_lease(
                    GENERATION,
                    report_digest="sha256:" + "c" * 64,
                    report_bytes_digest="sha256:" + "d" * 64,
                    egress_receipt_digest="sha256:" + "e" * 64,
                    reservation_token="reservation-token",
                    root=root,
                )

    def test_generation_lease_rejects_unsafe_root(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "unsafe"
            root.write_text("not-a-directory", encoding="utf-8")
            with self.assertRaises(GenerationTerminationError):
                acquire_generation_lease(
                    GENERATION,
                    authorization_id="canary-a",
                    source_digest="sha256:" + "b" * 64,
                    root=root,
                )

    def test_generation_state_root_is_authority_owned_not_packet_owned(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            authority_root = Path(raw) / "authority"
            with mock.patch.object(
                generation_termination, "authority_root", return_value=authority_root
            ):
                left = generation_state_root_from_boundary(
                    {"replay_registry_path": str(Path(raw) / "packet-a" / "nonce")}
                )
                right = generation_state_root_from_boundary(
                    {"replay_registry_path": str(Path(raw) / "packet-b" / "nonce")}
                )
                self.assertEqual(left, authority_root)
                self.assertEqual(right, authority_root)
                self.assertNotEqual(left, Path(raw) / "packet-a")

    def test_termination_timestamps_are_typed_and_ordered(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record_generation_termination(
                GENERATION,
                authorization_id="canary-a",
                failure_event_digest="sha256:" + "a" * 64,
                source_digest="sha256:" + "b" * 64,
                failure_stage="provider",
                failure_code="unknown_nonzero_exit",
                failure_retryable=False,
                started_at_utc="2026-08-04T14:33:59.000Z",
                finished_at_utc="2026-08-04T14:34:04.000Z",
                root=root,
            )
            path = generation_termination_path(GENERATION, root=root)
            value = json.loads(path.read_text(encoding="utf-8"))
            value["terminated_at_utc"] = {"not": "a timestamp"}
            body = dict(value)
            body.pop("record_digest")
            value["record_digest"] = "sha256:" + __import__("hashlib").sha256(
                json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            with self.assertRaises(GenerationTerminationError):
                validate_generation_termination_record(value)

    def test_termination_timestamp_requires_project_rfc3339_shape(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record_generation_termination(
                GENERATION,
                authorization_id="canary-a",
                failure_event_digest="sha256:" + "a" * 64,
                source_digest="sha256:" + "b" * 64,
                failure_stage="provider",
                failure_code="unknown_nonzero_exit",
                failure_retryable=False,
                started_at_utc="2026-08-04T14:33:59Z",
                finished_at_utc="2026-08-04T14:34:04Z",
                root=root,
            )
            path = generation_termination_path(GENERATION, root=root)
            value = json.loads(path.read_text(encoding="utf-8"))
            value["terminated_at_utc"] = "20260804T143404Z"
            body = dict(value)
            body.pop("record_digest")
            value["record_digest"] = "sha256:" + __import__("hashlib").sha256(
                json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            with self.assertRaises(GenerationTerminationError):
                validate_generation_termination_record(value)


if __name__ == "__main__":
    unittest.main()
