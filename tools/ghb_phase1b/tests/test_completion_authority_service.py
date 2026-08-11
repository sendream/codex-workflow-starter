from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import stat
import struct
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.completion_authority_service import (
    AuthorityProtocolError,
    CompletionAuthorityLedger,
    CompletionAuthorityServer,
)
from tools.ghb_phase1b.authority_deployment import _attestation_payload
from tools.ghb_phase1b.generation_termination import (
    ExternalCompletionAuthority,
    GenerationTerminationError,
    get_completion_authority,
    _validate_connected_peer,
    _validate_external_authority_socket_metadata,
)
import tools.ghb_phase1b.generation_termination as generation_termination
import tools.ghb_phase1b.completion_authority_service as completion_authority_service


def _valid_proposed_after_business(*, phase_state: str = "open") -> dict[str, object]:
    return {
        "record_type": "stage_d_generation_phase_execution_ledger_v1",
        "schema_version": 1,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        "authorization_phase": "canary",
        "phase_state": phase_state,
        "schedule_slots": ["canary"],
        "schedule_digest": "sha256:" + "f" * 64,
        "permit_digest": "sha256:" + "2" * 64,
        "generation_call_count_before_phase": 0,
        "attempt_record_count": 0,
        "conservative_model_call_count": 0,
        "generation_conservative_model_call_count": 0,
        "next_attempt_ordinal": 1,
        "attempts": [],
        "recovery_epochs": [],
    }


def _execution_core(*, transition_kind: str = "initial-release", business: object | None = None) -> dict[str, object]:
    return {
        "record_type": "stage_d_authority_transition_core_v1",
        "schema_version": 1,
        "transition_kind": transition_kind,
        "lock_before_bytes_digest": "sha256:" + "a" * 64,
        "ledger_before_bytes_digest": "sha256:" + "b" * 64,
        "source_digest": "sha256:" + "c" * 64,
        "runtime_digest": "sha256:" + "d" * 64,
        "runtime_commit": "e" * 40,
        "schedule_digest": "sha256:" + "f" * 64,
        "ledger_header_digest": "sha256:" + "1" * 64,
        "lock_after_revision": 2,
        "ledger_after_revision": 2,
        "attempt_ordinal": None,
        "permit_digest": None,
        "evidence_root_digest": None,
        "receipt_digest": None,
        "proposed_after_business": _valid_proposed_after_business() if business is None else business,
    }


def _execution_candidate(previous: str, prepared: dict[str, object], core: dict[str, object]) -> dict[str, object]:
    candidate: dict[str, object] = {
        "record_type": "stage_d_authority_transition_candidate_v1",
        "schema_version": 1,
        "expected_previous_head": previous,
        "reserved_next_head": prepared["reserved_next_head"],
        "core_digest": prepared["core_digest"],
        "prepare_token_digest": "sha256:" + hashlib.sha256(str(prepared["prepare_token"]).encode()).hexdigest(),
        "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
        "lock_before_bytes_digest": core["lock_before_bytes_digest"],
        "ledger_before_bytes_digest": core["ledger_before_bytes_digest"],
        "final_lock_bytes_digest": "sha256:" + "3" * 64,
        "final_ledger_bytes_digest": "sha256:" + "4" * 64,
        "final_ledger_history_bytes_digest": "sha256:" + "4" * 64,
        "final_ledger_snapshot_bytes_digest": "sha256:" + "4" * 64,
        "final_ledger_head_bytes_digest": "sha256:" + "8" * 64,
        "final_lock_self_digest": "sha256:" + "5" * 64,
        "final_ledger_self_digest": "sha256:" + "6" * 64,
        "transition_kind": core["transition_kind"],
        "execution_state_digest": "sha256:" + "7" * 64,
        "test_only": True,
        "candidate_digest": "",
    }
    body = dict(candidate)
    body.pop("candidate_digest")
    candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return candidate


def _closed_self_digest(value: dict[str, object]) -> dict[str, object]:
    result = dict(value, self_digest="")
    body = dict(result)
    body.pop("self_digest")
    result["self_digest"] = "sha256:" + hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result


def _canonical_fixture(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _dual_initial_fixture(previous_head: str) -> tuple[dict[str, object], dict[str, object]]:
    digest = lambda char: "sha256:" + char * 64
    business = {
        "attempt_ordinal": None,
        "canary_conservative_model_call_count": 0,
        "canary_finalized": False,
        "canary_ledger_header_digest": digest("1"),
        "canary_ledger_revision": 2,
        "canary_model_call_cap": 1,
        "canary_phase_state": "open",
        "canary_schedule_digest": digest("2"),
        "evidence_root_digest": None,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        "first_reservation_intent_digest": None,
        "generation_call_count_before_phase": 0,
        "generation_model_call_cap": 41,
        "issue_event_digest": None,
        "lock_after_revision": 2,
        "permit_consume_marker_self_digest": None,
        "permit_digest": None,
        "receipt_digest": None,
        "runtime_commit": "3" * 40,
        "runtime_digest": digest("4"),
        "screen_conservative_model_call_count": 0,
        "screen_ledger_header_digest": digest("5"),
        "screen_ledger_revision": 1,
        "screen_model_call_cap": 40,
        "screen_phase_state": "unopened",
        "screen_schedule_digest": digest("6"),
        "selected_phase": "canary",
        "source_digest": digest("7"),
        "state_revision": 2,
        "transition_kind": "initial-release",
    }
    final_screen_header = _closed_self_digest({"kind": "screen-header", "revision": 1})
    final_screen_snapshot = _closed_self_digest({"kind": "screen-snapshot", "revision": 1})
    final_screen_head = _closed_self_digest({"kind": "screen-head", "revision": 1})
    core = {
        "active_state_before_bytes_digest": None,
        "canary_head_before_bytes_digest": digest("8"),
        "canary_header_before_bytes_digest": digest("9"),
        "canary_history_before_bytes_digest": digest("a"),
        "canary_snapshot_before_bytes_digest": digest("b"),
        "first_reservation_intent_bytes_digest": None,
        "fixed_root_binding_digest": digest("c"),
        "lock_before_bytes_digest": digest("d"),
        "permit_envelope_bytes_digest": None,
        "proposed_after_business": business,
        "record_type": "stage_d_e4_dual_ledger_transition_core_v1",
        "schema_version": 1,
        "screen_head_before_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_screen_head)).hexdigest(),
        "screen_header_before_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_screen_header)).hexdigest(),
        "screen_history_before_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_screen_snapshot)).hexdigest(),
        "screen_snapshot_before_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_screen_snapshot)).hexdigest(),
        "task12_packet_digest": digest("e"),
        "test_only": False,
        "transition_kind": "initial-release",
    }
    return core, {
        "business": business,
        "final_screen_header": final_screen_header,
        "final_screen_snapshot": final_screen_snapshot,
        "final_screen_head": final_screen_head,
        "previous_head": previous_head,
    }


def _dual_initial_candidate(
    previous_head: str,
    prepared: dict[str, object],
    core: dict[str, object],
    fixture: dict[str, object],
) -> dict[str, object]:
    token_digest = "sha256:" + hashlib.sha256(
        str(prepared["prepare_token"]).encode()
    ).hexdigest()
    final_lock = _closed_self_digest({"kind": "lock", "revision": 2})
    final_canary_header = _closed_self_digest({"kind": "canary-header", "revision": 2})
    final_canary_snapshot = _closed_self_digest({"kind": "canary-snapshot", "revision": 2})
    final_canary_head = _closed_self_digest({"kind": "canary-head", "revision": 2})
    final_active_state = dict(fixture["business"])
    final_active_state.update({
        "authority_uid": os.getuid(),
        "canary_ledger_head_self_digest": final_canary_head["self_digest"],
        "canary_ledger_self_digest": final_canary_snapshot["self_digest"],
        "current_external_monotonic_head": prepared["reserved_next_head"],
        "lock_after_self_digest": final_lock["self_digest"],
        "lock_before_revision": 1,
        "lock_before_self_digest": "sha256:" + "f" * 64,
        "previous_external_monotonic_head": previous_head,
        "publication_status": "committed",
        "record_type": "stage_d_authority_execution_state_v2",
        "schema_version": 2,
        "screen_ledger_head_self_digest": fixture["final_screen_head"]["self_digest"],
        "screen_ledger_self_digest": fixture["final_screen_snapshot"]["self_digest"],
        "self_digest": "",
        "test_only": False,
        "transition_core_digest": prepared["core_digest"],
    })
    final_active_state["self_digest"] = _closed_self_digest(final_active_state)["self_digest"]
    candidate = {
        "active_state_before_bytes_digest": core["active_state_before_bytes_digest"],
        "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
        "canary_head_before_bytes_digest": core["canary_head_before_bytes_digest"],
        "canary_header_before_bytes_digest": core["canary_header_before_bytes_digest"],
        "canary_history_before_bytes_digest": core["canary_history_before_bytes_digest"],
        "canary_snapshot_before_bytes_digest": core["canary_snapshot_before_bytes_digest"],
        "candidate_digest": "",
        "core_digest": prepared["core_digest"],
        "expected_previous_head": previous_head,
        "final_active_state": final_active_state,
        "final_active_state_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_active_state)).hexdigest(),
        "final_active_state_self_digest": final_active_state["self_digest"],
        "final_canary_head": final_canary_head,
        "final_canary_head_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_head)).hexdigest(),
        "final_canary_head_self_digest": final_canary_head["self_digest"],
        "final_canary_header": final_canary_header,
        "final_canary_header_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_header)).hexdigest(),
        "final_canary_history_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_snapshot)).hexdigest(),
        "final_canary_snapshot": final_canary_snapshot,
        "final_canary_snapshot_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_snapshot)).hexdigest(),
        "final_canary_snapshot_self_digest": final_canary_snapshot["self_digest"],
        "final_lock": final_lock,
        "final_lock_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_lock)).hexdigest(),
        "final_lock_self_digest": final_lock["self_digest"],
        "final_permit_consume_marker_bytes_digest": None,
        "final_screen_head": fixture["final_screen_head"],
        "final_screen_head_bytes_digest": core["screen_head_before_bytes_digest"],
        "final_screen_head_self_digest": fixture["final_screen_head"]["self_digest"],
        "final_screen_header": fixture["final_screen_header"],
        "final_screen_header_bytes_digest": core["screen_header_before_bytes_digest"],
        "final_screen_history_bytes_digest": core["screen_history_before_bytes_digest"],
        "final_screen_snapshot": fixture["final_screen_snapshot"],
        "final_screen_snapshot_bytes_digest": core["screen_snapshot_before_bytes_digest"],
        "final_screen_snapshot_self_digest": fixture["final_screen_snapshot"]["self_digest"],
        "first_reservation_intent_bytes_digest": None,
        "fixed_root_binding_digest": core["fixed_root_binding_digest"],
        "lock_before_bytes_digest": core["lock_before_bytes_digest"],
        "permit_envelope_bytes_digest": None,
        "prepare_token_digest": token_digest,
        "record_type": "stage_d_e4_dual_ledger_transition_candidate_v1",
        "reserved_next_head": prepared["reserved_next_head"],
        "schema_version": 1,
        "screen_head_before_bytes_digest": core["screen_head_before_bytes_digest"],
        "screen_header_before_bytes_digest": core["screen_header_before_bytes_digest"],
        "screen_history_before_bytes_digest": core["screen_history_before_bytes_digest"],
        "screen_snapshot_before_bytes_digest": core["screen_snapshot_before_bytes_digest"],
        "task12_packet_digest": core["task12_packet_digest"],
        "test_only": False,
        "transition_kind": "initial-release",
    }
    candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
        _canonical_fixture({key: value for key, value in candidate.items() if key != "candidate_digest"})
    ).hexdigest()
    return candidate


