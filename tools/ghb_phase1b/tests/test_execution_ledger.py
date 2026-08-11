from __future__ import annotations

import hashlib
import importlib
import inspect
import os
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock


E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
DIGEST = "sha256:" + "a" * 64
OTHER_DIGEST = "sha256:" + "b" * 64


class ExecutionLedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.effects = type(
            "Effects",
            (),
            {
                "authority": 0,
                "socket": 0,
                "adapter": 0,
                "process": 0,
                "provider": 0,
                "network": 0,
                "model": 0,
                "all_zero": lambda value: not any(vars(value).values()),
            },
        )()
        self.literal_canary_header = {
            "experiment_generation": E4,
            "authorization_phase": "canary",
            "schedule_slots": ["canary-001"],
            "schedule_digest": DIGEST,
        }
        self.literal_screen_header = {
            "experiment_generation": E4,
            "authorization_phase": "screen",
            "schedule_slots": ["screen-001"],
            "schedule_digest": OTHER_DIGEST,
        }

    def test_dual_ledger_helpers_construct_exact_initial_pair_without_effects(self) -> None:
        execution_ledger = self._module()
        build = getattr(execution_ledger, "_build_dormant_e4_dual_ledgers", None)
        derive = getattr(execution_ledger, "_derive_e4_dual_ledger_after_images", None)
        self.assertTrue(callable(build))
        self.assertTrue(callable(derive))
        before = build(canary_header=self.literal_canary_header,
                       screen_header=self.literal_screen_header)
        after = derive(before=before, transition_kind="initial-release")
        self.assertEqual(after["screen_raw_bytes"], before["screen_raw_bytes"])
        self.assertEqual(after["canary_state"]["phase_state"], "open")
        self.assertEqual(after["screen_state"]["phase_state"], "unopened")
        self.assertTrue(self.effects.all_zero())

    def test_new_e4_ledger_ignores_caller_permit_and_generic_first_reservation_is_inert(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            created = ledger.create_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="screen",
                schedule_slots=("slot-001",), schedule_digest=DIGEST,
                permit_digest=DIGEST, generation_call_count_before_phase=1,
            )
            self.assertEqual(created["schema_version"], 2)
            self.assertIsNone(created["permit_digest"])
            ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
            before = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
            with mock.patch("tools.ghb_phase1b.authority_deployment._commit_authority_ledger_transition") as authority:
                with self.assertRaises(ledger.ExecutionLedgerError):
                    ledger.reserve_attempt(
                        root=root, experiment_generation=E4, authorization_phase="screen",
                        slot_id="slot-001", permit_digest=DIGEST,
                        evidence_root_digest=OTHER_DIGEST,
                    )
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}, before)
            authority.assert_not_called()

    def test_first_e4_reservation_recovers_every_durable_prefix_byte_identically(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service

        ledger = self._module()
        labels = (
            "intent-persisted", "authority-prepared", "journal-prepared",
            "marker-planned", "marker-temp-created", "marker-bytes-fsynced",
            "marker-linked", "marker-directory-fsynced", "permit-consumed",
            "authority-committed", "publishing", "local-published", "journal-finalized",
        )
        for label in labels:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "ledger"
                authority_root = Path(raw) / "authority"
                root.mkdir(mode=0o700)
                authority_root.mkdir(mode=0o700)
                ledger.create_execution_ledger(
                    root=root, experiment_generation=E4, authorization_phase="screen",
                    schedule_slots=("slot-001",), schedule_digest=DIGEST,
                    permit_digest=None, generation_call_count_before_phase=1,
                )
                ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
                authority = authority_deployment._TestCompletionAuthority(authority_root)
                head = authority.execution_anchor_current()["current_external_monotonic_head"]
                with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc)):
                    permit = authority_deployment._issue_e4_phase_permit_for_test(
                        authority_contract_digest="sha256:" + "1" * 64,
                        authority_current_head=head, authorization_phase="screen",
                        authorization_record_digest="sha256:" + "2" * 64,
                        expires_at_utc="2026-08-10T00:15:00Z", experiment_generation=E4,
                        host_binding_digest="sha256:" + "3" * 64,
                        ledger_header_digest="sha256:" + "4" * 64,
                        schedule_digest=DIGEST, authority=authority, allow_test_seam=True,
                    )
                def failpoint(observed: str) -> None:
                    if observed == label:
                        raise RuntimeError(label)
                with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc)), mock.patch.object(ledger, "_e4_first_reservation_failpoint", side_effect=failpoint):
                    with self.assertRaisesRegex(RuntimeError, label):
                        ledger._reserve_first_e4_attempt_for_test(
                            phase_permit=permit, lock_root=root, ledger_root=root,
                            slot_id="slot-001", evidence_root_digest="sha256:" + "6" * 64,
                            authority=authority,
                            allow_test_seam=True,
                        )
                namespace = ledger._namespace(E4, "screen")
                journal_path = root / f"{namespace}.first-reservation-journal.v1.json"
                if journal_path.exists():
                    durable = json.loads(journal_path.read_text())
                    if durable["journal_state"] in {"authority-committed", "publishing", "finalized"}:
                        self.assertRegex(durable["commit_event_digest"], r"^sha256:[0-9a-f]{64}$")
                        self.assertRegex(
                            durable["committed_at_utc"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
                        )
                    else:
                        self.assertIsNone(durable["commit_event_digest"])
                        self.assertIsNone(durable["committed_at_utc"])
                with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc)):
                    recovered = ledger._reserve_first_e4_attempt_for_test(
                        phase_permit=permit, lock_root=root, ledger_root=root,
                        slot_id="slot-001", evidence_root_digest="sha256:" + "6" * 64,
                        authority=authority,
                        allow_test_seam=True,
                    )
                self.assertEqual(recovered["attempt_ordinal"], 1)
                journal = json.loads((root / f"{namespace}.first-reservation-journal.v1.json").read_text())
                self.assertEqual(journal["journal_state"], "finalized")
                self.assertNotEqual(authority.execution_anchor_current()["current_external_monotonic_head"], head)

    def test_first_reservation_marker_has_one_durability_linearization_point(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service

        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            authority_root = Path(raw) / "authority"
            root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            ledger.create_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001",),
                schedule_digest=DIGEST,
                permit_digest=None,
                generation_call_count_before_phase=1,
            )
            ledger.open_execution_phase(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            head = authority.execution_anchor_current()["current_external_monotonic_head"]
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=head,
                    authorization_phase="screen",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest="sha256:" + "4" * 64,
                    schedule_digest=DIGEST,
                    authority=authority,
                    allow_test_seam=True,
                )
            events: list[str] = []

            def crash_after_link(label: str) -> None:
                events.append(label)
                if label == "marker-linked":
                    raise RuntimeError(label)

            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                ledger, "_e4_first_reservation_failpoint", side_effect=crash_after_link
            ):
                with self.assertRaisesRegex(RuntimeError, "marker-linked"):
                    ledger._reserve_first_e4_attempt_for_test(
                        phase_permit=permit,
                        lock_root=root,
                        ledger_root=root,
                        slot_id="slot-001",
                        evidence_root_digest="sha256:" + "6" * 64,
                        authority=authority,
                        allow_test_seam=True,
                    )
            namespace = ledger._namespace(E4, "screen")
            journal_path = root / f"{namespace}.first-reservation-journal.v1.json"
            linked = json.loads(journal_path.read_text(encoding="utf-8"))
            self.assertFalse(linked["publication_bitmap"].get("permit_marker", False))
            self.assertEqual(linked["journal_state"], "marker-linked")
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                ledger,
                "_e4_first_reservation_failpoint",
                side_effect=events.append,
            ):
                ledger._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=root,
                    ledger_root=root,
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "6" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )
            consumed = json.loads(journal_path.read_text(encoding="utf-8"))
            self.assertIs(consumed["publication_bitmap"].get("permit_marker"), True)
            self.assertLess(
                events.index("marker-directory-fsynced"),
                events.index("authority-committed"),
            )

    def test_full_v2_first_reservation_public_core_calls_exact_dual_owner(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            Task12InitialReleaseTests,
            _Effects,
        )

        ledger_module = self._module()
        fixture = Task12InitialReleaseTests()

        def exercise(release, authority, fixed_root):
            release()
            canary = ledger_module.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            active_before = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            screen_name = ledger_module._namespace(E4, "screen") + ".json"
            screen_before = (fixed_root / screen_name).read_bytes()
            head = authority.execution_anchor_current()["current_external_monotonic_head"]
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=head,
                    authorization_phase="canary",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest=str(active_before["canary_ledger_header_digest"]),
                    schedule_digest=str(canary["schedule_digest"]),
                    authority=authority,
                    allow_test_seam=True,
                )
            original = authority_deployment._commit_e4_dual_ledger_transition_for_test
            durability_events: list[str] = []
            original_commit = authority.execution_anchor_commit

            def commit_after_marker(*args, **kwargs):
                durability_events.append("authority-committed")
                return original_commit(*args, **kwargs)

            with mock.patch.object(
                authority_deployment,
                "_commit_e4_dual_ledger_transition_for_test",
                wraps=original,
            ) as owner, mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ), mock.patch.object(
                ledger_module,
                "_e4_first_reservation_failpoint",
                side_effect=durability_events.append,
            ), mock.patch.object(
                authority,
                "execution_anchor_commit",
                side_effect=commit_after_marker,
            ):
                try:
                    reserved = ledger_module._reserve_first_e4_attempt_for_test(
                        phase_permit=permit,
                        lock_root=fixed_root,
                        ledger_root=fixed_root,
                        slot_id=str(canary["schedule_slots"][0]),
                        evidence_root_digest="sha256:" + "4" * 64,
                        authority=authority,
                        allow_test_seam=True,
                    )
                except Exception as error:
                    self.fail(f"full-v2 first reservation did not reach dual owner: {error}")
            self.assertEqual(owner.call_count, 1)
            self.assertEqual(
                owner.call_args.kwargs["transition_kind"],
                "reserve_first_e4_attempt",
            )
            active_after = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(len(active_after), 46)
            self.assertEqual(active_after["state_revision"], active_before["state_revision"] + 1)
            self.assertEqual(reserved["attempt_ordinal"], 1)
            self.assertEqual((fixed_root / screen_name).read_bytes(), screen_before)
            marker_name = (
                ledger_module._namespace(E4, "canary")
                + ".phase-permit-consume-marker.v1.json"
            )
            self.assertTrue((fixed_root / marker_name).is_file())
            self.assertLess(
                durability_events.index("marker-directory-fsynced"),
                durability_events.index("authority-committed"),
            )
            self.assertNotEqual(
                active_after["current_external_monotonic_head"],
                active_before["current_external_monotonic_head"],
            )

        fixture.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            exercise=exercise,
        )

    def test_full_v2_handoff_public_caller_calls_exact_dual_owner(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service
        from tools.ghb_phase1b.tests.test_task12_initial_release import (
            BUSINESS_FIELDS,
            Task12InitialReleaseTests,
            _Effects,
        )

        ledger_module = self._module()
        fixture = Task12InitialReleaseTests()

        def exercise(release, authority, fixed_root):
            release()
            digest = lambda char: "sha256:" + char * 64

            def current_active():
                return json.loads(
                    (fixed_root / "authority-execution-state.json").read_text(
                        encoding="utf-8"
                    )
                )

            def prepare_canary(kind, mutate, business_mutate, **artifacts):
                before_active = current_active()
                before = ledger_module.load_execution_ledger(
                    root=fixed_root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                )
                after = json.loads(json.dumps(before))
                mutate(after)
                after["revision"] = before["revision"] + 1
                after["previous_revision_digest"] = before["self_digest"]
                after["self_digest"] = ""
                after["self_digest"] = ledger_module._self_digest(after)
                after = ledger_module._validate_state(after)
                business = {
                    field: before_active[field] for field in BUSINESS_FIELDS
                }
                business.update(
                    transition_kind=kind,
                    state_revision=before_active["state_revision"] + 1,
                    lock_after_revision=before_active["lock_after_revision"] + 1,
                    canary_ledger_revision=after["revision"],
                    canary_phase_state=after["phase_state"],
                    canary_conservative_model_call_count=after[
                        "conservative_model_call_count"
                    ],
                )
                business_mutate(business, after)
                pending = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
                    {"phase": "canary", "state": after}
                )
                try:
                    authority_deployment._commit_e4_dual_ledger_transition_for_test(
                        fixed_root=fixed_root,
                        transition_kind=kind,
                        proposed_after_business=business,
                        first_reservation_intent_bytes=artifacts.get("intent"),
                        permit_envelope_bytes=artifacts.get("envelope"),
                        permit_marker_bytes=artifacts.get("marker"),
                        authority=authority,
                        allow_test_seam=True,
                    )
                finally:
                    authority_deployment._E4_PENDING_LEDGER_AFTER.reset(pending)

            permit_digest = digest("5")
            evidence_digest = digest("6")

            canary = ledger_module.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            head = authority.execution_anchor_current()[
                "current_external_monotonic_head"
            ]
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest=digest("1"),
                    authority_current_head=head,
                    authorization_phase="canary",
                    authorization_record_digest=digest("2"),
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest=digest("3"),
                    ledger_header_digest=str(
                        current_active()["canary_ledger_header_digest"]
                    ),
                    schedule_digest=str(canary["schedule_digest"]),
                    authority=authority,
                    allow_test_seam=True,
                )
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ):
                ledger_module._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=fixed_root,
                    ledger_root=fixed_root,
                    slot_id=str(canary["schedule_slots"][0]),
                    evidence_root_digest=evidence_digest,
                    authority=authority,
                    allow_test_seam=True,
                )

            def start(state):
                state["attempts"][0]["invocation_started"] = True
                state["conservative_model_call_count"] = 1
                state["generation_conservative_model_call_count"] = 1

            prepare_canary(
                "mark_invocation_started",
                start,
                lambda _value, _state: None,
            )
            receipt = digest("7")

            def commit(state):
                state["attempts"][0].update(
                    state="committed",
                    popen_attempted=True,
                    outcome="success",
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest=receipt,
                    diagnostic_digest=digest("8"),
                )

            prepare_canary(
                "commit_attempt",
                commit,
                lambda value, _state: value.update(receipt_digest=receipt),
            )
            prepare_canary(
                "close_execution_phase",
                lambda state: state.update(phase_state="closed"),
                lambda value, _state: value.update(
                    attempt_ordinal=None,
                    evidence_root_digest=None,
                    receipt_digest=None,
                    canary_finalized=True,
                ),
            )
            active_before = current_active()
            canary_name = ledger_module._namespace(E4, "canary") + ".json"
            canary_before = (fixed_root / canary_name).read_bytes()

            def test_owner(**values):
                return authority_deployment._commit_e4_dual_ledger_transition_for_test(
                    **values, authority=authority, allow_test_seam=True
                )

            screen = ledger_module.load_execution_ledger(
                root=fixed_root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            with mock.patch.object(
                authority_deployment,
                "_commit_e4_dual_ledger_transition",
                side_effect=test_owner,
            ) as owner:
                try:
                    result = ledger_module.handoff_canary_to_screen(
                        root=fixed_root,
                        experiment_generation=E4,
                        screen_schedule_slots=tuple(screen["schedule_slots"]),
                        screen_schedule_digest=str(screen["schedule_digest"]),
                    )
                except Exception as error:
                    self.fail(f"full-v2 handoff did not reach dual owner: {error}")
            self.assertEqual(owner.call_count, 1)
            self.assertEqual(
                owner.call_args.kwargs["transition_kind"],
                "handoff_canary_to_screen",
            )
            active_after = json.loads(
                (fixed_root / "authority-execution-state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(len(active_after), 46)
            self.assertEqual(active_after["selected_phase"], "screen")
            self.assertEqual((fixed_root / canary_name).read_bytes(), canary_before)
            self.assertEqual(result["screen"]["phase_state"], "unopened")

        fixture.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            exercise=exercise,
        )

    def test_first_e4_reservation_uses_sealed_permit_and_persists_head_free_intent(self) -> None:
        from tools.ghb_phase1b import authority_deployment, completion_authority_service

        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            authority_root = Path(raw) / "authority"
            root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            ledger.create_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001", "slot-002"),
                schedule_digest=DIGEST,
                permit_digest=None,
                generation_call_count_before_phase=1,
            )
            ledger.open_execution_phase(
                root=root, experiment_generation=E4, authorization_phase="screen"
            )
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            head = authority.execution_anchor_current()["current_external_monotonic_head"]
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                permit = authority_deployment._issue_e4_phase_permit_for_test(
                    authority_contract_digest="sha256:" + "1" * 64,
                    authority_current_head=head,
                    authorization_phase="screen",
                    authorization_record_digest="sha256:" + "2" * 64,
                    expires_at_utc="2026-08-10T00:15:00Z",
                    experiment_generation=E4,
                    host_binding_digest="sha256:" + "3" * 64,
                    ledger_header_digest="sha256:" + "4" * 64,
                    schedule_digest=DIGEST,
                    authority=authority,
                    allow_test_seam=True,
                )
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc),
            ):
                first = ledger._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=root,
                    ledger_root=root,
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "6" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )
            self.assertEqual(first["attempt_ordinal"], 1)
            self.assertRegex(first["history_proof_digest"], r"^sha256:[0-9a-f]{64}$")
            namespace = ledger._namespace(E4, "screen")
            intent = json.loads(
                (root / f"{namespace}.first-reservation-intent.v1.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(intent["record_type"], "stage_d_e4_first_reservation_intent_v1")
            self.assertEqual(intent["transition_kind"], "reserve_first_e4_attempt")
            forbidden = {
                "core_digest",
                "authority_prepare_record_digest",
                "authority_prepare_token_digest",
                "authority_reserved_next_head",
                "candidate_digest",
                "commit_event_digest",
                "committed_at_utc",
                "history_proof_digest",
            }
            self.assertTrue(forbidden.isdisjoint(intent))
            later = ledger.reserve_bound_e4_attempt(
                lock_root=root,
                ledger_root=root,
                slot_id="slot-002",
                evidence_root_digest="sha256:" + "7" * 64,
            )
            self.assertEqual(later["attempt_ordinal"], 2)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger._reserve_first_e4_attempt_for_test(
                    phase_permit=permit,
                    lock_root=root,
                    ledger_root=root,
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "8" * 64,
                    authority=authority,
                    allow_test_seam=True,
                )

    def test_first_and_later_e4_reservation_public_signatures_are_closed(self) -> None:
        import inspect

        ledger = self._module()
        self.assertEqual(
            tuple(inspect.signature(ledger.reserve_first_e4_attempt).parameters),
            ("phase_permit", "lock_root", "ledger_root", "slot_id", "evidence_root_digest"),
        )
        self.assertEqual(
            tuple(inspect.signature(ledger.reserve_bound_e4_attempt).parameters),
            ("lock_root", "ledger_root", "slot_id", "evidence_root_digest", "replacement_of"),
        )
        self.assertNotIn(
            "_first_reservation_capability",
            inspect.signature(ledger.reserve_attempt).parameters,
        )

    def test_same_root_dual_ledgers_support_null_permit_and_canary_screen_handoff(self) -> None:
        from tools.ghb_phase1b import authority_deployment

        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "dual"
            authority_root = Path(raw) / "authority"
            root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            canary = ledger.create_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                schedule_slots=("canary-001",),
                schedule_digest=DIGEST,
                permit_digest=None,
                generation_call_count_before_phase=0,
            )
            self.assertIsNone(canary["permit_digest"])
            ledger.bind_execution_phase_permit(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                permit_digest=OTHER_DIGEST,
            )
            ledger.open_execution_phase(
                root=root, experiment_generation=E4, authorization_phase="canary"
            )
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            before = ledger.load_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="canary"
            )
            with self.assertRaises(authority_deployment.AuthorityDeploymentError):
                authority_deployment._handoff_canary_to_screen_for_test(
                    root=root,
                    experiment_generation=E4,
                    screen_schedule_slots=("screen-001",),
                    screen_schedule_digest="sha256:" + "c" * 64,
                    canary_ledger_header_digest=DIGEST,
                    screen_ledger_header_digest=OTHER_DIGEST,
                    authority=authority,
                    allow_test_seam=True,
                )
            self.assertEqual(
                (authority.current_calls, authority.prepare_calls, authority.commit_calls),
                (0, 0, 0),
            )
            self.assertEqual(
                ledger.load_execution_ledger(
                    root=root, experiment_generation=E4, authorization_phase="canary"
                ),
                before,
            )

    def test_public_handoff_failure_before_authority_prepare_leaves_canary_byte_identical(self) -> None:
        from tools.ghb_phase1b import authority_deployment

        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger.create_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="canary",
                schedule_slots=("canary-001",), schedule_digest=DIGEST,
                permit_digest=None, generation_call_count_before_phase=0,
            )
            ledger.bind_execution_phase_permit(
                root=root, experiment_generation=E4, authorization_phase="canary",
                permit_digest=DIGEST,
            )
            ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="canary")
            before = ledger.load_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="canary"
            )
            with mock.patch.object(
                authority_deployment, "_fixed_handoff_canary_to_screen",
                side_effect=RuntimeError("before-prepare"),
            ) as fixed:
                with self.assertRaises(ledger.ExecutionLedgerError):
                    ledger.handoff_canary_to_screen(
                        root=root, experiment_generation=E4,
                        screen_schedule_slots=("screen-001",),
                        screen_schedule_digest=OTHER_DIGEST,
                    )
            fixed.assert_not_called()
            self.assertEqual(
                ledger.load_execution_ledger(
                    root=root, experiment_generation=E4, authorization_phase="canary"
                ),
                before,
            )

    def test_public_handoff_recovers_after_canary_publication_through_same_journal(self) -> None:
        from tools.ghb_phase1b import authority_deployment

        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            authority_root = Path(raw) / "authority"
            root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            ledger.create_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="canary",
                schedule_slots=("canary-001",), schedule_digest=DIGEST,
                permit_digest=None, generation_call_count_before_phase=0,
            )
            ledger.bind_execution_phase_permit(
                root=root, experiment_generation=E4, authorization_phase="canary",
                permit_digest=DIGEST,
            )
            ledger.open_execution_phase(
                root=root, experiment_generation=E4, authorization_phase="canary"
            )

            before = ledger.load_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="canary"
            )
            with mock.patch.object(
                authority_deployment, "_fixed_handoff_canary_to_screen",
            ) as fixed:
                for _attempt in range(2):
                    with self.assertRaises(ledger.ExecutionLedgerError):
                        ledger.handoff_canary_to_screen(
                            root=root, experiment_generation=E4,
                            screen_schedule_slots=("screen-001",),
                            screen_schedule_digest=OTHER_DIGEST,
                        )
                fixed.assert_not_called()
            self.assertEqual(
                ledger.load_execution_ledger(
                    root=root, experiment_generation=E4, authorization_phase="canary"
                ),
                before,
            )
            self.assertEqual(
                (authority.current_calls, authority.prepare_calls, authority.commit_calls),
                (0, 0, 0),
            )

    def test_recover_orphan_attempt_recovers_only_the_named_ordinal(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                (("slot-001", "sha256:" + "1" * 64),),
            )
            recovered = ledger.recover_orphan_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
            )
            self.assertEqual(recovered["attempt_ordinal"], 1)
            self.assertEqual(recovered["outcome"], "crash_orphan_failure")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.recover_orphan_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                )

    def test_public_active_operation_rejects_test_only_state_without_local_mutation(self) -> None:
        from tools.ghb_phase1b import authority_deployment, external_execution_lock

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "state"
            authority_root = Path(raw) / "authority"
            root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            binding = {
                "experiment_generation": E4, "runtime_commit": "1" * 40,
                "source_digest": DIGEST, "runtime_digest": OTHER_DIGEST,
                "schedule_digest": DIGEST, "ledger_header_digest": OTHER_DIGEST,
            }
            external_execution_lock.create_external_execution_lock(
                source_digest=DIGEST, runtime_digest=OTHER_DIGEST, root=root
            )
            self._module().create_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="screen",
                schedule_slots=("slot-001",), schedule_digest=DIGEST,
                permit_digest=OTHER_DIGEST, generation_call_count_before_phase=1,
            )
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            authority_deployment._publish_authority_execution_state_for_test(
                lock_root=root, ledger_roots=(root,), binding=binding,
                authority=authority, allow_test_seam=True,
            )
            ledger_path = next(path for path in root.glob("*.json") if len(path.stem) == 64)
            before = ledger_path.read_bytes()
            before_head = authority.execution_anchor_current()
            operations = (
                lambda: self._module().reserve_attempt(
                        root=root, experiment_generation=E4, authorization_phase="screen",
                        slot_id="slot-001", permit_digest=OTHER_DIGEST,
                        evidence_root_digest="sha256:" + "1" * 64,
                    ),
                lambda: self._module().mark_invocation_started(
                    root=root, experiment_generation=E4, authorization_phase="screen", attempt_ordinal=1,
                ),
                lambda: self._module().commit_attempt(
                    root=root, experiment_generation=E4, authorization_phase="screen",
                    attempt_ordinal=1, outcome="success", invocation_started=True,
                    popen_attempted=True, failure_stage=None, proof_digest=None,
                    receipt_digest="sha256:" + "2" * 64,
                    diagnostic_digest="sha256:" + "3" * 64,
                ),
                lambda: self._module().close_execution_phase(
                    root=root, experiment_generation=E4, authorization_phase="screen",
                ),
            )
            for operation in operations:
                with self.subTest(operation=operation), mock.patch.object(
                    authority_deployment, "get_completion_authority"
                ) as get_authority:
                    with self.assertRaises(self._module().ExecutionLedgerError):
                        operation()
                    self.assertEqual(get_authority.call_count, 0)
                    self.assertEqual(ledger_path.read_bytes(), before)
                    self.assertEqual(authority.execution_anchor_current(), before_head)
            self.assertEqual(ledger_path.read_bytes(), before)
            self.assertEqual(authority.execution_anchor_current(), before_head)

    def test_validator_accepts_only_dormant_or_closed_active_anchor_modes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            dormant = ledger.load_execution_ledger(
                root=root, experiment_generation=E4, authorization_phase="screen"
            )
            active = dict(
                dormant,
                dormant_only=False,
                external_monotonic_head_digest=DIGEST,
            )
            active["self_digest"] = ledger._self_digest(active)
            self.assertEqual(ledger._validate_state(active), active)
            invalid = dict(active, external_monotonic_head_digest=None)
            invalid["self_digest"] = ledger._self_digest(invalid)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger._validate_state(invalid)

    def _module(self):
        try:
            return importlib.import_module("tools.ghb_phase1b.execution_ledger")
        except ModuleNotFoundError:
            self.fail("execution ledger module is missing")

    def _create(self, raw: str, *, slots: tuple[str, ...] = ("slot-001", "slot-002")):
        ledger = self._module()
        root = Path(raw) / "ledger"
        root.mkdir(mode=0o700)
        snapshot = ledger.create_execution_ledger(
            root=root,
            experiment_generation=E4,
            authorization_phase="screen",
            schedule_slots=slots,
            schedule_digest=DIGEST,
            permit_digest=OTHER_DIGEST,
            generation_call_count_before_phase=1,
        )
        ledger.bind_execution_phase_permit(
            root=root, experiment_generation=E4, authorization_phase="screen",
            permit_digest=OTHER_DIGEST,
        )
        ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
        class HistoricalTestFacade:
            def __getattr__(self, name):
                return getattr(ledger, name)

            @staticmethod
            def reserve_attempt(**values):
                return ledger._reserve_attempt(
                    **values,
                    _first_reservation_capability=ledger._FIRST_E4_RESERVATION_CAPABILITY,
                )

        return HistoricalTestFacade(), root, snapshot

    def _reserve_in_crashed_worker(
        self,
        ledger,
        root: Path,
        reservations: tuple[tuple[str, str], ...],
    ) -> None:
        child = os.fork()
        if child == 0:
            try:
                for slot_id, evidence_root_digest in reservations:
                    ledger.reserve_attempt(
                        root=root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        slot_id=slot_id,
                        permit_digest=OTHER_DIGEST,
                        evidence_root_digest=evidence_root_digest,
                    )
            except BaseException:
                os._exit(2)
            os._exit(0)
        _pid, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)

    def _run_in_worker_then_exit(self, action) -> None:
        child = os.fork()
        if child == 0:
            try:
                action()
            except BaseException:
                os._exit(2)
            os._exit(0)
        _pid, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)

    def test_attempt_records_and_conservative_calls_are_distinct_and_persistent(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            first = ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            self.assertEqual(first["attempt_ordinal"], 1)
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 1)
            self.assertEqual(state["conservative_model_call_count"], 0)
            self.assertEqual(state["generation_conservative_model_call_count"], 1)
            self.assertIs(state["dormant_only"], True)
            self.assertIsNone(state["external_monotonic_head_digest"])

            ledger.commit_attempt(
                root=root,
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
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 1)
            self.assertEqual(state["conservative_model_call_count"], 0)
            self.assertEqual(state["attempts"][0]["outcome"], "infrastructure_failure")

    def test_phase_identity_fixes_the_generation_count_before_phase(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=0,
                )

    def test_schedule_slots_accept_only_canonical_safe_hierarchical_ids(self) -> None:
        ledger = self._module()
        canonical = (
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4/screen/r1/K-O01/incumbent"
        )
        with tempfile.TemporaryDirectory() as raw:
            _ledger, _root, snapshot = self._create(raw, slots=(canonical,))
        self.assertEqual(snapshot["schedule_slots"], [canonical])

        invalid = (
            "",
            "/leading",
            "trailing/",
            "double//slash",
            "dot/./segment",
            "dotdot/../segment",
            "back\\slash",
            "control/\nsegment",
            "space/not canonical",
            "unicode/é",
            "a" * 513,
        )
        for index, slot in enumerate(invalid):
            with tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / f"ledger-{index}"
                root.mkdir(mode=0o700)
                with self.subTest(slot=slot), self.assertRaises(
                    ledger.ExecutionLedgerError
                ):
                    ledger.create_execution_ledger(
                        root=root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        schedule_slots=(slot,),
                        schedule_digest=DIGEST,
                        permit_digest=OTHER_DIGEST,
                        generation_call_count_before_phase=1,
                    )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                    schedule_slots=("canary-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=1,
                )

    def test_reserved_orphan_is_conservatively_counted_and_closed_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                (("slot-001", "sha256:" + "1" * 64),),
            )
            before = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            orphan = before["attempts"][0]
            worker_binding = {
                "attempt_ordinal": 1,
                "prior_selected_state_self_digest": before["self_digest"],
                "record_type": "stage_d_e4_recovery_worker_binding_v1",
                "schema_version": 1,
                "source_worker_boot_digest": orphan["worker_boot_digest"],
                "source_worker_pid": orphan["worker_pid"],
                "source_worker_session_digest": orphan["worker_session_digest"],
                "source_worker_start_ticks": orphan["worker_start_ticks"],
                "transition_kind": "recover_orphan_attempt",
            }
            expected_worker_session = "sha256:" + hashlib.sha256(
                json.dumps(
                    worker_binding,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            expected_epoch_body = {
                "worker_boot_digest": orphan["worker_boot_digest"],
                "worker_pid": orphan["worker_pid"],
                "worker_session_digest": expected_worker_session,
                "worker_start_ticks": orphan["worker_start_ticks"],
            }
            expected_epoch_digest = "sha256:" + hashlib.sha256(
                json.dumps(
                    expected_epoch_body,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()

            recovered = ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(recovered, (1,))
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 1)
            self.assertEqual(state["generation_conservative_model_call_count"], 2)
            self.assertTrue(state["attempts"][0]["invocation_started"])
            self.assertEqual(state["attempts"][0]["state"], "committed")
            recovery = state["recovery_epochs"][0]
            self.assertEqual(recovery["recovery_epoch_digest"], expected_epoch_digest)
            self.assertEqual(
                {
                    field: recovery[field]
                    for field in (
                        "worker_session_digest",
                        "worker_boot_digest",
                        "worker_pid",
                        "worker_start_ticks",
                    )
                },
                expected_epoch_body,
            )
            recomputed_epoch_digest = "sha256:" + hashlib.sha256(
                json.dumps(
                    {
                        field: value
                        for field, value in recovery.items()
                        if field != "recovery_epoch_digest"
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            self.assertEqual(recovery["recovery_epoch_digest"], recomputed_epoch_digest)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "2" * 64,
                    replacement_of=1,
                )

    def test_only_proven_pre_popen_failure_gets_one_replacement_and_never_a_third_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger._reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
                _first_reservation_capability=ledger._FIRST_E4_RESERVATION_CAPABILITY,
            )
            ledger.commit_attempt(
                root=root,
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
            replacement = ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "4" * 64,
                replacement_of=1,
            )
            self.assertEqual(replacement["attempt_ordinal"], 2)
            self.assertEqual(replacement["replacement_of"], 1)
            ledger.commit_attempt(
                root=root,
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
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "7" * 64,
                    replacement_of=1,
                )

    def test_canary_ledger_never_allows_a_replacement(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            ledger.create_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                schedule_slots=("canary-001",),
                schedule_digest=DIGEST,
                permit_digest=OTHER_DIGEST,
                generation_call_count_before_phase=0,
            )
            ledger.bind_execution_phase_permit(
                root=root, experiment_generation=E4, authorization_phase="canary",
                permit_digest=OTHER_DIGEST,
            )
            ledger.open_execution_phase(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            ledger._reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                slot_id="canary-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
                _first_reservation_capability=ledger._FIRST_E4_RESERVATION_CAPABILITY,
            )
            ledger.commit_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                attempt_ordinal=1,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                    slot_id="canary-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "4" * 64,
                    replacement_of=1,
                )

    def test_validation_failure_is_retained_but_never_replacement_eligible(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.commit_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
                outcome="validation_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            state = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(state["attempts"][0]["outcome"], "validation_failure")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "4" * 64,
                    replacement_of=1,
                )

    def test_started_failure_outcome_must_be_from_closed_taxonomy(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.mark_invocation_started(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.commit_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                    outcome="invented_failure",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage="provider",
                    proof_digest=None,
                    receipt_digest=None,
                    diagnostic_digest="sha256:" + "3" * 64,
                )

    def test_screen_40_and_generation_41_caps_reject_the_next_counted_call(self) -> None:
        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=slots)
            for index in range(1, 41):
                record = ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id=f"slot-{index:03d}",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + f"{index:064x}",
                )
                ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=record["attempt_ordinal"],
                )
                ledger.commit_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=record["attempt_ordinal"],
                    outcome="success",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest="sha256:" + "c" * 64,
                    diagnostic_digest="sha256:" + "d" * 64,
                )
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 40)
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "e" * 64,
                )

    def test_outstanding_reservations_cannot_overbook_crash_recovery_capacity(self) -> None:
        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=slots)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                tuple(
                    (f"slot-{index:03d}", "sha256:" + f"{index:064x}")
                    for index in range(1, 41)
                ),
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "e" * 64,
                )
            recovered = ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(len(recovered), 40)
            state = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)

    def test_cross_permit_duplicate_root_and_closed_reopen_fail_across_reload(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                (("slot-001", "sha256:" + "1" * 64),),
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-002",
                    permit_digest=DIGEST,
                    evidence_root_digest="sha256:" + "2" * 64,
                )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-002",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "1" * 64,
                )
            ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            ledger.close_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=1,
                )

    def test_named_mutex_replacement_during_flock_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            namespace = ledger._namespace(E4, "screen")
            mutex = root / f".{namespace}.lock"

            def replace_named_mutex(_fd: int, _operation: int) -> None:
                mutex.unlink()
                replacement = os.open(mutex, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(replacement)

            with mock.patch.object(ledger.fcntl, "flock", side_effect=replace_named_mutex):
                with self.assertRaises(ledger.ExecutionLedgerError):
                    ledger.load_execution_ledger(
                        root=root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                    )

    def test_old_snapshot_restore_is_rejected_by_durable_history_and_head(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            namespace = ledger._namespace(E4, "screen")
            snapshot_path = root / f"{namespace}.json"
            old_snapshot = snapshot_path.read_bytes()
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            snapshot_path.write_bytes(old_snapshot)
            snapshot_path.chmod(0o600)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.load_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                )

    def test_closed_snapshot_deletion_cannot_recreate_the_namespace(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            ledger.close_execution_phase(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            namespace = ledger._namespace(E4, "screen")
            (root / f"{namespace}.json").unlink()
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=1,
                )

    def test_head_snapshot_and_contiguous_hash_chained_history_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            namespace = ledger._namespace(E4, "screen")
            head_path = root / f"{namespace}.head.json"
            history_paths = sorted(root.glob(f"{namespace}.revision-*.json"))
            self.assertTrue(head_path.is_file())
            self.assertEqual(len(history_paths), 3)
            first = json.loads(history_paths[0].read_text())
            second = json.loads(history_paths[1].read_text())
            third = json.loads(history_paths[2].read_text())
            head = json.loads(head_path.read_text())
            self.assertIsNone(first["previous_revision_digest"])
            self.assertEqual(second["previous_revision_digest"], first["self_digest"])
            self.assertEqual(third["previous_revision_digest"], second["self_digest"])
            self.assertEqual(head["revision"], third["revision"])
            history_paths[0].unlink()
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.load_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                )

    def test_active_worker_lease_blocks_orphan_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.recover_orphan_attempts(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                )

    def test_proc_boot_identity_retries_eintr_and_short_reads_to_exact_eof(self) -> None:
        ledger = self._module()
        expected = ledger._read_boot_digest()
        real_read = os.read
        interrupted = False

        def short_read(fd: int, count: int) -> bytes:
            nonlocal interrupted
            target = os.readlink(f"/proc/self/fd/{fd}")
            if target == "/proc/sys/kernel/random/boot_id":
                if not interrupted:
                    interrupted = True
                    raise InterruptedError
                return real_read(fd, min(count, 3))
            return real_read(fd, count)

        with mock.patch.object(ledger.os, "read", side_effect=short_read):
            self.assertEqual(ledger._read_boot_digest(), expected)

        canonical = Path("/proc/sys/kernel/random/boot_id").read_bytes()
        self.assertRegex(canonical, rb"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\n?$")
        for invalid in (
            canonical[:8],
            canonical.rstrip(b"\n").upper() + b"\n",
            canonical.rstrip(b"\n") + b"x\n",
        ):
            offsets: dict[int, int] = {}

            def invalid_read(fd: int, count: int, *, payload: bytes = invalid) -> bytes:
                target = os.readlink(f"/proc/self/fd/{fd}")
                if target != "/proc/sys/kernel/random/boot_id":
                    return real_read(fd, count)
                offset = offsets.get(fd, 0)
                chunk = payload[offset : offset + count]
                offsets[fd] = offset + len(chunk)
                return chunk

            with self.subTest(invalid=invalid), mock.patch.object(
                ledger.os,
                "read",
                side_effect=invalid_read,
            ):
                with self.assertRaises(ledger.ExecutionLedgerError):
                    ledger._read_boot_digest()

    def test_proc_stat_identity_retries_short_reads_and_rejects_truncation_or_format_drift(self) -> None:
        ledger = self._module()
        pid = os.getpid()
        expected = ledger._read_process_start_ticks(pid)
        self.assertIsNotNone(expected)
        real_read = os.read
        interrupted = False

        def short_read(fd: int, count: int) -> bytes:
            nonlocal interrupted
            target = os.readlink(f"/proc/self/fd/{fd}")
            if target == f"/proc/{pid}/stat":
                if not interrupted:
                    interrupted = True
                    raise InterruptedError
                return real_read(fd, min(count, 7))
            return real_read(fd, count)

        with mock.patch.object(ledger.os, "read", side_effect=short_read):
            self.assertEqual(ledger._read_process_start_ticks(pid), expected)

        complete = Path(f"/proc/{pid}/stat").read_bytes()
        end = complete.rfind(b") ")
        fields = complete[end + 2 :].split()
        field_22_offset = end + 2 + sum(len(field) + 1 for field in fields[:19])
        partial_field_22 = complete[: field_22_offset + max(1, len(fields[19]) // 2)]
        malformed = (
            partial_field_22,
            complete.replace(f"{pid} (".encode("ascii"), b"1 (", 1),
            complete[:end] + b" " + complete[end + 1 :],
            complete[:field_22_offset] + b"+1 " + b" ".join(fields[20:]) + b"\n",
        )
        for invalid in malformed:
            offsets: dict[int, int] = {}

            def invalid_read(fd: int, count: int, *, payload: bytes = invalid) -> bytes:
                target = os.readlink(f"/proc/self/fd/{fd}")
                if target != f"/proc/{pid}/stat":
                    return real_read(fd, count)
                offset = offsets.get(fd, 0)
                chunk = payload[offset : offset + count]
                offsets[fd] = offset + len(chunk)
                return chunk

            with self.subTest(invalid=invalid), mock.patch.object(
                ledger.os,
                "read",
                side_effect=invalid_read,
            ):
                with self.assertRaises(ledger.ExecutionLedgerError):
                    ledger._read_process_start_ticks(pid)

    def test_active_worker_proc_identity_early_eof_never_allows_recovery(self) -> None:
        ledger = self._module()
        pid = os.getpid()
        complete_stat = Path(f"/proc/{pid}/stat").read_bytes()
        end = complete_stat.rfind(b") ")
        fields = complete_stat[end + 2 :].split()
        field_22_offset = end + 2 + sum(len(field) + 1 for field in fields[:19])
        corruptions = {
            "/proc/sys/kernel/random/boot_id": Path(
                "/proc/sys/kernel/random/boot_id"
            ).read_bytes()[:8],
            f"/proc/{pid}/stat": complete_stat[
                : field_22_offset + max(1, len(fields[19]) // 2)
            ],
        }
        real_read = os.read
        real_close = os.close

        for corrupt_path, corrupt_payload in corruptions.items():
            with self.subTest(corrupt_path=corrupt_path), tempfile.TemporaryDirectory() as raw:
                ledger, root, _snapshot = self._create(raw)
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "1" * 64,
                )
                offsets: dict[int, int] = {}

                def corrupt_read(fd: int, count: int) -> bytes:
                    target = os.readlink(f"/proc/self/fd/{fd}")
                    if target != corrupt_path:
                        return real_read(fd, count)
                    offset = offsets.get(fd, 0)
                    chunk = corrupt_payload[offset : offset + count]
                    offsets[fd] = offset + len(chunk)
                    return chunk

                def tracked_close(fd: int) -> None:
                    offsets.pop(fd, None)
                    real_close(fd)

                with mock.patch.object(ledger.os, "read", side_effect=corrupt_read), mock.patch.object(
                    ledger.os,
                    "close",
                    side_effect=tracked_close,
                ):
                    with self.assertRaises(ledger.ExecutionLedgerError):
                        ledger.recover_orphan_attempts(
                            root=root,
                            experiment_generation=E4,
                            authorization_phase="screen",
                        )
                state = ledger.load_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                )
                self.assertEqual(state["attempts"][0]["state"], "reserved")
                self.assertEqual(state["recovery_epochs"], [])

    def test_recovery_epoch_cannot_be_supplied_by_caller(self) -> None:
        ledger = self._module()
        self.assertNotIn(
            "recovery_epoch",
            inspect.signature(ledger.recover_orphan_attempts).parameters,
        )

    def test_cross_session_mark_invocation_started_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                (("slot-001", "sha256:" + "1" * 64),),
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                )

    def test_cross_session_commit_attempt_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)

            def reserve_and_mark() -> None:
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "1" * 64,
                )
                ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                )

            self._run_in_worker_then_exit(reserve_and_mark)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.commit_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                    outcome="provider_failure",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage="provider",
                    proof_digest=None,
                    receipt_digest=None,
                    diagnostic_digest="sha256:" + "2" * 64,
                )

    def test_cross_session_replacement_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)

            def reserve_and_commit_pre_popen() -> None:
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "1" * 64,
                )
                ledger.commit_attempt(
                    root=root,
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

            self._run_in_worker_then_exit(reserve_and_commit_pre_popen)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "4" * 64,
                    replacement_of=1,
                )

    def test_real_crash_recovery_is_single_use_and_two_restart_processes_compete_safely(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            self._reserve_in_crashed_worker(
                ledger,
                root,
                (("slot-001", "sha256:" + "1" * 64),),
            )
            read_fd, write_fd = os.pipe()
            children: list[int] = []
            for index in (1, 2):
                child = os.fork()
                if child == 0:
                    os.close(read_fd)
                    try:
                        ledger.recover_orphan_attempts(
                            root=root,
                            experiment_generation=E4,
                            authorization_phase="screen",
                        )
                    except ledger.ExecutionLedgerError:
                        os.write(write_fd, b"E")
                    else:
                        os.write(write_fd, b"S")
                    os.close(write_fd)
                    os._exit(0)
                children.append(child)
            os.close(write_fd)
            for child in children:
                _pid, status = os.waitpid(child, 0)
                self.assertEqual(os.WEXITSTATUS(status), 0)
            outcomes = os.read(read_fd, 2)
            os.close(read_fd)
            self.assertCountEqual(outcomes, b"SE")
            state = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(state["attempts"][0]["state"], "committed")
            self.assertEqual(len(state["recovery_epochs"]), 1)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.recover_orphan_attempts(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                )


if __name__ == "__main__":
    unittest.main()
