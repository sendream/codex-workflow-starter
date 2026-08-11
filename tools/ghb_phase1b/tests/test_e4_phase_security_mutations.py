from __future__ import annotations

import copy
import hashlib
import importlib
import json
import os
import stat
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from unittest import mock

from tools.ghb_phase1b import (
    auth_route,
    authorization,
    coordinator,
    decision_contract,
    execution_ledger,
    external_execution_lock,
    live_boundary,
    manifest as manifest_module,
    materials,
    operator_risk_acceptance as risk_module,
    schedule as schedule_module,
    transport_canary,
)
from tools.ghb_phase1b.authorization import dormant_e4_packet_self_digest
from tools.ghb_phase1b.decision_contract import decision_contract_self_digest
from tools.ghb_phase1b.egress_receipt import (
    EGRESS_RECEIPT_V3_RECORD_TYPE,
    EgressAttemptBindingV3,
    EgressReceiptError,
    egress_receipt_self_digest,
    validate_egress_receipt_v3,
)
from tools.ghb_phase1b.live_boundary import (
    LiveBoundaryError,
    authorize_live_run,
    validate_dormant_e4_boundary,
)
from tools.ghb_phase1b.manifest import dormant_e4_manifest_self_digest
from tools.ghb_phase1b.operator_risk_acceptance import (
    operator_risk_acceptance_self_digest,
)
from tools.ghb_phase1b.tests.test_authorization_packet import (
    DORMANT_E4_VERIFICATION_TIME,
    _canonical_digest,
    _dormant_packet_case,
)
from tools.ghb_phase1b.tests.test_egress_receipt_v3 import _counters, _limits as receipt_limits
from tools.ghb_phase1b.tests.test_readiness_manifest import (
    _manifest as historical_readiness_manifest,
)
from tools.ghb_phase1b.tests.test_route_readiness import (
    _historical_e3_readiness,
)
from tools.ghb_phase1b.tests.test_formal_hard_deny import (
    coordinator_manifest,
    formal_packet,
    formal_permit,
)
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError
from tools.ghb_phase1b.trial_evidence import (
    TrialEvidenceError,
    allocate_trial_evidence_root,
)


E3 = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


class _BehaviorString(str):
    def __new__(cls, value: str):
        result = super().__new__(cls, value)
        result.callback_count = 0
        return result

    def __eq__(self, other: object) -> bool:
        self.callback_count += 1
        return super().__eq__(other)

    def __ne__(self, other: object) -> bool:
        self.callback_count += 1
        return super().__ne__(other)

    def __hash__(self) -> int:
        self.callback_count += 1
        return super().__hash__()


def _resign_packet(packet: dict[str, object]) -> str:
    packet["authorization_scope_digest"] = authorization.dormant_e4_authorization_scope_digest(
        packet
    )
    packet["self_digest"] = dormant_e4_packet_self_digest(packet)
    return str(packet["authorization_scope_digest"])


def _resign_manifest(manifest: dict[str, object]) -> None:
    manifest["self_digest"] = dormant_e4_manifest_self_digest(manifest)


def _receipt_binding() -> EgressAttemptBindingV3:
    return EgressAttemptBindingV3(
        experiment_generation=E4,
        authorization_id="screen-authorization",
        authorization_scope_digest="sha256:" + "a" * 64,
        single_use_nonce_digest="sha256:" + "b" * 64,
        boundary_digest="sha256:" + "c" * 64,
        auth_route_contract_digest="sha256:" + "d" * 64,
        authorization_phase="screen",
        trial_id_digest="sha256:" + "e" * 64,
        call_index=1,
        schedule_digest="sha256:" + "f" * 64,
        ledger_attempt_ordinal=7,
        evidence_root_digest="sha256:" + "1" * 64,
        reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
    )


def _receipt(binding: EgressAttemptBindingV3) -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": EGRESS_RECEIPT_V3_RECORD_TYPE,
        "schema_version": 3,
        "guard_id": "stage-d-chatgpt-egress-guard-v2",
        "guard_instance_id": "sha256:" + "2" * 64,
        "experiment_generation": binding.experiment_generation,
        "authorization_id": binding.authorization_id,
        "authorization_scope_digest": binding.authorization_scope_digest,
        "single_use_nonce_digest": binding.single_use_nonce_digest,
        "boundary_digest": binding.boundary_digest,
        "auth_route_contract_digest": binding.auth_route_contract_digest,
        "authorization_phase": binding.authorization_phase,
        "trial_id_digest": binding.trial_id_digest,
        "call_index": binding.call_index,
        "schedule_digest": binding.schedule_digest,
        "ledger_attempt_ordinal": binding.ledger_attempt_ordinal,
        "evidence_root_digest": binding.evidence_root_digest,
        "reserved_generation_phase_ledger_digest": (
            binding.reserved_generation_phase_ledger_digest
        ),
        "policy_digest": "sha256:" + "3" * 64,
        "state": "closed",
        "limits": receipt_limits(),
        "counters": _counters(),
        "self_digest": "",
    }
    value["self_digest"] = egress_receipt_self_digest(value)
    return value


