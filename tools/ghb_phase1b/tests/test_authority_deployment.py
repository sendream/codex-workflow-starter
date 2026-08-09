from __future__ import annotations

import hashlib
import inspect
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    AuthorityDeploymentContract,
    build_authority_probe_result,
    build_observation_leaf,
    attach_external_attestation,
    evaluate_rejection_matrix,
    merge_operator_observation,
    run_authority_deployment_probe,
    verify_authority_deployment_binding,
    verify_authority_deployment_evidence,
)
import tools.ghb_phase1b.authority_deployment as authority_deployment
from tools.ghb_phase1b.tests.test_live_boundary import _authority_bundle


def _fresh_attestation_window() -> tuple[str, str]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return (
        (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        (now + timedelta(minutes=55)).isoformat().replace("+00:00", "Z"),
    )


def _contract_mapping() -> dict[str, object]:
    return {
        "record_type": "stage-d-authority-deployment-contract-v1",
        "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": "/run/ghb-stage-d/completion-authority.sock",
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": "/etc/ghb-stage-d/completion-authority.key-id",
        "service_uid_path": "/etc/ghb-stage-d/completion-authority.service.uid",
        "service_gid_path": "/etc/ghb-stage-d/completion-authority.service.gid",
        "client_uid_path": "/etc/ghb-stage-d/completion-authority.client.uid",
        "client_gid_path": "/etc/ghb-stage-d/completion-authority.client.gid",
        "socket_gid_path": "/etc/ghb-stage-d/completion-authority.socket-gid",
        "service_uid": 2000,
        "service_gid": 2000,
        "client_uid": 1000,
        "client_gid": 1000,
        "socket_access_gid": 1000,
        "socket_mode": "0660",
        "key_id": "sha256:" + "a" * 64,
        "ledger_record_type": "ghb-authority-ledger-event-v1",
        "digest": "",
    }


class AuthorityDeploymentContractTests(unittest.TestCase):
    def test_complete_local_restore_cannot_replay_initial_release_against_advanced_authority(self) -> None:
        from tools.ghb_phase1b import execution_ledger, external_execution_lock

        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40, "source_digest": digest("2"),
            "runtime_digest": digest("3"), "schedule_digest": digest("4"),
            "ledger_header_digest": digest("5"),
        }
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            state_root, test_root = root / "state", root / "authority"
            state_root.mkdir(mode=0o700)
            test_root.mkdir(mode=0o700)
            external_execution_lock.create_external_execution_lock(
                source_digest=binding["source_digest"], runtime_digest=binding["runtime_digest"], root=state_root
            )
            execution_ledger.create_execution_ledger(
                root=state_root, experiment_generation=binding["experiment_generation"],
                authorization_phase="canary", schedule_slots=("canary",),
                schedule_digest=binding["schedule_digest"], permit_digest=digest("6"),
                generation_call_count_before_phase=0,
            )
            before = {
                path.relative_to(state_root): path.read_bytes()
                for path in state_root.rglob("*") if path.is_file()
            }
            authority = authority_deployment._TestCompletionAuthority(test_root)
            authority_deployment._publish_authority_execution_state_for_test(
                lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                authority=authority, allow_test_seam=True,
            )
            for path in sorted(state_root.rglob("*"), reverse=True):
                if path.is_file() or path.is_symlink():
                    path.unlink()
                elif path != state_root:
                    path.rmdir()
            for relative, payload in before.items():
                path = state_root / relative
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                path.write_bytes(payload)
                path.chmod(0o600)
            with self.assertRaises(AuthorityDeploymentError):
                authority_deployment._publish_authority_execution_state_for_test(
                    lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                    authority=authority, allow_test_seam=True,
                )

    def test_recovery_rejects_sibling_drift_and_missing_prepare_attempted_without_advancing(self) -> None:
        from tools.ghb_phase1b import execution_ledger, external_execution_lock

        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40, "source_digest": digest("2"),
            "runtime_digest": digest("3"), "schedule_digest": digest("4"),
            "ledger_header_digest": digest("5"),
        }
        for mutation in ("sibling-drift", "missing-status", "rolled-back-prepare-attempted"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                state_root, test_root = root / "state", root / "authority"
                state_root.mkdir(mode=0o700)
                test_root.mkdir(mode=0o700)
                external_execution_lock.create_external_execution_lock(
                    source_digest=binding["source_digest"], runtime_digest=binding["runtime_digest"], root=state_root
                )
                execution_ledger.create_execution_ledger(
                    root=state_root, experiment_generation=binding["experiment_generation"],
                    authorization_phase="canary", schedule_slots=("canary",),
                    schedule_digest=binding["schedule_digest"], permit_digest=digest("6"),
                    generation_call_count_before_phase=0,
                )
                authority = authority_deployment._TestCompletionAuthority(test_root)
                head = authority.execution_anchor_current()
                real_prepare = authority.execution_anchor_prepare
                def prepare_effect(*args):
                    if mutation == "rolled-back-prepare-attempted":
                        real_prepare(*args)
                    raise AuthorityDeploymentError("simulated-crash")
                with mock.patch.object(authority, "execution_anchor_prepare", side_effect=prepare_effect):
                    with self.assertRaises(AuthorityDeploymentError):
                        authority_deployment._publish_authority_execution_state_for_test(
                            lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                            authority=authority, allow_test_seam=True,
                        )
                journal = state_root / ".authority-execution-transition"
                if mutation == "sibling-drift":
                    (journal / "lock-before.bin").write_bytes(b"{}")
                elif mutation == "missing-status":
                    (journal / "journal.json").unlink()
                else:
                    status = json.loads((journal / "journal.json").read_text())
                    status["prepare_attempted"] = False
                    (journal / "journal.json").write_text(
                        json.dumps(status, sort_keys=True, separators=(",", ":")), encoding="utf-8"
                    )
                with self.assertRaises(AuthorityDeploymentError):
                    authority_deployment._publish_authority_execution_state_for_test(
                        lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                        authority=authority, allow_test_seam=True,
                    )
                after = authority.execution_anchor_current()
                self.assertEqual(
                    after["current_external_monotonic_head"], head["current_external_monotonic_head"]
                )
                self.assertEqual(after["candidate_digest"], head["candidate_digest"])
                self.assertIs(external_execution_lock.load_external_execution_lock(root=state_root)["dormant_only"], True)

    def test_production_publish_authority_unavailable_leaves_local_bytes_unchanged(self) -> None:
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40,
            "source_digest": "sha256:" + "2" * 64,
            "runtime_digest": "sha256:" + "3" * 64,
            "schedule_digest": "sha256:" + "4" * 64,
            "ledger_header_digest": "sha256:" + "5" * 64,
        }
        with tempfile.TemporaryDirectory() as raw:
            lock_root, ledger_root = Path(raw) / "lock", Path(raw) / "ledger"
            lock_root.mkdir(mode=0o700)
            ledger_root.mkdir(mode=0o700)
            marker = lock_root / "unchanged"
            marker.write_bytes(b"before")
            with mock.patch.object(
                authority_deployment, "get_completion_authority",
                side_effect=authority_deployment.GenerationTerminationError("unavailable"),
            ):
                with self.assertRaises(AuthorityDeploymentError):
                    authority_deployment.publish_authority_execution_state(
                        lock_root=lock_root, ledger_roots=(ledger_root,), binding=binding
                    )
            self.assertEqual(marker.read_bytes(), b"before")
            self.assertEqual(tuple(ledger_root.iterdir()), ())

    def test_private_transaction_recovers_remaining_four_crash_windows_once(self) -> None:
        from tools.ghb_phase1b import execution_ledger, external_execution_lock

        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40, "source_digest": digest("2"),
            "runtime_digest": digest("3"), "schedule_digest": digest("4"),
            "ledger_header_digest": digest("5"),
        }
        for window in (
            "core-before-prepare", "prepare-before-final", "final-before-commit", "local-before-finalize"
        ):
            with self.subTest(window=window), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                state_root, authority_root = root / "state", root / "authority"
                state_root.mkdir(mode=0o700)
                authority_root.mkdir(mode=0o700)
                external_execution_lock.create_external_execution_lock(
                    source_digest=binding["source_digest"], runtime_digest=binding["runtime_digest"], root=state_root
                )
                execution_ledger.create_execution_ledger(
                    root=state_root, experiment_generation=binding["experiment_generation"],
                    authorization_phase="canary", schedule_slots=("canary",),
                    schedule_digest=binding["schedule_digest"], permit_digest=digest("6"),
                    generation_call_count_before_phase=0,
                )
                authority = authority_deployment._TestCompletionAuthority(authority_root)
                initial_head = authority.execution_anchor_current()["current_external_monotonic_head"]
                patches = []
                if window == "core-before-prepare":
                    patches.append(mock.patch.object(
                        authority, "execution_anchor_prepare",
                        side_effect=AuthorityDeploymentError("simulated-crash"),
                    ))
                elif window == "prepare-before-final":
                    real_prepare = authority.execution_anchor_prepare
                    called = False
                    def prepared_then_crash(*args):
                        nonlocal called
                        result = real_prepare(*args)
                        if not called:
                            called = True
                            raise AuthorityDeploymentError("simulated-crash")
                        return result
                    patches.append(mock.patch.object(authority, "execution_anchor_prepare", side_effect=prepared_then_crash))
                elif window == "final-before-commit":
                    patches.append(mock.patch.object(
                        authority, "execution_anchor_commit",
                        side_effect=AuthorityDeploymentError("simulated-crash"),
                    ))
                else:
                    real_write = authority_deployment._atomic_private_write
                    def local_then_crash(path: Path, payload: bytes) -> None:
                        if path.name == "journal.json" and b'"finalized":true' in payload:
                            raise AuthorityDeploymentError("simulated-crash")
                        real_write(path, payload)
                    patches.append(mock.patch.object(authority_deployment, "_atomic_private_write", side_effect=local_then_crash))
                with patches[0]:
                    with self.assertRaisesRegex(AuthorityDeploymentError, "simulated-crash"):
                        authority_deployment._publish_authority_execution_state_for_test(
                            lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                            authority=authority, allow_test_seam=True,
                        )
                recovered = authority_deployment._publish_authority_execution_state_for_test(
                    lock_root=state_root, ledger_roots=(state_root,), binding=binding,
                    authority=authority, allow_test_seam=True,
                )
                self.assertNotEqual(recovered["current_external_monotonic_head"], initial_head)
                events = [json.loads(line) for line in authority._ledger.path.read_text().splitlines()]
                self.assertEqual(sum(event["event"] == "execution_anchor_commit" for event in events), 1)

    def test_private_transaction_recovers_authority_commit_before_local_publish_byte_identically(self) -> None:
        from tools.ghb_phase1b import execution_ledger, external_execution_lock

        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40,
            "source_digest": digest("2"), "runtime_digest": digest("3"),
            "schedule_digest": digest("4"), "ledger_header_digest": digest("5"),
        }
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            lock_root, ledger_root, test_root = root / "lock", root / "ledger", root / "authority"
            for item in (lock_root, ledger_root, test_root):
                item.mkdir(mode=0o700)
            external_execution_lock.create_external_execution_lock(
                source_digest=binding["source_digest"], runtime_digest=binding["runtime_digest"], root=lock_root
            )
            execution_ledger.create_execution_ledger(
                root=ledger_root, experiment_generation=binding["experiment_generation"],
                authorization_phase="canary", schedule_slots=("canary",),
                schedule_digest=binding["schedule_digest"], permit_digest=digest("6"),
                generation_call_count_before_phase=0,
            )
            authority = authority_deployment._TestCompletionAuthority(test_root)
            real_write = authority_deployment._atomic_private_write
            crashed = False

            def crash_after_commit(path: Path, payload: bytes) -> None:
                nonlocal crashed
                if path == lock_root / "external-execution-lock.json" and not crashed:
                    crashed = True
                    raise AuthorityDeploymentError("simulated-crash-after-authority-commit")
                real_write(path, payload)

            with mock.patch.object(authority_deployment, "_atomic_private_write", side_effect=crash_after_commit):
                with self.assertRaisesRegex(AuthorityDeploymentError, "simulated-crash"):
                    authority_deployment._publish_authority_execution_state_for_test(
                        lock_root=lock_root, ledger_roots=(ledger_root,), binding=binding,
                        authority=authority, allow_test_seam=True,
                    )
            committed_head = authority.execution_anchor_current()["current_external_monotonic_head"]
            recovered = authority_deployment._publish_authority_execution_state_for_test(
                lock_root=lock_root, ledger_roots=(ledger_root,), binding=binding,
                authority=authority, allow_test_seam=True,
            )
            journal = lock_root / ".authority-execution-transition"
            self.assertEqual(
                (lock_root / "external-execution-lock.json").read_bytes(),
                (journal / "lock-after.bin").read_bytes(),
            )
            self.assertEqual(recovered["current_external_monotonic_head"], committed_head)
            self.assertEqual(recovered["current_external_monotonic_head"], authority.execution_anchor_current()["current_external_monotonic_head"])

    def test_private_initial_release_binds_raw_siblings_core_prepare_and_final_bytes(self) -> None:
        from tools.ghb_phase1b import execution_ledger, external_execution_lock

        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40,
            "source_digest": digest("2"),
            "runtime_digest": digest("3"),
            "schedule_digest": digest("4"),
            "ledger_header_digest": digest("5"),
        }
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            lock_root = root / "lock"
            ledger_root = root / "ledger"
            authority_root = root / "test-authority"
            for item in (lock_root, ledger_root, authority_root):
                item.mkdir(mode=0o700)
            external_execution_lock.create_external_execution_lock(
                source_digest=binding["source_digest"],
                runtime_digest=binding["runtime_digest"],
                root=lock_root,
            )
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=binding["experiment_generation"],
                authorization_phase="canary",
                schedule_slots=("canary",),
                schedule_digest=binding["schedule_digest"],
                permit_digest=digest("6"),
                generation_call_count_before_phase=0,
            )
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            state = authority_deployment._publish_authority_execution_state_for_test(
                lock_root=lock_root,
                ledger_roots=(ledger_root,),
                binding=binding,
                authority=authority,
                allow_test_seam=True,
            )
            self.assertIs(state["test_only"], True)
            journal = lock_root / ".authority-execution-transition"
            core = json.loads((journal / "proposed-after-core.json").read_text())
            candidate = json.loads((journal / "final-candidate.json").read_text())
            self.assertEqual(
                core["lock_before_bytes_digest"],
                "sha256:" + hashlib.sha256((journal / "lock-before.bin").read_bytes()).hexdigest(),
            )
            self.assertEqual(
                core["ledger_before_bytes_digest"],
                "sha256:" + hashlib.sha256((journal / "ledger-before.bin").read_bytes()).hexdigest(),
            )
            self.assertEqual(candidate["lock_before_bytes_digest"], core["lock_before_bytes_digest"])
            self.assertEqual(candidate["ledger_before_bytes_digest"], core["ledger_before_bytes_digest"])
            self.assertEqual(
                candidate["final_lock_bytes_digest"],
                "sha256:" + hashlib.sha256((journal / "lock-after.bin").read_bytes()).hexdigest(),
            )
            self.assertEqual(
                candidate["final_ledger_bytes_digest"],
                "sha256:" + hashlib.sha256((journal / "ledger-after.bin").read_bytes()).hexdigest(),
            )
            self.assertTrue(json.loads((journal / "journal.json").read_text())["finalized"])
            with self.assertRaises(AuthorityDeploymentError):
                authority_deployment.validate_authority_execution_state(state, expected_binding=binding)

            previous_head = state["current_external_monotonic_head"]
            for ordinal, kind in enumerate(
                ("reserve_attempt", "mark_invocation_started", "commit_attempt"), start=1
            ):
                transitioned = authority_deployment._commit_authority_transition_for_test(
                    lock_root=lock_root,
                    ledger_root=ledger_root,
                    binding=binding,
                    authority=authority,
                    transition_kind=kind,
                    attempt_ordinal=ordinal,
                    permit_digest=digest("6"),
                    evidence_root_digest=digest("7"),
                    receipt_digest=digest("8") if kind == "commit_attempt" else None,
                    allow_test_seam=True,
                )
                self.assertEqual(transitioned["previous_external_monotonic_head"], previous_head)
                self.assertNotEqual(transitioned["current_external_monotonic_head"], previous_head)
                previous_head = transitioned["current_external_monotonic_head"]
            closed = authority_deployment._commit_authority_transition_for_test(
                lock_root=lock_root,
                ledger_root=ledger_root,
                binding=binding,
                authority=authority,
                transition_kind="close_execution_phase",
                attempt_ordinal=None,
                permit_digest=None,
                evidence_root_digest=None,
                receipt_digest=None,
                allow_test_seam=True,
            )
            self.assertEqual(closed["previous_external_monotonic_head"], previous_head)

    def test_production_anchor_apis_are_mechanically_non_injectable(self) -> None:
        publish = inspect.signature(authority_deployment.publish_authority_execution_state)
        verify = inspect.signature(authority_deployment.verify_current_external_execution_anchor)
        self.assertEqual(tuple(publish.parameters), ("lock_root", "ledger_roots", "binding"))
        self.assertEqual(tuple(verify.parameters), ("lock_root", "ledger_root", "expected_binding"))
        forbidden = {"authority", "uid", "head", "transport", "callback", "verifier"}
        self.assertTrue(forbidden.isdisjoint(publish.parameters))
        self.assertTrue(forbidden.isdisjoint(verify.parameters))

    def test_active_state_candidate_is_closed_exact_and_test_only_is_production_denied(self) -> None:
        digest = lambda char: "sha256:" + char * 64
        binding = {
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "runtime_commit": "1" * 40,
            "source_digest": digest("2"),
            "runtime_digest": digest("3"),
            "lock_before_revision": 1,
            "lock_before_self_digest": digest("4"),
            "lock_after_revision": 2,
            "lock_after_self_digest": digest("5"),
            "schedule_digest": digest("6"),
            "ledger_header_digest": digest("7"),
            "authority_uid": os.getuid() + 1,
            "ledger_before_revision": 1,
            "ledger_before_self_digest": digest("8"),
            "ledger_after_revision": 2,
            "ledger_after_self_digest": digest("9"),
            "attempt_ordinal": None,
            "permit_digest": None,
            "evidence_root_digest": None,
            "receipt_digest": None,
            "previous_external_monotonic_head": digest("a"),
            "current_external_monotonic_head": digest("b"),
            "transition_kind": "initial-release",
            "state_revision": 1,
            "publication_status": "committed",
            "test_only": False,
        }
        candidate = authority_deployment.build_authority_execution_state_candidate(binding)
        self.assertEqual(
            authority_deployment.validate_authority_execution_state(candidate, expected_binding=binding),
            candidate,
        )
        with self.assertRaises(AuthorityDeploymentError):
            authority_deployment.validate_authority_execution_state(
                dict(candidate, test_only=True), expected_binding=dict(binding, test_only=True)
            )
        with self.assertRaises(AuthorityDeploymentError):
            authority_deployment.build_authority_execution_state_candidate(dict(binding, claimed_head=digest("c")))
        failed_commit = dict(
            binding,
            transition_kind="commit_attempt",
            attempt_ordinal=1,
            permit_digest=digest("c"),
            evidence_root_digest=digest("d"),
            receipt_digest=None,
        )
        self.assertEqual(
            authority_deployment.build_authority_execution_state_candidate(failed_commit)["receipt_digest"],
            None,
        )

    def test_dormant_state_has_no_active_anchor_and_private_seam_is_exactly_guarded(self) -> None:
        self.assertNotIn("_publish_authority_execution_state_for_test", authority_deployment.__all__)
        with self.assertRaises((AuthorityDeploymentError, TypeError)):
            authority_deployment._publish_authority_execution_state_for_test(
                lock_root=Path("/tmp/not-a-test-root"),
                ledger_roots=(),
                binding={},
                authority=object(),
                allow_test_seam=1,
            )

    def test_contract_round_trips_canonical_digest(self) -> None:
        value = _contract_mapping()
        contract = AuthorityDeploymentContract.from_mapping(value)
        self.assertEqual(contract.digest(), contract.as_mapping()["digest"])
        self.assertEqual(
            json.loads(contract.canonical_bytes().decode("utf-8")), contract.as_mapping()
        )

    def test_contract_rejects_secret_or_arbitrary_endpoint_fields(self) -> None:
        value = _contract_mapping()
        value["api_key"] = "secret"
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)

    def test_contract_rejects_same_service_and_client_identity(self) -> None:
        value = _contract_mapping()
        value["client_uid"] = value["service_uid"]
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)

    def test_contract_exposes_distinct_service_and_client_identities(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        self.assertEqual(contract.service_uid, 2000)
        self.assertEqual(contract.service_gid, 2000)
        self.assertEqual(contract.client_uid, 1000)
        self.assertEqual(contract.client_gid, 1000)
        self.assertEqual(contract.socket_access_gid, contract.client_gid)

    def test_contract_rejects_non_0660_socket_mode(self) -> None:
        value = _contract_mapping()
        value["socket_mode"] = "0600"
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)


