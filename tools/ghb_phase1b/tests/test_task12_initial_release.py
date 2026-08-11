from __future__ import annotations

import hashlib
import inspect
import json
import os
import stat
import tempfile
import unittest
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Mapping, get_type_hints
from unittest import mock

from tools.ghb_phase1b import authority_deployment, execution_ledger, generation_termination
from tools.ghb_phase1b.authority_deployment import AuthorityDeploymentError
from tools.ghb_phase1b.generation_termination import (
    ExternalCompletionAuthority,
    GenerationTerminationError,
)


PACKET_FIELDS = (
    "approved_fixed_root",
    "authority_contract_digest",
    "authority_socket_path",
    "expected_authority_peer_gid",
    "expected_authority_peer_uid",
    "freeze_commit_oid",
    "freeze_tree_oid",
    "host_binding_digest",
    "lock_before_revision",
    "lock_before_self_digest",
    "pushed_commit_oid",
    "pushed_tree_oid",
    "record_type",
    "repository_gid",
    "repository_uid",
    "runtime_digest",
    "schema_version",
    "self_digest",
    "source_digest",
    "task10_binding_digest",
    "task11_review_digest",
    "task9_canary_header_file_digest",
    "task9_screen_header_file_digest",
    "task9_screen_schedule_file_digest",
    "task9_source_freeze_file_digest",
)

ACTIVE_STATE_V2_FIELDS = (
    "attempt_ordinal",
    "authority_uid",
    "canary_conservative_model_call_count",
    "canary_finalized",
    "canary_ledger_head_self_digest",
    "canary_ledger_header_digest",
    "canary_ledger_revision",
    "canary_ledger_self_digest",
    "canary_model_call_cap",
    "canary_phase_state",
    "canary_schedule_digest",
    "current_external_monotonic_head",
    "evidence_root_digest",
    "experiment_generation",
    "first_reservation_intent_digest",
    "generation_call_count_before_phase",
    "generation_model_call_cap",
    "issue_event_digest",
    "lock_after_revision",
    "lock_after_self_digest",
    "lock_before_revision",
    "lock_before_self_digest",
    "permit_consume_marker_self_digest",
    "permit_digest",
    "previous_external_monotonic_head",
    "publication_status",
    "receipt_digest",
    "record_type",
    "runtime_commit",
    "runtime_digest",
    "schema_version",
    "screen_conservative_model_call_count",
    "screen_ledger_head_self_digest",
    "screen_ledger_header_digest",
    "screen_ledger_revision",
    "screen_ledger_self_digest",
    "screen_model_call_cap",
    "screen_phase_state",
    "screen_schedule_digest",
    "selected_phase",
    "self_digest",
    "source_digest",
    "state_revision",
    "test_only",
    "transition_core_digest",
    "transition_kind",
)

CORE_FIELDS = (
    "active_state_before_bytes_digest",
    "canary_head_before_bytes_digest",
    "canary_header_before_bytes_digest",
    "canary_history_before_bytes_digest",
    "canary_snapshot_before_bytes_digest",
    "first_reservation_intent_bytes_digest",
    "fixed_root_binding_digest",
    "lock_before_bytes_digest",
    "permit_envelope_bytes_digest",
    "proposed_after_business",
    "record_type",
    "schema_version",
    "screen_head_before_bytes_digest",
    "screen_header_before_bytes_digest",
    "screen_history_before_bytes_digest",
    "screen_snapshot_before_bytes_digest",
    "task12_packet_digest",
    "test_only",
    "transition_kind",
)

BUSINESS_FIELDS = (
    "attempt_ordinal",
    "canary_conservative_model_call_count",
    "canary_finalized",
    "canary_ledger_header_digest",
    "canary_ledger_revision",
    "canary_model_call_cap",
    "canary_phase_state",
    "canary_schedule_digest",
    "evidence_root_digest",
    "experiment_generation",
    "first_reservation_intent_digest",
    "generation_call_count_before_phase",
    "generation_model_call_cap",
    "issue_event_digest",
    "lock_after_revision",
    "permit_consume_marker_self_digest",
    "permit_digest",
    "receipt_digest",
    "runtime_commit",
    "runtime_digest",
    "screen_conservative_model_call_count",
    "screen_ledger_header_digest",
    "screen_ledger_revision",
    "screen_model_call_cap",
    "screen_phase_state",
    "screen_schedule_digest",
    "selected_phase",
    "source_digest",
    "state_revision",
    "transition_kind",
)

CANDIDATE_FIELDS = (
    "active_state_before_bytes_digest",
    "authority_prepare_record_digest",
    "canary_head_before_bytes_digest",
    "canary_header_before_bytes_digest",
    "canary_history_before_bytes_digest",
    "canary_snapshot_before_bytes_digest",
    "candidate_digest",
    "core_digest",
    "expected_previous_head",
    "final_active_state",
    "final_active_state_bytes_digest",
    "final_active_state_self_digest",
    "final_canary_head",
    "final_canary_head_bytes_digest",
    "final_canary_head_self_digest",
    "final_canary_header",
    "final_canary_header_bytes_digest",
    "final_canary_history_bytes_digest",
    "final_canary_snapshot",
    "final_canary_snapshot_bytes_digest",
    "final_canary_snapshot_self_digest",
    "final_lock",
    "final_lock_bytes_digest",
    "final_lock_self_digest",
    "final_permit_consume_marker_bytes_digest",
    "final_screen_head",
    "final_screen_head_bytes_digest",
    "final_screen_head_self_digest",
    "final_screen_header",
    "final_screen_header_bytes_digest",
    "final_screen_history_bytes_digest",
    "final_screen_snapshot",
    "final_screen_snapshot_bytes_digest",
    "final_screen_snapshot_self_digest",
    "first_reservation_intent_bytes_digest",
    "fixed_root_binding_digest",
    "lock_before_bytes_digest",
    "permit_envelope_bytes_digest",
    "prepare_token_digest",
    "record_type",
    "reserved_next_head",
    "schema_version",
    "screen_head_before_bytes_digest",
    "screen_header_before_bytes_digest",
    "screen_history_before_bytes_digest",
    "screen_snapshot_before_bytes_digest",
    "task12_packet_digest",
    "test_only",
    "transition_kind",
)

JOURNAL_FIELDS = (
    "authority_expected_previous_head",
    "authority_prepare_record_digest",
    "authority_prepare_token_digest",
    "authority_reserved_next_head",
    "candidate_digest",
    "core_digest",
    "fixed_root_binding_digest",
    "journal_state",
    "prepare_attempted",
    "publication_bitmap",
    "record_type",
    "schema_version",
    "self_digest",
    "task12_packet_digest",
    "transition_kind",
)