class E4PhaseSecurityMutationTests(unittest.TestCase):
    def test_historical_issuer_uses_exact_validator_under_public_alias_poison(self) -> None:
        class _ReachedExactValidator(Exception):
            pass

        historical = getattr(
            authorization, "validate_historical_e3_authorization_packet_v1", None
        )
        self.assertTrue(callable(historical), "missing exact historical authorization API")
        with mock.patch.object(
            authorization,
            "assert_generation_execution_allowed",
            return_value=None,
        ), mock.patch.object(
            authorization,
            "validate_authorization_packet",
            side_effect=AssertionError("issuer called mutable public validator"),
        ), mock.patch.object(
            authorization,
            "validate_historical_e3_authorization_packet_v1",
            side_effect=_ReachedExactValidator,
        ), self.assertRaises(_ReachedExactValidator):
            authorization.issue_authorization_packet(
                {"experiment_generation": "synthetic-unlocked-control"}
            )

    def setUp(self) -> None:
        def reserve_for_legacy_mutation_test(**values):
            return execution_ledger._reserve_attempt_for_test(
                **values, allow_test_seam=True
            )

        patcher = mock.patch.object(
            execution_ledger, "reserve_attempt", side_effect=reserve_for_legacy_mutation_test
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_full_v2_continuation_crash_reuses_saved_candidate_and_head(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()
        prefixes = (
            "continuation-before-persisted",
            "continuation-authority-prepared",
            "continuation-candidate-persisted",
            "continuation-authority-committed",
            "continuation-lock-published",
        )

        for prefix in prefixes:
            with self.subTest(prefix=prefix):
                def exercise(release, authority, fixed_root, *, _prefix=prefix):
                    release()
                    canary = execution_ledger.load_execution_ledger(
                        root=fixed_root,
                        experiment_generation=E4,
                        authorization_phase="canary",
                    )
                    active = json.loads(
                        (fixed_root / "authority-execution-state.json").read_text(
                            encoding="utf-8"
                        )
                    )
                    with mock.patch.object(
                        completion_authority_service,
                        "_utc_now",
                        return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
                    ):
                        permit = authority_deployment._issue_e4_phase_permit_for_test(
                            authority_contract_digest="sha256:" + "1" * 64,
                            authority_current_head=active["current_external_monotonic_head"],
                            authorization_phase="canary",
                            authorization_record_digest="sha256:" + "2" * 64,
                            expires_at_utc="2026-08-10T00:15:00Z",
                            experiment_generation=E4,
                            host_binding_digest="sha256:" + "3" * 64,
                            ledger_header_digest=active["canary_ledger_header_digest"],
                            schedule_digest=canary["schedule_digest"],
                            authority=authority,
                            allow_test_seam=True,
                        )
                    with mock.patch.object(
                        completion_authority_service,
                        "_utc_now",
                        return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
                    ):
                        execution_ledger._reserve_first_e4_attempt_for_test(
                            phase_permit=permit,
                            lock_root=fixed_root,
                            ledger_root=fixed_root,
                            slot_id=canary["schedule_slots"][0],
                            evidence_root_digest="sha256:" + "4" * 64,
                            authority=authority,
                            allow_test_seam=True,
                        )
                    prepare_before = authority.prepare_calls
                    commit_before = authority.commit_calls
                    heads_before = authority.distinct_reserved_heads

                    def owner(**values):
                        return authority_deployment._commit_e4_dual_ledger_transition_for_test(
                            **values, authority=authority, allow_test_seam=True
                        )

                    def invoke() -> dict[str, object]:
                        return execution_ledger.mark_invocation_started(
                            root=fixed_root,
                            experiment_generation=E4,
                            authorization_phase="canary",
                            attempt_ordinal=1,
                        )

                    def crash(label: str) -> None:
                        if label == _prefix:
                            raise RuntimeError(label)

                    with mock.patch.object(
                        authority_deployment,
                        "_commit_e4_dual_ledger_transition",
                        side_effect=owner,
                    ):
                        with mock.patch.object(
                            authority_deployment,
                            "_e4_dual_continuation_failpoint",
                            side_effect=crash,
                            create=True,
                        ), self.assertRaisesRegex(RuntimeError, _prefix):
                            invoke()
                        journal = fixed_root / ".e4-dual-ledger-transition"
                        saved_candidate = (
                            (journal / "final-candidate.json").read_bytes()
                            if (journal / "final-candidate.json").exists()
                            else None
                        )
                        invoke()
                        final_candidate = (journal / "final-candidate.json").read_bytes()
                        if saved_candidate is not None:
                            self.assertEqual(final_candidate, saved_candidate)
                        candidate = json.loads(final_candidate.decode("utf-8"))
                        current = authority.execution_anchor_current()
                        self.assertEqual(
                            current["current_external_monotonic_head"],
                            candidate["reserved_next_head"],
                        )
                        self.assertEqual(
                            current["candidate_digest"], candidate["candidate_digest"]
                        )
                        self.assertEqual(authority.prepare_calls - prepare_before, 1)
                        self.assertEqual(authority.commit_calls - commit_before, 1)
                        self.assertEqual(authority.distinct_reserved_heads - heads_before, 1)

                fixture.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

    def test_full_v2_first_reservation_marker_retry_fsyncs_directory_before_commit(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()

        def exercise(release, authority, fixed_root):
            release()
            canary = execution_ledger.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            active = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            previous_head = active["current_external_monotonic_head"]
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=previous_head,
                    authorization_phase="canary",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest=active["canary_ledger_header_digest"],
                    schedule_digest=canary["schedule_digest"],
                    authority=authority,
                    allow_test_seam=True,
                )

            def reserve() -> dict[str, object]:
                return coordinator._reserve_e4_first_attempt_for_test(
                    phase_permit=permit,
                    lock_root=fixed_root,
                    ledger_root=fixed_root,
                    slot_id=canary["schedule_slots"][0],
                    evidence_root_digest="sha256:" + "4" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )

            def crash(label: str) -> None:
                if label == "marker-linked":
                    raise RuntimeError(label)

            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                execution_ledger,
                "_e4_first_reservation_failpoint",
                side_effect=crash,
            ), self.assertRaisesRegex(RuntimeError, "marker-linked"):
                reserve()
            namespace = execution_ledger._namespace(E4, "canary")
            marker_path = fixed_root / (
                namespace + ".phase-permit-consume-marker.v1.json"
            )
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            journal_path = fixed_root / ".e4-dual-ledger-transition" / "journal.json"
            linked = json.loads(journal_path.read_text(encoding="utf-8"))
            self.assertEqual(linked["journal_state"], "permit-marker-linked")
            self.assertIs(linked["publication_bitmap"]["permit_marker"], False)
            self.assertEqual(
                set(marker),
                {
                    "authority_expected_previous_head", "authority_prepare_record_digest",
                    "authority_reserved_next_head", "core_digest",
                    "first_reservation_intent_digest", "issue_event_digest",
                    "permit_digest", "permit_envelope_bytes_digest", "record_type",
                    "schema_version", "self_digest", "single_use_nonce_digest", "status",
                },
            )
            self.assertEqual(marker["record_type"], "stage_d_e4_phase_permit_consume_marker_v1")
            self.assertEqual(marker["schema_version"], 1)
            self.assertEqual(marker["authority_expected_previous_head"], previous_head)
            self.assertEqual(marker["authority_reserved_next_head"], linked["authority_reserved_next_head"])
            self.assertEqual(marker["authority_prepare_record_digest"], linked["authority_prepare_record_digest"])
            self.assertEqual(marker["core_digest"], linked["core_digest"])
            self.assertEqual(marker["permit_digest"], permit._permit_digest)
            self.assertEqual(marker["issue_event_digest"], permit._snapshot["envelope"]["issue_event_digest"])
            marker_body = dict(marker)
            marker_digest = marker_body.pop("self_digest")
            self.assertEqual(
                marker_digest,
                "sha256:" + hashlib.sha256(
                    json.dumps(marker_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ).hexdigest(),
            )

            fsync_events: list[str] = []
            commit_snapshots: list[dict[str, object]] = []
            real_fsync = os.fsync
            real_commit = authority.execution_anchor_commit

            def record_fsync(fd: int) -> None:
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    fsync_events.append("directory-fsynced")
                real_fsync(fd)

            def commit_after_marker(*args, **kwargs):
                snapshot = json.loads(journal_path.read_text(encoding="utf-8"))
                commit_snapshots.append(snapshot)
                self.assertIn("directory-fsynced", fsync_events)
                self.assertEqual(snapshot["journal_state"], "permit-consumed")
                self.assertIs(snapshot["publication_bitmap"]["permit_marker"], True)
                return real_commit(*args, **kwargs)

            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                execution_ledger.os, "fsync", side_effect=record_fsync
            ), mock.patch.object(
                authority, "execution_anchor_commit", side_effect=commit_after_marker
            ):
                reserve()
            self.assertEqual(len(commit_snapshots), 1)

        fixture.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            exercise=exercise,
        )

    def test_full_v2_candidate_is_last_after_sibling_and_every_prefix_recovers(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()
        final_siblings = (
            "lock-after.bin",
            "active-state-after.bin",
            "canary-header-after.bin",
            "canary-snapshot-after.bin",
            "canary-history-after.bin",
            "canary-head-after.bin",
            "screen-header-after.bin",
            "screen-snapshot-after.bin",
            "screen-history-after.bin",
            "screen-head-after.bin",
            "permit-marker-after.bin",
        )

        for target in final_siblings:
            with self.subTest(durable_prefix=target):
                def exercise(release, authority, fixed_root, *, _target=target):
                    release()
                    canary = execution_ledger.load_execution_ledger(
                        root=fixed_root,
                        experiment_generation=E4,
                        authorization_phase="canary",
                    )
                    active = json.loads(
                        (fixed_root / "authority-execution-state.json").read_text(
                            encoding="utf-8"
                        )
                    )
                    with mock.patch.object(
                        completion_authority_service,
                        "_utc_now",
                        return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
                    ):
                        permit = authority_deployment._issue_e4_phase_permit_for_test(
                            authority_contract_digest="sha256:" + "1" * 64,
                            authority_current_head=active[
                                "current_external_monotonic_head"
                            ],
                            authorization_phase="canary",
                            authorization_record_digest="sha256:" + "2" * 64,
                            expires_at_utc="2026-08-10T00:15:00Z",
                            experiment_generation=E4,
                            host_binding_digest="sha256:" + "3" * 64,
                            ledger_header_digest=active[
                                "canary_ledger_header_digest"
                            ],
                            schedule_digest=canary["schedule_digest"],
                            authority=authority,
                            allow_test_seam=True,
                        )

                    def reserve() -> dict[str, object]:
                        with mock.patch.object(
                            completion_authority_service,
                            "_utc_now",
                            return_value=datetime(
                                2026, 8, 10, 0, 10, tzinfo=timezone.utc
                            ),
                        ):
                            return execution_ledger._reserve_first_e4_attempt_for_test(
                                phase_permit=permit,
                                lock_root=fixed_root,
                                ledger_root=fixed_root,
                                slot_id=canary["schedule_slots"][0],
                                evidence_root_digest="sha256:" + "4" * 64,
                                authority=authority,
                                allow_test_seam=True,
                            )

                    real_write = authority_deployment._atomic_private_write

                    def crash_after_sibling(path: object, payload: bytes) -> None:
                        real_write(path, payload)
                        if (
                            type(path)
                            is authority_deployment._Task12DescriptorPath
                            and path.name == _target
                        ):
                            raise RuntimeError(_target)

                    prepare_before = authority.prepare_calls
                    commit_before = authority.commit_calls
                    heads_before = authority.distinct_reserved_heads
                    with mock.patch.object(
                        authority_deployment,
                        "_atomic_private_write",
                        side_effect=crash_after_sibling,
                    ), self.assertRaisesRegex(RuntimeError, _target):
                        reserve()
                    journal = fixed_root / ".e4-dual-ledger-transition"
                    core_before = (journal / "core.json").read_bytes()
                    prepare_before_bytes = (journal / "prepare-record.json").read_bytes()
                    candidate_path = journal / "final-candidate.json"
                    candidate_was_persisted = candidate_path.exists()
                    candidate_before = (
                        candidate_path.read_bytes()
                        if candidate_was_persisted
                        else None
                    )
                    status_before = json.loads(
                        (journal / "journal.json").read_text(encoding="utf-8")
                    )
                    recovery_error: Exception | None = None
                    try:
                        reserve()
                    except Exception as error:  # behavior is asserted below
                        recovery_error = error
                    candidate_after = (
                        candidate_path.read_bytes() if candidate_path.exists() else None
                    )
                    self.assertFalse(
                        candidate_was_persisted,
                        f"candidate completed before {_target} prefix recovery boundary",
                    )
                    self.assertIsNone(status_before["candidate_digest"])
                    self.assertIsNone(recovery_error)
                    self.assertIsNotNone(candidate_after)
                    if candidate_before is not None:
                        self.assertEqual(candidate_after, candidate_before)
                    self.assertEqual((journal / "core.json").read_bytes(), core_before)
                    self.assertEqual(
                        (journal / "prepare-record.json").read_bytes(),
                        prepare_before_bytes,
                    )
                    self.assertLessEqual(authority.prepare_calls - prepare_before, 1)
                    self.assertLessEqual(authority.commit_calls - commit_before, 1)
                    self.assertLessEqual(
                        authority.distinct_reserved_heads - heads_before, 1
                    )
                    candidate = json.loads(candidate_after.decode("utf-8"))
                    current = authority.execution_anchor_current()
                    self.assertEqual(
                        current["current_external_monotonic_head"],
                        candidate["reserved_next_head"],
                    )
                    self.assertEqual(
                        current["candidate_digest"], candidate["candidate_digest"]
                    )
                    for sibling in final_siblings:
                        self.assertTrue((journal / sibling).is_file(), sibling)

                fixture.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

    def test_full_v2_continuation_journal_uses_exact_design_state_vocabulary(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()
        common = [
            "journal-created",
            "ledgers-created",
            "before-persisted",
            "prepare-attempted",
            "authority-prepared",
            "candidate-persisted",
        ]
        marker = [
            "permit-marker-planned",
            "permit-marker-temp-created",
            "permit-marker-bytes-fsynced",
            "permit-marker-linked",
            "marker-directory-fsynced",
            "permit-consumed",
        ]
        publication = [
            "authority-committed",
            "lock-published",
            "canary-published",
            "screen-verified-or-published",
            "active-state-published",
            "finalized",
        ]

        def exercise(release, authority, fixed_root):
            release()
            canary = execution_ledger.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            active = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=active["current_external_monotonic_head"],
                    authorization_phase="canary",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest=active["canary_ledger_header_digest"],
                    schedule_digest=canary["schedule_digest"],
                    authority=authority,
                    allow_test_seam=True,
                )
            real_write = authority_deployment._write_initial_journal

            def collect(states: list[str]):
                def record(path: Path, value: dict[str, object]) -> None:
                    states.append(str(value["journal_state"]))
                    real_write(path, value)
                return record

            first_states: list[str] = []
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                authority_deployment,
                "_write_initial_journal",
                side_effect=collect(first_states),
            ):
                execution_ledger._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=fixed_root,
                    ledger_root=fixed_root,
                    slot_id=canary["schedule_slots"][0],
                    evidence_root_digest="sha256:" + "4" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )
            self.assertEqual(first_states, common + marker + publication)

            def owner(**values):
                return authority_deployment._commit_e4_dual_ledger_transition_for_test(
                    **values, authority=authority, allow_test_seam=True
                )

            continuation_states: list[str] = []
            with mock.patch.object(
                authority_deployment,
                "_commit_e4_dual_ledger_transition",
                side_effect=owner,
            ), mock.patch.object(
                authority_deployment,
                "_write_initial_journal",
                side_effect=collect(continuation_states),
            ):
                execution_ledger.mark_invocation_started(
                    root=fixed_root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                    attempt_ordinal=1,
                )
            self.assertEqual(continuation_states, common + publication)
            self.assertTrue(set(continuation_states).isdisjoint(marker))

        fixture.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            exercise=exercise,
        )

    def test_full_v2_retry_preserves_monotonic_state_and_rejects_journal_drift(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()
        vocabulary = (
            "journal-created",
            "ledgers-created",
            "before-persisted",
            "prepare-attempted",
            "authority-prepared",
            "candidate-persisted",
            "permit-marker-planned",
            "permit-marker-temp-created",
            "permit-marker-bytes-fsynced",
            "permit-marker-linked",
            "marker-directory-fsynced",
            "permit-consumed",
            "authority-committed",
            "lock-published",
            "canary-published",
            "screen-verified-or-published",
            "active-state-published",
            "finalized",
        )
        order = {state: index for index, state in enumerate(vocabulary)}
        retry_states = (
            "candidate-persisted",
            "permit-marker-linked",
            "marker-directory-fsynced",
            "permit-consumed",
            "authority-committed",
            "lock-published",
            "canary-published",
            "screen-verified-or-published",
            "active-state-published",
        )

        def issue_permit(authority, fixed_root):
            canary = execution_ledger.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            active = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=active["current_external_monotonic_head"],
                    authorization_phase="canary",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest=active["canary_ledger_header_digest"],
                    schedule_digest=canary["schedule_digest"],
                    authority=authority,
                    allow_test_seam=True,
                )
            return canary, permit

        def first_reserve(canary, permit, authority, fixed_root):
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ):
                return execution_ledger._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=fixed_root,
                    ledger_root=fixed_root,
                    slot_id=canary["schedule_slots"][0],
                    evidence_root_digest="sha256:" + "4" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )

        for crash_state in retry_states:
            with self.subTest(monotonic_retry=crash_state):
                def exercise(release, authority, fixed_root, *, _state=crash_state):
                    release()
                    canary, permit = issue_permit(authority, fixed_root)
                    journal = fixed_root / ".e4-dual-ledger-transition"
                    journal_path = journal / "journal.json"
                    real_owner = (
                        authority_deployment._commit_e4_dual_ledger_transition_for_test
                    )
                    real_write = authority_deployment._write_initial_journal
                    captured: dict[str, object] = {}
                    saved_pending: dict[str, object] = {}

                    def capture_owner(**values):
                        captured.update(values)
                        saved_pending.update(
                            copy.deepcopy(
                                authority_deployment._E4_PENDING_LEDGER_AFTER.get()
                            )
                        )
                        return real_owner(**values)

                    def crash(path: Path, value: dict[str, object]) -> None:
                        real_write(path, value)
                        if value["journal_state"] == _state:
                            raise RuntimeError(_state)

                    prepare_before = authority.prepare_calls
                    commit_before = authority.commit_calls
                    with mock.patch.object(
                        authority_deployment,
                        "_commit_e4_dual_ledger_transition_for_test",
                        side_effect=capture_owner,
                    ), mock.patch.object(
                        authority_deployment,
                        "_write_initial_journal",
                        side_effect=crash,
                    ), self.assertRaisesRegex(RuntimeError, _state):
                        first_reserve(canary, permit, authority, fixed_root)
                    crashed = json.loads(journal_path.read_text(encoding="utf-8"))
                    candidate_bytes = (journal / "final-candidate.json").read_bytes()
                    candidate = json.loads(candidate_bytes.decode("utf-8"))
                    self.assertEqual(crashed["journal_state"], _state)
                    self.assertEqual(
                        crashed["candidate_digest"], candidate["candidate_digest"]
                    )
                    observed: list[str] = []
                    commit_states: list[str] = []

                    def record(path: Path, value: dict[str, object]) -> None:
                        observed.append(str(value["journal_state"]))
                        real_write(path, value)

                    real_commit = authority.execution_anchor_commit

                    def commit_with_state(*args, **kwargs):
                        commit_states.append(
                            json.loads(journal_path.read_text(encoding="utf-8"))[
                                "journal_state"
                            ]
                        )
                        return real_commit(*args, **kwargs)

                    token = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
                        saved_pending
                    )
                    try:
                        with mock.patch.object(
                            authority_deployment,
                            "_write_initial_journal",
                            side_effect=record,
                        ), mock.patch.object(
                            authority,
                            "execution_anchor_commit",
                            side_effect=commit_with_state,
                        ), mock.patch.object(
                            completion_authority_service,
                            "_utc_now",
                            return_value=datetime(
                                2026, 8, 10, 0, 10, tzinfo=timezone.utc
                            ),
                        ):
                            real_owner(**captured)
                    finally:
                        authority_deployment._E4_PENDING_LEDGER_AFTER.reset(token)
                    self.assertTrue(
                        all(order[state] >= order[_state] for state in observed),
                        observed,
                    )
                    finalized = json.loads(journal_path.read_text(encoding="utf-8"))
                    self.assertEqual(finalized["journal_state"], "finalized")
                    self.assertEqual(
                        finalized["candidate_digest"], candidate["candidate_digest"]
                    )
                    self.assertEqual(
                        (journal / "final-candidate.json").read_bytes(),
                        candidate_bytes,
                    )
                    self.assertLessEqual(authority.prepare_calls - prepare_before, 1)
                    self.assertLessEqual(authority.commit_calls - commit_before, 1)
                    if _state == "permit-consumed":
                        self.assertEqual(commit_states, ["permit-consumed"])

                fixture.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

        corruptions = {
            "unknown-state": lambda status: status.update(
                journal_state="future-unknown-state"
            ),
            "backward-state": lambda status: status.update(
                journal_state="authority-prepared"
            ),
            "candidate-digest": lambda status: status.update(
                candidate_digest="sha256:" + "9" * 64
            ),
            "bitmap-contradiction": lambda status: status[
                "publication_bitmap"
            ].update(lock=True),
        }
        for name, corrupt in corruptions.items():
            with self.subTest(fail_closed=name):
                def exercise(release, authority, fixed_root, *, _corrupt=corrupt):
                    release()
                    canary, permit = issue_permit(authority, fixed_root)
                    journal = fixed_root / ".e4-dual-ledger-transition"
                    journal_path = journal / "journal.json"
                    real_owner = (
                        authority_deployment._commit_e4_dual_ledger_transition_for_test
                    )
                    real_write = authority_deployment._write_initial_journal
                    captured: dict[str, object] = {}
                    saved_pending: dict[str, object] = {}

                    def capture_owner(**values):
                        captured.update(values)
                        saved_pending.update(
                            copy.deepcopy(
                                authority_deployment._E4_PENDING_LEDGER_AFTER.get()
                            )
                        )
                        return real_owner(**values)

                    def crash(path: Path, value: dict[str, object]) -> None:
                        real_write(path, value)
                        if value["journal_state"] == "candidate-persisted":
                            raise RuntimeError("candidate-persisted")

                    with mock.patch.object(
                        authority_deployment,
                        "_commit_e4_dual_ledger_transition_for_test",
                        side_effect=capture_owner,
                    ), mock.patch.object(
                        authority_deployment,
                        "_write_initial_journal",
                        side_effect=crash,
                    ), self.assertRaisesRegex(RuntimeError, "candidate-persisted"):
                        first_reserve(canary, permit, authority, fixed_root)
                    status = json.loads(journal_path.read_text(encoding="utf-8"))
                    _corrupt(status)
                    real_write(journal_path, status)
                    journal_before = journal_path.read_bytes()
                    candidate_before = (journal / "final-candidate.json").read_bytes()
                    public_before = {
                        path.name: path.read_bytes()
                        for path in fixed_root.iterdir()
                        if path.is_file()
                    }
                    authority_before = (
                        authority.prepare_calls,
                        authority.commit_calls,
                        authority.execution_anchor_current(),
                    )
                    token = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
                        saved_pending
                    )
                    try:
                        with mock.patch.object(
                            completion_authority_service,
                            "_utc_now",
                            return_value=datetime(
                                2026, 8, 10, 0, 10, tzinfo=timezone.utc
                            ),
                        ), self.assertRaises(
                            authority_deployment.AuthorityDeploymentError
                        ):
                            real_owner(**captured)
                    finally:
                        authority_deployment._E4_PENDING_LEDGER_AFTER.reset(token)
                    self.assertEqual(journal_path.read_bytes(), journal_before)
                    self.assertEqual(
                        (journal / "final-candidate.json").read_bytes(),
                        candidate_before,
                    )
                    self.assertEqual(
                        {
                            path.name: path.read_bytes()
                            for path in fixed_root.iterdir()
                            if path.is_file()
                        },
                        public_before,
                    )
                    self.assertEqual(
                        (
                            authority.prepare_calls,
                            authority.commit_calls,
                            authority.execution_anchor_current(),
                        ),
                        authority_before,
                    )

                fixture.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

    def test_full_v2_candidate_absence_rejects_pre_candidate_journal_drift(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        fixture = Task12InitialReleaseTests()
        corruptions = {
            "unknown-state": lambda status: status.update(
                journal_state="future-unknown-state"
            ),
            "backward-state": lambda status: status.update(
                journal_state="before-persisted"
            ),
            "later-state": lambda status: status.update(
                journal_state="candidate-persisted"
            ),
            "bitmap-contradiction": lambda status: status[
                "publication_bitmap"
            ].update(lock=True),
            "candidate-digest-present": lambda status: status.update(
                candidate_digest="sha256:" + "9" * 64
            ),
        }

        for name, corrupt in corruptions.items():
            with self.subTest(candidate_absent=name):
                def exercise(release, authority, fixed_root, *, _corrupt=corrupt):
                    release()
                    canary = execution_ledger.load_execution_ledger(
                        root=fixed_root,
                        experiment_generation=E4,
                        authorization_phase="canary",
                    )
                    active = json.loads(
                        (fixed_root / "authority-execution-state.json").read_text(
                            encoding="utf-8"
                        )
                    )
                    with mock.patch.object(
                        completion_authority_service,
                        "_utc_now",
                        return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
                    ):
                        permit = authority_deployment._issue_e4_phase_permit_for_test(
                            authority_contract_digest="sha256:" + "1" * 64,
                            authority_current_head=active[
                                "current_external_monotonic_head"
                            ],
                            authorization_phase="canary",
                            authorization_record_digest="sha256:" + "2" * 64,
                            expires_at_utc="2026-08-10T00:15:00Z",
                            experiment_generation=E4,
                            host_binding_digest="sha256:" + "3" * 64,
                            ledger_header_digest=active[
                                "canary_ledger_header_digest"
                            ],
                            schedule_digest=canary["schedule_digest"],
                            authority=authority,
                            allow_test_seam=True,
                        )

                    def reserve() -> dict[str, object]:
                        with mock.patch.object(
                            completion_authority_service,
                            "_utc_now",
                            return_value=datetime(
                                2026, 8, 10, 0, 10, tzinfo=timezone.utc
                            ),
                        ):
                            return execution_ledger._reserve_first_e4_attempt_for_test(
                                phase_permit=permit,
                                lock_root=fixed_root,
                                ledger_root=fixed_root,
                                slot_id=canary["schedule_slots"][0],
                                evidence_root_digest="sha256:" + "4" * 64,
                                authority=authority,
                                allow_test_seam=True,
                            )

                    real_owner = (
                        authority_deployment._commit_e4_dual_ledger_transition_for_test
                    )
                    real_write = authority_deployment._write_initial_journal
                    captured: dict[str, object] = {}
                    saved_pending: dict[str, object] = {}

                    def capture_owner(**values):
                        captured.update(values)
                        saved_pending.update(
                            copy.deepcopy(
                                authority_deployment._E4_PENDING_LEDGER_AFTER.get()
                            )
                        )
                        return real_owner(**values)

                    def crash(path: Path, value: dict[str, object]) -> None:
                        real_write(path, value)
                        if value["journal_state"] == "authority-prepared":
                            raise RuntimeError("authority-prepared")

                    with mock.patch.object(
                        authority_deployment,
                        "_commit_e4_dual_ledger_transition_for_test",
                        side_effect=capture_owner,
                    ), mock.patch.object(
                        authority_deployment,
                        "_write_initial_journal",
                        side_effect=crash,
                    ), self.assertRaisesRegex(RuntimeError, "authority-prepared"):
                        reserve()
                    journal = fixed_root / ".e4-dual-ledger-transition"
                    candidate_path = journal / "final-candidate.json"
                    self.assertFalse(candidate_path.exists())
                    self.assertFalse(
                        any(path.name.endswith("-after.bin") for path in journal.iterdir())
                    )
                    journal_path = journal / "journal.json"
                    status = json.loads(journal_path.read_text(encoding="utf-8"))
                    _corrupt(status)
                    real_write(journal_path, status)
                    journal_before = {
                        str(path.relative_to(fixed_root)): path.read_bytes()
                        for path in fixed_root.rglob("*")
                        if path.is_file()
                    }
                    authority_before = (
                        authority.prepare_calls,
                        authority.commit_calls,
                        authority.execution_anchor_current(),
                    )
                    token = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
                        saved_pending
                    )
                    try:
                        with mock.patch.object(
                            completion_authority_service,
                            "_utc_now",
                            return_value=datetime(
                                2026, 8, 10, 0, 10, tzinfo=timezone.utc
                            ),
                        ), self.assertRaises(
                            authority_deployment.AuthorityDeploymentError
                        ):
                            real_owner(**captured)
                    finally:
                        authority_deployment._E4_PENDING_LEDGER_AFTER.reset(token)
                    self.assertEqual(
                        {
                            str(path.relative_to(fixed_root)): path.read_bytes()
                            for path in fixed_root.rglob("*")
                            if path.is_file()
                        },
                        journal_before,
                    )
                    self.assertFalse(candidate_path.exists())
                    self.assertFalse(
                        any(path.name.endswith("-after.bin") for path in journal.iterdir())
                    )
                    self.assertFalse(
                        any("permit-consume-marker" in path.name for path in fixed_root.iterdir())
                    )
                    self.assertEqual(
                        (
                            authority.prepare_calls,
                            authority.commit_calls,
                            authority.execution_anchor_current(),
                        ),
                        authority_before,
                    )

                fixture.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

    def test_digest_only_object_cannot_cross_first_reservation_boundary(self) -> None:
        forged = type("ForgedPermit", (), {"_permit_digest": "sha256:" + "a" * 64})()
        with self.assertRaises(authorization.AuthorizationError):
            authorization.validate_e4_first_reservation_permit(forged)

    def _assert_resigned_packet_envelope(
        self, packet: dict[str, object], expected_scope: str
    ) -> None:
        self.assertEqual(
            dormant_e4_packet_self_digest(packet), packet["self_digest"]
        )
        self.assertEqual(
            authorization.dormant_e4_authorization_scope_digest(packet),
            expected_scope,
        )

    def _risk_bindings(
        self, packet: dict[str, object], context: dict[str, object]
    ) -> dict[str, object]:
        manifest = context["manifest"]
        return {
            "source_digest": manifest["source_digest"],
            "runtime_digest": manifest["runtime_digest"],
            "manifest_digest": manifest["self_digest"],
            "endpoint_contract_digest": manifest["endpoint_contract_digest"],
            "configuration_digest": manifest["configuration_digest"],
            "resource_digest": manifest["resource_digest"],
            "provider_home_digest": manifest["provider_home_digest"],
            "auth_route_contract_digest": manifest["auth_route_contract_digest"],
            "network_policy_digest": manifest["network_policy_digest"],
            "egress_guard_digest": manifest["egress_guard_digest"],
            "host_evidence_digest": manifest["host_evidence_digest"],
            "predecessor_receipt_digest": packet["predecessor_receipt_digest"],
            "predecessor_review_digest": packet["operator_risk_review_digest"],
        }

    def _assert_outer_boundary_translation(
        self,
        *,
        packet: dict[str, object],
        context: dict[str, object],
        expected_scope: str,
    ) -> None:
        with self.assertRaisesRegex(
            LiveBoundaryError, "^dormant e4 phase packet is invalid$"
        ) as captured:
            validate_dormant_e4_boundary(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
        self.assertEqual(captured.exception.failure_code, "authorization_invalid")

    def test_receipt_v3_rejects_behavior_scalars_before_callbacks_or_equality(self) -> None:
        binding = _receipt_binding()
        receipt = _receipt(binding)
        for field in (
            "record_type",
            "guard_id",
            "experiment_generation",
            "authorization_id",
            "authorization_phase",
            "trial_id_digest",
            "schedule_digest",
            "evidence_root_digest",
            "reserved_generation_phase_ledger_digest",
            "state",
        ):
            candidate = copy.deepcopy(receipt)
            hostile = _BehaviorString(str(candidate[field]))
            candidate[field] = hostile
            with self.subTest(field=field), self.assertRaises(EgressReceiptError):
                validate_egress_receipt_v3(
                    candidate,
                    expected_binding=binding,
                    expected_policy_digest="sha256:" + "3" * 64,
                    expected_limits=receipt_limits(),
                )
            self.assertEqual(hostile.callback_count, 0)

    def test_receipt_v3_binding_rejects_behavior_identity_before_callbacks(self) -> None:
        for field, baseline in (
            ("experiment_generation", E4),
            ("authorization_phase", "screen"),
        ):
            hostile = _BehaviorString(baseline)
            kwargs = {
                "experiment_generation": E4,
                "authorization_id": "screen-authorization",
                "authorization_scope_digest": "sha256:" + "a" * 64,
                "single_use_nonce_digest": "sha256:" + "b" * 64,
                "boundary_digest": "sha256:" + "c" * 64,
                "auth_route_contract_digest": "sha256:" + "d" * 64,
                "authorization_phase": "screen",
                "trial_id_digest": "sha256:" + "e" * 64,
                "call_index": 1,
                "schedule_digest": "sha256:" + "f" * 64,
                "ledger_attempt_ordinal": 1,
                "evidence_root_digest": "sha256:" + "1" * 64,
                "reserved_generation_phase_ledger_digest": "sha256:" + "7" * 64,
            }
            kwargs[field] = hostile
            with self.subTest(field=field), self.assertRaises(EgressReceiptError):
                EgressAttemptBindingV3(**kwargs)
            self.assertEqual(hostile.callback_count, 0)

    def test_trial_root_receipt_and_type_mutations_name_the_exact_closed_branch(self) -> None:
        binding = _receipt_binding()
        receipt = _receipt(binding)
        mutations = (
            ("trial_id_digest", "sha256:" + "4" * 64, "Receipt v3 trial id digest drifted"),
            ("call_index", 2, "Receipt v3 call index drifted"),
            ("call_index", True, "Receipt v3 call index drifted"),
            ("schedule_digest", "sha256:" + "5" * 64, "Receipt v3 schedule digest drifted"),
            ("ledger_attempt_ordinal", 8, "Receipt v3 ledger attempt ordinal drifted"),
            ("evidence_root_digest", "sha256:" + "6" * 64, "Receipt v3 evidence root digest drifted"),
            (
                "reserved_generation_phase_ledger_digest",
                "sha256:" + "8" * 64,
                "Receipt v3 reserved generation phase ledger digest drifted",
            ),
        )
        for field, replacement, message in mutations:
            candidate = copy.deepcopy(receipt)
            candidate[field] = replacement
            candidate["self_digest"] = egress_receipt_self_digest(candidate)
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                EgressReceiptError, f"^{message}$"
            ):
                validate_egress_receipt_v3(
                    candidate,
                    expected_binding=binding,
                    expected_policy_digest="sha256:" + "3" * 64,
                    expected_limits=receipt_limits(),
                )

    def test_cross_layer_resigned_mutation_matrix_names_the_rejecting_leaf(self) -> None:
        def case() -> tuple[dict[str, object], dict[str, object], str]:
            packet, context, scope = _dormant_packet_case("screen")
            return copy.deepcopy(packet), copy.deepcopy(context), scope

        cases: list[
            tuple[
                str,
                str,
                Callable[[dict[str, object], dict[str, object]], str],
                Callable[[dict[str, object], dict[str, object], str], None],
            ]
        ] = []

        def valid_manifest_route_schedule(
            packet: dict[str, object], context: dict[str, object]
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            auth_route.validate_dormant_e4_auth_route_contract(
                context["route_contract"]
            )
            schedule_module.validate_candidate_screen_schedule(context["schedule"])

        def risk_binding_rejects(
            packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            valid_manifest_route_schedule(packet, context)
            transport_canary.validate_dormant_e4_transport_canary_receipt(
                context["predecessor"]
            )
            risk_module.validate_operator_risk_acceptance(
                context["operator_risk_acceptance"]
            )
            with self.assertRaisesRegex(
                risk_module.OperatorRiskAcceptanceError,
                "^Stage D operator risk acceptance is invalid$",
            ):
                risk_module.verify_operator_risk_acceptance(
                    context["operator_risk_acceptance"],
                    now_utc=DORMANT_E4_VERIFICATION_TIME,
                    expected_authorization_phase="screen",
                    expected_bindings=self._risk_bindings(packet, context),
                )

        def risk_static_rejects(
            packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            with self.assertRaisesRegex(
                risk_module.OperatorRiskAcceptanceError,
                "^Stage D operator risk acceptance is invalid$",
            ):
                risk_module.validate_operator_risk_acceptance(
                    context["operator_risk_acceptance"]
                )

        def risk_time_rejects(
            packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            risk_module.validate_operator_risk_acceptance(
                context["operator_risk_acceptance"]
            )
            with self.assertRaisesRegex(
                risk_module.OperatorRiskAcceptanceError,
                "^Stage D operator risk acceptance is invalid$",
            ):
                risk_module.verify_operator_risk_acceptance(
                    context["operator_risk_acceptance"],
                    now_utc=DORMANT_E4_VERIFICATION_TIME,
                    expected_authorization_phase="screen",
                    expected_bindings=self._risk_bindings(packet, context),
                )

        def risk_review_rejects(
            packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            risk = risk_module.verify_operator_risk_acceptance(
                context["operator_risk_acceptance"],
                now_utc=DORMANT_E4_VERIFICATION_TIME,
                expected_authorization_phase="screen",
                expected_bindings=self._risk_bindings(packet, context),
            )
            with self.assertRaises(authorization._InvalidDormantE4Packet):
                authorization._validate_dormant_e4_risk_review(
                    context["operator_risk_review"], risk=risk, phase="screen"
                )

        def decision_leaf_rejects(
            _packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            contract = context["schedule"]["slots"][0]["decision_contract"]
            with self.assertRaisesRegex(
                decision_contract.ScreenDecisionContractError,
                "^Stage D Screen decision contract is invalid$",
            ):
                decision_contract.validate_screen_decision_contract(contract)

        def generation_envelope_rejects(
            packet: dict[str, object], context: dict[str, object], scope: str
        ) -> None:
            with mock.patch.object(
                manifest_module,
                "validate_dormant_e4_manifest",
                wraps=manifest_module.validate_dormant_e4_manifest,
            ) as manifest_spy, self.assertRaisesRegex(
                authorization.AuthorizationError,
                "^dormant e4 phase packet is invalid$",
            ):
                authorization.validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
            manifest_spy.assert_not_called()

        def route_leaf_rejects(
            _packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            with self.assertRaisesRegex(
                auth_route.AuthRouteError,
                "^Stage D auth route contract is invalid$",
            ):
                auth_route.validate_dormant_e4_auth_route_contract(
                    context["route_contract"]
                )

        def schedule_binding_rejects(
            packet: dict[str, object], context: dict[str, object], scope: str
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            schedule_module.validate_candidate_screen_schedule(context["schedule"])
            with mock.patch.object(
                schedule_module,
                "validate_candidate_screen_schedule",
                wraps=schedule_module.validate_candidate_screen_schedule,
            ) as schedule_spy, self.assertRaisesRegex(
                authorization.AuthorizationError,
                "^dormant e4 phase packet is invalid$",
            ):
                authorization.validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
            schedule_spy.assert_not_called()

        def predecessor_binding_rejects(
            packet: dict[str, object], context: dict[str, object], scope: str
        ) -> None:
            transport_canary.validate_dormant_e4_transport_canary_receipt(
                context["predecessor"]
            )
            with mock.patch.object(
                transport_canary,
                "validate_dormant_e4_transport_canary_receipt",
                wraps=transport_canary.validate_dormant_e4_transport_canary_receipt,
            ) as predecessor_spy, mock.patch.object(
                risk_module,
                "verify_operator_risk_acceptance",
                wraps=risk_module.verify_operator_risk_acceptance,
            ) as risk_spy, self.assertRaisesRegex(
                authorization.AuthorizationError,
                "^dormant e4 phase packet is invalid$",
            ):
                authorization.validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
            predecessor_spy.assert_called_once()
            risk_spy.assert_not_called()

        def packet_cap_rejects(
            packet: dict[str, object], context: dict[str, object], scope: str
        ) -> None:
            authorization._validate_dormant_e4_ledger_header(
                context["ledger_header"], phase="screen", schedule=context["schedule"]
            )
            with mock.patch.object(
                authorization,
                "_validate_dormant_e4_ledger_header",
                wraps=authorization._validate_dormant_e4_ledger_header,
            ) as ledger_spy, mock.patch.object(
                transport_canary,
                "validate_dormant_e4_transport_canary_receipt",
                wraps=transport_canary.validate_dormant_e4_transport_canary_receipt,
            ) as predecessor_spy, self.assertRaisesRegex(
                authorization.AuthorizationError,
                "^dormant e4 phase packet is invalid$",
            ):
                authorization.validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
            ledger_spy.assert_called_once()
            predecessor_spy.assert_not_called()

        def generation(packet, context):
            packet["experiment_generation"] = E3
            return _resign_packet(packet)

        cases.append(
            (
                "generation/e3-live-injection",
                "packet-fixed-generation-envelope",
                generation,
                generation_envelope_rejects,
            )
        )

        def route(packet, context):
            route_value = context["route_contract"]
            route_value["connect_host"] = "auth.chatgpt.com"
            from tools.ghb_phase1b.auth_route import auth_route_contract_digest
            route_value["self_digest"] = auth_route_contract_digest(route_value)
            return str(packet["authorization_scope_digest"])

        cases.append(("route", "AuthRouteError", route, route_leaf_rejects))

        for field, label in (
            ("source_digest", "source"),
            ("runtime_digest", "runtime"),
            ("host_evidence_digest", "host"),
            ("authority_attestation_digest", "Authority"),
        ):
            def mutate_manifest(packet, context, field=field):
                manifest = context["manifest"]
                manifest[field] = "sha256:" + "0" * 64
                _resign_manifest(manifest)
                packet["manifest_digest"] = manifest["self_digest"]
                return _resign_packet(packet)
            cases.append(
                (label, "OperatorRiskAcceptanceError/binding", mutate_manifest, risk_binding_rejects)
            )

        for field, replacement, label in (
            ("collector_identity_digest", "sha256:" + "7" * 64, "risk-identity"),
            ("collection_method", "attacker-method", "risk-method"),
            ("not_after_utc", "2026-08-09T00:01:30Z", "risk-time"),
            ("raw_nonsecret_artifact_digest", "sha256:" + "7" * 64, "risk-artifact"),
        ):
            def mutate_risk(packet, context, field=field, replacement=replacement):
                risk = context["operator_risk_acceptance"]
                risk[field] = replacement
                risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
                packet["operator_risk_acceptance_digest"] = risk["self_digest"]
                packet["model_digest"] = risk["self_digest"]
                return _resign_packet(packet)
            if field == "collection_method":
                witness = risk_static_rejects
                leaf = "OperatorRiskAcceptanceError/static-method"
            elif field == "not_after_utc":
                witness = risk_time_rejects
                leaf = "OperatorRiskAcceptanceError/trusted-time"
            else:
                witness = risk_review_rejects
                leaf = "closed-risk-review-subject-binding"
            cases.append((label, leaf, mutate_risk, witness))

        def review(packet, context):
            risk_review = context["operator_risk_review"]
            risk_review["independence"] = False
            risk_review["self_digest"] = _canonical_digest(
                {key: value for key, value in risk_review.items() if key != "self_digest"}
            )
            risk = context["operator_risk_acceptance"]
            risk["review_record_digest"] = risk_review["self_digest"]
            risk["predecessor_review_digest"] = risk_review["self_digest"]
            risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
            packet["operator_risk_review_digest"] = risk_review["self_digest"]
            packet["operator_risk_acceptance_digest"] = risk["self_digest"]
            packet["model_digest"] = risk["self_digest"]
            return _resign_packet(packet)

        cases.append(
            ("risk-review", "closed-independent-risk-review", review, risk_review_rejects)
        )

        def predecessor(packet, context):
            receipt = context["predecessor"]
            receipt["authorization_id"] = "cross-permit-canary"
            receipt["receipt_digest"] = _canonical_digest(
                {key: value for key, value in receipt.items() if key != "receipt_digest"}
            )
            return str(packet["authorization_scope_digest"])

        cases.append(
            (
                "predecessor/cross-permit",
                "packet-predecessor-receipt-binding",
                predecessor,
                predecessor_binding_rejects,
            )
        )

        def schedule(packet, context):
            packet["schedule_digest"] = "sha256:" + "0" * 64
            return _resign_packet(packet)

        cases.append(
            ("schedule", "packet-manifest-schedule-binding", schedule, schedule_binding_rejects)
        )

        for field, replacement, label in (
            ("approved_oracle_inputs", [{"input_class": "candidate-output", "digest": "sha256:" + "0" * 64}], "arm-oracle-inputs"),
            ("excluded_input_classes", ["hidden-answers", "post-treatment-facts"], "arm-exclusions"),
            ("threshold_digest", "sha256:" + "0" * 64, "arm-threshold"),
        ):
            def mutate_decision(packet, context, field=field, replacement=replacement):
                contract = context["schedule"]["slots"][0]["decision_contract"]
                contract[field] = copy.deepcopy(replacement)
                contract["self_digest"] = decision_contract_self_digest(contract)
                return str(packet["authorization_scope_digest"])
            cases.append((label, "ScreenDecisionContractError", mutate_decision, decision_leaf_rejects))

        def trial(packet, context):
            context["schedule"]["slots"][0]["slot_id"] += "-adaptive"
            return str(packet["authorization_scope_digest"])

        def trial_leaf_rejects(
            _packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            decision_contract.validate_screen_decision_contract(
                context["schedule"]["slots"][0]["decision_contract"]
            )
            with self.assertRaisesRegex(
                schedule_module.CandidateScreenScheduleError,
                "^Stage D candidate Screen schedule is invalid$",
            ):
                schedule_module.validate_candidate_screen_schedule(context["schedule"])

        cases.append(
            ("trial/schedule-slot", "CandidateScreenScheduleError", trial, trial_leaf_rejects)
        )

        def ledger_header(packet, context):
            header = context["ledger_header"]
            header["phase_model_call_cap"] = 41
            header["self_digest"] = _canonical_digest(
                {key: value for key, value in header.items() if key != "self_digest"}
            )
            manifest = context["manifest"]
            manifest["ledger_header_digest"] = header["self_digest"]
            _resign_manifest(manifest)
            packet["ledger_header_digest"] = header["self_digest"]
            packet["manifest_digest"] = manifest["self_digest"]
            return _resign_packet(packet)

        def ledger_leaf_rejects(
            _packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            manifest_module.validate_dormant_e4_manifest(context["manifest"])
            schedule = schedule_module.validate_candidate_screen_schedule(
                context["schedule"]
            )
            with self.assertRaises(authorization._InvalidDormantE4Packet):
                authorization._validate_dormant_e4_ledger_header(
                    context["ledger_header"], phase="screen", schedule=schedule
                )

        cases.append(
            ("ledger/cap", "closed-ledger-header-validator", ledger_header, ledger_leaf_rejects)
        )

        def packet_cap(packet, context):
            packet["call_cap"] = 41
            return _resign_packet(packet)

        cases.append(("packet-cap", "packet-call-cap-binding", packet_cap, packet_cap_rejects))

        def nonce(packet, context):
            context["replay_registry"] = [{
                "authorization_phase": "canary",
                "single_use_nonce_digest": packet["single_use_nonce_digest"],
            }]
            packet["replay_registry_digest"] = _canonical_digest(context["replay_registry"])
            return _resign_packet(packet)

        def replay_leaf_rejects(
            packet: dict[str, object], context: dict[str, object], _scope: str
        ) -> None:
            with self.assertRaises(authorization._InvalidDormantE4Packet):
                authorization._validate_dormant_e4_replay_registry(
                    context["replay_registry"],
                    nonce_digest=packet["single_use_nonce_digest"],
                )

        cases.append(
            ("nonce/cross-phase-replay", "closed-replay-validator", nonce, replay_leaf_rejects)
        )

        for label, expected_leaf, mutate, witness in cases:
            packet, context, pristine_scope = case()
            authorization.validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=pristine_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
            expected_scope = mutate(packet, context)
            self._assert_resigned_packet_envelope(packet, expected_scope)
            with self.subTest(mutation=label, expected_leaf=expected_leaf):
                witness(packet, context, expected_scope)
                self._assert_outer_boundary_translation(
                    packet=packet, context=context, expected_scope=expected_scope
                )

    def test_readiness_v2_is_rejected_by_the_v3_leaf_after_boundary_control(self) -> None:
        packet, context, scope = _dormant_packet_case("screen")
        from tools.ghb_phase1b.readiness_manifest import (
            ReadinessManifestError,
            validate_dormant_e4_readiness_bundle,
            validate_dormant_e4_readiness_manifest,
        )
        boundary = validate_dormant_e4_boundary(
            authorization_packet=packet,
            validation_context=context,
            expected_authorization_scope_digest=scope,
            verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
        )
        self.assertIs(boundary["execution_locked"], True)
        self.assertIs(boundary["permit_issued"], False)
        with self.assertRaisesRegex(
            ReadinessManifestError,
            "^readiness manifest type or fixed value is invalid$",
        ):
            validate_dormant_e4_readiness_manifest(
                historical_readiness_manifest()
            )
        with self.assertRaisesRegex(
            ReadinessManifestError,
            "^readiness manifest type or fixed value is invalid$",
        ):
            validate_dormant_e4_readiness_bundle(
                route_readiness=_historical_e3_readiness(),
                readiness_manifest=historical_readiness_manifest(),
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_global_lock_has_reachable_controls_then_denies_before_immediate_downstream(self) -> None:
        class _ReachedImmediateDownstream(Exception):
            pass

        def coordinator_operation(packet: dict[str, object]) -> None:
            coordinator.run_authorized_screen(
                manifest={},
                review={},
                authorization_packet=packet,
                frozen=None,  # type: ignore[arg-type]
                source_root=Path.cwd(),
                adapter_argv=(),
                output_root=Path("/tmp/never-created"),
                projection_factory=lambda *_args: b"unused",
                evaluation_factory=lambda *_args: None,  # type: ignore[arg-type]
            )

        def live_operation(packet: dict[str, object]) -> None:
            authorize_live_run(
                manifest={},
                authorization_packet=packet,
                review={},
                frozen=None,  # type: ignore[arg-type]
                source_root=Path.cwd(),
                adapter_argv=(),
            )

        seams = (
            (
                "issuer",
                authorization,
                "validate_historical_e3_authorization_packet_v1",
                authorization.issue_authorization_packet,
            ),
            (
                "coordinator",
                coordinator,
                "authorize_live_run",
                coordinator_operation,
            ),
            (
                "live-boundary",
                live_boundary,
                "validate_historical_e3_manifest_v1",
                live_operation,
            ),
        )
        with tempfile.TemporaryDirectory() as raw:
            lock_root = Path(raw)
            lock_root.chmod(0o700)
            external_execution_lock.create_external_execution_lock(
                source_digest="sha256:" + "a" * 64,
                runtime_digest="sha256:" + "b" * 64,
                root=lock_root,
            )

            def scoped_real_lock(generation: str) -> None:
                external_execution_lock.assert_generation_execution_allowed(
                    generation, root=lock_root
                )

            control_packet = {
                "experiment_generation": "synthetic-unlocked-control"
            }
            for seam, owner, target, operation in seams:
                with mock.patch.object(
                    owner,
                    "assert_generation_execution_allowed",
                    side_effect=scoped_real_lock,
                ), mock.patch.object(
                    owner, target, side_effect=_ReachedImmediateDownstream
                ) as immediate_spy, self.subTest(
                    seam=seam, generation="control"
                ), self.assertRaises(
                    _ReachedImmediateDownstream
                ):
                    operation(control_packet)
                immediate_spy.assert_called_once()

                for generation in (E3, E4):
                    packet = {"experiment_generation": generation}
                    with mock.patch.object(
                        owner,
                        "assert_generation_execution_allowed",
                        side_effect=scoped_real_lock,
                    ), mock.patch.object(owner, target) as immediate_spy, self.subTest(
                        seam=seam, generation=generation
                    ), self.assertRaisesRegex(
                        ExternalExecutionLockError, "^generation-execution-locked$"
                    ):
                        operation(packet)
                    immediate_spy.assert_not_called()

        hostile = _BehaviorString(E4)
        behavior_packet = {"experiment_generation": hostile}
        with mock.patch(
            "tools.ghb_phase1b.authorization.validate_historical_e3_authorization_packet_v1"
        ) as validation_spy, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorization.issue_authorization_packet(behavior_packet)
        validation_spy.assert_not_called()
        self.assertEqual(hostile.callback_count, 0)

    def test_trial_root_allocator_names_reuse_and_index_gap_branches(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw)
            first = allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="mutation-run",
                call_index=1,
                trial_id="trial-one",
            )
            attacks = (
                (2, "trial-one", "^evidence trial id was reused$"),
                (3, "trial-three", "^evidence call index is not contiguous$"),
            )
            for call_index, trial_id, branch in attacks:
                with self.subTest(call_index=call_index, trial_id=trial_id), self.assertRaisesRegex(
                    TrialEvidenceError, branch
                ):
                    allocate_trial_evidence_root(
                        generation_root=generation_root,
                        authorization_phase="screen",
                        run_id="mutation-run",
                        call_index=call_index,
                        trial_id=trial_id,
                    )
            self.assertTrue(first.root.is_dir())

    def test_ledger_cross_permit_restart_crash_replacement_caps_and_close(self) -> None:
        digest_a = "sha256:" + "a" * 64
        digest_b = "sha256:" + "b" * 64

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger_root = root / "cross-permit"
            ledger_root.mkdir(mode=0o700)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001", "slot-002"),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(
                root=ledger_root, experiment_generation=E4, authorization_phase="screen"
            )
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            for label, kwargs, branch in (
                (
                    "cross-permit",
                    {"slot_id": "slot-002", "permit_digest": digest_a, "evidence_root_digest": "sha256:" + "2" * 64},
                    "^execution ledger permit drifted$",
                ),
                (
                    "root-reuse",
                    {"slot_id": "slot-002", "permit_digest": digest_b, "evidence_root_digest": "sha256:" + "1" * 64},
                    "^execution ledger evidence root was reused$",
                ),
            ):
                with self.subTest(label=label), self.assertRaisesRegex(
                    execution_ledger.ExecutionLedgerError, branch
                ):
                    execution_ledger.reserve_attempt(
                        root=ledger_root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        **kwargs,
                    )

        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001",),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            execution_ledger.commit_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "4" * 64,
                replacement_of=1,
            )
            execution_ledger.commit_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=2,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "5" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "6" * 64,
            )
            replacement_state = execution_ledger.load_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(replacement_state["attempt_record_count"], 2)
            self.assertEqual(replacement_state["conservative_model_call_count"], 0)
            for label, replacement_of in (("third-attempt", None), ("second-replacement", 1)):
                with self.subTest(label=label), self.assertRaisesRegex(
                    execution_ledger.ExecutionLedgerError,
                    "^execution ledger per-slot attempt cap exhausted$",
                ):
                    execution_ledger.reserve_attempt(
                        root=ledger_root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        slot_id="slot-001",
                        permit_digest=digest_b,
                        evidence_root_digest="sha256:" + ("7" if replacement_of is None else "8") * 64,
                        replacement_of=replacement_of,
                    )
            execution_ledger.close_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            restarted = importlib.reload(execution_ledger)
            with self.assertRaisesRegex(
                restarted.ExecutionLedgerError, "^execution phase cannot be opened$"
            ):
                restarted.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaisesRegex(
                restarted.ExecutionLedgerError,
                "^execution ledger namespace already exists$",
            ):
                restarted.create_execution_ledger(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=digest_a,
                    permit_digest=digest_a,
                    generation_call_count_before_phase=1,
                )

        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=slots,
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            for index in range(1, 41):
                reserved = execution_ledger._reserve_attempt_for_test(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id=f"slot-{index:03d}",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + f"{index:064x}",
                    allow_test_seam=True,
                )
                execution_ledger.mark_invocation_started(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=reserved["attempt_ordinal"],
                )
                execution_ledger.commit_attempt(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=reserved["attempt_ordinal"],
                    outcome="success",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest=digest_a,
                    diagnostic_digest=digest_b,
                )
            state = execution_ledger.load_execution_ledger(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)
            self.assertEqual(state["attempt_record_count"], 40)
            with self.assertRaisesRegex(
                execution_ledger.ExecutionLedgerError,
                "^execution ledger model call cap exhausted$",
            ):
                execution_ledger._reserve_attempt_for_test(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + "e" * 64,
                    allow_test_seam=True,
                )

    def test_crash_recovery_counts_uncertain_invocation_and_never_replaces_it(self) -> None:
        digest_a = "sha256:" + "a" * 64
        digest_b = "sha256:" + "b" * 64
        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001",),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            child = os.fork()
            if child == 0:
                try:
                    execution_ledger._reserve_attempt_for_test(
                        root=ledger_root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        slot_id="slot-001",
                        permit_digest=digest_b,
                        evidence_root_digest="sha256:" + "1" * 64,
                        allow_test_seam=True,
                    )
                except BaseException:
                    os._exit(2)
                os._exit(0)
            _pid, status = os.waitpid(child, 0)
            self.assertEqual(os.WEXITSTATUS(status), 0)
            self.assertEqual(
                execution_ledger.recover_orphan_attempts(
                    root=ledger_root, experiment_generation=E4, authorization_phase="screen"
                ),
                (1,),
            )
            state = execution_ledger.load_execution_ledger(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 1)
            self.assertEqual(state["generation_conservative_model_call_count"], 2)
            self.assertEqual(state["attempts"][0]["outcome"], "crash_orphan_failure")
            with self.assertRaisesRegex(
                execution_ledger.ExecutionLedgerError,
                "^execution ledger replacement proof is invalid$",
            ):
                execution_ledger._reserve_attempt_for_test(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + "2" * 64,
                    replacement_of=1,
                    allow_test_seam=True,
                )

    def test_all_formal_selectors_have_reachable_controls_then_deny_first(self) -> None:
        class _ReachedImmediateDownstream(Exception):
            pass

        packet = formal_packet()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            operations = (
                (
                    "run_formal",
                    coordinator,
                    "_validate_manifest",
                    lambda: coordinator.run_historical_e3_screen_locked_v1(
                        manifest={
                            "experiment_generation": (
                                "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
                            )
                        },
                        adapter=object(),
                        output_root=root,
                    ),
                    coordinator.CoordinatorError,
                    lambda: coordinator.run_formal(
                        manifest=coordinator_manifest(),
                        adapter=object(),
                        output_root=root,
                    ),
                ),
                (
                    "run_authorized_formal",
                    coordinator,
                    "assert_generation_execution_allowed",
                    lambda: coordinator.run_authorized_screen(
                        manifest={},
                        review={},
                        authorization_packet={
                            "authorization_phase": "screen",
                            "experiment_generation": "synthetic-unlocked-control",
                        },
                        frozen=None,  # type: ignore[arg-type]
                        source_root=root,
                        adapter_argv=(),
                        output_root=root,
                        projection_factory=lambda *_args: b"",
                        evaluation_factory=lambda *_args: None,  # type: ignore[arg-type]
                    ),
                    coordinator.CoordinatorError,
                    lambda: coordinator.run_authorized_formal(
                        manifest=coordinator_manifest(),
                        review={},
                        authorization_packet=packet,
                        frozen=None,  # type: ignore[arg-type]
                        source_root=root,
                        adapter_argv=(),
                        output_root=root,
                        projection_factory=lambda *_args: b"",
                        evaluation_factory=lambda *_args: None,  # type: ignore[arg-type]
                    ),
                ),
                (
                    "validate_live_boundary",
                    live_boundary,
                    "validate_historical_e3_authorization_packet_v1",
                    lambda: live_boundary.validate_historical_e3_live_boundary_v1(
                        manifest={},
                        authorization_packet={"authorization_phase": "screen"},
                        adapter_argv=(),
                    ),
                    LiveBoundaryError,
                    lambda: live_boundary.validate_historical_e3_live_boundary_v1(
                        manifest={}, authorization_packet=packet, adapter_argv=()
                    ),
                ),
                (
                    "authorize_live_run",
                    live_boundary,
                    "assert_generation_execution_allowed",
                    lambda: authorize_live_run(
                        manifest={},
                        authorization_packet={
                            "authorization_phase": "screen",
                            "experiment_generation": "synthetic-unlocked-control",
                        },
                        review={},
                        frozen=None,  # type: ignore[arg-type]
                        source_root=root,
                        adapter_argv=(),
                    ),
                    LiveBoundaryError,
                    lambda: authorize_live_run(
                        manifest={},
                        authorization_packet=packet,
                        review={},
                        frozen=None,  # type: ignore[arg-type]
                        source_root=root,
                        adapter_argv=(),
                    ),
                ),
                (
                    "consume_live_permit",
                    live_boundary,
                    "assert_live_permit_active",
                    lambda: live_boundary.consume_live_permit(
                        formal_permit(), phase="screen"
                    ),
                    LiveBoundaryError,
                    lambda: live_boundary.consume_live_permit(
                        formal_permit(), phase="formal"
                    ),
                ),
                (
                    "operator_materials",
                    materials,
                    "_validate_materials",
                    lambda: materials.validate_operator_materials(
                        {}, authorization_phase="screen"
                    ),
                    materials.MaterialsError,
                    lambda: materials.validate_operator_materials(
                        {}, authorization_phase="formal"
                    ),
                ),
                (
                    "internal_locked_harness",
                    coordinator,
                    "validate_dormant_e4_boundary",
                    lambda: coordinator._run_dormant_e4_locked_phase(
                        authorization_packet={"authorization_phase": "canary"},
                        validation_context={},
                        expected_authorization_scope_digest="sha256:" + "0" * 64,
                        verification_time_utc=datetime.now(timezone.utc),
                        ledger_root=root,
                        generation_evidence_root=root,
                        run_id="control",
                        attempts=(),
                    ),
                    coordinator.CoordinatorError,
                    lambda: coordinator._run_dormant_e4_locked_phase(
                        authorization_packet=packet,
                        validation_context={},
                        expected_authorization_scope_digest="sha256:" + "0" * 64,
                        verification_time_utc=datetime.now(timezone.utc),
                        ledger_root=root,
                        generation_evidence_root=root,
                        run_id="formal",
                        attempts=(),
                    ),
                ),
            )
            for label, owner, target, control, error_type, operation in operations:
                with mock.patch.object(
                    owner, target, side_effect=_ReachedImmediateDownstream
                ) as immediate_spy, self.subTest(
                    operation=label, phase="control"
                ), self.assertRaises(
                    _ReachedImmediateDownstream
                ):
                    control()
                immediate_spy.assert_called_once()

                with mock.patch.object(owner, target) as immediate_spy, self.subTest(
                    operation=label, phase="formal"
                ), self.assertRaisesRegex(
                    error_type, "^formal-disabled-this-round$"
                ):
                    operation()
                immediate_spy.assert_not_called()
        self.assertNotIn("run_formal", coordinator.__all__)
        self.assertNotIn("run_authorized_formal", coordinator.__all__)


if __name__ == "__main__":
    unittest.main()