class AuthorityDeploymentEvidenceTests(unittest.TestCase):
    def test_attach_external_attestation_uses_challenge_bound_service(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        contract = AuthorityDeploymentContract.from_mapping(contract_mapping)
        issued_at_utc, expires_at_utc = _fresh_attestation_window()
        challenge = {
            "challenge": "1" * 64,
            "issued_at_utc": issued_at_utc,
            "expires_at_utc": expires_at_utc,
            "ledger_head": "sha256:" + "e" * 64,
        }
        response = {
            **challenge,
            "signature": "f" * 64,
            "key_id": contract.key_id,
        }
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
        ) as authority_cls:
            authority_cls.return_value.attestation_challenge.return_value = challenge
            authority_cls.return_value.attest.return_value = response
            authority_cls.return_value.verify_attestation.return_value = {
                "attestation_ledger_head": challenge["ledger_head"]
            }
            result = attach_external_attestation(
                evidence,
                contract=contract,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )
        self.assertEqual(result["operator_attestation"]["challenge"], "1" * 64)
        authority_cls.return_value.attestation_challenge.assert_called_once()
        authority_cls.return_value.attest.assert_called_once()
        authority_cls.return_value.verify_attestation.assert_called_once()

    def test_trusted_binding_requires_external_attestation(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_binding(
                {"contract": contract_mapping, "evidence": evidence},
                require_pass=True,
                require_external_attestation=True,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )

    def test_attestation_payload_is_bound_to_source_and_runtime(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        evidence = dict(evidence)
        issued_at_utc, expires_at_utc = _fresh_attestation_window()
        evidence["operator_attestation"] = {
            "record_type": "stage-d-authority-attestation-v1",
            "schema_version": 1,
            "authority_id": contract_mapping["authority_id"],
            "algorithm": contract_mapping["algorithm"],
            "key_id": contract_mapping["key_id"],
            "contract_digest": contract_mapping["digest"],
            "evidence_body_digest": "sha256:" + "d" * 64,
            "source_digest": "sha256:" + "c" * 64,
            "runtime_commit": "1" * 40,
            "issued_at_utc": issued_at_utc,
            "expires_at_utc": expires_at_utc,
            "ledger_head": "sha256:" + "e" * 64,
            "challenge": "1" * 64,
            "signature": "f" * 64,
        }
        evidence_body = {
            key: value for key, value in evidence.items()
            if key not in {"digest", "operator_attestation"}
        }
        evidence["operator_attestation"]["evidence_body_digest"] = (
            "sha256:" + hashlib.sha256(
                json.dumps(evidence_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
        )
        evidence["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: value for key, value in evidence.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
        ) as authority_cls:
            authority_cls.return_value.verify_attestation.return_value = {
                "ledger_head": "sha256:" + "e" * 64,
                "key_id": contract_mapping["key_id"],
            }
            result = verify_authority_deployment_binding(
                {"contract": contract_mapping, "evidence": evidence},
                require_pass=True,
                require_external_attestation=True,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )
        self.assertEqual(result["status"], "pass")
        authority_cls.assert_called_once()
        authority_cls.return_value.verify_attestation.assert_called_once()

    def test_observation_leaf_rejects_boolean_only_evidence(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_observation_leaf(
                name="probe",
                outcome="pass",
                source="live-authority",
                evidence={"kind": "probe", "observed": True},
            )

    def test_observation_leaf_requires_typed_raw_facts_for_pass(self) -> None:
        evidence = {
            "kind": "probe",
            "observed": True,
            "execution_id": "probe-12345678",
            "captured_by": "authority-probe-host",
            "fact_record_type": "stage-d-authority-raw-fact-v1",
            "facts": {"reason_code": "claimed"},
            "fact_digest": "sha256:" + "0" * 64,
        }
        with self.assertRaises(AuthorityDeploymentError):
            build_observation_leaf(
                name="probe", outcome="pass", source="live-authority", evidence=evidence
            )

    def test_incomplete_rejection_matrix_is_blocked(self) -> None:
        matrix = evaluate_rejection_matrix({"wrong_service_uid": "pass"})
        self.assertEqual(matrix["status"], "blocked")
        self.assertIn("wrong_key_pin", matrix["missing"])

    def test_bare_rejection_statuses_cannot_pass(self) -> None:
        required = {
            "wrong_service_uid",
            "wrong_socket_access_gid",
            "wrong_client_uid",
            "wrong_client_gid",
            "wrong_key_pin",
            "writable_pin",
            "socket_mode_not_0660",
            "replaceable_parent",
            "ledger_chain_drift",
            "restart_replay",
        }
        matrix = evaluate_rejection_matrix({name: "pass" for name in required})
        self.assertEqual(matrix["status"], "blocked")
        self.assertNotEqual(matrix["missing"], [])

    def test_probe_missing_socket_is_blocked_without_provider_fields(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "contract.json"
            path.write_bytes(contract.canonical_bytes())
            result = run_authority_deployment_probe(contract)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["credentials_read"])
        self.assertEqual(result["redaction_status"], "pass")
        self.assertNotIn("secret", json.dumps(result))

    def test_live_probe_separates_service_and_client_identity_pins(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        fake = mock.Mock()
        fake.probe_details.side_effect = [
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "1" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "3" * 64},
        ]
        fake.prepare.side_effect = ["commit-token", "abort-token"]
        fake.commit.return_value = "signature"
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority",
            return_value=fake,
        ) as authority_cls:
            result = run_authority_deployment_probe(contract)
        authority_cls.assert_called_once_with(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        self.assertEqual(result["status"], "blocked")

    def test_live_probe_uses_socket_ledger_heads_not_private_ledger_file(self) -> None:
        fake = mock.Mock()
        fake.probe_details.side_effect = [
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "1" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "3" * 64},
        ]
        fake.prepare.side_effect = ["commit-token", "abort-token"]
        fake.commit.return_value = "signature"
        with tempfile.TemporaryDirectory() as raw:
            socket_path = Path(raw) / "authority.sock"
            import socket

            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(socket_path))
            mapping = _contract_mapping()
            mapping["socket_path"] = str(socket_path)
            contract = AuthorityDeploymentContract.from_mapping(mapping)
            with mock.patch(
                "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority",
                return_value=fake,
            ), mock.patch(
                "tools.ghb_phase1b.authority_deployment._file_digest",
                side_effect=AssertionError("private ledger file must not be read"),
                create=True,
            ):
                result = run_authority_deployment_probe(
                    contract, raw_fact_root=Path(raw)
                )
            server.close()

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(
            result["steps"]["prepare_commit_verify"]["evidence"]["facts"]["ledger_before_digest"],
            "sha256:" + "1" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_commit_verify"]["evidence"]["facts"]["ledger_after_digest"],
            "sha256:" + "2" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_abort"]["evidence"]["facts"]["ledger_before_digest"],
            "sha256:" + "2" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_abort"]["evidence"]["facts"]["ledger_after_digest"],
            "sha256:" + "3" * 64,
        )

    def test_probe_result_rejects_bare_status_strings(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_authority_probe_result(
                contract_digest="sha256:" + "b" * 64,
                observed_external_process=True,
                steps={
                    "probe": "pass",
                    "prepare_commit_verify": "pass",
                    "prepare_abort": "pass",
                    "restart_replay": "pass",
                },
                rejection_matrix={},
            )

    def test_probe_result_requires_immutable_observation_leaves(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_authority_probe_result(
                contract_digest="sha256:" + "b" * 64,
                observed_external_process=True,
                steps={},
                rejection_matrix={},
            )

    def test_verifier_rejects_status_only_forgery(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        result = run_authority_deployment_probe(contract)
        forged = dict(result)
        forged["status"] = "pass"
        forged["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: value for key, value in forged.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_evidence(forged)

    def test_verifier_accepts_tracked_blocked_evidence_shape(self) -> None:
        path = (
            Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-authority-deployment-evidence.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(verify_authority_deployment_evidence(value), value)

    def test_verifier_rejects_missing_optional_attestation_field(self) -> None:
        path = (
            Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-authority-deployment-evidence.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        forged = dict(value)
        forged.pop("operator_attestation", None)
        forged["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: item for key, item in forged.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_evidence(forged)

    def test_binding_rejects_blocked_bundle_when_pass_is_required(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        evidence = run_authority_deployment_probe(contract)
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_binding(
                {"contract": contract.as_mapping(), "evidence": evidence}
            )
        result = verify_authority_deployment_binding(
            {"contract": contract.as_mapping(), "evidence": evidence},
            require_pass=False,
        )
        self.assertEqual(result["status"], "blocked")

    def test_operator_observation_can_close_only_restart_and_rejection_evidence(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        base = run_authority_deployment_probe(contract)
        observation = {
            "restart_replay": "pass",
            "rejection_matrix": {},
        }
        with self.assertRaises(AuthorityDeploymentError):
            merge_operator_observation(base, observation)

    def test_rejection_matrix_with_unattempted_cases_cannot_pass(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        base = run_authority_deployment_probe(contract)
        with tempfile.TemporaryDirectory() as raw:
            raw_root = Path(raw)
            matrix = {}
            for case in (
                "wrong_service_uid", "wrong_socket_access_gid", "wrong_client_uid",
                "wrong_client_gid", "wrong_key_pin", "writable_pin",
                "socket_mode_not_0660", "replaceable_parent", "ledger_chain_drift",
                "restart_replay",
            ):
                facts = {
                    "case": case,
                    "request_digest": "sha256:" + "b" * 64,
                    "reason_code": "rejected",
                    "attempted": False,
                    "accepted": False,
                }
                evidence = {
                    "kind": f"test-{case}",
                    "observed": True,
                    "execution_id": "operator-test-0001",
                    "captured_by": "operator-verifier",
                    "fact_record_type": "stage-d-authority-raw-fact-v1",
                    "facts": facts,
                    "fact_digest": "sha256:" + hashlib.sha256(
                        json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()
                    ).hexdigest(),
                }
                raw_body = {
                    "record_type": "stage-d-authority-raw-fact-v1",
                    "name": case,
                    "execution_id": "operator-test-0001",
                    "captured_by": "operator-verifier",
                    "facts": facts,
                }
                raw_digest = "sha256:" + hashlib.sha256(
                    json.dumps(raw_body, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest()
                path = raw_root / f"{case}.json"
                path.write_text(
                    json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":")),
                    encoding="utf-8",
                )
                evidence["raw_fact_path"] = str(path)
                evidence["raw_fact_digest"] = raw_digest
                matrix[case] = build_observation_leaf(
                    name=case,
                    outcome="pass",
                    source="operator-observed",
                    evidence=evidence,
                    rejection=True,
                )
            result = evaluate_rejection_matrix(matrix)
        self.assertEqual(result["status"], "blocked")

    def test_operator_restart_observation_can_close_a_passing_probe(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        contract = AuthorityDeploymentContract.from_mapping(contract_mapping)
        original = evidence["steps"]["restart_replay"]
        facts = dict(original["evidence"]["facts"])
        execution_id = str(original["evidence"]["execution_id"])
        with tempfile.TemporaryDirectory() as raw:
            raw_path = Path(raw) / "restart-replay.json"
            raw_body = {
                "record_type": "stage-d-authority-raw-fact-v1",
                "name": "restart_replay",
                "execution_id": execution_id,
                "captured_by": "operator-verifier",
                "facts": facts,
            }
            raw_digest = "sha256:" + hashlib.sha256(
                json.dumps(raw_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            raw_path.write_text(
                json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            operator_evidence = {
                "kind": "operator-restart-replay",
                "observed": True,
                "execution_id": execution_id,
                "captured_by": "operator-verifier",
                "fact_record_type": "stage-d-authority-raw-fact-v1",
                "facts": facts,
                "fact_digest": "sha256:" + hashlib.sha256(
                    json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                "raw_fact_path": str(raw_path),
                "raw_fact_digest": raw_digest,
            }
            operator_leaf = build_observation_leaf(
                name="restart_replay",
                outcome="pass",
                source="operator-observed",
                evidence=operator_evidence,
            )
            observation = {
                "restart_replay": operator_leaf,
                "rejection_matrix": evidence["rejection_matrix"]["observed"],
            }
            merged = merge_operator_observation(
                evidence,
                observation,
                contract=contract,
            )
        self.assertEqual(merged["status"], "pass")


if __name__ == "__main__":
    unittest.main()
