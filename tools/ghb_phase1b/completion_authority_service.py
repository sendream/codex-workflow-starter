"""Small external completion-authority service and append-only ledger.

The live process talks to this component over a Unix socket.  The service is
intended to run under a distinct OS principal and owns the ledger directory;
the client never treats a JSON marker written by the candidate process as an
authority proof.  The implementation deliberately uses only the standard
library so the protocol can be exercised in a clean checkout.
"""

from __future__ import annotations

import base64
import argparse
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import stat
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping


class AuthorityProtocolError(ValueError):
    """A request or append-only ledger transition is invalid."""


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _canonical(value: Mapping[str, object]) -> bytes:
    return json.dumps(
        dict(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


_ATTESTATION_RECORD_TYPE = "stage-d-authority-attestation-v1"
_ATTESTATION_DOMAIN = b"ghb-stage-d-attestation-v1\0"
_ATTESTATION_BODY_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_ATTESTATION_TTL = timedelta(minutes=10)
_E4_PERMIT_PROTOCOL = "stage-d-e4-phase-permit-wire-v1"
_E4_PERMIT_ISSUE_REQUEST_FIELDS = frozenset(
    {
        "authority_contract_digest", "authority_current_head", "authorization_phase",
        "authorization_record_digest", "expires_at_utc", "experiment_generation",
        "host_binding_digest", "ledger_header_digest", "operation", "protocol",
        "schedule_digest",
    }
)
_E4_PERMIT_BODY_FIELDS = (
    "authority_contract_digest", "authority_current_head", "authorization_phase",
    "authorization_record_digest", "experiment_generation", "expires_at_utc",
    "host_binding_digest", "issued_at_utc", "ledger_header_digest", "permit_id",
    "record_type", "schedule_digest", "schema_version", "single_use_nonce", "test_only",
)
_E4_PERMIT_BINDING_FIELDS = (
    "authority_contract_digest", "authorization_phase", "authorization_record_digest",
    "experiment_generation", "expires_at_utc", "host_binding_digest",
    "ledger_header_digest", "schedule_digest", "test_only",
)
_E4_PERMIT_EVENT_FIELDS = frozenset(
    {
        "algorithm", "authorization_binding", "event", "issue_head", "issued_at_utc",
        "key_id", "permit_id", "previous_digest", "record_digest", "record_type",
        "schema_version", "signer_identity", "single_use_nonce", "unsigned_body_digest",
    }
)
_E4_PERMIT_ENVELOPE_FIELDS = (
    "algorithm", "issue_event_digest", "key_id", "record_type", "schema_version",
    "signature", "signed_body", "signer_identity",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_whole_utc(value: object) -> datetime:
    if type(value) is not str or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value) is None:
        raise AuthorityProtocolError("e4 phase permit timestamp is invalid")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise AuthorityProtocolError("e4 phase permit timestamp is invalid") from error
_TRANSITION_KINDS = frozenset(
    {
        "initial-release",
        "reserve_attempt",
        "mark_invocation_started",
        "commit_attempt",
        "close_execution_phase",
        "recover_orphan_attempt",
        "handoff_canary_to_screen",
        "reserve_first_e4_attempt",
        "open_execution_phase",
    }
)
_E4_FIRST_COMMIT_FIELDS = frozenset(
    {
        "authority_prepare_record_digest", "candidate_digest", "committed_at_utc",
        "core_digest", "event", "expected_previous_head",
        "first_reservation_intent_digest", "issue_event_digest", "permit_digest",
        "prepare_token_digest", "previous_digest", "record_digest", "record_type",
        "reserved_next_head", "schema_version", "transition_kind",
    }
)
_E4_HISTORY_REQUEST_FIELDS = frozenset(
    {"canonical_candidate", "canonical_envelope", "canonical_journal", "operation", "protocol"}
)
_E4_FIRST_JOURNAL_FIELDS = frozenset(
    {
        "active_state_before_bytes_digest", "authority_expected_previous_head",
        "authority_prepare_record_digest", "authority_prepare_token_digest",
        "authority_reserved_next_head", "candidate_digest", "commit_event_digest",
        "committed_at_utc", "core_digest", "final_active_state_bytes_digest",
        "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
        "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
        "first_reservation_intent_digest", "issue_event_digest", "journal_state",
        "ledger_before_bytes_digest", "lock_before_bytes_digest",
        "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
        "permit_digest", "permit_envelope_bytes_digest", "publication_bitmap",
        "record_type", "schema_version", "self_digest", "single_use_nonce_digest",
    }
)
_E4_FIRST_CANDIDATE_FIELDS = frozenset(
    {
        "active_state_before_bytes_digest",
        "authority_prepare_record_digest", "candidate_digest", "core_digest",
        "expected_previous_head", "final_active_state_bytes_digest",
        "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
        "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
        "first_reservation_intent_digest", "issue_event_digest",
        "ledger_before_bytes_digest", "lock_before_bytes_digest",
        "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
        "permit_digest", "permit_envelope_bytes_digest", "prepare_token_digest",
        "reserved_next_head", "single_use_nonce_digest",
    }
)
_E4_CONSUME_MARKER_FIELDS = frozenset(
    {
        "authority_expected_previous_head", "authority_prepare_record_digest",
        "authority_reserved_next_head", "core_digest", "first_reservation_intent_digest",
        "issue_event_digest", "permit_digest", "permit_envelope_bytes_digest",
        "record_type", "schema_version", "self_digest", "single_use_nonce_digest", "status",
    }
)
_E4_FINAL_PUBLICATION_BITMAP = {
    "active_state": True,
    "ledger_head": True,
    "ledger_history": True,
    "ledger_snapshot": True,
    "lock": True,
    "marker": True,
}
_E4_DUAL_LEDGER_HANDOFF_FIELDS = frozenset(
    {
        "experiment_generation",
        "canary_ledger_header_digest",
        "screen_ledger_header_digest",
        "schedule_digest",
        "generation_call_count_before_screen",
        "canary_cap",
        "screen_cap",
        "generation_cap",
    }
)
_E4_DUAL_HANDOFF_CORE_FIELDS = _E4_DUAL_LEDGER_HANDOFF_FIELDS | {
    "record_type",
    "schema_version",
    "canary_before_bytes_digest",
}
_E4_DUAL_HANDOFF_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "expected_previous_head",
        "reserved_next_head",
        "core_digest",
        "prepare_token_digest",
        "authority_prepare_record_digest",
        "canary_after_bytes_digest",
        "screen_after_bytes_digest",
        "final_lock_bytes_digest",
        "final_screen_active_state_bytes_digest",
        "test_only",
        "candidate_digest",
    }
)


def validate_e4_dual_ledger_handoff_binding(value: object) -> dict[str, object]:
    """Validate the closed, head-free Canary-to-Screen handoff binding."""

    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_LEDGER_HANDOFF_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger handoff fields are not closed")
    binding = value.copy()
    if (
        binding["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or type(binding["generation_call_count_before_screen"]) is not int
        or binding["generation_call_count_before_screen"] != 1
        or type(binding["canary_cap"]) is not int
        or binding["canary_cap"] != 1
        or type(binding["screen_cap"]) is not int
        or binding["screen_cap"] != 40
        or type(binding["generation_cap"]) is not int
        or binding["generation_cap"] != 41
    ):
        raise AuthorityProtocolError("e4 dual-ledger handoff binding is invalid")
    for field in (
        "canary_ledger_header_digest",
        "screen_ledger_header_digest",
        "schedule_digest",
    ):
        if type(binding[field]) is not str or _DIGEST.fullmatch(binding[field]) is None:
            raise AuthorityProtocolError("e4 dual-ledger handoff digest is invalid")
    return binding


def _validate_e4_dual_handoff_core(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_HANDOFF_CORE_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger handoff core fields are not closed")
    core = value.copy()
    if core.pop("record_type") != "stage_d_e4_dual_ledger_handoff_core_v1" or core.pop("schema_version") != 1:
        raise AuthorityProtocolError("e4 dual-ledger handoff core is invalid")
    before = core.pop("canary_before_bytes_digest")
    validate_e4_dual_ledger_handoff_binding(core)
    if type(before) is not str or _DIGEST.fullmatch(before) is None:
        raise AuthorityProtocolError("e4 dual-ledger handoff before digest is invalid")
    return value.copy()


def _validate_e4_dual_handoff_candidate(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_HANDOFF_CANDIDATE_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger handoff candidate fields are not closed")
    candidate = value.copy()
    if (
        candidate["record_type"] != "stage_d_e4_dual_ledger_handoff_candidate_v1"
        or candidate["schema_version"] != 1
        or type(candidate["test_only"]) is not bool
    ):
        raise AuthorityProtocolError("e4 dual-ledger handoff candidate is invalid")
    for field in _E4_DUAL_HANDOFF_CANDIDATE_FIELDS - {
        "record_type", "schema_version", "test_only"
    }:
        if type(candidate[field]) is not str or _DIGEST.fullmatch(candidate[field]) is None:
            raise AuthorityProtocolError("e4 dual-ledger handoff candidate digest is invalid")
    body = candidate.copy()
    supplied = body.pop("candidate_digest")
    if supplied != _digest(_canonical(body)):
        raise AuthorityProtocolError("e4 dual-ledger handoff candidate self digest is invalid")
    return candidate


def _validate_e4_first_reservation_candidate(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_FIRST_CANDIDATE_FIELDS:
        raise AuthorityProtocolError("e4 first reservation candidate is invalid")
    candidate = value.copy()
    if any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in candidate.values()):
        raise AuthorityProtocolError("e4 first reservation candidate is invalid")
    body = candidate.copy()
    supplied = body.pop("candidate_digest")
    if supplied != _digest(_canonical(body)):
        raise AuthorityProtocolError("e4 first reservation candidate self digest is invalid")
    return candidate


def _e4_consume_marker_from_history(
    *, candidate: Mapping[str, object], journal: Mapping[str, object]
) -> tuple[dict[str, object], bytes]:
    marker: dict[str, object] = {
        "authority_expected_previous_head": candidate["expected_previous_head"],
        "authority_prepare_record_digest": candidate["authority_prepare_record_digest"],
        "authority_reserved_next_head": candidate["reserved_next_head"],
        "core_digest": candidate["core_digest"],
        "first_reservation_intent_digest": candidate["first_reservation_intent_digest"],
        "issue_event_digest": candidate["issue_event_digest"],
        "permit_digest": candidate["permit_digest"],
        "permit_envelope_bytes_digest": journal["permit_envelope_bytes_digest"],
        "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
        "schema_version": 1,
        "self_digest": "",
        "single_use_nonce_digest": journal["single_use_nonce_digest"],
        "status": "consumed-before-authority-commit",
    }
    if set(marker) != _E4_CONSUME_MARKER_FIELDS:
        raise AuthorityProtocolError("e4 first reservation consume marker is invalid")
    body = marker.copy()
    body.pop("self_digest")
    marker["self_digest"] = _digest(_canonical(body))
    return marker, _canonical(marker)
_TRANSITION_CORE_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "transition_kind",
        "lock_before_bytes_digest",
        "ledger_before_bytes_digest",
        "source_digest",
        "runtime_digest",
        "runtime_commit",
        "schedule_digest",
        "ledger_header_digest",
        "lock_after_revision",
        "ledger_after_revision",
        "attempt_ordinal",
        "permit_digest",
        "evidence_root_digest",
        "receipt_digest",
        "proposed_after_business",
    }
)
_FINAL_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "expected_previous_head",
        "reserved_next_head",
        "core_digest",
        "prepare_token_digest",
        "authority_prepare_record_digest",
        "lock_before_bytes_digest",
        "ledger_before_bytes_digest",
        "final_lock_bytes_digest",
        "final_ledger_bytes_digest",
        "final_ledger_history_bytes_digest",
        "final_ledger_snapshot_bytes_digest",
        "final_ledger_head_bytes_digest",
        "final_lock_self_digest",
        "final_ledger_self_digest",
        "transition_kind",
        "execution_state_digest",
        "test_only",
        "candidate_digest",
    }
)
_E4_DUAL_CORE_FIELDS = frozenset(
    {
        "active_state_before_bytes_digest", "canary_head_before_bytes_digest",
        "canary_header_before_bytes_digest", "canary_history_before_bytes_digest",
        "canary_snapshot_before_bytes_digest", "first_reservation_intent_bytes_digest",
        "fixed_root_binding_digest", "lock_before_bytes_digest",
        "permit_envelope_bytes_digest", "proposed_after_business", "record_type",
        "schema_version", "screen_head_before_bytes_digest",
        "screen_header_before_bytes_digest", "screen_history_before_bytes_digest",
        "screen_snapshot_before_bytes_digest", "task12_packet_digest", "test_only",
        "transition_kind",
    }
)
_E4_DUAL_BUSINESS_FIELDS = frozenset(
    {
        "attempt_ordinal", "canary_conservative_model_call_count", "canary_finalized",
        "canary_ledger_header_digest", "canary_ledger_revision", "canary_model_call_cap",
        "canary_phase_state", "canary_schedule_digest", "evidence_root_digest",
        "experiment_generation", "first_reservation_intent_digest",
        "generation_call_count_before_phase", "generation_model_call_cap",
        "issue_event_digest", "lock_after_revision", "permit_consume_marker_self_digest",
        "permit_digest", "receipt_digest", "runtime_commit", "runtime_digest",
        "screen_conservative_model_call_count", "screen_ledger_header_digest",
        "screen_ledger_revision", "screen_model_call_cap", "screen_phase_state",
        "screen_schedule_digest", "selected_phase", "source_digest", "state_revision",
        "transition_kind",
    }
)
_E4_DUAL_CANDIDATE_FIELDS = frozenset(
    {
        "active_state_before_bytes_digest", "authority_prepare_record_digest",
        "canary_head_before_bytes_digest", "canary_header_before_bytes_digest",
        "canary_history_before_bytes_digest", "canary_snapshot_before_bytes_digest",
        "candidate_digest", "core_digest", "expected_previous_head", "final_active_state",
        "final_active_state_bytes_digest", "final_active_state_self_digest",
        "final_canary_head", "final_canary_head_bytes_digest",
        "final_canary_head_self_digest", "final_canary_header",
        "final_canary_header_bytes_digest", "final_canary_history_bytes_digest",
        "final_canary_snapshot", "final_canary_snapshot_bytes_digest",
        "final_canary_snapshot_self_digest", "final_lock", "final_lock_bytes_digest",
        "final_lock_self_digest", "final_permit_consume_marker_bytes_digest",
        "final_screen_head", "final_screen_head_bytes_digest", "final_screen_head_self_digest",
        "final_screen_header", "final_screen_header_bytes_digest",
        "final_screen_history_bytes_digest", "final_screen_snapshot",
        "final_screen_snapshot_bytes_digest", "final_screen_snapshot_self_digest",
        "first_reservation_intent_bytes_digest", "fixed_root_binding_digest",
        "lock_before_bytes_digest", "permit_envelope_bytes_digest", "prepare_token_digest",
        "record_type", "reserved_next_head", "schema_version",
        "screen_head_before_bytes_digest", "screen_header_before_bytes_digest",
        "screen_history_before_bytes_digest", "screen_snapshot_before_bytes_digest",
        "task12_packet_digest", "test_only", "transition_kind",
    }
)
_E4_ACTIVE_STATE_V2_FIELDS = _E4_DUAL_BUSINESS_FIELDS | {
    "authority_uid", "canary_ledger_head_self_digest", "canary_ledger_self_digest",
    "current_external_monotonic_head", "lock_after_self_digest", "lock_before_revision",
    "lock_before_self_digest", "previous_external_monotonic_head", "publication_status",
    "record_type", "schema_version", "screen_ledger_head_self_digest",
    "screen_ledger_self_digest", "self_digest", "test_only", "transition_core_digest",
}
_E4_DUAL_PREPARE_EVENT_FIELDS = frozenset(
    {
        "canary_ledger_before_aggregate_digest", "core_digest", "event",
        "expected_previous_head", "first_reservation_intent_digest",
        "fixed_root_binding_digest", "issue_event_digest", "lock_before_bytes_digest",
        "permit_digest", "prepare_token_digest", "previous_committed_candidate_digest",
        "previous_digest", "record_digest", "record_type", "reserved_next_head",
        "schema_version", "screen_ledger_before_aggregate_digest",
        "task12_packet_digest", "transition_kind",
    }
)
_E4_DUAL_PREPARED_STATE_FIELDS = frozenset(
    {
        "authority_prepare_record_digest", "canary_ledger_before_aggregate_digest",
        "candidate_digest", "committed_candidate", "core_digest",
        "expected_previous_head", "first_reservation_intent_digest",
        "fixed_root_binding_digest", "issue_event_digest", "lock_before_bytes_digest",
        "permit_digest", "prepare_token_digest", "previous_committed_candidate_digest",
        "record_type", "reserved_next_head", "schema_version",
        "screen_ledger_before_aggregate_digest", "state", "task12_packet_digest",
        "transition_kind",
    }
)
_E4_DUAL_COMMIT_EVENT_FIELDS = frozenset(
    {
        "authority_prepare_record_digest", "canary_ledger_before_aggregate_digest",
        "candidate_digest", "committed_at_utc", "committed_candidate", "core_digest",
        "event", "expected_previous_head", "first_reservation_intent_digest",
        "fixed_root_binding_digest", "issue_event_digest", "permit_digest",
        "prepare_token_digest", "previous_committed_candidate_digest", "previous_digest",
        "record_digest", "record_type", "reserved_next_head", "schema_version",
        "screen_ledger_before_aggregate_digest", "task12_packet_digest", "transition_kind",
    }
)