RESULT_FIELDS = (
    "active_state_self_digest",
    "authority_uid",
    "canary_conservative_model_call_count",
    "canary_ledger_head_self_digest",
    "canary_ledger_self_digest",
    "candidate_digest",
    "current_external_monotonic_head",
    "fixed_root_binding_digest",
    "previous_external_monotonic_head",
    "publication_status",
    "record_type",
    "schema_version",
    "screen_conservative_model_call_count",
    "screen_ledger_head_self_digest",
    "screen_ledger_self_digest",
    "self_digest",
    "task12_packet_digest",
)

VERIFICATION_FIELDS = (
    "active_state_self_digest",
    "authority_uid",
    "canary_conservative_model_call_count",
    "canary_ledger_head_self_digest",
    "canary_ledger_self_digest",
    "current_external_monotonic_head",
    "fixed_root_binding_digest",
    "publication_status",
    "record_type",
    "schema_version",
    "screen_conservative_model_call_count",
    "screen_ledger_head_self_digest",
    "screen_ledger_self_digest",
    "selected_phase",
    "self_digest",
    "task12_packet_digest",
    "transition_core_digest",
    "verified",
)


class _Effects:
    def __init__(self) -> None:
        self.authority = 0
        self.socket = 0
        self.adapter = 0
        self.process = 0
        self.provider = 0
        self.network = 0
        self.model = 0

    def all_zero(self) -> bool:
        return not any(vars(self).values())


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _self_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


