"""Contract and zero-model probe for the external Completion Authority.

This module deliberately does not start, install, or emulate the Authority.
It consumes an operator-owned socket and reports whether the externally
deployed service has produced the required non-secret evidence.  A missing
service or an incomplete rejection matrix is always ``blocked``.
"""

from __future__ import annotations

import hashlib
import base64
import fcntl
import json
import os
import re
import secrets
import stat
import socket
import subprocess
import unicodedata
from contextvars import ContextVar
from dataclasses import FrozenInstanceError, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Mapping
from types import MappingProxyType

from .generation_termination import (
    ExternalCompletionAuthority,
    GenerationTerminationError,
    get_completion_authority,
    _external_authority_socket_identity,
    _validate_external_authority_socket,
    _validate_connected_peer,
)
from .completion_authority_service import CompletionAuthorityLedger


class AuthorityDeploymentError(ValueError):
    """Deployment contract or evidence is malformed."""


def _freeze_phase_permit_json(value: object) -> object:
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("E4PhasePermit snapshot is not exact JSON")
        return MappingProxyType(
            {key: _freeze_phase_permit_json(item) for key, item in value.items()}
        )
    if type(value) is list:
        return tuple(_freeze_phase_permit_json(item) for item in value)
    if value is None or type(value) in {str, int, bool}:
        return value
    raise TypeError("E4PhasePermit snapshot is not exact JSON")


def _build_e4_phase_permit_type():
    construction_capability = object()

    class E4PhasePermit:
        """Sealed, read-only result of the fixed e4 permit verifier."""

        __slots__ = ("_canonical_envelope_bytes", "_permit_digest", "_snapshot")

        def __init_subclass__(cls, **_kwargs: object) -> None:
            raise TypeError("E4PhasePermit cannot be subclassed")

        def __init__(self, canonical_envelope_bytes: bytes, permit_digest: str,
                     snapshot: Mapping[str, object], capability: object) -> None:
            if (
                capability is not construction_capability
                or type(canonical_envelope_bytes) is not bytes
                or type(permit_digest) is not str
                or _DIGEST.fullmatch(permit_digest) is None
                or type(snapshot) is not dict
                or set(snapshot) != {"response", "envelope"}
                or type(snapshot["response"]) is not dict
                or type(snapshot["envelope"]) is not dict
            ):
                raise TypeError("E4PhasePermit construction is sealed")
            object.__setattr__(self, "_canonical_envelope_bytes", canonical_envelope_bytes)
            object.__setattr__(self, "_permit_digest", permit_digest)
            object.__setattr__(
                self,
                "_snapshot",
                MappingProxyType(
                    {
                        "response": _freeze_phase_permit_json(snapshot["response"]),
                        "envelope": _freeze_phase_permit_json(snapshot["envelope"]),
                    }
                ),
            )

        def __setattr__(self, _name: str, _value: object) -> None:
            raise FrozenInstanceError("E4PhasePermit is frozen")

    def construct(canonical_envelope_bytes: bytes, permit_digest: str,
                  snapshot: dict[str, object]) -> E4PhasePermit:
        return E4PhasePermit(canonical_envelope_bytes, permit_digest, snapshot, construction_capability)

    return E4PhasePermit, construct


