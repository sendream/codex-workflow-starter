from __future__ import annotations

import importlib
import os
import stat
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path
from unittest import mock


E3 = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64


class BehaviorMapping(Mapping[str, object]):
    def __init__(self) -> None:
        self.callbacks = 0

    def __getitem__(self, _key: str) -> object:
        self.callbacks += 1
        raise KeyError

    def __iter__(self):
        self.callbacks += 1
        return iter(())

    def __len__(self) -> int:
        self.callbacks += 1
        return 0


class ExternalExecutionLockTests(unittest.TestCase):
    def test_issuer_lock_precedes_exact_historical_validator_after_public_alias_moves(self) -> None:
        authorization = importlib.import_module("tools.ghb_phase1b.authorization")
        historical = getattr(
            authorization, "validate_historical_e3_authorization_packet_v1", None
        )
        self.assertTrue(callable(historical), "missing exact historical authorization API")
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            _lock, root = self._locked_root(raw)
            with mock.patch.object(lock, "authority_root", return_value=root), mock.patch.object(
                authorization, "validate_historical_e3_authorization_packet_v1"
            ) as validator, mock.patch.object(
                authorization,
                "validate_authorization_packet",
                side_effect=AssertionError("issuer called mutable public validator"),
            ):
                with self.assertRaisesRegex(
                    lock.ExternalExecutionLockError, "^generation-execution-locked$"
                ):
                    authorization.issue_authorization_packet(
                        {"experiment_generation": E3}
                    )
                validator.assert_not_called()

    def test_e4_first_reservation_does_not_open_global_generation_lock(self) -> None:
        lock = self._module()
        with self.assertRaises(lock.ExternalExecutionLockError):
            lock.assert_generation_execution_allowed(E4)

    def _module(self):
        try:
            return importlib.import_module("tools.ghb_phase1b.external_execution_lock")
        except ModuleNotFoundError:
            self.fail("external execution lock module is missing")

    def _locked_root(self, raw: str):
        lock = self._module()
        root = Path(raw) / "authority"
        root.mkdir(mode=0o700)
        lock.create_external_execution_lock(
            source_digest=DIGEST_A,
            runtime_digest=DIGEST_B,
            root=root,
        )
        return lock, root

    def test_authority_record_is_canonical_private_and_locks_exact_e3_e4(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            lock, root = self._locked_root(raw)
            record = lock.load_external_execution_lock(root=root)

            self.assertEqual(record["record_type"], "stage_d_external_execution_lock_v1")
            self.assertEqual(record["schema_version"], 1)
            self.assertEqual(record["locked_generations"], [E3, E4])
            self.assertEqual(record["permanently_locked_generations"], [E3])
            self.assertEqual(record["source_digest"], DIGEST_A)
            self.assertEqual(record["runtime_digest"], DIGEST_B)
            self.assertEqual(record["revision"], 1)
            self.assertIs(record["dormant_only"], True)
            self.assertIsNone(record["external_monotonic_head_digest"])
            self.assertIsNone(record["external_anchor_authority_uid"])
            self.assertEqual(record["self_digest"], lock.external_execution_lock_self_digest(record))
            self.assertEqual(stat.S_IMODE((root / "external-execution-lock.json").stat().st_mode), 0o600)

            for generation in (E3, E4):
                with self.subTest(generation=generation), self.assertRaisesRegex(
                    lock.ExternalExecutionLockError, "^generation-execution-locked$"
                ):
                    lock.assert_generation_execution_allowed(generation, root=root)

    def test_authority_release_prerequisite_requires_different_uid_external_monotonic_head(self) -> None:
        lock = self._module()
        self.assertTrue(hasattr(lock, "assert_external_monotonic_authority_release_prerequisite"))
        with self.assertRaises(lock.ExternalExecutionLockError):
            lock.assert_external_monotonic_authority_release_prerequisite(
                external_monotonic_head_digest=None,
                completion_authority_uid=os.getuid() + 1,
            )
        with self.assertRaises(lock.ExternalExecutionLockError):
            lock.assert_external_monotonic_authority_release_prerequisite(
                external_monotonic_head_digest=DIGEST_A,
                completion_authority_uid=os.getuid(),
            )
        lock.assert_external_monotonic_authority_release_prerequisite(
            external_monotonic_head_digest=DIGEST_A,
            completion_authority_uid=os.getuid() + 1,
        )

    def test_validator_accepts_only_dormant_or_closed_active_mode_and_keeps_e3_permanent(self) -> None:
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            _lock, root = self._locked_root(raw)
            dormant = lock.load_external_execution_lock(root=root)
            active = dict(
                dormant,
                locked_generations=[E3],
                dormant_only=False,
                external_monotonic_head_digest=DIGEST_A,
                external_anchor_authority_uid=os.getuid() + 1,
                revision=2,
            )
            active["self_digest"] = lock.external_execution_lock_self_digest(active)
            self.assertEqual(lock._validate_record(active), active)
            for mutation in (
                dict(active, external_monotonic_head_digest=None),
                dict(active, external_anchor_authority_uid=os.getuid()),
                dict(active, permanently_locked_generations=[]),
            ):
                mutation["self_digest"] = lock.external_execution_lock_self_digest(mutation)
                with self.assertRaises(lock.ExternalExecutionLockError):
                    lock._validate_record(mutation)

    def test_missing_corrupt_or_replaceable_authority_state_fails_closed(self) -> None:
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            missing = Path(raw) / "missing"
            missing.mkdir(mode=0o700)
            with self.assertRaisesRegex(
                lock.ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                lock.assert_generation_execution_allowed(E4, root=missing)

            _lock, root = self._locked_root(raw)
            path = root / "external-execution-lock.json"
            path.chmod(0o644)
            with self.assertRaisesRegex(
                lock.ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                lock.assert_generation_execution_allowed(E4, root=root)

    def test_named_mutex_replacement_during_flock_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            lock, root = self._locked_root(raw)
            mutex = root / ".external-execution-lock.lock"

            def replace_named_mutex(_fd: int, _operation: int) -> None:
                mutex.unlink()
                replacement = os.open(mutex, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(replacement)

            with mock.patch.object(lock.fcntl, "flock", side_effect=replace_named_mutex):
                with self.assertRaises(lock.ExternalExecutionLockError):
                    lock.load_external_execution_lock(root=root)

    def test_packet_issuance_seam_denies_before_pure_validator_for_both_generations(self) -> None:
        authorization = importlib.import_module("tools.ghb_phase1b.authorization")
        self.assertTrue(hasattr(authorization, "issue_authorization_packet"))
        with tempfile.TemporaryDirectory() as raw:
            lock, root = self._locked_root(raw)
            with mock.patch.object(lock, "authority_root", return_value=root), mock.patch.object(
                authorization, "validate_historical_e3_authorization_packet_v1"
            ) as validator:
                for generation in (E3, E4):
                    with self.subTest(generation=generation), self.assertRaisesRegex(
                        lock.ExternalExecutionLockError, "^generation-execution-locked$"
                    ):
                        authorization.issue_authorization_packet(
                            {"experiment_generation": generation}
                        )
                validator.assert_not_called()

    def test_public_authorized_coordinator_denies_before_permit_adapter_and_output(self) -> None:
        coordinator = importlib.import_module("tools.ghb_phase1b.coordinator")
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            _lock, root = self._locked_root(raw)
            output_root = Path(raw) / "output"
            with mock.patch.object(lock, "authority_root", return_value=root), mock.patch.object(
                coordinator, "authorize_live_run"
            ) as permit, mock.patch.object(coordinator, "CommandAdapter") as adapter:
                for generation in (E3, E4):
                    with self.subTest(generation=generation), self.assertRaisesRegex(
                        lock.ExternalExecutionLockError, "^generation-execution-locked$"
                    ):
                        coordinator.run_authorized_screen(
                            manifest={},
                            review={},
                            authorization_packet={"experiment_generation": generation},
                            frozen=None,
                            source_root=Path(raw),
                            adapter_argv=(),
                            output_root=output_root,
                            projection_factory=lambda _trial, _root: b"x",
                            evaluation_factory=lambda *_args: None,
                        )
                permit.assert_not_called()
                adapter.assert_not_called()
                self.assertFalse(output_root.exists())

    def test_live_boundary_denies_before_manifest_permit_and_runtime_checks(self) -> None:
        boundary = importlib.import_module("tools.ghb_phase1b.live_boundary")
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            _lock, root = self._locked_root(raw)
            with mock.patch.object(lock, "authority_root", return_value=root), mock.patch.object(
                boundary, "validate_historical_e3_manifest_v1"
            ) as manifest_spy, mock.patch.object(
                boundary, "validate_historical_e3_live_boundary_v1"
            ) as permit_spy, mock.patch.object(
                boundary, "assert_benchmark_tree_unchanged"
            ) as runtime_spy:
                for generation in (E3, E4):
                    with self.subTest(generation=generation), self.assertRaisesRegex(
                        lock.ExternalExecutionLockError, "^generation-execution-locked$"
                    ):
                        boundary.authorize_live_run(
                            manifest={},
                            authorization_packet={"experiment_generation": generation},
                            review={},
                            frozen=None,
                            source_root=Path(raw),
                            adapter_argv=(),
                        )
                manifest_spy.assert_not_called()
                permit_spy.assert_not_called()
                runtime_spy.assert_not_called()

    def test_behavior_mapping_is_denied_without_callbacks_at_all_three_earliest_seams(self) -> None:
        authorization = importlib.import_module("tools.ghb_phase1b.authorization")
        coordinator = importlib.import_module("tools.ghb_phase1b.coordinator")
        boundary = importlib.import_module("tools.ghb_phase1b.live_boundary")
        lock = self._module()
        with tempfile.TemporaryDirectory() as raw:
            _lock, root = self._locked_root(raw)
            with mock.patch.object(lock, "authority_root", return_value=root), mock.patch.object(
                authorization, "validate_historical_e3_authorization_packet_v1"
            ) as validator, mock.patch.object(
                coordinator, "authorize_live_run"
            ) as permit, mock.patch.object(
                coordinator, "CommandAdapter"
            ) as adapter, mock.patch.object(
                boundary, "validate_historical_e3_manifest_v1"
            ) as manifest:
                issuer_value = BehaviorMapping()
                with self.assertRaisesRegex(
                    lock.ExternalExecutionLockError, "^generation-execution-locked$"
                ):
                    authorization.issue_authorization_packet(issuer_value)
                self.assertEqual(issuer_value.callbacks, 0)

                coordinator_value = BehaviorMapping()
                with self.assertRaisesRegex(
                    lock.ExternalExecutionLockError, "^generation-execution-locked$"
                ):
                    coordinator.run_authorized_screen(
                        manifest={},
                        review={},
                        authorization_packet=coordinator_value,
                        frozen=None,
                        source_root=Path(raw),
                        adapter_argv=(),
                        output_root=Path(raw) / "output",
                        projection_factory=lambda _trial, _root: b"x",
                        evaluation_factory=lambda *_args: None,
                    )
                self.assertEqual(coordinator_value.callbacks, 0)

                boundary_value = BehaviorMapping()
                with self.assertRaisesRegex(
                    lock.ExternalExecutionLockError, "^generation-execution-locked$"
                ):
                    boundary.authorize_live_run(
                        manifest={},
                        authorization_packet=boundary_value,
                        review={},
                        frozen=None,
                        source_root=Path(raw),
                        adapter_argv=(),
                    )
                self.assertEqual(boundary_value.callbacks, 0)
                validator.assert_not_called()
                permit.assert_not_called()
                adapter.assert_not_called()
                manifest.assert_not_called()


if __name__ == "__main__":
    unittest.main()