class Task12InitialReleaseTests(unittest.TestCase):
    def test_all_eight_transitions_preserve_full_v2_and_nonselected_ledger(self) -> None:
        from tools.ghb_phase1b import completion_authority_service

        observed: list[str] = []
        digest = lambda text: "sha256:" + hashlib.sha256(text.encode("ascii")).hexdigest()

        def exercise_chain(release, authority, fixed_root, *, orphan: bool) -> None:
            release()

            def active() -> dict[str, object]:
                return json.loads(
                    (fixed_root / "authority-execution-state.json").read_text(
                        encoding="utf-8"
                    )
                )

            def ledger(phase: str) -> dict[str, object]:
                return execution_ledger.load_execution_ledger(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase=phase,
                )

            def reserve_mutation(tag: str, *, reuse_permit: bool = False):
                permit_digest = digest(f"permit-{tag}")
                evidence_digest = digest(f"evidence-{tag}")

                def mutate(state: dict[str, object]) -> None:
                    if not reuse_permit:
                        state["permit_digest"] = permit_digest
                    actual_permit = state["permit_digest"]
                    ordinal = len(state["attempts"]) + 1
                    slot = state["schedule_slots"][ordinal - 1]
                    state["attempts"].append(
                        {
                            "attempt_ordinal": ordinal,
                            "slot_id": slot,
                            "permit_digest": actual_permit,
                            "evidence_root_digest": evidence_digest,
                            "replacement_of": None,
                            "state": "reserved",
                            "invocation_started": None,
                            "popen_attempted": None,
                            "outcome": None,
                            "failure_stage": None,
                            "proof_digest": None,
                            "receipt_digest": None,
                            "diagnostic_digest": None,
                            **execution_ledger._current_worker_lease(),
                            "recovery_epoch": None,
                        }
                    )
                    state["attempt_record_count"] = len(state["attempts"])
                    state["next_attempt_ordinal"] = ordinal + 1

                return mutate, permit_digest, evidence_digest

            def perform(
                kind: str,
                *,
                phase: str,
                mutate,
                business_mutate,
                intent: bytes | None = None,
                envelope: bytes | None = None,
                marker: bytes | None = None,
                record: bool = True,
            ) -> dict[str, object]:
                before_active = active()
                before_state = ledger(phase)
                other = "screen" if phase == "canary" else "canary"
                other_name = (
                    execution_ledger._namespace(
                        "ghb-stage-d-g10-gpt-5p6-sol-high-e4", other
                    )
                    + ".json"
                )
                nonselected_before = (fixed_root / other_name).read_bytes()
                proposed = json.loads(json.dumps(before_state))
                mutate(proposed)
                proposed["revision"] = int(before_state["revision"]) + 1
                proposed["previous_revision_digest"] = before_state["self_digest"]
                proposed["self_digest"] = ""
                proposed["self_digest"] = execution_ledger._self_digest(proposed)
                proposed = execution_ledger._validate_state(proposed)
                business = {field: before_active[field] for field in BUSINESS_FIELDS}
                business.update(
                    transition_kind=kind,
                    state_revision=int(before_active["state_revision"]) + 1,
                    lock_after_revision=int(before_active["lock_after_revision"]) + 1,
                    **{
                        f"{phase}_ledger_revision": proposed["revision"],
                        f"{phase}_conservative_model_call_count": proposed[
                            "conservative_model_call_count"
                        ],
                        f"{phase}_phase_state": proposed["phase_state"],
                    },
                )
                business_mutate(business, proposed)
                previous_head = authority.execution_anchor_current()[
                    "current_external_monotonic_head"
                ]
                prepare_before = authority.prepare_calls
                commit_before = authority.commit_calls
                pending = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
                    {"phase": phase, "state": proposed}
                )
                try:
                    after_active = authority_deployment._commit_e4_dual_ledger_transition_for_test(
                        fixed_root=fixed_root,
                        transition_kind=kind,
                        proposed_after_business=business,
                        first_reservation_intent_bytes=intent,
                        permit_envelope_bytes=envelope,
                        permit_marker_bytes=marker,
                        authority=authority,
                        allow_test_seam=True,
                    )
                finally:
                    authority_deployment._E4_PENDING_LEDGER_AFTER.reset(pending)
                self.assertEqual(len(after_active), 46)
                self.assertEqual((fixed_root / other_name).read_bytes(), nonselected_before)
                self.assertNotEqual(
                    after_active["current_external_monotonic_head"], previous_head
                )
                self.assertEqual(authority.prepare_calls - prepare_before, 1)
                self.assertEqual(authority.commit_calls - commit_before, 1)
                self.assertEqual(
                    after_active["state_revision"] - before_active["state_revision"], 1
                )
                self.assertEqual(ledger(phase)["revision"] - before_state["revision"], 1)
                if record:
                    observed.append(kind)
                return after_active

            def perform_public(
                kind: str,
                *,
                phase: str,
                invoke,
                record: bool = True,
            ) -> dict[str, object]:
                before_active = active()
                before_state = ledger(phase)
                other = "screen" if phase == "canary" else "canary"
                other_name = (
                    execution_ledger._namespace(
                        "ghb-stage-d-g10-gpt-5p6-sol-high-e4", other
                    )
                    + ".json"
                )
                nonselected_before = (fixed_root / other_name).read_bytes()
                previous_head = authority.execution_anchor_current()[
                    "current_external_monotonic_head"
                ]
                prepare_before = authority.prepare_calls
                commit_before = authority.commit_calls

                def test_owner(**values):
                    return authority_deployment._commit_e4_dual_ledger_transition_for_test(
                        **values, authority=authority, allow_test_seam=True
                    )

                with mock.patch.object(
                    authority_deployment,
                    "_commit_e4_dual_ledger_transition",
                    side_effect=test_owner,
                ) as owner:
                    invoke()
                self.assertEqual(owner.call_count, 1)
                self.assertEqual(owner.call_args.kwargs["transition_kind"], kind)
                after_active = active()
                self.assertEqual(len(after_active), 46)
                self.assertEqual((fixed_root / other_name).read_bytes(), nonselected_before)
                self.assertNotEqual(
                    after_active["current_external_monotonic_head"], previous_head
                )
                self.assertEqual(authority.prepare_calls - prepare_before, 1)
                self.assertEqual(authority.commit_calls - commit_before, 1)
                self.assertEqual(
                    after_active["state_revision"] - before_active["state_revision"], 1
                )
                self.assertEqual(ledger(phase)["revision"] - before_state["revision"], 1)
                if record:
                    observed.append(kind)
                return after_active

            def first_reserve(phase: str, tag: str, *, record: bool = True) -> None:
                before_active = active()
                before_state = ledger(phase)
                other = "screen" if phase == "canary" else "canary"
                other_name = (
                    execution_ledger._namespace(
                        "ghb-stage-d-g10-gpt-5p6-sol-high-e4", other
                    )
                    + ".json"
                )
                nonselected_before = (fixed_root / other_name).read_bytes()
                prepare_before = authority.prepare_calls
                commit_before = authority.commit_calls
                with mock.patch.object(
                    completion_authority_service,
                    "_utc_now",
                    return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
                ):
                    permit = authority_deployment._issue_e4_phase_permit_for_test(
                        authority_contract_digest="sha256:" + "1" * 64,
                        authority_current_head=before_active[
                            "current_external_monotonic_head"
                        ],
                        authorization_phase=phase,
                        authorization_record_digest="sha256:" + "2" * 64,
                        expires_at_utc="2026-08-10T00:15:00Z",
                        experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                        host_binding_digest="sha256:" + "3" * 64,
                        ledger_header_digest=before_active[
                            f"{phase}_ledger_header_digest"
                        ],
                        schedule_digest=before_state["schedule_digest"],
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
                        slot_id=before_state["schedule_slots"][0],
                        evidence_root_digest=digest("evidence-" + tag),
                        authority=authority,
                        allow_test_seam=True,
                    )
                after_active = active()
                self.assertEqual(len(after_active), 46)
                self.assertEqual((fixed_root / other_name).read_bytes(), nonselected_before)
                self.assertNotEqual(
                    after_active["current_external_monotonic_head"],
                    before_active["current_external_monotonic_head"],
                )
                self.assertEqual(authority.prepare_calls - prepare_before, 1)
                self.assertEqual(authority.commit_calls - commit_before, 1)
                self.assertEqual(
                    after_active["state_revision"] - before_active["state_revision"], 1
                )
                self.assertEqual(ledger(phase)["revision"] - before_state["revision"], 1)
                if record:
                    observed.append("reserve_first_e4_attempt")

            def mark(phase: str, *, record: bool = True) -> None:
                def mutate(state) -> None:
                    state["attempts"][-1]["invocation_started"] = True
                    state["conservative_model_call_count"] += 1
                    state["generation_conservative_model_call_count"] += 1

                perform(
                    "mark_invocation_started",
                    phase=phase,
                    mutate=mutate,
                    business_mutate=lambda _value, _state: None,
                    record=record,
                )

            first_reserve("canary", "canary", record=not orphan)
            if orphan:
                perform_public(
                    "mark_invocation_started",
                    phase="canary",
                    invoke=lambda: execution_ledger.mark_invocation_started(
                        root=fixed_root,
                        experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                        authorization_phase="canary",
                        attempt_ordinal=1,
                    ),
                    record=False,
                )

                def recover_public() -> None:
                    with mock.patch.object(
                        execution_ledger, "_worker_may_be_active", return_value=False
                    ):
                        execution_ledger.recover_orphan_attempt(
                            root=fixed_root,
                            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                            authorization_phase="canary",
                            attempt_ordinal=1,
                        )

                perform_public(
                    "recover_orphan_attempt",
                    phase="canary",
                    invoke=recover_public,
                )
                return

            perform_public(
                "mark_invocation_started",
                phase="canary",
                invoke=lambda: execution_ledger.mark_invocation_started(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="canary",
                    attempt_ordinal=1,
                ),
            )

            receipt = digest("canary-receipt")

            def commit(state) -> None:
                state["attempts"][-1].update(
                    state="committed",
                    popen_attempted=True,
                    outcome="success",
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest=receipt,
                    diagnostic_digest=digest("canary-diagnostic"),
                )

            perform_public(
                "commit_attempt",
                phase="canary",
                invoke=lambda: execution_ledger.commit_attempt(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="canary",
                    attempt_ordinal=1,
                    outcome="success",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest=receipt,
                    diagnostic_digest=digest("canary-diagnostic"),
                ),
            )
            perform_public(
                "close_execution_phase",
                phase="canary",
                invoke=lambda: execution_ledger.close_execution_phase(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="canary",
                ),
            )
            screen_before_handoff = ledger("screen")
            perform_public(
                "handoff_canary_to_screen",
                phase="screen",
                invoke=lambda: execution_ledger.handoff_canary_to_screen(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    screen_schedule_slots=tuple(screen_before_handoff["schedule_slots"]),
                    screen_schedule_digest=screen_before_handoff["schedule_digest"],
                ),
            )
            perform_public(
                "open_execution_phase",
                phase="screen",
                invoke=lambda: execution_ledger.open_execution_phase(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="screen",
                ),
            )
            first_reserve("screen", "screen", record=False)
            evidence = digest("evidence-screen-bound")
            screen_state = ledger("screen")
            perform_public(
                "reserve_attempt",
                phase="screen",
                invoke=lambda: execution_ledger.reserve_attempt(
                    root=fixed_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="screen",
                    slot_id=screen_state["schedule_slots"][1],
                    permit_digest=screen_state["permit_digest"],
                    evidence_root_digest=evidence,
                ),
            )

        effects = _Effects()
        self.invoke_local_release(
            mutate=lambda _context: None,
            effects=effects,
            exercise=lambda release, authority, root: exercise_chain(
                release, authority, root, orphan=False
            ),
        )
        self.invoke_local_release(
            mutate=lambda _context: None,
            effects=effects,
            exercise=lambda release, authority, root: exercise_chain(
                release, authority, root, orphan=True
            ),
        )
        self.assertEqual(
            observed,
            [
                "reserve_first_e4_attempt",
                "mark_invocation_started",
                "commit_attempt",
                "close_execution_phase",
                "handoff_canary_to_screen",
                "open_execution_phase",
                "reserve_attempt",
                "recover_orphan_attempt",
            ],
        )

    def fixed_root_pin_mutations(self):
        def absent(provider, _private_provider) -> None:
            with tempfile.TemporaryDirectory() as raw, mock.patch.object(
                generation_termination, "_E4_FIXED_ROOT_PIN", Path(raw) / "missing"
            ):
                provider()

        def capability(_provider, private_provider) -> None:
            with tempfile.TemporaryDirectory() as raw:
                private_provider(fixed_root=Path(raw), allow_test_seam=False)

        def mode(_provider, private_provider) -> None:
            with tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "root"
                root.mkdir(mode=0o755)
                private_provider(fixed_root=root, allow_test_seam=True)

        def symlink(_provider, private_provider) -> None:
            with tempfile.TemporaryDirectory() as raw:
                target = Path(raw) / "target"
                target.mkdir(mode=0o700)
                link = Path(raw) / "link"
                link.symlink_to(target, target_is_directory=True)
                private_provider(fixed_root=link, allow_test_seam=True)

        for name, invoke in (
            ("pin-absent", absent),
            ("private-capability", capability),
            ("private-mode", mode),
            ("private-symlink", symlink),
        ):
            yield SimpleNamespace(name=name, invoke=invoke)

    def prepare_and_commit_response_mutations(self):
        class _DictSubclass(dict):
            pass

        def prepare(name, mutate):
            def invoke(client) -> None:
                original = self._prepare_response
                try:
                    value = dict(original)
                    mutate(value)
                    self._prepare_response = value
                    client.execution_anchor_prepare(self.previous_head, self.initial_core)
                finally:
                    self._prepare_response = original
            return SimpleNamespace(name=name, invoke=invoke)

        def commit(name, mutate):
            def invoke(client) -> None:
                original = self._commit_response
                try:
                    value = dict(original)
                    mutate(value)
                    self._commit_response = value
                    client.execution_anchor_commit(self.prepare_token, self.initial_candidate)
                finally:
                    self._commit_response = original
            return SimpleNamespace(name=name, invoke=invoke)

        mutations = [
            prepare("prepare-missing", lambda value: value.pop("prepare_token_digest")),
            prepare("prepare-extra", lambda value: value.__setitem__("extra", None)),
            prepare("prepare-bool-head", lambda value: value.__setitem__("reserved_next_head", True)),
            prepare("prepare-wrong-core", lambda value: value.__setitem__("core_digest", "sha256:" + "9" * 64)),
            prepare("prepare-wrong-token", lambda value: value.__setitem__("prepare_token", "z" * 64)),
            commit("commit-missing", lambda value: value.pop("publication_status")),
            commit("commit-extra", lambda value: value.__setitem__("extra", None)),
            commit("commit-bool-uid", lambda value: value.__setitem__("authority_uid", True)),
            commit("commit-wrong-candidate", lambda value: value.__setitem__("candidate_digest", "sha256:" + "8" * 64)),
            commit("commit-wrong-previous", lambda value: value.__setitem__("previous_external_monotonic_head", "sha256:" + "7" * 64)),
            commit("commit-wrong-current", lambda value: value.__setitem__("current_external_monotonic_head", "sha256:" + "6" * 64)),
            commit("commit-wrong-status", lambda value: value.__setitem__("publication_status", "prepared")),
        ]
        for mutation in mutations:
            yield mutation
        self._prepare_response = _DictSubclass(self._prepare_response)
        yield SimpleNamespace(
            name="prepare-subclass",
            invoke=lambda client: client.execution_anchor_prepare(self.previous_head, self.initial_core),
        )

    def test_fixed_root_provider_and_external_client_responses_are_closed(self) -> None:
        provider = getattr(generation_termination, "configured_e4_fixed_root", None)
        private_provider = getattr(generation_termination, "_configured_e4_fixed_root_for_test", None)
        with self.subTest(contract="root-provider"):
            self.assertTrue(callable(provider))
            self.assertTrue(callable(private_provider))
            self.assertEqual(tuple(inspect.signature(provider).parameters), ())
            self.assertEqual(get_type_hints(provider), {"return": Path})
            for mutation in self.fixed_root_pin_mutations():
                with self.assertRaises(GenerationTerminationError):
                    mutation.invoke(provider, private_provider)
        digest = lambda char: "sha256:" + char * 64
        self.previous_head = digest("1")
        self.prepare_token = "a" * 64
        self.initial_core = {"record_type": "stage_d_e4_dual_ledger_transition_core_v1"}
        self.initial_candidate = {
            "candidate_digest": digest("2"),
            "expected_previous_head": self.previous_head,
            "reserved_next_head": digest("3"),
        }
        self._prepare_response = {
            "authority_prepare_record_digest": digest("4"),
            "core_digest": "sha256:" + hashlib.sha256(_canonical(self.initial_core)).hexdigest(),
            "prepare_token": self.prepare_token,
            "prepare_token_digest": "sha256:" + hashlib.sha256(self.prepare_token.encode()).hexdigest(),
            "reserved_next_head": self.initial_candidate["reserved_next_head"],
        }
        self._commit_response = {
            "authority_uid": 4242,
            "candidate_digest": self.initial_candidate["candidate_digest"],
            "current_external_monotonic_head": self.initial_candidate["reserved_next_head"],
            "previous_external_monotonic_head": self.previous_head,
            "publication_status": "committed",
        }
        self.operations: list[str] = []
        self.requests: list[dict[str, object]] = []
        self.client = object.__new__(ExternalCompletionAuthority)
        self.client.expected_service_uid = 4242

        def transport(operation: str, **fields: object) -> Mapping[str, object]:
            self.operations.append(operation)
            self.requests.append({"operation": operation, **fields})
            return self._prepare_response if operation == "execution_anchor_prepare" else self._commit_response

        self.client._request = transport
        with mock.patch.object(generation_termination.socket, "socket", side_effect=AssertionError("socket forbidden")):
            prepared = self.client.execution_anchor_prepare(self.previous_head, self.initial_core)
            committed = self.client.execution_anchor_commit(self.prepare_token, self.initial_candidate)
            self.assertEqual(self.operations, ["execution_anchor_prepare", "execution_anchor_commit"])
            self.assertEqual(tuple(sorted(self.requests[0])), ("expected_previous_head", "operation", "proposed_after_core"))
            self.assertEqual(tuple(sorted(self.requests[1])), ("final_candidate", "operation", "prepare_token"))
            self.assertEqual(tuple(sorted(prepared)),
                             ("authority_prepare_record_digest", "core_digest", "prepare_token",
                              "prepare_token_digest", "reserved_next_head"))
            self.assertEqual(tuple(sorted(committed)),
                             ("authority_uid", "candidate_digest", "current_external_monotonic_head",
                              "previous_external_monotonic_head", "publication_status"))
            for response in self.prepare_and_commit_response_mutations():
                with self.subTest(response=response.name):
                    with self.assertRaises(GenerationTerminationError):
                        response.invoke(self.client)

    def packet_root_git_artifact_mutations(self):
        names = (
            "unknown_field", "missing_field", "bool_as_int", "schema_version_bool", "float_value",
            "subclass_value", "non_nfc", "noncanonical_bytes", "self_digest_drift",
            "pushed_commit_tree_mismatch", "freeze_commit_tree_mismatch",
            "task9_byte_digest_drift", "authority_contract_digest_drift", "alternate_path",
            "pin_path_drift", "pin_owner_drift", "pin_group_drift", "pin_mode_drift",
            "pin_link_drift", "pin_newline_drift", "root_path_drift", "root_device_drift",
            "root_inode_drift", "root_owner_drift", "root_group_drift", "root_mode_drift",
            "root_link_drift", "root_symlink_drift", "authority_packet_pin_absent",
            "authority_packet_pin_different",
        )
        for name in names:
            def mutate(context: dict[str, object], *, _name: str = name) -> None:
                context["mutation"] = _name
            mutate.__name__ = name
            yield mutate

    def invoke_local_release(
        self, *, mutate, effects: _Effects, inspect_result=None, exercise=None
    ) -> dict[str, object]:
        del effects
        digest = lambda payload: "sha256:" + hashlib.sha256(payload).hexdigest()
        task9_paths = (
            "docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json",
            "docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json",
            "docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json",
            "docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json",
        )
        repository_root = Path(__file__).resolve().parents[3]
        blobs = {path: (repository_root / path).read_bytes() for path in task9_paths}
        contract_body = {
            "record_type": "stage-d-authority-deployment-contract-v1", "schema_version": 1,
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
            "service_uid": 2000, "service_gid": 2000, "client_uid": 1000,
            "client_gid": 1000, "socket_access_gid": 1000, "socket_mode": "0660",
            "key_id": "sha256:" + "a" * 64,
            "ledger_record_type": "ghb-authority-ledger-event-v1",
        }
        with tempfile.TemporaryDirectory() as raw:
            top = Path(raw)
            fixed_root = top / "fixed-root"
            authority_root = top / "authority"
            pin_parent = top / "pin-parent"
            fixed_root.mkdir(mode=0o700)
            authority_root.mkdir(mode=0o700)
            pin_parent.mkdir(mode=0o700)
            pin = pin_parent / "e4-fixed-root"
            pin.write_bytes((str(fixed_root) + "\n").encode("utf-8"))
            pin.chmod(0o444)
            packet: dict[str, object] = {
                "approved_fixed_root": str(fixed_root),
                "authority_contract_digest": digest(_canonical(contract_body)),
                "authority_socket_path": "/run/ghb-stage-d/completion-authority.sock",
                "expected_authority_peer_gid": 2000,
                "expected_authority_peer_uid": 2000,
                "freeze_commit_oid": "1" * 40,
                "freeze_tree_oid": "2" * 40,
                "host_binding_digest": "sha256:" + "3" * 64,
                "lock_before_revision": 1,
                "lock_before_self_digest": "sha256:" + "4" * 64,
                "pushed_commit_oid": "5" * 40,
                "pushed_tree_oid": "6" * 40,
                "record_type": "stage_d_e4_task12_release_packet_v1",
                "repository_gid": os.getgid(),
                "repository_uid": os.getuid(),
                "runtime_digest": "sha256:" + "7" * 64,
                "schema_version": 1,
                "self_digest": "",
                "source_digest": "sha256:" + "8" * 64,
                "task10_binding_digest": "sha256:" + "9" * 64,
                "task11_review_digest": "sha256:" + "a" * 64,
                "task9_canary_header_file_digest": digest(blobs[task9_paths[2]]),
                "task9_screen_header_file_digest": digest(blobs[task9_paths[3]]),
                "task9_screen_schedule_file_digest": digest(blobs[task9_paths[1]]),
                "task9_source_freeze_file_digest": digest(blobs[task9_paths[0]]),
            }
            packet["self_digest"] = _self_digest(packet)
            context: dict[str, object] = {"packet": packet, "mutation": ""}
            mutate(context)
            mutation = str(context["mutation"])
            call_root = fixed_root
            decoder_patch = mock.patch.object(
                authority_deployment, "_decode_task12_packet", wraps=authority_deployment._decode_task12_packet
            )
            task9_constant_patch = mock.patch.object(
                authority_deployment, "_TASK9_PATHS", task9_paths
            )
            root_stat_patch = mock.patch.object(
                authority_deployment, "_stat_e4_root", wraps=authority_deployment._stat_e4_root
            )
            pin_uid = os.getuid()
            pin_gid = os.getgid()
            if mutation == "unknown_field":
                packet["unknown"] = None
            elif mutation == "missing_field":
                packet.pop("task11_review_digest")
            elif mutation == "bool_as_int":
                packet["lock_before_revision"] = True
            elif mutation == "schema_version_bool":
                packet["schema_version"] = True
            elif mutation == "float_value":
                packet["lock_before_revision"] = 1.0
            elif mutation == "subclass_value":
                class _IntSubclass(int):
                    pass
                decoded = dict(packet, lock_before_revision=_IntSubclass(1))
                decoder_patch = mock.patch.object(
                    authority_deployment, "_decode_task12_packet", return_value=decoded
                )
            elif mutation == "non_nfc":
                packet["approved_fixed_root"] = str(fixed_root) + "/e\u0301"
            elif mutation == "self_digest_drift":
                packet["self_digest"] = "sha256:" + "0" * 64
            elif mutation == "pushed_commit_tree_mismatch":
                packet["pushed_tree_oid"] = "7" * 40
            elif mutation == "freeze_commit_tree_mismatch":
                packet["freeze_tree_oid"] = "7" * 40
            elif mutation == "task9_byte_digest_drift":
                blobs[task9_paths[0]] += b" "
            elif mutation == "authority_contract_digest_drift":
                packet["authority_contract_digest"] = "sha256:" + "0" * 64
            elif mutation == "alternate_path":
                task9_constant_patch = mock.patch.object(
                    authority_deployment, "_TASK9_PATHS", task9_paths[:-1] + ("alternate.json",)
                )
            elif mutation == "pin_path_drift":
                pin.chmod(0o600)
                pin.write_bytes((str(top / "other") + "\n").encode("utf-8"))
                pin.chmod(0o444)
            elif mutation == "pin_owner_drift":
                pin_uid += 1
            elif mutation == "pin_group_drift":
                pin_gid += 1
            elif mutation == "pin_mode_drift":
                pin.chmod(0o644)
            elif mutation == "pin_link_drift":
                os.link(pin, pin_parent / "other-link")
            elif mutation == "pin_newline_drift":
                pin.chmod(0o600)
                pin.write_bytes(str(fixed_root).encode("utf-8"))
                pin.chmod(0o444)
            elif mutation == "root_path_drift":
                packet["approved_fixed_root"] = str(top / "other")
            elif mutation in {"root_device_drift", "root_inode_drift"}:
                held = fixed_root.stat()
                changed = mock.Mock(
                    st_mode=held.st_mode, st_uid=held.st_uid, st_gid=held.st_gid,
                    st_nlink=held.st_nlink,
                    st_dev=held.st_dev + (1 if mutation == "root_device_drift" else 0),
                    st_ino=held.st_ino + (1 if mutation == "root_inode_drift" else 0),
                )
                root_stat_patch = mock.patch.object(
                    authority_deployment, "_stat_e4_root", return_value=changed
                )
            elif mutation == "root_owner_drift":
                packet["repository_uid"] = os.getuid() + 1
            elif mutation == "root_group_drift":
                packet["repository_gid"] = os.getgid() + 1
            elif mutation == "root_mode_drift":
                fixed_root.chmod(0o755)
            elif mutation == "root_link_drift":
                (fixed_root / "directory").mkdir()
            elif mutation == "root_symlink_drift":
                link = top / "fixed-root-link"
                link.symlink_to(fixed_root, target_is_directory=True)
                call_root = link
                packet["approved_fixed_root"] = str(link)
                pin.chmod(0o600)
                pin.write_bytes((str(link) + "\n").encode("utf-8"))
                pin.chmod(0o444)
            if mutation != "self_digest_drift":
                packet["self_digest"] = _self_digest(packet)
            payload = _canonical(packet)
            if mutation == "noncanonical_bytes":
                payload = json.dumps(packet, sort_keys=True, indent=2).encode("utf-8")
            sidecar = fixed_root / "task12-release-packet.json"
            sidecar.write_bytes(payload)
            sidecar.chmod(0o600)
            if not mutation:
                from tools.ghb_phase1b import external_execution_lock

                lock = external_execution_lock.create_external_execution_lock(
                    source_digest=str(packet["source_digest"]),
                    runtime_digest=str(packet["runtime_digest"]),
                    root=fixed_root,
                )
                packet["lock_before_revision"] = lock["revision"]
                packet["lock_before_self_digest"] = lock["self_digest"]
                packet["self_digest"] = _self_digest(packet)
                payload = _canonical(packet)
                sidecar.write_bytes(payload)
            authority = authority_deployment._TestCompletionAuthority(authority_root)
            if mutation != "authority_packet_pin_absent":
                authority.approved_task12_packet_digest = (
                    "sha256:" + "f" * 64
                    if mutation == "authority_packet_pin_different"
                    else packet["self_digest"]
                )
            trees = {"1" * 40: "2" * 40, "5" * 40: "6" * 40}
            with (
                mock.patch.object(authority_deployment, "_E4_FIXED_ROOT_PIN", pin),
                mock.patch.object(authority_deployment, "_E4_FIXED_ROOT_PIN_UID", pin_uid),
                mock.patch.object(authority_deployment, "_E4_FIXED_ROOT_PIN_GID", pin_gid),
                mock.patch.object(authority_deployment, "_E4_FIXED_ROOT_PIN_PARENT_MODE", 0o700),
                mock.patch.object(authority_deployment, "_git_commit_tree_oid", side_effect=trees.__getitem__),
                mock.patch.object(authority_deployment, "_git_blob_bytes", side_effect=lambda _oid, path: blobs[path]),
                decoder_patch,
                task9_constant_patch,
                root_stat_patch,
            ):
                def release() -> dict[str, object]:
                    return authority_deployment._publish_e4_initial_release_for_test(
                        fixed_root=call_root, authority=authority, allow_test_seam=True
                    )

                result = release() if exercise is None else exercise(
                    release, authority, fixed_root
                )
                if inspect_result is not None:
                    inspect_result(result, authority, fixed_root)
                return result

    def literal_release_packet(self, *, fixed_root: Path) -> dict[str, object]:
        digest = lambda char: "sha256:" + char * 64
        packet: dict[str, object] = {
            "approved_fixed_root": str(fixed_root),
            "authority_contract_digest": digest("0"),
            "authority_socket_path": "/run/ghb-stage-d/completion-authority.sock",
            "expected_authority_peer_gid": 2000,
            "expected_authority_peer_uid": 2000,
            "freeze_commit_oid": "1" * 40,
            "freeze_tree_oid": "2" * 40,
            "host_binding_digest": digest("3"),
            "lock_before_revision": 1,
            "lock_before_self_digest": digest("4"),
            "pushed_commit_oid": "5" * 40,
            "pushed_tree_oid": "6" * 40,
            "record_type": "stage_d_e4_task12_release_packet_v1",
            "repository_gid": os.getgid(),
            "repository_uid": os.getuid(),
            "runtime_digest": digest("7"),
            "schema_version": 1,
            "self_digest": "",
            "source_digest": digest("8"),
            "task10_binding_digest": digest("9"),
            "task11_review_digest": digest("a"),
            "task9_canary_header_file_digest": digest("b"),
            "task9_screen_header_file_digest": digest("c"),
            "task9_screen_schedule_file_digest": digest("d"),
            "task9_source_freeze_file_digest": digest("e"),
        }
        packet["self_digest"] = _self_digest(packet)
        return packet

    def test_packet_schema_version_requires_exact_builtin_int(self) -> None:
        packet = self.literal_release_packet(fixed_root=Path("/tmp/task12-fixed-root"))
        packet["schema_version"] = True
        packet["self_digest"] = _self_digest(packet)
        with self.assertRaises(AuthorityDeploymentError):
            authority_deployment._validate_task12_release_packet(
                packet, canonical_bytes=_canonical(packet)
            )

    def test_packet_and_root_binding_share_one_held_descriptor(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            top = Path(raw)
            fixed_root = top / "fixed-root"
            replacement = top / "replacement"
            archived = top / "archived"
            fixed_root.mkdir(mode=0o700)
            replacement.mkdir(mode=0o700)
            packet = self.literal_release_packet(fixed_root=fixed_root)
            sidecar = fixed_root / "task12-release-packet.json"
            sidecar.write_bytes(_canonical(packet))
            sidecar.chmod(0o600)
            old_inode = fixed_root.stat().st_ino
            replacement_inode = replacement.stat().st_ino
            real_close = os.close
            replaced = False

            def close_after_packet_read(fd: int) -> None:
                nonlocal replaced
                held = os.fstat(fd)
                if not replaced and stat.S_ISDIR(held.st_mode) and held.st_ino == old_inode:
                    fixed_root.rename(archived)
                    replacement.rename(fixed_root)
                    replaced = True
                real_close(fd)

            with mock.patch.object(authority_deployment.os, "close", side_effect=close_after_packet_read):
                _packet, binding = authority_deployment._read_task12_packet(fixed_root)
            self.assertTrue(replaced)
            self.assertNotEqual(old_inode, replacement_inode)
            self.assertEqual(binding["inode"], old_inode)

    def build_local_initial_state(self) -> dict[str, object]:
        digest = lambda char: "sha256:" + char * 64
        binding: dict[str, object] = {
            "attempt_ordinal": None,
            "authority_uid": os.getuid() + 1,
            "canary_conservative_model_call_count": 0,
            "canary_finalized": False,
            "canary_ledger_head_self_digest": digest("1"),
            "canary_ledger_header_digest": digest("2"),
            "canary_ledger_revision": 2,
            "canary_ledger_self_digest": digest("3"),
            "canary_model_call_cap": 1,
            "canary_phase_state": "open",
            "canary_schedule_digest": digest("4"),
            "current_external_monotonic_head": digest("5"),
            "evidence_root_digest": None,
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "first_reservation_intent_digest": None,
            "generation_call_count_before_phase": 0,
            "generation_model_call_cap": 41,
            "issue_event_digest": None,
            "lock_after_revision": 2,
            "lock_after_self_digest": digest("6"),
            "lock_before_revision": 1,
            "lock_before_self_digest": digest("7"),
            "permit_consume_marker_self_digest": None,
            "permit_digest": None,
            "previous_external_monotonic_head": digest("8"),
            "publication_status": "committed",
            "receipt_digest": None,
            "runtime_commit": "9" * 40,
            "runtime_digest": digest("a"),
            "screen_conservative_model_call_count": 0,
            "screen_ledger_head_self_digest": digest("b"),
            "screen_ledger_header_digest": digest("c"),
            "screen_ledger_revision": 1,
            "screen_ledger_self_digest": digest("d"),
            "screen_model_call_cap": 40,
            "screen_phase_state": "unopened",
            "screen_schedule_digest": digest("e"),
            "selected_phase": "canary",
            "source_digest": digest("f"),
            "state_revision": 2,
            "test_only": False,
            "transition_core_digest": digest("0"),
            "transition_kind": "initial-release",
        }
        try:
            return authority_deployment.build_e4_authority_execution_state_v2(binding=binding)
        except AuthorityDeploymentError:
            historical = {
                "experiment_generation": binding["experiment_generation"],
                "authorization_phase": "canary",
                "ledger_namespace": "e4-canary",
                "runtime_commit": binding["runtime_commit"],
                "source_digest": binding["source_digest"],
                "runtime_digest": binding["runtime_digest"],
                "schedule_digest": binding["canary_schedule_digest"],
                "ledger_header_digest": binding["canary_ledger_header_digest"],
            }
            return authority_deployment.build_e4_authority_execution_state_v2(
                binding=historical
            )

    def test_packet_root_git_artifact_and_schema_matrix_fail_before_authority(self) -> None:
        function = getattr(authority_deployment, "publish_e4_initial_release", None)
        self.assertTrue(callable(function))
        signature = inspect.signature(function)
        self.assertEqual(tuple(signature.parameters), ("fixed_root",))
        self.assertEqual(signature.parameters["fixed_root"].kind, inspect.Parameter.KEYWORD_ONLY)
        self.assertEqual(get_type_hints(function),
                         {"fixed_root": Path, "return": dict[str, object]})
        effects = _Effects()
        for mutate in self.packet_root_git_artifact_mutations():
            with self.subTest(mutate=mutate.__name__):
                with self.assertRaises(AuthorityDeploymentError):
                    self.invoke_local_release(mutate=mutate, effects=effects)
                self.assertTrue(effects.all_zero())

    def test_initial_release_is_one_candidate_and_screen_is_byte_identical(self) -> None:
        observed: dict[str, object] = {}

        def inspect_release(result, authority, fixed_root) -> None:
            journal = fixed_root / ".e4-dual-ledger-transition"
            current_before_verify = authority.current_calls
            verification = authority_deployment._verify_current_e4_external_execution_anchor_for_test(
                fixed_root=fixed_root, authority=authority, allow_test_seam=True
            )
            journal_record = json.loads(
                (journal / "journal.json").read_text(encoding="utf-8")
            )
            observed.update(
                result=result,
                prepare_calls=authority.prepare_calls,
                commit_calls=authority.commit_calls,
                verifier_current_calls=authority.current_calls - current_before_verify,
                verification=verification,
                journal_record=journal_record,
                journal_names={path.name for path in journal.iterdir()},
                core=json.loads((journal / "core.json").read_text(encoding="utf-8")),
                candidate=json.loads(
                    (journal / "final-candidate.json").read_text(encoding="utf-8")
                ),
                screen_before=tuple(
                    (journal / f"screen-{kind}-before.bin").read_bytes()
                    for kind in ("header", "snapshot", "history", "head")
                ),
                screen_after=tuple(
                    (journal / f"screen-{kind}-after.bin").read_bytes()
                    for kind in ("header", "snapshot", "history", "head")
                ),
                active=json.loads(
                    (fixed_root / "authority-execution-state.json").read_text(encoding="utf-8")
                ),
            )

        result = self.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            inspect_result=inspect_release,
        )
        self.assertEqual(result["publication_status"], "committed")
        self.assertEqual(tuple(sorted(result)), RESULT_FIELDS)
        self.assertEqual((observed["prepare_calls"], observed["commit_calls"]), (1, 1))
        self.assertEqual(observed["verifier_current_calls"], 1)
        self.assertEqual(tuple(sorted(observed["verification"])), VERIFICATION_FIELDS)
        self.assertIs(observed["verification"]["verified"], True)
        self.assertEqual(tuple(sorted(observed["journal_record"])), JOURNAL_FIELDS)
        self.assertEqual(len(observed["journal_record"]), 15)
        self.assertTrue(all(observed["journal_record"]["publication_bitmap"].values()))
        self.assertEqual(tuple(sorted(observed["core"])), CORE_FIELDS)
        self.assertEqual(tuple(sorted(observed["candidate"])), CANDIDATE_FIELDS)
        self.assertNotIn("active-state-before.bin", observed["journal_names"])
        self.assertFalse(
            {"permit-envelope.bin", "first-reservation-intent.bin", "permit-marker-after.bin"}
            & observed["journal_names"]
        )
        self.assertEqual(observed["screen_after"], observed["screen_before"])
        self.assertEqual(observed["active"]["selected_phase"], "canary")
        self.assertEqual(result["canary_conservative_model_call_count"], 0)
        self.assertEqual(result["screen_conservative_model_call_count"], 0)

    def test_verifier_rejects_each_live_dual_ledger_byte_mutation(self) -> None:
        def inspect_release(_result, authority, fixed_root) -> None:
            targets: list[tuple[str, Path]] = []
            for phase, namespace, revision in (
                (
                    "canary",
                    "00b0141408dc358f501de138f0e90225ead3000befba670ea71dc56836281e8b",
                    2,
                ),
                (
                    "screen",
                    "bc2cd4e4460aae36f3403bf781316d2a0c904e8d6b357bdd1c29d4e07e5b2b35",
                    1,
                ),
            ):
                targets.extend((
                    (f"{phase}-snapshot", fixed_root / f"{namespace}.json"),
                    (
                        f"{phase}-history",
                        fixed_root / f"{namespace}.revision-{revision:020d}.json",
                    ),
                    (f"{phase}-head", fixed_root / f"{namespace}.head.json"),
                ))
            prepare_calls = authority.prepare_calls
            commit_calls = authority.commit_calls
            for name, path in targets:
                with self.subTest(mutation=name):
                    original = path.read_bytes()
                    mutated = bytes([original[0] ^ 1]) + original[1:]
                    path.write_bytes(mutated)
                    before_current = authority.current_calls
                    try:
                        with self.assertRaises(AuthorityDeploymentError):
                            authority_deployment._verify_current_e4_external_execution_anchor_for_test(
                                fixed_root=fixed_root,
                                authority=authority,
                                allow_test_seam=True,
                            )
                    finally:
                        path.write_bytes(original)
                        self.assertEqual(authority.current_calls - before_current, 1)
                        self.assertEqual(authority.prepare_calls, prepare_calls)
                        self.assertEqual(authority.commit_calls, commit_calls)

        self.invoke_local_release(
            mutate=lambda _context: None,
            effects=_Effects(),
            inspect_result=inspect_release,
        )

    def test_every_initial_release_crash_prefix_replays_one_candidate_or_fails_closed(self) -> None:
        failpoints = (
            "root-created", "canary-ledger-created", "screen-ledger-created",
            "lock-before-fsynced", "canary-header-before-fsynced",
            "canary-snapshot-before-fsynced", "canary-history-before-fsynced",
            "canary-head-before-fsynced", "screen-header-before-fsynced",
            "screen-snapshot-before-fsynced", "screen-history-before-fsynced",
            "screen-head-before-fsynced", "core-fsynced", "prepare-attempted-fsynced",
            "prepare-response-fsynced", "lock-after-fsynced",
            "canary-header-after-fsynced", "canary-snapshot-after-fsynced",
            "canary-history-after-fsynced", "canary-head-after-fsynced",
            "screen-header-after-fsynced", "screen-snapshot-after-fsynced",
            "screen-history-after-fsynced", "screen-head-after-fsynced",
            "active-state-after-fsynced", "candidate-fsynced", "authority-committed",
            "lock-published", "canary-published", "screen-verified-or-published",
            "active-state-published", "final-journal-fsynced",
        )
        for prefix in failpoints:
            with self.subTest(prefix=prefix):
                def exercise(release, authority, fixed_root, *, _prefix=prefix):
                    def crash(label: str) -> None:
                        if label == _prefix:
                            raise RuntimeError("injected initial-release crash")

                    with mock.patch.object(
                        authority_deployment,
                        "_e4_initial_release_failpoint",
                        side_effect=crash,
                    ), self.assertRaisesRegex(RuntimeError, "injected initial-release crash"):
                        release()
                    recovered = release()
                    candidate = json.loads(
                        (fixed_root / ".e4-dual-ledger-transition" / "final-candidate.json")
                        .read_text(encoding="utf-8")
                    )
                    self.assertEqual(recovered["candidate_digest"], candidate["candidate_digest"])
                    self.assertEqual(authority.distinct_reserved_heads, 1)
                    return recovered

                self.invoke_local_release(
                    mutate=lambda _context: None,
                    effects=_Effects(),
                    exercise=exercise,
                )

    def test_active_state_v2_is_exact_46_and_initial_release_values_are_closed(self) -> None:
        state = self.build_local_initial_state()
        self.assertEqual(tuple(sorted(state)), ACTIVE_STATE_V2_FIELDS)
        self.assertEqual(len(state), 46)
        self.assertEqual((state["canary_conservative_model_call_count"],
                          state["screen_conservative_model_call_count"]), (0, 0))
        self.assertEqual((state["canary_model_call_cap"], state["screen_model_call_cap"],
                          state["generation_model_call_cap"]), (1, 40, 41))