E4PhasePermit, _construct_e4_phase_permit = _build_e4_phase_permit_type()
del _build_e4_phase_permit_type


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_IDENTITY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_CONTRACT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "authority_id",
        "algorithm",
        "socket_path",
        "ledger_path",
        "key_id_path",
        "service_uid_path",
        "service_gid_path",
        "client_uid_path",
        "client_gid_path",
        "socket_gid_path",
        "service_uid",
        "service_gid",
        "client_uid",
        "client_gid",
        "socket_access_gid",
        "socket_mode",
        "key_id",
        "ledger_record_type",
        "digest",
    }
)
_REJECTION_CASES = (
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
)
_REQUIRED_STEPS = ("probe", "prepare_commit_verify", "prepare_abort", "restart_replay")
_LEAF_FIELDS = frozenset(
    {"record_type", "name", "outcome", "source", "evidence", "evidence_digest", "digest"}
)
_LEAF_RECORD_TYPE = "stage-d-authority-observation-leaf-v1"
_LEAF_OUTCOMES = frozenset({"pass", "blocked", "not_observed"})
_LEAF_SOURCES = frozenset({"live-authority", "operator-observed"})
_RAW_FACT_RECORD_TYPE = "stage-d-authority-raw-fact-v1"
_ATTESTATION_RECORD_TYPE = "stage-d-authority-attestation-v1"
_ATTESTATION_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
        "issued_at_utc", "expires_at_utc", "ledger_head", "challenge", "signature",
    }
)
_ATTESTATION_BODY_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
    }
)
_EVIDENCE_FIELDS = frozenset(
    {
        "kind", "observed", "execution_id", "captured_by", "fact_record_type",
        "facts", "fact_digest", "raw_fact_path", "raw_fact_digest",
    }
)
_DEPLOYMENT_EVIDENCE_FIELDS = frozenset(
    {
        "record_type",
        "status",
        "observed_external_process",
        "contract_digest",
        "steps",
        "rejection_matrix",
        "provider_calls",
        "credentials_read",
        "redaction_status",
        "operator_observation_digest",
        "operator_attestation",
        "digest",
    }
)
_CAPTURED_BY = frozenset({"authority-probe-host", "operator-verifier"})
_FACT_KEYS = {
    "probe": frozenset(
        {
            "socket_uid", "socket_gid", "socket_mode", "peer_uid", "peer_gid",
            "client_uid", "client_gid", "pid", "exit_code", "request_count",
        }
    ),
    "prepare_commit_verify": frozenset(
        {
            "prepare_request_digest", "commit_request_digest", "verify_request_digest",
            "ledger_before_digest", "ledger_after_digest", "signature_verified",
        }
    ),
    "prepare_abort": frozenset(
        {
            "prepare_request_digest", "abort_request_digest",
            "ledger_before_digest", "ledger_after_digest", "aborted",
        }
    ),
    "restart_replay": frozenset(
        {"restart_instance_id", "ledger_before_digest", "ledger_after_digest", "replay_rejected", "exit_code"}
    ),
}
_REJECTION_FACT_KEYS = frozenset(
    {"case", "request_digest", "reason_code", "attempted", "accepted"}
)
_EXECUTION_STATE_RECORD_TYPE = "stage_d_authority_execution_state_v1"
_EXECUTION_STATE_FIELDS = frozenset(
    {
        "record_type", "schema_version", "experiment_generation", "runtime_commit",
        "source_digest", "runtime_digest", "lock_before_revision",
        "lock_before_self_digest", "lock_after_revision", "lock_after_self_digest",
        "schedule_digest", "ledger_header_digest", "authority_uid",
        "ledger_before_revision", "ledger_before_self_digest", "ledger_after_revision",
        "ledger_after_self_digest", "attempt_ordinal", "permit_digest",
        "evidence_root_digest", "receipt_digest", "previous_external_monotonic_head",
        "current_external_monotonic_head", "transition_kind", "state_revision",
        "publication_status", "test_only", "self_digest",
    }
)
_EXECUTION_TRANSITIONS = frozenset(
    {
        "initial-release", "reserve_attempt", "mark_invocation_started", "commit_attempt",
        "close_execution_phase", "recover_orphan_attempt", "open_execution_phase",
    }
)
_PRODUCTION_BINDING_FIELDS = frozenset(
    {"experiment_generation", "runtime_commit", "source_digest", "runtime_digest", "schedule_digest", "ledger_header_digest"}
)
_E4_EXECUTION_STATE_V2_FIELDS = frozenset(
    {
        "attempt_ordinal", "authority_uid", "canary_conservative_model_call_count",
        "canary_finalized", "canary_ledger_head_self_digest",
        "canary_ledger_header_digest", "canary_ledger_revision",
        "canary_ledger_self_digest", "canary_model_call_cap", "canary_phase_state",
        "canary_schedule_digest", "current_external_monotonic_head",
        "evidence_root_digest", "experiment_generation",
        "first_reservation_intent_digest", "generation_call_count_before_phase",
        "generation_model_call_cap", "issue_event_digest", "lock_after_revision",
        "lock_after_self_digest", "lock_before_revision", "lock_before_self_digest",
        "permit_consume_marker_self_digest", "permit_digest",
        "previous_external_monotonic_head", "publication_status", "receipt_digest",
        "record_type", "runtime_commit", "runtime_digest", "schema_version",
        "screen_conservative_model_call_count", "screen_ledger_head_self_digest",
        "screen_ledger_header_digest", "screen_ledger_revision",
        "screen_ledger_self_digest", "screen_model_call_cap", "screen_phase_state",
        "screen_schedule_digest", "selected_phase", "self_digest", "source_digest",
        "state_revision", "test_only", "transition_core_digest", "transition_kind",
    }
)
_E4_EXECUTION_STATE_V2_BINDING_FIELDS = _E4_EXECUTION_STATE_V2_FIELDS - {
    "record_type", "schema_version", "self_digest"
}
_E4_DUAL_TRANSITIONS = frozenset(
    {
        "initial-release", "reserve_first_e4_attempt", "reserve_attempt",
        "mark_invocation_started", "commit_attempt", "recover_orphan_attempt",
        "close_execution_phase", "handoff_canary_to_screen", "open_execution_phase",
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
_E4_PENDING_LEDGER_AFTER: ContextVar[object] = ContextVar(
    "e4_pending_ledger_after", default=None
)


def _require_exact_execution_tree(value: object) -> None:
    if value is None or type(value) in {int, bool}:
        return
    if type(value) is str:
        if unicodedata.normalize("NFC", value) != value:
            raise AuthorityDeploymentError("authority execution state contains non-NFC text")
        return
    if type(value) is list:
        for item in value:
            _require_exact_execution_tree(item)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for item in value.values():
            _require_exact_execution_tree(item)
        return
    raise AuthorityDeploymentError("authority execution state contains a non-canonical value")


def _execution_state_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return _digest(_canonical(body))


def _validate_execution_state(
    value: object,
    *,
    expected_binding: Mapping[str, object],
    allow_test_only: bool,
) -> dict[str, object]:
    _require_exact_execution_tree(value)
    _require_exact_execution_tree(expected_binding)
    if type(value) is not dict or set(value) != _EXECUTION_STATE_FIELDS:
        raise AuthorityDeploymentError("authority execution state fields are not closed")
    if type(expected_binding) is not dict:
        raise AuthorityDeploymentError("authority execution expected binding is invalid")
    state = value.copy()
    if set(expected_binding) - _EXECUTION_STATE_FIELDS:
        raise AuthorityDeploymentError("authority execution expected binding fields are not closed")
    if any(state.get(key) != item for key, item in expected_binding.items()):
        raise AuthorityDeploymentError("authority execution state binding drifted")
    if (
        state["record_type"] != _EXECUTION_STATE_RECORD_TYPE
        or state["schema_version"] != 1
        or state["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or type(state["runtime_commit"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", state["runtime_commit"]) is None
        or state["transition_kind"] not in _EXECUTION_TRANSITIONS
        or state["publication_status"] != "committed"
        or type(state["test_only"]) is not bool
        or (state["test_only"] is True and not allow_test_only)
        or type(state["authority_uid"]) is not int
        or state["authority_uid"] < 0
        or state["authority_uid"] == os.getuid()
    ):
        raise AuthorityDeploymentError("authority execution state is invalid")
    for field in (
        "source_digest", "runtime_digest", "lock_before_self_digest",
        "lock_after_self_digest", "schedule_digest", "ledger_header_digest",
        "ledger_before_self_digest", "ledger_after_self_digest",
        "previous_external_monotonic_head", "current_external_monotonic_head", "self_digest",
    ):
        if type(state[field]) is not str or _DIGEST.fullmatch(state[field]) is None:
            raise AuthorityDeploymentError("authority execution state digest is invalid")
    for field in (
        "lock_before_revision", "lock_after_revision", "ledger_before_revision",
        "ledger_after_revision", "state_revision",
    ):
        if type(state[field]) is not int or state[field] < 1:
            raise AuthorityDeploymentError("authority execution state revision is invalid")
    if (
        state["lock_after_revision"] != state["lock_before_revision"] + 1
        or state["ledger_after_revision"] != state["ledger_before_revision"] + 1
        or state["current_external_monotonic_head"] == state["previous_external_monotonic_head"]
    ):
        raise AuthorityDeploymentError("authority execution state transition is not monotonic")
    kind = str(state["transition_kind"])
    optional = (state["permit_digest"], state["evidence_root_digest"], state["receipt_digest"])
    if kind in {"initial-release", "close_execution_phase", "open_execution_phase"}:
        if state["attempt_ordinal"] is not None or any(item is not None for item in optional):
            raise AuthorityDeploymentError("authority execution nullable fields drifted")
    else:
        if type(state["attempt_ordinal"]) is not int or state["attempt_ordinal"] < 1:
            raise AuthorityDeploymentError("authority execution attempt ordinal is invalid")
        required = optional[:2]
        if any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in required):
            raise AuthorityDeploymentError("authority execution attempt binding is invalid")
        if kind == "commit_attempt" and optional[2] is not None and (
            type(optional[2]) is not str or _DIGEST.fullmatch(optional[2]) is None
        ):
            raise AuthorityDeploymentError("authority execution receipt digest is invalid")
        if kind != "commit_attempt" and optional[2] is not None:
            raise AuthorityDeploymentError("authority execution receipt is premature")
    if state["self_digest"] != _execution_state_digest(state):
        raise AuthorityDeploymentError("authority execution state self digest is invalid")
    return state


def build_authority_execution_state_candidate(
    binding: Mapping[str, object],
) -> dict[str, object]:
    """Purely construct one closed, self-digested active execution state."""

    _require_exact_execution_tree(binding)
    if type(binding) is not dict or set(binding) != _EXECUTION_STATE_FIELDS - {
        "record_type", "schema_version", "self_digest"
    }:
        raise AuthorityDeploymentError("authority execution binding fields are not closed")
    state = {
        "record_type": _EXECUTION_STATE_RECORD_TYPE,
        "schema_version": 1,
        **binding,
        "self_digest": "",
    }
    state["self_digest"] = _execution_state_digest(state)
    return _validate_execution_state(state, expected_binding=binding, allow_test_only=False)


def validate_authority_execution_state(
    value: object, *, expected_binding: Mapping[str, object]
) -> dict[str, object]:
    """Validate a production active state; test-only records are always denied."""

    return _validate_execution_state(value, expected_binding=expected_binding, allow_test_only=False)


def build_e4_authority_execution_state_v2(
    *, binding: Mapping[str, object]
) -> dict[str, object]:
    """Build the full closed dual-ledger active-state v2 candidate."""

    _require_exact_execution_tree(binding)
    if type(binding) is not dict or set(binding) != _E4_EXECUTION_STATE_V2_BINDING_FIELDS:
        raise AuthorityDeploymentError("e4 authority execution state binding is invalid")
    state: dict[str, object] = {
        "record_type": "stage_d_authority_execution_state_v2",
        "schema_version": 2,
        **binding,
        "self_digest": "",
    }
    state["self_digest"] = _execution_state_digest(state)
    return validate_e4_authority_execution_state_v2(
        state, expected_binding=binding
    )


def validate_e4_authority_execution_state_v2(
    value: object, *, expected_binding: Mapping[str, object]
) -> dict[str, object]:
    """Validate the exact 46-field dual-ledger active-state v2 candidate."""

    _require_exact_execution_tree(value)
    _require_exact_execution_tree(expected_binding)
    if (
        type(value) is not dict
        or set(value) != _E4_EXECUTION_STATE_V2_FIELDS
        or type(expected_binding) is not dict
        or set(expected_binding) != _E4_EXECUTION_STATE_V2_BINDING_FIELDS
    ):
        raise AuthorityDeploymentError("e4 authority execution state fields are not closed")
    state = value.copy()
    if any(state[key] != item for key, item in expected_binding.items()):
        raise AuthorityDeploymentError("e4 authority execution state binding drifted")
    if (
        state["record_type"] != "stage_d_authority_execution_state_v2"
        or state["schema_version"] != 2
        or state["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or type(state["runtime_commit"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", state["runtime_commit"]) is None
        or state["selected_phase"] not in {"canary", "screen"}
        or state["canary_phase_state"] not in {"unopened", "open", "closed"}
        or state["screen_phase_state"] not in {"unopened", "open", "closed"}
        or state["publication_status"] != "committed"
        or state["transition_kind"] not in _E4_DUAL_TRANSITIONS
        or type(state["canary_finalized"]) is not bool
        or type(state["test_only"]) is not bool
    ):
        raise AuthorityDeploymentError("e4 authority execution state is invalid")
    for field in (
        "canary_ledger_head_self_digest", "canary_ledger_header_digest",
        "canary_ledger_self_digest", "canary_schedule_digest",
        "current_external_monotonic_head", "lock_after_self_digest",
        "lock_before_self_digest", "previous_external_monotonic_head", "runtime_digest",
        "screen_ledger_head_self_digest", "screen_ledger_header_digest",
        "screen_ledger_self_digest", "screen_schedule_digest", "self_digest",
        "source_digest", "transition_core_digest",
    ):
        if type(state[field]) is not str or _DIGEST.fullmatch(state[field]) is None:
            raise AuthorityDeploymentError("e4 authority execution state digest is invalid")
    for field in (
        "evidence_root_digest", "first_reservation_intent_digest", "issue_event_digest",
        "permit_consume_marker_self_digest", "permit_digest", "receipt_digest",
    ):
        if state[field] is not None and (
            type(state[field]) is not str or _DIGEST.fullmatch(state[field]) is None
        ):
            raise AuthorityDeploymentError("e4 authority execution nullable digest is invalid")
    for field in (
        "authority_uid", "canary_conservative_model_call_count", "canary_ledger_revision",
        "canary_model_call_cap", "generation_call_count_before_phase",
        "generation_model_call_cap", "lock_after_revision", "lock_before_revision",
        "screen_conservative_model_call_count", "screen_ledger_revision",
        "screen_model_call_cap", "state_revision",
    ):
        if type(state[field]) is not int or state[field] < 0:
            raise AuthorityDeploymentError("e4 authority execution integer is invalid")
    if state["attempt_ordinal"] is not None and (
        type(state["attempt_ordinal"]) is not int or state["attempt_ordinal"] < 1
    ):
        raise AuthorityDeploymentError("e4 authority execution attempt ordinal is invalid")
    if (
        state["lock_after_revision"] < 1
        or state["canary_ledger_revision"] < 1
        or state["screen_ledger_revision"] < 1
        or state["state_revision"] < 1
        or state["lock_after_revision"] != state["state_revision"]
        or state["canary_model_call_cap"] != 1
        or state["screen_model_call_cap"] != 40
        or state["generation_model_call_cap"] != 41
        or state["canary_conservative_model_call_count"] > 1
        or state["screen_conservative_model_call_count"] > 40
        or state["canary_conservative_model_call_count"]
        + state["screen_conservative_model_call_count"] > 41
    ):
        raise AuthorityDeploymentError("e4 authority execution relationship is invalid")
    if state["transition_kind"] == "initial-release" and (
        state["selected_phase"] != "canary"
        or state["canary_phase_state"] != "open"
        or state["screen_phase_state"] != "unopened"
        or state["canary_finalized"] is not False
        or state["canary_conservative_model_call_count"] != 0
        or state["screen_conservative_model_call_count"] != 0
        or state["generation_call_count_before_phase"] != 0
        or state["attempt_ordinal"] is not None
        or any(state[field] is not None for field in (
            "evidence_root_digest", "first_reservation_intent_digest", "issue_event_digest",
            "permit_consume_marker_self_digest", "permit_digest", "receipt_digest",
        ))
    ):
        raise AuthorityDeploymentError("e4 initial release state is invalid")
    if state["self_digest"] != _execution_state_digest(state):
        raise AuthorityDeploymentError("e4 authority execution state self digest is invalid")
    return state


def _sealed_e4_phase_permit(
    response: object, _constructor: Callable[..., E4PhasePermit] = _construct_e4_phase_permit
) -> E4PhasePermit:
    allowed_response_fields = (
        frozenset(
            {
            "algorithm", "authority_current_head", "authority_id", "canonical_envelope",
            "issue_event_digest", "key_id", "ledger_head", "permit_digest", "status",
            }
        ),
        frozenset(
            {
            "algorithm", "authority_current_head", "authority_id", "issue_event_digest",
            "canonical_envelope", "key_id", "ledger_head", "permit_digest", "status", "verified",
            }
        ),
    )
    if type(response) is not dict or frozenset(response) not in allowed_response_fields:
        raise AuthorityDeploymentError("e4 phase permit Authority response is invalid")
    value = response.copy()
    canonical = value.get("canonical_envelope")
    if type(canonical) is str:
        try:
            envelope_bytes = base64.b64decode(canonical, validate=True)
            envelope = json.loads(envelope_bytes.decode("utf-8"))
        except (ValueError, UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityDeploymentError("e4 phase permit envelope is invalid") from error
    else:
        raise AuthorityDeploymentError("verified e4 phase permit response lacks envelope")
    permit_digest = value.get("permit_digest")
    if (
        type(envelope) is not dict
        or _canonical(envelope) != envelope_bytes
        or type(permit_digest) is not str
        or permit_digest != _digest(envelope_bytes)
        or envelope.get("issue_event_digest") != value.get("issue_event_digest")
        or envelope.get("algorithm") != value.get("algorithm")
        or envelope.get("key_id") != value.get("key_id")
        or envelope.get("signer_identity") != value.get("authority_id")
    ):
        raise AuthorityDeploymentError("e4 phase permit Authority response drifted")
    return _constructor(envelope_bytes, permit_digest, {"response": value, "envelope": envelope})


def _verify_e4_first_reservation_history_for_test(
    *, canonical_candidate: bytes, canonical_envelope: bytes, canonical_journal: bytes,
    authority: object, allow_test_seam: object,
) -> dict[str, object]:
    if (
        allow_test_seam is not True or type(authority) is not _TestCompletionAuthority
        or any(type(item) is not bytes for item in (canonical_candidate, canonical_envelope, canonical_journal))
    ):
        raise AuthorityDeploymentError("e4 first reservation history test seam is invalid")
    return dict(authority.verify_e4_first_reservation_history({
        "canonical_candidate": base64.b64encode(canonical_candidate).decode("ascii"),
        "canonical_envelope": base64.b64encode(canonical_envelope).decode("ascii"),
        "canonical_journal": base64.b64encode(canonical_journal).decode("ascii"),
        "operation": "verify_e4_first_reservation_history",
        "protocol": "stage-d-e4-phase-permit-wire-v1",
    }))


def _fixed_e4_authority_request(
    authority: ExternalCompletionAuthority, request: dict[str, object]
) -> dict[str, object]:
    """Send one exact e4 wire request through the already pinned Authority."""

    if type(authority) is not ExternalCompletionAuthority:
        raise AuthorityDeploymentError("fixed external Authority is unavailable")
    payload = _canonical(request) + b"\n"
    chunks: list[bytes] = []
    try:
        validated = _validate_external_authority_socket(
            authority.path,
            expected_uid=authority.expected_service_uid,
            expected_gid=authority.expected_service_gid,
            expected_socket_gid=authority.expected_socket_gid,
            return_snapshot=True,
        )
        if type(validated) is not tuple or len(validated) != 2:
            raise AuthorityDeploymentError(
                "fixed external Authority snapshot is unavailable"
            )
        validated_path, before = validated
        if _external_authority_socket_identity(os.lstat(validated_path)) != before:
            raise AuthorityDeploymentError("fixed external Authority endpoint changed")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(authority.timeout_seconds)
            client.connect(str(validated_path))
            after = _external_authority_socket_identity(os.lstat(validated_path))
            if before != after:
                raise AuthorityDeploymentError("fixed external Authority endpoint changed")
            _validate_connected_peer(
                client,
                expected_uid=authority.expected_service_uid,
                expected_gid=authority.expected_service_gid,
            )
            client.sendall(payload)
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
                if b"\n" in chunk or sum(map(len, chunks)) > 131072:
                    break
    except (OSError, GenerationTerminationError) as error:
        raise AuthorityDeploymentError("fixed external Authority request failed") from error
    try:
        response = json.loads(b"".join(chunks).splitlines()[0].decode("utf-8"))
    except (IndexError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("fixed external Authority response is invalid") from error
    if type(response) is not dict:
        raise AuthorityDeploymentError("fixed external Authority response is invalid")
    return response


def _build_e4_permit_entrypoints(
    seal_response: Callable[[object], E4PhasePermit],
):
    def issue(
        *, authority_contract_digest: str, authority_current_head: str,
        authorization_phase: str, authorization_record_digest: str,
        expires_at_utc: str, experiment_generation: str,
        host_binding_digest: str, ledger_header_digest: str, schedule_digest: str,
    ) -> E4PhasePermit:
        authority = get_completion_authority()
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("fixed external Authority is unavailable")
        response = _fixed_e4_authority_request(authority, {
            "authority_contract_digest": authority_contract_digest,
            "authority_current_head": authority_current_head,
            "authorization_phase": authorization_phase,
            "authorization_record_digest": authorization_record_digest,
            "expires_at_utc": expires_at_utc,
            "experiment_generation": experiment_generation,
            "host_binding_digest": host_binding_digest,
            "ledger_header_digest": ledger_header_digest,
            "operation": "issue_e4_phase_permit",
            "protocol": "stage-d-e4-phase-permit-wire-v1",
            "schedule_digest": schedule_digest,
        })
        return seal_response(response)

    def verify(*, canonical_envelope: bytes) -> E4PhasePermit:
        if type(canonical_envelope) is not bytes:
            raise AuthorityDeploymentError("e4 phase permit envelope must be exact bytes")
        authority = get_completion_authority()
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("fixed external Authority is unavailable")
        encoded = base64.b64encode(canonical_envelope).decode("ascii")
        response = _fixed_e4_authority_request(authority, {
            "canonical_envelope": encoded,
            "operation": "verify_e4_phase_permit",
            "protocol": "stage-d-e4-phase-permit-wire-v1",
        })
        response["canonical_envelope"] = encoded
        return seal_response(response)

    def issue_for_test(
        *, authority_contract_digest: str, authority_current_head: str,
        authorization_phase: str, authorization_record_digest: str,
        expires_at_utc: str, experiment_generation: str,
        host_binding_digest: str, ledger_header_digest: str, schedule_digest: str,
        authority: object, allow_test_seam: object,
    ) -> E4PhasePermit:
        if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
            raise AuthorityDeploymentError("e4 phase permit test seam is invalid")
        response = authority.issue_e4_phase_permit({
            "authority_contract_digest": authority_contract_digest,
            "authority_current_head": authority_current_head,
            "authorization_phase": authorization_phase,
            "authorization_record_digest": authorization_record_digest,
            "expires_at_utc": expires_at_utc,
            "experiment_generation": experiment_generation,
            "host_binding_digest": host_binding_digest,
            "ledger_header_digest": ledger_header_digest,
            "operation": "issue_e4_phase_permit",
            "protocol": "stage-d-e4-phase-permit-wire-v1",
            "schedule_digest": schedule_digest,
        })
        return seal_response(dict(response))

    def verify_for_test(
        *, canonical_envelope: bytes, authority: object, allow_test_seam: object,
    ) -> E4PhasePermit:
        if (
            allow_test_seam is not True
            or type(authority) is not _TestCompletionAuthority
            or type(canonical_envelope) is not bytes
        ):
            raise AuthorityDeploymentError("e4 phase permit verify test seam is invalid")
        encoded = base64.b64encode(canonical_envelope).decode("ascii")
        response = dict(authority.verify_e4_phase_permit({
            "canonical_envelope": encoded,
            "operation": "verify_e4_phase_permit",
            "protocol": "stage-d-e4-phase-permit-wire-v1",
        }))
        response["canonical_envelope"] = encoded
        return seal_response(response)

    return issue, verify, issue_for_test, verify_for_test


(
    issue_e4_phase_permit,
    verify_e4_phase_permit,
    _issue_e4_phase_permit_for_test,
    _verify_e4_phase_permit_for_test,
) = _build_e4_permit_entrypoints(_sealed_e4_phase_permit)
del _build_e4_permit_entrypoints, _sealed_e4_phase_permit, _construct_e4_phase_permit


def verify_e4_first_reservation_history(
    *, canonical_candidate: bytes, canonical_envelope: bytes, canonical_journal: bytes
) -> dict[str, object]:
    """Retrieve one fixed read-only first-reservation history proof."""

    if any(type(item) is not bytes for item in (canonical_candidate, canonical_envelope, canonical_journal)):
        raise AuthorityDeploymentError("e4 first reservation history inputs must be exact bytes")
    authority = get_completion_authority()
    if type(authority) is not ExternalCompletionAuthority:
        raise AuthorityDeploymentError("fixed external Authority is unavailable")
    return _fixed_e4_authority_request(authority, {
        "canonical_candidate": base64.b64encode(canonical_candidate).decode("ascii"),
        "canonical_envelope": base64.b64encode(canonical_envelope).decode("ascii"),
        "canonical_journal": base64.b64encode(canonical_journal).decode("ascii"),
        "operation": "verify_e4_first_reservation_history",
        "protocol": "stage-d-e4-phase-permit-wire-v1",
    })


def _prepare_e4_first_reservation(
    *, canonical_envelope: bytes, first_reservation_intent_digest: str, core_digest: str
) -> dict[str, object]:
    if type(canonical_envelope) is not bytes:
        raise AuthorityDeploymentError("e4 first reservation prepare envelope must be exact bytes")
    authority = get_completion_authority()
    if type(authority) is not ExternalCompletionAuthority:
        raise AuthorityDeploymentError("fixed external Authority is unavailable")
    return _fixed_e4_authority_request(authority, {
        "canonical_envelope": base64.b64encode(canonical_envelope).decode("ascii"),
        "core_digest": core_digest,
        "first_reservation_intent_digest": first_reservation_intent_digest,
        "operation": "prepare_e4_first_reservation",
        "protocol": "stage-d-e4-phase-permit-wire-v1",
    })


def _commit_e4_first_reservation(
    *, prepare_token: str, candidate: Mapping[str, object]
) -> dict[str, object]:
    authority = get_completion_authority()
    if type(authority) is not ExternalCompletionAuthority:
        raise AuthorityDeploymentError("fixed external Authority is unavailable")
    if type(candidate) is not dict:
        raise AuthorityDeploymentError("e4 first reservation candidate must be exact")
    return _fixed_e4_authority_request(authority, {
        "candidate": candidate.copy(),
        "operation": "commit_e4_first_reservation",
        "prepare_token": prepare_token,
        "protocol": "stage-d-e4-phase-permit-wire-v1",
    })


def _validate_production_binding(value: Mapping[str, object]) -> dict[str, object]:
    _require_exact_execution_tree(value)
    if type(value) is not dict or set(value) != _PRODUCTION_BINDING_FIELDS:
        raise AuthorityDeploymentError("authority publication binding fields are not closed")
    binding = value.copy()
    if (
        binding["experiment_generation"] != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or type(binding["runtime_commit"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", binding["runtime_commit"]) is None
    ):
        raise AuthorityDeploymentError("authority publication binding is invalid")
    for field in ("source_digest", "runtime_digest", "schedule_digest", "ledger_header_digest"):
        if type(binding[field]) is not str or _DIGEST.fullmatch(binding[field]) is None:
            raise AuthorityDeploymentError("authority publication binding digest is invalid")
    return binding


class _TestCompletionAuthority:
    """Private inert Authority used only with explicit temporary-root seams."""

    def __init__(self, root: Path, *, authority_uid: int | None = None) -> None:
        root = Path(root)
        if not root.is_absolute() or not root.is_dir() or root.is_symlink():
            raise AuthorityDeploymentError("test Authority root is unsafe")
        info = root.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise AuthorityDeploymentError("test Authority root must be private")
        uid = os.getuid() + 1 if authority_uid is None else authority_uid
        if type(uid) is not int or uid < 0 or uid == os.getuid():
            raise AuthorityDeploymentError("test Authority UID must differ")
        self.authority_uid = uid
        self._ledger = CompletionAuthorityLedger(root / "execution-head-ledger.jsonl", secret=secrets.token_bytes(32))
        self._approved_task12_packet_digest: str | None = None
        self._task12_contract = _task12_test_authority_contract()
        self._task12_host_binding_bytes: bytes | None = None
        self.prepare_calls = 0
        self.commit_calls = 0
        self.current_calls = 0
        self._reserved_heads: set[str] = set()

    @property
    def approved_task12_packet_digest(self) -> str | None:
        return self._approved_task12_packet_digest

    @approved_task12_packet_digest.setter
    def approved_task12_packet_digest(self, value: str) -> None:
        if type(value) is not str or _DIGEST.fullmatch(value) is None:
            raise AuthorityDeploymentError("test Authority packet pin is invalid")
        self._approved_task12_packet_digest = value
        self._ledger.approved_task12_packet_digest = value

    @property
    def distinct_reserved_heads(self) -> int:
        return len(self._reserved_heads)

    def execution_anchor_current(self) -> Mapping[str, object]:
        self.current_calls += 1
        return {**self._ledger.execution_anchor_current(), "authority_uid": self.authority_uid}

    def execution_anchor_prepare(self, expected_previous_head: str, proposed_after_core: Mapping[str, object]) -> Mapping[str, object]:
        self.prepare_calls += 1
        result = self._ledger.execution_anchor_prepare(expected_previous_head, proposed_after_core)
        reserved = result.get("reserved_next_head")
        if type(reserved) is str:
            self._reserved_heads.add(reserved)
        return result

    def execution_anchor_commit(self, prepare_token: str, final_candidate: Mapping[str, object]) -> Mapping[str, object]:
        self.commit_calls += 1
        return {**self._ledger.execution_anchor_commit(prepare_token, final_candidate), "authority_uid": self.authority_uid}

    def dual_ledger_handoff_prepare(self, expected_previous_head: str, proposed_core: Mapping[str, object]) -> Mapping[str, object]:
        return self._ledger.dual_ledger_handoff_prepare(expected_previous_head, proposed_core)

    def dual_ledger_handoff_commit(self, prepare_token: str, final_candidate: Mapping[str, object]) -> Mapping[str, object]:
        return {**self._ledger.dual_ledger_handoff_commit(prepare_token, final_candidate), "authority_uid": self.authority_uid}

    def issue_e4_phase_permit(self, request: object) -> Mapping[str, object]:
        return self._ledger.issue_e4_phase_permit(request)

    def verify_e4_phase_permit(self, request: object) -> Mapping[str, object]:
        return self._ledger.verify_e4_phase_permit(request)

    def prepare_e4_first_reservation(self, **values: object) -> Mapping[str, object]:
        return self._ledger.prepare_e4_first_reservation(**values)  # type: ignore[arg-type]

    def commit_e4_first_reservation(self, **values: object) -> Mapping[str, object]:
        return self._ledger.commit_e4_first_reservation(**values)  # type: ignore[arg-type]

    def verify_e4_first_reservation_history(self, request: object) -> Mapping[str, object]:
        return self._ledger.verify_e4_first_reservation_history(request)


def _canonical(value: Mapping[str, object]) -> bytes:
    try:
        return json.dumps(
            dict(value),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise AuthorityDeploymentError("authority deployment value is not canonical JSON") from error


def _canonical_closed_json(value: object) -> bytes:
    """Canonicalize an exact closed JSON value without widening mapping APIs."""

    def require_exact(item: object) -> None:
        if item is None or type(item) in {int, bool}:
            return
        if type(item) is str:
            if unicodedata.normalize("NFC", item) != item:
                raise AuthorityDeploymentError(
                    "authority deployment value is not canonical JSON"
                )
            return
        if type(item) is list:
            for child in item:
                require_exact(child)
            return
        if type(item) is dict:
            for key, child in item.items():
                if (
                    type(key) is not str
                    or unicodedata.normalize("NFC", key) != key
                ):
                    raise AuthorityDeploymentError(
                        "authority deployment value is not canonical JSON"
                    )
                require_exact(child)
            return
        raise AuthorityDeploymentError(
            "authority deployment value is not canonical JSON"
        )

    require_exact(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise AuthorityDeploymentError(
            "authority deployment value is not canonical JSON"
        ) from error


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


_TASK12_PACKET_FIELDS = frozenset(
    {
        "approved_fixed_root", "authority_contract_digest", "authority_socket_path",
        "expected_authority_peer_gid", "expected_authority_peer_uid", "freeze_commit_oid",
        "freeze_tree_oid", "host_binding_digest", "lock_before_revision",
        "lock_before_self_digest", "pushed_commit_oid", "pushed_tree_oid", "record_type",
        "repository_gid", "repository_uid", "runtime_digest", "schema_version",
        "self_digest", "source_digest", "task10_binding_digest", "task11_review_digest",
        "task11_review_commit_oid", "task11_review_tree_oid",
        "task9_canary_header_file_digest", "task9_screen_header_file_digest",
        "task9_screen_schedule_file_digest", "task9_source_freeze_file_digest",
    }
)
_TASK9_PATHS = (
    "docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json",
    "docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json",
    "docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json",
    "docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json",
)
_EXPECTED_TASK9_PATHS = _TASK9_PATHS
_TASK10_PATHS = (
    "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json",
    "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json",
    "docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json",
)
_TASK11_REVIEW_PATH = "docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json"
_TASK11_REVIEW_FIELDS = frozenset({
    "allowed_commit_count", "allowed_object_count", "allowed_object_manifest_digest",
    "authority_actions", "canary_actions", "critical_findings", "digest",
    "evidence_commit_oid", "evidence_tree_oid", "fast_forward", "force_push",
    "freeze_commit_oid", "freeze_tree_oid", "host_actions", "important_findings",
    "local_review_commit_oid", "local_review_tree_oid", "model_actions",
    "provider_actions", "push_performed", "record_type", "remote_clone_verified",
    "remote_name", "remote_ref", "remote_tip_oid", "remote_tip_tree_oid",
    "remote_url", "reviewer_id", "schema_version", "screen_actions",
    "starting_remote_oid", "unresolved", "verdict",
})
_TASK12_SOURCE_ROOT = "tools/ghb_phase1b"
_TASK12_RUNTIME_OWNERS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_TASK12_SELECTOR_OWNERS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_TASK12_HOST_BINDING = Path("/etc/ghb-stage-d/e4-task12-host-binding.json")
_TASK12_HOST_FIELDS = frozenset({
    "authority_socket_group_id", "authority_socket_mode", "authority_socket_owner_id",
    "authority_socket_path", "expected_authority_peer_gid", "expected_authority_peer_uid",
    "fixed_root_device_id", "fixed_root_group_id", "fixed_root_inode", "fixed_root_mode",
    "fixed_root_owner_id", "fixed_root_path", "record_type", "repository_device_id",
    "repository_group_id", "repository_inode", "repository_mode", "repository_owner_id",
    "repository_root_path", "schema_version", "self_digest",
})
_TASK9_PACKET_DIGEST_FIELDS = {
    _TASK9_PATHS[0]: "task9_source_freeze_file_digest",
    _TASK9_PATHS[1]: "task9_screen_schedule_file_digest",
    _TASK9_PATHS[2]: "task9_canary_header_file_digest",
    _TASK9_PATHS[3]: "task9_screen_header_file_digest",
}
_E4_FIXED_ROOT_PIN = Path("/etc/ghb-stage-d/e4-fixed-root")
_E4_FIXED_ROOT_PIN_UID = 0
_E4_FIXED_ROOT_PIN_GID = 0
_E4_FIXED_ROOT_PIN_PARENT_MODE = 0o755


def _validate_task12_release_packet(
    value: object, *, canonical_bytes: bytes
) -> dict[str, object]:
    """Validate the exact canonical Task12 release packet."""

    _require_exact_execution_tree(value)
    if type(canonical_bytes) is not bytes or type(value) is not dict:
        raise AuthorityDeploymentError("Task12 release packet is not exact")
    if set(value) != _TASK12_PACKET_FIELDS:
        raise AuthorityDeploymentError("Task12 release packet fields are not closed")
    packet = value.copy()
    if _canonical(packet) != canonical_bytes:
        raise AuthorityDeploymentError("Task12 release packet bytes are not canonical")
    if (
        packet["record_type"] != "stage_d_e4_task12_release_packet_v1"
        or type(packet["schema_version"]) is not int
        or packet["schema_version"] != 1
    ):
        raise AuthorityDeploymentError("Task12 release packet identity is invalid")
    for field in (
        "repository_uid", "repository_gid", "expected_authority_peer_uid",
        "expected_authority_peer_gid", "lock_before_revision",
    ):
        if type(packet[field]) is not int or packet[field] < 0:
            raise AuthorityDeploymentError("Task12 release packet integer is invalid")
    for field in (
        "freeze_commit_oid", "freeze_tree_oid", "pushed_commit_oid", "pushed_tree_oid",
        "task11_review_commit_oid", "task11_review_tree_oid",
    ):
        if type(packet[field]) is not str or re.fullmatch(r"[0-9a-f]{40}", packet[field]) is None:
            raise AuthorityDeploymentError("Task12 release packet Git OID is invalid")
    for field in _TASK12_PACKET_FIELDS:
        if field.endswith("_digest") and (
            type(packet[field]) is not str or _DIGEST.fullmatch(packet[field]) is None
        ):
            raise AuthorityDeploymentError("Task12 release packet digest is invalid")
    for field in ("approved_fixed_root", "authority_socket_path"):
        if type(packet[field]) is not str:
            raise AuthorityDeploymentError("Task12 release packet path is invalid")
        _safe_absolute_path(packet[field], field)
        if unicodedata.normalize("NFC", packet[field]) != packet[field]:
            raise AuthorityDeploymentError("Task12 release packet path is non-NFC")
    if packet["self_digest"] != _execution_state_digest(packet):
        raise AuthorityDeploymentError("Task12 release packet self digest is invalid")
    return packet


def _stat_e4_root(root_fd: int) -> os.stat_result:
    return os.fstat(root_fd)


def _e4_fixed_root_binding_from_fd(
    fixed_root: Path, packet: Mapping[str, object], root_fd: int
) -> dict[str, object]:
    try:
        held = _stat_e4_root(root_fd)
        named = os.stat(fixed_root, follow_symlinks=False)
        expected_links = 2
        try:
            journal_info = os.stat(
                ".e4-dual-ledger-transition",
                dir_fd=root_fd,
                follow_symlinks=False,
            )
        except FileNotFoundError:
            journal_info = None
        if journal_info is not None:
            if stat.S_ISLNK(journal_info.st_mode) or not stat.S_ISDIR(journal_info.st_mode):
                raise OSError
            expected_links += 1
        if (
            not stat.S_ISDIR(held.st_mode)
            or stat.S_IMODE(held.st_mode) != 0o700
            or held.st_uid != packet.get("repository_uid")
            or held.st_gid != packet.get("repository_gid")
            or held.st_nlink != expected_links
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
    except OSError as error:
        raise AuthorityDeploymentError("e4 fixed root identity is unsafe") from error
    binding: dict[str, object] = {
        "absolute_path": str(fixed_root),
        "device_id": held.st_dev,
        "group_id": held.st_gid,
        "inode": held.st_ino,
        "mode": stat.S_IMODE(held.st_mode),
        "owner_id": held.st_uid,
        "record_type": "stage_d_e4_fixed_root_binding_v1",
        "schema_version": 1,
        "self_digest": "",
    }
    binding["self_digest"] = _execution_state_digest(binding)
    return binding


def _validate_e4_fixed_root_pin(fixed_root: Path) -> None:
    pin = _E4_FIXED_ROOT_PIN
    try:
        parent = pin.parent.stat(follow_symlinks=False)
        held = pin.stat(follow_symlinks=False)
        if (
            not stat.S_ISDIR(parent.st_mode)
            or stat.S_IMODE(parent.st_mode) != _E4_FIXED_ROOT_PIN_PARENT_MODE
            or parent.st_uid != _E4_FIXED_ROOT_PIN_UID
            or parent.st_gid != _E4_FIXED_ROOT_PIN_GID
            or not stat.S_ISREG(held.st_mode)
            or stat.S_IMODE(held.st_mode) != 0o444
            or held.st_uid != _E4_FIXED_ROOT_PIN_UID
            or held.st_gid != _E4_FIXED_ROOT_PIN_GID
            or held.st_nlink != 1
        ):
            raise OSError
        payload = pin.read_bytes()
    except OSError as error:
        raise AuthorityDeploymentError("configured e4 fixed-root pin is unsafe") from error
    expected = (str(fixed_root) + "\n").encode("utf-8")
    if payload != expected:
        raise AuthorityDeploymentError("configured e4 fixed-root pin drifted")


def _open_e4_fixed_root(
    fixed_root: Path, packet: Mapping[str, object]
) -> tuple[int, dict[str, object]]:
    """Open and bind an exact owner-controlled fixed root without following links."""

    if not isinstance(fixed_root, Path) or not fixed_root.is_absolute():
        raise AuthorityDeploymentError("e4 fixed root is invalid")
    text = str(fixed_root)
    if ".." in PurePosixPath(text).parts or unicodedata.normalize("NFC", text) != text:
        raise AuthorityDeploymentError("e4 fixed root path is invalid")
    if type(packet) is not dict or packet.get("approved_fixed_root") != text:
        raise AuthorityDeploymentError("e4 fixed root does not match the packet")
    for ancestor in (fixed_root, *fixed_root.parents):
        try:
            if stat.S_ISLNK(ancestor.lstat().st_mode):
                raise OSError
        except OSError as error:
            raise AuthorityDeploymentError("e4 fixed root has a symlink ancestor") from error
    root_fd = -1
    try:
        root_fd = os.open(
            fixed_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        )
        binding = _e4_fixed_root_binding_from_fd(fixed_root, packet, root_fd)
        return root_fd, binding
    except OSError as error:
        if root_fd >= 0:
            os.close(root_fd)
        raise AuthorityDeploymentError("e4 fixed root identity is unsafe") from error


def _decode_task12_packet(payload: bytes) -> object:
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("Task12 release packet cannot be decoded") from error


def _read_task12_packet(
    fixed_root: Path,
) -> tuple[dict[str, object], dict[str, object], int]:
    if not isinstance(fixed_root, Path) or not fixed_root.is_absolute():
        raise AuthorityDeploymentError("e4 fixed root is invalid")
    root_fd = -1
    packet_fd = -1
    retain_root = False
    try:
        root_fd = os.open(fixed_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        packet_fd = os.open(
            "task12-release-packet.json",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        held = os.fstat(packet_fd)
        named = os.stat(
            "task12-release-packet.json", dir_fd=root_fd, follow_symlinks=False
        )
        if (
            not stat.S_ISREG(held.st_mode)
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > 1_048_576
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        payload = os.read(packet_fd, 1_048_577)
        after = os.fstat(packet_fd)
        if len(payload) > 1_048_576 or (
            held.st_dev, held.st_ino, held.st_size
        ) != (after.st_dev, after.st_ino, after.st_size):
            raise OSError
        packet = _validate_task12_release_packet(
            _decode_task12_packet(payload), canonical_bytes=payload
        )
        if (
            packet["approved_fixed_root"] != str(fixed_root)
            or held.st_uid != packet["repository_uid"]
            or held.st_gid != packet["repository_gid"]
        ):
            raise OSError
        binding = _e4_fixed_root_binding_from_fd(fixed_root, packet, root_fd)
        retain_root = True
        return packet, binding, root_fd
    except OSError as error:
        raise AuthorityDeploymentError("Task12 release packet cannot be read safely") from error
    finally:
        if packet_fd >= 0:
            os.close(packet_fd)
        if root_fd >= 0 and not retain_root:
            os.close(root_fd)


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _git_object_command(*args: str) -> bytes:
    """Read the local object database without replacements, prompts or lazy fetch."""

    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    environment.update({
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
    })
    try:
        return subprocess.run(
            [
                "git", "--no-replace-objects", "-c", "credential.helper=",
                "-c", "protocol.file.allow=never", *args,
            ],
            cwd=_repository_root(), env=environment, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise AuthorityDeploymentError("Task12 Git object is unavailable") from error


def _git_commit(*, commit_oid: str) -> tuple[str, tuple[str, ...]]:
    if type(commit_oid) is not str or re.fullmatch(r"[0-9a-f]{40}", commit_oid) is None:
        raise AuthorityDeploymentError("Task12 Git commit OID is invalid")
    raw = _git_object_command("cat-file", "commit", commit_oid)
    try:
        header = raw.split(b"\n\n", 1)[0].splitlines()
        tree_rows = [row[5:] for row in header if row.startswith(b"tree ")]
        parent_rows = [row[7:] for row in header if row.startswith(b"parent ")]
        tree_oid = tree_rows[0].decode("ascii")
        parents = tuple(row.decode("ascii") for row in parent_rows)
    except (IndexError, UnicodeError) as error:
        raise AuthorityDeploymentError("Task12 Git commit is malformed") from error
    if (
        len(tree_rows) != 1
        or re.fullmatch(r"[0-9a-f]{40}", tree_oid) is None
        or any(re.fullmatch(r"[0-9a-f]{40}", value) is None for value in parents)
    ):
        raise AuthorityDeploymentError("Task12 Git commit is malformed")
    return tree_oid, parents


def _git_tree_entry(*, tree_oid: str, path: str) -> tuple[str, str, bytes]:
    if (
        type(tree_oid) is not str
        or re.fullmatch(r"[0-9a-f]{40}", tree_oid) is None
        or type(path) is not str
        or not path
        or path.startswith("/")
        or "\x00" in path
        or ".." in PurePosixPath(path).parts
        or unicodedata.normalize("NFC", path) != path
    ):
        raise AuthorityDeploymentError("Task12 Git path is invalid")
    rows = _git_object_command("ls-tree", "-z", "--full-tree", tree_oid, "--", path).split(b"\0")
    rows = [row for row in rows if row]
    if len(rows) != 1:
        raise AuthorityDeploymentError("Task12 Git blob path is unavailable")
    try:
        metadata, raw_path = rows[0].split(b"\t", 1)
        mode_raw, kind_raw, oid_raw = metadata.split(b" ", 2)
        decoded_path = raw_path.decode("utf-8")
        mode = mode_raw.decode("ascii")
        kind = kind_raw.decode("ascii")
        oid = oid_raw.decode("ascii")
    except (ValueError, UnicodeError) as error:
        raise AuthorityDeploymentError("Task12 Git tree entry is malformed") from error
    if (
        decoded_path != path
        or re.fullmatch(r"[0-7]{6}", mode) is None
        or re.fullmatch(r"[0-9a-f]{40}", oid) is None
    ):
        raise AuthorityDeploymentError("Task12 Git tree entry is malformed")
    return mode, kind, oid_raw


def _git_blob_at_tree(
    *, tree_oid: str, path: str, required_mode: str | None = None
) -> bytes:
    mode, kind, oid_raw = _git_tree_entry(tree_oid=tree_oid, path=path)
    if (
        kind != "blob"
        or (required_mode is not None and mode != required_mode)
        or (required_mode is not None and required_mode not in {"100644", "100755"})
    ):
        raise AuthorityDeploymentError("Task12 Git blob type or mode drifted")
    return _git_object_command("cat-file", "blob", oid_raw.decode("ascii"))


def _git_tree_blobs(
    *, tree_oid: str, root: str
) -> tuple[tuple[bytes, str, bytes], ...]:
    if (
        type(tree_oid) is not str
        or re.fullmatch(r"[0-9a-f]{40}", tree_oid) is None
        or type(root) is not str
        or not root
        or root.startswith("/")
        or ".." in PurePosixPath(root).parts
    ):
        raise AuthorityDeploymentError("Task12 Git tree request is invalid")
    rows = _git_object_command(
        "ls-tree", "-r", "-z", "--full-tree", tree_oid, "--", root
    ).split(b"\0")
    result: list[tuple[bytes, str, bytes]] = []
    seen: set[bytes] = set()
    prefix = root.encode("utf-8") + b"/"
    for row in rows:
        if not row:
            continue
        try:
            metadata, path_bytes = row.split(b"\t", 1)
            mode_raw, kind_raw, oid_raw = metadata.split(b" ", 2)
            path = path_bytes.decode("utf-8")
            mode = mode_raw.decode("ascii")
            kind = kind_raw.decode("ascii")
            oid = oid_raw.decode("ascii")
        except (ValueError, UnicodeError) as error:
            raise AuthorityDeploymentError("Task12 Git tree is malformed") from error
        if (
            not path_bytes.startswith(prefix)
            or path_bytes in seen
            or path.startswith("/")
            or "\x00" in path
            or ".." in PurePosixPath(path).parts
            or unicodedata.normalize("NFC", path) != path
            or kind != "blob"
            or re.fullmatch(r"[0-7]{6}", mode) is None
            or mode not in {"100644", "100755"}
            or re.fullmatch(r"[0-9a-f]{40}", oid) is None
        ):
            raise AuthorityDeploymentError("Task12 Git tree contains an illegal leaf")
        seen.add(path_bytes)
        result.append((path_bytes, mode, _git_object_command("cat-file", "blob", oid)))
    return tuple(result)


def _git_commit_tree_oid(commit_oid: str) -> str:
    """Historical private wrapper; admission uses the exact helper above."""

    return _git_commit(commit_oid=commit_oid)[0]


def _git_blob_bytes(commit_oid: str, path: str) -> bytes:
    """Historical private wrapper; admission resolves the commit before reading."""

    tree_oid, _parents = _git_commit(commit_oid=commit_oid)
    return _git_blob_at_tree(tree_oid=tree_oid, path=path)


def _load_fixed_task9_inputs(*, pushed_commit_oid: str) -> dict[str, bytes]:
    if (
        type(pushed_commit_oid) is not str
        or re.fullmatch(r"[0-9a-f]{40}", pushed_commit_oid) is None
        or _TASK9_PATHS != _EXPECTED_TASK9_PATHS
    ):
        raise AuthorityDeploymentError("fixed Task9 Git paths drifted")
    return {path: _git_blob_bytes(pushed_commit_oid, path) for path in _TASK9_PATHS}


def _canonical_git_record(
    payload: bytes, *, fields: frozenset[str], record_type: str, schema_version: int,
    digest_field: str | None = None,
) -> dict[str, object]:
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("Task12 evidence is not canonical JSON") from error
    _require_exact_execution_tree(value)
    if (
        type(value) is not dict
        or set(value) != fields
        or value.get("record_type") != record_type
        or type(value.get("schema_version")) is not int
        or value.get("schema_version") != schema_version
        or _canonical(value) != payload
    ):
        raise AuthorityDeploymentError("Task12 evidence schema is invalid")
    result = value.copy()
    if digest_field is not None:
        supplied = result.get(digest_field)
        body = result.copy()
        body.pop(digest_field, None)
        if type(supplied) is not str or supplied != _digest(_canonical(body)):
            raise AuthorityDeploymentError("Task12 evidence digest is invalid")
    return result


def _exact_nonnegative_int(value: object) -> bool:
    return type(value) is int and value >= 0


def _exact_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _exact_oid(value: object) -> bool:
    return type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def _validate_task10_evidence(*, pushed_tree_oid: str) -> dict[str, object]:
    binding_payload, evidence_payload, review_payload = (
        _git_blob_at_tree(tree_oid=pushed_tree_oid, path=path, required_mode="100644")
        for path in _TASK10_PATHS
    )
    binding = _canonical_git_record(
        binding_payload,
        fields=frozenset({
            "baseline_closure_digest", "freeze_commit_oid", "freeze_tree_oid",
            "git_object_format", "post_switch_closure_digest", "record_type",
            "schema_version", "selector_change_digest", "task8_8_baseline_commit_oid",
            "task8_8_baseline_tree_oid",
        }),
        record_type="stage_d_authority_protocol_freeze_evidence_binding_v2",
        schema_version=2,
    )
    if (
        binding["git_object_format"] != "sha1"
        or any(not _exact_oid(binding[field]) for field in (
            "freeze_commit_oid", "freeze_tree_oid", "task8_8_baseline_commit_oid",
            "task8_8_baseline_tree_oid",
        ))
        or any(not _exact_digest(binding[field]) for field in (
            "baseline_closure_digest", "post_switch_closure_digest", "selector_change_digest",
        ))
    ):
        raise AuthorityDeploymentError("Task10 binding values are invalid")
    binding_digest = _digest(binding_payload)
    evidence = _canonical_git_record(
        evidence_payload,
        fields=frozenset({
            "binding_digest", "clean_checkout", "digest", "executed_count",
            "freeze_commit_oid", "freeze_tree_oid", "procedure_boundary", "record_type",
            "schema_version", "skip_count", "source_digest", "test_count",
            "test_receipt_digest",
        }),
        record_type="stage_d_e4_clean_source_evidence_v1", schema_version=1,
        digest_field="digest",
    )
    clean = evidence.get("clean_checkout")
    boundary = evidence.get("procedure_boundary")
    if (
        type(clean) is not dict
        or set(clean) != {"detached_head", "git_status_clean", "local_branch_count", "remote_count"}
        or clean != {"detached_head": True, "git_status_clean": True,
                     "local_branch_count": 0, "remote_count": 0}
        or type(boundary) is not dict
        or set(boundary) != {"authority_actions", "canary_runs", "local_clone_only", "model_calls",
                             "network_actions", "provider_calls", "push_actions", "screen_runs"}
        or boundary.get("local_clone_only") is not True
        or any(not _exact_nonnegative_int(boundary.get(field)) or boundary.get(field) != 0
               for field in set(boundary) - {"local_clone_only"})
        or any(not _exact_nonnegative_int(evidence.get(field))
               for field in ("executed_count", "skip_count", "test_count"))
        or evidence["executed_count"] + evidence["skip_count"] != evidence["test_count"]
        or evidence.get("binding_digest") != binding_digest
        or evidence.get("freeze_commit_oid") != binding["freeze_commit_oid"]
        or evidence.get("freeze_tree_oid") != binding["freeze_tree_oid"]
        or not _exact_digest(evidence.get("source_digest"))
        or not _exact_digest(evidence.get("test_receipt_digest"))
    ):
        raise AuthorityDeploymentError("Task10 clean-source evidence is invalid")
    review = _canonical_git_record(
        review_payload,
        fields=frozenset({
            "baseline_closure_digest", "binding_digest", "critical_findings", "digest",
            "eligible_to_request_separate_push_authorization", "evidence_commit_oid",
            "evidence_tree_oid", "external_actions_performed", "freeze_commit_oid",
            "freeze_tree_oid", "important_findings", "post_switch_closure_digest",
            "push_authorized", "record_type", "reviewer_id", "schema_version",
            "selector_change_digest", "source_manifest_digest", "task8_8_baseline_commit_oid",
            "task8_8_baseline_tree_oid", "test_receipt_digest", "unresolved_findings", "verdict",
        }),
        record_type="stage_d_e4_clean_source_evidence_review_v1", schema_version=1,
        digest_field="digest",
    )
    equalities = {
        "baseline_closure_digest": binding["baseline_closure_digest"],
        "binding_digest": binding_digest,
        "freeze_commit_oid": binding["freeze_commit_oid"],
        "freeze_tree_oid": binding["freeze_tree_oid"],
        "post_switch_closure_digest": binding["post_switch_closure_digest"],
        "selector_change_digest": binding["selector_change_digest"],
        "task8_8_baseline_commit_oid": binding["task8_8_baseline_commit_oid"],
        "task8_8_baseline_tree_oid": binding["task8_8_baseline_tree_oid"],
        "source_manifest_digest": evidence["digest"],
        "test_receipt_digest": evidence["test_receipt_digest"],
    }
    if (
        any(review.get(field) != expected for field, expected in equalities.items())
        or review.get("verdict") != "PASS"
        or review.get("critical_findings") != 0
        or type(review.get("critical_findings")) is not int
        or review.get("important_findings") != 0
        or type(review.get("important_findings")) is not int
        or review.get("unresolved_findings") != []
        or review.get("eligible_to_request_separate_push_authorization") is not True
        or review.get("push_authorized") is not False
        or review.get("external_actions_performed") is not False
        or not _exact_oid(review.get("evidence_commit_oid"))
        or not _exact_oid(review.get("evidence_tree_oid"))
        or type(review.get("reviewer_id")) is not str
        or not review["reviewer_id"]
    ):
        raise AuthorityDeploymentError("Task10 clean-source review is invalid")
    return {
        "binding": binding, "binding_bytes": binding_payload,
        "binding_digest": binding_digest, "evidence": evidence, "review": review,
    }


def _git_diff_name_status(*, before: str, after: str) -> tuple[tuple[str, bytes], ...]:
    raw = _git_object_command("diff-tree", "-r", "--no-commit-id", "--name-status", "-z",
                              "--no-renames", before, after)
    fields = raw.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    if len(fields) % 2:
        raise AuthorityDeploymentError("Task11 review diff is malformed")
    result: list[tuple[str, bytes]] = []
    for index in range(0, len(fields), 2):
        try:
            status_text = fields[index].decode("ascii")
            fields[index + 1].decode("utf-8")
        except UnicodeError as error:
            raise AuthorityDeploymentError("Task11 review diff path is invalid") from error
        result.append((status_text, fields[index + 1]))
    return tuple(result)


def _git_is_ancestor(*, ancestor: str, descendant: str) -> None:
    _git_object_command("merge-base", "--is-ancestor", ancestor, descendant)


def _validate_task11_review(
    *, task11_review_commit_oid: str, task11_review_tree_oid: str,
    pushed_commit_oid: str, pushed_tree_oid: str, task10: Mapping[str, object],
) -> dict[str, object]:
    pushed_tree, _pushed_parents = _git_commit(commit_oid=pushed_commit_oid)
    review_tree, review_parents = _git_commit(commit_oid=task11_review_commit_oid)
    if (
        pushed_tree != pushed_tree_oid
        or review_tree != task11_review_tree_oid
        or review_parents != (pushed_commit_oid,)
        or _git_diff_name_status(before=pushed_commit_oid, after=task11_review_commit_oid)
        != (("M", _TASK11_REVIEW_PATH.encode("utf-8")),)
    ):
        raise AuthorityDeploymentError("Task11 review provenance is invalid")
    parent_mode, parent_kind, parent_oid = _git_tree_entry(
        tree_oid=pushed_tree_oid, path=_TASK11_REVIEW_PATH
    )
    child_mode, child_kind, child_oid = _git_tree_entry(
        tree_oid=task11_review_tree_oid, path=_TASK11_REVIEW_PATH
    )
    parent_payload = _git_blob_at_tree(
        tree_oid=pushed_tree_oid, path=_TASK11_REVIEW_PATH, required_mode="100644"
    )
    child_payload = _git_blob_at_tree(
        tree_oid=task11_review_tree_oid, path=_TASK11_REVIEW_PATH, required_mode="100644"
    )
    if (
        parent_mode != "100644" or child_mode != "100644"
        or parent_kind != "blob" or child_kind != "blob"
        or parent_oid == child_oid or parent_payload == child_payload
    ):
        raise AuthorityDeploymentError("Task11 review replacement is not unique")
    review = _canonical_git_record(
        child_payload,
        fields=_TASK11_REVIEW_FIELDS,
        record_type="stage_d_e4_remote_source_review_v1", schema_version=1,
        digest_field="digest",
    )
    parent_record = _canonical_git_record(
        parent_payload,
        fields=_TASK11_REVIEW_FIELDS,
        record_type="stage_d_e4_remote_source_review_v1",
        schema_version=1,
        digest_field="digest",
    )
    if parent_record["digest"] == review["digest"]:
        raise AuthorityDeploymentError(
            "Task11 parent/child canonical review digest did not change"
        )
    task10_binding = task10.get("binding")
    task10_review = task10.get("review")
    if type(task10_binding) is not dict or type(task10_review) is not dict:
        raise AuthorityDeploymentError("Task10 validated evidence is unavailable")
    zero_fields = ("authority_actions", "canary_actions", "host_actions", "model_actions",
                   "provider_actions", "screen_actions")
    if (
        review.get("verdict") != "PASS" or review.get("unresolved") != []
        or review.get("critical_findings") != 0 or type(review.get("critical_findings")) is not int
        or review.get("important_findings") != 0 or type(review.get("important_findings")) is not int
        or review.get("fast_forward") is not True or review.get("force_push") is not False
        or review.get("remote_clone_verified") is not True or review.get("push_performed") is not True
        or any(not _exact_nonnegative_int(review.get(field)) or review.get(field) != 0
               for field in zero_fields)
        or any(not _exact_nonnegative_int(review.get(field))
               for field in ("allowed_commit_count", "allowed_object_count"))
        or not _exact_digest(review.get("allowed_object_manifest_digest"))
        or review.get("remote_tip_oid") != pushed_commit_oid
        or review.get("remote_tip_tree_oid") != pushed_tree_oid
        or review.get("local_review_commit_oid") != pushed_commit_oid
        or review.get("local_review_tree_oid") != pushed_tree_oid
        or review.get("evidence_commit_oid") != task10_review["evidence_commit_oid"]
        or review.get("evidence_tree_oid") != task10_review["evidence_tree_oid"]
        or review.get("freeze_commit_oid") != task10_binding["freeze_commit_oid"]
        or review.get("freeze_tree_oid") != task10_binding["freeze_tree_oid"]
        or any(type(review.get(field)) is not str or not review.get(field)
               for field in ("remote_name", "remote_ref", "remote_url", "reviewer_id"))
        or not _exact_oid(review.get("starting_remote_oid"))
    ):
        raise AuthorityDeploymentError("Task11 remote-source review is invalid")
    evidence_tree, evidence_parents = _git_commit(
        commit_oid=str(task10_review["evidence_commit_oid"])
    )
    freeze_tree, _freeze_parents = _git_commit(
        commit_oid=str(task10_binding["freeze_commit_oid"])
    )
    baseline_tree, _baseline_parents = _git_commit(
        commit_oid=str(task10_binding["task8_8_baseline_commit_oid"])
    )
    if (
        evidence_tree != task10_review["evidence_tree_oid"]
        or evidence_parents != (task10_binding["freeze_commit_oid"],)
        or freeze_tree != task10_binding["freeze_tree_oid"]
        or baseline_tree != task10_binding["task8_8_baseline_tree_oid"]
    ):
        raise AuthorityDeploymentError("Task10/11 named Git identity drifted")
    _git_is_ancestor(ancestor=str(task10_review["evidence_commit_oid"]),
                     descendant=pushed_commit_oid)
    return review


def _task12_source_digest_from_tree(*, pushed_tree_oid: str) -> str:
    closure: list[tuple[bytes, bytes]] = []
    for path_bytes, mode, payload in _git_tree_blobs(
        tree_oid=pushed_tree_oid, root=_TASK12_SOURCE_ROOT
    ):
        try:
            path = path_bytes.decode("utf-8")
        except UnicodeError as error:
            raise AuthorityDeploymentError("Task12 source path is not UTF-8") from error
        segments = PurePosixPath(path).parts
        if "tests" in segments or "__pycache__" in segments:
            continue
        if not path.endswith((".py", ".json")):
            continue
        if mode not in {"100644", "100755"}:
            raise AuthorityDeploymentError("Task12 source blob mode is invalid")
        closure.append((path_bytes, payload))
    if not closure or len({path for path, _payload in closure}) != len(closure):
        raise AuthorityDeploymentError("Task12 source closure is empty or duplicated")
    digest = hashlib.sha256()
    for path_bytes, payload in sorted(closure, key=lambda item: item[0]):
        digest.update(path_bytes)
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _task12_runtime_closure_from_tree(
    *, tree_oid: str,
) -> tuple[dict[str, object], dict[str, bytes]]:
    if not _exact_oid(tree_oid):
        raise AuthorityDeploymentError("Task9 runtime tree identity is invalid")
    files: list[dict[str, object]] = []
    payloads: dict[str, bytes] = {}
    for owner in _TASK12_RUNTIME_OWNERS:
        raw = _git_blob_at_tree(
            tree_oid=tree_oid,
            path=owner,
            required_mode="100644",
        )
        payloads[owner] = raw
        files.append({"path": owner, "sha256": _digest(raw), "size": len(raw)})
    closure: dict[str, object] = {
        "files": files,
        "record_type": "stage_d_authority_protocol_commit_tree_closure_v1",
        "schema_version": 1,
    }
    return closure, payloads


def _task12_runtime_digest_from_tree(
    *, pushed_tree_oid: str, task10: Mapping[str, object]
) -> str:
    payload = _git_blob_at_tree(
        tree_oid=pushed_tree_oid, path=_TASK9_PATHS[0], required_mode="100644"
    )
    try:
        parsed = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("Task9 source freeze is invalid") from error
    _require_exact_execution_tree(parsed)
    fields = {
        "task8_8_baseline_commit_oid", "task8_8_baseline_protocol_closure_digest",
        "task8_8_baseline_protocol_closure_record", "task8_8_baseline_tree_oid",
        "task9_post_switch_protocol_closure_digest", "task9_post_switch_protocol_closure_record",
        "task9_selector_change_digest", "task9_selector_change_record",
    }
    if type(parsed) is not dict or set(parsed) != fields or _canonical(parsed) != payload:
        raise AuthorityDeploymentError("Task9 source freeze schema is invalid")
    artifact = parsed
    closure, post_payloads = _task12_runtime_closure_from_tree(
        tree_oid=pushed_tree_oid
    )
    runtime_digest = _digest(_canonical(closure))
    binding = task10.get("binding")
    review = task10.get("review")
    if (
        type(binding) is not dict or type(review) is not dict
        or artifact.get("task9_post_switch_protocol_closure_record") != closure
        or artifact.get("task9_post_switch_protocol_closure_digest") != runtime_digest
        or binding.get("post_switch_closure_digest") != runtime_digest
        or review.get("post_switch_closure_digest") != runtime_digest
        or artifact.get("task8_8_baseline_commit_oid") != binding.get("task8_8_baseline_commit_oid")
        or artifact.get("task8_8_baseline_tree_oid") != binding.get("task8_8_baseline_tree_oid")
        or artifact.get("task8_8_baseline_protocol_closure_digest") != binding.get("baseline_closure_digest")
        or artifact.get("task9_selector_change_digest") != binding.get("selector_change_digest")
    ):
        raise AuthorityDeploymentError("Task9 raw runtime closure drifted")
    baseline_closure, baseline_payloads = _task12_runtime_closure_from_tree(
        tree_oid=str(binding["task8_8_baseline_tree_oid"])
    )
    baseline_digest = _digest(_canonical(baseline_closure))
    if (
        artifact.get("task8_8_baseline_protocol_closure_record")
        != baseline_closure
        or artifact.get("task8_8_baseline_protocol_closure_digest")
        != baseline_digest
        or binding.get("baseline_closure_digest") != baseline_digest
        or artifact.get("task8_8_baseline_protocol_closure_digest")
        != _digest(_canonical_closed_json(
            artifact.get("task8_8_baseline_protocol_closure_record")
        ))
    ):
        raise AuthorityDeploymentError("Task9 raw runtime baseline drifted")
    selector_change = [
        {
            "after_sha256": _digest(post_payloads[owner]),
            "after_size": len(post_payloads[owner]),
            "before_sha256": _digest(baseline_payloads[owner]),
            "before_size": len(baseline_payloads[owner]),
            "path": owner,
        }
        for owner in _TASK12_SELECTOR_OWNERS
    ]
    if any(
        baseline_payloads[owner] != post_payloads[owner]
        for owner in _TASK12_RUNTIME_OWNERS
        if owner not in _TASK12_SELECTOR_OWNERS
    ) or any(
        baseline_payloads[owner] == post_payloads[owner]
        for owner in _TASK12_SELECTOR_OWNERS
    ):
        raise AuthorityDeploymentError("Task9 raw runtime selector drifted")
    selector_digest = _digest(_canonical_closed_json(selector_change))
    if (
        artifact.get("task9_selector_change_record") != selector_change
        or artifact.get("task9_selector_change_digest") != selector_digest
        or binding.get("selector_change_digest") != selector_digest
        or artifact.get("task9_selector_change_digest")
        != _digest(_canonical_closed_json(
            artifact.get("task9_selector_change_record")
        ))
    ):
        raise AuthorityDeploymentError("Task9 raw runtime selector drifted")
    return runtime_digest


def _validate_task12_host_binding(*, canonical_bytes: bytes) -> dict[str, object]:
    if (
        type(canonical_bytes) is not bytes
        or not canonical_bytes
        or len(canonical_bytes) > 16 * 1024
        or canonical_bytes.startswith(b"\xef\xbb\xbf")
        or canonical_bytes.endswith(b"\n")
    ):
        raise AuthorityDeploymentError("Task12 host binding bytes are invalid")
    record = _canonical_git_record(
        canonical_bytes, fields=_TASK12_HOST_FIELDS,
        record_type="stage_d_e4_task12_host_binding_v1", schema_version=1,
        digest_field="self_digest",
    )
    numeric = _TASK12_HOST_FIELDS - {
        "authority_socket_path", "fixed_root_path", "repository_root_path", "record_type",
        "self_digest",
    }
    if any(not _exact_nonnegative_int(record[field]) for field in numeric):
        raise AuthorityDeploymentError("Task12 host binding integer is invalid")
    for field in ("fixed_root_device_id", "fixed_root_inode", "repository_device_id", "repository_inode"):
        if record[field] <= 0:
            raise AuthorityDeploymentError("Task12 host binding identity is invalid")
    for field in ("authority_socket_path", "fixed_root_path", "repository_root_path"):
        _safe_absolute_path(record[field], field)
        if unicodedata.normalize("NFC", str(record[field])) != record[field]:
            raise AuthorityDeploymentError("Task12 host binding path is non-NFC")
    if record["fixed_root_mode"] != 0o700 or record["authority_socket_mode"] != 0o660:
        raise AuthorityDeploymentError("Task12 host binding mode is invalid")
    return record


def _load_task12_host_binding() -> tuple[bytes, dict[str, object]]:
    path = _TASK12_HOST_BINDING
    try:
        for ancestor in (path.parent, *path.parent.parents):
            info = os.lstat(ancestor)
            if (
                stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
                or info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022
            ):
                raise OSError
        named = os.lstat(path)
        if (
            not stat.S_ISREG(named.st_mode) or stat.S_IMODE(named.st_mode) != 0o444
            or named.st_uid != 0 or named.st_gid != 0 or named.st_nlink != 1
            or named.st_size <= 0 or named.st_size > 16 * 1024
        ):
            raise OSError
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            held = os.fstat(fd)
            if (held.st_dev, held.st_ino, held.st_size) != (
                named.st_dev, named.st_ino, named.st_size
            ):
                raise OSError
            payload = os.read(fd, 16 * 1024 + 1)
            after = os.fstat(fd)
            if (after.st_dev, after.st_ino, after.st_size) != (
                held.st_dev, held.st_ino, held.st_size
            ):
                raise OSError
        finally:
            os.close(fd)
    except OSError as error:
        raise AuthorityDeploymentError("Task12 host binding cannot be read safely") from error
    return payload, _validate_task12_host_binding(canonical_bytes=payload)


def _validate_authority_socket_for_request(
    *, socket_path: Path, pins: Mapping[str, object]
) -> dict[str, int]:
    try:
        info = os.lstat(socket_path)
    except OSError as error:
        raise AuthorityDeploymentError("Task12 Authority socket is unavailable") from error
    if (
        type(pins) is not dict
        or str(socket_path) != pins.get("authority_socket_path")
        or not stat.S_ISSOCK(info.st_mode)
        or stat.S_IMODE(info.st_mode) != pins.get("authority_socket_mode")
        or info.st_uid != pins.get("authority_socket_owner_id")
        or info.st_gid != pins.get("authority_socket_group_id")
    ):
        raise AuthorityDeploymentError("Task12 Authority socket identity drifted")
    return {"device_id": info.st_dev, "inode": info.st_ino}


def _rebuild_task12_host_binding(
    *, repository_fd: int, fixed_root_fd: int, socket_path: Path,
    pins: Mapping[str, object],
) -> dict[str, object]:
    if type(pins) is not dict:
        raise AuthorityDeploymentError("Task12 host pins are invalid")
    try:
        repository = os.fstat(repository_fd)
        fixed_root = os.fstat(fixed_root_fd)
    except OSError as error:
        raise AuthorityDeploymentError("Task12 held directory identity is unavailable") from error
    if (
        not stat.S_ISDIR(repository.st_mode) or stat.S_IMODE(repository.st_mode) & 0o022
        or not stat.S_ISDIR(fixed_root.st_mode) or stat.S_IMODE(fixed_root.st_mode) != 0o700
    ):
        raise AuthorityDeploymentError("Task12 held directory mode is unsafe")
    record: dict[str, object] = {
        "authority_socket_group_id": pins["authority_socket_group_id"],
        "authority_socket_mode": pins["authority_socket_mode"],
        "authority_socket_owner_id": pins["authority_socket_owner_id"],
        "authority_socket_path": str(socket_path),
        "expected_authority_peer_gid": pins["expected_authority_peer_gid"],
        "expected_authority_peer_uid": pins["expected_authority_peer_uid"],
        "fixed_root_device_id": fixed_root.st_dev,
        "fixed_root_group_id": fixed_root.st_gid,
        "fixed_root_inode": fixed_root.st_ino,
        "fixed_root_mode": stat.S_IMODE(fixed_root.st_mode),
        "fixed_root_owner_id": fixed_root.st_uid,
        "fixed_root_path": pins["fixed_root_path"],
        "record_type": "stage_d_e4_task12_host_binding_v1",
        "repository_device_id": repository.st_dev,
        "repository_group_id": repository.st_gid,
        "repository_inode": repository.st_ino,
        "repository_mode": stat.S_IMODE(repository.st_mode),
        "repository_owner_id": repository.st_uid,
        "repository_root_path": pins["repository_root_path"],
        "schema_version": 1,
        "self_digest": "",
    }
    record["self_digest"] = _execution_state_digest(record)
    return _validate_task12_host_binding(canonical_bytes=_canonical(record))


def _task12_test_authority_contract() -> AuthorityDeploymentContract:
    body: dict[str, object] = {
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
        "digest": "",
    }
    return AuthorityDeploymentContract.from_mapping(body)


def _task12_authority_contract() -> AuthorityDeploymentContract:
    from . import generation_termination

    def pin(path: Path, label: str) -> str:
        return generation_termination._read_authority_pin(path, label)

    key_id = pin(generation_termination._DEFAULT_AUTHORITY_KEY_ID, "key")
    identities = {
        "service_uid": pin(generation_termination._DEFAULT_AUTHORITY_SERVICE_UID, "service UID"),
        "service_gid": pin(generation_termination._DEFAULT_AUTHORITY_SERVICE_GID, "service GID"),
        "client_uid": pin(generation_termination._DEFAULT_AUTHORITY_CLIENT_UID, "client UID"),
        "client_gid": pin(generation_termination._DEFAULT_AUTHORITY_CLIENT_GID, "client GID"),
        "socket_access_gid": pin(generation_termination._DEFAULT_AUTHORITY_SOCKET_GID, "socket access GID"),
    }
    if _DIGEST.fullmatch(key_id) is None or any(not value.isdigit() for value in identities.values()):
        raise AuthorityDeploymentError("Task12 Authority contract pin is invalid")
    body: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-contract-v1", "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": str(generation_termination._DEFAULT_AUTHORITY_SOCKET),
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": str(generation_termination._DEFAULT_AUTHORITY_KEY_ID),
        "service_uid_path": str(generation_termination._DEFAULT_AUTHORITY_SERVICE_UID),
        "service_gid_path": str(generation_termination._DEFAULT_AUTHORITY_SERVICE_GID),
        "client_uid_path": str(generation_termination._DEFAULT_AUTHORITY_CLIENT_UID),
        "client_gid_path": str(generation_termination._DEFAULT_AUTHORITY_CLIENT_GID),
        "socket_gid_path": str(generation_termination._DEFAULT_AUTHORITY_SOCKET_GID),
        **{field: int(value, 10) for field, value in identities.items()},
        "socket_mode": "0660", "key_id": key_id,
        "ledger_record_type": "ghb-authority-ledger-event-v1", "digest": "",
    }
    return AuthorityDeploymentContract.from_mapping(body)


def _task12_authority_contract_digest(
    *, authority: object | None = None,
) -> str:
    if type(authority) is _TestCompletionAuthority:
        contract = getattr(authority, "_task12_contract", None)
        if type(contract) is not AuthorityDeploymentContract:
            raise AuthorityDeploymentError("test Authority contract capability is missing")
        return contract.digest()
    try:
        return _task12_authority_contract().digest()
    except GenerationTerminationError as error:
        raise AuthorityDeploymentError("Task12 Authority contract is unavailable") from error


def _assert_task12_held_identities(context: Mapping[str, object], fixed_root: Path) -> None:
    repository_fd = context.get("repository_fd")
    fixed_root_fd = context.get("fixed_root_fd")
    binding = context.get("fixed_root_binding")
    repository_binding = context.get("repository_binding")
    if (
        type(repository_fd) is not int or type(fixed_root_fd) is not int
        or type(binding) is not dict or type(repository_binding) is not tuple
        or len(repository_binding) != 2
    ):
        raise AuthorityDeploymentError("Task12 held identity context is invalid")
    try:
        held_root = os.fstat(fixed_root_fd)
        named_root = os.stat(fixed_root, follow_symlinks=False)
        held_repository = os.fstat(repository_fd)
        named_repository = os.stat(_repository_root(), follow_symlinks=False)
    except OSError as error:
        raise AuthorityDeploymentError("Task12 held identity is unavailable") from error
    if (
        not stat.S_ISDIR(held_root.st_mode)
        or not stat.S_ISDIR(named_root.st_mode)
        or stat.S_IMODE(held_root.st_mode) != binding.get("mode")
        or stat.S_IMODE(named_root.st_mode) != binding.get("mode")
        or held_root.st_uid != binding.get("owner_id")
        or named_root.st_uid != binding.get("owner_id")
        or held_root.st_gid != binding.get("group_id")
        or named_root.st_gid != binding.get("group_id")
        or (held_root.st_dev, held_root.st_ino)
        != (binding.get("device_id"), binding.get("inode"))
        or (named_root.st_dev, named_root.st_ino) != (held_root.st_dev, held_root.st_ino)
        or not stat.S_ISDIR(held_repository.st_mode)
        or not stat.S_ISDIR(named_repository.st_mode)
        or stat.S_IMODE(held_repository.st_mode) & 0o022
        or stat.S_IMODE(named_repository.st_mode) & 0o022
        or (held_repository.st_dev, held_repository.st_ino) != repository_binding
        or (named_repository.st_dev, named_repository.st_ino) != repository_binding
    ):
        raise AuthorityDeploymentError("Task12 held identity changed")


def _close_task12_context(context: Mapping[str, object]) -> None:
    for field in ("journal_fd", "repository_fd", "fixed_root_fd"):
        value = context.get(field)
        if type(value) is int and value >= 0:
            try:
                os.close(value)
            except OSError:
                pass


def _validate_task12_release_inputs(
    fixed_root: Path, *, authority: object | None = None,
) -> dict[str, object]:
    from . import generation_termination

    _validate_e4_fixed_root_pin(fixed_root)
    packet, binding, fixed_root_fd = _read_task12_packet(fixed_root)
    repository_fd = -1
    context: dict[str, object] = {"fixed_root_fd": fixed_root_fd}
    try:
        repository_root = _repository_root()
        repository_fd = os.open(
            repository_root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        repository_info = os.fstat(repository_fd)
        repository_named = os.stat(repository_root, follow_symlinks=False)
        if (
            not stat.S_ISDIR(repository_info.st_mode)
            or stat.S_IMODE(repository_info.st_mode) & 0o022
            or (repository_info.st_dev, repository_info.st_ino)
               != (repository_named.st_dev, repository_named.st_ino)
            or repository_info.st_uid != packet["repository_uid"]
            or repository_info.st_gid != packet["repository_gid"]
        ):
            raise AuthorityDeploymentError("Task12 repository identity is unsafe")
        context.update({
            "packet": packet,
            "fixed_root_binding": binding,
            "repository_fd": repository_fd,
            "repository_binding": (repository_info.st_dev, repository_info.st_ino),
        })

        if type(authority) is _TestCompletionAuthority:
            host_bytes = getattr(authority, "_task12_host_binding_bytes", None)
            approved_packet_digest = getattr(authority, "approved_task12_packet_digest", None)
            if type(host_bytes) is not bytes:
                raise AuthorityDeploymentError("test Authority host-binding capability is missing")
            host_binding = _validate_task12_host_binding(canonical_bytes=host_bytes)
        else:
            host_bytes, host_binding = _load_task12_host_binding()
            try:
                approved_packet_digest = generation_termination._read_approved_task12_packet_digest()
            except GenerationTerminationError as error:
                raise AuthorityDeploymentError("Task12 client packet pin is unavailable") from error
        if approved_packet_digest != packet["self_digest"]:
            raise AuthorityDeploymentError("Task12 client packet pin drifted")

        pushed_tree, _pushed_parents = _git_commit(
            commit_oid=str(packet["pushed_commit_oid"])
        )
        freeze_tree, _freeze_parents = _git_commit(
            commit_oid=str(packet["freeze_commit_oid"])
        )
        if pushed_tree != packet["pushed_tree_oid"] or freeze_tree != packet["freeze_tree_oid"]:
            raise AuthorityDeploymentError("Task12 packet commit/tree binding drifted")
        task10 = _validate_task10_evidence(pushed_tree_oid=str(packet["pushed_tree_oid"]))
        task11 = _validate_task11_review(
            task11_review_commit_oid=str(packet["task11_review_commit_oid"]),
            task11_review_tree_oid=str(packet["task11_review_tree_oid"]),
            pushed_commit_oid=str(packet["pushed_commit_oid"]),
            pushed_tree_oid=str(packet["pushed_tree_oid"]), task10=task10,
        )
        source_digest = _task12_source_digest_from_tree(
            pushed_tree_oid=str(packet["pushed_tree_oid"])
        )
        runtime_digest = _task12_runtime_digest_from_tree(
            pushed_tree_oid=str(packet["pushed_tree_oid"]), task10=task10
        )
        task10_binding = task10["binding"]
        task10_evidence = task10["evidence"]
        task10_review = task10["review"]
        if (
            task10_binding["freeze_commit_oid"] != packet["freeze_commit_oid"]
            or task10_binding["freeze_tree_oid"] != packet["freeze_tree_oid"]
            or task10["binding_digest"] != packet["task10_binding_digest"]
            or task11["digest"] != packet["task11_review_digest"]
            or source_digest != packet["source_digest"]
            or task10_evidence["source_digest"] != source_digest
            or runtime_digest != packet["runtime_digest"]
            or task10_review["post_switch_closure_digest"] != runtime_digest
        ):
            raise AuthorityDeploymentError("Task12 evidence binding drifted")

        if _TASK9_PATHS != _EXPECTED_TASK9_PATHS:
            raise AuthorityDeploymentError("fixed Task9 Git paths drifted")
        blobs = {
            path: _git_blob_at_tree(
                tree_oid=str(packet["pushed_tree_oid"]), path=path, required_mode="100644"
            ) for path in _TASK9_PATHS
        }
        for path, field in _TASK9_PACKET_DIGEST_FIELDS.items():
            if _digest(blobs[path]) != packet[field]:
                raise AuthorityDeploymentError("fixed Task9 Git input digest drifted")

        contract_digest = _task12_authority_contract_digest(authority=authority)
        contract = (
            authority._task12_contract
            if type(authority) is _TestCompletionAuthority
            else _task12_authority_contract()
        )
        if type(contract) is not AuthorityDeploymentContract:
            raise AuthorityDeploymentError("Task12 Authority contract is invalid")
        stable = contract.as_mapping()
        rebuilt = _rebuild_task12_host_binding(
            repository_fd=repository_fd, fixed_root_fd=fixed_root_fd,
            socket_path=contract.socket_path, pins=host_binding,
        )
        if (
            _canonical(rebuilt) != host_bytes
            or rebuilt["self_digest"] != packet["host_binding_digest"]
            or packet["authority_contract_digest"] != contract_digest
            or packet["authority_socket_path"] != str(contract.socket_path)
            or packet["expected_authority_peer_uid"] != contract.service_uid
            or packet["expected_authority_peer_gid"] != contract.service_gid
            or host_binding["expected_authority_peer_uid"] != contract.service_uid
            or host_binding["expected_authority_peer_gid"] != contract.service_gid
            or host_binding["authority_socket_owner_id"] != contract.service_uid
            or host_binding["authority_socket_group_id"] != contract.socket_access_gid
            or host_binding["authority_socket_mode"] != int(str(stable["socket_mode"]), 8)
            or host_binding["fixed_root_path"] != str(fixed_root)
            or host_binding["repository_root_path"] != str(repository_root)
            or host_binding["fixed_root_owner_id"] != packet["repository_uid"]
            or host_binding["fixed_root_group_id"] != packet["repository_gid"]
            or host_binding["repository_owner_id"] != packet["repository_uid"]
            or host_binding["repository_group_id"] != packet["repository_gid"]
        ):
            raise AuthorityDeploymentError("Task12 host/Authority binding drifted")
        if type(authority) is not _TestCompletionAuthority:
            configured = generation_termination.configured_e4_fixed_root()
            if configured != fixed_root:
                raise AuthorityDeploymentError("Task12 configured fixed root drifted")
            context["authority_socket_identity"] = _validate_authority_socket_for_request(
                socket_path=contract.socket_path, pins=host_binding
            )
        context.update({
            "task9_inputs": blobs, "task10": task10, "task11": task11,
            "host_binding": host_binding, "host_binding_bytes": host_bytes,
            "authority_contract": contract,
        })
        _assert_task12_held_identities(context, fixed_root)
        return context
    except Exception:
        if repository_fd >= 0:
            context["repository_fd"] = repository_fd
        _close_task12_context(context)
        raise


def _e4_initial_release_failpoint(_label: str) -> None:
    """Private crash-test seam; production execution is a no-op."""


def _e4_dual_continuation_failpoint(_label: str) -> None:
    """Private continuation crash-test seam; production execution is a no-op."""


_E4_INITIAL_JOURNAL_NAMES = frozenset({
    "journal.json", "core.json", "prepare-record.json", "final-candidate.json",
    "fixed-root-binding.json", "task12-packet.bin", "lock-before.bin",
    "lock-after.bin", "active-state-before.bin", "active-state-after.bin",
    "first-reservation-intent.bin", "permit-envelope.bin",
    "permit-marker-after.bin", "canary-header-before.bin",
    "canary-header-after.bin", "canary-snapshot-before.bin",
    "canary-snapshot-after.bin", "canary-history-before.bin",
    "canary-history-after.bin", "canary-head-before.bin", "canary-head-after.bin",
    "screen-header-before.bin", "screen-header-after.bin", "screen-snapshot-before.bin",
    "screen-snapshot-after.bin", "screen-history-before.bin",
    "screen-history-after.bin", "screen-head-before.bin", "screen-head-after.bin",
})


class _Task12DescriptorPath:
    """A single basename resolved only below an already-held directory fd."""

    def __init__(self, directory_fd: int, name: str) -> None:
        if (
            type(directory_fd) is not int
            or directory_fd < 0
            or type(name) is not str
            or not name
            or "/" in name
            or name in {".", ".."}
            or "\x00" in name
        ):
            raise AuthorityDeploymentError("Task12 descriptor path is invalid")
        self.directory_fd = directory_fd
        self.name = name

    def _stat(self) -> os.stat_result:
        return os.stat(
            self.name, dir_fd=self.directory_fd, follow_symlinks=False
        )

    def exists(self) -> bool:
        try:
            self._stat()
            return True
        except FileNotFoundError:
            return False

    def is_file(self) -> bool:
        try:
            return stat.S_ISREG(self._stat().st_mode)
        except OSError:
            return False

    def is_symlink(self) -> bool:
        try:
            return stat.S_ISLNK(self._stat().st_mode)
        except OSError:
            return False

    def stat(self) -> os.stat_result:
        return self._stat()

    def unlink(self) -> None:
        os.unlink(self.name, dir_fd=self.directory_fd)


class _Task12DescriptorDirectory:
    """Borrow a verified directory fd and expose only fd-relative children."""

    def __init__(self, directory_fd: int) -> None:
        if type(directory_fd) is not int or directory_fd < 0:
            raise AuthorityDeploymentError("Task12 directory descriptor is invalid")
        self.directory_fd = directory_fd

    def __truediv__(self, name: str) -> _Task12DescriptorPath:
        return _Task12DescriptorPath(self.directory_fd, name)

    def iterdir(self) -> tuple[_Task12DescriptorPath, ...]:
        return tuple(self / name for name in os.listdir(self.directory_fd))


def _task12_transaction_directory(
    context: Mapping[str, object], *, create: bool
) -> _Task12DescriptorDirectory:
    if type(context) is not dict:
        raise AuthorityDeploymentError("Task12 transaction context is immutable")
    existing = context.get("journal_fd")
    if type(existing) is int and existing >= 0:
        return _Task12DescriptorDirectory(existing)
    root_fd = context.get("fixed_root_fd")
    if type(root_fd) is not int or root_fd < 0:
        raise AuthorityDeploymentError("Task12 held root is unavailable")
    name = ".e4-dual-ledger-transition"
    created = False
    if create:
        try:
            os.mkdir(name, 0o700, dir_fd=root_fd)
            created = True
        except FileExistsError:
            pass
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(name, flags, dir_fd=root_fd)
        held = os.fstat(fd)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISDIR(held.st_mode)
            or stat.S_IMODE(held.st_mode) != 0o700
            or held.st_uid != os.getuid()
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        if created:
            try:
                os.rmdir(name, dir_fd=root_fd)
            except OSError:
                pass
        raise AuthorityDeploymentError("Task12 transaction journal is unsafe") from error
    context["journal_fd"] = fd
    if created:
        os.fsync(root_fd)
    return _Task12DescriptorDirectory(fd)


def _initial_journal_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return _digest(_canonical(body))


def _write_initial_journal(path: Path, value: dict[str, object]) -> None:
    value["self_digest"] = _initial_journal_digest(value)
    _atomic_private_write(path, _canonical(value))


def _task9_ledger_header(payload: bytes, *, phase: str) -> dict[str, object]:
    try:
        frozen = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("fixed Task9 ledger header is invalid") from error
    if (
        type(frozen) is not dict
        or frozen.get("record_type") != "stage_d_e4_task9_ledger_header_freeze_v1"
        or frozen.get("authorization_phase") != phase
        or type(frozen.get("ledger_header")) is not dict
        or frozen.get("ledger_header_digest") != frozen["ledger_header"].get("self_digest")
        or _canonical(frozen) != payload
    ):
        raise AuthorityDeploymentError("fixed Task9 ledger header is invalid")
    return dict(frozen["ledger_header"])


def _load_or_create_initial_ledger(
    *, root_fd: int, header: Mapping[str, object], phase: str
) -> dict[str, object]:
    from . import execution_ledger

    name = f"{execution_ledger._namespace(str(header['experiment_generation']), phase)}.json"
    if name in os.listdir(root_fd):
        return execution_ledger._read_state(root_fd, name)
    state = execution_ledger._dormant_e4_state_from_header(
        {
            "authorization_phase": phase,
            "experiment_generation": header["experiment_generation"],
            "schedule_digest": header["schedule_digest"],
            "schedule_slots": header["schedule_slots"],
        },
        authorization_phase=phase,
    )
    state = execution_ledger._write_state(
        root_fd,
        name,
        state,
        create=True,
    )
    _e4_initial_release_failpoint(f"{phase}-ledger-created")
    return state


def _build_initial_release_result(
    *,
    candidate: Mapping[str, object],
    state: Mapping[str, object],
    binding: Mapping[str, object],
    packet: Mapping[str, object],
) -> dict[str, object]:
    result = {
        "active_state_self_digest": state["self_digest"],
        "authority_uid": state["authority_uid"],
        "canary_conservative_model_call_count": state["canary_conservative_model_call_count"],
        "canary_ledger_head_self_digest": state["canary_ledger_head_self_digest"],
        "canary_ledger_self_digest": state["canary_ledger_self_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "current_external_monotonic_head": state["current_external_monotonic_head"],
        "fixed_root_binding_digest": binding["self_digest"],
        "previous_external_monotonic_head": state["previous_external_monotonic_head"],
        "publication_status": "committed",
        "record_type": "stage_d_e4_initial_release_result_v1",
        "schema_version": 1,
        "screen_conservative_model_call_count": state["screen_conservative_model_call_count"],
        "screen_ledger_head_self_digest": state["screen_ledger_head_self_digest"],
        "screen_ledger_self_digest": state["screen_ledger_self_digest"],
        "self_digest": "",
        "task12_packet_digest": packet["self_digest"],
    }
    result["self_digest"] = _execution_state_digest(result)
    return result


def _initial_release_transaction(
    *, fixed_root: Path, context: Mapping[str, object], authority: object
) -> dict[str, object]:
    from . import execution_ledger
    from .external_execution_lock import (
        E3_GENERATION,
        _validate_record as validate_lock_record,
        external_execution_lock_self_digest,
    )

    packet = context["packet"]
    binding = context["fixed_root_binding"]
    inputs = context["task9_inputs"]
    if (
        type(packet) is not dict
        or type(binding) is not dict
        or type(inputs) is not dict
        or type(authority) not in {_TestCompletionAuthority, ExternalCompletionAuthority}
    ):
        raise AuthorityDeploymentError("e4 initial release transaction context is invalid")
    if getattr(authority, "approved_task12_packet_digest", None) != packet["self_digest"]:
        raise AuthorityDeploymentError("Authority Task12 packet pin drifted")
    canary_header = _task9_ledger_header(
        inputs[_EXPECTED_TASK9_PATHS[2]], phase="canary"
    )
    screen_header = _task9_ledger_header(
        inputs[_EXPECTED_TASK9_PATHS[3]], phase="screen"
    )
    _assert_task12_held_identities(context, fixed_root)
    root_fd = context["fixed_root_fd"]
    root_directory = _Task12DescriptorDirectory(root_fd)
    mutex_fd = -1
    try:
        _assert_task12_held_identities(context, fixed_root)
        mutex_fd = os.dup(root_fd)
        held = os.fstat(mutex_fd)
        if (
            not stat.S_ISDIR(held.st_mode)
            or stat.S_IMODE(held.st_mode) != binding["mode"]
            or held.st_uid != binding["owner_id"]
            or held.st_gid != binding["group_id"]
            or (held.st_dev, held.st_ino)
            != (binding["device_id"], binding["inode"])
        ):
            raise OSError
        fcntl.flock(mutex_fd, fcntl.LOCK_EX)
        _assert_task12_held_identities(context, fixed_root)
        journal_preexisting = ".e4-dual-ledger-transition" in os.listdir(root_fd)
        journal = _task12_transaction_directory(context, create=True)
        if not journal_preexisting:
            _assert_task12_held_identities(context, fixed_root)
            _e4_initial_release_failpoint("root-created")
        if any(path.name not in _E4_INITIAL_JOURNAL_NAMES for path in journal.iterdir()):
            raise AuthorityDeploymentError("e4 initial release journal has a foreign sibling")
        status_path = journal / "journal.json"
        if status_path.exists():
            try:
                status = json.loads(_private_file_bytes(status_path).decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityDeploymentError("e4 initial release journal is invalid") from error
            if type(status) is not dict or set(status) != {
                "authority_expected_previous_head", "authority_prepare_record_digest",
                "authority_prepare_token_digest", "authority_reserved_next_head",
                "candidate_digest", "core_digest", "fixed_root_binding_digest",
                "journal_state", "prepare_attempted", "publication_bitmap", "record_type",
                "schema_version", "self_digest", "task12_packet_digest", "transition_kind",
            } or status.get("self_digest") != _initial_journal_digest(status):
                raise AuthorityDeploymentError("e4 initial release journal is invalid")
            if status.get("journal_state") == "finalized":
                _verify_current_e4_external_execution_anchor(
                    fixed_root=fixed_root, context=context, authority=authority
                )
                try:
                    final_candidate = json.loads(
                        _private_file_bytes(journal / "final-candidate.json").decode("utf-8")
                    )
                    final_state = json.loads(
                        _private_file_bytes(
                            root_directory / "authority-execution-state.json"
                        ).decode("utf-8")
                    )
                except (UnicodeError, json.JSONDecodeError) as error:
                    raise AuthorityDeploymentError("e4 finalized release is invalid") from error
                return _build_initial_release_result(
                    candidate=final_candidate,
                    state=final_state,
                    binding=binding,
                    packet=packet,
                )
        else:
            status = {
                "authority_expected_previous_head": None,
                "authority_prepare_record_digest": None,
                "authority_prepare_token_digest": None,
                "authority_reserved_next_head": None,
                "candidate_digest": None,
                "core_digest": None,
                "fixed_root_binding_digest": binding["self_digest"],
                "journal_state": "journal-created",
                "prepare_attempted": False,
                "publication_bitmap": {
                    "lock": False, "canary_header": False, "canary_history": False,
                    "canary_snapshot": False, "canary_head": False,
                    "screen_header": False, "screen_history": False,
                    "screen_snapshot": False, "screen_head": False,
                    "permit_marker": True, "active_state": False,
                },
                "record_type": "stage_d_e4_dual_ledger_transition_journal_v1",
                "schema_version": 1,
                "self_digest": "",
                "task12_packet_digest": packet["self_digest"],
                "transition_kind": "initial-release",
            }
            _write_initial_journal(status_path, status)

        canary_before_path = journal / "canary-snapshot-before.bin"
        screen_before_path = journal / "screen-snapshot-before.bin"
        if canary_before_path.exists() and screen_before_path.exists():
            try:
                canary_before = execution_ledger._validate_state(
                    json.loads(_private_file_bytes(canary_before_path).decode("utf-8"))
                )
                screen_before = execution_ledger._validate_state(
                    json.loads(_private_file_bytes(screen_before_path).decode("utf-8"))
                )
            except (UnicodeError, json.JSONDecodeError, ValueError) as error:
                raise AuthorityDeploymentError("e4 initial release ledger before image is invalid") from error
        else:
            canary_before = _load_or_create_initial_ledger(
                root_fd=root_fd, header=canary_header, phase="canary"
            )
            screen_before = _load_or_create_initial_ledger(
                root_fd=root_fd, header=screen_header, phase="screen"
            )
        if (
            canary_before.get("phase_state") != "unopened"
            or screen_before.get("phase_state") != "unopened"
            or canary_before.get("external_monotonic_head_digest") is not None
            or screen_before.get("external_monotonic_head_digest") is not None
        ):
            raise AuthorityDeploymentError("e4 initial release ledger before image drifted")
        if not status["prepare_attempted"]:
            status["journal_state"] = "ledgers-created"
            _write_initial_journal(status_path, status)

        before = {
            **execution_ledger._ledger_image(canary_header, canary_before),
            **execution_ledger._ledger_image(screen_header, screen_before),
        }
        lock_path = root_directory / "external-execution-lock.json"
        try:
            saved_lock_before = journal / "lock-before.bin"
            lock_before_bytes = _private_file_bytes(
                saved_lock_before if saved_lock_before.exists() else lock_path,
                maximum=16_384,
            )
            lock_before = validate_lock_record(json.loads(lock_before_bytes.decode("utf-8")))
        except (UnicodeError, json.JSONDecodeError, ValueError, OSError) as error:
            raise AuthorityDeploymentError("e4 initial release lock before image is invalid") from error
        if (
            lock_before["revision"] != packet["lock_before_revision"]
            or lock_before["self_digest"] != packet["lock_before_self_digest"]
            or lock_before["external_monotonic_head_digest"] is not None
            or lock_before["dormant_only"] is not True
        ):
            raise AuthorityDeploymentError("e4 initial release lock binding drifted")

        before_payloads = {
            "fixed-root-binding.json": _canonical(binding),
            "task12-packet.bin": _canonical(packet),
            "lock-before.bin": lock_before_bytes,
            "canary-header-before.bin": before["canary_header_raw_bytes"],
            "canary-snapshot-before.bin": before["canary_raw_bytes"],
            "canary-history-before.bin": before["canary_history_raw_bytes"],
            "canary-head-before.bin": before["canary_head_raw_bytes"],
            "screen-header-before.bin": before["screen_header_raw_bytes"],
            "screen-snapshot-before.bin": before["screen_raw_bytes"],
            "screen-history-before.bin": before["screen_history_raw_bytes"],
            "screen-head-before.bin": before["screen_head_raw_bytes"],
        }
        for name, payload in before_payloads.items():
            path = journal / name
            if path.exists():
                if _private_file_bytes(path) != payload:
                    raise AuthorityDeploymentError("e4 initial release before sibling drifted")
            else:
                _atomic_private_write(path, payload)
                _e4_initial_release_failpoint(name.removesuffix(".bin").removesuffix(".json") + "-fsynced")
        if not status["prepare_attempted"]:
            status["journal_state"] = "before-persisted"
            _write_initial_journal(status_path, status)

        derived = execution_ledger._derive_e4_dual_ledger_after_images(
            before=before, transition_kind="initial-release"
        )
        business = {
            "attempt_ordinal": None,
            "canary_conservative_model_call_count": 0,
            "canary_finalized": False,
            "canary_ledger_header_digest": canary_header["self_digest"],
            "canary_ledger_revision": derived["canary_state"]["revision"],
            "canary_model_call_cap": 1,
            "canary_phase_state": "open",
            "canary_schedule_digest": canary_header["schedule_digest"],
            "evidence_root_digest": None,
            "experiment_generation": canary_header["experiment_generation"],
            "first_reservation_intent_digest": None,
            "generation_call_count_before_phase": 0,
            "generation_model_call_cap": 41,
            "issue_event_digest": None,
            "lock_after_revision": int(lock_before["revision"]) + 1,
            "permit_consume_marker_self_digest": None,
            "permit_digest": None,
            "receipt_digest": None,
            "runtime_commit": packet["pushed_commit_oid"],
            "runtime_digest": packet["runtime_digest"],
            "screen_conservative_model_call_count": 0,
            "screen_ledger_header_digest": screen_header["self_digest"],
            "screen_ledger_revision": screen_before["revision"],
            "screen_model_call_cap": 40,
            "screen_phase_state": "unopened",
            "screen_schedule_digest": screen_header["schedule_digest"],
            "selected_phase": "canary",
            "source_digest": packet["source_digest"],
            "state_revision": int(lock_before["revision"]) + 1,
            "transition_kind": "initial-release",
        }
        core = {
            "active_state_before_bytes_digest": None,
            "canary_head_before_bytes_digest": _digest(before["canary_head_raw_bytes"]),
            "canary_header_before_bytes_digest": _digest(before["canary_header_raw_bytes"]),
            "canary_history_before_bytes_digest": _digest(before["canary_history_raw_bytes"]),
            "canary_snapshot_before_bytes_digest": _digest(before["canary_raw_bytes"]),
            "first_reservation_intent_bytes_digest": None,
            "fixed_root_binding_digest": binding["self_digest"],
            "lock_before_bytes_digest": _digest(lock_before_bytes),
            "permit_envelope_bytes_digest": None,
            "proposed_after_business": business,
            "record_type": "stage_d_e4_dual_ledger_transition_core_v1",
            "schema_version": 1,
            "screen_head_before_bytes_digest": _digest(before["screen_head_raw_bytes"]),
            "screen_header_before_bytes_digest": _digest(before["screen_header_raw_bytes"]),
            "screen_history_before_bytes_digest": _digest(before["screen_history_raw_bytes"]),
            "screen_snapshot_before_bytes_digest": _digest(before["screen_raw_bytes"]),
            "task12_packet_digest": packet["self_digest"],
            "test_only": False,
            "transition_kind": "initial-release",
        }
        core_bytes = _canonical(core)
        core_path = journal / "core.json"
        if core_path.exists():
            if _private_file_bytes(core_path) != core_bytes:
                raise AuthorityDeploymentError("e4 initial release core drifted")
        else:
            _atomic_private_write(core_path, core_bytes)
            status["core_digest"] = _digest(core_bytes)
            _write_initial_journal(status_path, status)
            _e4_initial_release_failpoint("core-fsynced")
        if not status["prepare_attempted"]:
            status["prepare_attempted"] = True
            status["journal_state"] = "prepare-attempted"
            _write_initial_journal(status_path, status)
            _e4_initial_release_failpoint("prepare-attempted-fsynced")

        _assert_task12_held_identities(context, fixed_root)
        current = authority.execution_anchor_current()
        current_head = current.get("current_external_monotonic_head")
        authority_uid = current.get("authority_uid")
        if (
            type(current_head) is not str or _DIGEST.fullmatch(current_head) is None
            or type(authority_uid) is not int or authority_uid < 0 or authority_uid == os.getuid()
        ):
            raise AuthorityDeploymentError("e4 initial release Authority current is invalid")
        candidate_authority_uid = (
            os.getuid() if type(authority) is _TestCompletionAuthority else authority_uid
        )
        prepare_path = journal / "prepare-record.json"
        if prepare_path.exists():
            try:
                prepare = json.loads(_private_file_bytes(prepare_path).decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityDeploymentError("e4 initial release prepare record is invalid") from error
        else:
            _assert_task12_held_identities(context, fixed_root)
            prepared = authority.execution_anchor_prepare(str(current_head), core)
            prepare = {"expected_previous_head": current_head, **dict(prepared)}
            _atomic_private_write(prepare_path, _canonical(prepare))
            status.update(
                authority_expected_previous_head=current_head,
                authority_prepare_record_digest=prepare.get("authority_prepare_record_digest"),
                authority_prepare_token_digest=prepare.get("prepare_token_digest"),
                authority_reserved_next_head=prepare.get("reserved_next_head"),
                journal_state="authority-prepared",
            )
            _write_initial_journal(status_path, status)
            _e4_initial_release_failpoint("prepare-response-fsynced")
        token = prepare.get("prepare_token")
        previous_head = prepare.get("expected_previous_head")
        reserved_head = prepare.get("reserved_next_head")
        if (
            type(token) is not str or re.fullmatch(r"[0-9a-f]{64}", token) is None
            or type(previous_head) is not str or _DIGEST.fullmatch(previous_head) is None
            or type(reserved_head) is not str or _DIGEST.fullmatch(reserved_head) is None
            or prepare.get("core_digest") != _digest(core_bytes)
            or prepare.get("prepare_token_digest") != _digest(token.encode("ascii"))
            or type(prepare.get("authority_prepare_record_digest")) is not str
            or _DIGEST.fullmatch(str(prepare["authority_prepare_record_digest"])) is None
        ):
            raise AuthorityDeploymentError("e4 initial release prepare response drifted")

        canary_after = dict(derived["canary_state"])
        canary_after.update(
            dormant_only=False,
            external_monotonic_head_digest=reserved_head,
            self_digest="",
        )
        canary_after["self_digest"] = execution_ledger._self_digest(canary_after)
        canary_after = execution_ledger._validate_state(canary_after)
        canary_image = execution_ledger._ledger_image(canary_header, canary_after)
        screen_image = execution_ledger._ledger_image(screen_header, screen_before)
        lock_after = dict(lock_before)
        lock_after.update(
            locked_generations=[E3_GENERATION],
            dormant_only=False,
            external_monotonic_head_digest=reserved_head,
            external_anchor_authority_uid=authority_uid,
            revision=int(lock_before["revision"]) + 1,
            self_digest="",
        )
        lock_after["self_digest"] = external_execution_lock_self_digest(lock_after)
        lock_after = validate_lock_record(lock_after)
        lock_after_bytes = _canonical(lock_after)
        canary_head = json.loads(canary_image["canary_head_raw_bytes"].decode("utf-8"))
        screen_head = json.loads(screen_image["screen_head_raw_bytes"].decode("utf-8"))
        active_state = build_e4_authority_execution_state_v2(binding={
            **business,
            "authority_uid": candidate_authority_uid,
            "canary_ledger_head_self_digest": canary_head["self_digest"],
            "canary_ledger_self_digest": canary_after["self_digest"],
            "current_external_monotonic_head": reserved_head,
            "lock_after_self_digest": lock_after["self_digest"],
            "lock_before_revision": lock_before["revision"],
            "lock_before_self_digest": lock_before["self_digest"],
            "previous_external_monotonic_head": previous_head,
            "publication_status": "committed",
            "screen_ledger_head_self_digest": screen_head["self_digest"],
            "screen_ledger_self_digest": screen_before["self_digest"],
            "test_only": False,
            "transition_core_digest": _digest(core_bytes),
        })
        active_bytes = _canonical(active_state)
        after_payloads = {
            "lock-after.bin": lock_after_bytes,
            "canary-header-after.bin": canary_image["canary_header_raw_bytes"],
            "canary-snapshot-after.bin": canary_image["canary_raw_bytes"],
            "canary-history-after.bin": canary_image["canary_history_raw_bytes"],
            "canary-head-after.bin": canary_image["canary_head_raw_bytes"],
            "screen-header-after.bin": screen_image["screen_header_raw_bytes"],
            "screen-snapshot-after.bin": screen_image["screen_raw_bytes"],
            "screen-history-after.bin": screen_image["screen_history_raw_bytes"],
            "screen-head-after.bin": screen_image["screen_head_raw_bytes"],
            "active-state-after.bin": active_bytes,
        }
        for name, payload in after_payloads.items():
            path = journal / name
            if path.exists():
                if _private_file_bytes(path) != payload:
                    raise AuthorityDeploymentError("e4 initial release final sibling drifted")
            else:
                _atomic_private_write(path, payload)
                _e4_initial_release_failpoint(name.removesuffix(".bin") + "-fsynced")

        candidate = {
            "active_state_before_bytes_digest": None,
            "authority_prepare_record_digest": prepare["authority_prepare_record_digest"],
            "canary_head_before_bytes_digest": core["canary_head_before_bytes_digest"],
            "canary_header_before_bytes_digest": core["canary_header_before_bytes_digest"],
            "canary_history_before_bytes_digest": core["canary_history_before_bytes_digest"],
            "canary_snapshot_before_bytes_digest": core["canary_snapshot_before_bytes_digest"],
            "candidate_digest": "",
            "core_digest": _digest(core_bytes),
            "expected_previous_head": previous_head,
            "final_active_state": active_state,
            "final_active_state_bytes_digest": _digest(active_bytes),
            "final_active_state_self_digest": active_state["self_digest"],
            "final_canary_head": canary_head,
            "final_canary_head_bytes_digest": _digest(canary_image["canary_head_raw_bytes"]),
            "final_canary_head_self_digest": canary_head["self_digest"],
            "final_canary_header": canary_header,
            "final_canary_header_bytes_digest": _digest(canary_image["canary_header_raw_bytes"]),
            "final_canary_history_bytes_digest": _digest(canary_image["canary_history_raw_bytes"]),
            "final_canary_snapshot": canary_after,
            "final_canary_snapshot_bytes_digest": _digest(canary_image["canary_raw_bytes"]),
            "final_canary_snapshot_self_digest": canary_after["self_digest"],
            "final_lock": lock_after,
            "final_lock_bytes_digest": _digest(lock_after_bytes),
            "final_lock_self_digest": lock_after["self_digest"],
            "final_permit_consume_marker_bytes_digest": None,
            "final_screen_head": screen_head,
            "final_screen_head_bytes_digest": _digest(screen_image["screen_head_raw_bytes"]),
            "final_screen_head_self_digest": screen_head["self_digest"],
            "final_screen_header": screen_header,
            "final_screen_header_bytes_digest": _digest(screen_image["screen_header_raw_bytes"]),
            "final_screen_history_bytes_digest": _digest(screen_image["screen_history_raw_bytes"]),
            "final_screen_snapshot": screen_before,
            "final_screen_snapshot_bytes_digest": _digest(screen_image["screen_raw_bytes"]),
            "final_screen_snapshot_self_digest": screen_before["self_digest"],
            "first_reservation_intent_bytes_digest": None,
            "fixed_root_binding_digest": binding["self_digest"],
            "lock_before_bytes_digest": _digest(lock_before_bytes),
            "permit_envelope_bytes_digest": None,
            "prepare_token_digest": _digest(token.encode("ascii")),
            "record_type": "stage_d_e4_dual_ledger_transition_candidate_v1",
            "reserved_next_head": reserved_head,
            "schema_version": 1,
            "screen_head_before_bytes_digest": core["screen_head_before_bytes_digest"],
            "screen_header_before_bytes_digest": core["screen_header_before_bytes_digest"],
            "screen_history_before_bytes_digest": core["screen_history_before_bytes_digest"],
            "screen_snapshot_before_bytes_digest": core["screen_snapshot_before_bytes_digest"],
            "task12_packet_digest": packet["self_digest"],
            "test_only": False,
            "transition_kind": "initial-release",
        }
        candidate["candidate_digest"] = _candidate_digest(candidate)
        candidate_bytes = _canonical(candidate)
        candidate_path = journal / "final-candidate.json"
        if candidate_path.exists():
            if _private_file_bytes(candidate_path) != candidate_bytes:
                raise AuthorityDeploymentError("e4 initial release candidate drifted")
        else:
            _atomic_private_write(candidate_path, candidate_bytes)
            status["candidate_digest"] = candidate["candidate_digest"]
            status["journal_state"] = "candidate-persisted"
            _write_initial_journal(status_path, status)
            _e4_initial_release_failpoint("candidate-fsynced")
        _assert_task12_held_identities(context, fixed_root)
        current = authority.execution_anchor_current()
        if current.get("current_external_monotonic_head") == previous_head:
            _assert_task12_held_identities(context, fixed_root)
            current = authority.execution_anchor_commit(str(token), candidate)
            status["journal_state"] = "authority-committed"
            _write_initial_journal(status_path, status)
            _e4_initial_release_failpoint("authority-committed")
        if (
            current.get("current_external_monotonic_head") != reserved_head
            or current.get("candidate_digest") != candidate["candidate_digest"]
        ):
            raise AuthorityDeploymentError("e4 initial release Authority history drifted")

        publications = (
            ("lock", lock_path, lock_after_bytes),
            ("canary_history", root_directory / canary_image["canary_history_name"], canary_image["canary_history_raw_bytes"]),
            ("canary_snapshot", root_directory / f"{execution_ledger._namespace(str(canary_header['experiment_generation']), 'canary')}.json", canary_image["canary_raw_bytes"]),
            ("canary_head", root_directory / canary_image["canary_head_name"], canary_image["canary_head_raw_bytes"]),
        )
        for bit, path, payload in publications:
            _assert_task12_held_identities(context, fixed_root)
            if path.exists() and _private_file_bytes(path) == payload:
                pass
            else:
                _atomic_private_write(path, payload)
            status["publication_bitmap"][bit] = True
            if bit == "lock":
                status["journal_state"] = "lock-published"
                _write_initial_journal(status_path, status)
                _e4_initial_release_failpoint("lock-published")
        status["journal_state"] = "canary-published"
        _write_initial_journal(status_path, status)
        _e4_initial_release_failpoint("canary-published")
        for key in ("history", "snapshot", "head"):
            if before[f"screen_{'raw_bytes' if key == 'snapshot' else key + '_raw_bytes'}"] != screen_image[f"screen_{'raw_bytes' if key == 'snapshot' else key + '_raw_bytes'}"]:
                raise AuthorityDeploymentError("e4 initial release Screen bytes drifted")
            status["publication_bitmap"][f"screen_{key}"] = True
        if (
            before["canary_header_raw_bytes"] != canary_image["canary_header_raw_bytes"]
            or before["screen_header_raw_bytes"] != screen_image["screen_header_raw_bytes"]
        ):
            raise AuthorityDeploymentError("e4 initial release header bytes drifted")
        status["publication_bitmap"]["canary_header"] = True
        status["publication_bitmap"]["screen_header"] = True
        status["journal_state"] = "screen-verified-or-published"
        _write_initial_journal(status_path, status)
        _e4_initial_release_failpoint("screen-verified-or-published")
        active_path = root_directory / "authority-execution-state.json"
        _assert_task12_held_identities(context, fixed_root)
        if active_path.exists() and _private_file_bytes(active_path) != active_bytes:
            raise AuthorityDeploymentError("e4 initial release active state drifted")
        if not active_path.exists():
            _atomic_private_write(active_path, active_bytes)
        status["publication_bitmap"]["active_state"] = True
        status["journal_state"] = "active-state-published"
        _write_initial_journal(status_path, status)
        _e4_initial_release_failpoint("active-state-published")
        status["journal_state"] = "finalized"
        _write_initial_journal(status_path, status)
        _e4_initial_release_failpoint("final-journal-fsynced")
        _assert_task12_held_identities(context, fixed_root)
        final_current = authority.execution_anchor_current()
        if (
            final_current.get("current_external_monotonic_head") != reserved_head
            or final_current.get("candidate_digest") != candidate["candidate_digest"]
        ):
            raise AuthorityDeploymentError("e4 initial release final Authority history drifted")
        return _build_initial_release_result(
            candidate=candidate,
            state=active_state,
            binding=binding,
            packet=packet,
        )
    except OSError as error:
        raise AuthorityDeploymentError("e4 initial release mutex is unsafe") from error
    finally:
        if mutex_fd >= 0:
            os.close(mutex_fd)


def _e4_live_ledger_image(
    *, root_fd: int, header: Mapping[str, object], phase: str
) -> dict[str, object]:
    from . import execution_ledger

    name = (
        f"{execution_ledger._namespace(str(header['experiment_generation']), phase)}.json"
    )
    state = execution_ledger._read_state(root_fd, name)
    image = execution_ledger._ledger_image(header, state)
    history = execution_ledger._read_named_payload(
        root_fd, str(image[f"{phase}_history_name"])
    )
    snapshot = execution_ledger._read_named_payload(root_fd, name)
    head = execution_ledger._read_named_payload(
        root_fd, str(image[f"{phase}_head_name"])
    )
    if (
        history != image[f"{phase}_history_raw_bytes"]
        or snapshot != image[f"{phase}_raw_bytes"]
        or head != image[f"{phase}_head_raw_bytes"]
    ):
        raise AuthorityDeploymentError("e4 live ledger artifacts diverged")
    return image


def _e4_dual_continuation_transaction(
    *,
    fixed_root: Path,
    context: Mapping[str, object],
    authority: object,
    transition_kind: str,
    proposed_after_business: Mapping[str, object],
    first_reservation_intent_bytes: bytes | None,
    permit_envelope_bytes: bytes | None,
    permit_marker_bytes: bytes | None,
) -> dict[str, object]:
    from . import execution_ledger
    from .external_execution_lock import (
        _validate_record as validate_lock_record,
        external_execution_lock_self_digest,
    )

    packet = context.get("packet")
    binding = context.get("fixed_root_binding")
    inputs = context.get("task9_inputs")
    pending = _E4_PENDING_LEDGER_AFTER.get()
    is_first = transition_kind == "reserve_first_e4_attempt"
    if (
        type(packet) is not dict
        or type(binding) is not dict
        or type(inputs) is not dict
        or type(authority) not in {_TestCompletionAuthority, ExternalCompletionAuthority}
        or type(pending) is not dict
        or set(pending) != {"phase", "state"}
        or type(pending["phase"]) is not str
        or type(pending["state"]) is not dict
        or type(proposed_after_business) is not dict
        or set(proposed_after_business) != _E4_DUAL_BUSINESS_FIELDS
        or permit_marker_bytes is not None
        or is_first
        != (
            type(first_reservation_intent_bytes) is bytes
            and type(permit_envelope_bytes) is bytes
        )
        or (
            not is_first
            and (
                first_reservation_intent_bytes is not None
                or permit_envelope_bytes is not None
            )
        )
    ):
        raise AuthorityDeploymentError("e4 dual-ledger continuation context is invalid")
    if (
        getattr(authority, "approved_task12_packet_digest", None)
        != packet["self_digest"]
    ):
        raise AuthorityDeploymentError("Authority Task12 packet pin drifted")
    canary_header = _task9_ledger_header(
        inputs[_EXPECTED_TASK9_PATHS[2]], phase="canary"
    )
    screen_header = _task9_ledger_header(
        inputs[_EXPECTED_TASK9_PATHS[3]], phase="screen"
    )
    headers = {"canary": canary_header, "screen": screen_header}
    phase = str(pending["phase"])
    if phase not in {"canary", "screen"}:
        raise AuthorityDeploymentError("e4 continuation selected phase is invalid")
    journal_states = (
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
    journal_state_order = {
        state: index for index, state in enumerate(journal_states)
    }
    marker_journal_states = {
        "permit-marker-planned",
        "permit-marker-temp-created",
        "permit-marker-bytes-fsynced",
        "permit-marker-linked",
        "marker-directory-fsynced",
        "permit-consumed",
    }
    legal_candidate_states = {
        "candidate-persisted",
        "authority-committed",
        "lock-published",
        "canary-published",
        "screen-verified-or-published",
        "active-state-published",
        "finalized",
    }
    if is_first:
        legal_candidate_states.update(marker_journal_states)
    bitmap_keys = {
        "lock",
        "canary_header",
        "canary_history",
        "canary_snapshot",
        "canary_head",
        "screen_header",
        "screen_history",
        "screen_snapshot",
        "screen_head",
        "permit_marker",
        "active_state",
    }

    def expected_journal_bitmap(state: str) -> dict[str, bool]:
        expected = {key: False for key in bitmap_keys}
        expected["permit_marker"] = not is_first
        if (
            is_first
            and journal_state_order[state]
            >= journal_state_order["permit-consumed"]
        ):
            expected["permit_marker"] = True
        if journal_state_order[state] >= journal_state_order["lock-published"]:
            expected["lock"] = True
        if journal_state_order[state] >= journal_state_order["canary-published"]:
            for bit in ("header", "history", "snapshot", "head"):
                expected[f"canary_{bit}"] = True
        if (
            journal_state_order[state]
            >= journal_state_order["screen-verified-or-published"]
        ):
            for bit in ("header", "history", "snapshot", "head"):
                expected[f"screen_{bit}"] = True
        if (
            journal_state_order[state]
            >= journal_state_order["active-state-published"]
        ):
            expected["active_state"] = True
        return expected

    mutex_fd = -1
    try:
        _assert_task12_held_identities(context, fixed_root)
        root_fd = context["fixed_root_fd"]
        root_directory = _Task12DescriptorDirectory(root_fd)
        _assert_task12_held_identities(context, fixed_root)
        mutex_fd = os.dup(root_fd)
        held = os.fstat(mutex_fd)
        if (
            not stat.S_ISDIR(held.st_mode)
            or stat.S_IMODE(held.st_mode) != binding["mode"]
            or held.st_uid != binding["owner_id"]
            or held.st_gid != binding["group_id"]
            or (held.st_dev, held.st_ino)
            != (binding["device_id"], binding["inode"])
        ):
            raise OSError
        fcntl.flock(mutex_fd, fcntl.LOCK_EX)
        _assert_task12_held_identities(context, fixed_root)
        journal = _task12_transaction_directory(context, create=False)
        if any(path.name not in _E4_INITIAL_JOURNAL_NAMES for path in journal.iterdir()):
            raise AuthorityDeploymentError("e4 continuation journal has a foreign sibling")
        status_path = journal / "journal.json"
        status: dict[str, object] | None = None
        if status_path.exists():
            try:
                candidate_status = json.loads(
                    _private_file_bytes(status_path).decode("utf-8")
                )
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityDeploymentError(
                    "e4 continuation journal is invalid"
                ) from error
            if (
                type(candidate_status) is not dict
                or set(candidate_status)
                != {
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
                }
                or candidate_status.get("self_digest")
                != _initial_journal_digest(candidate_status)
            ):
                raise AuthorityDeploymentError("e4 continuation journal is invalid")
            status = candidate_status
        if status is not None:
            candidate_state = status.get("journal_state")
            bitmap = status.get("publication_bitmap")
            candidate_exists = (journal / "final-candidate.json").exists()
            if (
                type(candidate_state) is not str
                or candidate_state not in journal_state_order
                or (not is_first and candidate_state in marker_journal_states)
                or type(bitmap) is not dict
                or set(bitmap) != bitmap_keys
                or any(type(value) is not bool for value in bitmap.values())
                or bitmap != expected_journal_bitmap(candidate_state)
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation journal state is invalid"
                )
            authority_fields = (
                "authority_expected_previous_head",
                "authority_prepare_record_digest",
                "authority_prepare_token_digest",
                "authority_reserved_next_head",
            )
            authority_values = tuple(status[field] for field in authority_fields)
            core_digest = status.get("core_digest")
            candidate_digest = status.get("candidate_digest")
            early_states = {"journal-created", "ledgers-created"}
            if candidate_state in early_states:
                metadata_valid = (
                    status.get("prepare_attempted") is False
                    and core_digest is None
                    and all(value is None for value in authority_values)
                )
            elif candidate_state == "before-persisted":
                metadata_valid = (
                    status.get("prepare_attempted") is False
                    and type(core_digest) is str
                    and _DIGEST.fullmatch(core_digest) is not None
                    and all(value is None for value in authority_values)
                )
            elif candidate_state == "prepare-attempted":
                metadata_valid = (
                    status.get("prepare_attempted") is True
                    and type(core_digest) is str
                    and _DIGEST.fullmatch(core_digest) is not None
                    and all(value is None for value in authority_values)
                )
            else:
                metadata_valid = (
                    status.get("prepare_attempted") is True
                    and type(core_digest) is str
                    and _DIGEST.fullmatch(core_digest) is not None
                    and all(
                        type(value) is str and _DIGEST.fullmatch(value) is not None
                        for value in authority_values
                    )
                )
            pre_candidate_states = {
                "journal-created",
                "ledgers-created",
                "before-persisted",
                "prepare-attempted",
                "authority-prepared",
            }
            if not candidate_exists:
                presence_valid = (
                    candidate_state in pre_candidate_states
                    and candidate_digest is None
                )
            elif candidate_state == "authority-prepared":
                presence_valid = candidate_digest is None
            else:
                presence_valid = (
                    candidate_state in legal_candidate_states
                    and type(candidate_digest) is str
                    and _DIGEST.fullmatch(candidate_digest) is not None
                )
            if not metadata_valid or not presence_valid:
                raise AuthorityDeploymentError(
                    "e4 continuation journal stage is invalid"
                )
        if status is not None and status.get("journal_state") == "finalized":
            _verify_current_e4_external_execution_anchor(
                fixed_root=fixed_root, context=context, authority=authority
            )
            for child in journal.iterdir():
                if child.is_symlink() or not child.is_file():
                    raise AuthorityDeploymentError(
                        "e4 continuation finalized journal is unsafe"
                    )
                child.unlink()
            os.fsync(journal.directory_fd)
            status = None
        if status is None:
            status = {
                "authority_expected_previous_head": None,
                "authority_prepare_record_digest": None,
                "authority_prepare_token_digest": None,
                "authority_reserved_next_head": None,
                "candidate_digest": None,
                "core_digest": None,
                "fixed_root_binding_digest": binding["self_digest"],
                "journal_state": "journal-created",
                "prepare_attempted": False,
                "publication_bitmap": {
                    "lock": False,
                    "canary_header": False,
                    "canary_history": False,
                    "canary_snapshot": False,
                    "canary_head": False,
                    "screen_header": False,
                    "screen_history": False,
                    "screen_snapshot": False,
                    "screen_head": False,
                    "permit_marker": not is_first,
                    "active_state": False,
                },
                "record_type": "stage_d_e4_dual_ledger_transition_journal_v1",
                "schema_version": 1,
                "self_digest": "",
                "task12_packet_digest": packet["self_digest"],
                "transition_kind": transition_kind,
            }
            _write_initial_journal(status_path, status)
        elif (
            status.get("transition_kind") != transition_kind
            or status.get("fixed_root_binding_digest") != binding["self_digest"]
            or status.get("task12_packet_digest") != packet["self_digest"]
        ):
            raise AuthorityDeploymentError("e4 continuation recovery tuple drifted")

        core_path = journal / "core.json"
        before_names = (
            "fixed-root-binding.json",
            "task12-packet.bin",
            "lock-before.bin",
            "active-state-before.bin",
            "canary-header-before.bin",
            "canary-snapshot-before.bin",
            "canary-history-before.bin",
            "canary-head-before.bin",
            "screen-header-before.bin",
            "screen-snapshot-before.bin",
            "screen-history-before.bin",
            "screen-head-before.bin",
        )
        if core_path.exists():
            try:
                core_bytes = _private_file_bytes(core_path)
                core = json.loads(core_bytes.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityDeploymentError(
                    "e4 continuation saved core is invalid"
                ) from error
            if (
                type(core) is not dict
                or core.get("transition_kind") != transition_kind
                or core.get("proposed_after_business")
                != dict(proposed_after_business)
                or any(not (journal / name).is_file() for name in before_names)
            ):
                raise AuthorityDeploymentError("e4 continuation saved tuple drifted")
        else:
            before_images = {
                item: _e4_live_ledger_image(
                    root_fd=root_fd, header=headers[item], phase=item
                )
                for item in ("canary", "screen")
            }
            try:
                active_bytes = _private_file_bytes(
                    root_directory / "authority-execution-state.json"
                )
                active_raw = json.loads(active_bytes.decode("utf-8"))
                lock_bytes = _private_file_bytes(
                    root_directory / "external-execution-lock.json", maximum=16_384
                )
                lock_before = validate_lock_record(
                    json.loads(lock_bytes.decode("utf-8"))
                )
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
                raise AuthorityDeploymentError(
                    "e4 continuation before image is invalid"
                ) from error
            if type(active_raw) is not dict:
                raise AuthorityDeploymentError("e4 continuation active state is invalid")
            active_binding = {
                key: active_raw[key]
                for key in _E4_EXECUTION_STATE_V2_BINDING_FIELDS
                if key in active_raw
            }
            active = validate_e4_authority_execution_state_v2(
                active_raw, expected_binding=active_binding
            )
            selected_before = before_images[phase][f"{phase}_state"]
            proposed_state = execution_ledger._validate_state(pending["state"])
            if (
                proposed_state["authorization_phase"] != phase
                or proposed_state["revision"]
                != int(selected_before["revision"]) + 1
                or proposed_state["previous_revision_digest"]
                != selected_before["self_digest"]
                or proposed_state["external_monotonic_head_digest"]
                != active["current_external_monotonic_head"]
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation selected ledger delta is invalid"
                )
            core_business = dict(proposed_after_business)
            if is_first:
                core_business["permit_consume_marker_self_digest"] = None
            for field in _E4_DUAL_BUSINESS_FIELDS:
                if field == "transition_kind":
                    expected = transition_kind
                elif field == f"{phase}_ledger_revision":
                    expected = proposed_state["revision"]
                elif field == f"{phase}_conservative_model_call_count":
                    expected = proposed_state["conservative_model_call_count"]
                elif field == f"{phase}_phase_state":
                    expected = proposed_state["phase_state"]
                else:
                    continue
                if core_business[field] != expected:
                    raise AuthorityDeploymentError(
                        "e4 continuation business/ledger delta drifted"
                    )
            core = {
                "active_state_before_bytes_digest": _digest(active_bytes),
                "canary_head_before_bytes_digest": _digest(
                    before_images["canary"]["canary_head_raw_bytes"]
                ),
                "canary_header_before_bytes_digest": _digest(
                    before_images["canary"]["canary_header_raw_bytes"]
                ),
                "canary_history_before_bytes_digest": _digest(
                    before_images["canary"]["canary_history_raw_bytes"]
                ),
                "canary_snapshot_before_bytes_digest": _digest(
                    before_images["canary"]["canary_raw_bytes"]
                ),
                "first_reservation_intent_bytes_digest": (
                    _digest(first_reservation_intent_bytes) if is_first else None
                ),
                "fixed_root_binding_digest": binding["self_digest"],
                "lock_before_bytes_digest": _digest(lock_bytes),
                "permit_envelope_bytes_digest": (
                    _digest(permit_envelope_bytes) if is_first else None
                ),
                "proposed_after_business": core_business,
                "record_type": "stage_d_e4_dual_ledger_transition_core_v1",
                "schema_version": 1,
                "screen_head_before_bytes_digest": _digest(
                    before_images["screen"]["screen_head_raw_bytes"]
                ),
                "screen_header_before_bytes_digest": _digest(
                    before_images["screen"]["screen_header_raw_bytes"]
                ),
                "screen_history_before_bytes_digest": _digest(
                    before_images["screen"]["screen_history_raw_bytes"]
                ),
                "screen_snapshot_before_bytes_digest": _digest(
                    before_images["screen"]["screen_raw_bytes"]
                ),
                "task12_packet_digest": packet["self_digest"],
                "test_only": False,
                "transition_kind": transition_kind,
            }
            core_bytes = _canonical(core)
            status["journal_state"] = "ledgers-created"
            _write_initial_journal(status_path, status)
            before_payloads = {
                "fixed-root-binding.json": _canonical(binding),
                "task12-packet.bin": _canonical(packet),
                "lock-before.bin": lock_bytes,
                "active-state-before.bin": active_bytes,
                "canary-header-before.bin": before_images["canary"][
                    "canary_header_raw_bytes"
                ],
                "canary-snapshot-before.bin": before_images["canary"][
                    "canary_raw_bytes"
                ],
                "canary-history-before.bin": before_images["canary"][
                    "canary_history_raw_bytes"
                ],
                "canary-head-before.bin": before_images["canary"][
                    "canary_head_raw_bytes"
                ],
                "screen-header-before.bin": before_images["screen"][
                    "screen_header_raw_bytes"
                ],
                "screen-snapshot-before.bin": before_images["screen"][
                    "screen_raw_bytes"
                ],
                "screen-history-before.bin": before_images["screen"][
                    "screen_history_raw_bytes"
                ],
                "screen-head-before.bin": before_images["screen"][
                    "screen_head_raw_bytes"
                ],
                "core.json": core_bytes,
            }
            if is_first:
                before_payloads.update(
                    {
                        "first-reservation-intent.bin": first_reservation_intent_bytes,
                        "permit-envelope.bin": permit_envelope_bytes,
                    }
                )
            for name, payload in before_payloads.items():
                _atomic_private_write(journal / name, payload)
            status.update(
                core_digest=_digest(core_bytes), journal_state="before-persisted"
            )
            _write_initial_journal(status_path, status)
            _e4_dual_continuation_failpoint("continuation-before-persisted")

        try:
            core_bytes = _private_file_bytes(core_path)
            core = json.loads(core_bytes.decode("utf-8"))
            active_before_bytes = _private_file_bytes(
                journal / "active-state-before.bin"
            )
            active_before_raw = json.loads(active_before_bytes.decode("utf-8"))
            lock_before_bytes = _private_file_bytes(journal / "lock-before.bin")
            lock_before = validate_lock_record(
                json.loads(lock_before_bytes.decode("utf-8"))
            )
        except (UnicodeError, json.JSONDecodeError, ValueError) as error:
            raise AuthorityDeploymentError(
                "e4 continuation saved before image is invalid"
            ) from error
        active_binding = {
            key: active_before_raw[key]
            for key in _E4_EXECUTION_STATE_V2_BINDING_FIELDS
            if key in active_before_raw
        }
        active_before = validate_e4_authority_execution_state_v2(
            active_before_raw, expected_binding=active_binding
        )
        if not status["prepare_attempted"]:
            status.update(
                prepare_attempted=True, journal_state="prepare-attempted"
            )
            _write_initial_journal(status_path, status)
        prepare_path = journal / "prepare-record.json"
        if prepare_path.exists():
            try:
                prepare = json.loads(
                    _private_file_bytes(prepare_path).decode("utf-8")
                )
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AuthorityDeploymentError(
                    "e4 continuation prepare record is invalid"
                ) from error
        else:
            _assert_task12_held_identities(context, fixed_root)
            current = authority.execution_anchor_current()
            if (
                current.get("current_external_monotonic_head")
                != active_before["current_external_monotonic_head"]
                or current.get("candidate_digest") is None
            ):
                raise AuthorityDeploymentError("e4 continuation Authority head drifted")
            _assert_task12_held_identities(context, fixed_root)
            prepared = authority.execution_anchor_prepare(
                str(active_before["current_external_monotonic_head"]), core
            )
            prepare = {
                "expected_previous_head": active_before[
                    "current_external_monotonic_head"
                ],
                **dict(prepared),
            }
            _atomic_private_write(prepare_path, _canonical(prepare))
            status.update(
                authority_expected_previous_head=prepare[
                    "expected_previous_head"
                ],
                authority_prepare_record_digest=prepare.get(
                    "authority_prepare_record_digest"
                ),
                authority_prepare_token_digest=prepare.get("prepare_token_digest"),
                authority_reserved_next_head=prepare.get("reserved_next_head"),
                journal_state="authority-prepared",
            )
            _write_initial_journal(status_path, status)
            _e4_dual_continuation_failpoint("continuation-authority-prepared")
        token = prepare.get("prepare_token")
        reserved = prepare.get("reserved_next_head")
        if (
            type(token) is not str
            or re.fullmatch(r"[0-9a-f]{64}", token) is None
            or type(reserved) is not str
            or _DIGEST.fullmatch(reserved) is None
            or prepare.get("expected_previous_head")
            != active_before["current_external_monotonic_head"]
            or prepare.get("core_digest") != _digest(core_bytes)
            or prepare.get("prepare_token_digest") != _digest(token.encode("ascii"))
        ):
            raise AuthorityDeploymentError(
                "e4 continuation prepare response is invalid"
            )

        candidate_path = journal / "final-candidate.json"
        if candidate_path.exists():
            try:
                candidate_bytes = _private_file_bytes(candidate_path)
                candidate = json.loads(candidate_bytes.decode("utf-8"))
                active_after_bytes = _private_file_bytes(
                    journal / "active-state-after.bin"
                )
                active_after = json.loads(active_after_bytes.decode("utf-8"))
                lock_after_bytes = _private_file_bytes(journal / "lock-after.bin")
                lock_after = validate_lock_record(
                    json.loads(lock_after_bytes.decode("utf-8"))
                )
                expected_after_digests = {
                    "lock-after.bin": candidate["final_lock_bytes_digest"],
                    "active-state-after.bin": candidate[
                        "final_active_state_bytes_digest"
                    ],
                }
                for item in ("canary", "screen"):
                    expected_after_digests.update(
                        {
                            f"{item}-header-after.bin": candidate[
                                f"final_{item}_header_bytes_digest"
                            ],
                            f"{item}-snapshot-after.bin": candidate[
                                f"final_{item}_snapshot_bytes_digest"
                            ],
                            f"{item}-history-after.bin": candidate[
                                f"final_{item}_history_bytes_digest"
                            ],
                            f"{item}-head-after.bin": candidate[
                                f"final_{item}_head_bytes_digest"
                            ],
                        }
                    )
                if is_first:
                    expected_after_digests["permit-marker-after.bin"] = candidate[
                        "final_permit_consume_marker_bytes_digest"
                    ]
                elif (journal / "permit-marker-after.bin").exists():
                    raise ValueError
                if any(
                    _digest(_private_file_bytes(journal / name)) != digest
                    for name, digest in expected_after_digests.items()
                ):
                    raise ValueError
            except (
                OSError,
                UnicodeError,
                json.JSONDecodeError,
                KeyError,
                TypeError,
                ValueError,
            ) as error:
                raise AuthorityDeploymentError(
                    "e4 continuation saved candidate is invalid"
                ) from error
            if (
                type(candidate) is not dict
                or candidate.get("candidate_digest") != _candidate_digest(candidate)
                or candidate.get("core_digest") != _digest(core_bytes)
                or candidate.get("reserved_next_head") != reserved
                or candidate.get("final_active_state") != active_after
                or candidate.get("final_lock") != lock_after
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation saved candidate drifted"
                )
            candidate_state = status.get("journal_state")
            if (
                candidate_state == "authority-prepared"
                and status.get("candidate_digest") is None
            ):
                status.update(
                    candidate_digest=candidate["candidate_digest"],
                    journal_state="candidate-persisted",
                )
                _write_initial_journal(status_path, status)
            elif (
                candidate_state not in legal_candidate_states
                or status.get("candidate_digest")
                != candidate["candidate_digest"]
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation candidate journal drifted"
                )
        else:
            before_states: dict[str, dict[str, object]] = {}
            before_payloads: dict[str, dict[str, bytes]] = {}
            for item in ("canary", "screen"):
                try:
                    snapshot_bytes = _private_file_bytes(
                        journal / f"{item}-snapshot-before.bin"
                    )
                    before_states[item] = execution_ledger._validate_state(
                        json.loads(snapshot_bytes.decode("utf-8"))
                    )
                except (UnicodeError, json.JSONDecodeError, ValueError) as error:
                    raise AuthorityDeploymentError(
                        "e4 continuation saved ledger is invalid"
                    ) from error
                before_payloads[item] = {
                    "header": _private_file_bytes(
                        journal / f"{item}-header-before.bin"
                    ),
                    "snapshot": snapshot_bytes,
                    "history": _private_file_bytes(
                        journal / f"{item}-history-before.bin"
                    ),
                    "head": _private_file_bytes(journal / f"{item}-head-before.bin"),
                }
            selected_after = execution_ledger._validate_state(pending["state"])
            selected_before = before_states[phase]
            if (
                selected_after["revision"]
                != int(selected_before["revision"]) + 1
                or selected_after["previous_revision_digest"]
                != selected_before["self_digest"]
                or selected_after["external_monotonic_head_digest"]
                != active_before["current_external_monotonic_head"]
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation recovery proposal drifted"
                )
            selected_after = dict(selected_after)
            selected_after.update(
                dormant_only=False,
                external_monotonic_head_digest=reserved,
                self_digest="",
            )
            selected_after["self_digest"] = execution_ledger._self_digest(
                selected_after
            )
            selected_after = execution_ledger._validate_state(selected_after)
            after_images: dict[str, dict[str, object]] = {}
            for item in ("canary", "screen"):
                if item == phase:
                    after_images[item] = execution_ledger._ledger_image(
                        headers[item], selected_after
                    )
                else:
                    after_images[item] = {
                        f"{item}_state": before_states[item],
                        f"{item}_header_raw_bytes": before_payloads[item]["header"],
                        f"{item}_raw_bytes": before_payloads[item]["snapshot"],
                        f"{item}_history_raw_bytes": before_payloads[item]["history"],
                        f"{item}_head_raw_bytes": before_payloads[item]["head"],
                    }
            lock_after = dict(lock_before)
            lock_after.update(
                external_monotonic_head_digest=reserved,
                revision=int(lock_before["revision"]) + 1,
                self_digest="",
            )
            lock_after["self_digest"] = external_execution_lock_self_digest(
                lock_after
            )
            lock_after = validate_lock_record(lock_after)
            lock_after_bytes = _canonical(lock_after)
            final_heads = {
                item: json.loads(
                    after_images[item][f"{item}_head_raw_bytes"].decode("utf-8")
                )
                for item in ("canary", "screen")
            }
            final_business = dict(core["proposed_after_business"])
            marker_payload: bytes | None = None
            if is_first:
                try:
                    envelope_payload = _private_file_bytes(
                        journal / "permit-envelope.bin"
                    )
                    envelope = json.loads(envelope_payload.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError) as error:
                    raise AuthorityDeploymentError(
                        "e4 continuation permit envelope is invalid"
                    ) from error
                body = envelope.get("signed_body") if type(envelope) is dict else None
                if (
                    type(body) is not dict
                    or envelope.get("issue_event_digest")
                    != final_business["issue_event_digest"]
                    or _digest(envelope_payload) != final_business["permit_digest"]
                    or body.get("authority_current_head")
                    != active_before["current_external_monotonic_head"]
                    or type(body.get("single_use_nonce")) is not str
                ):
                    raise AuthorityDeploymentError(
                        "e4 continuation permit envelope drifted"
                    )
                marker: dict[str, object] = {
                    "authority_expected_previous_head": active_before[
                        "current_external_monotonic_head"
                    ],
                    "authority_prepare_record_digest": prepare[
                        "authority_prepare_record_digest"
                    ],
                    "authority_reserved_next_head": reserved,
                    "core_digest": _digest(core_bytes),
                    "first_reservation_intent_digest": final_business[
                        "first_reservation_intent_digest"
                    ],
                    "issue_event_digest": final_business["issue_event_digest"],
                    "permit_digest": final_business["permit_digest"],
                    "permit_envelope_bytes_digest": _digest(envelope_payload),
                    "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
                    "schema_version": 1,
                    "self_digest": "",
                    "single_use_nonce_digest": _digest(
                        body["single_use_nonce"].encode("ascii")
                    ),
                    "status": "consumed-before-authority-commit",
                }
                marker["self_digest"] = _initial_journal_digest(marker)
                marker_payload = _canonical(marker)
                final_business["permit_consume_marker_self_digest"] = marker[
                    "self_digest"
                ]
            if type(authority) is _TestCompletionAuthority:
                candidate_authority_uid = os.getuid()
            else:
                _assert_task12_held_identities(context, fixed_root)
                candidate_authority_uid = authority.execution_anchor_current().get(
                    "authority_uid"
                )
            active_after = build_e4_authority_execution_state_v2(
                binding={
                    **final_business,
                    "authority_uid": candidate_authority_uid,
                    "canary_ledger_head_self_digest": final_heads["canary"][
                        "self_digest"
                    ],
                    "canary_ledger_self_digest": after_images["canary"][
                        "canary_state"
                    ]["self_digest"],
                    "current_external_monotonic_head": reserved,
                    "lock_after_self_digest": lock_after["self_digest"],
                    "lock_before_revision": lock_before["revision"],
                    "lock_before_self_digest": lock_before["self_digest"],
                    "previous_external_monotonic_head": active_before[
                        "current_external_monotonic_head"
                    ],
                    "publication_status": "committed",
                    "screen_ledger_head_self_digest": final_heads["screen"][
                        "self_digest"
                    ],
                    "screen_ledger_self_digest": after_images["screen"][
                        "screen_state"
                    ]["self_digest"],
                    "test_only": False,
                    "transition_core_digest": _digest(core_bytes),
                }
            )
            active_after_bytes = _canonical(active_after)
            candidate = {
                "active_state_before_bytes_digest": core[
                    "active_state_before_bytes_digest"
                ],
                "authority_prepare_record_digest": prepare[
                    "authority_prepare_record_digest"
                ],
                "canary_head_before_bytes_digest": core[
                    "canary_head_before_bytes_digest"
                ],
                "canary_header_before_bytes_digest": core[
                    "canary_header_before_bytes_digest"
                ],
                "canary_history_before_bytes_digest": core[
                    "canary_history_before_bytes_digest"
                ],
                "canary_snapshot_before_bytes_digest": core[
                    "canary_snapshot_before_bytes_digest"
                ],
                "candidate_digest": "",
                "core_digest": _digest(core_bytes),
                "expected_previous_head": active_before[
                    "current_external_monotonic_head"
                ],
                "final_active_state": active_after,
                "final_active_state_bytes_digest": _digest(active_after_bytes),
                "final_active_state_self_digest": active_after["self_digest"],
                "final_canary_head": final_heads["canary"],
                "final_canary_head_bytes_digest": _digest(
                    after_images["canary"]["canary_head_raw_bytes"]
                ),
                "final_canary_head_self_digest": final_heads["canary"][
                    "self_digest"
                ],
                "final_canary_header": canary_header,
                "final_canary_header_bytes_digest": _digest(
                    after_images["canary"]["canary_header_raw_bytes"]
                ),
                "final_canary_history_bytes_digest": _digest(
                    after_images["canary"]["canary_history_raw_bytes"]
                ),
                "final_canary_snapshot": after_images["canary"]["canary_state"],
                "final_canary_snapshot_bytes_digest": _digest(
                    after_images["canary"]["canary_raw_bytes"]
                ),
                "final_canary_snapshot_self_digest": after_images["canary"][
                    "canary_state"
                ]["self_digest"],
                "final_lock": lock_after,
                "final_lock_bytes_digest": _digest(lock_after_bytes),
                "final_lock_self_digest": lock_after["self_digest"],
                "final_permit_consume_marker_bytes_digest": (
                    _digest(marker_payload) if marker_payload is not None else None
                ),
                "final_screen_head": final_heads["screen"],
                "final_screen_head_bytes_digest": _digest(
                    after_images["screen"]["screen_head_raw_bytes"]
                ),
                "final_screen_head_self_digest": final_heads["screen"][
                    "self_digest"
                ],
                "final_screen_header": screen_header,
                "final_screen_header_bytes_digest": _digest(
                    after_images["screen"]["screen_header_raw_bytes"]
                ),
                "final_screen_history_bytes_digest": _digest(
                    after_images["screen"]["screen_history_raw_bytes"]
                ),
                "final_screen_snapshot": after_images["screen"]["screen_state"],
                "final_screen_snapshot_bytes_digest": _digest(
                    after_images["screen"]["screen_raw_bytes"]
                ),
                "final_screen_snapshot_self_digest": after_images["screen"][
                    "screen_state"
                ]["self_digest"],
                "first_reservation_intent_bytes_digest": core[
                    "first_reservation_intent_bytes_digest"
                ],
                "fixed_root_binding_digest": binding["self_digest"],
                "lock_before_bytes_digest": core["lock_before_bytes_digest"],
                "permit_envelope_bytes_digest": core[
                    "permit_envelope_bytes_digest"
                ],
                "prepare_token_digest": prepare["prepare_token_digest"],
                "record_type": "stage_d_e4_dual_ledger_transition_candidate_v1",
                "reserved_next_head": reserved,
                "schema_version": 1,
                "screen_head_before_bytes_digest": core[
                    "screen_head_before_bytes_digest"
                ],
                "screen_header_before_bytes_digest": core[
                    "screen_header_before_bytes_digest"
                ],
                "screen_history_before_bytes_digest": core[
                    "screen_history_before_bytes_digest"
                ],
                "screen_snapshot_before_bytes_digest": core[
                    "screen_snapshot_before_bytes_digest"
                ],
                "task12_packet_digest": packet["self_digest"],
                "test_only": False,
                "transition_kind": transition_kind,
            }
            candidate["candidate_digest"] = _candidate_digest(candidate)
            candidate_bytes = _canonical(candidate)
            after_payloads = {
                "lock-after.bin": lock_after_bytes,
                "active-state-after.bin": active_after_bytes,
            }
            for item in ("canary", "screen"):
                after_payloads.update(
                    {
                        f"{item}-header-after.bin": after_images[item][
                            f"{item}_header_raw_bytes"
                        ],
                        f"{item}-snapshot-after.bin": after_images[item][
                            f"{item}_raw_bytes"
                        ],
                        f"{item}-history-after.bin": after_images[item][
                            f"{item}_history_raw_bytes"
                        ],
                        f"{item}-head-after.bin": after_images[item][
                            f"{item}_head_raw_bytes"
                        ],
                    }
                )
            if marker_payload is not None:
                after_payloads["permit-marker-after.bin"] = marker_payload
            for name, payload in after_payloads.items():
                path = journal / name
                if path.exists():
                    if _private_file_bytes(path) != payload:
                        raise AuthorityDeploymentError(
                            "e4 continuation saved after sibling drifted"
                        )
                else:
                    _atomic_private_write(path, payload)
            _atomic_private_write(candidate_path, candidate_bytes)
            status.update(
                candidate_digest=candidate["candidate_digest"],
                journal_state="candidate-persisted",
            )
            _write_initial_journal(status_path, status)
            _e4_dual_continuation_failpoint("continuation-candidate-persisted")

        marker_payload = (
            _private_file_bytes(journal / "permit-marker-after.bin")
            if is_first
            else None
        )
        if is_first:
            marker_name = (
                f"{execution_ledger._namespace(str(headers[phase]['experiment_generation']), phase)}"
                ".phase-permit-consume-marker.v1.json"
            )

            def persist_marker_state(label: str) -> None:
                vocabulary = {
                    "marker-temp-created": "permit-marker-temp-created",
                    "marker-bytes-fsynced": "permit-marker-bytes-fsynced",
                    "marker-linked": "permit-marker-linked",
                    "marker-directory-fsynced": "marker-directory-fsynced",
                }
                if label not in vocabulary:
                    raise AuthorityDeploymentError(
                        "e4 continuation marker state is invalid"
                    )
                next_state = vocabulary[label]
                if (
                    journal_state_order[next_state]
                    >= journal_state_order[str(status["journal_state"])]
                ):
                    status["journal_state"] = next_state
                    _write_initial_journal(status_path, status)
                execution_ledger._e4_first_reservation_failpoint(label)
                if label == "marker-directory-fsynced":
                    status["publication_bitmap"]["permit_marker"] = True
                    status["journal_state"] = "permit-consumed"
                    _write_initial_journal(status_path, status)

            existing_marker = execution_ledger._read_named_payload(
                root_fd, marker_name
            )
            if existing_marker is None:
                if status["journal_state"] not in {
                    "candidate-persisted",
                    "permit-marker-planned",
                    "permit-marker-temp-created",
                    "permit-marker-bytes-fsynced",
                }:
                    raise AuthorityDeploymentError(
                        "e4 continuation permit marker state drifted"
                    )
                if status["journal_state"] == "candidate-persisted":
                    status["journal_state"] = "permit-marker-planned"
                    _write_initial_journal(status_path, status)
                execution_ledger._publish_payload(
                    root_fd,
                    marker_name,
                    marker_payload,
                    replace=False,
                    durable_prefix=persist_marker_state,
                )
            elif existing_marker != marker_payload:
                raise AuthorityDeploymentError(
                    "e4 continuation permit marker drifted"
                )
            elif status["publication_bitmap"]["permit_marker"] is not True:
                os.fsync(root_fd)
                persist_marker_state("marker-directory-fsynced")

        _assert_task12_held_identities(context, fixed_root)
        current = authority.execution_anchor_current()
        if current.get("current_external_monotonic_head") == prepare[
            "expected_previous_head"
        ]:
            required_commit_state = (
                "permit-consumed" if is_first else "candidate-persisted"
            )
            if (
                status.get("journal_state") != required_commit_state
                or status.get("candidate_digest") != candidate["candidate_digest"]
                or status["publication_bitmap"]["permit_marker"] is not True
            ):
                raise AuthorityDeploymentError(
                    "e4 continuation commit precondition is invalid"
                )
            _assert_task12_held_identities(context, fixed_root)
            committed = authority.execution_anchor_commit(str(token), candidate)
            status["journal_state"] = "authority-committed"
            _write_initial_journal(status_path, status)
            _e4_dual_continuation_failpoint("continuation-authority-committed")
        else:
            committed = current
        if (
            committed.get("current_external_monotonic_head") != reserved
            or committed.get("candidate_digest") != candidate["candidate_digest"]
        ):
            raise AuthorityDeploymentError("e4 continuation commit response drifted")

        lock_path = root_directory / "external-execution-lock.json"
        if status["publication_bitmap"]["lock"] is not True:
            _assert_task12_held_identities(context, fixed_root)
            current_lock = _private_file_bytes(lock_path)
            if current_lock != lock_after_bytes:
                if current_lock != lock_before_bytes:
                    raise AuthorityDeploymentError(
                        "e4 continuation lock publication drifted"
                    )
                _atomic_private_write(lock_path, lock_after_bytes)
            status["publication_bitmap"]["lock"] = True
            status["journal_state"] = "lock-published"
            _write_initial_journal(status_path, status)
            _e4_dual_continuation_failpoint("continuation-lock-published")

        for item in ("canary", "screen"):
            _assert_task12_held_identities(context, fixed_root)
            base_name = (
                f"{execution_ledger._namespace(str(headers[item]['experiment_generation']), item)}.json"
            )
            snapshot_path = root_directory / base_name
            before_snapshot = _private_file_bytes(
                journal / f"{item}-snapshot-before.bin"
            )
            after_snapshot = _private_file_bytes(
                journal / f"{item}-snapshot-after.bin"
            )
            after_history = _private_file_bytes(
                journal / f"{item}-history-after.bin"
            )
            after_head = _private_file_bytes(journal / f"{item}-head-after.bin")
            if item == phase:
                current_snapshot = _private_file_bytes(snapshot_path)
                after_state = execution_ledger._validate_state(
                    json.loads(after_snapshot.decode("utf-8"))
                )
                history_name = (
                    f"{base_name.removesuffix('.json')}.revision-"
                    f"{int(after_state['revision']):020d}.json"
                )
                head_name = base_name.removesuffix(".json") + ".head.json"
                if current_snapshot == before_snapshot:
                    execution_ledger._publish_journaled_state_artifacts(
                        root_fd,
                        base_name,
                        history_payload=after_history,
                        snapshot_payload=after_snapshot,
                        head_payload=after_head,
                        before_state=execution_ledger._validate_state(
                            json.loads(before_snapshot.decode("utf-8"))
                        ),
                    )
                elif (
                    current_snapshot != after_snapshot
                    or _private_file_bytes(root_directory / history_name) != after_history
                    or _private_file_bytes(root_directory / head_name) != after_head
                ):
                    raise AuthorityDeploymentError(
                        "e4 continuation selected publication drifted"
                    )
            elif _private_file_bytes(snapshot_path) != before_snapshot:
                raise AuthorityDeploymentError("e4 non-selected ledger changed")
            for bit in ("header", "history", "snapshot", "head"):
                status["publication_bitmap"][f"{item}_{bit}"] = True
            publication_state = (
                "canary-published"
                if item == "canary"
                else "screen-verified-or-published"
            )
            if (
                journal_state_order[str(status["journal_state"])]
                < journal_state_order[publication_state]
            ):
                status["journal_state"] = publication_state
                _write_initial_journal(status_path, status)

        active_path = root_directory / "authority-execution-state.json"
        if status["publication_bitmap"]["active_state"] is not True:
            _assert_task12_held_identities(context, fixed_root)
            current_active = _private_file_bytes(active_path)
            if current_active != active_after_bytes:
                if current_active != active_before_bytes:
                    raise AuthorityDeploymentError(
                        "e4 continuation active publication drifted"
                    )
                _atomic_private_write(active_path, active_after_bytes)
            status["publication_bitmap"]["active_state"] = True
            status["journal_state"] = "active-state-published"
            _write_initial_journal(status_path, status)
        if not all(status["publication_bitmap"].values()):
            raise AuthorityDeploymentError(
                "e4 continuation publication bitmap is incomplete"
            )
        status["journal_state"] = "finalized"
        _write_initial_journal(status_path, status)
        _verify_current_e4_external_execution_anchor(
            fixed_root=fixed_root, context=context, authority=authority
        )
        return active_after
    except OSError as error:
        raise AuthorityDeploymentError("e4 continuation mutex is unsafe") from error
    finally:
        if mutex_fd >= 0:
            os.close(mutex_fd)


def _commit_e4_dual_ledger_transition(
    *,
    fixed_root: Path,
    transition_kind: str,
    proposed_after_business: Mapping[str, object],
    first_reservation_intent_bytes: bytes | None,
    permit_envelope_bytes: bytes | None,
    permit_marker_bytes: bytes | None,
) -> dict[str, object]:
    if (
        transition_kind not in _E4_DUAL_TRANSITIONS
        or type(proposed_after_business) is not dict
        or (transition_kind == "initial-release" and any(value is not None for value in (
            first_reservation_intent_bytes, permit_envelope_bytes, permit_marker_bytes
        )))
    ):
        raise AuthorityDeploymentError("e4 dual-ledger transition input is invalid")
    context = _validate_task12_release_inputs(fixed_root)
    try:
        try:
            authority = get_completion_authority()
        except (GenerationTerminationError, OSError) as error:
            raise AuthorityDeploymentError("external completion Authority is unavailable") from error
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("external completion Authority type is invalid")
        _assert_task12_held_identities(context, fixed_root)
        if transition_kind == "initial-release":
            return _initial_release_transaction(
                fixed_root=fixed_root, context=context, authority=authority
            )
        return _e4_dual_continuation_transaction(
            fixed_root=fixed_root,
            context=context,
            authority=authority,
            transition_kind=transition_kind,
            proposed_after_business=proposed_after_business,
            first_reservation_intent_bytes=first_reservation_intent_bytes,
            permit_envelope_bytes=permit_envelope_bytes,
            permit_marker_bytes=permit_marker_bytes,
        )
    finally:
        _close_task12_context(context)


def _commit_e4_dual_ledger_transition_for_test(
    *,
    fixed_root: Path,
    transition_kind: str,
    proposed_after_business: Mapping[str, object],
    first_reservation_intent_bytes: bytes | None,
    permit_envelope_bytes: bytes | None,
    permit_marker_bytes: bytes | None,
    authority: _TestCompletionAuthority,
    allow_test_seam: object,
) -> dict[str, object]:
    if (
        allow_test_seam is not True
        or type(authority) is not _TestCompletionAuthority
        or transition_kind not in _E4_DUAL_TRANSITIONS
        or type(proposed_after_business) is not dict
        or (transition_kind == "initial-release" and any(value is not None for value in (
            first_reservation_intent_bytes, permit_envelope_bytes, permit_marker_bytes
        )))
    ):
        raise AuthorityDeploymentError("e4 dual-ledger transition test seam is invalid")
    context = _validate_task12_release_inputs(fixed_root, authority=authority)
    try:
        _assert_task12_held_identities(context, fixed_root)
        if transition_kind == "initial-release":
            return _initial_release_transaction(
                fixed_root=fixed_root,
                context=context,
                authority=authority,
            )
        return _e4_dual_continuation_transaction(
            fixed_root=fixed_root,
            context=context,
            authority=authority,
            transition_kind=transition_kind,
            proposed_after_business=proposed_after_business,
            first_reservation_intent_bytes=first_reservation_intent_bytes,
            permit_envelope_bytes=permit_envelope_bytes,
            permit_marker_bytes=permit_marker_bytes,
        )
    finally:
        _close_task12_context(context)


def publish_e4_initial_release(*, fixed_root: Path) -> dict[str, object]:
    return _commit_e4_dual_ledger_transition(
        fixed_root=fixed_root,
        transition_kind="initial-release",
        proposed_after_business={},
        first_reservation_intent_bytes=None,
        permit_envelope_bytes=None,
        permit_marker_bytes=None,
    )


def verify_current_e4_external_execution_anchor(*, fixed_root: Path) -> dict[str, object]:
    context = _validate_task12_release_inputs(fixed_root)
    try:
        try:
            authority = get_completion_authority()
        except (GenerationTerminationError, OSError) as error:
            raise AuthorityDeploymentError("external completion Authority is unavailable") from error
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("external completion Authority type is invalid")
        return _verify_current_e4_external_execution_anchor(
            fixed_root=fixed_root, context=context, authority=authority
        )
    finally:
        _close_task12_context(context)


def _verify_current_e4_external_execution_anchor(
    *, fixed_root: Path, context: Mapping[str, object], authority: object
) -> dict[str, object]:
    from . import execution_ledger

    packet = context.get("packet")
    binding = context.get("fixed_root_binding")
    task9_inputs = context.get("task9_inputs")
    if (
        type(packet) is not dict or type(binding) is not dict
        or type(task9_inputs) is not dict
        or type(authority) not in {_TestCompletionAuthority, ExternalCompletionAuthority}
    ):
        raise AuthorityDeploymentError("e4 current-anchor verification context is invalid")
    _assert_task12_held_identities(context, fixed_root)
    root_fd = context.get("fixed_root_fd")
    if type(root_fd) is not int or root_fd < 0:
        raise AuthorityDeploymentError("e4 current held root is unavailable")
    root_directory = _Task12DescriptorDirectory(root_fd)
    journal = _task12_transaction_directory(context, create=False)
    _assert_task12_held_identities(context, fixed_root)
    current = authority.execution_anchor_current()
    _assert_task12_held_identities(context, fixed_root)
    try:
        status = json.loads(_private_file_bytes(journal / "journal.json").decode("utf-8"))
        candidate = json.loads(
            _private_file_bytes(journal / "final-candidate.json").decode("utf-8")
        )
        state_bytes = _private_file_bytes(
            root_directory / "authority-execution-state.json"
        )
        state_value = json.loads(state_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("e4 current local anchor is unavailable") from error
    if (
        type(status) is dict
        and status.get("journal_state")
        in {
            "candidate-persisted",
            "permit-marker-planned",
            "permit-marker-temp-created",
            "permit-marker-bytes-fsynced",
            "permit-marker-linked",
            "marker-directory-fsynced",
            "permit-consumed",
        }
        and status.get("self_digest") == _initial_journal_digest(status)
        and type(candidate) is dict
        and candidate.get("candidate_digest") == _candidate_digest(candidate)
    ):
        try:
            before_state_bytes = _private_file_bytes(
                journal / "active-state-before.bin"
            )
            before_state_value = json.loads(before_state_bytes.decode("utf-8"))
            before_binding = {
                key: before_state_value[key]
                for key in _E4_EXECUTION_STATE_V2_BINDING_FIELDS
                if key in before_state_value
            }
            before_state = validate_e4_authority_execution_state_v2(
                before_state_value, expected_binding=before_binding
            )
            if (
                _private_file_bytes(root_directory / "authority-execution-state.json")
                != before_state_bytes
                or _private_file_bytes(root_directory / "external-execution-lock.json")
                != _private_file_bytes(journal / "lock-before.bin")
                or candidate.get("active_state_before_bytes_digest")
                != _digest(before_state_bytes)
                or candidate.get("lock_before_bytes_digest")
                != _digest(_private_file_bytes(journal / "lock-before.bin"))
                or candidate.get("expected_previous_head")
                != before_state["current_external_monotonic_head"]
                or candidate.get("core_digest") != status.get("core_digest")
                or current.get("current_external_monotonic_head")
                != before_state["current_external_monotonic_head"]
                or current.get("candidate_digest") is None
            ):
                raise ValueError
            for phase in ("canary", "screen"):
                name = (
                    f"{execution_ledger._namespace(str(before_state['experiment_generation']), phase)}.json"
                )
                before_snapshot = _private_file_bytes(
                    journal / f"{phase}-snapshot-before.bin"
                )
                before_history = _private_file_bytes(
                    journal / f"{phase}-history-before.bin"
                )
                before_head = _private_file_bytes(
                    journal / f"{phase}-head-before.bin"
                )
                snapshot = json.loads(before_snapshot.decode("utf-8"))
                history_name, _payload, head_name, _head_payload = (
                    execution_ledger._state_artifact_payloads(name, snapshot)
                )
                if (
                    _private_file_bytes(root_directory / name) != before_snapshot
                    or _private_file_bytes(root_directory / history_name) != before_history
                    or _private_file_bytes(root_directory / head_name) != before_head
                ):
                    raise ValueError
        except (
            OSError,
            UnicodeError,
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
        ) as error:
            raise AuthorityDeploymentError(
                "e4 current recovery anchor is invalid"
            ) from error
        result = {
            "active_state_self_digest": before_state["self_digest"],
            "authority_uid": before_state["authority_uid"],
            "canary_conservative_model_call_count": before_state[
                "canary_conservative_model_call_count"
            ],
            "canary_ledger_head_self_digest": before_state[
                "canary_ledger_head_self_digest"
            ],
            "canary_ledger_self_digest": before_state["canary_ledger_self_digest"],
            "current_external_monotonic_head": before_state[
                "current_external_monotonic_head"
            ],
            "fixed_root_binding_digest": binding["self_digest"],
            "publication_status": "committed",
            "record_type": "stage_d_e4_current_anchor_verification_v1",
            "schema_version": 1,
            "screen_conservative_model_call_count": before_state[
                "screen_conservative_model_call_count"
            ],
            "screen_ledger_head_self_digest": before_state[
                "screen_ledger_head_self_digest"
            ],
            "screen_ledger_self_digest": before_state["screen_ledger_self_digest"],
            "selected_phase": before_state["selected_phase"],
            "self_digest": "",
            "task12_packet_digest": packet["self_digest"],
            "transition_core_digest": before_state["transition_core_digest"],
            "verified": True,
        }
        result["self_digest"] = _execution_state_digest(result)
        _assert_task12_held_identities(context, fixed_root)
        return result
    if (
        type(status) is not dict
        or status.get("journal_state") != "finalized"
        or status.get("self_digest") != _initial_journal_digest(status)
        or type(candidate) is not dict
        or candidate.get("candidate_digest") != _candidate_digest(candidate)
        or type(state_value) is not dict
    ):
        raise AuthorityDeploymentError("e4 current local anchor is invalid")
    expected_state = {
        key: state_value[key] for key in _E4_EXECUTION_STATE_V2_BINDING_FIELDS
        if key in state_value
    }
    state = validate_e4_authority_execution_state_v2(
        state_value, expected_binding=expected_state
    )
    local_pairs = (
        (root_directory / "external-execution-lock.json", journal / "lock-after.bin"),
        (root_directory / "authority-execution-state.json", journal / "active-state-after.bin"),
    )
    if any(_private_file_bytes(live) != _private_file_bytes(saved) for live, saved in local_pairs):
        raise AuthorityDeploymentError("e4 current local anchor publication drifted")
    try:
        headers = {
            "canary": _task9_ledger_header(
                task9_inputs[_EXPECTED_TASK9_PATHS[2]], phase="canary"
            ),
            "screen": _task9_ledger_header(
                task9_inputs[_EXPECTED_TASK9_PATHS[3]], phase="screen"
            ),
        }
        ledger_records: dict[str, tuple[dict[str, object], dict[str, object]]] = {}
        for phase in ("canary", "screen"):
            final_snapshot = candidate[f"final_{phase}_snapshot"]
            if type(final_snapshot) is not dict:
                raise ValueError
            name = (
                f"{execution_ledger._namespace(str(headers[phase]['experiment_generation']), phase)}.json"
            )
            history_name, _snapshot_bytes, head_name, _head_bytes = (
                execution_ledger._state_artifact_payloads(name, final_snapshot)
            )
            history_bytes = execution_ledger._read_named_payload(root_fd, history_name)
            snapshot_bytes = execution_ledger._read_named_payload(root_fd, name)
            head_bytes = execution_ledger._read_named_payload(root_fd, head_name)
            if any(
                type(payload) is not bytes
                for payload in (history_bytes, snapshot_bytes, head_bytes)
            ):
                raise ValueError
            live_state = execution_ledger._validate_state_artifact_payloads(
                name, history_bytes, snapshot_bytes, head_bytes
            )
            live_head = json.loads(head_bytes.decode("utf-8"))
            if type(live_head) is not dict:
                raise ValueError
            if (
                _digest(snapshot_bytes)
                != candidate[f"final_{phase}_snapshot_bytes_digest"]
                or _digest(history_bytes)
                != candidate[f"final_{phase}_history_bytes_digest"]
                or _digest(head_bytes)
                != candidate[f"final_{phase}_head_bytes_digest"]
                or live_state != final_snapshot
                or live_state["self_digest"]
                != candidate[f"final_{phase}_snapshot_self_digest"]
                or live_head != candidate[f"final_{phase}_head"]
                or live_head["self_digest"]
                != candidate[f"final_{phase}_head_self_digest"]
                or headers[phase] != candidate[f"final_{phase}_header"]
                or _digest(_canonical(headers[phase]))
                != candidate[f"final_{phase}_header_bytes_digest"]
            ):
                raise ValueError
            ledger_records[phase] = (live_state, live_head)
    except (
        OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError
    ) as error:
        raise AuthorityDeploymentError("e4 current live dual-ledger anchor is invalid") from error
    for phase in ("canary", "screen"):
        live_state, live_head = ledger_records[phase]
        if (
            live_state["revision"] != state[f"{phase}_ledger_revision"]
            or live_state["self_digest"] != state[f"{phase}_ledger_self_digest"]
            or live_state["conservative_model_call_count"]
            != state[f"{phase}_conservative_model_call_count"]
            or live_state["phase_state"] != state[f"{phase}_phase_state"]
            or live_head["self_digest"] != state[f"{phase}_ledger_head_self_digest"]
            or headers[phase]["self_digest"]
            != state[f"{phase}_ledger_header_digest"]
        ):
            raise AuthorityDeploymentError("e4 current live dual-ledger state drifted")
    if (
        state_bytes != _canonical(state)
        or candidate.get("final_active_state") != state
        or candidate.get("final_active_state_self_digest") != state["self_digest"]
        or candidate.get("final_active_state_bytes_digest") != _digest(state_bytes)
        or candidate.get("task12_packet_digest") != packet["self_digest"]
        or candidate.get("fixed_root_binding_digest") != binding["self_digest"]
        or candidate.get("reserved_next_head") != state["current_external_monotonic_head"]
        or candidate.get("candidate_digest") != status.get("candidate_digest")
    ):
        raise AuthorityDeploymentError("e4 current local anchor binding drifted")
    if (
        current.get("current_external_monotonic_head") != state["current_external_monotonic_head"]
        or current.get("candidate_digest") != candidate["candidate_digest"]
    ):
        raise AuthorityDeploymentError("e4 current external anchor is stale")
    result = {
        "active_state_self_digest": state["self_digest"],
        "authority_uid": state["authority_uid"],
        "canary_conservative_model_call_count": state["canary_conservative_model_call_count"],
        "canary_ledger_head_self_digest": state["canary_ledger_head_self_digest"],
        "canary_ledger_self_digest": state["canary_ledger_self_digest"],
        "current_external_monotonic_head": state["current_external_monotonic_head"],
        "fixed_root_binding_digest": binding["self_digest"],
        "publication_status": "committed",
        "record_type": "stage_d_e4_current_anchor_verification_v1",
        "schema_version": 1,
        "screen_conservative_model_call_count": state["screen_conservative_model_call_count"],
        "screen_ledger_head_self_digest": state["screen_ledger_head_self_digest"],
        "screen_ledger_self_digest": state["screen_ledger_self_digest"],
        "selected_phase": state["selected_phase"],
        "self_digest": "",
        "task12_packet_digest": packet["self_digest"],
        "transition_core_digest": state["transition_core_digest"],
        "verified": True,
    }
    result["self_digest"] = _execution_state_digest(result)
    _assert_task12_held_identities(context, fixed_root)
    return result


def _verify_current_e4_external_execution_anchor_for_test(
    *, fixed_root: Path, authority: _TestCompletionAuthority, allow_test_seam: object
) -> dict[str, object]:
    if type(authority) is not _TestCompletionAuthority or allow_test_seam is not True:
        raise AuthorityDeploymentError("e4 current-anchor verification test seam is invalid")
    context = _validate_task12_release_inputs(fixed_root, authority=authority)
    try:
        return _verify_current_e4_external_execution_anchor(
            fixed_root=fixed_root, context=context, authority=authority,
        )
    finally:
        _close_task12_context(context)


def _publish_e4_initial_release_for_test(
    *, fixed_root: Path, authority: _TestCompletionAuthority, allow_test_seam: object
) -> dict[str, object]:
    if type(authority) is not _TestCompletionAuthority or allow_test_seam is not True:
        raise AuthorityDeploymentError("e4 initial release test seam is invalid")
    return _commit_e4_dual_ledger_transition_for_test(
        fixed_root=fixed_root,
        transition_kind="initial-release",
        proposed_after_business={},
        first_reservation_intent_bytes=None,
        permit_envelope_bytes=None,
        permit_marker_bytes=None,
        authority=authority,
        allow_test_seam=allow_test_seam,
    )


def _safe_absolute_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.startswith("/") or "\\" in value:
        raise AuthorityDeploymentError(f"{label} must be an absolute POSIX path")
    if ".." in PurePosixPath(value).parts:
        raise AuthorityDeploymentError(f"{label} must not contain parent traversal")
    return value


def _validate_fact_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise AuthorityDeploymentError(f"{label} must be a sha256 digest")
    return value


def _parse_attestation_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value
    ):
        raise AuthorityDeploymentError(f"{label} is not a UTC timestamp")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise AuthorityDeploymentError(f"{label} is not a valid UTC timestamp") from error
    return parsed


def _attestation_payload(attestation: Mapping[str, object]) -> bytes:
    body = {key: attestation[key] for key in _ATTESTATION_BODY_FIELDS if key in attestation}
    return _canonical(body)


def _evidence_body_digest(value: Mapping[str, object]) -> str:
    body = {
        key: item for key, item in value.items()
        if key not in {"digest", "operator_attestation"}
    }
    return _digest(_canonical(body))


def _validate_attestation(
    value: object,
    *,
    contract: AuthorityDeploymentContract,
    evidence: Mapping[str, object],
    source_digest: str | None = None,
    runtime_commit: str | None = None,
) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _ATTESTATION_FIELDS:
        raise AuthorityDeploymentError("authority attestation fields are not closed")
    attestation = dict(value)
    if attestation["record_type"] != _ATTESTATION_RECORD_TYPE or attestation["schema_version"] != 1:
        raise AuthorityDeploymentError("authority attestation identity is invalid")
    if attestation["authority_id"] != contract.as_mapping()["authority_id"]:
        raise AuthorityDeploymentError("authority attestation authority identity drifted")
    if attestation["algorithm"] != contract.as_mapping()["algorithm"]:
        raise AuthorityDeploymentError("authority attestation algorithm drifted")
    if attestation["key_id"] != contract.key_id:
        raise AuthorityDeploymentError("authority attestation key identity drifted")
    if attestation["contract_digest"] != contract.digest():
        raise AuthorityDeploymentError("authority attestation contract binding drifted")
    _validate_fact_digest(attestation["evidence_body_digest"], "authority attestation evidence body digest")
    if attestation["evidence_body_digest"] != _evidence_body_digest(evidence):
        raise AuthorityDeploymentError("authority attestation evidence body binding drifted")
    _validate_fact_digest(attestation["source_digest"], "authority attestation source digest")
    if source_digest is not None and attestation["source_digest"] != source_digest:
        raise AuthorityDeploymentError("authority attestation source binding drifted")
    if not isinstance(attestation["runtime_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", attestation["runtime_commit"]):
        raise AuthorityDeploymentError("authority attestation runtime commit is invalid")
    if runtime_commit is not None and attestation["runtime_commit"] != runtime_commit:
        raise AuthorityDeploymentError("authority attestation runtime binding drifted")
    issued = _parse_attestation_timestamp(attestation["issued_at_utc"], "authority attestation issued_at_utc")
    expires = _parse_attestation_timestamp(attestation["expires_at_utc"], "authority attestation expires_at_utc")
    if expires <= issued:
        raise AuthorityDeploymentError("authority attestation expiry is not after issue time")
    if expires - issued > timedelta(hours=24):
        raise AuthorityDeploymentError("authority attestation validity window is too long")
    now = datetime.now(timezone.utc)
    if issued > now or expires <= now:
        raise AuthorityDeploymentError("authority attestation is outside its validity window")
    _validate_fact_digest(attestation["ledger_head"], "authority attestation ledger head")
    if not isinstance(attestation["challenge"], str) or not re.fullmatch(r"[0-9a-f]{64}", attestation["challenge"]):
        raise AuthorityDeploymentError("authority attestation challenge is invalid")
    if not isinstance(attestation["signature"], str) or not re.fullmatch(r"[0-9a-f]{64}", attestation["signature"]):
        raise AuthorityDeploymentError("authority attestation signature is invalid")
    return attestation


def _validate_raw_facts(
    *, name: str, facts: object, observed: bool, rejection: bool = False
) -> dict[str, object]:
    """Validate the typed raw facts that a leaf is allowed to summarize.

    A boolean ``observed`` marker is deliberately not sufficient.  A passing
    leaf must carry the fields an independent verifier needs to recompute the
    probe, transaction, restart, or rejection result.  A blocked leaf may
    only carry a reason code and never grants a positive gate.
    """

    if not isinstance(facts, Mapping):
        raise AuthorityDeploymentError("authority raw facts must be an object")
    if not observed:
        if set(facts) != {"reason_code"} or not isinstance(facts["reason_code"], str) or not facts["reason_code"]:
            raise AuthorityDeploymentError("blocked observation facts must contain only a reason code")
        return dict(facts)
    expected = _REJECTION_FACT_KEYS if rejection else _FACT_KEYS.get(name, _REJECTION_FACT_KEYS)
    if set(facts) != expected:
        raise AuthorityDeploymentError(f"raw facts for {name} are not closed")
    if not rejection and name in _FACT_KEYS:
        digest_fields = {
            key for key in expected
            if key.endswith("_digest")
        }
        for key in digest_fields:
            _validate_fact_digest(facts[key], f"facts.{key}")
        if name == "probe":
            for key in ("socket_uid", "socket_gid", "peer_uid", "peer_gid", "client_uid", "client_gid", "pid", "exit_code", "request_count"):
                if type(facts[key]) is not int or facts[key] < 0:
                    raise AuthorityDeploymentError(f"facts.{key} must be a non-negative integer")
            if facts["pid"] == 0 or facts["request_count"] == 0:
                raise AuthorityDeploymentError("probe facts must record a real process and request")
            if not isinstance(facts["socket_mode"], str) or not re.fullmatch(r"0[0-7]{3}", facts["socket_mode"]):
                raise AuthorityDeploymentError("facts.socket_mode is invalid")
        elif name == "prepare_commit_verify":
            if type(facts["signature_verified"]) is not bool or facts["signature_verified"] is not True:
                raise AuthorityDeploymentError("facts.signature_verified must be true")
        elif name == "prepare_abort":
            if type(facts["aborted"]) is not bool or facts["aborted"] is not True:
                raise AuthorityDeploymentError("facts.aborted must be true")
        elif name == "restart_replay":
            if not isinstance(facts["restart_instance_id"], str) or not facts["restart_instance_id"]:
                raise AuthorityDeploymentError("facts.restart_instance_id is invalid")
            if type(facts["replay_rejected"]) is not bool or facts["replay_rejected"] is not True:
                raise AuthorityDeploymentError("facts.replay_rejected must be true")
            if type(facts["exit_code"]) is not int or facts["exit_code"] < 0:
                raise AuthorityDeploymentError("facts.exit_code must be a non-negative integer")
    else:
        if facts["case"] != name or not isinstance(facts["case"], str):
            raise AuthorityDeploymentError("rejection fact case does not match the leaf")
        if not isinstance(facts["request_digest"], str) or _DIGEST.fullmatch(facts["request_digest"]) is None:
            raise AuthorityDeploymentError("rejection fact request digest is invalid")
        if not isinstance(facts["reason_code"], str) or not facts["reason_code"]:
            raise AuthorityDeploymentError("rejection fact reason code is invalid")
        if type(facts["attempted"]) is not bool or type(facts["accepted"]) is not bool:
            raise AuthorityDeploymentError("rejection fact booleans are invalid")
        if facts["accepted"] is not False:
            raise AuthorityDeploymentError("rejection fact must record a rejected operation")
    return dict(facts)


def _validate_leaf_evidence(
    *, name: str, source: str, evidence: object, observed: bool, rejection: bool = False
) -> dict[str, object]:
    if not isinstance(evidence, Mapping) or set(evidence) != _EVIDENCE_FIELDS:
        raise AuthorityDeploymentError("observation leaf evidence is not a raw-fact contract")
    if not isinstance(evidence["kind"], str) or not evidence["kind"]:
        raise AuthorityDeploymentError("observation leaf evidence kind is invalid")
    if type(evidence["observed"]) is not bool or evidence["observed"] != observed:
        raise AuthorityDeploymentError("observation leaf observed flag is invalid")
    if evidence["fact_record_type"] != _RAW_FACT_RECORD_TYPE:
        raise AuthorityDeploymentError("observation leaf raw fact record type is invalid")
    if evidence["captured_by"] not in _CAPTURED_BY:
        raise AuthorityDeploymentError("observation leaf captured_by is invalid")
    if source == "live-authority" and evidence["captured_by"] != "authority-probe-host":
        raise AuthorityDeploymentError("live authority leaves must be captured by the authority host")
    if source == "operator-observed" and evidence["captured_by"] != "operator-verifier":
        raise AuthorityDeploymentError("operator leaves must be captured by the operator verifier")
    if not isinstance(evidence["execution_id"], str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", evidence["execution_id"]):
        raise AuthorityDeploymentError("observation leaf execution id is invalid")
    facts = _validate_raw_facts(
        name=name,
        facts=evidence["facts"],
        observed=observed,
        rejection=rejection,
    )
    fact_digest = _validate_fact_digest(evidence["fact_digest"], "observation leaf fact digest")
    if fact_digest != _digest(_canonical(facts)):
        raise AuthorityDeploymentError("observation leaf raw fact digest drifted")
    raw_path = evidence["raw_fact_path"]
    raw_digest = evidence["raw_fact_digest"]
    if observed:
        _safe_absolute_path(raw_path, "observation leaf raw fact path")
        _validate_fact_digest(raw_digest, "observation leaf raw fact digest")
    elif raw_path is not None or raw_digest is not None:
        raise AuthorityDeploymentError("blocked observation cannot claim a raw fact source")
    return {
        "kind": evidence["kind"],
        "observed": observed,
        "execution_id": evidence["execution_id"],
        "captured_by": evidence["captured_by"],
        "fact_record_type": evidence["fact_record_type"],
        "facts": facts,
        "fact_digest": fact_digest,
        "raw_fact_path": raw_path,
        "raw_fact_digest": raw_digest,
    }


def _verify_raw_fact_source(leaf: Mapping[str, object]) -> None:
    evidence = leaf["evidence"]
    if evidence["observed"] is not True:
        return
    path = Path(str(evidence["raw_fact_path"]))
    if path.is_symlink() or not path.is_file():
        raise AuthorityDeploymentError("raw fact source is missing or unsafe")
    try:
        raw_bytes = path.read_bytes()
        raw = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("raw fact source cannot be read") from error
    if not isinstance(raw, Mapping) or set(raw) != {
        "record_type", "name", "execution_id", "captured_by", "facts", "digest"
    }:
        raise AuthorityDeploymentError("raw fact source fields are not closed")
    if raw["record_type"] != _RAW_FACT_RECORD_TYPE or raw["name"] != leaf["name"]:
        raise AuthorityDeploymentError("raw fact source identity is invalid")
    body = {key: raw[key] for key in raw if key != "digest"}
    digest = _validate_fact_digest(raw["digest"], "raw fact source digest")
    if digest != _digest(_canonical(body)) or digest != evidence["raw_fact_digest"]:
        raise AuthorityDeploymentError("raw fact source digest drifted")
    if raw["execution_id"] != evidence["execution_id"] or raw["captured_by"] != evidence["captured_by"]:
        raise AuthorityDeploymentError("raw fact source provenance drifted")
    if raw["facts"] != evidence["facts"]:
        raise AuthorityDeploymentError("raw fact source projection drifted")


def _validate_contract_bound_facts(
    *, contract: AuthorityDeploymentContract, steps: Mapping[str, object]
) -> None:
    """Check identity facts against the separately supplied deployment contract."""

    probe = steps["probe"]
    facts = probe["evidence"]["facts"]
    if (
        facts["socket_uid"] != contract.service_uid
        or facts["socket_gid"] != contract.socket_access_gid
        or facts["socket_mode"] != contract.as_mapping()["socket_mode"]
        or facts["peer_uid"] != contract.service_uid
        or facts["peer_gid"] != contract.service_gid
        or facts["client_uid"] != contract.client_uid
        or facts["client_gid"] != contract.client_gid
    ):
        raise AuthorityDeploymentError("probe raw facts do not match the deployment contract")


@dataclass(frozen=True, slots=True)
class AuthorityDeploymentContract:
    """Canonical, non-secret description of one operator deployment."""

    _value: tuple[tuple[str, object], ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "AuthorityDeploymentContract":
        if not isinstance(value, Mapping) or set(value) != _CONTRACT_FIELDS:
            raise AuthorityDeploymentError("authority deployment contract fields are not closed")
        body = dict(value)
        supplied_digest = body.pop("digest")
        if body["record_type"] != "stage-d-authority-deployment-contract-v1":
            raise AuthorityDeploymentError("authority deployment contract record type is invalid")
        if body["schema_version"] != 1:
            raise AuthorityDeploymentError("authority deployment contract schema version is invalid")
        if body["authority_id"] != "ghb-completion-authority-v1":
            raise AuthorityDeploymentError("authority id is not the approved Completion Authority")
        if body["algorithm"] != "external-hmac-sha256-v1":
            raise AuthorityDeploymentError("authority algorithm is not the approved algorithm")
        if body["ledger_record_type"] != "ghb-authority-ledger-event-v1":
            raise AuthorityDeploymentError("ledger record type is invalid")
        for field in (
            "socket_path",
            "ledger_path",
            "key_id_path",
            "service_uid_path",
            "service_gid_path",
            "client_uid_path",
            "client_gid_path",
            "socket_gid_path",
        ):
            _safe_absolute_path(body[field], field)
        for field in ("service_uid", "service_gid", "client_uid", "client_gid", "socket_access_gid"):
            if type(body[field]) is not int or body[field] < 0:
                raise AuthorityDeploymentError(f"{field} must be a non-negative integer")
        if body["service_uid"] == body["client_uid"]:
            raise AuthorityDeploymentError("service and client UID must be distinct")
        if body["service_gid"] == body["client_gid"]:
            raise AuthorityDeploymentError("service and client GID must be distinct")
        if body["socket_access_gid"] != body["client_gid"]:
            raise AuthorityDeploymentError("socket access GID must equal the pinned client GID")
        if body["socket_mode"] != "0660":
            raise AuthorityDeploymentError("socket mode must be exactly 0660")
        if not isinstance(body["key_id"], str) or _DIGEST.fullmatch(body["key_id"]) is None:
            raise AuthorityDeploymentError("key id must be a sha256 digest")
        computed = _digest(_canonical(body))
        if supplied_digest not in ("", computed):
            raise AuthorityDeploymentError("authority deployment contract digest drifted")
        body["digest"] = computed
        return cls(tuple(sorted(body.items())))

    def as_mapping(self) -> dict[str, object]:
        return dict(self._value)

    def canonical_bytes(self) -> bytes:
        return _canonical(self.as_mapping())

    def digest(self) -> str:
        body = self.as_mapping()
        body.pop("digest", None)
        return _digest(_canonical(body))

    @property
    def socket_path(self) -> Path:
        return Path(str(self.as_mapping()["socket_path"]))

    @property
    def key_id(self) -> str:
        return str(self.as_mapping()["key_id"])

    @property
    def service_uid(self) -> int:
        return int(self.as_mapping()["service_uid"])

    @property
    def service_gid(self) -> int:
        return int(self.as_mapping()["service_gid"])

    @property
    def client_uid(self) -> int:
        return int(self.as_mapping()["client_uid"])

    @property
    def client_gid(self) -> int:
        return int(self.as_mapping()["client_gid"])

    @property
    def socket_access_gid(self) -> int:
        return int(self.as_mapping()["socket_access_gid"])


def build_observation_leaf(
    *,
    name: str,
    outcome: str,
    source: str,
    evidence: Mapping[str, object],
    rejection: bool = False,
) -> dict[str, object]:
    """Build one typed raw-fact observation leaf.

    Gate code derives status from validated leaves; callers cannot supply a
    bare ``"pass"`` marker or a lone ``observed=true`` flag.  The independent
    verifier rechecks the closed fact shape and its digest before accepting a
    positive leaf.
    """

    if not isinstance(name, str) or not name or not re.fullmatch(r"[a-z0-9_]+", name):
        raise AuthorityDeploymentError("observation leaf name is invalid")
    if outcome not in _LEAF_OUTCOMES or source not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    if not isinstance(evidence, Mapping):
        raise AuthorityDeploymentError("observation leaf evidence is not an object")
    if (outcome == "pass") != evidence.get("observed"):
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    normalized_evidence = _validate_leaf_evidence(
        name=name,
        source=source,
        evidence=evidence,
        observed=bool(evidence["observed"]),
        rejection=rejection,
    )
    body: dict[str, object] = {
        "record_type": _LEAF_RECORD_TYPE,
        "name": name,
        "outcome": outcome,
        "source": source,
        "evidence": normalized_evidence,
        "evidence_digest": _digest(_canonical(normalized_evidence)),
    }
    body["digest"] = _digest(_canonical(body))
    return body


def _validate_observation_leaf(
    value: object, *, expected_name: str, rejection: bool = False
) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _LEAF_FIELDS:
        raise AuthorityDeploymentError("observation leaf fields are not closed")
    leaf = dict(value)
    if leaf["record_type"] != _LEAF_RECORD_TYPE or leaf["name"] != expected_name:
        raise AuthorityDeploymentError("observation leaf identity is invalid")
    if leaf["outcome"] not in _LEAF_OUTCOMES or leaf["source"] not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    evidence = leaf["evidence"]
    if not isinstance(evidence, Mapping):
        raise AuthorityDeploymentError("observation leaf evidence is not an object")
    if (leaf["outcome"] == "pass") != evidence.get("observed"):
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    normalized_evidence = _validate_leaf_evidence(
        name=expected_name,
        source=str(leaf["source"]),
        evidence=evidence,
        observed=bool(evidence.get("observed")),
        rejection=rejection,
    )
    evidence_digest = leaf["evidence_digest"]
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(evidence_digest) is None:
        raise AuthorityDeploymentError("observation leaf evidence digest is invalid")
    if evidence_digest != _digest(_canonical(normalized_evidence)):
        raise AuthorityDeploymentError("observation leaf evidence digest drifted")
    digest = leaf["digest"]
    if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
        raise AuthorityDeploymentError("observation leaf digest is invalid")
    body = dict(leaf)
    body.pop("digest")
    if digest != _digest(_canonical(body)):
        raise AuthorityDeploymentError("observation leaf digest drifted")
    return leaf


def evaluate_rejection_matrix(observed: Mapping[str, object]) -> dict[str, object]:
    """Derive rejection status from verified observation leaves only."""

    if not isinstance(observed, Mapping):
        raise AuthorityDeploymentError("authority rejection observations must be an object")
    unknown = sorted(set(observed) - set(_REJECTION_CASES))
    leaves: dict[str, dict[str, object]] = {}
    invalid: list[str] = []
    for case in _REJECTION_CASES:
        value = observed.get(case)
        if value is None:
            continue
        try:
            leaves[case] = _validate_observation_leaf(
                value, expected_name=case, rejection=True
            )
        except AuthorityDeploymentError:
            invalid.append(case)
    missing = [case for case in _REJECTION_CASES if case not in leaves]
    unattempted = sorted(
        case for case, leaf in leaves.items()
        if leaf["outcome"] == "pass"
        and leaf["evidence"]["facts"].get("attempted") is not True
    )
    status = "pass" if not missing and not unknown and not invalid and not unattempted and all(
        leaf["outcome"] == "pass" for leaf in leaves.values()
    ) else "blocked"
    return {
        "status": status,
        "required": list(_REJECTION_CASES),
        "missing": missing,
        "invalid": sorted(invalid),
        "unknown": unknown,
        "unattempted": unattempted,
        "observed": leaves,
    }


def build_authority_probe_result(
    *,
    contract_digest: str,
    observed_external_process: bool,
    steps: Mapping[str, object],
    rejection_matrix: Mapping[str, object],
    contract: AuthorityDeploymentContract | None = None,
    operator_observation_digest: str | None = None,
    operator_attestation: Mapping[str, object] | None = None,
) -> dict[str, object]:
    if _DIGEST.fullmatch(contract_digest) is None:
        raise AuthorityDeploymentError("contract digest is invalid")
    if not isinstance(steps, Mapping) or set(steps) != set(_REQUIRED_STEPS):
        raise AuthorityDeploymentError("authority probe steps are incomplete")
    step_values = {
        name: _validate_observation_leaf(steps[name], expected_name=name)
        for name in _REQUIRED_STEPS
    }
    matrix = evaluate_rejection_matrix(rejection_matrix)
    derived_external = step_values["probe"]["outcome"] == "pass"
    if type(observed_external_process) is not bool or observed_external_process != derived_external:
        raise AuthorityDeploymentError("external process status is not derived from probe leaf")
    status = "pass" if derived_external and all(
        value["outcome"] == "pass" for value in step_values.values()
    ) and matrix["status"] == "pass" else "blocked"
    if status == "pass":
        if contract is None or contract.digest() != contract_digest:
            raise AuthorityDeploymentError("passing authority evidence requires the bound contract")
        _validate_contract_bound_facts(contract=contract, steps=step_values)
        if operator_observation_digest is None or _DIGEST.fullmatch(operator_observation_digest) is None:
            raise AuthorityDeploymentError("passing authority evidence requires operator observation provenance")
        for name, step in step_values.items():
            if name == "restart_replay":
                if step["source"] not in {"live-authority", "operator-observed"}:
                    raise AuthorityDeploymentError(
                        "restart replay must be a live or operator observation"
                    )
                if step["source"] == "operator-observed" and operator_observation_digest is None:
                    raise AuthorityDeploymentError(
                        "operator restart replay requires observation provenance"
                    )
            elif step["source"] != "live-authority":
                raise AuthorityDeploymentError(
                    "transaction steps must be live-authority observations"
                )
        step_execution_ids = {
            str(step["evidence"]["execution_id"]) for step in step_values.values()
        }
        if len(step_execution_ids) != 1:
            raise AuthorityDeploymentError("passing authority steps must share one execution id")
        if any(leaf["source"] != "operator-observed" for leaf in matrix["observed"].values()):
            raise AuthorityDeploymentError("passing rejection leaves must be operator observations")
    result: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-evidence-v1",
        "status": status,
        "observed_external_process": derived_external,
        "contract_digest": contract_digest,
        "steps": step_values,
        "rejection_matrix": matrix,
        "provider_calls": 0,
        "credentials_read": False,
        "redaction_status": "pass",
        "operator_observation_digest": operator_observation_digest,
        "operator_attestation": dict(operator_attestation) if operator_attestation is not None else None,
    }
    result["digest"] = _digest(_canonical(result))
    return result


def verify_authority_deployment_evidence(
    value: Mapping[str, object], *, contract: AuthorityDeploymentContract | None = None
) -> dict[str, object]:
    """Recompute status from leaves and reject self-consistent forged status."""

    if not isinstance(value, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence must be an object")
    if value.get("record_type") != "stage-d-authority-deployment-evidence-v1":
        raise AuthorityDeploymentError("authority deployment evidence record type is invalid")
    if set(value) != _DEPLOYMENT_EVIDENCE_FIELDS:
        raise AuthorityDeploymentError(
            "authority deployment evidence fields are not closed"
        )
    body = dict(value)
    supplied = body.pop("digest", None)
    if not isinstance(supplied, str) or supplied != _digest(_canonical(body)):
        raise AuthorityDeploymentError("authority deployment evidence digest is invalid")
    steps = body.get("steps")
    matrix = body.get("rejection_matrix")
    if not isinstance(steps, Mapping) or not isinstance(matrix, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence leaves are missing")
    if body.get("status") == "pass" and contract is None:
        raise AuthorityDeploymentError("passing authority evidence requires an external contract")
    rebuilt = build_authority_probe_result(
        contract_digest=str(body.get("contract_digest")),
        observed_external_process=body.get("observed_external_process") is True,
        steps=steps,
        rejection_matrix=matrix.get("observed", {}),
        contract=contract,
        operator_observation_digest=body.get("operator_observation_digest"),
        operator_attestation=body.get("operator_attestation"),
    )
    if rebuilt["status"] != body.get("status"):
        raise AuthorityDeploymentError("authority deployment status is not derived from leaves")
    if rebuilt["observed_external_process"] != body.get("observed_external_process"):
        raise AuthorityDeploymentError("authority deployment process fact drifted")
    if rebuilt.get("operator_attestation") != body.get("operator_attestation"):
        raise AuthorityDeploymentError("authority deployment attestation drifted")
    if body.get("operator_attestation") is not None:
        if contract is None:
            raise AuthorityDeploymentError("authority attestation requires a deployment contract")
        _validate_attestation(
            body["operator_attestation"],
            contract=contract,
            evidence=body,
        )
    if rebuilt["status"] == "pass":
        for leaf in rebuilt["steps"].values():
            _verify_raw_fact_source(leaf)
        for leaf in rebuilt["rejection_matrix"]["observed"].values():
            _verify_raw_fact_source(leaf)
    return dict(value)


def verify_authority_deployment_binding(
    value: Mapping[str, object], *, require_pass: bool = True,
    require_external_attestation: bool = False,
    source_digest: str | None = None,
    runtime_commit: str | None = None,
) -> dict[str, object]:
    """Verify one runtime authority bundle and return its bound digests.

    This is deliberately a structural verifier, not an external trust root:
    the caller must still supply operator-owned evidence whose provenance and
    retention are governed outside this module.  Keeping this operation as one
    closed entry point prevents manifest and live-boundary callers from
    reimplementing slightly different contract/evidence checks.
    """

    if not isinstance(value, Mapping) or set(value) != {"contract", "evidence"}:
        raise AuthorityDeploymentError("authority deployment bundle fields are not closed")
    contract = AuthorityDeploymentContract.from_mapping(value["contract"])
    evidence = verify_authority_deployment_evidence(value["evidence"], contract=contract)
    status = evidence.get("status")
    if require_pass and status != "pass":
        raise AuthorityDeploymentError("authority deployment evidence is not a passing external proof")
    evidence_digest = evidence.get("digest")
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(evidence_digest) is None:
        raise AuthorityDeploymentError("authority deployment evidence digest is invalid")
    if evidence.get("contract_digest") != contract.digest():
        raise AuthorityDeploymentError("authority deployment evidence contract binding drifted")
    attestation = evidence.get("operator_attestation")
    if require_external_attestation:
        if status != "pass":
            raise AuthorityDeploymentError("trusted authority binding requires passing evidence")
        normalized = _validate_attestation(
            attestation,
            contract=contract,
            evidence=evidence,
            source_digest=source_digest,
            runtime_commit=runtime_commit,
        )
        authority = ExternalCompletionAuthority(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        authority.verify_attestation(
            _attestation_payload(normalized),
            str(normalized["signature"]),
            challenge=str(normalized["challenge"]),
            issued_at_utc=str(normalized["issued_at_utc"]),
            expires_at_utc=str(normalized["expires_at_utc"]),
            expected_ledger_head=str(normalized["ledger_head"]),
        )
    return {
        "contract": contract.as_mapping(),
        "evidence": dict(evidence),
        "contract_digest": contract.digest(),
        "evidence_digest": evidence_digest,
        "status": status,
        "operator_attestation": dict(attestation) if isinstance(attestation, Mapping) else None,
    }


def attach_external_attestation(
    evidence: Mapping[str, object],
    *,
    contract: AuthorityDeploymentContract,
    source_digest: str,
    runtime_commit: str,
) -> dict[str, object]:
    """Obtain a challenge-bound attestation from the operator-owned service.

    The service signs only a closed, source-bound attestation body.  It does
    not expose the completion-signing primitive or accept arbitrary bytes.
    """

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    if not isinstance(source_digest, str) or _DIGEST.fullmatch(source_digest) is None:
        raise AuthorityDeploymentError("authority attestation source digest is invalid")
    if not isinstance(runtime_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", runtime_commit):
        raise AuthorityDeploymentError("authority attestation runtime commit is invalid")
    verified = verify_authority_deployment_evidence(evidence, contract=contract)
    if verified.get("status") != "pass":
        raise AuthorityDeploymentError("only passing authority evidence can be attested")
    body = {
        "record_type": _ATTESTATION_RECORD_TYPE,
        "schema_version": 1,
        "authority_id": contract.as_mapping()["authority_id"],
        "algorithm": contract.as_mapping()["algorithm"],
        "key_id": contract.key_id,
        "contract_digest": contract.digest(),
        "evidence_body_digest": _evidence_body_digest(evidence),
        "source_digest": source_digest,
        "runtime_commit": runtime_commit,
    }
    authority = ExternalCompletionAuthority(
        contract.socket_path,
        expected_key_id=contract.key_id,
        expected_service_uid=contract.service_uid,
        expected_service_gid=contract.service_gid,
        expected_client_uid=contract.client_uid,
        expected_client_gid=contract.client_gid,
        expected_socket_gid=contract.socket_access_gid,
    )
    challenge = authority.attestation_challenge()
    response = authority.attest(_canonical(body), challenge=str(challenge["challenge"]))
    attestation = {
        **body,
        "issued_at_utc": str(response["issued_at_utc"]),
        "expires_at_utc": str(response["expires_at_utc"]),
        "ledger_head": str(response["ledger_head"]),
        "challenge": str(response["challenge"]),
        "signature": str(response["signature"]),
    }
    normalized = _validate_attestation(
        attestation,
        contract=contract,
        evidence=evidence,
        source_digest=source_digest,
        runtime_commit=runtime_commit,
    )
    authority.verify_attestation(
        _attestation_payload(normalized),
        str(normalized["signature"]),
        challenge=str(normalized["challenge"]),
        issued_at_utc=str(normalized["issued_at_utc"]),
        expires_at_utc=str(normalized["expires_at_utc"]),
        expected_ledger_head=str(normalized["ledger_head"]),
    )
    result = dict(evidence)
    result["operator_attestation"] = normalized
    result["digest"] = _digest(_canonical({key: value for key, value in result.items() if key != "digest"}))
    return result


def merge_operator_observation(
    result: Mapping[str, object], observation: Mapping[str, object],
    *, contract: AuthorityDeploymentContract | None = None,
) -> dict[str, object]:
    """Merge only structured operator leaves; bare status strings are rejected."""

    if not isinstance(result, Mapping) or not isinstance(observation, Mapping):
        raise AuthorityDeploymentError("authority observation must be an object")
    if set(observation) != {"restart_replay", "rejection_matrix"}:
        raise AuthorityDeploymentError("authority observation fields are not closed")
    steps = result.get("steps")
    if not isinstance(steps, Mapping):
        raise AuthorityDeploymentError("probe result steps are invalid")
    restart_leaf = _validate_observation_leaf(
        observation["restart_replay"], expected_name="restart_replay"
    )
    if restart_leaf["source"] != "operator-observed":
        raise AuthorityDeploymentError("restart replay must be operator-observed")
    updated_steps = dict(steps)
    updated_steps["restart_replay"] = restart_leaf
    matrix = evaluate_rejection_matrix(observation["rejection_matrix"])
    rebuilt = build_authority_probe_result(
        contract_digest=str(result["contract_digest"]),
        observed_external_process=result.get("observed_external_process") is True,
        steps=updated_steps,
        rejection_matrix=matrix["observed"],
        contract=contract,
        operator_observation_digest=_digest(_canonical(observation)),
    )
    rebuilt["operator_observation_digest"] = _digest(_canonical(observation))
    rebuilt["digest"] = _digest(_canonical({key: value for key, value in rebuilt.items() if key != "digest"}))
    return rebuilt


def _blocked_evidence(*, name: str, execution_id: str = "blocked-local-probe") -> dict[str, object]:
    facts = {"reason_code": "authority-unavailable"}
    return {
        "kind": f"authority-{name}",
        "observed": False,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "fact_record_type": _RAW_FACT_RECORD_TYPE,
        "facts": facts,
        "fact_digest": _digest(_canonical(facts)),
        "raw_fact_path": None,
        "raw_fact_digest": None,
    }


def _live_fact_evidence(
    *,
    name: str,
    kind: str,
    contract: AuthorityDeploymentContract,
    facts: Mapping[str, object],
    execution_id: str,
    raw_fact_root: Path | None,
) -> dict[str, object]:
    normalized = _validate_raw_facts(name=name, facts=facts, observed=True)
    if raw_fact_root is None:
        raise GenerationTerminationError("external raw fact source is required for a passing probe")
    raw_fact_root = Path(raw_fact_root)
    raw_fact_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw_body = {
        "record_type": _RAW_FACT_RECORD_TYPE,
        "name": name,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "facts": normalized,
    }
    raw_digest = _digest(_canonical(raw_body))
    raw_path = raw_fact_root / f"{execution_id}-{name}.json"
    raw_path.write_text(
        json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {
        "kind": kind,
        "observed": True,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "fact_record_type": _RAW_FACT_RECORD_TYPE,
        "facts": normalized,
        "fact_digest": _digest(_canonical(normalized)),
        "raw_fact_path": str(raw_path),
        "raw_fact_digest": raw_digest,
    }


def run_authority_deployment_probe(
    contract: AuthorityDeploymentContract, *, raw_fact_root: Path | None = None
) -> dict[str, object]:
    """Run only synthetic Authority transactions against the fixed socket."""

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    steps = {
        name: build_observation_leaf(
            name=name,
            outcome="blocked" if name != "restart_replay" else "not_observed",
            source="live-authority",
            evidence=_blocked_evidence(name=name),
        )
        for name in _REQUIRED_STEPS
    }
    execution_id = f"probe-{os.getpid()}"
    try:
        authority = ExternalCompletionAuthority(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        probe_details = authority.probe_details()
        socket_info = contract.socket_path.stat()
        steps["probe"] = build_observation_leaf(
            name="probe", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="probe",
                kind="authority-probe",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "socket_uid": int(socket_info.st_uid),
                    "socket_gid": int(socket_info.st_gid),
                    "socket_mode": f"{stat.S_IMODE(socket_info.st_mode):04o}",
                    "peer_uid": contract.service_uid,
                    "peer_gid": contract.service_gid,
                    "client_uid": os.getuid(),
                    "client_gid": os.getgid(),
                    "pid": os.getpid(),
                    "exit_code": 0,
                    "request_count": 1,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
        commit_payload = b"ghb-authority-deployment-probe-v1\0commit"
        ledger_before = str(probe_details["ledger_head"])
        token = authority.prepare(commit_payload)
        signature = authority.commit(token, commit_payload)
        authority.verify(commit_payload, signature)
        ledger_after = str(authority.probe_details()["ledger_head"])
        steps["prepare_commit_verify"] = build_observation_leaf(
            name="prepare_commit_verify", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="prepare_commit_verify",
                kind="authority-transaction",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "prepare_request_digest": _digest(commit_payload),
                    "commit_request_digest": _digest(commit_payload + token.encode("utf-8")),
                    "verify_request_digest": _digest(commit_payload + signature.encode("utf-8")),
                    "ledger_before_digest": ledger_before,
                    "ledger_after_digest": ledger_after,
                    "signature_verified": True,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
        abort_payload = b"ghb-authority-deployment-probe-v1\0abort"
        ledger_before_abort = str(authority.probe_details()["ledger_head"])
        abort_token = authority.prepare(abort_payload)
        authority.abort(abort_token, abort_payload)
        ledger_after_abort = str(authority.probe_details()["ledger_head"])
        steps["prepare_abort"] = build_observation_leaf(
            name="prepare_abort", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="prepare_abort",
                kind="authority-transaction",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "prepare_request_digest": _digest(abort_payload),
                    "abort_request_digest": _digest(abort_payload + abort_token.encode("utf-8")),
                    "ledger_before_digest": ledger_before_abort,
                    "ledger_after_digest": ledger_after_abort,
                    "aborted": True,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
    except (GenerationTerminationError, OSError, ValueError, TypeError):
        pass
    return build_authority_probe_result(
        contract_digest=contract.digest(),
        observed_external_process=steps["probe"]["outcome"] == "pass",
        steps=steps,
        rejection_matrix={},
        contract=contract,
    )


def _private_file_bytes(path: object, *, maximum: int = 1_048_576) -> bytes:
    if type(path) is _Task12DescriptorPath:
        fd = -1
        try:
            fd = os.open(
                path.name,
                os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=path.directory_fd,
            )
            held = os.fstat(fd)
            named = path.stat()
            if (
                not stat.S_ISREG(held.st_mode)
                or held.st_uid != os.getuid()
                or stat.S_IMODE(held.st_mode) != 0o600
                or held.st_nlink != 1
                or held.st_size > maximum
                or (held.st_dev, held.st_ino)
                != (named.st_dev, named.st_ino)
            ):
                raise OSError
            chunks: list[bytes] = []
            total = 0
            while total <= maximum:
                chunk = os.read(fd, min(65_536, maximum + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
            payload = b"".join(chunks)
            after = os.fstat(fd)
            if len(payload) > maximum or len(payload) != held.st_size or (
                held.st_dev,
                held.st_ino,
                held.st_size,
                held.st_nlink,
            ) != (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_nlink,
            ):
                raise OSError
            return payload
        except OSError as error:
            raise AuthorityDeploymentError(
                "authority transition file is unsafe"
            ) from error
        finally:
            if fd >= 0:
                os.close(fd)
    if type(path) is not type(Path(".")):
        raise AuthorityDeploymentError("authority transition file is unsafe")
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise AuthorityDeploymentError("authority transition file is unsafe")
    before = path.stat()
    if (
        before.st_uid != os.getuid()
        or stat.S_IMODE(before.st_mode) != 0o600
        or before.st_nlink != 1
        or before.st_size > maximum
    ):
        raise AuthorityDeploymentError("authority transition file is unsafe")
    payload = path.read_bytes()
    after = path.stat()
    if len(payload) > maximum or (before.st_dev, before.st_ino, before.st_size) != (
        after.st_dev, after.st_ino, after.st_size
    ):
        raise AuthorityDeploymentError("authority transition file changed while read")
    return payload


def _atomic_private_write(path: object, payload: bytes) -> None:
    if type(path) is _Task12DescriptorPath:
        directory = os.fstat(path.directory_fd)
        if (
            not stat.S_ISDIR(directory.st_mode)
            or directory.st_uid != os.getuid()
            or stat.S_IMODE(directory.st_mode) != 0o700
        ):
            raise AuthorityDeploymentError(
                "authority transition journal root is unsafe"
            )
        temporary = f".{path.name}.{secrets.token_hex(16)}.tmp"
        fd = -1
        try:
            fd = os.open(
                temporary,
                os.O_WRONLY
                | os.O_CREAT
                | os.O_EXCL
                | os.O_CLOEXEC
                | getattr(os, "O_NOFOLLOW", 0),
                0o600,
                dir_fd=path.directory_fd,
            )
            offset = 0
            while offset < len(payload):
                written = os.write(fd, payload[offset:])
                if written <= 0:
                    raise OSError
                offset += written
            os.fsync(fd)
            held = os.fstat(fd)
            if (
                not stat.S_ISREG(held.st_mode)
                or stat.S_IMODE(held.st_mode) != 0o600
                or held.st_nlink != 1
                or held.st_size != len(payload)
            ):
                raise OSError
            os.close(fd)
            fd = -1
            os.replace(
                temporary,
                path.name,
                src_dir_fd=path.directory_fd,
                dst_dir_fd=path.directory_fd,
            )
            temporary = ""
            os.fsync(path.directory_fd)
            return
        except OSError as error:
            raise AuthorityDeploymentError(
                "authority transition journal persistence failed"
            ) from error
        finally:
            if fd >= 0:
                os.close(fd)
            if temporary:
                try:
                    os.unlink(temporary, dir_fd=path.directory_fd)
                except FileNotFoundError:
                    pass
    if type(path) is not type(Path(".")):
        raise AuthorityDeploymentError(
            "authority transition journal root is unsafe"
        )
    parent = path.parent
    if not parent.is_absolute() or parent.is_symlink() or not parent.is_dir():
        raise AuthorityDeploymentError("authority transition journal root is unsafe")
    info = parent.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise AuthorityDeploymentError("authority transition journal root is unsafe")
    temporary = parent / f".{path.name}.{secrets.token_hex(16)}.tmp"
    fd = -1
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(temporary, flags, 0o600)
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError
            offset += written
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(temporary, path)
        directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as error:
        raise AuthorityDeploymentError("authority transition journal persistence failed") from error
    finally:
        if fd >= 0:
            os.close(fd)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _canonical_object_bytes(value: Mapping[str, object]) -> bytes:
    return _canonical(value)


def _ledger_snapshot_path(root: Path, *, schedule_digest: str | None = None) -> Path:
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise AuthorityDeploymentError("authority ledger root is unsafe")
    info = root.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise AuthorityDeploymentError("authority ledger root is unsafe")
    candidates = [path for path in root.glob("*.json") if re.fullmatch(r"[0-9a-f]{64}\.json", path.name)]
    if schedule_digest is not None:
        selected: list[Path] = []
        for path in candidates:
            try:
                value = json.loads(_private_file_bytes(path).decode("utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
            if type(value) is dict and value.get("schedule_digest") == schedule_digest:
                selected.append(path)
        candidates = selected
    if len(candidates) != 1:
        raise AuthorityDeploymentError("authority ledger snapshot is ambiguous")
    return candidates[0]


def _candidate_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("candidate_digest", None)
    return _digest(_canonical(body))


def _rebuild_expected_final_artifacts(
    *,
    lock_before: Mapping[str, object],
    ledger_before: Mapping[str, object],
    core: Mapping[str, object],
    reserved_head: str,
    authority_uid: int,
    ledger_name: str,
) -> tuple[dict[str, object], dict[str, object], bytes, bytes, bytes]:
    from . import execution_ledger
    from .external_execution_lock import (
        E3_GENERATION,
        external_execution_lock_self_digest,
        _validate_record as validate_lock_record,
    )

    business = core.get("proposed_after_business")
    if (
        type(business) is not dict
        or type(reserved_head) is not str
        or _DIGEST.fullmatch(reserved_head) is None
        or type(authority_uid) is not int
        or authority_uid < 0
        or authority_uid == os.getuid()
        or core.get("lock_after_revision") != int(lock_before["revision"]) + 1
        or core.get("ledger_after_revision") != int(ledger_before["revision"]) + 1
        or core.get("source_digest") != lock_before["source_digest"]
        or core.get("runtime_digest") != lock_before["runtime_digest"]
        or core.get("schedule_digest") != ledger_before["schedule_digest"]
        or business.get("experiment_generation") != ledger_before["experiment_generation"]
        or business.get("authorization_phase") != ledger_before["authorization_phase"]
        or business.get("schedule_digest") != core.get("schedule_digest")
    ):
        raise AuthorityDeploymentError("authority transition core cannot rebuild final artifacts")
    lock_after = dict(lock_before)
    lock_after.update(
        locked_generations=[E3_GENERATION],
        dormant_only=False,
        external_monotonic_head_digest=reserved_head,
        external_anchor_authority_uid=authority_uid,
        revision=core["lock_after_revision"],
    )
    lock_after["self_digest"] = external_execution_lock_self_digest(lock_after)
    lock_after = validate_lock_record(lock_after)
    ledger_after = dict(business)
    ledger_after.update(
        dormant_only=False,
        external_monotonic_head_digest=reserved_head,
        revision=core["ledger_after_revision"],
        previous_revision_digest=ledger_before["self_digest"],
        self_digest="",
    )
    ledger_after["self_digest"] = execution_ledger._self_digest(ledger_after)
    ledger_after = execution_ledger._validate_state(ledger_after)
    lock_after_bytes = _canonical(lock_after)
    _history_name, ledger_after_bytes, _head_name, ledger_head_after_bytes = (
        execution_ledger._state_artifact_payloads(ledger_name, ledger_after)
    )
    return lock_after, ledger_after, lock_after_bytes, ledger_after_bytes, ledger_head_after_bytes


def _recover_authority_transition(
    *, lock_root: Path, ledger_root: Path, ledger_path: Path,
    binding: Mapping[str, object],
    authority: ExternalCompletionAuthority | _TestCompletionAuthority,
    test_only: bool,
) -> dict[str, object] | None:
    from . import execution_ledger

    journal = Path(lock_root) / ".authority-execution-transition"
    if not journal.exists():
        return None
    if journal.is_symlink() or not journal.is_dir() or stat.S_IMODE(journal.stat().st_mode) != 0o700:
        raise AuthorityDeploymentError("authority transition journal is ambiguous")
    status_path = journal / "journal.json"
    core_path = journal / "proposed-after-core.json"
    siblings = (journal / "lock-before.bin", journal / "ledger-before.bin")
    if not status_path.exists():
        if core_path.exists():
            raise AuthorityDeploymentError("authority transition journal status is missing")
        for path in journal.iterdir():
            if path.name not in {"lock-before.bin", "ledger-before.bin"}:
                raise AuthorityDeploymentError("authority transition orphan journal is ambiguous")
            path.unlink()
        return None
    try:
        status = json.loads(_private_file_bytes(status_path).decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("authority transition journal status is invalid") from error
    if type(status) is not dict or set(status) != {"record_type", "schema_version", "prepare_attempted", "finalized"}:
        raise AuthorityDeploymentError("authority transition journal status is invalid")
    if status.get("record_type") != "stage_d_authority_transition_journal_v1" or status.get("schema_version") != 1:
        raise AuthorityDeploymentError("authority transition journal status is invalid")
    if status.get("finalized") is True:
        return None
    if type(status.get("prepare_attempted")) is not bool or not core_path.exists() or any(not path.exists() for path in siblings):
        raise AuthorityDeploymentError("authority transition journal is incomplete")
    try:
        core = json.loads(_private_file_bytes(core_path).decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("authority transition core cannot be recovered") from error
    lock_before_digest = _digest(_private_file_bytes(siblings[0]))
    ledger_before_digest = _digest(_private_file_bytes(siblings[1]))
    if (
        type(core) is not dict
        or core.get("lock_before_bytes_digest") != lock_before_digest
        or core.get("ledger_before_bytes_digest") != ledger_before_digest
    ):
        raise AuthorityDeploymentError("authority transition sibling digest drifted")
    candidate_path = journal / "final-candidate.json"
    if not candidate_path.exists():
        if status["prepare_attempted"] is False:
            current = authority.execution_anchor_current()
            if current.get("prepared_core_digest") is not None:
                raise AuthorityDeploymentError("authority prepare-attempted journal rolled back")
            for path in tuple(journal.iterdir()):
                path.unlink()
        return None
    required = {
        "prepare-record.json",
        "lock-after.bin",
        "ledger-after.bin",
        "ledger-history-after.bin",
        "ledger-head-after.bin",
        "execution-state.json",
    }
    if any(not (journal / name).exists() for name in required):
        raise AuthorityDeploymentError("authority transition final journal is incomplete")
    try:
        prepare = json.loads(_private_file_bytes(journal / "prepare-record.json").decode("utf-8"))
        candidate = json.loads(_private_file_bytes(candidate_path).decode("utf-8"))
        state = json.loads(_private_file_bytes(journal / "execution-state.json").decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("authority transition final journal is invalid") from error
    lock_after_bytes = _private_file_bytes(journal / "lock-after.bin")
    ledger_after_bytes = _private_file_bytes(journal / "ledger-after.bin")
    ledger_history_after_bytes = _private_file_bytes(journal / "ledger-history-after.bin")
    ledger_head_after_bytes = _private_file_bytes(journal / "ledger-head-after.bin")
    if (
        type(candidate) is not dict
        or candidate.get("candidate_digest") != _candidate_digest(candidate)
        or candidate.get("core_digest") != _digest(_canonical(core))
        or candidate.get("lock_before_bytes_digest") != lock_before_digest
        or candidate.get("ledger_before_bytes_digest") != ledger_before_digest
        or candidate.get("final_lock_bytes_digest") != _digest(lock_after_bytes)
        or candidate.get("final_ledger_bytes_digest") != _digest(ledger_after_bytes)
        or candidate.get("final_ledger_history_bytes_digest") != _digest(ledger_history_after_bytes)
        or candidate.get("final_ledger_snapshot_bytes_digest") != _digest(ledger_after_bytes)
        or candidate.get("final_ledger_head_bytes_digest") != _digest(ledger_head_after_bytes)
        or type(prepare) is not dict
        or prepare.get("core_digest") != candidate.get("core_digest")
        or prepare.get("reserved_next_head") != candidate.get("reserved_next_head")
        or _digest(str(prepare.get("prepare_token")).encode("ascii")) != candidate.get("prepare_token_digest")
    ):
        raise AuthorityDeploymentError("authority transition recovered candidate drifted")
    try:
        from .external_execution_lock import _validate_record as validate_lock_record

        lock_before_bytes = _private_file_bytes(siblings[0])
        lock_before = validate_lock_record(json.loads(lock_before_bytes.decode("utf-8")))
        lock_after = validate_lock_record(json.loads(lock_after_bytes.decode("utf-8")))
        ledger_after = execution_ledger._validate_state_artifact_payloads(
            ledger_path.name,
            ledger_history_after_bytes,
            ledger_after_bytes,
            ledger_head_after_bytes,
        )
        ledger_before_bytes = _private_file_bytes(siblings[1])
        ledger_before = execution_ledger._validate_state(json.loads(ledger_before_bytes.decode("utf-8")))
    except (UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise AuthorityDeploymentError("authority transition recovered final artifacts are invalid") from error
    if (
        _canonical(lock_before) != lock_before_bytes
        or _canonical(lock_after) != lock_after_bytes
        or execution_ledger._canonical(ledger_before) != ledger_before_bytes
        or lock_after["self_digest"] != candidate.get("final_lock_self_digest")
        or ledger_after["self_digest"] != candidate.get("final_ledger_self_digest")
    ):
        raise AuthorityDeploymentError("authority transition recovered final self digest drifted")
    validated = _validate_execution_state(state, expected_binding=binding, allow_test_only=test_only)
    if (
        validated["self_digest"] != candidate.get("execution_state_digest")
        or validated["test_only"] is not test_only
        or candidate.get("test_only") is not test_only
        or validated["transition_kind"] != core.get("transition_kind")
        or validated["transition_kind"] != candidate.get("transition_kind")
        or validated["attempt_ordinal"] != core.get("attempt_ordinal")
        or validated["permit_digest"] != core.get("permit_digest")
        or validated["evidence_root_digest"] != core.get("evidence_root_digest")
        or validated["receipt_digest"] != core.get("receipt_digest")
        or validated["current_external_monotonic_head"] != candidate.get("reserved_next_head")
        or validated["previous_external_monotonic_head"] != candidate.get("expected_previous_head")
        or validated["lock_after_self_digest"] != lock_after["self_digest"]
        or validated["ledger_after_self_digest"] != ledger_after["self_digest"]
        or validated["lock_before_revision"] != lock_before["revision"]
        or validated["lock_before_self_digest"] != lock_before["self_digest"]
        or validated["lock_after_revision"] != lock_after["revision"]
        or validated["ledger_before_revision"] != ledger_before["revision"]
        or validated["ledger_before_self_digest"] != ledger_before["self_digest"]
        or validated["ledger_after_revision"] != ledger_after["revision"]
        or validated["state_revision"] != lock_before["revision"]
    ):
        raise AuthorityDeploymentError("authority transition recovered state drifted")
    current = authority.execution_anchor_current()
    if current.get("authority_uid") != validated["authority_uid"]:
        raise AuthorityDeploymentError("authority transition recovered Authority identity drifted")
    (
        _expected_lock_after,
        _expected_ledger_after,
        expected_lock_after_bytes,
        expected_ledger_after_bytes,
        expected_ledger_head_after_bytes,
    ) = _rebuild_expected_final_artifacts(
        lock_before=lock_before,
        ledger_before=ledger_before,
        core=core,
        reserved_head=str(candidate["reserved_next_head"]),
        authority_uid=int(current["authority_uid"]),
        ledger_name=ledger_path.name,
    )
    if (
        lock_after_bytes != expected_lock_after_bytes
        or ledger_after_bytes != expected_ledger_after_bytes
        or ledger_history_after_bytes != expected_ledger_after_bytes
        or ledger_head_after_bytes != expected_ledger_head_after_bytes
    ):
        raise AuthorityDeploymentError("authority transition saved final artifacts differ from prepared core")
    if current.get("current_external_monotonic_head") == candidate["expected_previous_head"]:
        replay = authority.execution_anchor_prepare(candidate["expected_previous_head"], core)
        if replay != prepare:
            raise AuthorityDeploymentError("authority transition prepare replay drifted")
        current = authority.execution_anchor_commit(prepare["prepare_token"], candidate)
    if (
        current.get("current_external_monotonic_head") != candidate["reserved_next_head"]
        or current.get("candidate_digest") != candidate["candidate_digest"]
        or current.get("authority_uid") != validated["authority_uid"]
    ):
        raise AuthorityDeploymentError("authority transition current head cannot recover")
    _atomic_private_write(Path(lock_root) / "external-execution-lock.json", lock_after_bytes)
    root_fd = execution_ledger._open_private_root(Path(ledger_root))
    try:
        execution_ledger._publish_journaled_state_artifacts(
            root_fd,
            ledger_path.name,
            history_payload=ledger_history_after_bytes,
            snapshot_payload=ledger_after_bytes,
            head_payload=ledger_head_after_bytes,
            before_state=ledger_before,
        )
    finally:
        os.close(root_fd)
    _atomic_private_write(Path(lock_root) / "authority-execution-state.json", _canonical(state))
    status["finalized"] = True
    _atomic_private_write(status_path, _canonical(status))
    return validated


def _commit_authority_transition_unlocked(
    *,
    lock_root: Path,
    ledger_root: Path,
    binding: Mapping[str, object],
    authority: ExternalCompletionAuthority | _TestCompletionAuthority,
    transition_kind: str,
    attempt_ordinal: int | None,
    permit_digest: str | None,
    evidence_root_digest: str | None,
    receipt_digest: str | None,
    test_only: bool,
    ledger_mutate: Callable[[dict[str, object]], None] | None = None,
    _transaction_capability: object | None = None,
) -> dict[str, object]:
    from . import execution_ledger
    from .external_execution_lock import (
        _validate_record as validate_lock_record,
    )

    _validate_transaction_capability(_transaction_capability, authority, test_only)
    source_binding = _validate_production_binding(binding)
    lock_path = Path(lock_root) / "external-execution-lock.json"
    ledger_path = _ledger_snapshot_path(
        Path(ledger_root), schedule_digest=str(source_binding["schedule_digest"])
    )
    recovered = _recover_authority_transition(
        lock_root=Path(lock_root), ledger_root=Path(ledger_root), ledger_path=ledger_path,
        binding=source_binding, authority=authority, test_only=test_only,
    )
    if recovered is not None:
        return recovered
    resume_core: dict[str, object] | None = None
    pending_journal = Path(lock_root) / ".authority-execution-transition"
    pending_status = pending_journal / "journal.json"
    pending_core = pending_journal / "proposed-after-core.json"
    if pending_status.exists() and pending_core.exists():
        try:
            status_value = json.loads(_private_file_bytes(pending_status).decode("utf-8"))
            core_value = json.loads(_private_file_bytes(pending_core).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityDeploymentError("authority transition recovery metadata is invalid") from error
        if (
            type(status_value) is dict
            and status_value.get("prepare_attempted") is True
            and status_value.get("finalized") is False
            and type(core_value) is dict
        ):
            resume_core = core_value
    lock_before_bytes = _private_file_bytes(lock_path, maximum=16_384)
    ledger_before_bytes = _private_file_bytes(ledger_path)
    try:
        lock_before = validate_lock_record(json.loads(lock_before_bytes.decode("utf-8")))
        ledger_before = execution_ledger._validate_state(json.loads(ledger_before_bytes.decode("utf-8")))
    except (UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise AuthorityDeploymentError("authority transition local state is invalid") from error
    if (
        lock_before["source_digest"] != source_binding["source_digest"]
        or lock_before["runtime_digest"] != source_binding["runtime_digest"]
        or ledger_before["experiment_generation"] != source_binding["experiment_generation"]
        or ledger_before["schedule_digest"] != source_binding["schedule_digest"]
    ):
        raise AuthorityDeploymentError("authority transition source/runtime/schedule binding drifted")
    current = authority.execution_anchor_current()
    previous_head = current.get("current_external_monotonic_head")
    authority_uid = current.get("authority_uid")
    if (
        type(previous_head) is not str
        or _DIGEST.fullmatch(previous_head) is None
        or type(authority_uid) is not int
        or authority_uid < 0
        or authority_uid == os.getuid()
    ):
        raise AuthorityDeploymentError("authority current execution anchor is invalid")
    if current.get("prepared_core_digest") is not None and resume_core is None:
        raise AuthorityDeploymentError("authority prepared transition has no complete recovery journal")
    local_heads = {lock_before["external_monotonic_head_digest"], ledger_before["external_monotonic_head_digest"]}
    if transition_kind == "initial-release":
        if (
            local_heads != {None}
            or lock_before["dormant_only"] is not True
            or ledger_before["dormant_only"] is not True
            or current.get("candidate_digest") is not None
        ):
            raise AuthorityDeploymentError("authority initial release requires dormant local state")
    elif local_heads != {previous_head}:
        raise AuthorityDeploymentError("authority current head differs from local state")

    proposed_ledger = json.loads(json.dumps(ledger_before))
    if resume_core is not None:
        if (
            resume_core.get("transition_kind") != transition_kind
            or resume_core.get("source_digest") != source_binding["source_digest"]
            or resume_core.get("runtime_digest") != source_binding["runtime_digest"]
            or resume_core.get("runtime_commit") != source_binding["runtime_commit"]
            or resume_core.get("schedule_digest") != source_binding["schedule_digest"]
            or resume_core.get("ledger_header_digest") != source_binding["ledger_header_digest"]
            or type(resume_core.get("proposed_after_business")) is not dict
        ):
            raise AuthorityDeploymentError("authority transition recovery core binding drifted")
        proposed_ledger.update(resume_core["proposed_after_business"])
        attempt_ordinal = resume_core.get("attempt_ordinal")  # type: ignore[assignment]
        permit_digest = resume_core.get("permit_digest")  # type: ignore[assignment]
        evidence_root_digest = resume_core.get("evidence_root_digest")  # type: ignore[assignment]
        receipt_digest = resume_core.get("receipt_digest")  # type: ignore[assignment]
    else:
        if transition_kind == "initial-release" and proposed_ledger["phase_state"] == "unopened":
            proposed_ledger["phase_state"] = "open"
        if ledger_mutate is not None:
            ledger_mutate(proposed_ledger)
    if transition_kind == "reserve_attempt" and attempt_ordinal is None:
        if not proposed_ledger["attempts"]:
            raise AuthorityDeploymentError("authority reserve transition produced no attempt")
        attempt_ordinal = proposed_ledger["attempts"][-1]["attempt_ordinal"]
    if transition_kind in {"mark_invocation_started", "commit_attempt"} and (
        permit_digest is None or evidence_root_digest is None
        or (transition_kind == "commit_attempt" and receipt_digest is None)
    ):
        if type(attempt_ordinal) is not int or not 1 <= attempt_ordinal <= len(proposed_ledger["attempts"]):
            raise AuthorityDeploymentError("authority transition attempt binding is unavailable")
        attempt = proposed_ledger["attempts"][attempt_ordinal - 1]
        if permit_digest is None:
            permit_digest = attempt["permit_digest"]
        if evidence_root_digest is None:
            evidence_root_digest = attempt["evidence_root_digest"]
        if transition_kind == "commit_attempt" and receipt_digest is None:
            receipt_digest = attempt["receipt_digest"]
    lock_before_digest = _digest(lock_before_bytes)
    ledger_before_digest = _digest(ledger_before_bytes)
    core: dict[str, object] = {
        "record_type": "stage_d_authority_transition_core_v1",
        "schema_version": 1,
        "transition_kind": transition_kind,
        "lock_before_bytes_digest": lock_before_digest,
        "ledger_before_bytes_digest": ledger_before_digest,
        "source_digest": source_binding["source_digest"],
        "runtime_digest": source_binding["runtime_digest"],
        "runtime_commit": source_binding["runtime_commit"],
        "schedule_digest": source_binding["schedule_digest"],
        "ledger_header_digest": source_binding["ledger_header_digest"],
        "lock_after_revision": int(lock_before["revision"]) + 1,
        "ledger_after_revision": int(ledger_before["revision"]) + 1,
        "attempt_ordinal": attempt_ordinal,
        "permit_digest": permit_digest,
        "evidence_root_digest": evidence_root_digest,
        "receipt_digest": receipt_digest,
        "proposed_after_business": {
            key: value for key, value in proposed_ledger.items()
            if key not in {
                "dormant_only", "external_monotonic_head_digest", "revision",
                "previous_revision_digest", "self_digest",
            }
        },
    }
    if resume_core is not None and core != resume_core:
        raise AuthorityDeploymentError("authority transition recovery core changed")
    journal = Path(lock_root) / ".authority-execution-transition"
    if journal.exists():
        if journal.is_symlink() or not journal.is_dir():
            raise AuthorityDeploymentError("authority transition journal is ambiguous")
    else:
        journal.mkdir(mode=0o700)
    journal.chmod(0o700)
    lock_sibling = journal / "lock-before.bin"
    ledger_sibling = journal / "ledger-before.bin"
    core_path = journal / "proposed-after-core.json"
    status_path = journal / "journal.json"
    _atomic_private_write(lock_sibling, lock_before_bytes)
    _atomic_private_write(ledger_sibling, ledger_before_bytes)
    _atomic_private_write(core_path, _canonical(core))
    status: dict[str, object] = {
        "record_type": "stage_d_authority_transition_journal_v1",
        "schema_version": 1,
        "prepare_attempted": False,
        "finalized": False,
    }
    _atomic_private_write(status_path, _canonical(status))
    status["prepare_attempted"] = True
    _atomic_private_write(status_path, _canonical(status))
    prepared = authority.execution_anchor_prepare(str(previous_head), core)
    token = prepared.get("prepare_token")
    reserved_head = prepared.get("reserved_next_head")
    core_digest = prepared.get("core_digest")
    prepare_record_digest = prepared.get("authority_prepare_record_digest")
    if (
        type(token) is not str
        or re.fullmatch(r"[0-9a-f]{64}", token) is None
        or any(type(item) is not str or _DIGEST.fullmatch(item) is None for item in (reserved_head, core_digest, prepare_record_digest))
        or core_digest != _digest(_canonical(core))
    ):
        raise AuthorityDeploymentError("authority prepare result is invalid")
    prepare_record = {
        "prepare_token": token,
        "reserved_next_head": reserved_head,
        "core_digest": core_digest,
        "authority_prepare_record_digest": prepare_record_digest,
    }
    _atomic_private_write(journal / "prepare-record.json", _canonical(prepare_record))
    if _digest(_private_file_bytes(lock_sibling)) != lock_before_digest or _digest(_private_file_bytes(ledger_sibling)) != ledger_before_digest:
        raise AuthorityDeploymentError("authority transition before sibling drifted")

    (
        lock_after,
        ledger_after,
        lock_after_bytes,
        ledger_after_bytes,
        ledger_head_after_bytes,
    ) = _rebuild_expected_final_artifacts(
        lock_before=lock_before,
        ledger_before=ledger_before,
        core=core,
        reserved_head=str(reserved_head),
        authority_uid=int(authority_uid),
        ledger_name=ledger_path.name,
    )
    ledger_history_after_bytes = ledger_after_bytes
    state_binding: dict[str, object] = {
        **source_binding,
        "lock_before_revision": lock_before["revision"],
        "lock_before_self_digest": lock_before["self_digest"],
        "lock_after_revision": lock_after["revision"],
        "lock_after_self_digest": lock_after["self_digest"],
        "authority_uid": authority_uid,
        "ledger_before_revision": ledger_before["revision"],
        "ledger_before_self_digest": ledger_before["self_digest"],
        "ledger_after_revision": ledger_after["revision"],
        "ledger_after_self_digest": ledger_after["self_digest"],
        "attempt_ordinal": attempt_ordinal,
        "permit_digest": permit_digest,
        "evidence_root_digest": evidence_root_digest,
        "receipt_digest": receipt_digest,
        "previous_external_monotonic_head": previous_head,
        "current_external_monotonic_head": reserved_head,
        "transition_kind": transition_kind,
        "state_revision": int(lock_before["revision"]),
        "publication_status": "committed",
        "test_only": test_only,
    }
    state = {
        "record_type": _EXECUTION_STATE_RECORD_TYPE, "schema_version": 1,
        **state_binding, "self_digest": "",
    }
    state["self_digest"] = _execution_state_digest(state)
    state = _validate_execution_state(state, expected_binding=state_binding, allow_test_only=test_only)
    candidate: dict[str, object] = {
        "record_type": "stage_d_authority_transition_candidate_v1",
        "schema_version": 1,
        "expected_previous_head": previous_head,
        "reserved_next_head": reserved_head,
        "core_digest": core_digest,
        "prepare_token_digest": _digest(token.encode("ascii")),
        "authority_prepare_record_digest": prepare_record_digest,
        "lock_before_bytes_digest": lock_before_digest,
        "ledger_before_bytes_digest": ledger_before_digest,
        "final_lock_bytes_digest": _digest(lock_after_bytes),
        "final_ledger_bytes_digest": _digest(ledger_after_bytes),
        "final_ledger_history_bytes_digest": _digest(ledger_history_after_bytes),
        "final_ledger_snapshot_bytes_digest": _digest(ledger_after_bytes),
        "final_ledger_head_bytes_digest": _digest(ledger_head_after_bytes),
        "final_lock_self_digest": lock_after["self_digest"],
        "final_ledger_self_digest": ledger_after["self_digest"],
        "transition_kind": transition_kind,
        "execution_state_digest": state["self_digest"],
        "test_only": test_only,
        "candidate_digest": "",
    }
    candidate["candidate_digest"] = _candidate_digest(candidate)
    _atomic_private_write(journal / "lock-after.bin", lock_after_bytes)
    _atomic_private_write(journal / "ledger-after.bin", ledger_after_bytes)
    _atomic_private_write(journal / "ledger-history-after.bin", ledger_history_after_bytes)
    _atomic_private_write(journal / "ledger-head-after.bin", ledger_head_after_bytes)
    _atomic_private_write(journal / "execution-state.json", _canonical(state))
    _atomic_private_write(journal / "final-candidate.json", _canonical(candidate))
    committed = authority.execution_anchor_commit(token, candidate)
    if committed.get("current_external_monotonic_head") != reserved_head or committed.get("candidate_digest") != candidate["candidate_digest"]:
        raise AuthorityDeploymentError("authority execution commit drifted")
    _atomic_private_write(lock_path, lock_after_bytes)
    root_fd = execution_ledger._open_private_root(Path(ledger_root))
    try:
        execution_ledger._publish_journaled_state_artifacts(
            root_fd,
            ledger_path.name,
            history_payload=ledger_history_after_bytes,
            snapshot_payload=ledger_after_bytes,
            head_payload=ledger_head_after_bytes,
            before_state=ledger_before,
        )
    finally:
        os.close(root_fd)
    _atomic_private_write(Path(lock_root) / "authority-execution-state.json", _canonical(state))
    final_current = authority.execution_anchor_current()
    if final_current.get("current_external_monotonic_head") != reserved_head or final_current.get("candidate_digest") != candidate["candidate_digest"]:
        raise AuthorityDeploymentError("authority finalized execution anchor drifted")
    if _private_file_bytes(lock_path, maximum=16_384) != lock_after_bytes or _private_file_bytes(ledger_path) != ledger_after_bytes:
        raise AuthorityDeploymentError("authority local publication drifted")
    status["finalized"] = True
    _atomic_private_write(status_path, _canonical(status))
    return state


def _commit_authority_transition(**values: object) -> dict[str, object]:
    lock_root = Path(values["lock_root"])
    if not lock_root.is_absolute() or lock_root.is_symlink() or not lock_root.is_dir():
        raise AuthorityDeploymentError("authority transition lock root is unsafe")
    info = lock_root.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise AuthorityDeploymentError("authority transition lock root is unsafe")
    mutex = lock_root / ".authority-execution-transaction.lock"
    flags = os.O_RDWR | os.O_CREAT | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = -1
    try:
        fd = os.open(mutex, flags, 0o600)
        held = os.fstat(fd)
        named = mutex.stat(follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode) or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600 or held.st_nlink != 1
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = os.fstat(fd)
        named = mutex.stat(follow_symlinks=False)
        if (locked.st_dev, locked.st_ino) != (named.st_dev, named.st_ino):
            raise OSError
        return _commit_authority_transition_unlocked(**values)  # type: ignore[arg-type]
    except OSError as error:
        raise AuthorityDeploymentError("authority transition mutex is unsafe") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _build_authority_transaction_entrypoints():
    production_capability = object()
    test_capability = object()

    def validate_capability(capability: object, authority: object, test_only: object) -> None:
        if capability is production_capability:
            valid = type(authority) is ExternalCompletionAuthority and test_only is False
        elif capability is test_capability:
            valid = type(authority) is _TestCompletionAuthority and test_only is True
        else:
            valid = False
        if not valid:
            raise AuthorityDeploymentError("authority transaction capability/type/mode is invalid")

    def production_transaction(**values: object) -> dict[str, object]:
        try:
            authority = get_completion_authority()
        except (GenerationTerminationError, OSError) as error:
            raise AuthorityDeploymentError("external completion Authority is unavailable") from error
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("external completion Authority type is invalid")
        return _commit_authority_transition(
            **values,
            authority=authority,
            test_only=False,
            _transaction_capability=production_capability,
        )

    def publish_for_test(
        *,
        lock_root: Path,
        ledger_roots: tuple[Path, ...],
        binding: Mapping[str, object],
        authority: _TestCompletionAuthority,
        allow_test_seam: bool,
    ) -> dict[str, object]:
        if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
            raise AuthorityDeploymentError("private Authority test seam is disabled")
        if type(ledger_roots) is not tuple or len(ledger_roots) != 1:
            raise AuthorityDeploymentError("private Authority test seam requires one ledger root")
        roots = (Path(lock_root), Path(ledger_roots[0]))
        if any(not root.is_absolute() or not root.is_dir() or root.is_symlink() for root in roots):
            raise AuthorityDeploymentError("private Authority test root is unsafe")
        return _commit_authority_transition(
            lock_root=roots[0],
            ledger_root=roots[1],
            binding=binding,
            authority=authority,
            transition_kind="initial-release",
            attempt_ordinal=None,
            permit_digest=None,
            evidence_root_digest=None,
            receipt_digest=None,
            test_only=True,
            _transaction_capability=test_capability,
        )

    def transition_for_test(
        *,
        lock_root: Path,
        ledger_root: Path,
        binding: Mapping[str, object],
        authority: _TestCompletionAuthority,
        transition_kind: str,
        attempt_ordinal: int | None,
        permit_digest: str | None,
        evidence_root_digest: str | None,
        receipt_digest: str | None,
        allow_test_seam: bool,
        ledger_mutate: Callable[[dict[str, object]], None] | None = None,
    ) -> dict[str, object]:
        if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
            raise AuthorityDeploymentError("private Authority test seam is disabled")
        return _commit_authority_transition(
            lock_root=Path(lock_root),
            ledger_root=Path(ledger_root),
            binding=binding,
            authority=authority,
            transition_kind=transition_kind,
            attempt_ordinal=attempt_ordinal,
            permit_digest=permit_digest,
            evidence_root_digest=evidence_root_digest,
            receipt_digest=receipt_digest,
            test_only=True,
            ledger_mutate=ledger_mutate,
            _transaction_capability=test_capability,
        )

    return validate_capability, production_transaction, publish_for_test, transition_for_test


(
    _validate_transaction_capability,
    _commit_production_authority_transaction,
    _publish_authority_execution_state_for_test,
    _commit_authority_transition_for_test,
) = _build_authority_transaction_entrypoints()
del _build_authority_transaction_entrypoints


def _commit_authority_ledger_transition(
    *, lock_root: Path, ledger_root: Path, experiment_generation: str,
    authorization_phase: str, transition_kind: str,
    mutate: Callable[[dict[str, object]], None], attempt_ordinal: int | None,
    permit_digest: str | None, evidence_root_digest: str | None,
    receipt_digest: str | None,
) -> dict[str, object]:
    """Internal active-mode owner; no caller can inject Authority evidence."""

    from .execution_ledger import load_execution_ledger

    try:
        state_value = json.loads(
            _private_file_bytes(Path(lock_root) / "authority-execution-state.json").decode("utf-8")
        )
    except (UnicodeError, json.JSONDecodeError, OSError) as error:
        raise AuthorityDeploymentError("active Authority execution state is unavailable") from error
    if type(state_value) is not dict:
        raise AuthorityDeploymentError("active Authority execution state is invalid")
    if state_value.get("record_type") == "stage_d_authority_execution_state_v2":
        phase_binding = {
            key: state_value.get(key) for key in _E4_EXECUTION_STATE_V2_BINDING_FIELDS
        }
        active = validate_e4_authority_execution_state_v2(
            state_value, expected_binding=phase_binding
        )
        if authorization_phase != active["selected_phase"]:
            raise AuthorityDeploymentError("e4 selected ledger phase drifted")
        current = load_execution_ledger(
            root=Path(ledger_root),
            experiment_generation=experiment_generation,
            authorization_phase=authorization_phase,
        )
        proposed = json.loads(json.dumps(current))
        mutate(proposed)
        proposed["revision"] = int(current["revision"]) + 1
        proposed["previous_revision_digest"] = current["self_digest"]
        proposed["self_digest"] = ""
        from . import execution_ledger

        proposed["self_digest"] = execution_ledger._self_digest(proposed)
        proposed = execution_ledger._validate_state(proposed)
        business = {field: active[field] for field in _E4_DUAL_BUSINESS_FIELDS}
        business.update(
            transition_kind=transition_kind,
            state_revision=int(active["state_revision"]) + 1,
            lock_after_revision=int(active["lock_after_revision"]) + 1,
            **{
                f"{authorization_phase}_ledger_revision": proposed["revision"],
                f"{authorization_phase}_conservative_model_call_count": proposed[
                    "conservative_model_call_count"
                ],
                f"{authorization_phase}_phase_state": proposed["phase_state"],
            },
        )
        if transition_kind in {"reserve_attempt", "reserve_first_e4_attempt"}:
            if not proposed["attempts"]:
                raise AuthorityDeploymentError("e4 reservation produced no attempt")
            latest = proposed["attempts"][-1]
            business.update(
                attempt_ordinal=latest["attempt_ordinal"],
                evidence_root_digest=latest["evidence_root_digest"],
                receipt_digest=None,
            )
        elif transition_kind == "commit_attempt":
            business["receipt_digest"] = receipt_digest
        elif transition_kind == "close_execution_phase":
            business.update(
                attempt_ordinal=None,
                evidence_root_digest=None,
                receipt_digest=None,
            )
            if authorization_phase == "canary":
                business["canary_finalized"] = True
        token = _E4_PENDING_LEDGER_AFTER.set(
            {"phase": authorization_phase, "state": proposed}
        )
        try:
            _commit_e4_dual_ledger_transition(
                fixed_root=Path(lock_root),
                transition_kind=transition_kind,
                proposed_after_business=business,
                first_reservation_intent_bytes=None,
                permit_envelope_bytes=None,
                permit_marker_bytes=None,
            )
        finally:
            _E4_PENDING_LEDGER_AFTER.reset(token)
        return load_execution_ledger(
            root=Path(ledger_root),
            experiment_generation=experiment_generation,
            authorization_phase=authorization_phase,
        )
    raise AuthorityDeploymentError("current e4 transition requires active full-v2 state")


def publish_authority_execution_state(
    *, lock_root: Path, ledger_roots: tuple[Path, ...], binding: Mapping[str, object]
) -> dict[str, object]:
    raise AuthorityDeploymentError("historical authority publisher is disabled")

    # Historical implementation retained below for private source compatibility.
    source_binding = _validate_production_binding(binding)
    if type(ledger_roots) is not tuple or len(ledger_roots) != 1:
        raise AuthorityDeploymentError("authority publication requires one closed ledger root")
    return _commit_production_authority_transaction(
        lock_root=Path(lock_root), ledger_root=Path(ledger_roots[0]), binding=source_binding,
        transition_kind="initial-release", attempt_ordinal=None,
        permit_digest=None, evidence_root_digest=None, receipt_digest=None,
    )


def verify_current_external_execution_anchor(
    *, lock_root: Path, ledger_root: Path, expected_binding: Mapping[str, object]
) -> dict[str, object]:
    raise AuthorityDeploymentError("historical authority verifier is disabled")

    # Historical implementation retained below for private source compatibility.
    binding = _validate_production_binding(expected_binding)
    try:
        authority = get_completion_authority()
    except (GenerationTerminationError, OSError) as error:
        raise AuthorityDeploymentError("external completion Authority is unavailable") from error
    if type(authority) is not ExternalCompletionAuthority:
        raise AuthorityDeploymentError("external completion Authority type is invalid")
    state_path = Path(lock_root) / "authority-execution-state.json"
    try:
        state = json.loads(_private_file_bytes(state_path).decode("utf-8"))
        validated = validate_authority_execution_state(state, expected_binding=binding)
        current = authority.execution_anchor_current()
    except (UnicodeError, json.JSONDecodeError, GenerationTerminationError, ValueError) as error:
        raise AuthorityDeploymentError("current external execution anchor is invalid") from error
    if current.get("current_external_monotonic_head") != validated["current_external_monotonic_head"]:
        raise AuthorityDeploymentError("current external execution head is stale")
    try:
        from .external_execution_lock import _validate_record as validate_lock_record
        from .execution_ledger import load_execution_ledger

        lock = validate_lock_record(
            json.loads(_private_file_bytes(Path(lock_root) / "external-execution-lock.json").decode("utf-8"))
        )
        ledger_path = _ledger_snapshot_path(
            Path(ledger_root), schedule_digest=str(binding["schedule_digest"])
        )
        ledger_raw = json.loads(_private_file_bytes(ledger_path).decode("utf-8"))
        ledger = load_execution_ledger(
            root=Path(ledger_root),
            experiment_generation=str(ledger_raw["experiment_generation"]),
            authorization_phase=str(ledger_raw["authorization_phase"]),
        )
        candidate = json.loads(
            _private_file_bytes(
                Path(lock_root) / ".authority-execution-transition" / "final-candidate.json"
            ).decode("utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise AuthorityDeploymentError("current local execution anchor is invalid") from error
    if (
        lock["revision"] != validated["lock_after_revision"]
        or lock["self_digest"] != validated["lock_after_self_digest"]
        or ledger["revision"] != validated["ledger_after_revision"]
        or ledger["self_digest"] != validated["ledger_after_self_digest"]
        or lock["external_monotonic_head_digest"] != validated["current_external_monotonic_head"]
        or ledger["external_monotonic_head_digest"] != validated["current_external_monotonic_head"]
        or type(candidate) is not dict
        or candidate.get("candidate_digest") != current.get("candidate_digest")
        or candidate.get("execution_state_digest") != validated["self_digest"]
        or candidate.get("final_lock_bytes_digest")
        != _digest(_private_file_bytes(Path(lock_root) / "external-execution-lock.json"))
        or candidate.get("final_ledger_bytes_digest") != _digest(_private_file_bytes(ledger_path))
    ):
        raise AuthorityDeploymentError("current local/external execution anchor drifted")
    return validated


def _e4_handoff_failpoint(_label: str) -> None:
    """Private crash-test seam; production execution is a no-op."""


class _FixedE4DualHandoffAuthority:
    """Non-injectable adapter for the pinned external dual-ledger operations."""

    def __init__(self) -> None:
        authority = get_completion_authority()
        if type(authority) is not ExternalCompletionAuthority:
            raise AuthorityDeploymentError("fixed external Authority is unavailable")
        self._authority = authority

    def execution_anchor_current(self) -> Mapping[str, object]:
        return self._authority.execution_anchor_current()

    def dual_ledger_handoff_prepare(
        self, expected_previous_head: str, proposed_core: Mapping[str, object]
    ) -> Mapping[str, object]:
        return self._authority._request(
            "dual_ledger_handoff_prepare",
            expected_previous_head=expected_previous_head,
            proposed_core=dict(proposed_core),
        )

    def dual_ledger_handoff_commit(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> Mapping[str, object]:
        return self._authority._request(
            "dual_ledger_handoff_commit",
            prepare_token=prepare_token,
            final_candidate=dict(final_candidate),
        )


def _handoff_canary_to_screen(
    *,
    root: Path,
    experiment_generation: str,
    screen_schedule_slots: tuple[str, ...],
    screen_schedule_digest: str,
    canary_ledger_header_digest: str,
    screen_ledger_header_digest: str,
    authority: object,
    test_only: bool,
) -> dict[str, object]:
    """Journal and recover the one fixed two-ledger Authority handoff."""

    from . import execution_ledger

    if (
        type(test_only) is not bool
        or (
            type(authority) is not _TestCompletionAuthority
            if test_only
            else type(authority) is not _FixedE4DualHandoffAuthority
        )
        or not isinstance(root, Path)
        or not root.is_absolute()
        or root.is_symlink()
        or not root.is_dir()
        or root.stat().st_uid != os.getuid()
        or stat.S_IMODE(root.stat().st_mode) != 0o700
        or experiment_generation != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
        or type(screen_schedule_slots) is not tuple
        or not screen_schedule_slots
        or any(type(item) is not str for item in screen_schedule_slots)
        or any(
            type(item) is not str or _DIGEST.fullmatch(item) is None
            for item in (
                screen_schedule_digest,
                canary_ledger_header_digest,
                screen_ledger_header_digest,
            )
        )
    ):
        raise AuthorityDeploymentError("e4 dual-ledger handoff test seam is invalid")
    journal = root / ".e4-dual-ledger-handoff"
    if journal.exists():
        if journal.is_symlink() or not journal.is_dir() or stat.S_IMODE(journal.stat().st_mode) != 0o700:
            raise AuthorityDeploymentError("e4 dual-ledger handoff journal is unsafe")
    else:
        journal.mkdir(mode=0o700)
        directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        _e4_handoff_failpoint("journal-created")

    status_path = journal / "journal.json"
    before_path = journal / "canary-before.bin"
    core_path = journal / "handoff-core.json"
    prepare_path = journal / "prepare-record.json"
    candidate_path = journal / "final-candidate.json"
    final_names = (
        "canary-after.bin",
        "canary-head-after.bin",
        "screen-after.bin",
        "screen-head-after.bin",
        "lock-after.bin",
        "screen-active-after.bin",
    )
    allowed_journal_names = {
        "journal.json",
        "canary-before.bin",
        "handoff-core.json",
        "prepare-record.json",
        "final-candidate.json",
        *final_names,
    }
    if any(path.name not in allowed_journal_names for path in journal.iterdir()):
        raise AuthorityDeploymentError("e4 dual-ledger handoff journal has a foreign sibling")
    if not before_path.exists():
        if any(path.exists() for path in (status_path, core_path, prepare_path, candidate_path)):
            raise AuthorityDeploymentError("e4 dual-ledger handoff journal is incomplete")
        canary_name = f"{execution_ledger._namespace(experiment_generation, 'canary')}.json"
        root_fd = execution_ledger._open_private_root(root)
        try:
            canary_before = execution_ledger._read_state(root_fd, canary_name)
            canary_before_bytes = execution_ledger._canonical(canary_before)
        finally:
            os.close(root_fd)
        if canary_before["phase_state"] != "open" or any(
            item["state"] != "committed" for item in canary_before["attempts"]
        ):
            raise AuthorityDeploymentError("e4 Canary cannot hand off to Screen")
        _atomic_private_write(before_path, canary_before_bytes)
        _e4_handoff_failpoint("before-persisted")
    else:
        canary_before_bytes = _private_file_bytes(before_path)
        try:
            canary_before = execution_ledger._validate_state(
                json.loads(canary_before_bytes.decode("utf-8"))
            )
        except (UnicodeError, json.JSONDecodeError, ValueError) as error:
            raise AuthorityDeploymentError("e4 dual-ledger handoff before image is invalid") from error
        canary_name = f"{execution_ledger._namespace(experiment_generation, 'canary')}.json"
    core: dict[str, object] = {
        "record_type": "stage_d_e4_dual_ledger_handoff_core_v1",
        "schema_version": 1,
        "experiment_generation": experiment_generation,
        "canary_before_bytes_digest": _digest(canary_before_bytes),
        "schedule_digest": screen_schedule_digest,
        "canary_ledger_header_digest": canary_ledger_header_digest,
        "screen_ledger_header_digest": screen_ledger_header_digest,
        "generation_call_count_before_screen": 1,
        "canary_cap": 1,
        "screen_cap": 40,
        "generation_cap": 41,
    }
    core_bytes = _canonical(core)
    if status_path.exists() and not core_path.exists():
        raise AuthorityDeploymentError("e4 dual-ledger handoff core is missing")
    if core_path.exists():
        if _private_file_bytes(core_path) != core_bytes:
            raise AuthorityDeploymentError("e4 dual-ledger handoff core drifted")
    else:
        _atomic_private_write(core_path, core_bytes)
        _e4_handoff_failpoint("core-persisted")
    status = {
        "record_type": "stage_d_e4_dual_ledger_handoff_journal_v1",
        "schema_version": 1,
        "journal_state": "prepare-attempted",
        "final_lock_bytes_digest": None,
        "final_screen_active_state_bytes_digest": None,
    }
    if status_path.exists():
        try:
            status = json.loads(_private_file_bytes(status_path).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityDeploymentError("e4 dual-ledger handoff status is invalid") from error
        if type(status) is not dict or set(status) != {
            "record_type", "schema_version", "journal_state",
            "final_lock_bytes_digest", "final_screen_active_state_bytes_digest",
        }:
            raise AuthorityDeploymentError("e4 dual-ledger handoff status is invalid")
    else:
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("prepare-attempted")

    current = authority.execution_anchor_current()
    previous_head = current.get("current_external_monotonic_head")
    authority_uid = current.get("authority_uid")
    if (
        type(previous_head) is not str
        or _DIGEST.fullmatch(previous_head) is None
        or type(authority_uid) is not int
        or authority_uid < 0
        or authority_uid == os.getuid()
    ):
        raise AuthorityDeploymentError("e4 dual-ledger handoff Authority head is invalid")
    if prepare_path.exists():
        try:
            prepared = json.loads(_private_file_bytes(prepare_path).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise AuthorityDeploymentError("e4 dual-ledger handoff prepare is invalid") from error
        expected_previous = prepared.get("expected_previous_head")
    else:
        expected_previous = previous_head
        response = authority.dual_ledger_handoff_prepare(str(expected_previous), core)
        prepared = {"expected_previous_head": expected_previous, **response}
        _atomic_private_write(prepare_path, _canonical(prepared))
        status["journal_state"] = "authority-prepared"
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("authority-prepared")
    token = prepared.get("prepare_token")
    reserved_head = prepared.get("reserved_next_head")
    if (
        type(token) is not str
        or re.fullmatch(r"[0-9a-f]{64}", token) is None
        or type(expected_previous) is not str
        or _DIGEST.fullmatch(expected_previous) is None
        or type(reserved_head) is not str
        or _DIGEST.fullmatch(reserved_head) is None
        or prepared.get("core_digest") != _digest(core_bytes)
        or type(prepared.get("authority_prepare_record_digest")) is not str
        or _DIGEST.fullmatch(str(prepared["authority_prepare_record_digest"])) is None
    ):
        raise AuthorityDeploymentError("e4 dual-ledger handoff prepare drifted")

    canary_after = dict(canary_before)
    canary_after.update(
        phase_state="closed",
        dormant_only=False,
        external_monotonic_head_digest=reserved_head,
        revision=int(canary_before["revision"]) + 1,
        previous_revision_digest=canary_before["self_digest"],
        self_digest="",
    )
    screen_after: dict[str, object] = {
        "record_type": execution_ledger.EXECUTION_LEDGER_RECORD_TYPE,
        "schema_version": 2,
        "experiment_generation": experiment_generation,
        "authorization_phase": "screen",
        "phase_state": "unopened",
        "schedule_slots": list(screen_schedule_slots),
        "schedule_digest": screen_schedule_digest,
        "permit_digest": None,
        "generation_call_count_before_phase": 1,
        "attempt_record_count": 0,
        "conservative_model_call_count": 0,
        "generation_conservative_model_call_count": 1,
        "next_attempt_ordinal": 1,
        "attempts": [],
        "recovery_epochs": [],
        "dormant_only": False,
        "external_monotonic_head_digest": reserved_head,
        "revision": 1,
        "previous_revision_digest": None,
        "self_digest": "",
    }
    canary_history, canary_bytes, _canary_head_name, canary_head_bytes = execution_ledger._state_artifact_payloads(canary_name, canary_after)
    screen_name = f"{execution_ledger._namespace(experiment_generation, 'screen')}.json"
    screen_history, screen_bytes, _screen_head_name, screen_head_bytes = execution_ledger._state_artifact_payloads(screen_name, screen_after)
    from .external_execution_lock import external_execution_lock_self_digest

    final_lock: dict[str, object] = {
        "record_type": "stage_d_external_execution_lock_v1",
        "schema_version": 1,
        "locked_generations": ["ghb-stage-d-g10-gpt-5p6-sol-high-e3"],
        "permanently_locked_generations": ["ghb-stage-d-g10-gpt-5p6-sol-high-e3"],
        "source_digest": canary_ledger_header_digest,
        "runtime_digest": screen_ledger_header_digest,
        "dormant_only": False,
        "external_monotonic_head_digest": reserved_head,
        "external_anchor_authority_uid": authority_uid,
        "revision": 1,
        "self_digest": "",
    }
    final_lock["self_digest"] = external_execution_lock_self_digest(final_lock)
    final_lock_bytes = _canonical(final_lock)
    canary_final = json.loads(canary_bytes.decode("utf-8"))
    screen_final = json.loads(screen_bytes.decode("utf-8"))
    canary_head = json.loads(canary_head_bytes.decode("utf-8"))
    screen_head = json.loads(screen_head_bytes.decode("utf-8"))
    screen_active = build_e4_authority_execution_state_v2(binding={
        "attempt_ordinal": None,
        "authority_uid": authority_uid,
        "canary_conservative_model_call_count": canary_final["conservative_model_call_count"],
        "canary_finalized": True,
        "canary_ledger_head_self_digest": canary_head["self_digest"],
        "canary_ledger_header_digest": canary_ledger_header_digest,
        "canary_ledger_revision": canary_final["revision"],
        "canary_ledger_self_digest": canary_final["self_digest"],
        "canary_model_call_cap": 1,
        "canary_phase_state": "closed",
        "canary_schedule_digest": canary_final["schedule_digest"],
        "current_external_monotonic_head": reserved_head,
        "evidence_root_digest": None,
        "experiment_generation": experiment_generation,
        "first_reservation_intent_digest": None,
        "generation_call_count_before_phase": 1,
        "generation_model_call_cap": 41,
        "issue_event_digest": None,
        "lock_after_revision": final_lock["revision"],
        "lock_after_self_digest": final_lock["self_digest"],
        "lock_before_revision": 0,
        "lock_before_self_digest": _digest(_canonical({"head": expected_previous})),
        "permit_consume_marker_self_digest": None,
        "permit_digest": None,
        "previous_external_monotonic_head": expected_previous,
        "publication_status": "committed",
        "receipt_digest": None,
        "runtime_commit": "0" * 40,
        "runtime_digest": screen_ledger_header_digest,
        "screen_conservative_model_call_count": screen_final["conservative_model_call_count"],
        "screen_ledger_head_self_digest": screen_head["self_digest"],
        "screen_ledger_header_digest": screen_ledger_header_digest,
        "screen_ledger_revision": screen_final["revision"],
        "screen_ledger_self_digest": screen_final["self_digest"],
        "screen_model_call_cap": 40,
        "screen_phase_state": "unopened",
        "screen_schedule_digest": screen_schedule_digest,
        "selected_phase": "screen",
        "source_digest": canary_ledger_header_digest,
        "state_revision": final_lock["revision"],
        "test_only": test_only,
        "transition_core_digest": prepared["core_digest"],
        "transition_kind": "handoff_canary_to_screen",
    })
    screen_active_bytes = _canonical(screen_active)
    final_payloads = (
        canary_bytes, canary_head_bytes, screen_bytes, screen_head_bytes,
        final_lock_bytes, screen_active_bytes,
    )
    for name, payload in zip(final_names, final_payloads, strict=True):
        path = journal / name
        if path.exists():
            if _private_file_bytes(path) != payload:
                raise AuthorityDeploymentError("e4 dual-ledger handoff final artifact drifted")
        else:
            _atomic_private_write(path, payload)
    candidate: dict[str, object] = {
        "record_type": "stage_d_e4_dual_ledger_handoff_candidate_v1",
        "schema_version": 1,
        "expected_previous_head": expected_previous,
        "reserved_next_head": reserved_head,
        "core_digest": prepared["core_digest"],
        "prepare_token_digest": _digest(token.encode("ascii")),
        "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
        "canary_after_bytes_digest": _digest(canary_bytes),
        "screen_after_bytes_digest": _digest(screen_bytes),
        "final_lock_bytes_digest": _digest(final_lock_bytes),
        "final_screen_active_state_bytes_digest": _digest(screen_active_bytes),
        "test_only": test_only,
        "candidate_digest": "",
    }
    candidate["candidate_digest"] = _candidate_digest(candidate)
    for field in ("final_lock_bytes_digest", "final_screen_active_state_bytes_digest"):
        if status[field] not in {None, candidate[field]}:
            raise AuthorityDeploymentError("e4 dual-ledger handoff final binding drifted")
        status[field] = candidate[field]
    _atomic_private_write(status_path, _canonical(status))
    candidate_bytes = _canonical(candidate)
    if candidate_path.exists():
        if _private_file_bytes(candidate_path) != candidate_bytes:
            raise AuthorityDeploymentError("e4 dual-ledger handoff candidate drifted")
    else:
        _atomic_private_write(candidate_path, candidate_bytes)
        status["journal_state"] = "candidate-persisted"
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("candidate-persisted")

    current = authority.execution_anchor_current()
    if current.get("current_external_monotonic_head") == expected_previous:
        current = authority.dual_ledger_handoff_commit(token, candidate)
        status["journal_state"] = "authority-committed"
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("authority-committed")
    if (
        current.get("current_external_monotonic_head") != reserved_head
        or current.get("candidate_digest") != candidate["candidate_digest"]
    ):
        raise AuthorityDeploymentError("e4 dual-ledger handoff Authority history drifted")
    root_fd = execution_ledger._open_private_root(root)
    try:
        canary = execution_ledger._publish_journaled_state_artifacts(
            root_fd,
            canary_name,
            history_payload=canary_bytes,
            snapshot_payload=canary_bytes,
            head_payload=canary_head_bytes,
            before_state=canary_before,
        )
        status["journal_state"] = "canary-published"
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("canary-published")
        screen = execution_ledger._publish_new_journaled_state_artifacts(
            root_fd,
            screen_name,
            history_payload=screen_bytes,
            snapshot_payload=screen_bytes,
            head_payload=screen_head_bytes,
        )
        for final_name, final_payload in (
            ("external-execution-lock.json", final_lock_bytes),
            ("authority-execution-state.json", screen_active_bytes),
        ):
            existing_final = execution_ledger._read_named_payload(root_fd, final_name)
            if existing_final is None:
                execution_ledger._publish_payload(
                    root_fd, final_name, final_payload, replace=False
                )
            elif existing_final != final_payload:
                raise AuthorityDeploymentError("e4 dual-ledger handoff final publication drifted")
        status["journal_state"] = "screen-published"
        _atomic_private_write(status_path, _canonical(status))
        _e4_handoff_failpoint("screen-published")
    finally:
        os.close(root_fd)
    status["journal_state"] = "finalized"
    _atomic_private_write(status_path, _canonical(status))
    return {
        "canary": canary,
        "screen": screen,
        "authority_current_head": reserved_head,
        "candidate_digest": candidate["candidate_digest"],
    }


def _fixed_handoff_canary_to_screen(
    *,
    root: Path,
    experiment_generation: str,
    screen_schedule_slots: tuple[str, ...],
    screen_schedule_digest: str,
    canary_ledger_header_digest: str,
    screen_ledger_header_digest: str,
) -> dict[str, object]:
    """Hard-deny the superseded second e4 handoff owner."""

    raise AuthorityDeploymentError("legacy e4 dual-ledger handoff owner is disabled")


def _handoff_canary_to_screen_for_test(
    *,
    root: Path,
    experiment_generation: str,
    screen_schedule_slots: tuple[str, ...],
    screen_schedule_digest: str,
    canary_ledger_header_digest: str,
    screen_ledger_header_digest: str,
    authority: object,
    allow_test_seam: object,
) -> dict[str, object]:
    if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
        raise AuthorityDeploymentError("e4 dual-ledger handoff test seam is invalid")
    raise AuthorityDeploymentError("legacy e4 dual-ledger handoff test owner is disabled")


__all__ = [
    "AuthorityDeploymentContract",
    "AuthorityDeploymentError",
    "E4PhasePermit",
    "attach_external_attestation",
    "build_observation_leaf",
    "build_authority_probe_result",
    "build_authority_execution_state_candidate",
    "build_e4_authority_execution_state_v2",
    "evaluate_rejection_matrix",
    "merge_operator_observation",
    "publish_e4_initial_release",
    "run_authority_deployment_probe",
    "issue_e4_phase_permit",
    "verify_e4_phase_permit",
    "verify_e4_first_reservation_history",
    "validate_authority_execution_state",
    "validate_e4_authority_execution_state_v2",
    "verify_current_e4_external_execution_anchor",
    "verify_authority_deployment_binding",
    "verify_authority_deployment_evidence",
]