def _require_digest(value: object, label: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise AuthorityProtocolError(f"{label} is invalid")


def _validate_e4_dual_business(value: object, *, transition_kind: str) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_BUSINESS_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger business fields are not closed")
    business = value.copy()
    if (
        business["transition_kind"] != transition_kind
        or business["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or business["selected_phase"] not in {"canary", "screen"}
        or business["canary_phase_state"] not in {"unopened", "open", "closed"}
        or business["screen_phase_state"] not in {"unopened", "open", "closed"}
        or type(business["canary_finalized"]) is not bool
        or type(business["runtime_commit"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", business["runtime_commit"]) is None
    ):
        raise AuthorityProtocolError("e4 dual-ledger business identity is invalid")
    for field in (
        "canary_conservative_model_call_count", "canary_ledger_revision",
        "canary_model_call_cap", "generation_call_count_before_phase",
        "generation_model_call_cap", "lock_after_revision",
        "screen_conservative_model_call_count", "screen_ledger_revision",
        "screen_model_call_cap", "state_revision",
    ):
        if type(business[field]) is not int or business[field] < 0:
            raise AuthorityProtocolError("e4 dual-ledger business integer is invalid")
    if (
        business["canary_model_call_cap"] != 1
        or business["screen_model_call_cap"] != 40
        or business["generation_model_call_cap"] != 41
        or business["canary_conservative_model_call_count"] > 1
        or business["screen_conservative_model_call_count"] > 40
        or business["canary_conservative_model_call_count"]
        + business["screen_conservative_model_call_count"] > 41
        or business["lock_after_revision"] != business["state_revision"]
    ):
        raise AuthorityProtocolError("e4 dual-ledger business cap or revision drifted")
    ordinal = business["attempt_ordinal"]
    if ordinal is not None and (type(ordinal) is not int or ordinal < 1):
        raise AuthorityProtocolError("e4 dual-ledger attempt ordinal is invalid")
    for field in (
        "canary_ledger_header_digest", "canary_schedule_digest", "runtime_digest",
        "screen_ledger_header_digest", "screen_schedule_digest", "source_digest",
    ):
        _require_digest(business[field], "e4 dual-ledger business digest")
    for field in (
        "evidence_root_digest", "first_reservation_intent_digest", "issue_event_digest",
        "permit_consume_marker_self_digest", "permit_digest", "receipt_digest",
    ):
        _require_digest(business[field], "e4 dual-ledger business optional digest", nullable=True)
    if transition_kind == "initial-release" and (
        ordinal is not None
        or any(business[field] is not None for field in (
            "evidence_root_digest", "first_reservation_intent_digest", "issue_event_digest",
            "permit_consume_marker_self_digest", "permit_digest", "receipt_digest",
        ))
        or business["selected_phase"] != "canary"
        or business["canary_phase_state"] != "open"
        or business["screen_phase_state"] != "unopened"
        or business["canary_conservative_model_call_count"] != 0
        or business["screen_conservative_model_call_count"] != 0
        or business["generation_call_count_before_phase"] != 0
        or business["canary_finalized"] is not False
    ):
        raise AuthorityProtocolError("e4 initial-release business is invalid")
    return business


def _ledger_before_aggregate(core: Mapping[str, object], phase: str) -> str:
    aggregate = {
        "head_before_bytes_digest": core[f"{phase}_head_before_bytes_digest"],
        "header_before_bytes_digest": core[f"{phase}_header_before_bytes_digest"],
        "history_before_bytes_digest": core[f"{phase}_history_before_bytes_digest"],
        "phase": phase,
        "record_type": "stage_d_e4_ledger_before_aggregate_v1",
        "schema_version": 1,
        "snapshot_before_bytes_digest": core[f"{phase}_snapshot_before_bytes_digest"],
    }
    return _digest(_canonical(aggregate))


def _reject_e4_dual_head_values(value: object, *, forbidden_heads: frozenset[str]) -> None:
    if type(value) is dict:
        for item in value.values():
            _reject_e4_dual_head_values(item, forbidden_heads=forbidden_heads)
    elif type(value) is list:
        for item in value:
            _reject_e4_dual_head_values(item, forbidden_heads=forbidden_heads)
    elif type(value) is str:
        representations = _head_representations(forbidden_heads)
        if value in representations or any(head in value for head in forbidden_heads):
            raise AuthorityProtocolError("e4 dual-ledger core smuggles an authority head")


def _validate_e4_dual_core(value: object, *, forbidden_heads: frozenset[str]) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_CORE_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger core fields are not closed")
    core = value.copy()
    if (
        core["record_type"] != "stage_d_e4_dual_ledger_transition_core_v1"
        or core["schema_version"] != 1
        or core["transition_kind"] not in _TRANSITION_KINDS
        or type(core["test_only"]) is not bool
        or core["test_only"] is not False
    ):
        raise AuthorityProtocolError("e4 dual-ledger core identity is invalid")
    _reject_e4_dual_head_values(core, forbidden_heads=forbidden_heads)
    nullable = {
        "active_state_before_bytes_digest",
        "first_reservation_intent_bytes_digest",
        "permit_envelope_bytes_digest",
    }
    for field in _E4_DUAL_CORE_FIELDS:
        if field.endswith("_digest"):
            _require_digest(core[field], "e4 dual-ledger core digest", nullable=field in nullable)
    kind = str(core["transition_kind"])
    if (core["active_state_before_bytes_digest"] is None) != (kind == "initial-release"):
        raise AuthorityProtocolError("e4 dual-ledger active-state before binding drifted")
    first = kind == "reserve_first_e4_attempt"
    if any(core[field] is not None for field in (
        "first_reservation_intent_bytes_digest", "permit_envelope_bytes_digest"
    )) != first:
        raise AuthorityProtocolError("e4 dual-ledger first-reservation bytes drifted")
    _validate_e4_dual_business(core["proposed_after_business"], transition_kind=kind)
    return core


def _validate_self_digest_object(value: object, *, label: str) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or "self_digest" not in value:
        raise AuthorityProtocolError(f"{label} is invalid")
    result = value.copy()
    supplied = result.pop("self_digest")
    _require_digest(supplied, f"{label} self digest")
    if supplied != _digest(_canonical(result)):
        raise AuthorityProtocolError(f"{label} self digest is invalid")
    return value.copy()


def _validate_e4_ledger_header(value: object, *, phase: str) -> dict[str, object]:
    fields = {
        "attempt_record_cap", "authorization_phase", "dormant_only",
        "experiment_generation", "generation_call_count_before_phase",
        "generation_model_call_cap", "per_slot_replacement_cap",
        "phase_model_call_cap", "record_type", "schedule_digest",
        "schedule_slots", "schema_version", "self_digest",
    }
    header = _validate_self_digest_object(value, label=f"final_{phase}_header")
    if (
        set(header) != fields
        or header["record_type"]
        != "stage_d_generation_phase_execution_ledger_header_v1"
        or header["schema_version"] != 1
        or header["experiment_generation"]
        != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or header["authorization_phase"] != phase
        or header["dormant_only"] is not True
        or type(header["schedule_slots"]) is not list
        or not header["schedule_slots"]
        or len(set(header["schedule_slots"])) != len(header["schedule_slots"])
    ):
        raise AuthorityProtocolError(f"final_{phase}_header schema is invalid")
    for field in (
        "attempt_record_cap", "generation_call_count_before_phase",
        "generation_model_call_cap", "per_slot_replacement_cap",
        "phase_model_call_cap",
    ):
        if type(header[field]) is not int or header[field] < 0:
            raise AuthorityProtocolError(f"final_{phase}_header integer is invalid")
    if (
        type(header["schedule_digest"]) is not str
        or _DIGEST.fullmatch(header["schedule_digest"]) is None
        or header["generation_model_call_cap"] != 41
        or header["generation_call_count_before_phase"]
        != (0 if phase == "canary" else 1)
        or header["phase_model_call_cap"] != (1 if phase == "canary" else 40)
        or header["attempt_record_cap"] != (1 if phase == "canary" else 80)
        or header["per_slot_replacement_cap"] != (0 if phase == "canary" else 1)
    ):
        raise AuthorityProtocolError(f"final_{phase}_header binding is invalid")
    return header


def _validate_e4_active_state_v2(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_ACTIVE_STATE_V2_FIELDS:
        raise AuthorityProtocolError("e4 active state v2 fields are not closed")
    state = value.copy()
    if (
        state["record_type"] != "stage_d_authority_execution_state_v2"
        or state["schema_version"] != 2
        or state["publication_status"] != "committed"
        or type(state["test_only"]) is not bool
        or state["test_only"] is not False
        or type(state["authority_uid"]) is not int
        or state["authority_uid"] < 0
        or type(state["lock_before_revision"]) is not int
        or state["lock_before_revision"] < 0
    ):
        raise AuthorityProtocolError("e4 active state v2 identity is invalid")
    _validate_e4_dual_business(
        {field: state[field] for field in _E4_DUAL_BUSINESS_FIELDS},
        transition_kind=str(state["transition_kind"]),
    )
    for field in _E4_ACTIVE_STATE_V2_FIELDS - _E4_DUAL_BUSINESS_FIELDS - {
        "authority_uid", "publication_status", "record_type", "schema_version",
        "test_only", "lock_before_revision",
    }:
        _require_digest(state[field], "e4 active state v2 digest")
    body = state.copy()
    supplied = body.pop("self_digest")
    if supplied != _digest(_canonical(body)):
        raise AuthorityProtocolError("e4 active state v2 self digest is invalid")
    return state


def _validate_e4_dual_candidate(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _E4_DUAL_CANDIDATE_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger candidate fields are not closed")
    candidate = value.copy()
    if (
        candidate["record_type"] != "stage_d_e4_dual_ledger_transition_candidate_v1"
        or candidate["schema_version"] != 1
        or candidate["transition_kind"] not in _TRANSITION_KINDS
        or type(candidate["test_only"]) is not bool
        or candidate["test_only"] is not False
    ):
        raise AuthorityProtocolError("e4 dual-ledger candidate identity is invalid")
    nullable = {
        "active_state_before_bytes_digest", "final_permit_consume_marker_bytes_digest",
        "first_reservation_intent_bytes_digest", "permit_envelope_bytes_digest",
    }
    for field in _E4_DUAL_CANDIDATE_FIELDS:
        if field.endswith("_digest"):
            _require_digest(candidate[field], "e4 dual-ledger candidate digest", nullable=field in nullable)
    body = candidate.copy()
    supplied = body.pop("candidate_digest")
    if supplied != _digest(_canonical(body)):
        raise AuthorityProtocolError("e4 dual-ledger candidate self digest is invalid")
    active_state = _validate_e4_active_state_v2(candidate["final_active_state"])
    for name in (
        "final_lock", "final_canary_head", "final_canary_header", "final_canary_snapshot",
        "final_screen_head", "final_screen_header", "final_screen_snapshot",
    ):
        nested = _validate_self_digest_object(candidate[name], label=name)
        if candidate[f"{name}_bytes_digest"] != _digest(_canonical(nested)):
            raise AuthorityProtocolError(f"{name} bytes digest is invalid")
        self_field = f"{name}_self_digest"
        if self_field in candidate and candidate[self_field] != nested["self_digest"]:
            raise AuthorityProtocolError(f"{name} self binding drifted")
    try:
        from .external_execution_lock import _validate_record as validate_lock
        from .execution_ledger import _validate_head, _validate_state

        lock = validate_lock(candidate["final_lock"])
        canary_header = _validate_e4_ledger_header(
            candidate["final_canary_header"], phase="canary"
        )
        screen_header = _validate_e4_ledger_header(
            candidate["final_screen_header"], phase="screen"
        )
        canary_snapshot = _validate_state(candidate["final_canary_snapshot"])
        screen_snapshot = _validate_state(candidate["final_screen_snapshot"])
        canary_head = _validate_head(candidate["final_canary_head"])
        screen_head = _validate_head(candidate["final_screen_head"])
    except ValueError as error:
        raise AuthorityProtocolError(
            "e4 dual-ledger nested after-image is invalid"
        ) from error
    for phase, header, snapshot, head in (
        ("canary", canary_header, canary_snapshot, canary_head),
        ("screen", screen_header, screen_snapshot, screen_head),
    ):
        if (
            snapshot["authorization_phase"] != phase
            or head["authorization_phase"] != phase
            or snapshot["schedule_digest"] != header["schedule_digest"]
            or snapshot["schedule_slots"] != header["schedule_slots"]
            or head["revision"] != snapshot["revision"]
            or head["ledger_self_digest"] != snapshot["self_digest"]
            or head["history_file_digest"] != _digest(_canonical(snapshot))
            or candidate[f"final_{phase}_history_bytes_digest"]
            != _digest(_canonical(snapshot))
            or active_state[f"{phase}_ledger_revision"] != snapshot["revision"]
            or active_state[f"{phase}_phase_state"] != snapshot["phase_state"]
            or active_state[f"{phase}_conservative_model_call_count"]
            != snapshot["conservative_model_call_count"]
            or active_state[f"{phase}_ledger_header_digest"]
            != header["self_digest"]
        ):
            raise AuthorityProtocolError(
                f"e4 dual-ledger {phase} after-image forked"
            )
    if (
        lock["revision"] != active_state["lock_after_revision"]
        or lock["source_digest"] != active_state["source_digest"]
        or lock["runtime_digest"] != active_state["runtime_digest"]
        or lock["external_monotonic_head_digest"]
        != active_state["current_external_monotonic_head"]
    ):
        raise AuthorityProtocolError("e4 dual-ledger lock after-image forked")
    if (
        candidate["final_canary_history_bytes_digest"]
        != candidate["final_canary_snapshot_bytes_digest"]
        or candidate["final_screen_history_bytes_digest"]
        != candidate["final_screen_snapshot_bytes_digest"]
        or candidate["final_active_state_bytes_digest"] != _digest(_canonical(active_state))
        or candidate["final_active_state_self_digest"] != active_state["self_digest"]
    ):
        raise AuthorityProtocolError("e4 dual-ledger final artifact binding drifted")
    return candidate


def _validate_e4_dual_unique_successor(
    candidate: Mapping[str, object],
    *,
    previous_candidate: Mapping[str, object] | None,
) -> None:
    """Reject digest-consistent after-images that are not the one legal delta."""

    from . import execution_ledger
    from .external_execution_lock import (
        E3_GENERATION,
        external_execution_lock_self_digest,
    )

    kind = str(candidate["transition_kind"])
    active = candidate["final_active_state"]
    snapshots = {
        phase: candidate[f"final_{phase}_snapshot"]
        for phase in ("canary", "screen")
    }
    headers = {
        phase: candidate[f"final_{phase}_header"]
        for phase in ("canary", "screen")
    }
    heads = {
        phase: candidate[f"final_{phase}_head"]
        for phase in ("canary", "screen")
    }
    try:
        for phase in ("canary", "screen"):
            image = execution_ledger._ledger_image(
                headers[phase], snapshots[phase]
            )
            expected_head = json.loads(
                image[f"{phase}_head_raw_bytes"].decode("utf-8")
            )
            if (
                heads[phase] != expected_head
                or candidate[f"final_{phase}_header_bytes_digest"]
                != _digest(image[f"{phase}_header_raw_bytes"])
                or candidate[f"final_{phase}_snapshot_bytes_digest"]
                != _digest(image[f"{phase}_raw_bytes"])
                or candidate[f"final_{phase}_history_bytes_digest"]
                != _digest(image[f"{phase}_history_raw_bytes"])
                or candidate[f"final_{phase}_head_bytes_digest"]
                != _digest(image[f"{phase}_head_raw_bytes"])
            ):
                raise AuthorityProtocolError(
                    "e4 dual-ledger artifact after-image is not unique"
                )
    except (UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise AuthorityProtocolError(
            "e4 dual-ledger artifact after-image is invalid"
        ) from error
    if previous_candidate is None:
        if kind != "initial-release":
            raise AuthorityProtocolError(
                "e4 dual-ledger successor lacks a committed predecessor"
            )
        dormant: dict[str, dict[str, object]] = {}
        for phase in ("canary", "screen"):
            header = headers[phase]
            try:
                dormant[phase] = execution_ledger._dormant_e4_state_from_header(
                    {
                        "authorization_phase": phase,
                        "experiment_generation": header["experiment_generation"],
                        "schedule_digest": header["schedule_digest"],
                        "schedule_slots": header["schedule_slots"],
                    },
                    authorization_phase=phase,
                )
            except ValueError as error:
                raise AuthorityProtocolError(
                    "e4 initial-release dormant after-image is invalid"
                ) from error
        expected_canary = dict(dormant["canary"])
        expected_canary.update(
            dormant_only=False,
            external_monotonic_head_digest=candidate["reserved_next_head"],
            phase_state="open",
            previous_revision_digest=dormant["canary"]["self_digest"],
            revision=2,
            self_digest="",
        )
        expected_canary["self_digest"] = execution_ledger._self_digest(
            expected_canary
        )
        expected_canary = execution_ledger._validate_state(expected_canary)
        if snapshots["canary"] != expected_canary or snapshots["screen"] != dormant[
            "screen"
        ]:
            raise AuthorityProtocolError(
                "e4 initial-release nested after-image is not unique"
            )
        lock = candidate["final_lock"]
        if (
            active["lock_before_revision"] != 1
            or active["lock_after_revision"] != 2
            or active["state_revision"] != 2
            or lock.get("dormant_only") is not False
            or lock.get("external_monotonic_head_digest")
            != candidate["reserved_next_head"]
            or lock.get("locked_generations") != [E3_GENERATION]
            or lock.get("permanently_locked_generations") != [E3_GENERATION]
            or lock.get("revision") != active["lock_after_revision"]
            or lock.get("source_digest") != active["source_digest"]
            or lock.get("runtime_digest") != active["runtime_digest"]
            or active["previous_external_monotonic_head"]
            != candidate["expected_previous_head"]
            or active["current_external_monotonic_head"]
            != candidate["reserved_next_head"]
            or active["transition_core_digest"] != candidate["core_digest"]
            or active["lock_before_revision"] + 1
            != active["lock_after_revision"]
        ):
            raise AuthorityProtocolError(
                "e4 initial-release lock after-image is not unique"
            )
        return

    previous = _validate_e4_dual_candidate(previous_candidate)
    previous_active = previous["final_active_state"]
    previous_lock = previous["final_lock"]
    lock = candidate["final_lock"]
    expected_lock = dict(previous_lock)
    expected_lock.update(
        external_monotonic_head_digest=candidate["reserved_next_head"],
        revision=int(previous_lock["revision"]) + 1,
        self_digest="",
    )
    expected_lock["self_digest"] = external_execution_lock_self_digest(
        expected_lock
    )
    if lock != expected_lock:
        raise AuthorityProtocolError("e4 dual-ledger lock successor forked")

    expected_active = dict(previous_active)
    expected_active.update(
        {
            field: active[field]
            for field in _E4_DUAL_BUSINESS_FIELDS
        }
    )
    expected_active.update(
        authority_uid=previous_active["authority_uid"],
        canary_ledger_head_self_digest=heads["canary"]["self_digest"],
        canary_ledger_self_digest=snapshots["canary"]["self_digest"],
        current_external_monotonic_head=candidate["reserved_next_head"],
        lock_after_self_digest=lock["self_digest"],
        lock_before_revision=previous_lock["revision"],
        lock_before_self_digest=previous_lock["self_digest"],
        previous_external_monotonic_head=previous_active[
            "current_external_monotonic_head"
        ],
        publication_status="committed",
        screen_ledger_head_self_digest=heads["screen"]["self_digest"],
        screen_ledger_self_digest=snapshots["screen"]["self_digest"],
        transition_core_digest=candidate["core_digest"],
        self_digest="",
    )
    expected_active["self_digest"] = _digest(_canonical({
        field: value
        for field, value in expected_active.items()
        if field != "self_digest"
    }))
    if active != expected_active:
        raise AuthorityProtocolError("e4 dual-ledger active successor forked")

    selected = (
        "screen"
        if kind in {"handoff_canary_to_screen", "open_execution_phase"}
        else str(previous_active["selected_phase"])
    )
    other = "screen" if selected == "canary" else "canary"
    for phase in ("canary", "screen"):
        if headers[phase] != previous[f"final_{phase}_header"]:
            raise AuthorityProtocolError("e4 dual-ledger header successor forked")
    if (
        snapshots[other] != previous[f"final_{other}_snapshot"]
        or heads[other] != previous[f"final_{other}_head"]
    ):
        raise AuthorityProtocolError(
            "e4 dual-ledger non-selected successor forked"
        )
    before_selected = previous[f"final_{selected}_snapshot"]
    after_selected = snapshots[selected]
    common_changes = {
        "external_monotonic_head_digest",
        "previous_revision_digest",
        "revision",
        "self_digest",
    }
    transition_changes = {
        "reserve_first_e4_attempt": {
            "attempt_record_count",
            "attempts",
            "next_attempt_ordinal",
            "permit_digest",
        },
        "reserve_attempt": {"attempt_record_count", "attempts", "next_attempt_ordinal"},
        "mark_invocation_started": {
            "attempts",
            "conservative_model_call_count",
            "generation_conservative_model_call_count",
        },
        "commit_attempt": {"attempts"},
        "recover_orphan_attempt": {
            "attempts",
            "conservative_model_call_count",
            "generation_conservative_model_call_count",
            "recovery_epochs",
        },
        "close_execution_phase": {"phase_state"},
        "handoff_canary_to_screen": {"dormant_only"},
        "open_execution_phase": {"phase_state"},
    }
    allowed = common_changes | transition_changes.get(kind, set())
    if kind not in transition_changes or any(
        after_selected[field] != before_selected[field]
        for field in set(before_selected) - allowed
    ):
        raise AuthorityProtocolError("e4 dual-ledger selected successor forked")
    if (
        after_selected["revision"] != before_selected["revision"] + 1
        or after_selected["previous_revision_digest"]
        != before_selected["self_digest"]
        or after_selected["external_monotonic_head_digest"]
        != candidate["reserved_next_head"]
    ):
        raise AuthorityProtocolError(
            "e4 dual-ledger selected successor revision forked"
        )

    before_attempts = before_selected["attempts"]
    after_attempts = after_selected["attempts"]
    before_epochs = before_selected["recovery_epochs"]
    after_epochs = after_selected["recovery_epochs"]

    def exact_reserved(
        record: Mapping[str, object], *, ordinal: int, permit: object,
        evidence: object, first: bool,
    ) -> bool:
        return (
            record["attempt_ordinal"] == ordinal
            and record["permit_digest"] == permit
            and record["evidence_root_digest"] == evidence
            and (not first or record["replacement_of"] is None)
            and record["state"] == "reserved"
            and record["invocation_started"] is None
            and all(record[field] is None for field in (
                "popen_attempted", "outcome", "failure_stage", "proof_digest",
                "receipt_digest", "diagnostic_digest", "recovery_epoch",
            ))
        )

    if kind == "reserve_first_e4_attempt":
        if (
            before_attempts != []
            or len(after_attempts) != 1
            or before_epochs != after_epochs
            or before_selected["permit_digest"] is not None
            or after_selected["permit_digest"] != active["permit_digest"]
            or active["receipt_digest"] is not None
            or not exact_reserved(
                after_attempts[0],
                ordinal=1,
                permit=active["permit_digest"],
                evidence=active["evidence_root_digest"],
                first=True,
            )
        ):
            raise AuthorityProtocolError(
                "e4 first-reservation nested successor forked"
            )
    elif kind == "reserve_attempt":
        ordinal = active["attempt_ordinal"]
        if (
            type(ordinal) is not int
            or len(after_attempts) != len(before_attempts) + 1
            or after_attempts[:-1] != before_attempts
            or before_epochs != after_epochs
            or before_selected["permit_digest"]
            != after_selected["permit_digest"]
            or active["permit_digest"] != before_selected["permit_digest"]
            or active["receipt_digest"] is not None
            or not exact_reserved(
                after_attempts[-1],
                ordinal=ordinal,
                permit=active["permit_digest"],
                evidence=active["evidence_root_digest"],
                first=False,
            )
        ):
            raise AuthorityProtocolError("e4 reservation nested successor forked")
    elif kind == "mark_invocation_started":
        ordinal = active["attempt_ordinal"]
        if type(ordinal) is not int or not 1 <= ordinal <= len(before_attempts):
            raise AuthorityProtocolError("e4 invocation nested successor forked")
        expected_attempts = json.loads(json.dumps(before_attempts))
        target = expected_attempts[ordinal - 1]
        if target["state"] != "reserved" or target["invocation_started"] is not None:
            raise AuthorityProtocolError("e4 invocation nested successor forked")
        target["invocation_started"] = True
        if after_attempts != expected_attempts or before_epochs != after_epochs:
            raise AuthorityProtocolError("e4 invocation nested successor forked")
    elif kind == "commit_attempt":
        ordinal = active["attempt_ordinal"]
        if type(ordinal) is not int or not 1 <= ordinal <= len(before_attempts):
            raise AuthorityProtocolError("e4 commit nested successor forked")
        if len(after_attempts) != len(before_attempts) or before_epochs != after_epochs:
            raise AuthorityProtocolError("e4 commit nested successor forked")
        for index, (before_attempt, after_attempt) in enumerate(
            zip(before_attempts, after_attempts), 1
        ):
            if index != ordinal and before_attempt != after_attempt:
                raise AuthorityProtocolError("e4 commit nested successor forked")
        before_attempt = before_attempts[ordinal - 1]
        after_attempt = after_attempts[ordinal - 1]
        immutable_attempt = {
            "attempt_ordinal", "slot_id", "permit_digest", "evidence_root_digest",
            "replacement_of", "worker_session_digest", "worker_boot_digest",
            "worker_pid", "worker_start_ticks", "recovery_epoch",
        }
        if (
            before_attempt["state"] != "reserved"
            or after_attempt["state"] != "committed"
            or any(
                before_attempt[field] != after_attempt[field]
                for field in immutable_attempt
            )
            or (
                before_attempt["invocation_started"] is True
                and after_attempt["invocation_started"] is not True
            )
            or (
                before_attempt["invocation_started"] is None
                and after_attempt["invocation_started"] is not False
            )
            or active["permit_digest"] != after_attempt["permit_digest"]
            or active["evidence_root_digest"]
            != after_attempt["evidence_root_digest"]
            or active["receipt_digest"] != after_attempt["receipt_digest"]
        ):
            raise AuthorityProtocolError("e4 commit nested successor forked")
    elif kind == "recover_orphan_attempt":
        changed = [
            index
            for index, (before_attempt, after_attempt) in enumerate(
                zip(before_attempts, after_attempts), 1
            )
            if before_attempt != after_attempt
        ]
        if (
            len(after_attempts) != len(before_attempts)
            or len(changed) != 1
            or len(after_epochs) != len(before_epochs) + 1
            or after_epochs[:-1] != before_epochs
        ):
            raise AuthorityProtocolError("e4 recovery nested successor forked")
        ordinal = changed[0]
        before_attempt = before_attempts[ordinal - 1]
        after_attempt = after_attempts[ordinal - 1]
        epoch = after_epochs[-1]
        try:
            expected_epoch = execution_ledger._recovery_epoch_from_prior(
                before_selected, attempt_ordinal=ordinal
            )
        except ValueError as error:
            raise AuthorityProtocolError(
                "e4 recovery nested successor forked"
            ) from error
        immutable_attempt = {
            "attempt_ordinal", "slot_id", "permit_digest", "evidence_root_digest",
            "replacement_of", "worker_session_digest", "worker_boot_digest",
            "worker_pid", "worker_start_ticks",
        }
        expected_diagnostic = _digest(f"orphan:{ordinal}".encode("ascii"))
        expected_count_delta = 1 if before_attempt["invocation_started"] is None else 0
        if (
            before_attempt["state"] != "reserved"
            or epoch != expected_epoch
            or after_attempt["state"] != "committed"
            or any(
                before_attempt[field] != after_attempt[field]
                for field in immutable_attempt
            )
            or after_attempt["invocation_started"] is not True
            or after_attempt["popen_attempted"] is not True
            or after_attempt["outcome"] != "crash_orphan_failure"
            or after_attempt["failure_stage"] != "crash-orphan"
            or after_attempt["proof_digest"] is not None
            or after_attempt["receipt_digest"] is not None
            or after_attempt["diagnostic_digest"] != expected_diagnostic
            or after_attempt["recovery_epoch"]
            != epoch["recovery_epoch_digest"]
            or after_selected["conservative_model_call_count"]
            != before_selected["conservative_model_call_count"]
            + expected_count_delta
            or after_selected["generation_conservative_model_call_count"]
            != before_selected["generation_conservative_model_call_count"]
            + expected_count_delta
        ):
            raise AuthorityProtocolError("e4 recovery nested successor forked")
    elif kind == "close_execution_phase":
        if (
            before_attempts != after_attempts
            or before_epochs != after_epochs
            or before_selected["phase_state"] != "open"
            or after_selected["phase_state"] != "closed"
            or any(item["state"] != "committed" for item in after_attempts)
        ):
            raise AuthorityProtocolError("e4 close nested successor forked")
    elif kind == "handoff_canary_to_screen":
        if (
            before_attempts != after_attempts
            or before_epochs != after_epochs
            or before_selected["dormant_only"] is not True
            or after_selected["dormant_only"] is not False
            or before_selected["phase_state"] != "unopened"
            or after_selected["phase_state"] != "unopened"
        ):
            raise AuthorityProtocolError("e4 handoff nested successor forked")
    elif kind == "open_execution_phase" and (
        before_attempts != after_attempts
        or before_epochs != after_epochs
        or before_selected["phase_state"] != "unopened"
        or after_selected["phase_state"] != "open"
    ):
        raise AuthorityProtocolError("e4 open-phase nested successor forked")


def _e4_dual_core_from_candidate(
    candidate: Mapping[str, object]
) -> dict[str, object]:
    active = candidate["final_active_state"]
    business = {field: active[field] for field in _E4_DUAL_BUSINESS_FIELDS}
    if candidate["transition_kind"] == "reserve_first_e4_attempt":
        business["permit_consume_marker_self_digest"] = None
    core = {
        "active_state_before_bytes_digest": candidate["active_state_before_bytes_digest"],
        "canary_head_before_bytes_digest": candidate["canary_head_before_bytes_digest"],
        "canary_header_before_bytes_digest": candidate["canary_header_before_bytes_digest"],
        "canary_history_before_bytes_digest": candidate["canary_history_before_bytes_digest"],
        "canary_snapshot_before_bytes_digest": candidate["canary_snapshot_before_bytes_digest"],
        "first_reservation_intent_bytes_digest": candidate["first_reservation_intent_bytes_digest"],
        "fixed_root_binding_digest": candidate["fixed_root_binding_digest"],
        "lock_before_bytes_digest": candidate["lock_before_bytes_digest"],
        "permit_envelope_bytes_digest": candidate["permit_envelope_bytes_digest"],
        "proposed_after_business": business,
        "record_type": "stage_d_e4_dual_ledger_transition_core_v1",
        "schema_version": 1,
        "screen_head_before_bytes_digest": candidate["screen_head_before_bytes_digest"],
        "screen_header_before_bytes_digest": candidate["screen_header_before_bytes_digest"],
        "screen_history_before_bytes_digest": candidate["screen_history_before_bytes_digest"],
        "screen_snapshot_before_bytes_digest": candidate["screen_snapshot_before_bytes_digest"],
        "task12_packet_digest": candidate["task12_packet_digest"],
        "test_only": candidate["test_only"],
        "transition_kind": candidate["transition_kind"],
    }
    if set(core) != _E4_DUAL_CORE_FIELDS:
        raise AuthorityProtocolError("e4 dual-ledger reconstructed core is invalid")
    return core


def _validate_e4_dual_business_delta(
    previous: Mapping[str, object], proposed: Mapping[str, object]
) -> None:
    kind = str(proposed["transition_kind"])
    common_changes = {"lock_after_revision", "state_revision", "transition_kind"}
    transition_changes = {
        "reserve_first_e4_attempt": {
            "attempt_ordinal", "evidence_root_digest", "first_reservation_intent_digest",
            "issue_event_digest", "permit_consume_marker_self_digest", "permit_digest",
        },
        "reserve_attempt": {"attempt_ordinal", "evidence_root_digest", "receipt_digest"},
        "mark_invocation_started": {
            "canary_conservative_model_call_count",
            "screen_conservative_model_call_count",
        },
        "commit_attempt": {"receipt_digest"},
        "recover_orphan_attempt": set(),
        "close_execution_phase": {
            "attempt_ordinal", "canary_finalized", "canary_phase_state",
            "evidence_root_digest", "receipt_digest", "screen_phase_state",
        },
        "handoff_canary_to_screen": {
            "attempt_ordinal", "evidence_root_digest", "first_reservation_intent_digest",
            "generation_call_count_before_phase", "issue_event_digest",
            "permit_consume_marker_self_digest", "permit_digest", "receipt_digest",
            "selected_phase",
        },
        "open_execution_phase": {"screen_phase_state"},
    }
    if kind not in transition_changes:
        raise AuthorityProtocolError("e4 dual-ledger continuity transition is invalid")
    selected_revision = (
        "screen_ledger_revision"
        if kind in {"handoff_canary_to_screen", "open_execution_phase"}
        else f"{previous['selected_phase']}_ledger_revision"
    )
    allowed = common_changes | transition_changes[kind] | {selected_revision}
    for field in _E4_DUAL_BUSINESS_FIELDS - allowed:
        if proposed[field] != previous[field]:
            raise AuthorityProtocolError("e4 dual-ledger business delta forked")
    if (
        proposed["state_revision"] != previous["state_revision"] + 1
        or proposed["lock_after_revision"] != previous["lock_after_revision"] + 1
        or proposed[selected_revision] != previous[selected_revision] + 1
    ):
        raise AuthorityProtocolError("e4 dual-ledger revision delta is invalid")
    if kind == "reserve_first_e4_attempt":
        bindings = (
            "first_reservation_intent_digest", "issue_event_digest", "permit_digest",
        )
        if (
            previous["selected_phase"] not in {"canary", "screen"}
            or previous[f"{previous['selected_phase']}_phase_state"] != "open"
            or any(previous[field] is not None for field in bindings)
            or any(proposed[field] is None for field in bindings)
            or proposed["permit_consume_marker_self_digest"] is not None
            or proposed["attempt_ordinal"] != 1
            or proposed["evidence_root_digest"] is None
            or proposed["receipt_digest"] is not None
        ):
            raise AuthorityProtocolError("e4 dual-ledger first-reservation delta is invalid")
    elif kind == "mark_invocation_started":
        phase = str(previous["selected_phase"])
        other = "screen" if phase == "canary" else "canary"
        if (
            proposed[f"{phase}_conservative_model_call_count"]
            != previous[f"{phase}_conservative_model_call_count"] + 1
            or proposed[f"{other}_conservative_model_call_count"]
            != previous[f"{other}_conservative_model_call_count"]
        ):
            raise AuthorityProtocolError("e4 dual-ledger invocation count delta is invalid")
    elif kind == "close_execution_phase":
        phase = str(previous["selected_phase"])
        expected_count = 1 if phase == "canary" else 40
        if (
            previous[f"{phase}_phase_state"] != "open"
            or proposed[f"{phase}_phase_state"] != "closed"
            or proposed[f"{phase}_conservative_model_call_count"] != expected_count
            or proposed["attempt_ordinal"] is not None
            or proposed["evidence_root_digest"] is not None
            or proposed["receipt_digest"] is not None
            or (phase == "canary" and proposed["canary_finalized"] is not True)
        ):
            raise AuthorityProtocolError("e4 dual-ledger close delta is invalid")
    elif kind == "handoff_canary_to_screen":
        if (
            previous["selected_phase"] != "canary"
            or previous["canary_phase_state"] != "closed"
            or previous["canary_finalized"] is not True
            or proposed["selected_phase"] != "screen"
            or proposed["generation_call_count_before_phase"] != 1
            or any(proposed[field] is not None for field in (
                "attempt_ordinal", "evidence_root_digest", "first_reservation_intent_digest",
                "issue_event_digest", "permit_consume_marker_self_digest", "permit_digest",
                "receipt_digest",
            ))
        ):
            raise AuthorityProtocolError("e4 dual-ledger handoff delta is invalid")
    elif kind == "open_execution_phase" and (
        previous["selected_phase"] != "screen"
        or previous["screen_phase_state"] != "unopened"
        or proposed["screen_phase_state"] != "open"
    ):
        raise AuthorityProtocolError("e4 dual-ledger open-phase delta is invalid")


def _exact_json_tree(value: object) -> None:
    if value is None or type(value) in {str, int, bool}:
        return
    if type(value) is list:
        for item in value:
            _exact_json_tree(item)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for item in value.values():
            _exact_json_tree(item)
        return
    raise AuthorityProtocolError("authority transition contains a non-canonical value")


def _head_representations(heads: frozenset[str]) -> frozenset[str]:
    representations: set[str] = set(heads)
    for head in heads:
        raw = head.encode("ascii")
        representations.add(base64.b64encode(raw).decode("ascii"))
        representations.add(base64.b64encode(raw).decode("ascii").rstrip("="))
        representations.add(base64.urlsafe_b64encode(raw).decode("ascii"))
        representations.add(base64.urlsafe_b64encode(raw).decode("ascii").rstrip("="))
        representations.add(raw.hex())
    return frozenset(representations)


def _walk_transition_core(value: object, *, forbidden_heads: frozenset[str]) -> None:
    """Reject recursive raw-before/head/token/final material in a prepare core."""

    if type(value) is dict:
        for key, item in value.items():
            lowered = key.lower().replace("-", "_")
            if not lowered.endswith("_before_bytes_digest") and key not in {
                "ledger_header_digest",
            } and (
                "head" in lowered
                or "token" in lowered
                or "final" in lowered
                or "raw_before" in lowered
                or "before_bytes" in lowered
                or lowered in {"before", "before_state", "before_object", "before_tree"}
            ):
                raise AuthorityProtocolError("authority transition core smuggles forbidden state")
            _walk_transition_core(item, forbidden_heads=forbidden_heads)
        return
    if type(value) is list:
        for item in value:
            _walk_transition_core(item, forbidden_heads=forbidden_heads)
        return
    if type(value) is str:
        representations = _head_representations(forbidden_heads)
        if value in representations or any(head in value for head in forbidden_heads):
            raise AuthorityProtocolError("authority transition core smuggles an authority head")


def _validate_transition_core(value: object, *, forbidden_heads: frozenset[str]) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _TRANSITION_CORE_FIELDS:
        raise AuthorityProtocolError("authority transition core fields are not closed")
    core = value.copy()
    _walk_transition_core(core, forbidden_heads=forbidden_heads)
    if (
        core["record_type"] != "stage_d_authority_transition_core_v1"
        or core["schema_version"] != 1
        or core["transition_kind"] not in _TRANSITION_KINDS
        or type(core["runtime_commit"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", core["runtime_commit"]) is None
        or type(core["lock_after_revision"]) is not int
        or core["lock_after_revision"] < 2
        or type(core["ledger_after_revision"]) is not int
        or core["ledger_after_revision"] < 2
    ):
        raise AuthorityProtocolError("authority transition core is invalid")
    for field in (
        "lock_before_bytes_digest",
        "ledger_before_bytes_digest",
        "source_digest",
        "runtime_digest",
        "schedule_digest",
        "ledger_header_digest",
    ):
        if type(core[field]) is not str or _DIGEST.fullmatch(core[field]) is None:
            raise AuthorityProtocolError("authority transition core digest is invalid")
    kind = str(core["transition_kind"])
    ordinal = core["attempt_ordinal"]
    optional = (core["permit_digest"], core["evidence_root_digest"], core["receipt_digest"])
    if kind in {"initial-release", "open_execution_phase", "close_execution_phase"}:
        if ordinal is not None or any(item is not None for item in optional):
            raise AuthorityProtocolError("authority transition nullable fields drifted")
    else:
        if type(ordinal) is not int or ordinal < 1:
            raise AuthorityProtocolError("authority transition attempt ordinal is invalid")
        required = optional[:2]
        if any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in required):
            raise AuthorityProtocolError("authority transition binding digest is invalid")
        if kind == "commit_attempt" and optional[2] is not None and (
            type(optional[2]) is not str or _DIGEST.fullmatch(optional[2]) is None
        ):
            raise AuthorityProtocolError("authority transition receipt digest is invalid")
        if kind != "commit_attempt" and optional[2] is not None:
            raise AuthorityProtocolError("authority transition receipt is premature")
    _validate_proposed_after_business(core)
    return core


def _validate_proposed_after_business(core: Mapping[str, object]) -> None:
    from . import execution_ledger

    business = core.get("proposed_after_business")
    if type(business) is not dict:
        raise AuthorityProtocolError("authority transition proposed business is invalid")
    state = dict(business)
    state.update(
        dormant_only=False,
        external_monotonic_head_digest="sha256:" + "0" * 64,
        revision=core["ledger_after_revision"],
        previous_revision_digest="sha256:" + "9" * 64,
        self_digest="",
    )
    try:
        state["self_digest"] = execution_ledger._self_digest(state)
        validated = execution_ledger._validate_state(state)
    except ValueError as error:
        raise AuthorityProtocolError("authority transition proposed business is invalid") from error
    if validated["schedule_digest"] != core["schedule_digest"]:
        raise AuthorityProtocolError("authority transition proposed business schedule drifted")
    kind = str(core["transition_kind"])
    attempts = validated["attempts"]
    ordinal = core["attempt_ordinal"]
    if kind in {"initial-release", "open_execution_phase"}:
        if validated["phase_state"] != "open" or attempts or validated["attempt_record_count"] != 0:
            raise AuthorityProtocolError("authority initial release business is invalid")
        return
    if kind == "close_execution_phase":
        if validated["phase_state"] != "closed" or any(item["state"] != "committed" for item in attempts):
            raise AuthorityProtocolError("authority close transition business is invalid")
        return
    if type(ordinal) is not int or not 1 <= ordinal <= len(attempts):
        raise AuthorityProtocolError("authority attempt transition business is invalid")
    attempt = attempts[ordinal - 1]
    if (
        attempt["permit_digest"] != core["permit_digest"]
        or attempt["evidence_root_digest"] != core["evidence_root_digest"]
        or attempt["receipt_digest"] != core["receipt_digest"]
    ):
        raise AuthorityProtocolError("authority attempt transition binding drifted")
    if kind == "reserve_attempt" and (
        ordinal != len(attempts)
        or attempt["state"] != "reserved"
        or attempt["invocation_started"] is not None
    ):
        raise AuthorityProtocolError("authority reserve transition business is invalid")
    if kind == "mark_invocation_started" and (
        attempt["state"] != "reserved" or attempt["invocation_started"] is not True
    ):
        raise AuthorityProtocolError("authority invocation-start transition business is invalid")
    if kind in {"commit_attempt", "recover_orphan_attempt"} and attempt["state"] != "committed":
        raise AuthorityProtocolError("authority commit transition business is invalid")


def _validate_final_candidate(value: object) -> dict[str, object]:
    _exact_json_tree(value)
    if type(value) is not dict or set(value) != _FINAL_CANDIDATE_FIELDS:
        raise AuthorityProtocolError("authority final candidate fields are not closed")
    candidate = value.copy()
    if (
        candidate["record_type"] != "stage_d_authority_transition_candidate_v1"
        or candidate["schema_version"] != 1
        or candidate["transition_kind"] not in _TRANSITION_KINDS
        or type(candidate["test_only"]) is not bool
    ):
        raise AuthorityProtocolError("authority final candidate is invalid")
    for field in _FINAL_CANDIDATE_FIELDS - {
        "record_type", "schema_version", "transition_kind", "test_only"
    }:
        if type(candidate[field]) is not str or _DIGEST.fullmatch(candidate[field]) is None:
            raise AuthorityProtocolError("authority final candidate digest is invalid")
    body = candidate.copy()
    supplied = body.pop("candidate_digest")
    if supplied != _digest(_canonical(body)):
        raise AuthorityProtocolError("authority final candidate self digest is invalid")
    return candidate


def _utc_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _attestation_body(payload: bytes, *, key_id: str, authority_id: str, algorithm: str) -> dict[str, object]:
    if not isinstance(payload, bytes) or not payload or len(payload) > 64 * 1024:
        raise AuthorityProtocolError("attestation payload is invalid")
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AuthorityProtocolError("attestation payload is not canonical JSON") from error
    if not isinstance(value, Mapping) or set(value) != _ATTESTATION_BODY_FIELDS:
        raise AuthorityProtocolError("attestation payload fields are not closed")
    body = dict(value)
    if body["record_type"] != _ATTESTATION_RECORD_TYPE or body["schema_version"] != 1:
        raise AuthorityProtocolError("attestation payload identity is invalid")
    if body["authority_id"] != authority_id or body["algorithm"] != algorithm:
        raise AuthorityProtocolError("attestation payload authority identity drifted")
    if body["key_id"] != key_id:
        raise AuthorityProtocolError("attestation payload key identity drifted")
    for field in ("contract_digest", "evidence_body_digest", "source_digest"):
        if not isinstance(body[field], str) or _DIGEST.fullmatch(body[field]) is None:
            raise AuthorityProtocolError(f"attestation payload {field} is invalid")
    if not isinstance(body["runtime_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", body["runtime_commit"]):
        raise AuthorityProtocolError("attestation payload runtime commit is invalid")
    return body


class CompletionAuthorityLedger:
    """Crash-recoverable append-only reservation/commit ledger."""

    authority_id = "ghb-completion-authority-v1"
    algorithm = "external-hmac-sha256-v1"
    append_only = True

    def __init__(
        self,
        path: Path,
        *,
        secret: bytes,
        approved_task12_packet_digest: str | None = None,
    ) -> None:
        path = Path(path)
        if not path.is_absolute() or path.is_symlink():
            raise AuthorityProtocolError("ledger path must be an absolute non-symlink path")
        if not isinstance(secret, bytes) or len(secret) < 16:
            raise AuthorityProtocolError("authority secret is too short")
        if approved_task12_packet_digest is not None:
            _require_digest(
                approved_task12_packet_digest,
                "approved Task12 packet digest",
            )
        self.path = path
        self.approved_task12_packet_digest = approved_task12_packet_digest
        self._durable_task12_packet_digest: str | None = None
        self._mutex_path = path.with_name(path.name + ".lock")
        self._secret = secret
        self._lock = threading.RLock()
        self._ledger_identity: tuple[int, int] | None = None
        self._mutex_identity: tuple[int, int] | None = None
        self._last_digest: str | None = None
        self._reservations: dict[str, dict[str, object]] = {}
        self._execution_head = _digest(b"ghb-authority-execution-head-empty-v1")
        self._execution_prepares: dict[str, dict[str, object]] = {}
        self._execution_tokens: dict[str, dict[str, object]] = {}
        self._phase_permit_issues: dict[tuple[str, str, str], dict[str, object]] = {}
        self._first_reservation_commits: dict[str, dict[str, object]] = {}
        self._attestation_challenges: dict[str, dict[str, str]] = {}
        self._ensure_parent()
        with self._serialized():
            pass

    @property
    def key_id(self) -> str:
        return _digest(self._secret)

    @property
    def head_digest(self) -> str:
        """Return the current append-only ledger head (or a stable empty head)."""

        with self._serialized():
            return self._head_digest_unlocked()

    def _head_digest_unlocked(self) -> str:
        return self._last_digest or _digest(b"ghb-authority-ledger-empty-v1")

    def _ensure_parent(self) -> None:
        parent = self.path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if parent.is_symlink() or not parent.is_dir():
            raise AuthorityProtocolError("ledger parent is unsafe")
        parent.chmod(0o700)
        info = parent.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise AuthorityProtocolError("ledger parent must be private and service-owned")

    def _reset_persistent_state(self) -> None:
        self._last_digest = None
        self._reservations = {}
        self._execution_head = _digest(b"ghb-authority-execution-head-empty-v1")
        self._execution_prepares = {}
        self._execution_tokens = {}
        self._phase_permit_issues = {}
        self._first_reservation_commits = {}
        self._durable_task12_packet_digest = None

    def _bind_e4_task12_packet_digest(self, value: object) -> str:
        _require_digest(value, "e4 durable Task12 packet digest")
        configured = self.approved_task12_packet_digest
        if configured is None or configured != value:
            raise AuthorityProtocolError(
                "e4 durable Task12 packet digest drifted"
            )
        if self._durable_task12_packet_digest is None:
            self._durable_task12_packet_digest = str(value)
        elif self._durable_task12_packet_digest != value:
            raise AuthorityProtocolError(
                "e4 durable Task12 packet history forked"
            )
        return str(value)

    @staticmethod
    def _validate_private_regular_fd(fd: int, path: Path, label: str) -> tuple[int, int]:
        try:
            held = os.fstat(fd)
            named = path.stat(follow_symlinks=False)
        except OSError as error:
            raise AuthorityProtocolError(f"{label} identity is unsafe") from error
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise AuthorityProtocolError(f"{label} identity is unsafe")
        return held.st_dev, held.st_ino

    def _load_from_fd(self, fd: int) -> None:
        self._reset_persistent_state()
        previous: str | None = None
        with os.fdopen(os.dup(fd), "rb") as stream:
            for raw in stream:
                try:
                    event = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise AuthorityProtocolError("ledger contains invalid JSON") from error
                if not isinstance(event, Mapping):
                    raise AuthorityProtocolError("ledger event is not an object")
                supplied = event.get("record_digest")
                body = dict(event)
                body.pop("record_digest", None)
                if supplied != _digest(_canonical(body)):
                    raise AuthorityProtocolError("ledger event digest is invalid")
                if event.get("previous_digest") != previous:
                    raise AuthorityProtocolError("ledger chain is broken")
                self._apply_event(event)
                previous = str(supplied)
        self._last_digest = previous

    def _synchronize_from_disk(self) -> None:
        flags = os.O_RDONLY | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            if self._ledger_identity is not None:
                raise AuthorityProtocolError("ledger file identity changed")
            self._reset_persistent_state()
            return
        except OSError as error:
            raise AuthorityProtocolError("ledger file is unsafe") from error
        try:
            identity = self._validate_private_regular_fd(fd, self.path, "ledger file")
            if self._ledger_identity is not None and identity != self._ledger_identity:
                raise AuthorityProtocolError("ledger file identity changed")
            self._ledger_identity = identity
            self._load_from_fd(fd)
        finally:
            os.close(fd)

    @contextmanager
    def _serialized(self):
        flags = os.O_RDWR | os.O_CREAT | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        with self._lock:
            try:
                fd = os.open(self._mutex_path, flags, 0o600)
            except OSError as error:
                raise AuthorityProtocolError("ledger mutex is unsafe") from error
            try:
                identity = self._validate_private_regular_fd(fd, self._mutex_path, "ledger mutex")
                if self._mutex_identity is not None and identity != self._mutex_identity:
                    raise AuthorityProtocolError("ledger mutex identity changed")
                self._mutex_identity = identity
                fcntl.flock(fd, fcntl.LOCK_EX)
                if self._validate_private_regular_fd(fd, self._mutex_path, "ledger mutex") != identity:
                    raise AuthorityProtocolError("ledger mutex identity changed")
                self._synchronize_from_disk()
                yield
            except OSError as error:
                raise AuthorityProtocolError("ledger serialization failed") from error
            finally:
                os.close(fd)

    def _apply_event(self, event: Mapping[str, object]) -> None:
        if event.get("record_type") == "stage_d_e4_phase_permit_issue_event_v1":
            self._apply_phase_permit_issue_event(event)
            return
        if event.get("record_type") == "stage_d_e4_first_reservation_commit_event_v1":
            self._apply_first_reservation_commit_event(event)
            return
        if event.get("record_type") == "stage_d_e4_dual_ledger_prepare_event_v1":
            self._apply_e4_dual_prepare_event(event)
            return
        if event.get("record_type") == "stage_d_e4_dual_ledger_commit_event_v1":
            self._apply_e4_dual_commit_event(event)
            return
        if event.get("event") in {"execution_anchor_prepare", "execution_anchor_commit"}:
            self._apply_execution_event(event)
            return
        token_digest = event.get("reservation_token_digest")
        if not isinstance(token_digest, str):
            raise AuthorityProtocolError("ledger reservation token digest is invalid")
        state = self._reservations.setdefault(
            token_digest,
            {
                "binding_digest": event.get("binding_digest"),
                "state": "prepared",
                "payload_digest": None,
                "signature": None,
            },
        )
        if event.get("binding_digest") != state["binding_digest"]:
            raise AuthorityProtocolError("ledger binding drifted")
        event_type = event.get("event")
        if event_type == "prepare":
            if state["state"] != "prepared":
                raise AuthorityProtocolError("duplicate prepare after terminal transition")
        elif event_type == "commit":
            payload_digest = event.get("payload_digest")
            signature = event.get("signature")
            if not isinstance(payload_digest, str) or not isinstance(signature, str):
                raise AuthorityProtocolError("ledger commit is incomplete")
            if state["state"] == "committed":
                if state["payload_digest"] != payload_digest or state["signature"] != signature:
                    raise AuthorityProtocolError("ledger commit replay drifted")
            elif state["state"] == "prepared":
                state["state"] = "committed"
                state["payload_digest"] = payload_digest
                state["signature"] = signature
            else:
                raise AuthorityProtocolError("ledger commit follows abort")
        elif event_type == "abort":
            if state["state"] == "aborted":
                return
            if state["state"] != "prepared":
                raise AuthorityProtocolError("ledger abort follows commit")
            state["state"] = "aborted"
        else:
            raise AuthorityProtocolError("ledger event type is invalid")

    def _apply_first_reservation_commit_event(self, event: Mapping[str, object]) -> None:
        if set(event) != _E4_FIRST_COMMIT_FIELDS:
            raise AuthorityProtocolError("e4 first reservation commit fields are not closed")
        if (
            event.get("event") != "commit_e4_first_reservation"
            or event.get("record_type") != "stage_d_e4_first_reservation_commit_event_v1"
            or event.get("schema_version") != 1
            or event.get("transition_kind") != "reserve_first_e4_attempt"
        ):
            raise AuthorityProtocolError("e4 first reservation commit identity is invalid")
        for field in _E4_FIRST_COMMIT_FIELDS - {
            "committed_at_utc", "event", "record_type", "schema_version", "transition_kind"
        }:
            if event.get(field) is not None and (
                type(event.get(field)) is not str or _DIGEST.fullmatch(str(event[field])) is None
            ):
                raise AuthorityProtocolError("e4 first reservation commit digest is invalid")
        committed_at = _parse_whole_utc(event.get("committed_at_utc"))
        issue = next(
            (item for item in self._phase_permit_issues.values() if item["record_digest"] == event["issue_event_digest"]),
            None,
        )
        prepared = self._execution_tokens.get(str(event["prepare_token_digest"]))
        if (
            issue is None
            or prepared is None
            or prepared["state"] != "prepared"
            or prepared["expected_previous_head"] != event["expected_previous_head"]
            or prepared["reserved_next_head"] != event["reserved_next_head"]
            or prepared["core_digest"] != event["core_digest"]
            or prepared["authority_prepare_record_digest"] != event["authority_prepare_record_digest"]
            or self._execution_head != event["expected_previous_head"]
            or not _parse_whole_utc(issue["issued_at_utc"]) <= committed_at <= _parse_whole_utc(issue["authorization_binding"]["expires_at_utc"])
        ):
            raise AuthorityProtocolError("e4 first reservation commit history diverged")
        permit_digest = _digest(self._permit_envelope_from_event(issue)[1])
        if permit_digest != event["permit_digest"]:
            raise AuthorityProtocolError("e4 first reservation permit binding drifted")
        prepared["state"] = "committed"
        prepared["candidate_digest"] = event["candidate_digest"]
        self._execution_head = str(event["reserved_next_head"])
        self._first_reservation_commits[str(event["permit_digest"])] = dict(event)

    def _apply_phase_permit_issue_event(self, event: Mapping[str, object]) -> None:
        if set(event) != _E4_PERMIT_EVENT_FIELDS:
            raise AuthorityProtocolError("e4 phase permit issue event fields are not closed")
        binding = event.get("authorization_binding")
        if type(binding) is not dict or tuple(binding) != _E4_PERMIT_BINDING_FIELDS:
            raise AuthorityProtocolError("e4 phase permit authorization binding is invalid")
        if (
            event.get("event") != "issue_e4_phase_permit"
            or event.get("schema_version") != 1
            or event.get("algorithm") != self.algorithm
            or event.get("key_id") != self.key_id
            or event.get("signer_identity") != self.authority_id
            or binding.get("experiment_generation") != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
            or binding.get("authorization_phase") not in {"canary", "screen"}
            or type(binding.get("test_only")) is not bool
            or binding.get("test_only") is not False
        ):
            raise AuthorityProtocolError("e4 phase permit issue event identity drifted")
        for field in (
            "authority_contract_digest", "authorization_record_digest", "host_binding_digest",
            "ledger_header_digest", "schedule_digest",
        ):
            if type(binding.get(field)) is not str or _DIGEST.fullmatch(str(binding[field])) is None:
                raise AuthorityProtocolError("e4 phase permit issue binding digest is invalid")
        for field in ("issue_head", "unsigned_body_digest", "record_digest"):
            if type(event.get(field)) is not str or _DIGEST.fullmatch(str(event[field])) is None:
                raise AuthorityProtocolError("e4 phase permit issue event digest is invalid")
        _parse_whole_utc(binding.get("expires_at_utc"))
        _parse_whole_utc(event.get("issued_at_utc"))
        if type(event.get("permit_id")) is not str or not event["permit_id"]:
            raise AuthorityProtocolError("e4 phase permit identity is invalid")
        if type(event.get("single_use_nonce")) is not str or not event["single_use_nonce"]:
            raise AuthorityProtocolError("e4 phase permit nonce is invalid")
        namespace = (
            str(binding["experiment_generation"]),
            str(binding["authorization_phase"]),
            str(binding["authorization_record_digest"]),
        )
        if namespace in self._phase_permit_issues:
            raise AuthorityProtocolError("e4 phase permit namespace has duplicate issue events")
        self._phase_permit_issues[namespace] = dict(event)

    def _apply_execution_event(self, event: Mapping[str, object]) -> None:
        event_type = event.get("event")
        previous = event.get("expected_previous_head")
        reserved = event.get("reserved_next_head")
        core_digest = event.get("core_digest")
        token_digest = event.get("prepare_token_digest")
        if any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in (previous, reserved, core_digest, token_digest)):
            raise AuthorityProtocolError("authority execution event is invalid")
        if event_type == "execution_anchor_prepare":
            if previous != self._execution_head or previous in self._execution_prepares:
                raise AuthorityProtocolError("authority execution prepare history diverged")
            state = {
                "expected_previous_head": previous,
                "reserved_next_head": reserved,
                "core_digest": core_digest,
                "prepare_token_digest": token_digest,
                "authority_prepare_record_digest": event.get("record_digest"),
                "state": "prepared",
                "candidate_digest": None,
                "lock_before_bytes_digest": event.get("lock_before_bytes_digest"),
                "ledger_before_bytes_digest": event.get("ledger_before_bytes_digest"),
                "transition_kind": event.get("transition_kind"),
            }
            if (
                type(state["lock_before_bytes_digest"]) is not str
                or _DIGEST.fullmatch(state["lock_before_bytes_digest"]) is None
                or type(state["ledger_before_bytes_digest"]) is not str
                or _DIGEST.fullmatch(state["ledger_before_bytes_digest"]) is None
                or state["transition_kind"] not in _TRANSITION_KINDS
            ):
                raise AuthorityProtocolError("authority execution prepare binding is invalid")
            self._execution_prepares[str(previous)] = state
            self._execution_tokens[str(token_digest)] = state
            return
        if event_type != "execution_anchor_commit":
            raise AuthorityProtocolError("authority execution event type is invalid")
        state = self._execution_tokens.get(str(token_digest))
        candidate_digest = event.get("candidate_digest")
        if (
            state is None
            or state["expected_previous_head"] != previous
            or state["reserved_next_head"] != reserved
            or state["core_digest"] != core_digest
            or type(candidate_digest) is not str
            or _DIGEST.fullmatch(candidate_digest) is None
            or self._execution_head != previous
        ):
            raise AuthorityProtocolError("authority execution commit history diverged")
        state["state"] = "committed"
        state["candidate_digest"] = candidate_digest
        self._execution_head = str(reserved)

    def _apply_e4_dual_prepare_event(self, event: Mapping[str, object]) -> None:
        if set(event) != _E4_DUAL_PREPARE_EVENT_FIELDS or (
            event.get("record_type") != "stage_d_e4_dual_ledger_prepare_event_v1"
            or event.get("schema_version") != 1
            or event.get("event") != "execution_anchor_prepare"
            or event.get("transition_kind") not in _TRANSITION_KINDS
        ):
            raise AuthorityProtocolError("e4 dual-ledger prepare event is invalid")
        for field in (
            "canary_ledger_before_aggregate_digest", "core_digest", "expected_previous_head",
            "fixed_root_binding_digest", "lock_before_bytes_digest", "prepare_token_digest",
            "record_digest", "reserved_next_head", "screen_ledger_before_aggregate_digest",
            "task12_packet_digest",
        ):
            _require_digest(event.get(field), "e4 dual-ledger prepare event digest")
        self._bind_e4_task12_packet_digest(event.get("task12_packet_digest"))
        for field in (
            "first_reservation_intent_digest", "issue_event_digest", "permit_digest",
            "previous_committed_candidate_digest",
        ):
            _require_digest(
                event.get(field), "e4 dual-ledger prepare optional digest", nullable=True
            )
        previous = str(event["expected_previous_head"])
        if previous != self._execution_head or previous in self._execution_prepares:
            raise AuthorityProtocolError("e4 dual-ledger prepare history diverged")
        state = {
            "authority_prepare_record_digest": event["record_digest"],
            "canary_ledger_before_aggregate_digest": event["canary_ledger_before_aggregate_digest"],
            "candidate_digest": None,
            "committed_candidate": None,
            "core_digest": event["core_digest"],
            "expected_previous_head": previous,
            "first_reservation_intent_digest": event["first_reservation_intent_digest"],
            "fixed_root_binding_digest": event["fixed_root_binding_digest"],
            "issue_event_digest": event["issue_event_digest"],
            "lock_before_bytes_digest": event["lock_before_bytes_digest"],
            "permit_digest": event["permit_digest"],
            "prepare_token_digest": event["prepare_token_digest"],
            "previous_committed_candidate_digest": event["previous_committed_candidate_digest"],
            "record_type": "stage_d_e4_dual_ledger_prepared_state_v1",
            "reserved_next_head": event["reserved_next_head"],
            "schema_version": 1,
            "screen_ledger_before_aggregate_digest": event["screen_ledger_before_aggregate_digest"],
            "state": "prepared",
            "task12_packet_digest": event["task12_packet_digest"],
            "transition_kind": event["transition_kind"],
        }
        if set(state) != _E4_DUAL_PREPARED_STATE_FIELDS:
            raise AuthorityProtocolError("e4 dual-ledger prepared state is invalid")
        self._execution_prepares[previous] = state
        self._execution_tokens[str(event["prepare_token_digest"])] = state

    def _apply_e4_dual_commit_event(self, event: Mapping[str, object]) -> None:
        if set(event) != _E4_DUAL_COMMIT_EVENT_FIELDS or (
            event.get("record_type") != "stage_d_e4_dual_ledger_commit_event_v1"
            or event.get("schema_version") != 1
            or event.get("event") != "execution_anchor_commit"
            or event.get("transition_kind") not in _TRANSITION_KINDS
        ):
            raise AuthorityProtocolError("e4 dual-ledger commit event is invalid")
        _parse_whole_utc(event.get("committed_at_utc"))
        candidate = _validate_e4_dual_candidate(event.get("committed_candidate"))
        self._bind_e4_task12_packet_digest(event.get("task12_packet_digest"))
        state = self._execution_tokens.get(str(event.get("prepare_token_digest")))
        if state is None or state.get("record_type") != "stage_d_e4_dual_ledger_prepared_state_v1":
            raise AuthorityProtocolError("e4 dual-ledger commit prepare state is missing")
        repeated = {
            "authority_prepare_record_digest", "canary_ledger_before_aggregate_digest",
            "core_digest", "expected_previous_head", "first_reservation_intent_digest",
            "fixed_root_binding_digest", "issue_event_digest", "permit_digest",
            "prepare_token_digest", "previous_committed_candidate_digest", "reserved_next_head",
            "screen_ledger_before_aggregate_digest", "task12_packet_digest", "transition_kind",
        }
        previous_candidate = next(
            (
                item.get("committed_candidate")
                for item in self._execution_tokens.values()
                if item.get("state") == "committed"
                and item.get("candidate_digest")
                == state.get("previous_committed_candidate_digest")
            ),
            None,
        )
        _validate_e4_dual_unique_successor(
            candidate, previous_candidate=previous_candidate
        )
        if (
            state["state"] != "prepared"
            or self._execution_head != state["expected_previous_head"]
            or event.get("candidate_digest") != candidate["candidate_digest"]
            or any(event.get(field) != state[field] for field in repeated)
        ):
            raise AuthorityProtocolError("e4 dual-ledger commit history diverged")
        state["state"] = "committed"
        state["candidate_digest"] = candidate["candidate_digest"]
        state["committed_candidate"] = candidate
        self._execution_head = str(state["reserved_next_head"])

    def _append(self, body: Mapping[str, object]) -> None:
        event = dict(body)
        event["previous_digest"] = self._last_digest
        event["record_digest"] = _digest(_canonical(event))
        payload = _canonical(event) + b"\n"
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        existed = self.path.exists()
        try:
            fd = os.open(self.path, flags, 0o600)
        except OSError as error:
            raise AuthorityProtocolError("ledger append open failed") from error
        try:
            identity = self._validate_private_regular_fd(fd, self.path, "ledger file")
            if self._ledger_identity is not None and identity != self._ledger_identity:
                raise AuthorityProtocolError("ledger file identity changed")
            self._ledger_identity = identity
            before_size = os.fstat(fd).st_size
            offset = 0
            while offset < len(payload):
                try:
                    written = os.write(fd, payload[offset:])
                except InterruptedError:
                    continue
                if written <= 0:
                    raise AuthorityProtocolError("ledger append made no progress")
                offset += written
            os.fsync(fd)
            after = os.fstat(fd)
            if (
                self._validate_private_regular_fd(fd, self.path, "ledger file") != identity
                or after.st_size != before_size + len(payload)
            ):
                raise AuthorityProtocolError("ledger append persistence drifted")
        finally:
            os.close(fd)
        if not existed:
            directory_fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        self._last_digest = str(event["record_digest"])

    def _token(self, binding: bytes) -> str:
        return hmac.new(self._secret, b"reservation\0" + binding, hashlib.sha256).hexdigest()

    def execution_anchor_current(self) -> dict[str, object]:
        with self._serialized():
            return self._execution_anchor_current_unlocked()

    def _execution_anchor_current_unlocked(self) -> dict[str, object]:
        committed = next(
            (
                state
                for state in reversed(tuple(self._execution_tokens.values()))
                if state["state"] == "committed"
            ),
            None,
        )
        return {
            "current_external_monotonic_head": self._execution_head,
            "candidate_digest": None if committed is None else committed["candidate_digest"],
            "prepared_core_digest": (
                None
                if self._execution_prepares.get(self._execution_head, {}).get("state") != "prepared"
                else self._execution_prepares[self._execution_head]["core_digest"]
            ),
        }

    def _permit_envelope_from_event(self, event: Mapping[str, object]) -> tuple[dict[str, object], bytes]:
        binding = dict(event["authorization_binding"])  # validated persisted built-in
        body: dict[str, object] = {
            "authority_contract_digest": binding["authority_contract_digest"],
            "authority_current_head": event["issue_head"],
            "authorization_phase": binding["authorization_phase"],
            "authorization_record_digest": binding["authorization_record_digest"],
            "experiment_generation": binding["experiment_generation"],
            "expires_at_utc": binding["expires_at_utc"],
            "host_binding_digest": binding["host_binding_digest"],
            "issued_at_utc": event["issued_at_utc"],
            "ledger_header_digest": binding["ledger_header_digest"],
            "permit_id": event["permit_id"],
            "record_type": "stage_d_e4_phase_permit_body_v1",
            "schedule_digest": binding["schedule_digest"],
            "schema_version": 1,
            "single_use_nonce": event["single_use_nonce"],
            "test_only": binding["test_only"],
        }
        if tuple(body) != _E4_PERMIT_BODY_FIELDS or _digest(_canonical(body)) != event["unsigned_body_digest"]:
            raise AuthorityProtocolError("e4 phase permit issue event cannot rebuild body")
        signature_body = {
            "algorithm": self.algorithm,
            "issue_event_digest": event["record_digest"],
            "key_id": self.key_id,
            "signed_body": body,
            "signer_identity": self.authority_id,
        }
        message = b"stage-d-e4-phase-permit-signature-v1\0" + _canonical(signature_body)
        signature = hmac.new(self._secret, message, hashlib.sha256).hexdigest()
        envelope: dict[str, object] = {
            "algorithm": self.algorithm,
            "issue_event_digest": event["record_digest"],
            "key_id": self.key_id,
            "record_type": "stage_d_e4_phase_permit_v1",
            "schema_version": 1,
            "signature": signature,
            "signed_body": body,
            "signer_identity": self.authority_id,
        }
        if tuple(envelope) != _E4_PERMIT_ENVELOPE_FIELDS:
            raise AuthorityProtocolError("e4 phase permit envelope ordering drifted")
        return envelope, _canonical(envelope)

    def issue_e4_phase_permit(self, request: object) -> dict[str, object]:
        """Durably issue or replay one exact e4 phase permit without advancing execution head."""

        _exact_json_tree(request)
        if type(request) is not dict or set(request) != _E4_PERMIT_ISSUE_REQUEST_FIELDS:
            raise AuthorityProtocolError("e4 phase permit issue request fields are not closed")
        candidate = request.copy()
        if (
            candidate["operation"] != "issue_e4_phase_permit"
            or candidate["protocol"] != _E4_PERMIT_PROTOCOL
            or candidate["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
            or candidate["authorization_phase"] not in {"canary", "screen"}
        ):
            raise AuthorityProtocolError("e4 phase permit issue request identity is invalid")
        for field in (
            "authority_contract_digest", "authority_current_head", "authorization_record_digest",
            "host_binding_digest", "ledger_header_digest", "schedule_digest",
        ):
            if type(candidate[field]) is not str or _DIGEST.fullmatch(candidate[field]) is None:
                raise AuthorityProtocolError("e4 phase permit issue request digest is invalid")
        expires = _parse_whole_utc(candidate["expires_at_utc"])
        with self._serialized():
            namespace = (
                str(candidate["experiment_generation"]),
                str(candidate["authorization_phase"]),
                str(candidate["authorization_record_digest"]),
            )
            existing = self._phase_permit_issues.get(namespace)
            expected_binding = {
                "authority_contract_digest": candidate["authority_contract_digest"],
                "authorization_phase": candidate["authorization_phase"],
                "authorization_record_digest": candidate["authorization_record_digest"],
                "experiment_generation": candidate["experiment_generation"],
                "expires_at_utc": candidate["expires_at_utc"],
                "host_binding_digest": candidate["host_binding_digest"],
                "ledger_header_digest": candidate["ledger_header_digest"],
                "schedule_digest": candidate["schedule_digest"],
                "test_only": False,
            }
            if existing is not None:
                if (
                    existing["authorization_binding"] != expected_binding
                    or existing["issue_head"] != candidate["authority_current_head"]
                ):
                    raise AuthorityProtocolError("e4 phase permit issue replay drifted")
                event = existing
            else:
                now = _utc_now().astimezone(timezone.utc).replace(microsecond=0)
                if expires < now or expires > now + timedelta(seconds=900):
                    raise AuthorityProtocolError("e4 phase permit validity window is invalid")
                if candidate["authority_current_head"] != self._execution_head:
                    raise AuthorityProtocolError("e4 phase permit Authority head is stale")
                issued_at = _utc_timestamp(now)
                permit_id = "e4-permit-" + secrets.token_hex(16)
                nonce = secrets.token_hex(32)
                body = {
                    "authority_contract_digest": candidate["authority_contract_digest"],
                    "authority_current_head": candidate["authority_current_head"],
                    "authorization_phase": candidate["authorization_phase"],
                    "authorization_record_digest": candidate["authorization_record_digest"],
                    "experiment_generation": candidate["experiment_generation"],
                    "expires_at_utc": candidate["expires_at_utc"],
                    "host_binding_digest": candidate["host_binding_digest"],
                    "issued_at_utc": issued_at,
                    "ledger_header_digest": candidate["ledger_header_digest"],
                    "permit_id": permit_id,
                    "record_type": "stage_d_e4_phase_permit_body_v1",
                    "schedule_digest": candidate["schedule_digest"],
                    "schema_version": 1,
                    "single_use_nonce": nonce,
                    "test_only": False,
                }
                event_body = {
                    "algorithm": self.algorithm,
                    "authorization_binding": expected_binding,
                    "event": "issue_e4_phase_permit",
                    "issue_head": candidate["authority_current_head"],
                    "issued_at_utc": issued_at,
                    "key_id": self.key_id,
                    "permit_id": permit_id,
                    "record_type": "stage_d_e4_phase_permit_issue_event_v1",
                    "schema_version": 1,
                    "signer_identity": self.authority_id,
                    "single_use_nonce": nonce,
                    "unsigned_body_digest": _digest(_canonical(body)),
                }
                self._append(event_body)
                event = {
                    **event_body,
                    "previous_digest": self._last_digest,
                }
                # Re-read the one durable event so record/previous digests come from the chain.
                self._synchronize_from_disk()
                event = self._phase_permit_issues[namespace]
            _envelope, envelope_bytes = self._permit_envelope_from_event(event)
            permit_digest = _digest(envelope_bytes)
            return {
                "algorithm": self.algorithm,
                "authority_current_head": self._execution_head,
                "authority_id": self.authority_id,
                "canonical_envelope": base64.b64encode(envelope_bytes).decode("ascii"),
                "issue_event_digest": event["record_digest"],
                "key_id": self.key_id,
                "ledger_head": self._head_digest_unlocked(),
                "permit_digest": permit_digest,
                "status": "issued",
            }

    def verify_e4_phase_permit(self, request: object) -> dict[str, object]:
        """Read-only verification of one canonical issued e4 permit envelope."""

        _exact_json_tree(request)
        if type(request) is not dict or tuple(request) != ("canonical_envelope", "operation", "protocol"):
            raise AuthorityProtocolError("e4 phase permit verify request fields are not closed")
        if request["operation"] != "verify_e4_phase_permit" or request["protocol"] != _E4_PERMIT_PROTOCOL:
            raise AuthorityProtocolError("e4 phase permit verify request identity is invalid")
        encoded = request["canonical_envelope"]
        if type(encoded) is not str:
            raise AuthorityProtocolError("e4 phase permit envelope encoding is invalid")
        try:
            envelope_bytes = base64.b64decode(encoded, validate=True)
            envelope = json.loads(envelope_bytes.decode("utf-8"))
        except (ValueError, UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityProtocolError("e4 phase permit envelope encoding is invalid") from error
        if (
            type(envelope) is not dict
            or tuple(envelope) != _E4_PERMIT_ENVELOPE_FIELDS
            or _canonical(envelope) != envelope_bytes
        ):
            raise AuthorityProtocolError("e4 phase permit envelope is not canonical")
        with self._serialized():
            issue_digest = envelope.get("issue_event_digest")
            event = next(
                (item for item in self._phase_permit_issues.values() if item["record_digest"] == issue_digest),
                None,
            )
            if event is None:
                raise AuthorityProtocolError("e4 phase permit issue event is unknown")
            expected, expected_bytes = self._permit_envelope_from_event(event)
            if envelope != expected or envelope_bytes != expected_bytes:
                raise AuthorityProtocolError("e4 phase permit envelope drifted")
            body = envelope["signed_body"]
            now = _utc_now().astimezone(timezone.utc).replace(microsecond=0)
            issued = _parse_whole_utc(body["issued_at_utc"])
            expires = _parse_whole_utc(body["expires_at_utc"])
            if not issued <= now <= expires:
                raise AuthorityProtocolError("e4 phase permit is outside its validity window")
            permit_digest = _digest(envelope_bytes)
            return {
                "algorithm": self.algorithm,
                "authority_current_head": self._execution_head,
                "authority_id": self.authority_id,
                "issue_event_digest": issue_digest,
                "key_id": self.key_id,
                "ledger_head": self._head_digest_unlocked(),
                "permit_digest": permit_digest,
                "status": "verified",
                "verified": True,
            }

    def prepare_e4_first_reservation(
        self,
        *,
        canonical_envelope: bytes,
        first_reservation_intent_digest: str,
        core_digest: str,
    ) -> dict[str, object]:
        """Reserve one execution head for the unique ordinal-one permit consume."""

        if (
            type(canonical_envelope) is not bytes
            or any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in (
                first_reservation_intent_digest, core_digest
            ))
        ):
            raise AuthorityProtocolError("e4 first reservation prepare input is invalid")
        try:
            envelope = json.loads(canonical_envelope.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityProtocolError("e4 first reservation envelope is invalid") from error
        if type(envelope) is not dict or _canonical(envelope) != canonical_envelope:
            raise AuthorityProtocolError("e4 first reservation envelope is not canonical")
        permit_digest = _digest(canonical_envelope)
        issue_digest = envelope.get("issue_event_digest")
        with self._serialized():
            issue = next(
                (item for item in self._phase_permit_issues.values() if item["record_digest"] == issue_digest),
                None,
            )
            if issue is None or self._permit_envelope_from_event(issue)[1] != canonical_envelope:
                raise AuthorityProtocolError("e4 first reservation issue history is unknown")
            previous = str(issue["issue_head"])
            binding = (previous + "\0" + permit_digest + "\0" + first_reservation_intent_digest + "\0" + core_digest).encode("ascii")
            token = hmac.new(self._secret, b"e4-first-reservation-prepare\0" + binding, hashlib.sha256).hexdigest()
            token_digest = _digest(token.encode("ascii"))
            reserved = _digest(hmac.new(self._secret, b"e4-first-reservation-head\0" + binding, hashlib.sha256).digest())
            replay = self._execution_prepares.get(previous)
            if replay is not None:
                if replay["core_digest"] != core_digest or replay["prepare_token_digest"] != token_digest:
                    raise AuthorityProtocolError("e4 first reservation prepare replay drifted")
                record_digest = replay["authority_prepare_record_digest"]
            else:
                if previous != self._execution_head:
                    raise AuthorityProtocolError("e4 first reservation Authority head drifted")
                self._append({
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "execution_anchor_prepare",
                    "expected_previous_head": previous,
                    "reserved_next_head": reserved,
                    "core_digest": core_digest,
                    "prepare_token_digest": token_digest,
                    "lock_before_bytes_digest": first_reservation_intent_digest,
                    "ledger_before_bytes_digest": permit_digest,
                    "transition_kind": "reserve_first_e4_attempt",
                })
                record_digest = self._last_digest
                state = {
                    "expected_previous_head": previous, "reserved_next_head": reserved,
                    "core_digest": core_digest, "prepare_token_digest": token_digest,
                    "authority_prepare_record_digest": record_digest, "state": "prepared",
                    "candidate_digest": None, "lock_before_bytes_digest": first_reservation_intent_digest,
                    "ledger_before_bytes_digest": permit_digest, "transition_kind": "reserve_first_e4_attempt",
                }
                self._execution_prepares[previous] = state
                self._execution_tokens[token_digest] = state
            return {
                "authority_prepare_record_digest": record_digest,
                "prepare_token": token,
                "prepare_token_digest": token_digest,
                "reserved_next_head": reserved,
            }

    def commit_e4_first_reservation(
        self, *, prepare_token: str, candidate: object
    ) -> dict[str, object]:
        """Append the exact commit event only while the issued permit is valid."""

        if (
            type(prepare_token) is not str
            or re.fullmatch(r"[0-9a-f]{64}", prepare_token) is None
        ):
            raise AuthorityProtocolError("e4 first reservation candidate is invalid")
        candidate = _validate_e4_first_reservation_candidate(candidate)
        token_digest = _digest(prepare_token.encode("ascii"))
        if candidate["prepare_token_digest"] != token_digest:
            raise AuthorityProtocolError("e4 first reservation token drifted")
        with self._serialized():
            replay = self._first_reservation_commits.get(str(candidate["permit_digest"]))
            if replay is not None:
                if replay["candidate_digest"] != candidate["candidate_digest"]:
                    raise AuthorityProtocolError("e4 first reservation commit replay drifted")
                return {
                    **self._execution_anchor_current_unlocked(),
                    "commit_event_digest": replay["record_digest"],
                    "committed_at_utc": replay["committed_at_utc"],
                }
            state = self._execution_tokens.get(token_digest)
            issue = next(
                (item for item in self._phase_permit_issues.values() if item["record_digest"] == candidate["issue_event_digest"]),
                None,
            )
            now = _utc_now().astimezone(timezone.utc).replace(microsecond=0)
            if (
                state is None or state["state"] != "prepared" or issue is None
                or state["expected_previous_head"] != candidate["expected_previous_head"]
                or state["reserved_next_head"] != candidate["reserved_next_head"]
                or state["core_digest"] != candidate["core_digest"]
                or state["authority_prepare_record_digest"] != candidate["authority_prepare_record_digest"]
                or self._execution_head != candidate["expected_previous_head"]
                or _digest(self._permit_envelope_from_event(issue)[1]) != candidate["permit_digest"]
                or not _parse_whole_utc(issue["issued_at_utc"]) <= now <= _parse_whole_utc(issue["authorization_binding"]["expires_at_utc"])
            ):
                raise AuthorityProtocolError("e4 first reservation commit is invalid")
            body = {
                "authority_prepare_record_digest": candidate["authority_prepare_record_digest"],
                "candidate_digest": candidate["candidate_digest"],
                "committed_at_utc": _utc_timestamp(now),
                "core_digest": candidate["core_digest"],
                "event": "commit_e4_first_reservation",
                "expected_previous_head": candidate["expected_previous_head"],
                "first_reservation_intent_digest": candidate["first_reservation_intent_digest"],
                "issue_event_digest": candidate["issue_event_digest"],
                "permit_digest": candidate["permit_digest"],
                "prepare_token_digest": candidate["prepare_token_digest"],
                "record_type": "stage_d_e4_first_reservation_commit_event_v1",
                "reserved_next_head": candidate["reserved_next_head"],
                "schema_version": 1,
                "transition_kind": "reserve_first_e4_attempt",
            }
            self._append(body)
            state["state"] = "committed"
            state["candidate_digest"] = candidate["candidate_digest"]
            self._execution_head = str(candidate["reserved_next_head"])
            committed = {**body, "previous_digest": None, "record_digest": self._last_digest}
            self._first_reservation_commits[str(candidate["permit_digest"])] = committed
            return {
                **self._execution_anchor_current_unlocked(),
                "commit_event_digest": self._last_digest,
                "committed_at_utc": body["committed_at_utc"],
            }

    def verify_e4_first_reservation_history(self, request: object) -> dict[str, object]:
        """Rebuild one proof from the private append-only histories without mutation."""

        if type(request) is not dict or set(request) != _E4_HISTORY_REQUEST_FIELDS:
            raise AuthorityProtocolError("e4 first reservation history request fields are not closed")
        if request["operation"] != "verify_e4_first_reservation_history" or request["protocol"] != _E4_PERMIT_PROTOCOL:
            raise AuthorityProtocolError("e4 first reservation history request is invalid")
        decoded: dict[str, bytes] = {}
        for field in ("canonical_candidate", "canonical_envelope", "canonical_journal"):
            try:
                if type(request[field]) is not str:
                    raise ValueError
                decoded[field] = base64.b64decode(request[field], validate=True)
                value = json.loads(decoded[field].decode("utf-8"))
                if type(value) is not dict or _canonical(value) != decoded[field]:
                    raise ValueError
            except (ValueError, UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityProtocolError("e4 first reservation history bytes are invalid") from error
        candidate = _validate_e4_first_reservation_candidate(
            json.loads(decoded["canonical_candidate"])
        )
        envelope = json.loads(decoded["canonical_envelope"])
        journal = json.loads(decoded["canonical_journal"])
        if (
            set(journal) != _E4_FIRST_JOURNAL_FIELDS
            or journal.get("record_type") != "stage_d_e4_first_reservation_journal_v1"
            or journal.get("schema_version") != 1
            or journal.get("journal_state") != "finalized"
            or journal.get("publication_bitmap") != _E4_FINAL_PUBLICATION_BITMAP
        ):
            raise AuthorityProtocolError("e4 first reservation journal is invalid")
        journal_body = dict(journal)
        supplied_journal_digest = journal_body.pop("self_digest")
        if supplied_journal_digest != _digest(_canonical(journal_body)):
            raise AuthorityProtocolError("e4 first reservation journal self digest is invalid")
        for field in _E4_FIRST_JOURNAL_FIELDS - {
            "committed_at_utc", "journal_state", "publication_bitmap", "record_type", "schema_version", "self_digest"
        }:
            if type(journal.get(field)) is not str or _DIGEST.fullmatch(str(journal[field])) is None:
                raise AuthorityProtocolError("e4 first reservation journal digest is invalid")
        marker, marker_bytes = _e4_consume_marker_from_history(
            candidate=candidate, journal=journal
        )
        if (
            journal["permit_envelope_bytes_digest"] != _digest(decoded["canonical_envelope"])
            or journal["permit_consume_marker_self_digest"] != marker["self_digest"]
            or journal["permit_consume_marker_bytes_digest"] != _digest(marker_bytes)
            or journal["authority_prepare_token_digest"] != candidate["prepare_token_digest"]
            or journal["final_active_state_bytes_digest"] == _digest(b"")
            or journal["final_lock_bytes_digest"] == _digest(b"")
        ):
            raise AuthorityProtocolError("e4 first reservation journal bindings diverged")
        with self._serialized():
            permit_digest = _digest(decoded["canonical_envelope"])
            event = self._first_reservation_commits.get(permit_digest)
            issue = next((item for item in self._phase_permit_issues.values() if item["record_digest"] == envelope.get("issue_event_digest")), None)
            if event is None or issue is None or any(event.get(field) != candidate.get(field) for field in (
                "authority_prepare_record_digest", "candidate_digest", "core_digest", "expected_previous_head",
                "first_reservation_intent_digest", "issue_event_digest", "permit_digest", "reserved_next_head",
            )) or any(journal.get(field) != event.get(field) for field in (
                "authority_prepare_record_digest", "candidate_digest", "committed_at_utc",
                "core_digest", "first_reservation_intent_digest", "issue_event_digest",
                "permit_digest",
            )) or any(journal.get(field) != candidate.get(field) for field in (
                "active_state_before_bytes_digest", "final_active_state_bytes_digest",
                "final_ledger_head_bytes_digest", "final_ledger_history_bytes_digest",
                "final_ledger_snapshot_bytes_digest", "final_lock_bytes_digest",
                "ledger_before_bytes_digest", "lock_before_bytes_digest",
                "permit_consume_marker_bytes_digest", "permit_consume_marker_self_digest",
                "permit_envelope_bytes_digest", "single_use_nonce_digest",
            )) or journal.get("authority_expected_previous_head") != event["expected_previous_head"] or journal.get("authority_reserved_next_head") != event["reserved_next_head"] or self._execution_head != event["reserved_next_head"]:
                raise AuthorityProtocolError("e4 first reservation history diverged")
            binding = issue["authorization_binding"]
            proof = {
                "authority_audit_ledger_head": self._head_digest_unlocked(),
                "authority_current_execution_head": self._execution_head,
                "authority_prepare_record_digest": event["authority_prepare_record_digest"],
                "authorization_binding_digest": _digest(_canonical(binding)),
                "authorization_phase": binding["authorization_phase"],
                "candidate_bytes_digest": _digest(decoded["canonical_candidate"]),
                "candidate_digest": event["candidate_digest"],
                "commit_event_digest": event["record_digest"],
                "committed_at_utc": event["committed_at_utc"],
                "core_digest": event["core_digest"],
                "envelope_bytes_digest": _digest(decoded["canonical_envelope"]),
                "expected_previous_head": event["expected_previous_head"],
                "experiment_generation": binding["experiment_generation"],
                "first_reservation_intent_digest": event["first_reservation_intent_digest"],
                "issue_event_digest": event["issue_event_digest"],
                "journal_bytes_digest": _digest(decoded["canonical_journal"]),
                "permit_digest": event["permit_digest"],
                "record_type": "stage_d_e4_first_reservation_history_proof_v1",
                "reserved_next_head": event["reserved_next_head"],
                "schema_version": 1,
                "verified": True,
            }
            proof_bytes = _canonical(proof)
            return {
                "algorithm": self.algorithm, "authority_id": self.authority_id,
                "canonical_history_proof": base64.b64encode(proof_bytes).decode("ascii"),
                "commit_event_digest": event["record_digest"], "committed_at_utc": event["committed_at_utc"],
                "history_proof_digest": _digest(proof_bytes), "key_id": self.key_id,
                "ledger_head": self._head_digest_unlocked(), "status": "verified",
            }

    def execution_anchor_prepare(
        self, expected_previous_head: str, proposed_after_core: Mapping[str, object]
    ) -> dict[str, object]:
        if type(expected_previous_head) is not str or _DIGEST.fullmatch(expected_previous_head) is None:
            raise AuthorityProtocolError("authority previous execution head is invalid")
        if (
            type(proposed_after_core) is dict
            and proposed_after_core.get("record_type")
            == "stage_d_e4_dual_ledger_transition_core_v1"
        ):
            return self._execution_anchor_prepare_e4_dual(
                expected_previous_head, proposed_after_core
            )
        with self._serialized():
            known_heads = {self._execution_head}
            known_heads.update(self._execution_prepares)
            known_heads.update(
                str(state["reserved_next_head"])
                for state in self._execution_prepares.values()
            )
            core = _validate_transition_core(
                proposed_after_core,
                forbidden_heads=frozenset(known_heads),
            )
            core_digest = _digest(_canonical(core))
            tuple_bytes = (expected_previous_head + "\0" + core_digest).encode("ascii")
            token = hmac.new(self._secret, b"execution-prepare\0" + tuple_bytes, hashlib.sha256).hexdigest()
            token_digest = _digest(token.encode("ascii"))
            reserved = _digest(hmac.new(self._secret, b"execution-head\0" + tuple_bytes, hashlib.sha256).digest())
            replay = self._execution_prepares.get(expected_previous_head)
            if replay is not None:
                if replay["core_digest"] != core_digest:
                    raise AuthorityProtocolError("authority execution prepare tuple drifted")
                return {
                    "prepare_token": token,
                    "reserved_next_head": replay["reserved_next_head"],
                    "core_digest": core_digest,
                    "authority_prepare_record_digest": replay["authority_prepare_record_digest"],
                }
            if expected_previous_head != self._execution_head:
                raise AuthorityProtocolError("authority previous execution head is stale")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "execution_anchor_prepare",
                    "expected_previous_head": expected_previous_head,
                    "reserved_next_head": reserved,
                    "core_digest": core_digest,
                    "prepare_token_digest": token_digest,
                    "lock_before_bytes_digest": core["lock_before_bytes_digest"],
                    "ledger_before_bytes_digest": core["ledger_before_bytes_digest"],
                    "transition_kind": core["transition_kind"],
                }
            )
            record_digest = self._last_digest
            state = {
                "expected_previous_head": expected_previous_head,
                "reserved_next_head": reserved,
                "core_digest": core_digest,
                "prepare_token_digest": token_digest,
                "authority_prepare_record_digest": record_digest,
                "state": "prepared",
                "candidate_digest": None,
                "lock_before_bytes_digest": core["lock_before_bytes_digest"],
                "ledger_before_bytes_digest": core["ledger_before_bytes_digest"],
                "transition_kind": core["transition_kind"],
            }
            self._execution_prepares[expected_previous_head] = state
            self._execution_tokens[token_digest] = state
            return {
                "prepare_token": token,
                "reserved_next_head": reserved,
                "core_digest": core_digest,
                "authority_prepare_record_digest": record_digest,
            }

    def _execution_anchor_prepare_e4_dual(
        self, expected_previous_head: str, proposed_after_core: Mapping[str, object]
    ) -> dict[str, object]:
        with self._serialized():
            known_heads = {self._execution_head}
            known_heads.update(self._execution_prepares)
            known_heads.update(
                str(state["reserved_next_head"])
                for state in self._execution_prepares.values()
            )
            core = _validate_e4_dual_core(
                proposed_after_core, forbidden_heads=frozenset(known_heads)
            )
            self._bind_e4_task12_packet_digest(core["task12_packet_digest"])
            core_digest = _digest(_canonical(core))
            tuple_bytes = (expected_previous_head + "\0" + core_digest).encode("ascii")
            token = hmac.new(
                self._secret, b"execution-prepare\0" + tuple_bytes, hashlib.sha256
            ).hexdigest()
            token_digest = _digest(token.encode("ascii"))
            reserved = _digest(
                hmac.new(
                    self._secret, b"execution-head\0" + tuple_bytes, hashlib.sha256
                ).digest()
            )
            replay = self._execution_prepares.get(expected_previous_head)
            if replay is not None:
                if (
                    replay.get("record_type")
                    != "stage_d_e4_dual_ledger_prepared_state_v1"
                    or replay["core_digest"] != core_digest
                ):
                    raise AuthorityProtocolError("e4 dual-ledger prepare tuple drifted")
                return {
                    "authority_prepare_record_digest": replay["authority_prepare_record_digest"],
                    "core_digest": core_digest,
                    "prepare_token": token,
                    "prepare_token_digest": token_digest,
                    "reserved_next_head": replay["reserved_next_head"],
                }
            if expected_previous_head != self._execution_head:
                raise AuthorityProtocolError("e4 dual-ledger previous execution head is stale")
            previous_state = next(
                (
                    state
                    for state in self._execution_tokens.values()
                    if state.get("record_type") == "stage_d_e4_dual_ledger_prepared_state_v1"
                    and state.get("state") == "committed"
                    and state.get("reserved_next_head") == expected_previous_head
                ),
                None,
            )
            previous_candidate = (
                None if previous_state is None else previous_state.get("committed_candidate")
            )
            kind = str(core["transition_kind"])
            if previous_candidate is None:
                if kind != "initial-release":
                    raise AuthorityProtocolError("e4 dual-ledger first transition is not initial release")
                previous_candidate_digest = None
            else:
                previous_candidate = _validate_e4_dual_candidate(previous_candidate)
                if kind == "initial-release":
                    raise AuthorityProtocolError("e4 dual-ledger initial release cannot repeat")
                required_before = {
                    "active_state_before_bytes_digest": "final_active_state_bytes_digest",
                    "lock_before_bytes_digest": "final_lock_bytes_digest",
                    "canary_head_before_bytes_digest": "final_canary_head_bytes_digest",
                    "canary_header_before_bytes_digest": "final_canary_header_bytes_digest",
                    "canary_history_before_bytes_digest": "final_canary_history_bytes_digest",
                    "canary_snapshot_before_bytes_digest": "final_canary_snapshot_bytes_digest",
                    "screen_head_before_bytes_digest": "final_screen_head_bytes_digest",
                    "screen_header_before_bytes_digest": "final_screen_header_bytes_digest",
                    "screen_history_before_bytes_digest": "final_screen_history_bytes_digest",
                    "screen_snapshot_before_bytes_digest": "final_screen_snapshot_bytes_digest",
                }
                if any(
                    core[before] != previous_candidate[after]
                    for before, after in required_before.items()
                ):
                    raise AuthorityProtocolError("e4 dual-ledger previous after-image forked")
                if any(
                    core[field] != previous_candidate[field]
                    for field in ("fixed_root_binding_digest", "task12_packet_digest")
                ):
                    raise AuthorityProtocolError("e4 dual-ledger immutable root or packet forked")
                prior_active = previous_candidate["final_active_state"]
                business = core["proposed_after_business"]
                immutable = (
                    "canary_ledger_header_digest", "canary_model_call_cap",
                    "canary_schedule_digest", "experiment_generation", "generation_model_call_cap",
                    "runtime_commit", "runtime_digest", "screen_ledger_header_digest",
                    "screen_model_call_cap", "screen_schedule_digest", "source_digest",
                )
                if any(business[field] != prior_active[field] for field in immutable):
                    raise AuthorityProtocolError("e4 dual-ledger immutable business forked")
                _validate_e4_dual_business_delta(prior_active, business)
                previous_candidate_digest = previous_candidate["candidate_digest"]
            business = core["proposed_after_business"]
            event_body = {
                "canary_ledger_before_aggregate_digest": _ledger_before_aggregate(core, "canary"),
                "core_digest": core_digest,
                "event": "execution_anchor_prepare",
                "expected_previous_head": expected_previous_head,
                "first_reservation_intent_digest": business["first_reservation_intent_digest"],
                "fixed_root_binding_digest": core["fixed_root_binding_digest"],
                "issue_event_digest": business["issue_event_digest"],
                "lock_before_bytes_digest": core["lock_before_bytes_digest"],
                "permit_digest": business["permit_digest"],
                "prepare_token_digest": token_digest,
                "previous_committed_candidate_digest": previous_candidate_digest,
                "record_type": "stage_d_e4_dual_ledger_prepare_event_v1",
                "reserved_next_head": reserved,
                "schema_version": 1,
                "screen_ledger_before_aggregate_digest": _ledger_before_aggregate(core, "screen"),
                "task12_packet_digest": core["task12_packet_digest"],
                "transition_kind": kind,
            }
            self._append(event_body)
            state = {
                "authority_prepare_record_digest": self._last_digest,
                "canary_ledger_before_aggregate_digest": event_body["canary_ledger_before_aggregate_digest"],
                "candidate_digest": None,
                "committed_candidate": None,
                "core_digest": core_digest,
                "expected_previous_head": expected_previous_head,
                "first_reservation_intent_digest": event_body["first_reservation_intent_digest"],
                "fixed_root_binding_digest": core["fixed_root_binding_digest"],
                "issue_event_digest": event_body["issue_event_digest"],
                "lock_before_bytes_digest": core["lock_before_bytes_digest"],
                "permit_digest": event_body["permit_digest"],
                "prepare_token_digest": token_digest,
                "previous_committed_candidate_digest": previous_candidate_digest,
                "record_type": "stage_d_e4_dual_ledger_prepared_state_v1",
                "reserved_next_head": reserved,
                "schema_version": 1,
                "screen_ledger_before_aggregate_digest": event_body["screen_ledger_before_aggregate_digest"],
                "state": "prepared",
                "task12_packet_digest": core["task12_packet_digest"],
                "transition_kind": kind,
            }
            if set(state) != _E4_DUAL_PREPARED_STATE_FIELDS:
                raise AuthorityProtocolError("e4 dual-ledger prepared state is invalid")
            self._execution_prepares[expected_previous_head] = state
            self._execution_tokens[token_digest] = state
            return {
                "authority_prepare_record_digest": self._last_digest,
                "core_digest": core_digest,
                "prepare_token": token,
                "prepare_token_digest": token_digest,
                "reserved_next_head": reserved,
            }

    def dual_ledger_handoff_prepare(
        self, expected_previous_head: str, proposed_core: Mapping[str, object]
    ) -> dict[str, object]:
        """Hard-deny the superseded second e4 write protocol."""

        raise AuthorityProtocolError("legacy dual-ledger handoff wire is disabled")

        # Historical parser retained below; it is unreachable from e4.
        if type(expected_previous_head) is not str or _DIGEST.fullmatch(expected_previous_head) is None:
            raise AuthorityProtocolError("e4 handoff previous execution head is invalid")
        core = _validate_e4_dual_handoff_core(proposed_core)
        with self._serialized():
            core_digest = _digest(_canonical(core))
            tuple_bytes = (expected_previous_head + "\0" + core_digest).encode("ascii")
            token = hmac.new(self._secret, b"e4-dual-handoff-prepare\0" + tuple_bytes, hashlib.sha256).hexdigest()
            token_digest = _digest(token.encode("ascii"))
            reserved = _digest(hmac.new(self._secret, b"e4-dual-handoff-head\0" + tuple_bytes, hashlib.sha256).digest())
            replay = self._execution_prepares.get(expected_previous_head)
            if replay is not None:
                if replay["core_digest"] != core_digest or replay["transition_kind"] != "handoff_canary_to_screen":
                    raise AuthorityProtocolError("e4 dual-ledger handoff prepare drifted")
                return {
                    "prepare_token": token,
                    "reserved_next_head": replay["reserved_next_head"],
                    "core_digest": core_digest,
                    "authority_prepare_record_digest": replay["authority_prepare_record_digest"],
                }
            if expected_previous_head != self._execution_head:
                raise AuthorityProtocolError("e4 dual-ledger handoff previous head is stale")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "execution_anchor_prepare",
                    "expected_previous_head": expected_previous_head,
                    "reserved_next_head": reserved,
                    "core_digest": core_digest,
                    "prepare_token_digest": token_digest,
                    "lock_before_bytes_digest": core["canary_before_bytes_digest"],
                    "ledger_before_bytes_digest": core["schedule_digest"],
                    "transition_kind": "handoff_canary_to_screen",
                }
            )
            record_digest = self._last_digest
            state = {
                "expected_previous_head": expected_previous_head,
                "reserved_next_head": reserved,
                "core_digest": core_digest,
                "prepare_token_digest": token_digest,
                "authority_prepare_record_digest": record_digest,
                "state": "prepared",
                "candidate_digest": None,
                "lock_before_bytes_digest": core["canary_before_bytes_digest"],
                "ledger_before_bytes_digest": core["schedule_digest"],
                "transition_kind": "handoff_canary_to_screen",
            }
            self._execution_prepares[expected_previous_head] = state
            self._execution_tokens[token_digest] = state
            return {
                "prepare_token": token,
                "reserved_next_head": reserved,
                "core_digest": core_digest,
                "authority_prepare_record_digest": record_digest,
            }

    def dual_ledger_handoff_commit(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> dict[str, object]:
        """Hard-deny the superseded second e4 write protocol."""

        raise AuthorityProtocolError("legacy dual-ledger handoff wire is disabled")

        # Historical parser retained below; it is unreachable from e4.
        if type(prepare_token) is not str or re.fullmatch(r"[0-9a-f]{64}", prepare_token) is None:
            raise AuthorityProtocolError("e4 dual-ledger handoff token is invalid")
        candidate = _validate_e4_dual_handoff_candidate(final_candidate)
        token_digest = _digest(prepare_token.encode("ascii"))
        with self._serialized():
            state = self._execution_tokens.get(token_digest)
            if state is None or state["transition_kind"] != "handoff_canary_to_screen":
                raise AuthorityProtocolError("e4 dual-ledger handoff token is unknown")
            if (
                candidate["expected_previous_head"] != state["expected_previous_head"]
                or candidate["reserved_next_head"] != state["reserved_next_head"]
                or candidate["core_digest"] != state["core_digest"]
                or candidate["prepare_token_digest"] != token_digest
                or candidate["authority_prepare_record_digest"] != state["authority_prepare_record_digest"]
            ):
                raise AuthorityProtocolError("e4 dual-ledger handoff candidate escaped prepare")
            if state["state"] == "committed":
                if state["candidate_digest"] != candidate["candidate_digest"]:
                    raise AuthorityProtocolError("e4 dual-ledger handoff commit replay drifted")
                return self._execution_anchor_current_unlocked()
            if self._execution_head != state["expected_previous_head"]:
                raise AuthorityProtocolError("e4 dual-ledger handoff head advanced")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "execution_anchor_commit",
                    "expected_previous_head": state["expected_previous_head"],
                    "reserved_next_head": state["reserved_next_head"],
                    "core_digest": state["core_digest"],
                    "prepare_token_digest": token_digest,
                    "candidate_digest": candidate["candidate_digest"],
                }
            )
            state["state"] = "committed"
            state["candidate_digest"] = candidate["candidate_digest"]
            self._execution_head = str(state["reserved_next_head"])
            return self._execution_anchor_current_unlocked()

    def execution_anchor_commit(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> dict[str, object]:
        if type(prepare_token) is not str or re.fullmatch(r"[0-9a-f]{64}", prepare_token) is None:
            raise AuthorityProtocolError("authority execution prepare token is invalid")
        if (
            type(final_candidate) is dict
            and final_candidate.get("record_type")
            == "stage_d_e4_dual_ledger_transition_candidate_v1"
        ):
            return self._execution_anchor_commit_e4_dual(prepare_token, final_candidate)
        candidate = _validate_final_candidate(final_candidate)
        token_digest = _digest(prepare_token.encode("ascii"))
        with self._serialized():
            state = self._execution_tokens.get(token_digest)
            if state is None:
                raise AuthorityProtocolError("authority execution prepare token is unknown")
            if (
                candidate["expected_previous_head"] != state["expected_previous_head"]
                or candidate["reserved_next_head"] != state["reserved_next_head"]
                or candidate["core_digest"] != state["core_digest"]
                or candidate["prepare_token_digest"] != token_digest
                or candidate["authority_prepare_record_digest"] != state["authority_prepare_record_digest"]
                or candidate["lock_before_bytes_digest"] != state["lock_before_bytes_digest"]
                or candidate["ledger_before_bytes_digest"] != state["ledger_before_bytes_digest"]
                or candidate["transition_kind"] != state["transition_kind"]
            ):
                raise AuthorityProtocolError("authority final candidate escaped its prepare tuple")
            if state["state"] == "committed":
                if state["candidate_digest"] != candidate["candidate_digest"]:
                    raise AuthorityProtocolError("authority execution commit replay drifted")
                return self._execution_anchor_current_unlocked()
            if self._execution_head != state["expected_previous_head"]:
                raise AuthorityProtocolError("authority execution head advanced unexpectedly")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "execution_anchor_commit",
                    "expected_previous_head": state["expected_previous_head"],
                    "reserved_next_head": state["reserved_next_head"],
                    "core_digest": state["core_digest"],
                    "prepare_token_digest": token_digest,
                    "candidate_digest": candidate["candidate_digest"],
                }
            )
            state["state"] = "committed"
            state["candidate_digest"] = candidate["candidate_digest"]
            self._execution_head = str(state["reserved_next_head"])
            return self._execution_anchor_current_unlocked()

    def _execution_anchor_commit_e4_dual(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> dict[str, object]:
        candidate = _validate_e4_dual_candidate(final_candidate)
        self._bind_e4_task12_packet_digest(candidate["task12_packet_digest"])
        token_digest = _digest(prepare_token.encode("ascii"))
        with self._serialized():
            state = self._execution_tokens.get(token_digest)
            if (
                state is None
                or state.get("record_type") != "stage_d_e4_dual_ledger_prepared_state_v1"
            ):
                raise AuthorityProtocolError("e4 dual-ledger prepare token is unknown")
            canary_aggregate = _digest(_canonical({
                "head_before_bytes_digest": candidate["canary_head_before_bytes_digest"],
                "header_before_bytes_digest": candidate["canary_header_before_bytes_digest"],
                "history_before_bytes_digest": candidate["canary_history_before_bytes_digest"],
                "phase": "canary", "record_type": "stage_d_e4_ledger_before_aggregate_v1",
                "schema_version": 1,
                "snapshot_before_bytes_digest": candidate["canary_snapshot_before_bytes_digest"],
            }))
            screen_aggregate = _digest(_canonical({
                "head_before_bytes_digest": candidate["screen_head_before_bytes_digest"],
                "header_before_bytes_digest": candidate["screen_header_before_bytes_digest"],
                "history_before_bytes_digest": candidate["screen_history_before_bytes_digest"],
                "phase": "screen", "record_type": "stage_d_e4_ledger_before_aggregate_v1",
                "schema_version": 1,
                "snapshot_before_bytes_digest": candidate["screen_snapshot_before_bytes_digest"],
            }))
            active = candidate["final_active_state"]
            reconstructed_core_digest = _digest(
                _canonical(_e4_dual_core_from_candidate(candidate))
            )
            first_reservation_marker_valid = True
            if state["transition_kind"] == "reserve_first_e4_attempt":
                issue = next(
                    (
                        item for item in self._phase_permit_issues.values()
                        if item["record_digest"] == state["issue_event_digest"]
                    ),
                    None,
                )
                if issue is None:
                    first_reservation_marker_valid = False
                else:
                    envelope, envelope_bytes = self._permit_envelope_from_event(issue)
                    signed_body = envelope["signed_body"]
                    marker: dict[str, object] = {
                        "authority_expected_previous_head": state[
                            "expected_previous_head"
                        ],
                        "authority_prepare_record_digest": state[
                            "authority_prepare_record_digest"
                        ],
                        "authority_reserved_next_head": state["reserved_next_head"],
                        "core_digest": state["core_digest"],
                        "first_reservation_intent_digest": state[
                            "first_reservation_intent_digest"
                        ],
                        "issue_event_digest": state["issue_event_digest"],
                        "permit_digest": state["permit_digest"],
                        "permit_envelope_bytes_digest": _digest(envelope_bytes),
                        "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
                        "schema_version": 1,
                        "self_digest": "",
                        "single_use_nonce_digest": _digest(
                            signed_body["single_use_nonce"].encode("ascii")
                        ),
                        "status": "consumed-before-authority-commit",
                    }
                    marker_body = marker.copy()
                    marker_body.pop("self_digest")
                    marker["self_digest"] = _digest(_canonical(marker_body))
                    now = _utc_now().astimezone(timezone.utc).replace(microsecond=0)
                    first_reservation_marker_valid = (
                        set(marker) == _E4_CONSUME_MARKER_FIELDS
                        and state["permit_digest"] == _digest(envelope_bytes)
                        and candidate["permit_envelope_bytes_digest"]
                        == _digest(envelope_bytes)
                        and candidate["final_permit_consume_marker_bytes_digest"]
                        == _digest(_canonical(marker))
                        and active["permit_consume_marker_self_digest"]
                        == marker["self_digest"]
                        and _parse_whole_utc(issue["issued_at_utc"])
                        <= now
                        <= _parse_whole_utc(
                            issue["authorization_binding"]["expires_at_utc"]
                        )
                    )
            if (
                candidate["expected_previous_head"] != state["expected_previous_head"]
                or candidate["reserved_next_head"] != state["reserved_next_head"]
                or candidate["core_digest"] != state["core_digest"]
                or reconstructed_core_digest != state["core_digest"]
                or candidate["prepare_token_digest"] != token_digest
                or candidate["authority_prepare_record_digest"]
                != state["authority_prepare_record_digest"]
                or candidate["lock_before_bytes_digest"] != state["lock_before_bytes_digest"]
                or canary_aggregate != state["canary_ledger_before_aggregate_digest"]
                or screen_aggregate != state["screen_ledger_before_aggregate_digest"]
                or candidate["fixed_root_binding_digest"] != state["fixed_root_binding_digest"]
                or candidate["task12_packet_digest"] != state["task12_packet_digest"]
                or candidate["transition_kind"] != state["transition_kind"]
                or active["transition_kind"] != state["transition_kind"]
                or active["transition_core_digest"] != state["core_digest"]
                or active["previous_external_monotonic_head"] != state["expected_previous_head"]
                or active["current_external_monotonic_head"] != state["reserved_next_head"]
                or active["authority_uid"] != os.getuid()
                or active["lock_after_self_digest"] != candidate["final_lock_self_digest"]
                or active["canary_ledger_head_self_digest"]
                != candidate["final_canary_head_self_digest"]
                or active["canary_ledger_self_digest"]
                != candidate["final_canary_snapshot_self_digest"]
                or active["screen_ledger_head_self_digest"]
                != candidate["final_screen_head_self_digest"]
                or active["screen_ledger_self_digest"]
                != candidate["final_screen_snapshot_self_digest"]
                or first_reservation_marker_valid is not True
            ):
                raise AuthorityProtocolError("e4 dual-ledger candidate escaped prepare")
            previous_candidate = next(
                (
                    item.get("committed_candidate")
                    for item in self._execution_tokens.values()
                    if item.get("state") == "committed"
                    and item.get("candidate_digest")
                    == state.get("previous_committed_candidate_digest")
                ),
                None,
            )
            _validate_e4_dual_unique_successor(
                candidate, previous_candidate=previous_candidate
            )
            if state["transition_kind"] == "initial-release" and (
                candidate["active_state_before_bytes_digest"] is not None
                or candidate["final_screen_header_bytes_digest"]
                != candidate["screen_header_before_bytes_digest"]
                or candidate["final_screen_snapshot_bytes_digest"]
                != candidate["screen_snapshot_before_bytes_digest"]
                or candidate["final_screen_history_bytes_digest"]
                != candidate["screen_history_before_bytes_digest"]
                or candidate["final_screen_head_bytes_digest"]
                != candidate["screen_head_before_bytes_digest"]
            ):
                raise AuthorityProtocolError("e4 dual-ledger initial Screen state drifted")
            if state["state"] == "committed":
                if (
                    state["candidate_digest"] != candidate["candidate_digest"]
                    or state["committed_candidate"] != candidate
                ):
                    raise AuthorityProtocolError("e4 dual-ledger commit replay drifted")
                return {
                    "authority_uid": os.getuid(),
                    "candidate_digest": state["candidate_digest"],
                    "current_external_monotonic_head": state["reserved_next_head"],
                    "previous_external_monotonic_head": state["expected_previous_head"],
                    "publication_status": "committed",
                }
            if self._execution_head != state["expected_previous_head"]:
                raise AuthorityProtocolError("e4 dual-ledger execution head advanced")
            event_body = {
                "authority_prepare_record_digest": state["authority_prepare_record_digest"],
                "canary_ledger_before_aggregate_digest": state["canary_ledger_before_aggregate_digest"],
                "candidate_digest": candidate["candidate_digest"],
                "committed_at_utc": _utc_timestamp(_utc_now()),
                "committed_candidate": candidate,
                "core_digest": state["core_digest"],
                "event": "execution_anchor_commit",
                "expected_previous_head": state["expected_previous_head"],
                "first_reservation_intent_digest": state["first_reservation_intent_digest"],
                "fixed_root_binding_digest": state["fixed_root_binding_digest"],
                "issue_event_digest": state["issue_event_digest"],
                "permit_digest": state["permit_digest"],
                "prepare_token_digest": token_digest,
                "previous_committed_candidate_digest": state["previous_committed_candidate_digest"],
                "record_type": "stage_d_e4_dual_ledger_commit_event_v1",
                "reserved_next_head": state["reserved_next_head"],
                "schema_version": 1,
                "screen_ledger_before_aggregate_digest": state["screen_ledger_before_aggregate_digest"],
                "task12_packet_digest": state["task12_packet_digest"],
                "transition_kind": state["transition_kind"],
            }
            self._append(event_body)
            state["state"] = "committed"
            state["candidate_digest"] = candidate["candidate_digest"]
            state["committed_candidate"] = candidate
            self._execution_head = str(state["reserved_next_head"])
            return {
                "authority_uid": os.getuid(),
                "candidate_digest": candidate["candidate_digest"],
                "current_external_monotonic_head": state["reserved_next_head"],
                "previous_external_monotonic_head": state["expected_previous_head"],
                "publication_status": "committed",
            }

    def prepare(self, binding: bytes) -> str:
        if not isinstance(binding, bytes) or not binding or len(binding) > 64 * 1024:
            raise AuthorityProtocolError("reservation binding is invalid")
        binding_digest = _digest(binding)
        token = self._token(binding)
        token_digest = _digest(token.encode("ascii"))
        with self._serialized():
            state = self._reservations.get(token_digest)
            if state is not None:
                if state["binding_digest"] != binding_digest or state["state"] == "aborted":
                    raise AuthorityProtocolError("reservation binding is not reusable")
                return token
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "prepare",
                    "reservation_token_digest": token_digest,
                    "binding_digest": binding_digest,
                }
            )
            self._reservations[token_digest] = {
                "binding_digest": binding_digest,
                "state": "prepared",
                "payload_digest": None,
                "signature": None,
            }
            return token

    def commit(self, token: str, payload: bytes) -> str:
        if not isinstance(token, str) or not token or not isinstance(payload, bytes) or not payload:
            raise AuthorityProtocolError("commit input is invalid")
        token_digest = _digest(token.encode("ascii"))
        payload_digest = _digest(payload)
        with self._serialized():
            state = self._reservations.get(token_digest)
            if state is None:
                raise AuthorityProtocolError("reservation is unknown")
            if state["state"] == "committed":
                if state["payload_digest"] != payload_digest:
                    raise AuthorityProtocolError("commit payload drifted")
                return str(state["signature"])
            if state["state"] != "prepared":
                raise AuthorityProtocolError("reservation is not committable")
            signature = hmac.new(self._secret, payload, hashlib.sha256).hexdigest()
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "commit",
                    "reservation_token_digest": token_digest,
                    "binding_digest": state["binding_digest"],
                    "payload_digest": payload_digest,
                    "signature": signature,
                }
            )
            state.update(state="committed", payload_digest=payload_digest, signature=signature)
            return signature

    def abort(self, token: str, reason: bytes) -> None:
        if not isinstance(token, str) or not token or not isinstance(reason, bytes) or not reason:
            raise AuthorityProtocolError("abort input is invalid")
        token_digest = _digest(token.encode("ascii"))
        with self._serialized():
            state = self._reservations.get(token_digest)
            if state is None:
                raise AuthorityProtocolError("reservation is unknown")
            if state["state"] == "aborted":
                return
            if state["state"] != "prepared":
                raise AuthorityProtocolError("committed reservation cannot abort")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "abort",
                    "reservation_token_digest": token_digest,
                    "binding_digest": state["binding_digest"],
                    "reason_digest": _digest(reason),
                }
            )
            state["state"] = "aborted"

    def sign(self, payload: bytes) -> str:
        if not isinstance(payload, bytes) or not payload:
            raise AuthorityProtocolError("sign input is invalid")
        return hmac.new(self._secret, payload, hashlib.sha256).hexdigest()

    def _attestation_key(self) -> bytes:
        return hmac.new(
            self._secret, b"ghb-stage-d-attestation-key-v1\0", hashlib.sha256
        ).digest()

    def _attestation_message(
        self,
        body: Mapping[str, object],
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        ledger_head: str,
    ) -> bytes:
        return _ATTESTATION_DOMAIN + _canonical(
            {
                "body": dict(body),
                "challenge": challenge,
                "issued_at_utc": issued_at_utc,
                "expires_at_utc": expires_at_utc,
                "ledger_head": ledger_head,
            }
        )

    def issue_attestation_challenge(self) -> Mapping[str, str]:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        challenge = secrets.token_hex(32)
        issued_at = _utc_timestamp(now)
        expires_at = _utc_timestamp(now + _ATTESTATION_TTL)
        with self._serialized():
            self._attestation_challenges = {
                key: value
                for key, value in self._attestation_challenges.items()
                if datetime.strptime(value["expires_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) > now
            }
            if len(self._attestation_challenges) >= 64:
                oldest = next(iter(self._attestation_challenges))
                self._attestation_challenges.pop(oldest, None)
            ledger_head = self._head_digest_unlocked()
            self._attestation_challenges[challenge] = {
                "issued_at_utc": issued_at,
                "expires_at_utc": expires_at,
                "ledger_head": ledger_head,
            }
        return {
            "challenge": challenge,
            "issued_at_utc": issued_at,
            "expires_at_utc": expires_at,
            "ledger_head": ledger_head,
        }

    def attest(self, payload: bytes, *, challenge: str) -> Mapping[str, str]:
        if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
            raise AuthorityProtocolError("attestation challenge is invalid")
        with self._serialized():
            record = self._attestation_challenges.pop(challenge, None)
            if record is None:
                raise AuthorityProtocolError("attestation challenge is unknown or already used")
            now = datetime.now(timezone.utc)
            expires = datetime.strptime(record["expires_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if now >= expires:
                raise AuthorityProtocolError("attestation challenge has expired")
            if record["ledger_head"] != self._head_digest_unlocked():
                raise AuthorityProtocolError("attestation ledger advanced after challenge")
            body = _attestation_body(
                payload,
                key_id=self.key_id,
                authority_id=self.authority_id,
                algorithm=self.algorithm,
            )
            signature = hmac.new(
                self._attestation_key(),
                self._attestation_message(
                    body,
                    challenge=challenge,
                    issued_at_utc=record["issued_at_utc"],
                    expires_at_utc=record["expires_at_utc"],
                    ledger_head=record["ledger_head"],
                ),
                hashlib.sha256,
            ).hexdigest()
            return {
                "challenge": challenge,
                "issued_at_utc": record["issued_at_utc"],
                "expires_at_utc": record["expires_at_utc"],
                "ledger_head": record["ledger_head"],
                "signature": signature,
                "key_id": self.key_id,
            }

    def verify_attestation(
        self,
        payload: bytes,
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        ledger_head: str,
        signature: str,
    ) -> None:
        if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
            raise AuthorityProtocolError("attestation challenge is invalid")
        if not isinstance(issued_at_utc, str) or not isinstance(expires_at_utc, str):
            raise AuthorityProtocolError("attestation timestamps are invalid")
        if not isinstance(ledger_head, str) or _DIGEST.fullmatch(ledger_head) is None:
            raise AuthorityProtocolError("attestation ledger head is invalid")
        with self._serialized():
            if ledger_head != self._head_digest_unlocked():
                raise AuthorityProtocolError("attestation ledger head is stale")
        if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
            raise AuthorityProtocolError("attestation signature is invalid")
        body = _attestation_body(
            payload,
            key_id=self.key_id,
            authority_id=self.authority_id,
            algorithm=self.algorithm,
        )
        expected = hmac.new(
            self._attestation_key(),
            self._attestation_message(
                body,
                challenge=challenge,
                issued_at_utc=issued_at_utc,
                expires_at_utc=expires_at_utc,
                ledger_head=ledger_head,
            ),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise AuthorityProtocolError("attestation signature is invalid")

    def verify(self, payload: bytes, signature: str) -> None:
        expected = self.sign(payload)
        if not isinstance(signature, str) or not hmac.compare_digest(expected, signature):
            raise AuthorityProtocolError("signature is invalid")

    def probe(self) -> Mapping[str, object]:
        return {
            "ready": True,
            "append_only": True,
            "authority_id": self.authority_id,
            "algorithm": self.algorithm,
            "key_id": self.key_id,
            "ledger_head": self.head_digest,
        }


class CompletionAuthorityServer:
    """Newline-delimited JSON server for a service-owned ledger."""

    def __init__(
        self,
        socket_path: Path,
        ledger: CompletionAuthorityLedger,
        *,
        client_uid: int | None = None,
        client_gid: int | None = None,
    ) -> None:
        self.socket_path = Path(socket_path)
        self.ledger = ledger
        if not isinstance(client_uid, int) or client_uid < 0:
            raise AuthorityProtocolError("completion authority client UID pin is required")
        if not isinstance(client_gid, int) or client_gid < 0:
            raise AuthorityProtocolError("completion authority client GID pin is required")
        if client_uid == os.getuid():
            raise AuthorityProtocolError("completion authority client must be a different UID")
        self.client_uid = client_uid
        self.client_gid = client_gid
        self._server: socket.socket | None = None
        self._stop = threading.Event()

    def _validate_peer(self, connection: socket.socket) -> None:
        if not hasattr(socket, "SO_PEERCRED"):
            raise AuthorityProtocolError("peer credentials are unavailable")
        try:
            raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        except OSError as error:
            raise AuthorityProtocolError("peer credentials could not be read") from error
        if len(raw) < 12:
            raise AuthorityProtocolError("peer credentials are invalid")
        uid = int.from_bytes(raw[4:8], "little")
        gid = int.from_bytes(raw[8:12], "little")
        if uid != self.client_uid or gid != self.client_gid:
            raise AuthorityProtocolError("peer is not the pinned completion authority client")
        if uid == os.getuid():
            raise AuthorityProtocolError("same-uid completion authority client is not allowed")

    def _response(self, **body: object) -> bytes:
        value = {
            "status": "ok",
            "authority_id": self.ledger.authority_id,
            "algorithm": self.ledger.algorithm,
            "key_id": self.ledger.key_id,
            "ledger_head": self.ledger.head_digest,
            **body,
        }
        return _canonical(value) + b"\n"

    def _handle(self, connection: socket.socket) -> None:
        self._validate_peer(connection)
        data = b""
        while len(data) <= 64 * 1024:
            chunk = connection.recv(4096)
            if not chunk:
                break
            data += chunk
            if b"\n" in data:
                break
        request = json.loads(data.splitlines()[0].decode("utf-8"))
        if not isinstance(request, Mapping):
            raise AuthorityProtocolError("request protocol is invalid")
        operation = request.get("operation")
        if request.get("protocol") == _E4_PERMIT_PROTOCOL and operation in {
            "issue_e4_phase_permit", "verify_e4_phase_permit",
            "verify_e4_first_reservation_history",
            "prepare_e4_first_reservation", "commit_e4_first_reservation",
        }:
            if operation in {
                "prepare_e4_first_reservation", "commit_e4_first_reservation"
            }:
                raise AuthorityProtocolError(
                    "historical e4 first-reservation mutation is disabled"
                )
            if operation == "issue_e4_phase_permit":
                result = self.ledger.issue_e4_phase_permit(request)
            elif operation == "verify_e4_phase_permit":
                result = self.ledger.verify_e4_phase_permit(request)
            else:
                result = self.ledger.verify_e4_first_reservation_history(request)
            connection.sendall(_canonical(result) + b"\n")
            return
        if request.get("protocol") != "ghb-completion-authority-v1":
            raise AuthorityProtocolError("request protocol is invalid")
        if operation == "probe":
            result = self.ledger.probe()
        elif operation == "attestation_challenge":
            result = self.ledger.issue_attestation_challenge()
        elif operation == "prepare":
            result = {"reservation_token": self.ledger.prepare(base64.b64decode(request["binding"]))}
        elif operation == "commit":
            result = {"signature": self.ledger.commit(request["reservation_token"], base64.b64decode(request["payload"]))}
        elif operation == "abort":
            self.ledger.abort(request["reservation_token"], base64.b64decode(request["reason"]))
            result = {}
        elif operation == "verify":
            self.ledger.verify(base64.b64decode(request["payload"]), request["signature"])
            result = {}
        elif operation == "attest":
            payload = base64.b64decode(request["payload"])
            result = dict(
                self.ledger.attest(payload, challenge=request["challenge"])
            )
        elif operation == "verify_attestation":
            self.ledger.verify_attestation(
                base64.b64decode(request["payload"]),
                challenge=request["challenge"],
                issued_at_utc=request["issued_at_utc"],
                expires_at_utc=request["expires_at_utc"],
                ledger_head=request["attestation_ledger_head"],
                signature=request["signature"],
            )
            result = {"attestation_ledger_head": request["attestation_ledger_head"]}
        elif operation == "execution_anchor_current":
            if set(request) != {"protocol", "operation"}:
                raise AuthorityProtocolError("execution anchor current fields are not closed")
            result = self.ledger.execution_anchor_current()
        elif operation == "execution_anchor_prepare":
            if set(request) != {
                "protocol", "operation", "expected_previous_head", "proposed_after_core"
            }:
                raise AuthorityProtocolError("execution anchor prepare fields are not closed")
            result = self.ledger.execution_anchor_prepare(
                request["expected_previous_head"], request["proposed_after_core"]
            )
        elif operation == "execution_anchor_commit":
            if set(request) != {"protocol", "operation", "prepare_token", "final_candidate"}:
                raise AuthorityProtocolError("execution anchor commit fields are not closed")
            result = self.ledger.execution_anchor_commit(
                request["prepare_token"], request["final_candidate"]
            )
        elif operation == "dual_ledger_handoff_prepare":
            if set(request) != {
                "protocol", "operation", "expected_previous_head", "proposed_core"
            }:
                raise AuthorityProtocolError("dual-ledger handoff prepare fields are not closed")
            result = self.ledger.dual_ledger_handoff_prepare(
                request["expected_previous_head"], request["proposed_core"]
            )
        elif operation == "dual_ledger_handoff_commit":
            if set(request) != {"protocol", "operation", "prepare_token", "final_candidate"}:
                raise AuthorityProtocolError("dual-ledger handoff commit fields are not closed")
            result = self.ledger.dual_ledger_handoff_commit(
                request["prepare_token"], request["final_candidate"]
            )
        else:
            raise AuthorityProtocolError("authority operation is invalid")
        connection.sendall(self._response(**dict(result)))

    def serve_forever(self) -> None:
        parent = self.socket_path.parent
        parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if parent.is_symlink() or not parent.is_dir():
            raise AuthorityProtocolError("completion authority socket parent is unsafe")
        parent_info = parent.stat()
        if parent_info.st_uid != os.getuid() or stat.S_IMODE(parent_info.st_mode) & 0o022:
            raise AuthorityProtocolError("completion authority socket parent is not service-owned")
        if parent_info.st_gid != self.client_gid:
            try:
                os.chown(parent, -1, self.client_gid)
            except OSError as error:
                raise AuthorityProtocolError("completion authority socket parent group is not pinned") from error
        os.chmod(parent, 0o750)
        if self.socket_path.exists():
            self.socket_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(self.socket_path))
        try:
            os.chown(self.socket_path, -1, self.client_gid)
        except OSError as error:
            server.close()
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass
            raise AuthorityProtocolError("completion authority socket group is not pinned") from error
        os.chmod(self.socket_path, 0o660)
        server.listen(16)
        server.settimeout(0.2)
        self._server = server
        try:
            while not self._stop.is_set():
                try:
                    connection, _ = server.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    raise
                with connection:
                    try:
                        self._handle(connection)
                    except Exception as error:
                        connection.sendall(_canonical({"status": "error", "error": type(error).__name__}) + b"\n")
        finally:
            server.close()
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass

    def shutdown(self) -> None:
        self._stop.set()
        if self._server is not None:
            self._server.close()


__all__ = ["AuthorityProtocolError", "CompletionAuthorityLedger", "CompletionAuthorityServer", "validate_e4_dual_ledger_handoff_binding"]


_DEFAULT_AUTHORITY_TASK12_PACKET_DIGEST = Path(
    "/etc/ghb-stage-d/completion-authority.task12-packet-digest"
)


def _read_approved_task12_packet_digest() -> str:
    path = Path(_DEFAULT_AUTHORITY_TASK12_PACKET_DIGEST)
    if not path.is_absolute() or not hasattr(os, "O_NOFOLLOW"):
        raise AuthorityProtocolError("approved Task12 packet pin path is unsafe")
    try:
        cursor = path.parent
        while True:
            parent = os.lstat(cursor)
            if (
                not stat.S_ISDIR(parent.st_mode)
                or stat.S_ISLNK(parent.st_mode)
                or parent.st_uid != 0
                or parent.st_gid != 0
                or stat.S_IMODE(parent.st_mode) & 0o022
            ):
                raise OSError
            if cursor == cursor.parent:
                break
            cursor = cursor.parent
        named = os.lstat(path)
        if (
            not stat.S_ISREG(named.st_mode)
            or stat.S_ISLNK(named.st_mode)
            or named.st_uid != 0
            or named.st_gid != 0
            or stat.S_IMODE(named.st_mode) != 0o444
            or named.st_nlink != 1
            or named.st_size != 72
        ):
            raise OSError
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            held = os.fstat(fd)
            identity = lambda item: (
                item.st_dev,
                item.st_ino,
                item.st_mode,
                item.st_uid,
                item.st_gid,
                item.st_nlink,
                item.st_size,
            )
            if identity(held) != identity(named):
                raise OSError
            raw = os.read(fd, 73)
            if identity(os.fstat(fd)) != identity(named):
                raise OSError
        finally:
            os.close(fd)
    except OSError as error:
        raise AuthorityProtocolError(
            "approved Task12 packet pin is unavailable or unsafe"
        ) from error
    if (
        len(raw) != 72
        or not raw.endswith(b"\n")
        or raw.count(b"\n") != 1
    ):
        raise AuthorityProtocolError("approved Task12 packet pin bytes are invalid")
    try:
        value = raw[:-1].decode("ascii")
    except UnicodeDecodeError as error:
        raise AuthorityProtocolError("approved Task12 packet pin bytes are invalid") from error
    _require_digest(value, "approved Task12 packet digest")
    return value


def _service_main() -> int:
    parser = argparse.ArgumentParser(description="Run the external GHB completion authority")
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--secret-file", required=True, type=Path)
    parser.add_argument("--client-uid", required=True, type=int)
    parser.add_argument("--client-gid", required=True, type=int)
    args = parser.parse_args()
    secret_path = args.secret_file
    if secret_path.is_symlink() or not secret_path.is_file():
        raise SystemExit("secret file is missing or unsafe")
    info = secret_path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise SystemExit("secret file must be service-owned and private")
    secret = secret_path.read_bytes()
    server = CompletionAuthorityServer(
        args.socket,
        CompletionAuthorityLedger(
            args.ledger,
            secret=secret,
            approved_task12_packet_digest=_read_approved_task12_packet_digest(),
        ),
        client_uid=args.client_uid,
        client_gid=args.client_gid,
    )
    server.serve_forever()
    return 0


if __name__ == "__main__":  # pragma: no cover - deployment entry point
    raise SystemExit(_service_main())