class CompletionAuthorityLedgerTests(unittest.TestCase):
    def last_dual_commit_event(self) -> dict[str, object]:
        return json.loads(self.ledger_path.read_text(encoding="utf-8").splitlines()[-1])

    def next_core_forks(self):
        mutations = {
            "prior-final-lock-bytes": lambda core: core.__setitem__("lock_before_bytes_digest", "sha256:" + "0" * 64),
            "prior-final-state-bytes": lambda core: core.__setitem__("active_state_before_bytes_digest", "sha256:" + "1" * 64),
            "canary-count": lambda core: core["proposed_after_business"].__setitem__("canary_conservative_model_call_count", 1),
            "canary-cap": lambda core: core["proposed_after_business"].__setitem__("canary_model_call_cap", 2),
            "screen-count": lambda core: core["proposed_after_business"].__setitem__("screen_conservative_model_call_count", 1),
            "screen-cap": lambda core: core["proposed_after_business"].__setitem__("screen_model_call_cap", 39),
            "capability-binding": lambda core: core["proposed_after_business"].__setitem__("permit_digest", None),
            "selected-ledger": lambda core: core.__setitem__("canary_snapshot_before_bytes_digest", "sha256:" + "3" * 64),
            "non-selected-ledger": lambda core: core.__setitem__("screen_snapshot_before_bytes_digest", "sha256:" + "4" * 64),
            "packet-digest": lambda core: core.__setitem__("task12_packet_digest", "sha256:" + "5" * 64),
            "v1-pseudo-v2-history": lambda core: core.__setitem__("active_state_before_bytes_digest", "sha256:" + "6" * 64),
        }
        for name, mutate in mutations.items():
            value = json.loads(json.dumps(self.next_core))
            mutate(value)
            yield SimpleNamespace(name=name, value=value)

    def test_dual_first_reservation_core_is_marker_free_and_commit_binds_exact_v1_marker(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(
                ledger_path, secret=b"authority-test-secret"
            )
            previous = str(
                ledger.execution_anchor_current()["current_external_monotonic_head"]
            )
            initial_core, initial_fixture = _dual_initial_fixture(previous)
            initial_prepared = ledger.execution_anchor_prepare(previous, initial_core)
            initial_candidate = _dual_initial_candidate(
                previous, initial_prepared, initial_core, initial_fixture
            )
            initial_committed = ledger.execution_anchor_commit(
                str(initial_prepared["prepare_token"]), initial_candidate
            )
            current_head = str(initial_committed["current_external_monotonic_head"])
            issue_request = {
                "authority_contract_digest": "sha256:" + "1" * 64,
                "authority_current_head": current_head,
                "authorization_phase": "canary",
                "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:15:00Z",
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64,
                "ledger_header_digest": initial_fixture["business"][
                    "canary_ledger_header_digest"
                ],
                "operation": "issue_e4_phase_permit",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": initial_fixture["business"][
                    "canary_schedule_digest"
                ],
            }
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                issued = ledger.issue_e4_phase_permit(issue_request)
            envelope_bytes = base64.b64decode(issued["canonical_envelope"], validate=True)
            envelope = json.loads(envelope_bytes.decode("utf-8"))
            permit_digest = "sha256:" + hashlib.sha256(envelope_bytes).hexdigest()
            intent_digest = "sha256:" + hashlib.sha256(b"first-intent").hexdigest()
            next_core = json.loads(json.dumps(initial_core))
            for before, final in (
                ("active_state_before_bytes_digest", "final_active_state_bytes_digest"),
                ("lock_before_bytes_digest", "final_lock_bytes_digest"),
                ("canary_head_before_bytes_digest", "final_canary_head_bytes_digest"),
                ("canary_header_before_bytes_digest", "final_canary_header_bytes_digest"),
                ("canary_history_before_bytes_digest", "final_canary_history_bytes_digest"),
                ("canary_snapshot_before_bytes_digest", "final_canary_snapshot_bytes_digest"),
                ("screen_head_before_bytes_digest", "final_screen_head_bytes_digest"),
                ("screen_header_before_bytes_digest", "final_screen_header_bytes_digest"),
                ("screen_history_before_bytes_digest", "final_screen_history_bytes_digest"),
                ("screen_snapshot_before_bytes_digest", "final_screen_snapshot_bytes_digest"),
            ):
                next_core[before] = initial_candidate[final]
            next_core.update(
                first_reservation_intent_bytes_digest=intent_digest,
                permit_envelope_bytes_digest=permit_digest,
                transition_kind="reserve_first_e4_attempt",
            )
            next_business = dict(initial_candidate["final_active_state"])
            next_business = {
                field: next_business[field]
                for field in completion_authority_service._E4_DUAL_BUSINESS_FIELDS
            }
            next_business.update(
                attempt_ordinal=1,
                canary_ledger_revision=3,
                evidence_root_digest="sha256:" + "4" * 64,
                first_reservation_intent_digest=intent_digest,
                issue_event_digest=issued["issue_event_digest"],
                lock_after_revision=3,
                permit_consume_marker_self_digest=None,
                permit_digest=permit_digest,
                receipt_digest=None,
                state_revision=3,
                transition_kind="reserve_first_e4_attempt",
            )
            next_core["proposed_after_business"] = next_business
            try:
                prepared = ledger.execution_anchor_prepare(current_head, next_core)
            except AuthorityProtocolError as error:
                self.fail(
                    f"service rejected marker-free first-reservation core: {error}"
                )
            marker = {
                "authority_expected_previous_head": current_head,
                "authority_prepare_record_digest": prepared[
                    "authority_prepare_record_digest"
                ],
                "authority_reserved_next_head": prepared["reserved_next_head"],
                "core_digest": prepared["core_digest"],
                "first_reservation_intent_digest": intent_digest,
                "issue_event_digest": issued["issue_event_digest"],
                "permit_digest": permit_digest,
                "permit_envelope_bytes_digest": permit_digest,
                "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
                "schema_version": 1,
                "self_digest": "",
                "single_use_nonce_digest": "sha256:" + hashlib.sha256(
                    envelope["signed_body"]["single_use_nonce"].encode("ascii")
                ).hexdigest(),
                "status": "consumed-before-authority-commit",
            }
            marker["self_digest"] = _closed_self_digest(marker)["self_digest"]
            marker_bytes = _canonical_fixture(marker)
            final_lock = _closed_self_digest({"kind": "lock", "revision": 3})
            final_canary_header = initial_candidate["final_canary_header"]
            final_canary_snapshot = _closed_self_digest(
                {"kind": "canary-snapshot", "revision": 3}
            )
            final_canary_head = _closed_self_digest(
                {"kind": "canary-head", "revision": 3}
            )
            final_active = dict(next_business)
            final_active["permit_consume_marker_self_digest"] = marker["self_digest"]
            final_active.update(
                authority_uid=os.getuid(),
                canary_ledger_head_self_digest=final_canary_head["self_digest"],
                canary_ledger_self_digest=final_canary_snapshot["self_digest"],
                current_external_monotonic_head=prepared["reserved_next_head"],
                lock_after_self_digest=final_lock["self_digest"],
                lock_before_revision=2,
                lock_before_self_digest=initial_candidate["final_lock_self_digest"],
                previous_external_monotonic_head=current_head,
                publication_status="committed",
                record_type="stage_d_authority_execution_state_v2",
                schema_version=2,
                screen_ledger_head_self_digest=initial_candidate[
                    "final_screen_head_self_digest"
                ],
                screen_ledger_self_digest=initial_candidate[
                    "final_screen_snapshot_self_digest"
                ],
                self_digest="",
                test_only=False,
                transition_core_digest=prepared["core_digest"],
            )
            final_active["self_digest"] = _closed_self_digest(final_active)[
                "self_digest"
            ]
            candidate = {
                key: initial_candidate[key]
                for key in completion_authority_service._E4_DUAL_CANDIDATE_FIELDS
            }
            candidate.update(
                active_state_before_bytes_digest=next_core[
                    "active_state_before_bytes_digest"
                ],
                authority_prepare_record_digest=prepared[
                    "authority_prepare_record_digest"
                ],
                canary_head_before_bytes_digest=next_core[
                    "canary_head_before_bytes_digest"
                ],
                canary_header_before_bytes_digest=next_core[
                    "canary_header_before_bytes_digest"
                ],
                canary_history_before_bytes_digest=next_core[
                    "canary_history_before_bytes_digest"
                ],
                canary_snapshot_before_bytes_digest=next_core[
                    "canary_snapshot_before_bytes_digest"
                ],
                candidate_digest="",
                core_digest=prepared["core_digest"],
                expected_previous_head=current_head,
                final_active_state=final_active,
                final_active_state_bytes_digest="sha256:" + hashlib.sha256(
                    _canonical_fixture(final_active)
                ).hexdigest(),
                final_active_state_self_digest=final_active["self_digest"],
                final_canary_head=final_canary_head,
                final_canary_head_bytes_digest="sha256:" + hashlib.sha256(
                    _canonical_fixture(final_canary_head)
                ).hexdigest(),
                final_canary_head_self_digest=final_canary_head["self_digest"],
                final_canary_header=final_canary_header,
                final_canary_header_bytes_digest=initial_candidate[
                    "final_canary_header_bytes_digest"
                ],
                final_canary_history_bytes_digest="sha256:" + hashlib.sha256(
                    _canonical_fixture(final_canary_snapshot)
                ).hexdigest(),
                final_canary_snapshot=final_canary_snapshot,
                final_canary_snapshot_bytes_digest="sha256:" + hashlib.sha256(
                    _canonical_fixture(final_canary_snapshot)
                ).hexdigest(),
                final_canary_snapshot_self_digest=final_canary_snapshot[
                    "self_digest"
                ],
                final_lock=final_lock,
                final_lock_bytes_digest="sha256:" + hashlib.sha256(
                    _canonical_fixture(final_lock)
                ).hexdigest(),
                final_lock_self_digest=final_lock["self_digest"],
                final_permit_consume_marker_bytes_digest="sha256:" + hashlib.sha256(
                    marker_bytes
                ).hexdigest(),
                first_reservation_intent_bytes_digest=intent_digest,
                lock_before_bytes_digest=next_core["lock_before_bytes_digest"],
                permit_envelope_bytes_digest=permit_digest,
                prepare_token_digest=prepared["prepare_token_digest"],
                reserved_next_head=prepared["reserved_next_head"],
                transition_kind="reserve_first_e4_attempt",
            )
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                _canonical_fixture(
                    {
                        key: value for key, value in candidate.items()
                        if key != "candidate_digest"
                    }
                )
            ).hexdigest()
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 5, tzinfo=timezone.utc),
            ):
                committed = ledger.execution_anchor_commit(
                    str(prepared["prepare_token"]), candidate
                )
            self.assertEqual(committed["candidate_digest"], candidate["candidate_digest"])

            def resign(value: dict[str, object]) -> None:
                active = value["final_active_state"]
                active["self_digest"] = _closed_self_digest(active)["self_digest"]
                value["final_active_state_self_digest"] = active["self_digest"]
                value["final_active_state_bytes_digest"] = "sha256:" + hashlib.sha256(
                    _canonical_fixture(active)
                ).hexdigest()
                value["candidate_digest"] = "sha256:" + hashlib.sha256(
                    _canonical_fixture(
                        {
                            key: item for key, item in value.items()
                            if key != "candidate_digest"
                        }
                    )
                ).hexdigest()

            mutations = {
                "marker-bytes": lambda value: value.__setitem__(
                    "final_permit_consume_marker_bytes_digest", "sha256:" + "8" * 64
                ),
                "marker-self": lambda value: value["final_active_state"].__setitem__(
                    "permit_consume_marker_self_digest", "sha256:" + "9" * 64
                ),
                "final-active": lambda value: value["final_active_state"].__setitem__(
                    "evidence_root_digest", "sha256:" + "a" * 64
                ),
            }
            for name, mutate in mutations.items():
                fork = json.loads(json.dumps(candidate))
                mutate(fork)
                resign(fork)
                before_head = ledger.execution_anchor_current()[
                    "current_external_monotonic_head"
                ]
                before_lines = ledger_path.read_bytes()
                with self.subTest(mutation=name), self.assertRaises(
                    AuthorityProtocolError
                ):
                    ledger.execution_anchor_commit(
                        str(prepared["prepare_token"]), fork
                    )
                self.assertEqual(
                    ledger.execution_anchor_current()[
                        "current_external_monotonic_head"
                    ],
                    before_head,
                )
                self.assertEqual(ledger_path.read_bytes(), before_lines)

    def test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            self.ledger_path = Path(raw) / "ledger.jsonl"
            self.ledger = CompletionAuthorityLedger(
                self.ledger_path, secret=b"authority-test-secret"
            )
            self.previous_head = str(
                self.ledger.execution_anchor_current()["current_external_monotonic_head"]
            )
            self.initial_core, fixture = _dual_initial_fixture(self.previous_head)
            prepared = self.ledger.execution_anchor_prepare(self.previous_head, self.initial_core)
            token_digest = "sha256:" + hashlib.sha256(
                str(prepared["prepare_token"]).encode()
            ).hexdigest()
            final_lock = _closed_self_digest({"kind": "lock", "revision": 2})
            final_canary_header = _closed_self_digest({"kind": "canary-header", "revision": 2})
            final_canary_snapshot = _closed_self_digest({"kind": "canary-snapshot", "revision": 2})
            final_canary_head = _closed_self_digest({"kind": "canary-head", "revision": 2})
            final_active_state = dict(fixture["business"])
            final_active_state.update({
                "authority_uid": os.getuid(),
                "canary_ledger_head_self_digest": final_canary_head["self_digest"],
                "canary_ledger_self_digest": final_canary_snapshot["self_digest"],
                "current_external_monotonic_head": prepared["reserved_next_head"],
                "final_unused": None,
                "lock_after_self_digest": final_lock["self_digest"],
                "lock_before_revision": 1,
                "lock_before_self_digest": "sha256:" + "f" * 64,
                "previous_external_monotonic_head": self.previous_head,
                "publication_status": "committed",
                "record_type": "stage_d_authority_execution_state_v2",
                "schema_version": 2,
                "screen_ledger_head_self_digest": fixture["final_screen_head"]["self_digest"],
                "screen_ledger_self_digest": fixture["final_screen_snapshot"]["self_digest"],
                "self_digest": "",
                "test_only": False,
                "transition_core_digest": prepared["core_digest"],
            })
            final_active_state.pop("final_unused")
            final_active_state["self_digest"] = _closed_self_digest(final_active_state)["self_digest"]
            candidate = {
                "active_state_before_bytes_digest": self.initial_core["active_state_before_bytes_digest"],
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "canary_head_before_bytes_digest": self.initial_core["canary_head_before_bytes_digest"],
                "canary_header_before_bytes_digest": self.initial_core["canary_header_before_bytes_digest"],
                "canary_history_before_bytes_digest": self.initial_core["canary_history_before_bytes_digest"],
                "canary_snapshot_before_bytes_digest": self.initial_core["canary_snapshot_before_bytes_digest"],
                "candidate_digest": "",
                "core_digest": prepared["core_digest"],
                "expected_previous_head": self.previous_head,
                "final_active_state": final_active_state,
                "final_active_state_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_active_state)).hexdigest(),
                "final_active_state_self_digest": final_active_state["self_digest"],
                "final_canary_head": final_canary_head,
                "final_canary_head_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_head)).hexdigest(),
                "final_canary_head_self_digest": final_canary_head["self_digest"],
                "final_canary_header": final_canary_header,
                "final_canary_header_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_header)).hexdigest(),
                "final_canary_history_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_snapshot)).hexdigest(),
                "final_canary_snapshot": final_canary_snapshot,
                "final_canary_snapshot_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_canary_snapshot)).hexdigest(),
                "final_canary_snapshot_self_digest": final_canary_snapshot["self_digest"],
                "final_lock": final_lock,
                "final_lock_bytes_digest": "sha256:" + hashlib.sha256(_canonical_fixture(final_lock)).hexdigest(),
                "final_lock_self_digest": final_lock["self_digest"],
                "final_permit_consume_marker_bytes_digest": None,
                "final_screen_head": fixture["final_screen_head"],
                "final_screen_head_bytes_digest": self.initial_core["screen_head_before_bytes_digest"],
                "final_screen_head_self_digest": fixture["final_screen_head"]["self_digest"],
                "final_screen_header": fixture["final_screen_header"],
                "final_screen_header_bytes_digest": self.initial_core["screen_header_before_bytes_digest"],
                "final_screen_history_bytes_digest": self.initial_core["screen_history_before_bytes_digest"],
                "final_screen_snapshot": fixture["final_screen_snapshot"],
                "final_screen_snapshot_bytes_digest": self.initial_core["screen_snapshot_before_bytes_digest"],
                "final_screen_snapshot_self_digest": fixture["final_screen_snapshot"]["self_digest"],
                "first_reservation_intent_bytes_digest": None,
                "fixed_root_binding_digest": self.initial_core["fixed_root_binding_digest"],
                "lock_before_bytes_digest": self.initial_core["lock_before_bytes_digest"],
                "permit_envelope_bytes_digest": None,
                "prepare_token_digest": token_digest,
                "record_type": "stage_d_e4_dual_ledger_transition_candidate_v1",
                "reserved_next_head": prepared["reserved_next_head"],
                "schema_version": 1,
                "screen_head_before_bytes_digest": self.initial_core["screen_head_before_bytes_digest"],
                "screen_header_before_bytes_digest": self.initial_core["screen_header_before_bytes_digest"],
                "screen_history_before_bytes_digest": self.initial_core["screen_history_before_bytes_digest"],
                "screen_snapshot_before_bytes_digest": self.initial_core["screen_snapshot_before_bytes_digest"],
                "task12_packet_digest": self.initial_core["task12_packet_digest"],
                "test_only": False,
                "transition_kind": "initial-release",
            }
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                _canonical_fixture({key: value for key, value in candidate.items() if key != "candidate_digest"})
            ).hexdigest()
            self.initial_candidate = candidate
            committed = self.ledger.execution_anchor_commit(
                str(prepared["prepare_token"]), self.initial_candidate
            )
            replay = self.ledger.execution_anchor_commit(
                str(prepared["prepare_token"]), self.initial_candidate
            )
            self.assertEqual(replay, committed)
            event = self.last_dual_commit_event()
            self.assertEqual(event["committed_candidate"], self.initial_candidate)
            self.next_core = json.loads(json.dumps(self.initial_core))
            self.next_core["active_state_before_bytes_digest"] = candidate["final_active_state_bytes_digest"]
            self.next_core["lock_before_bytes_digest"] = candidate["final_lock_bytes_digest"]
            self.next_core["canary_header_before_bytes_digest"] = candidate["final_canary_header_bytes_digest"]
            self.next_core["canary_snapshot_before_bytes_digest"] = candidate["final_canary_snapshot_bytes_digest"]
            self.next_core["canary_history_before_bytes_digest"] = candidate["final_canary_history_bytes_digest"]
            self.next_core["canary_head_before_bytes_digest"] = candidate["final_canary_head_bytes_digest"]
            self.next_core["first_reservation_intent_bytes_digest"] = "sha256:" + "1" * 64
            self.next_core["permit_envelope_bytes_digest"] = "sha256:" + "2" * 64
            self.next_core["transition_kind"] = "reserve_first_e4_attempt"
            next_business = self.next_core["proposed_after_business"]
            next_business.update({
                "attempt_ordinal": 1,
                "canary_ledger_revision": 3,
                "evidence_root_digest": "sha256:" + "3" * 64,
                "first_reservation_intent_digest": "sha256:" + "4" * 64,
                "issue_event_digest": "sha256:" + "5" * 64,
                "lock_after_revision": 3,
                "permit_consume_marker_self_digest": None,
                "permit_digest": "sha256:" + "7" * 64,
                "state_revision": 3,
                "transition_kind": "reserve_first_e4_attempt",
            })
            before_lines = len(self.ledger_path.read_text(encoding="utf-8").splitlines())
            before_head = committed["current_external_monotonic_head"]
            for fork in self.next_core_forks():
                with self.subTest(candidate=fork.name):
                    with self.assertRaises(AuthorityProtocolError):
                        self.ledger.execution_anchor_prepare(before_head, fork.value)
                    self.assertEqual(
                        self.ledger.execution_anchor_current()["current_external_monotonic_head"],
                        before_head,
                    )
                    self.assertEqual(
                        len(self.ledger_path.read_text(encoding="utf-8").splitlines()), before_lines
                    )
            valid_next = self.ledger.execution_anchor_prepare(before_head, self.next_core)
            self.assertEqual(valid_next["core_digest"], "sha256:" + hashlib.sha256(
                _canonical_fixture(self.next_core)
            ).hexdigest())

    def test_restarted_dual_commit_rejects_business_projection_drift_without_effects(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(
                ledger_path, secret=b"authority-test-secret"
            )
            previous_head = str(
                ledger.execution_anchor_current()["current_external_monotonic_head"]
            )
            core, fixture = _dual_initial_fixture(previous_head)
            prepared = ledger.execution_anchor_prepare(previous_head, core)
            candidate = _dual_initial_candidate(previous_head, prepared, core, fixture)
            mutated = json.loads(json.dumps(candidate))
            mutated_state = mutated["final_active_state"]
            mutated_state["runtime_commit"] = "8" * 40
            mutated_state["self_digest"] = _closed_self_digest(mutated_state)["self_digest"]
            mutated["final_active_state_self_digest"] = mutated_state["self_digest"]
            mutated["final_active_state_bytes_digest"] = "sha256:" + hashlib.sha256(
                _canonical_fixture(mutated_state)
            ).hexdigest()
            mutated["candidate_digest"] = "sha256:" + hashlib.sha256(
                _canonical_fixture({
                    key: value for key, value in mutated.items()
                    if key != "candidate_digest"
                })
            ).hexdigest()
            restarted = CompletionAuthorityLedger(
                ledger_path, secret=b"authority-test-secret"
            )
            before_head = restarted.execution_anchor_current()[
                "current_external_monotonic_head"
            ]
            before_lines = ledger_path.read_text(encoding="utf-8").splitlines()
            with self.assertRaises(AuthorityProtocolError):
                restarted.execution_anchor_commit(
                    str(prepared["prepare_token"]), mutated
                )
            self.assertEqual(
                restarted.execution_anchor_current()["current_external_monotonic_head"],
                before_head,
            )
            self.assertEqual(
                ledger_path.read_text(encoding="utf-8").splitlines(), before_lines
            )

    def test_e4_first_commit_event_and_history_proof_are_exact_and_commit_time_valid(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            head = ledger.execution_anchor_current()["current_external_monotonic_head"]
            request = {
                "authority_contract_digest": "sha256:" + "1" * 64,
                "authority_current_head": head,
                "authorization_phase": "screen",
                "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:15:00Z",
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64,
                "ledger_header_digest": "sha256:" + "4" * 64,
                "operation": "issue_e4_phase_permit",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": "sha256:" + "5" * 64,
            }
            with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc)):
                issued = ledger.issue_e4_phase_permit(request)
            envelope = base64.b64decode(issued["canonical_envelope"])
            prepared = ledger.prepare_e4_first_reservation(
                canonical_envelope=envelope,
                first_reservation_intent_digest="sha256:" + "6" * 64,
                core_digest="sha256:" + "7" * 64,
            )
            zero = "sha256:" + "0" * 64
            bound = "sha256:" + hashlib.sha256(b"bound-final-bytes").hexdigest()
            envelope_value = json.loads(envelope)
            nonce_digest = "sha256:" + hashlib.sha256(
                envelope_value["signed_body"]["single_use_nonce"].encode()
            ).hexdigest()
            candidate = {
                "active_state_before_bytes_digest": zero,
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "candidate_digest": "sha256:" + "8" * 64,
                "core_digest": "sha256:" + "7" * 64,
                "expected_previous_head": head,
                "final_active_state_bytes_digest": bound,
                "final_ledger_head_bytes_digest": zero,
                "final_ledger_history_bytes_digest": zero,
                "final_ledger_snapshot_bytes_digest": zero,
                "final_lock_bytes_digest": bound,
                "first_reservation_intent_digest": "sha256:" + "6" * 64,
                "issue_event_digest": issued["issue_event_digest"],
                "ledger_before_bytes_digest": zero,
                "lock_before_bytes_digest": zero,
                "permit_consume_marker_bytes_digest": zero,
                "permit_consume_marker_self_digest": zero,
                "permit_digest": issued["permit_digest"],
                "permit_envelope_bytes_digest": issued["permit_digest"],
                "prepare_token_digest": prepared["prepare_token_digest"],
                "reserved_next_head": prepared["reserved_next_head"],
                "single_use_nonce_digest": nonce_digest,
            }
            marker = {
                "authority_expected_previous_head": head,
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "authority_reserved_next_head": prepared["reserved_next_head"],
                "core_digest": candidate["core_digest"],
                "first_reservation_intent_digest": candidate["first_reservation_intent_digest"],
                "issue_event_digest": candidate["issue_event_digest"],
                "permit_digest": candidate["permit_digest"],
                "permit_envelope_bytes_digest": candidate["permit_digest"],
                "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
                "schema_version": 1,
                "self_digest": "",
                "single_use_nonce_digest": nonce_digest,
                "status": "consumed-before-authority-commit",
            }
            marker_body = dict(marker)
            marker_body.pop("self_digest")
            marker["self_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(marker_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            marker_bytes = json.dumps(marker, sort_keys=True, separators=(",", ":")).encode()
            candidate["permit_consume_marker_bytes_digest"] = "sha256:" + hashlib.sha256(
                marker_bytes
            ).hexdigest()
            candidate["permit_consume_marker_self_digest"] = marker["self_digest"]
            candidate_body = dict(candidate)
            candidate_body.pop("candidate_digest")
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(candidate_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 10, tzinfo=timezone.utc)):
                committed = ledger.commit_e4_first_reservation(
                    prepare_token=prepared["prepare_token"], candidate=candidate
                )
            event = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(tuple(event), tuple(sorted(event)))
            self.assertEqual(event["record_type"], "stage_d_e4_first_reservation_commit_event_v1")
            self.assertEqual(event["transition_kind"], "reserve_first_e4_attempt")
            self.assertEqual(committed["current_external_monotonic_head"], prepared["reserved_next_head"])
            ledger = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            journal = {
                "active_state_before_bytes_digest": zero,
                "authority_expected_previous_head": head,
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "authority_prepare_token_digest": prepared["prepare_token_digest"],
                "authority_reserved_next_head": prepared["reserved_next_head"],
                "candidate_digest": candidate["candidate_digest"],
                "commit_event_digest": event["record_digest"],
                "committed_at_utc": event["committed_at_utc"],
                "core_digest": candidate["core_digest"],
                "final_active_state_bytes_digest": bound,
                "final_ledger_head_bytes_digest": zero,
                "final_ledger_history_bytes_digest": zero,
                "final_ledger_snapshot_bytes_digest": zero,
                "final_lock_bytes_digest": bound,
                "first_reservation_intent_digest": candidate["first_reservation_intent_digest"],
                "issue_event_digest": candidate["issue_event_digest"],
                "journal_state": "finalized",
                "ledger_before_bytes_digest": zero,
                "lock_before_bytes_digest": zero,
                "permit_consume_marker_bytes_digest": "sha256:" + hashlib.sha256(marker_bytes).hexdigest(),
                "permit_consume_marker_self_digest": marker["self_digest"],
                "permit_digest": candidate["permit_digest"],
                "permit_envelope_bytes_digest": candidate["permit_digest"],
                "publication_bitmap": {
                    "active_state": True, "ledger_head": True, "ledger_history": True,
                    "ledger_snapshot": True, "lock": True, "marker": True,
                },
                "record_type": "stage_d_e4_first_reservation_journal_v1",
                "schema_version": 1,
                "self_digest": zero,
                "single_use_nonce_digest": nonce_digest,
            }
            journal_body = dict(journal)
            journal_body.pop("self_digest")
            journal["self_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(journal_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            journal_bytes = json.dumps(journal, sort_keys=True, separators=(",", ":")).encode()
            proof_response = ledger.verify_e4_first_reservation_history({
                "canonical_candidate": base64.b64encode(json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode()).decode(),
                "canonical_envelope": issued["canonical_envelope"],
                "canonical_journal": base64.b64encode(journal_bytes).decode(),
                "operation": "verify_e4_first_reservation_history",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
            })
            proof = json.loads(base64.b64decode(proof_response["canonical_history_proof"]))
            self.assertEqual(proof["record_type"], "stage_d_e4_first_reservation_history_proof_v1")
            self.assertTrue(proof["verified"])
            self.assertNotIn("history_proof_digest", proof)
            arbitrary = {
                "canonical_candidate": base64.b64encode(json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode()).decode(),
                "canonical_envelope": issued["canonical_envelope"],
                "canonical_journal": base64.b64encode(b'{"record_type":"stage_d_e4_first_reservation_journal_v1"}').decode(),
                "operation": "verify_e4_first_reservation_history",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
            }
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_e4_first_reservation_history(arbitrary)
            for field in (
                "active_state_before_bytes_digest", "final_active_state_bytes_digest",
                "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
                "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
                "ledger_before_bytes_digest", "lock_before_bytes_digest",
                "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
                "permit_envelope_bytes_digest", "single_use_nonce_digest",
            ):
                with self.subTest(drifted_binding=field):
                    drifted_journal = dict(journal)
                    drifted_journal[field] = "sha256:" + "9" * 64
                    drifted_journal["self_digest"] = ""
                    drifted_body = dict(drifted_journal)
                    drifted_body.pop("self_digest")
                    drifted_journal["self_digest"] = "sha256:" + hashlib.sha256(
                        json.dumps(drifted_body, sort_keys=True, separators=(",", ":")).encode()
                    ).hexdigest()
                    drifted_request = {
                        **arbitrary,
                        "canonical_journal": base64.b64encode(
                            json.dumps(drifted_journal, sort_keys=True, separators=(",", ":")).encode()
                        ).decode(),
                    }
                    with self.assertRaises(AuthorityProtocolError):
                        ledger.verify_e4_first_reservation_history(drifted_request)
            for field in (
                "active_state_before_bytes_digest", "final_active_state_bytes_digest",
                "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
                "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
                "ledger_before_bytes_digest", "lock_before_bytes_digest",
                "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
                "permit_envelope_bytes_digest", "single_use_nonce_digest",
            ):
                with self.subTest(drifted_candidate_binding=field):
                    drifted_candidate = dict(candidate)
                    drifted_candidate[field] = "sha256:" + "9" * 64
                    candidate_body = dict(drifted_candidate)
                    candidate_body.pop("candidate_digest")
                    drifted_candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                        json.dumps(candidate_body, sort_keys=True, separators=(",", ":")).encode()
                    ).hexdigest()
                    drifted_journal = dict(journal)
                    drifted_journal[field] = drifted_candidate[field]
                    drifted_journal["candidate_digest"] = drifted_candidate["candidate_digest"]
                    drifted_body = dict(drifted_journal)
                    drifted_body.pop("self_digest")
                    drifted_journal["self_digest"] = "sha256:" + hashlib.sha256(
                        json.dumps(drifted_body, sort_keys=True, separators=(",", ":")).encode()
                    ).hexdigest()
                    with self.assertRaises(AuthorityProtocolError):
                        ledger.verify_e4_first_reservation_history({
                            **arbitrary,
                            "canonical_candidate": base64.b64encode(
                                json.dumps(drifted_candidate, sort_keys=True, separators=(",", ":")).encode()
                            ).decode(),
                            "canonical_journal": base64.b64encode(
                                json.dumps(drifted_journal, sort_keys=True, separators=(",", ":")).encode()
                            ).decode(),
                        })
            forked_candidate = dict(candidate)
            forked_candidate["candidate_digest"] = "sha256:" + "9" * 64
            forked_request = {
                "canonical_candidate": base64.b64encode(json.dumps(forked_candidate, sort_keys=True, separators=(",", ":")).encode()).decode(),
                "canonical_envelope": issued["canonical_envelope"],
                "canonical_journal": base64.b64encode(b'{"record_type":"stage_d_e4_first_reservation_journal_v1"}').decode(),
                "operation": "verify_e4_first_reservation_history",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
            }
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_e4_first_reservation_history(forked_request)
            missing = dict(forked_request)
            missing.pop("canonical_journal")
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_e4_first_reservation_history(missing)
            noncanonical = dict(forked_request)
            noncanonical["canonical_candidate"] = base64.b64encode(b'{ "candidate_digest":"sha256:' + b'9' * 64 + b'"}').decode()
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_e4_first_reservation_history(noncanonical)

    def test_e4_first_commit_after_expiry_is_terminal_and_head_preserving(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            head = ledger.execution_anchor_current()["current_external_monotonic_head"]
            request = {
                "authority_contract_digest": "sha256:" + "1" * 64, "authority_current_head": head,
                "authorization_phase": "screen", "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:15:00Z", "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64, "ledger_header_digest": "sha256:" + "4" * 64,
                "operation": "issue_e4_phase_permit", "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": "sha256:" + "5" * 64,
            }
            with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc)):
                issued = ledger.issue_e4_phase_permit(request)
            prepared = ledger.prepare_e4_first_reservation(
                canonical_envelope=base64.b64decode(issued["canonical_envelope"]),
                first_reservation_intent_digest="sha256:" + "6" * 64,
                core_digest="sha256:" + "7" * 64,
            )
            candidate = {
                **{
                    field: "sha256:" + "9" * 64
                    for field in (
                        "active_state_before_bytes_digest", "final_active_state_bytes_digest",
                        "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
                        "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
                        "ledger_before_bytes_digest", "lock_before_bytes_digest",
                        "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
                        "permit_envelope_bytes_digest", "single_use_nonce_digest",
                    )
                },
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"], "candidate_digest": "",
                "core_digest": "sha256:" + "7" * 64, "expected_previous_head": head,
                "first_reservation_intent_digest": "sha256:" + "6" * 64, "issue_event_digest": issued["issue_event_digest"],
                "permit_digest": issued["permit_digest"], "prepare_token_digest": prepared["prepare_token_digest"],
                "reserved_next_head": prepared["reserved_next_head"],
            }
            candidate_body = dict(candidate)
            candidate_body.pop("candidate_digest")
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(candidate_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            with mock.patch.object(completion_authority_service, "_utc_now", return_value=datetime(2026, 8, 10, 0, 16, tzinfo=timezone.utc)):
                with self.assertRaises(AuthorityProtocolError):
                    ledger.commit_e4_first_reservation(prepare_token=prepared["prepare_token"], candidate=candidate)
            self.assertEqual(ledger.execution_anchor_current()["current_external_monotonic_head"], head)

    def test_e4_phase_permit_issue_is_durable_replayable_and_head_preserving(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            head = ledger.execution_anchor_current()["current_external_monotonic_head"]
            request = {
                "authority_contract_digest": "sha256:" + "1" * 64,
                "authority_current_head": head,
                "authorization_phase": "screen",
                "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:15:00Z",
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64,
                "ledger_header_digest": "sha256:" + "4" * 64,
                "operation": "issue_e4_phase_permit",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": "sha256:" + "5" * 64,
            }
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                first = ledger.issue_e4_phase_permit(request)
                second = ledger.issue_e4_phase_permit(request)
            self.assertEqual(first, second)
            self.assertEqual(
                ledger.execution_anchor_current()["current_external_monotonic_head"],
                head,
            )
            envelope = json.loads(base64.b64decode(first["canonical_envelope"]))
            self.assertEqual(
                tuple(envelope),
                (
                    "algorithm",
                    "issue_event_digest",
                    "key_id",
                    "record_type",
                    "schema_version",
                    "signature",
                    "signed_body",
                    "signer_identity",
                ),
            )
            self.assertEqual(envelope["record_type"], "stage_d_e4_phase_permit_v1")
            self.assertEqual(
                tuple(envelope["signed_body"]),
                (
                    "authority_contract_digest",
                    "authority_current_head",
                    "authorization_phase",
                    "authorization_record_digest",
                    "experiment_generation",
                    "expires_at_utc",
                    "host_binding_digest",
                    "issued_at_utc",
                    "ledger_header_digest",
                    "permit_id",
                    "record_type",
                    "schedule_digest",
                    "schema_version",
                    "single_use_nonce",
                    "test_only",
                ),
            )
            events = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(events), 1)
            self.assertEqual(json.loads(events[0])["record_type"], "stage_d_e4_phase_permit_issue_event_v1")
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 5, tzinfo=timezone.utc),
            ):
                verified = ledger.verify_e4_phase_permit(
                    {
                        "canonical_envelope": first["canonical_envelope"],
                        "operation": "verify_e4_phase_permit",
                        "protocol": "stage-d-e4-phase-permit-wire-v1",
                    }
                )
            self.assertIs(verified["verified"], True)
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 1)

    def test_e4_phase_permit_recovers_fsynced_event_before_envelope_response(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "ledger.jsonl"
            secret = b"authority-test-secret"
            ledger = CompletionAuthorityLedger(path, secret=secret)
            head = ledger.execution_anchor_current()["current_external_monotonic_head"]
            request = {
                "authority_contract_digest": "sha256:" + "1" * 64,
                "authority_current_head": head,
                "authorization_phase": "canary",
                "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:15:00Z",
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64,
                "ledger_header_digest": "sha256:" + "4" * 64,
                "operation": "issue_e4_phase_permit",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": "sha256:" + "5" * 64,
            }
            real_envelope = ledger._permit_envelope_from_event
            calls = 0

            def crash_once(event):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise RuntimeError("crash after durable issue event")
                return real_envelope(event)

            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ), mock.patch.object(ledger, "_permit_envelope_from_event", side_effect=crash_once):
                with self.assertRaises(RuntimeError):
                    ledger.issue_e4_phase_permit(request)
            restarted = CompletionAuthorityLedger(path, secret=secret)
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 1, tzinfo=timezone.utc),
            ):
                recovered = restarted.issue_e4_phase_permit(request)
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 1)
            self.assertEqual(recovered["issue_event_digest"], json.loads(path.read_text(encoding="utf-8"))["record_digest"])

    def test_e4_phase_permit_rejects_wire_schema_head_window_and_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(
                Path(raw) / "ledger.jsonl", secret=b"authority-test-secret"
            )
            head = ledger.execution_anchor_current()["current_external_monotonic_head"]
            base = {
                "authority_contract_digest": "sha256:" + "1" * 64,
                "authority_current_head": head,
                "authorization_phase": "canary",
                "authorization_record_digest": "sha256:" + "2" * 64,
                "expires_at_utc": "2026-08-10T00:20:00Z",
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "host_binding_digest": "sha256:" + "3" * 64,
                "ledger_header_digest": "sha256:" + "4" * 64,
                "operation": "issue_e4_phase_permit",
                "protocol": "stage-d-e4-phase-permit-wire-v1",
                "schedule_digest": "sha256:" + "5" * 64,
            }
            with mock.patch.object(
                completion_authority_service,
                "_utc_now",
                return_value=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
            ):
                for mutation in ("extra", "head", "window"):
                    candidate = dict(base)
                    if mutation == "extra":
                        candidate["caller_clock"] = "forbidden"
                    elif mutation == "head":
                        candidate["authority_current_head"] = "sha256:" + "9" * 64
                    else:
                        candidate["expires_at_utc"] = "2026-08-10T00:20:01Z"
                    with self.subTest(mutation=mutation), self.assertRaises(AuthorityProtocolError):
                        ledger.issue_e4_phase_permit(candidate)

    def test_dual_handoff_prepare_commit_replays_one_reserved_head(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(
                Path(raw) / "ledger.jsonl", secret=b"authority-test-secret"
            )
            previous = ledger.execution_anchor_current()["current_external_monotonic_head"]
            core = {
                "record_type": "stage_d_e4_dual_ledger_handoff_core_v1",
                "schema_version": 1,
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "canary_before_bytes_digest": "sha256:" + "1" * 64,
                "schedule_digest": "sha256:" + "2" * 64,
                "canary_ledger_header_digest": "sha256:" + "3" * 64,
                "screen_ledger_header_digest": "sha256:" + "4" * 64,
                "generation_call_count_before_screen": 1,
                "canary_cap": 1,
                "screen_cap": 40,
                "generation_cap": 41,
            }
            prepared = ledger.dual_ledger_handoff_prepare(previous, core)
            self.assertEqual(prepared, ledger.dual_ledger_handoff_prepare(previous, core))
            candidate = {
                "record_type": "stage_d_e4_dual_ledger_handoff_candidate_v1",
                "schema_version": 1,
                "expected_previous_head": previous,
                "reserved_next_head": prepared["reserved_next_head"],
                "core_digest": prepared["core_digest"],
                "prepare_token_digest": "sha256:" + hashlib.sha256(
                    str(prepared["prepare_token"]).encode("ascii")
                ).hexdigest(),
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "canary_after_bytes_digest": "sha256:" + "5" * 64,
                "screen_after_bytes_digest": "sha256:" + "6" * 64,
                "final_lock_bytes_digest": "sha256:" + "7" * 64,
                "final_screen_active_state_bytes_digest": "sha256:" + "8" * 64,
                "test_only": True,
                "candidate_digest": "",
            }
            body = dict(candidate)
            body.pop("candidate_digest")
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            committed = ledger.dual_ledger_handoff_commit(
                str(prepared["prepare_token"]), candidate
            )
            self.assertEqual(committed["current_external_monotonic_head"], prepared["reserved_next_head"])
            self.assertEqual(
                committed,
                ledger.dual_ledger_handoff_commit(
                    str(prepared["prepare_token"]), candidate
                ),
            )

    def test_dual_ledger_handoff_binding_is_canonical_and_head_free(self) -> None:
        binding = completion_authority_service.validate_e4_dual_ledger_handoff_binding(
            {
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                "canary_ledger_header_digest": "sha256:" + "1" * 64,
                "screen_ledger_header_digest": "sha256:" + "2" * 64,
                "schedule_digest": "sha256:" + "3" * 64,
                "generation_call_count_before_screen": 1,
                "canary_cap": 1,
                "screen_cap": 40,
                "generation_cap": 41,
            }
        )
        self.assertEqual(binding["generation_call_count_before_screen"], 1)
        self.assertNotIn("authority_current_head", binding)
        self.assertNotIn("expected_previous_head", binding)
        self.assertNotIn("reserved_next_head", binding)

    def test_append_retries_eintr_and_short_writes_before_success(self) -> None:
        for mode in ("eintr", "short"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as raw:
                path = Path(raw) / "ledger.jsonl"
                ledger = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
                real_write = os.write
                calls = 0

                def interrupted_or_short_write(fd: int, payload: bytes) -> int:
                    nonlocal calls
                    calls += 1
                    if mode == "eintr" and calls == 1:
                        raise InterruptedError
                    chunk = payload[: max(1, len(payload) // 3)]
                    return real_write(fd, chunk)

                with mock.patch.object(
                    completion_authority_service.os,
                    "write",
                    side_effect=interrupted_or_short_write,
                ):
                    token = ledger.prepare(b"ordinary-binding")
                restarted = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
                self.assertEqual(restarted.prepare(b"ordinary-binding"), token)
                self.assertGreater(calls, 1)

    def test_preconstructed_ledger_instances_serialize_one_shared_chain(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "ledger.jsonl"
            first = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            second = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            first.prepare(b"first-binding")
            second.prepare(b"second-binding")
            restarted = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
            self.assertEqual(restarted.head_digest, second.head_digest)

    def test_ledger_file_identity_mode_and_link_count_are_pinned(self) -> None:
        for mutation in ("replace-inode", "widen-mode", "extra-link"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as raw:
                path = Path(raw) / "ledger.jsonl"
                ledger = CompletionAuthorityLedger(path, secret=b"authority-test-secret")
                ledger.prepare(b"first-binding")
                if mutation == "replace-inode":
                    path.rename(path.with_suffix(".old"))
                    path.write_bytes(b"")
                    path.chmod(0o600)
                elif mutation == "widen-mode":
                    path.chmod(0o640)
                else:
                    os.link(path, path.with_suffix(".link"))
                with self.assertRaises(AuthorityProtocolError):
                    ledger.prepare(b"second-binding")

    def test_proposed_business_rejects_snapshot_and_historical_head_wrappers(self) -> None:
        for mutation in ("snapshot-tree", "historical-head", "wrapped-historical-head"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as raw:
                ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
                first_head = ledger.execution_anchor_current()["current_external_monotonic_head"]
                first_core = _execution_core()
                prepared = ledger.execution_anchor_prepare(first_head, first_core)
                ledger.execution_anchor_commit(
                    str(prepared["prepare_token"]),
                    _execution_candidate(first_head, prepared, first_core),
                )
                current_head = ledger.execution_anchor_current()["current_external_monotonic_head"]
                business = _valid_proposed_after_business(phase_state="closed")
                if mutation == "snapshot-tree":
                    business["snapshot"] = {"payload": {"lock": "raw-before"}}
                elif mutation == "historical-head":
                    business["permit_digest"] = first_head
                else:
                    wrapped = base64.urlsafe_b64encode(str(first_head).encode()).decode().rstrip("=")
                    business["schedule_slots"] = [wrapped]
                core = _execution_core(transition_kind="close_execution_phase", business=business)
                with self.assertRaises(AuthorityProtocolError):
                    ledger.execution_anchor_prepare(str(current_head), core)

    def test_execution_anchor_prepare_replay_reserves_one_exact_head(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            previous = ledger.execution_anchor_current()["current_external_monotonic_head"]
            core = {
                "record_type": "stage_d_authority_transition_core_v1",
                "schema_version": 1,
                "transition_kind": "initial-release",
                "lock_before_bytes_digest": "sha256:" + "a" * 64,
                "ledger_before_bytes_digest": "sha256:" + "b" * 64,
                "source_digest": "sha256:" + "c" * 64,
                "runtime_digest": "sha256:" + "d" * 64,
                "runtime_commit": "e" * 40,
                "schedule_digest": "sha256:" + "f" * 64,
                "ledger_header_digest": "sha256:" + "1" * 64,
                "lock_after_revision": 2,
                "ledger_after_revision": 2,
                "attempt_ordinal": None,
                "permit_digest": None,
                "evidence_root_digest": None,
                "receipt_digest": None,
                "proposed_after_business": _valid_proposed_after_business(),
            }
            first = ledger.execution_anchor_prepare(previous, core)
            self.assertEqual(first, ledger.execution_anchor_prepare(previous, core))
            self.assertNotEqual(first["reserved_next_head"], previous)
            changed = dict(core, transition_kind="close_execution_phase")
            with self.assertRaises(AuthorityProtocolError):
                ledger.execution_anchor_prepare(previous, changed)

    def test_execution_anchor_core_recursively_rejects_raw_state_head_and_final_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            previous = ledger.execution_anchor_current()["current_external_monotonic_head"]
            base = {
                "record_type": "stage_d_authority_transition_core_v1",
                "schema_version": 1,
                "transition_kind": "initial-release",
                "lock_before_bytes_digest": "sha256:" + "a" * 64,
                "ledger_before_bytes_digest": "sha256:" + "b" * 64,
                "source_digest": "sha256:" + "c" * 64,
                "runtime_digest": "sha256:" + "d" * 64,
                "runtime_commit": "e" * 40,
                "schedule_digest": "sha256:" + "f" * 64,
                "ledger_header_digest": "sha256:" + "1" * 64,
                "lock_after_revision": 2,
                "ledger_after_revision": 2,
                "attempt_ordinal": None,
                "permit_digest": None,
                "evidence_root_digest": None,
                "receipt_digest": None,
                "proposed_after_business": _valid_proposed_after_business(),
            }
            for field, value in (
                ("lock_before_bytes", "{}"),
                ("nested", {"previous_external_monotonic_head": previous}),
                ("payload", [previous]),
                ("prepare_token", "opaque"),
                ("final_lock_bytes", "{}"),
                ("final_self_digest", "sha256:" + "2" * 64),
            ):
                with self.subTest(field=field), self.assertRaises(AuthorityProtocolError):
                    ledger.execution_anchor_prepare(previous, dict(base, **{field: value}))

    def test_execution_anchor_commit_cannot_drift_prepare_core_before_digests(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            previous = ledger.execution_anchor_current()["current_external_monotonic_head"]
            core = {
                "record_type": "stage_d_authority_transition_core_v1", "schema_version": 1,
                "transition_kind": "initial-release",
                "lock_before_bytes_digest": "sha256:" + "a" * 64,
                "ledger_before_bytes_digest": "sha256:" + "b" * 64,
                "source_digest": "sha256:" + "c" * 64,
                "runtime_digest": "sha256:" + "d" * 64, "runtime_commit": "e" * 40,
                "schedule_digest": "sha256:" + "f" * 64,
                "ledger_header_digest": "sha256:" + "1" * 64,
                "lock_after_revision": 2, "ledger_after_revision": 2,
                "attempt_ordinal": None, "permit_digest": None,
                "evidence_root_digest": None, "receipt_digest": None,
                "proposed_after_business": _valid_proposed_after_business(),
            }
            prepared = ledger.execution_anchor_prepare(previous, core)
            candidate = {
                "record_type": "stage_d_authority_transition_candidate_v1", "schema_version": 1,
                "expected_previous_head": previous,
                "reserved_next_head": prepared["reserved_next_head"],
                "core_digest": prepared["core_digest"],
                "prepare_token_digest": "sha256:" + hashlib.sha256(prepared["prepare_token"].encode()).hexdigest(),
                "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
                "lock_before_bytes_digest": "sha256:" + "9" * 64,
                "ledger_before_bytes_digest": core["ledger_before_bytes_digest"],
                "final_lock_bytes_digest": "sha256:" + "2" * 64,
                "final_ledger_bytes_digest": "sha256:" + "3" * 64,
                "final_ledger_history_bytes_digest": "sha256:" + "3" * 64,
                "final_ledger_snapshot_bytes_digest": "sha256:" + "3" * 64,
                "final_ledger_head_bytes_digest": "sha256:" + "7" * 64,
                "final_lock_self_digest": "sha256:" + "4" * 64,
                "final_ledger_self_digest": "sha256:" + "5" * 64,
                "transition_kind": "initial-release",
                "execution_state_digest": "sha256:" + "6" * 64,
                "test_only": True, "candidate_digest": "",
            }
            body = dict(candidate)
            body.pop("candidate_digest")
            candidate["candidate_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            with self.assertRaises(AuthorityProtocolError):
                ledger.execution_anchor_commit(prepared["prepare_token"], candidate)

    def test_attestation_payload_projection_matches_service_closed_body(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            body = {
                "record_type": "stage-d-authority-attestation-v1",
                "schema_version": 1,
                "authority_id": ledger.authority_id,
                "algorithm": ledger.algorithm,
                "key_id": ledger.key_id,
                "contract_digest": "sha256:" + "a" * 64,
                "evidence_body_digest": "sha256:" + "b" * 64,
                "source_digest": "sha256:" + "c" * 64,
                "runtime_commit": "d" * 40,
                "issued_at_utc": "2026-08-05T00:00:00Z",
                "expires_at_utc": "2026-08-05T01:00:00Z",
                "ledger_head": ledger.head_digest,
                "challenge": "e" * 64,
                "signature": "f" * 64,
            }
            challenge = ledger.issue_attestation_challenge()
            projected = _attestation_payload(body)
            result = ledger.attest(projected, challenge=str(challenge["challenge"]))
            self.assertEqual(result["challenge"], challenge["challenge"])

    def test_attestation_with_stale_ledger_head_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            payload = json.dumps(
                {
                    "record_type": "stage-d-authority-attestation-v1",
                    "schema_version": 1,
                    "authority_id": ledger.authority_id,
                    "algorithm": ledger.algorithm,
                    "key_id": ledger.key_id,
                    "contract_digest": "sha256:" + "a" * 64,
                    "evidence_body_digest": "sha256:" + "b" * 64,
                    "source_digest": "sha256:" + "c" * 64,
                    "runtime_commit": "d" * 40,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            challenge = ledger.issue_attestation_challenge()
            attestation = ledger.attest(payload, challenge=str(challenge["challenge"]))
            ledger.prepare(b"advance-ledger")
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_attestation(
                    payload,
                    challenge=str(attestation["challenge"]),
                    issued_at_utc=str(attestation["issued_at_utc"]),
                    expires_at_utc=str(attestation["expires_at_utc"]),
                    ledger_head=str(attestation["ledger_head"]),
                    signature=str(attestation["signature"]),
                )

    def test_prepare_is_idempotent_but_binding_is_single_use(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            binding = b'{"generation":"g","nonce":"n"}'
            first = ledger.prepare(binding)
            self.assertEqual(first, ledger.prepare(binding))
            second = ledger.prepare(b'{"generation":"g","nonce":"other"}')
            self.assertNotEqual(first, second)

    def test_commit_is_idempotent_and_rejects_different_payload(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            payload = b"completion"
            signature = ledger.commit(token, payload)
            self.assertEqual(signature, ledger.commit(token, payload))
            with self.assertRaises(AuthorityProtocolError):
                ledger.commit(token, b"different")
            ledger.verify(payload, signature)

    def test_abort_survives_reload_and_prevents_commit(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            ledger.abort(token, b"runner failed")
            restarted = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            with self.assertRaises(AuthorityProtocolError):
                restarted.commit(token, b"completion")

    def test_ledger_is_append_only_jsonl_with_integrity_digest(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            ledger.commit(token, b"completion")
            lines = ledger_path.read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(len(lines), 2)
            self.assertTrue(all('"record_digest"' in line for line in lines))
            self.assertEqual(ledger.authority_id, "ghb-completion-authority-v1")
            self.assertEqual(ledger.algorithm, "external-hmac-sha256-v1")

    def test_ledger_exposes_a_stable_head_digest(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            initial = ledger.head_digest
            ledger.prepare(b"binding")
            self.assertNotEqual(initial, ledger.head_digest)

    def test_attestation_is_domain_separated_and_challenge_bound(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            payload = json.dumps(
                {
                    "record_type": "stage-d-authority-attestation-v1",
                    "schema_version": 1,
                    "authority_id": ledger.authority_id,
                    "algorithm": ledger.algorithm,
                    "key_id": ledger.key_id,
                    "contract_digest": "sha256:" + "a" * 64,
                    "evidence_body_digest": "sha256:" + "b" * 64,
                    "source_digest": "sha256:" + "c" * 64,
                    "runtime_commit": "1" * 40,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            completion_token = ledger.prepare(b"binding")
            completion_signature = ledger.commit(completion_token, payload)
            challenge = ledger.issue_attestation_challenge()
            attestation = ledger.attest(payload, challenge=challenge["challenge"])
            self.assertNotEqual(attestation["signature"], completion_signature)
            self.assertEqual(attestation["ledger_head"], challenge["ledger_head"])
            with self.assertRaises(AuthorityProtocolError):
                ledger.verify_attestation(
                    payload,
                    challenge=attestation["challenge"],
                    issued_at_utc=attestation["issued_at_utc"],
                    expires_at_utc=attestation["expires_at_utc"],
                    ledger_head=attestation["ledger_head"],
                    signature=completion_signature,
                )
            with self.assertRaises(AuthorityProtocolError):
                ledger.attest(payload, challenge=challenge["challenge"])

    def test_attestation_rejects_arbitrary_payload_shape(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger = CompletionAuthorityLedger(Path(raw) / "ledger.jsonl", secret=b"authority-test-secret")
            challenge = ledger.issue_attestation_challenge()
            with self.assertRaises(AuthorityProtocolError):
                ledger.attest(b"arbitrary", challenge=challenge["challenge"])

    def test_socket_server_exposes_prepare_commit_and_abort_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            socket_path = root / "authority.sock"
            ledger = CompletionAuthorityLedger(root / "ledger.jsonl", secret=b"authority-test-secret")
            server = CompletionAuthorityServer(
                socket_path,
                ledger,
                client_uid=os.getuid() + 1,
                client_gid=os.getgid(),
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 1
                while not socket_path.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                # The client-side production check is intentionally bypassed
                # only in this protocol unit test; peer-UID rejection is
                # covered separately by the server's boundary test.
                with mock.patch.object(server, "_validate_peer"), mock.patch.object(
                    generation_termination,
                    "_validate_external_authority_socket",
                    return_value=socket_path,
                ), mock.patch.object(
                    generation_termination,
                    "_validate_connected_peer",
                ):
                    client = ExternalCompletionAuthority(
                        socket_path,
                        expected_service_uid=4242,
                        expected_service_gid=4343,
                        expected_client_uid=os.getuid(),
                        expected_client_gid=os.getgid(),
                        expected_socket_gid=os.getgid(),
                    )
                    client._request("probe")
                    token = client.prepare(b"binding")
                    signature = client.commit(token, b"completion")
                    client.verify(b"completion", signature)
                    challenge = client.attestation_challenge()
                    attestation_body = {
                        "record_type": "stage-d-authority-attestation-v1",
                        "schema_version": 1,
                        "authority_id": client.authority_id,
                        "algorithm": client.algorithm,
                        "key_id": client._observed_key_id,
                        "contract_digest": "sha256:" + "a" * 64,
                        "evidence_body_digest": "sha256:" + "b" * 64,
                        "source_digest": "sha256:" + "c" * 64,
                        "runtime_commit": "1" * 40,
                    }
                    attestation = client.attest(
                        json.dumps(attestation_body, sort_keys=True, separators=(",", ":")).encode(),
                        challenge=challenge["challenge"],
                    )
                    self.assertEqual(attestation["key_id"], client._observed_key_id)
                    self.assertEqual(attestation["ledger_head"], ledger.head_digest)
                    client.verify_attestation(
                        json.dumps(attestation_body, sort_keys=True, separators=(",", ":")).encode(),
                        attestation["signature"],
                        challenge=attestation["challenge"],
                        issued_at_utc=attestation["issued_at_utc"],
                        expires_at_utc=attestation["expires_at_utc"],
                        expected_ledger_head=ledger.head_digest,
                    )
                    self.assertTrue(signature)
            finally:
                server.shutdown()
                thread.join(timeout=2)

    def test_server_requires_an_explicit_client_identity_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger = CompletionAuthorityLedger(root / "ledger.jsonl", secret=b"authority-test-secret")
            with self.assertRaises(AuthorityProtocolError):
                CompletionAuthorityServer(root / "authority.sock", ledger)

    def test_server_peer_credentials_require_allowlisted_uid_and_gid(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger = CompletionAuthorityLedger(root / "ledger.jsonl", secret=b"authority-test-secret")
            server = CompletionAuthorityServer(
                root / "authority.sock",
                ledger,
                client_uid=4242,
                client_gid=4343,
            )

            def peer(uid: int, gid: int) -> socket.socket:
                connection = mock.Mock()
                connection.getsockopt.return_value = struct.pack("3i", 123, uid, gid)
                return connection

            server._validate_peer(peer(4242, 4343))
            with self.assertRaises(AuthorityProtocolError):
                server._validate_peer(peer(4243, 4343))
            with self.assertRaises(AuthorityProtocolError):
                server._validate_peer(peer(4242, 4344))

    def test_server_fails_closed_when_peer_credentials_are_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger = CompletionAuthorityLedger(root / "ledger.jsonl", secret=b"authority-test-secret")
            server = CompletionAuthorityServer(
                root / "authority.sock",
                ledger,
                client_uid=4242,
                client_gid=4343,
            )
            connection = mock.Mock()
            connection.getsockopt.side_effect = OSError("unsupported")
            with self.assertRaises(AuthorityProtocolError):
                server._validate_peer(connection)

    def test_external_socket_contract_requires_shared_group_mode_and_pins_identity(self) -> None:
        info = mock.Mock(st_uid=4242, st_gid=4343, st_mode=stat.S_IFSOCK | 0o660)
        with mock.patch(
            "tools.ghb_phase1b.generation_termination.os.getuid",
            return_value=1000,
        ):
            self.assertEqual(
                _validate_external_authority_socket_metadata(
                    info,
                    expected_uid=4242,
                    expected_socket_gid=4343,
                ),
                (4242, 4343),
            )
            info.st_mode = stat.S_IFSOCK | 0o600
            with self.assertRaises(GenerationTerminationError):
                _validate_external_authority_socket_metadata(
                    info,
                    expected_uid=4242,
                    expected_socket_gid=4343,
                )
            info.st_mode = stat.S_IFSOCK | 0o666
            with self.assertRaises(GenerationTerminationError):
                _validate_external_authority_socket_metadata(
                    info,
                    expected_uid=4242,
                    expected_socket_gid=4343,
                )

    def test_connected_peer_must_match_pinned_uid_and_gid(self) -> None:
        client = mock.Mock()
        client.getsockopt.return_value = struct.pack("3i", 123, 4242, 4343)
        with mock.patch(
            "tools.ghb_phase1b.generation_termination.os.getuid",
            return_value=1000,
        ):
            _validate_connected_peer(client, expected_uid=4242, expected_gid=4343)
            with self.assertRaises(GenerationTerminationError):
                _validate_connected_peer(client, expected_uid=4243, expected_gid=4343)
            with self.assertRaises(GenerationTerminationError):
                _validate_connected_peer(client, expected_uid=4242, expected_gid=4344)

    def test_default_authority_loads_key_uid_and_gid_pins(self) -> None:
        with tempfile.TemporaryDirectory(dir=str(Path.cwd())) as raw:
            root = Path(raw)
            key = root / "key-id"
            service_uid = root / "service.uid"
            service_gid = root / "service.gid"
            client_uid = root / "client.uid"
            client_gid = root / "client.gid"
            socket_gid = root / "socket.gid"
            key.write_text("sha256:" + "a" * 64 + "\n", encoding="ascii")
            service_uid.write_text("4242\n", encoding="ascii")
            service_gid.write_text("4343\n", encoding="ascii")
            client_uid.write_text("2000\n", encoding="ascii")
            client_gid.write_text(f"{os.getgid()}\n", encoding="ascii")
            socket_gid.write_text("4444\n", encoding="ascii")
            for path in (key, service_uid, service_gid, client_uid, client_gid, socket_gid):
                path.chmod(0o400)
            with mock.patch.object(generation_termination, "_DEFAULT_AUTHORITY_KEY_ID", key), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_UID", service_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_GID", service_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_UID", client_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_GID", client_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SOCKET_GID", socket_gid
            ), mock.patch.object(
                generation_termination, "ExternalCompletionAuthority", return_value="authority"
            ) as external_authority, mock.patch.object(
                generation_termination.os, "getuid", return_value=2000
            ):
                self.assertEqual(get_completion_authority(), "authority")
                external_authority.assert_called_once_with(
                    expected_key_id="sha256:" + "a" * 64,
                    expected_service_uid=4242,
                    expected_service_gid=4343,
                    expected_client_uid=2000,
                    expected_client_gid=os.getgid(),
                    expected_socket_gid=4444,
                )

    def test_default_authority_rejects_adapter_owned_pin(self) -> None:
        with tempfile.TemporaryDirectory(dir=str(Path.cwd())) as raw:
            root = Path(raw)
            key = root / "key-id"
            service_uid = root / "service.uid"
            service_gid = root / "service.gid"
            client_uid = root / "client.uid"
            client_gid = root / "client.gid"
            socket_gid = root / "socket.gid"
            key.write_text("sha256:" + "a" * 64 + "\n", encoding="ascii")
            service_uid.write_text(f"{os.getuid()}\n", encoding="ascii")
            service_gid.write_text("4343\n", encoding="ascii")
            client_uid.write_text(f"{os.getuid() + 1}\n", encoding="ascii")
            client_gid.write_text(f"{os.getgid()}\n", encoding="ascii")
            socket_gid.write_text("4444\n", encoding="ascii")
            for path in (key, service_uid, service_gid, client_uid, client_gid, socket_gid):
                path.chmod(0o400)
            with mock.patch.object(generation_termination, "_DEFAULT_AUTHORITY_KEY_ID", key), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_UID", service_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_GID", service_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_UID", client_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_GID", client_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SOCKET_GID", socket_gid
            ):
                with self.assertRaises(GenerationTerminationError):
                    get_completion_authority()

    def test_default_authority_rejects_writable_operator_pin(self) -> None:
        with tempfile.TemporaryDirectory(dir=str(Path.cwd())) as raw:
            root = Path(raw)
            key = root / "key-id"
            service_uid = root / "service.uid"
            service_gid = root / "service.gid"
            client_uid = root / "client.uid"
            client_gid = root / "client.gid"
            socket_gid = root / "socket.gid"
            key.write_text("sha256:" + "a" * 64 + "\n", encoding="ascii")
            service_uid.write_text("4242\n", encoding="ascii")
            service_gid.write_text("4343\n", encoding="ascii")
            client_uid.write_text(f"{os.getuid()}\n", encoding="ascii")
            client_gid.write_text(f"{os.getgid()}\n", encoding="ascii")
            socket_gid.write_text("4444\n", encoding="ascii")
            key.chmod(0o460)
            service_uid.chmod(0o400)
            service_gid.chmod(0o400)
            client_uid.chmod(0o400)
            client_gid.chmod(0o400)
            socket_gid.chmod(0o400)
            with mock.patch.object(generation_termination, "_DEFAULT_AUTHORITY_KEY_ID", key), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_UID", service_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SERVICE_GID", service_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_UID", client_uid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_CLIENT_GID", client_gid
            ), mock.patch.object(
                generation_termination, "_DEFAULT_AUTHORITY_SOCKET_GID", socket_gid
            ):
                with self.assertRaises(GenerationTerminationError):
                    get_completion_authority()


if __name__ == "__main__":
    unittest.main()
