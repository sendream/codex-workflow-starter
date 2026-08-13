"""Fail-closed binding for a live adapter, manifest, and user authorization."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import threading
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from .authorization import (
    AuthorizationError,
    _issue_e4_first_reservation_permit_for_test,
    issue_e4_first_reservation_permit,
    validate_dormant_e4_packet,
    validate_historical_e3_authorization_packet_v1,
)
from .auth_metadata import AuthMetadataError, read_auth_metadata
from .auth_route import (
    AuthRouteError,
    build_historical_e3_auth_route_contract_v1,
    validate_historical_e3_auth_route_contract_v1,
)
from .authority_deployment import (
    AuthorityDeploymentError,
    E4PhasePermit,
    _TestCompletionAuthority,
    _verify_current_e4_external_execution_anchor_for_test,
    verify_current_e4_external_execution_anchor,
)
from .generation_termination import (
    GenerationTerminationError,
    _configured_e4_fixed_root_for_test,
    configured_e4_fixed_root,
)
from .codex_bridge import (
    BridgeError,
    digest_codex_binary,
    digest_codex_home,
    validate_provider_home_shape,
    validate_live_bridge_argv,
)
from .frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    stage_d_source_digest,
    stage_d_source_digest_at_commit,
)
from .manifest import (
    ManifestError,
    validate_historical_e3_manifest_v1,
    validate_runtime_artifacts,
)
from .generation_contract import E3_SOL_HIGH_GENERATION
from .network_policy import NetworkPolicyError
from .egress_guard import EgressGuardError
from .preflight import PreflightError, run_read_only_preflight
from .sandbox_runtime import ReadScopeProbeResult, SandboxError, run_read_scope_probe
from .generation_termination import (
    GenerationTerminationError,
    acquire_generation_lease,
    assert_generation_open,
    generation_state_root_from_boundary,
)
from .external_execution_lock import (
    assert_generation_execution_allowed,
    callback_free_generation,
)


LIVE_ADMISSION_FAILURE_CODES = frozenset(
    {
        "live_admission_invalid",
        "manifest_invalid",
        "authorization_invalid",
        "boundary_binding_invalid",
        "approved_argv_invalid",
        "source_binding_invalid",
        "runtime_materials_invalid",
        "auth_route_invalid",
        "network_policy_invalid",
        "egress_guard_invalid",
        "authority_receipt_invalid",
        "bridge_route_invalid",
        "runtime_identity_invalid",
        "auth_metadata_invalid",
        "review_invalid",
        "preflight_invalid",
    }
)


class LiveBoundaryError(ValueError):
    """The live execution inputs do not describe one authorized run."""

    def __init__(
        self,
        message: str,
        *,
        failure_code: str = "live_admission_invalid",
    ) -> None:
        if type(message) is not str or not message:
            raise TypeError("live boundary error message must be a non-empty string")
        if failure_code not in LIVE_ADMISSION_FAILURE_CODES:
            raise ValueError("live admission failure code is not registered")
        super().__init__(message)
        self.failure_code = failure_code


FORMAL_EXECUTION_DENIAL = "formal-disabled-this-round"


def _is_formal_phase(value: object) -> bool:
    """Read only an inert built-in phase selector without invoking callbacks."""

    if type(value) is not dict or any(type(key) is not str for key in value):
        return False
    phase = dict.get(value, "authorization_phase")
    return type(phase) is str and phase == "formal"


def _runtime_artifact_failure_code(error: ManifestError) -> str:
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, AuthRouteError):
            return "auth_route_invalid"
        if isinstance(cause, NetworkPolicyError):
            return "network_policy_invalid"
        if isinstance(cause, EgressGuardError):
            return "egress_guard_invalid"
        if isinstance(cause, AuthorityDeploymentError):
            return "authority_receipt_invalid"
        cause = cause.__cause__
    return "runtime_materials_invalid"


_PERMIT_SEAL = object()
_STAGE_D_REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "verdict",
        "unresolved_findings",
        "global_m0_independent_established",
        "attestation_allowed",
        "phase1b_ready",
        "review_digest",
        "attestation_digest",
        "verified_result_digest",
        "reviewer_identity",
        "review_record_digest",
        "stage_d_source_digest",
    }
)
_CANARY_SOURCE_REVIEW_REQUIRED = frozenset(
    {
        "record_type",
        "reviewer_id",
        "reviewed_head",
        "runtime_head",
        "source_digest",
        "verdict",
        "scope",
        "model_calls",
        "credentials_read",
        "permit_generated",
        "authorization_generated",
        "attestation_generated",
        "non_authorizing",
        "phase1b_readiness",
        "evidence",
        "limitations",
    }
)
_CANARY_SOURCE_REVIEW_OPTIONAL = frozenset(
    {"runtime_re_review", "binding_recommendation", "review_record_digest"}
)
_CANARY_COMPOSITE_REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "status",
        "suite_generation",
        "handoff_head",
        "legacy_g10_evidence",
        "runtime_safety_review",
        "runtime_safety_review_record",
        "claims",
        "model_calls",
        "credentials_read",
        "permit_generated",
        "limitations",
    }
)
_CANARY_COMPOSITE_CLAIMS = {
    "legacy_g10_m0_inherited": True,
    "new_global_m0_established": False,
    "new_attestation_issued_or_allowed": False,
    "canary_packet_preparation_only": True,
    "canary_authorized": False,
    "screen_authorized": False,
    "formal_authorized": False,
    "production_authorized": False,
}
_CANARY_COMPOSITE_LEGACY_FIELDS = frozenset(
    {
        "scope",
        "implementation_commit",
        "handoff_archive_digest",
        "global_m0_review_digest",
        "verified_result_digest",
        "local_unsigned_attestation_digest",
        "attestation_rebuild_review_file_digest",
        "rebuild_review_verdict",
        "phase1b_ready",
    }
)
_CANARY_COMPOSITE_RUNTIME_FIELDS = frozenset(
    {
        "reviewed_handoff_head",
        "runtime_head",
        "source_digest",
        "review_record_digest",
        "verdict",
        "scope",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_PREFLIGHT_MANIFEST_FIELDS = frozenset(
    {
        "record_type",
        "manifest_version",
        "suite_generation",
        "review_digest",
        "attestation_digest",
        "verified_result_digest",
        "model_digest",
        "endpoint_digest",
        "configuration_digest",
        "provider_epoch",
        "resource_contract_digest",
        "trial_cap",
    }
)
_CONSUMED_NONCES: set[str] = set()
_CONSUMED_NONCES_LOCK = threading.Lock()


def _preflight_review(review: Mapping[str, object], *, stage_digest: str) -> dict[str, object]:
    """Project a Stage-D review wrapper into the frozen Stage-C contract."""

    if set(review) != _STAGE_D_REVIEW_FIELDS:
        raise LiveBoundaryError("Stage-D prelive review fields are not closed")
    if (
        review["record_type"] != "stage_d_prelive_review"
        or review["suite_generation"] != "ghb-calibration-v2-g10"
        or review["verdict"] != "PASS"
        or review["unresolved_findings"] != []
        or review["global_m0_independent_established"] is not True
        or review["attestation_allowed"] is not True
        or review["phase1b_ready"] is not False
        or not isinstance(review["reviewer_identity"], str)
        or not review["reviewer_identity"]
        or review["stage_d_source_digest"] != stage_digest
    ):
        raise LiveBoundaryError("Stage-D prelive review is not a passing source-bound record")
    for field in (
        "review_record_digest",
        "stage_d_source_digest",
        "review_digest",
        "attestation_digest",
        "verified_result_digest",
    ):
        value = review[field]
        if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
            raise LiveBoundaryError(f"Stage-D review {field} is invalid")
    body = {key: value for key, value in review.items() if key != "review_record_digest"}
    if review["review_record_digest"] != _canonical_digest(body):
        raise LiveBoundaryError("Stage-D prelive review digest is not self-consistent")
    projected = dict(review)
    projected["record_type"] = "stage_c_global_m0_review"
    projected.pop("review_record_digest")
    projected.pop("stage_d_source_digest")
    return projected


def _validate_canary_readiness(value: object) -> None:
    if not isinstance(value, Mapping):
        raise LiveBoundaryError("Canary review readiness must be an object")
    expected = {
        "status": "canary-packet-preparation-only",
        "can_prepare_single_use_canary_packet": True,
        "can_authorize_or_run_canary": False,
        "screen_formal": "hard-blocked",
    }
    if dict(value) != expected:
        raise LiveBoundaryError("Canary review readiness is not fail-closed")


def _validate_canary_source_review(
    review: Mapping[str, object], *, stage_digest: str
) -> dict[str, object]:
    allowed = _CANARY_SOURCE_REVIEW_REQUIRED | _CANARY_SOURCE_REVIEW_OPTIONAL
    if not _CANARY_SOURCE_REVIEW_REQUIRED.issubset(review) or not set(review) <= allowed:
        raise LiveBoundaryError("Canary source review fields are not closed")
    if review["record_type"] != "stage_d_source_bound_prelive_review_v1":
        raise LiveBoundaryError("Canary source review type is invalid")
    for field in ("reviewer_id", "reviewed_head", "runtime_head"):
        if not isinstance(review[field], str) or not review[field]:
            raise LiveBoundaryError(f"Canary source review {field} is invalid")
    for field in ("reviewed_head", "runtime_head"):
        if _SHA.fullmatch(str(review[field])) is None:
            raise LiveBoundaryError(f"Canary source review {field} is not a commit")
    if (
        review["source_digest"] != stage_digest
        or review["verdict"] != "PASS"
        or not isinstance(review["scope"], list)
        or not review["scope"]
        or review["model_calls"] != 0
        or review["credentials_read"] is not False
        or review["permit_generated"] is not False
        or review["authorization_generated"] is not False
        or review["attestation_generated"] is not False
        or review["non_authorizing"] is not True
    ):
        raise LiveBoundaryError("Canary source review is not a non-authorizing zero-model PASS")
    _validate_canary_readiness(review["phase1b_readiness"])
    evidence = review["evidence"]
    if not isinstance(evidence, Mapping):
        raise LiveBoundaryError("Canary source review evidence must be an object")
    if evidence.get("template_status") != "prepared-not-authorized":
        raise LiveBoundaryError("Canary source review template is not non-authorizing")
    if evidence.get("template_source_digest_matches") is not True:
        raise LiveBoundaryError("Canary source review template source binding is invalid")
    zero_model_tests = evidence.get("zero_model_tests")
    if (
        not isinstance(zero_model_tests, Mapping)
        or not isinstance(zero_model_tests.get("passed"), int)
        or zero_model_tests.get("passed", 0) < 1
        or zero_model_tests.get("failed") != 0
    ):
        raise LiveBoundaryError("Canary source review zero-model evidence is invalid")
    if not isinstance(review["limitations"], list):
        raise LiveBoundaryError("Canary source review limitations must be a list")
    body = dict(review)
    supplied_digest = body.pop("review_record_digest", None)
    digest = _canonical_digest(body)
    if supplied_digest is not None and supplied_digest != digest:
        raise LiveBoundaryError("Canary source review digest is not self-consistent")
    return {
        "record_type": review["record_type"],
        "review_digest": digest,
        "canary_only": True,
        "global_m0_independent_established": False,
        "attestation_allowed": False,
        "phase1b_ready": False,
    }


def _validate_canary_composite_review(
    review: Mapping[str, object], *, stage_digest: str
) -> dict[str, object]:
    if set(review) != _CANARY_COMPOSITE_REVIEW_FIELDS:
        raise LiveBoundaryError("Canary composite review fields are not closed")
    if (
        review["record_type"] != "stage_d_canary_composite_handoff_v1"
        or review["status"] != "draft-non-authorizing"
        or review["suite_generation"] != "ghb-calibration-v2-g10"
        or review["model_calls"] != 0
        or review["credentials_read"] is not False
        or review["permit_generated"] is not False
        or not isinstance(review["handoff_head"], str)
        or _SHA.fullmatch(review["handoff_head"]) is None
        or not isinstance(review["limitations"], list)
        or not review["limitations"]
    ):
        raise LiveBoundaryError("Canary composite review is not a non-authorizing handoff")
    legacy = review["legacy_g10_evidence"]
    if not isinstance(legacy, Mapping) or set(legacy) != _CANARY_COMPOSITE_LEGACY_FIELDS:
        raise LiveBoundaryError("Canary composite legacy evidence is invalid")
    if (
        legacy.get("scope") != "frozen-g10-task79-only"
        or legacy.get("rebuild_review_verdict") != "PASS"
        or legacy.get("phase1b_ready") is not False
    ):
        raise LiveBoundaryError("Canary composite legacy evidence is not a frozen predecessor only")
    if _SHA.fullmatch(str(legacy["implementation_commit"])) is None:
        raise LiveBoundaryError("Canary composite legacy implementation commit is invalid")
    for field in (
        "handoff_archive_digest",
        "global_m0_review_digest",
        "verified_result_digest",
        "local_unsigned_attestation_digest",
        "attestation_rebuild_review_file_digest",
    ):
        if not isinstance(legacy[field], str) or _DIGEST.fullmatch(legacy[field]) is None:
            raise LiveBoundaryError(f"Canary composite legacy evidence {field} is invalid")
    runtime = review["runtime_safety_review"]
    if not isinstance(runtime, Mapping) or set(runtime) != _CANARY_COMPOSITE_RUNTIME_FIELDS:
        raise LiveBoundaryError("Canary composite runtime review is invalid")
    runtime_record = review["runtime_safety_review_record"]
    if not isinstance(runtime_record, Mapping):
        raise LiveBoundaryError("Canary composite runtime review record is missing")
    runtime_result = _validate_canary_source_review(
        runtime_record, stage_digest=stage_digest
    )
    if (
        runtime.get("verdict") != "PASS"
        or runtime.get("scope") != "local-runtime-boundary-only"
        or runtime.get("source_digest") != stage_digest
        or not isinstance(runtime.get("reviewed_handoff_head"), str)
        or _SHA.fullmatch(str(runtime["reviewed_handoff_head"])) is None
        or not isinstance(runtime.get("runtime_head"), str)
        or _SHA.fullmatch(str(runtime["runtime_head"])) is None
        or runtime["review_record_digest"] != runtime_result["review_digest"]
        or runtime["reviewed_handoff_head"] != runtime_record["reviewed_head"]
        or runtime["runtime_head"] != runtime_record["runtime_head"]
    ):
        raise LiveBoundaryError("Canary composite runtime review is not source-bound")
    for field in ("source_digest", "review_record_digest"):
        if not isinstance(runtime[field], str) or _DIGEST.fullmatch(runtime[field]) is None:
            raise LiveBoundaryError(f"Canary composite runtime review {field} is invalid")
    claims = review["claims"]
    if not isinstance(claims, Mapping) or dict(claims) != _CANARY_COMPOSITE_CLAIMS:
        raise LiveBoundaryError("Canary composite claims are invalid")
    body = dict(review)
    digest = _canonical_digest(body)
    return {
        "record_type": review["record_type"],
        "review_digest": digest,
        "canary_only": True,
        "global_m0_independent_established": False,
        "attestation_allowed": False,
        "phase1b_ready": False,
        "runtime_review_digest": runtime_result["review_digest"],
    }


def validate_canary_prelive_review(
    review: Mapping[str, object], *, stage_digest: str
) -> dict[str, object]:
    """Validate the non-authorizing review allowed to prepare one Canary.

    This path intentionally does not inherit the old Stage-C M0/Attestation
    preflight.  A composite may mention predecessor evidence, but it cannot
    turn that evidence into a new M0 or Attestation claim.
    """

    if not isinstance(review, Mapping):
        raise LiveBoundaryError("Canary prelive review must be an object")
    record_type = review.get("record_type")
    if record_type == "stage_d_source_bound_prelive_review_v1":
        return _validate_canary_source_review(review, stage_digest=stage_digest)
    if record_type == "stage_d_canary_composite_handoff_v1":
        return _validate_canary_composite_review(review, stage_digest=stage_digest)
    raise LiveBoundaryError("Canary prelive review type is invalid")


def _preflight_manifest(manifest: Mapping[str, object]) -> dict[str, object]:
    """Project the extended Stage-D manifest into the frozen Stage-C schema."""

    if not _PREFLIGHT_MANIFEST_FIELDS.issubset(manifest):
        required_without_legacy_epoch = _PREFLIGHT_MANIFEST_FIELDS - {"provider_epoch"}
        if not required_without_legacy_epoch.issubset(manifest):
            raise LiveBoundaryError("Stage-D manifest cannot be projected to preflight")
    projected = {
        field: manifest[field]
        for field in _PREFLIGHT_MANIFEST_FIELDS
        if field != "provider_epoch"
    }
    observation = manifest["provider_observation"]
    epoch = observation["provider_epoch"]
    projected["provider_epoch"] = (
        epoch["value"]
        if epoch["availability"] == "available"
        else f"unavailable:{epoch['source']}"
    )
    return projected


@dataclass(frozen=True, slots=True, init=False)
class LiveRunPermit:
    """Immutable admission evidence required by a real Stage-D adapter."""

    boundary: Mapping[str, object]
    boundary_digest: str
    manifest_digest: str
    source_commit: str
    stage_d_source_digest: str
    preflight_digest: str

    def __init__(
        self,
        *,
        boundary: Mapping[str, object],
        boundary_digest: str,
        manifest_digest: str,
        source_commit: str,
        stage_d_source_digest: str,
        preflight_digest: str,
        _seal: object,
    ) -> None:
        if _seal is not _PERMIT_SEAL:
            raise LiveBoundaryError("LiveRunPermit can only be issued by authorization")
        object.__setattr__(self, "boundary", boundary)
        object.__setattr__(self, "boundary_digest", boundary_digest)
        object.__setattr__(self, "manifest_digest", manifest_digest)
        object.__setattr__(self, "source_commit", source_commit)
        object.__setattr__(self, "stage_d_source_digest", stage_d_source_digest)
        object.__setattr__(self, "preflight_digest", preflight_digest)
        self._validate()

    def _validate(self) -> None:
        if not isinstance(self.boundary, MappingProxyType):
            raise LiveBoundaryError("live permit boundary must be immutable")
        for name, value in (
            ("boundary_digest", self.boundary_digest),
            ("manifest_digest", self.manifest_digest),
            ("stage_d_source_digest", self.stage_d_source_digest),
            ("preflight_digest", self.preflight_digest),
        ):
            if not isinstance(value, str) or not value.startswith("sha256:"):
                raise LiveBoundaryError(f"live permit {name} is invalid")
        if not isinstance(self.source_commit, str) or len(self.source_commit) != 40:
            raise LiveBoundaryError("live permit source commit is invalid")
        if self.boundary.get("implementation_commit") != self.source_commit:
            raise LiveBoundaryError("live permit source commit binding is invalid")
        runtime_commit = self.boundary.get("runtime_commit")
        if not isinstance(runtime_commit, str) or re.fullmatch(r"[0-9a-f]{40}", runtime_commit) is None:
            raise LiveBoundaryError("live permit runtime commit binding is invalid")
        if self.boundary.get("stage_d_source_digest") != self.stage_d_source_digest:
            raise LiveBoundaryError("live permit Stage-D source binding is invalid")
        if _canonical_digest(dict(self.boundary)) != self.boundary_digest:
            raise LiveBoundaryError("live permit boundary digest is invalid")


def _canonical_digest(value: object) -> str:
    def jsonable(item: object) -> object:
        if isinstance(item, Mapping):
            return {key: jsonable(child) for key, child in item.items()}
        if isinstance(item, (list, tuple)):
            return [jsonable(child) for child in item]
        return item

    payload = json.dumps(
        jsonable(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _byte_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _freeze(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if value is None or type(value) in {str, int, float, bool}:
        return value
    raise LiveBoundaryError("live permit boundary contains a non-JSON scalar")


def validate_dormant_e4_boundary(
    *,
    authorization_packet: object,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Bind a dormant e4 packet to its pure validation bundle.

    This API deliberately returns no ``LiveRunPermit`` and performs no lock,
    replay-registry, ledger, Adapter, or process operation.  Even a valid
    Formal record remains mechanically non-executable this round.
    """

    try:
        packet = validate_dormant_e4_packet(
            authorization_packet,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
    except AuthorizationError as error:
        raise LiveBoundaryError(
            str(error), failure_code="authorization_invalid"
        ) from error
    return {
        "record_type": "stage_d_dormant_e4_boundary_v1",
        "schema_version": 1,
        "experiment_generation": packet["experiment_generation"],
        "authorization_phase": packet["authorization_phase"],
        "authorization_scope_digest": packet["authorization_scope_digest"],
        "packet_digest": packet["self_digest"],
        "manifest_digest": packet["manifest_digest"],
        "schedule_digest": packet["schedule_digest"],
        "decision_contracts_digest": packet["decision_contracts_digest"],
        "ledger_header_digest": packet["ledger_header_digest"],
        "execution_locked": True,
        "permit_issued": False,
    }


def validate_e4_boundary_candidate_v2(**values: object) -> dict[str, object]:
    """Validate the explicit e4 boundary candidate while execution stays locked."""

    return validate_dormant_e4_boundary(**values)


def authorize_e4_first_reservation(
    *,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
) -> E4PhasePermit:
    """Seal the fixed first-reservation permit after an independent anchor check."""

    assert_generation_execution_allowed(
        callback_free_generation(authorization_packet)  # type: ignore[arg-type]
    )
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    validate_dormant_e4_packet(
        authorization_packet,
        validation_context=validation_context,
        expected_authorization_scope_digest=authorization_packet.get(
            "authorization_scope_digest"
        ),
        verification_time_utc=now_utc,
    )
    try:
        fixed_root = configured_e4_fixed_root()
        verify_current_e4_external_execution_anchor(fixed_root=fixed_root)
        permit = issue_e4_first_reservation_permit(
            authorization_packet=authorization_packet,
            validation_context=validation_context,
        )
    except (AuthorizationError, AuthorityDeploymentError, GenerationTerminationError) as error:
        raise LiveBoundaryError(
            "e4 first-reservation anchor is unavailable",
            failure_code="authority_receipt_invalid",
        ) from error
    if type(permit) is not E4PhasePermit:
        raise LiveBoundaryError(
            "e4 first-reservation permit is not sealed",
            failure_code="authority_receipt_invalid",
        )
    return permit


def _authorize_e4_first_reservation_for_test(
    *,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    fixed_root: Path,
    authority: _TestCompletionAuthority,
    now_utc: datetime,
    allow_test_seam: object,
) -> E4PhasePermit:
    if (
        allow_test_seam is not True
        or type(authority) is not _TestCompletionAuthority
        or type(now_utc) is not datetime
        or now_utc.tzinfo is not timezone.utc
    ):
        raise LiveBoundaryError("e4 live-boundary test seam is invalid")
    validate_dormant_e4_packet(
        authorization_packet,
        validation_context=validation_context,
        expected_authorization_scope_digest=authorization_packet.get(
            "authorization_scope_digest"
        ),
        verification_time_utc=now_utc,
    )
    try:
        root = _configured_e4_fixed_root_for_test(
            fixed_root=fixed_root, allow_test_seam=True
        )
        _verify_current_e4_external_execution_anchor_for_test(
            fixed_root=root, authority=authority, allow_test_seam=True
        )
        permit = _issue_e4_first_reservation_permit_for_test(
            authorization_packet=authorization_packet,
            validation_context=validation_context,
            fixed_root=root,
            authority=authority,
            now_utc=now_utc,
            allow_test_seam=True,
        )
    except (AuthorizationError, AuthorityDeploymentError, GenerationTerminationError) as error:
        raise LiveBoundaryError(
            "e4 first-reservation anchor is unavailable",
            failure_code="authority_receipt_invalid",
        ) from error
    if type(permit) is not E4PhasePermit:
        raise LiveBoundaryError(
            "e4 first-reservation permit is not sealed",
            failure_code="authority_receipt_invalid",
        )
    return permit


def validate_historical_e3_live_boundary_v1(
    *,
    manifest: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    adapter_argv: Sequence[str],
) -> dict[str, object]:
    """Validate that the concrete adapter is exactly the authorized one.

    This function is intentionally side-effect free.  It does not invoke the
    frozen preflight CLI or launch a process; callers must run preflight first
    and only then pass its accepted, immutable inputs here.
    """

    if _is_formal_phase(authorization_packet):
        raise LiveBoundaryError(FORMAL_EXECUTION_DENIAL)
    if authorization_packet is None:
        raise LiveBoundaryError(
            "explicit live authorization packet is required",
            failure_code="authorization_invalid",
        )
    try:
        packet = validate_historical_e3_authorization_packet_v1(authorization_packet)
    except (AuthorizationError, TypeError, KeyError) as error:
        raise LiveBoundaryError(
            str(error), failure_code="authorization_invalid"
        ) from error
    try:
        manifest = validate_historical_e3_manifest_v1(manifest)
    except (ManifestError, TypeError, KeyError) as error:
        raise LiveBoundaryError(str(error), failure_code="manifest_invalid") from error

    if (
        packet["experiment_generation"] != E3_SOL_HIGH_GENERATION
        or manifest["experiment_generation"] != E3_SOL_HIGH_GENERATION
    ):
        raise LiveBoundaryError(
            "historical live boundary must target e3",
            failure_code="boundary_binding_invalid",
        )

    if type(adapter_argv) not in {tuple, list} or any(
        type(item) is not str or not item for item in adapter_argv
    ):
        raise LiveBoundaryError(
            "adapter_argv must be a non-empty string sequence",
            failure_code="approved_argv_invalid",
        )
    approved_argv = packet["approved_argv"]
    if tuple(adapter_argv) != tuple(approved_argv):
        raise LiveBoundaryError(
            "adapter argv does not match the authorization packet",
            failure_code="approved_argv_invalid",
        )

    for field in (
        "suite_generation",
        "experiment_generation",
        "model_digest",
        "model_digest_kind",
        "endpoint_digest",
        "configuration_digest",
        "provider_observation",
        "resource_contract_digest",
        "reasoning_effort",
        "outer_executable_digest",
        "codex_binary_digest",
        "codex_home_digest",
        "auth_mode",
        "auth_metadata_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "stage_d_source_digest",
        "stage_d_prelive_review_digest",
        "authority_deployment_contract_digest",
        "authority_deployment_evidence_digest",
    ):
        if packet[field] != manifest[field]:
            raise LiveBoundaryError(
                f"authorization and manifest drifted at {field}",
                failure_code="boundary_binding_invalid",
            )
    if packet["accepted_model"] != manifest["model"]:
        raise LiveBoundaryError(
            "authorization and manifest drifted at model",
            failure_code="boundary_binding_invalid",
        )

    return {
        "record_type": "stage-d-live-boundary-v1",
        "suite_generation": packet["suite_generation"],
        "authorization_id": packet["authorization_id"],
        "authorization_phase": packet["authorization_phase"],
        "authorization_scope_digest": packet["authorization_scope_digest"],
        "authorization_valid_from_utc": packet["authorization_valid_from_utc"],
        "authorization_expires_at_utc": packet["authorization_expires_at_utc"],
        "single_use_nonce": packet["single_use_nonce"],
        "replay_registry_path": packet["replay_registry_path"],
        "predecessor_receipt_digest": packet["predecessor_receipt_digest"],
        "predecessor_review_digest": packet["predecessor_review_digest"],
        "approved_executable": packet["approved_executable"],
        "approved_argv": list(approved_argv),
        "requested_model": packet["requested_model"],
        "accepted_model": packet["accepted_model"],
        "experiment_generation": packet["experiment_generation"],
        "model": packet["accepted_model"],
        "endpoint": packet["endpoint"],
        "provider_observation": packet["provider_observation"],
        "model_digest": packet["model_digest"],
        "model_digest_kind": packet["model_digest_kind"],
        "endpoint_digest": packet["endpoint_digest"],
        "configuration_digest": packet["configuration_digest"],
        "resource_contract_digest": packet["resource_contract_digest"],
        "token_accounting": packet["token_accounting"],
        "reasoning_effort": packet["reasoning_effort"],
        "outer_executable_digest": packet["outer_executable_digest"],
        "codex_binary_digest": packet["codex_binary_digest"],
        "codex_home_digest": packet["codex_home_digest"],
        "auth_mode": packet["auth_mode"],
        "auth_metadata_digest": packet["auth_metadata_digest"],
        "provider_home_digest": packet["provider_home_digest"],
        "auth_route_contract_digest": packet["auth_route_contract_digest"],
        "stage_d_source_digest": packet["stage_d_source_digest"],
        "stage_d_prelive_review_digest": packet["stage_d_prelive_review_digest"],
        "authority_deployment_contract_digest": packet["authority_deployment_contract_digest"],
        "authority_deployment_evidence_digest": packet["authority_deployment_evidence_digest"],
        "trial_cap": manifest["trial_cap"],
    }


def authorize_live_run(
    *,
    manifest: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    review: Mapping[str, object],
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: Sequence[str],
    runtime_commit: str | None = None,
    runtime_artifacts: Mapping[str, object] | None = None,
) -> LiveRunPermit:
    """Perform every admission check before a real adapter can be created.

    The frozen preflight is retained as a policy check, but it is not treated
    as user authorization.  The explicit packet, source closure, exact argv,
    and manifest binding are all required independently.
    """

    if _is_formal_phase(authorization_packet):
        raise LiveBoundaryError(FORMAL_EXECUTION_DENIAL)
    assert_generation_execution_allowed(callback_free_generation(authorization_packet))  # type: ignore[arg-type]
    try:
        try:
            manifest = validate_historical_e3_manifest_v1(manifest)
        except (ManifestError, TypeError, KeyError) as error:
            raise LiveBoundaryError(
                str(error), failure_code="manifest_invalid"
            ) from error
        boundary = validate_historical_e3_live_boundary_v1(
            manifest=manifest,
            authorization_packet=authorization_packet,
            adapter_argv=adapter_argv,
        )
        assert_benchmark_tree_unchanged(
            Path(source_root), frozen.implementation_commit
        )
        stage_digest = stage_d_source_digest(Path(source_root))
        if authorization_packet is None:
            raise LiveBoundaryError("explicit live authorization packet is required")
        if type(runtime_commit) is not str or not re.fullmatch(r"[0-9a-f]{40}", runtime_commit):
            raise LiveBoundaryError("explicit Stage-D runtime commit is required")
        packet = validate_historical_e3_authorization_packet_v1(
            authorization_packet
        )
        try:
            committed_runtime_digest = stage_d_source_digest_at_commit(
                Path(source_root), runtime_commit
            )
        except FrozenInputError as error:
            raise LiveBoundaryError(str(error)) from error
        if committed_runtime_digest != stage_digest:
            raise LiveBoundaryError("Stage-D runtime commit is not bound to current source closure")
        try:
            validate_runtime_artifacts(
                packet=packet,
                runtime_artifacts=runtime_artifacts,
                require_external_attestation=True,
                runtime_commit=runtime_commit,
            )
        except ManifestError as error:
            raise LiveBoundaryError(
                str(error), failure_code=_runtime_artifact_failure_code(error)
            ) from error
        if packet["stage_d_source_digest"] != stage_digest:
            raise LiveBoundaryError("authorization Stage-D source digest drifted")
        expected_entrypoint = (Path(source_root) / "tools" / "ghb_phase1b" / "codex_bridge.py").resolve()
        try:
            bridge_runtime = validate_live_bridge_argv(
                adapter_argv,
                approved_executable=str(packet["approved_executable"]),
                expected_entrypoint=expected_entrypoint,
            )
        except BridgeError as error:
            raise LiveBoundaryError(
                str(error), failure_code="bridge_route_invalid"
            ) from error
        if (
            bridge_runtime.codex_binary_digest != packet["codex_binary_digest"]
            or bridge_runtime.codex_home_digest != packet["codex_home_digest"]
        ):
            raise LiveBoundaryError("bridge argv digest binding drifted")
        if digest_codex_binary(Path(packet["approved_executable"])) != packet["outer_executable_digest"]:
            raise LiveBoundaryError("approved outer executable digest drifted")
        if (
            bridge_runtime.model != packet["accepted_model"]
            or bridge_runtime.reasoning_effort != packet["reasoning_effort"]
        ):
            raise LiveBoundaryError("bridge argv route binding drifted")
        argv_route_bindings = {
            "experiment_generation": bridge_runtime.experiment_generation,
            "auth_mode": bridge_runtime.auth_mode,
            "auth_metadata_digest": bridge_runtime.auth_metadata_digest,
            "provider_home_digest": bridge_runtime.provider_home_digest,
            "auth_route_contract_digest": bridge_runtime.auth_route_contract_digest,
        }
        if any(argv_route_bindings[field] != packet[field] for field in argv_route_bindings):
            raise LiveBoundaryError("bridge argv Auth Route binding drifted")
        if (
            digest_codex_binary(Path(bridge_runtime.codex_executable))
            != bridge_runtime.codex_binary_digest
        ):
            raise LiveBoundaryError("approved Codex executable digest drifted")
        validate_provider_home_shape(Path(bridge_runtime.codex_home))
        if (
            digest_codex_home(Path(bridge_runtime.codex_home))
            != bridge_runtime.codex_home_digest
        ):
            raise LiveBoundaryError("approved Codex home digest drifted")
        try:
            current_auth_metadata = read_auth_metadata(
                Path(bridge_runtime.codex_home),
                provider_home_digest=str(packet["provider_home_digest"]),
                codex_home_digest=str(packet["codex_home_digest"]),
            )
        except AuthMetadataError as error:
            raise LiveBoundaryError(
                str(error), failure_code="auth_metadata_invalid"
            ) from error
        if (
            current_auth_metadata["auth_mode"] != packet["auth_mode"]
            or current_auth_metadata["auth_metadata_digest"]
            != packet["auth_metadata_digest"]
        ):
            raise LiveBoundaryError(
                "bounded Home auth metadata drifted",
                failure_code="auth_metadata_invalid",
            )
        try:
            current_auth_route = validate_historical_e3_auth_route_contract_v1(
                build_historical_e3_auth_route_contract_v1(
                    provider_id=bridge_runtime.provider_id,
                    endpoint_contract_digest=bridge_runtime.endpoint_contract_digest,
                    auth_metadata=current_auth_metadata,
                    provider_home_digest=str(packet["provider_home_digest"]),
                )
            )
        except AuthRouteError as error:
            raise LiveBoundaryError(
                str(error), failure_code="auth_route_invalid"
            ) from error
        if (
            current_auth_route["self_digest"]
            != packet["auth_route_contract_digest"]
            or current_auth_route["self_digest"]
            != bridge_runtime.auth_route_contract_digest
        ):
            raise LiveBoundaryError(
                "bounded Home Auth Route drifted",
                failure_code="auth_route_invalid",
            )
        read_scope_probe: ReadScopeProbeResult = run_read_scope_probe(Path(source_root))
        if review.get("record_type") in {
            "stage_d_source_bound_prelive_review_v1",
            "stage_d_canary_composite_handoff_v1",
        }:
            if packet["authorization_phase"] != "canary":
                raise LiveBoundaryError("Canary-only prelive review cannot authorize another phase")
            canary_review = validate_canary_prelive_review(
                review, stage_digest=stage_digest
            )
            if canary_review["review_digest"] != packet["stage_d_prelive_review_digest"]:
                raise LiveBoundaryError("Canary prelive review digest does not match authorization")
            preflight = {
                "record_type": "stage-d-canary-packet-preflight-v1",
                "authorized": True,
                "decision": "authorized",
                "canary_only": True,
                "global_m0_independent_established": False,
                "attestation_allowed": False,
                "phase1b_ready": False,
                "review_digest": canary_review["review_digest"],
            }
        else:
            if review.get("review_record_digest") != packet["stage_d_prelive_review_digest"]:
                raise LiveBoundaryError("prelive review digest does not match authorization")
            preflight = run_read_only_preflight(
                _preflight_review(review, stage_digest=stage_digest),
                _preflight_manifest(manifest),
            )
    except LiveBoundaryError:
        raise
    except (
        FrozenInputError,
        PreflightError,
        ManifestError,
        SandboxError,
        OSError,
        TypeError,
        BridgeError,
    ) as error:
        if isinstance(error, FrozenInputError):
            code = "source_binding_invalid"
        elif isinstance(error, PreflightError):
            code = "preflight_invalid"
        elif isinstance(error, BridgeError):
            code = "bridge_route_invalid"
        elif isinstance(error, (SandboxError, OSError)):
            code = "runtime_identity_invalid"
        elif isinstance(error, ManifestError):
            code = "manifest_invalid"
        else:
            code = "live_admission_invalid"
        raise LiveBoundaryError(str(error), failure_code=code) from error
    if preflight.get("authorized") is not True or preflight.get("decision") != "authorized":
        raise LiveBoundaryError("frozen Phase 1B preflight did not authorize this run")

    manifest_digest = _canonical_digest(dict(manifest))
    preflight_digest = _canonical_digest(dict(preflight))
    boundary = dict(boundary)
    boundary.update(
        {
            "implementation_commit": frozen.implementation_commit,
            "runtime_commit": runtime_commit,
            "source_root": str(Path(source_root).resolve()),
            "stage_d_source_digest": stage_digest,
            "manifest_digest": manifest_digest,
            "preflight_digest": preflight_digest,
            "read_scope_probe_digest": read_scope_probe.digest,
        }
    )
    boundary_digest = _canonical_digest(boundary)
    return LiveRunPermit(
        boundary=_freeze(boundary),
        boundary_digest=boundary_digest,
        manifest_digest=manifest_digest,
        source_commit=frozen.implementation_commit,
        stage_d_source_digest=stage_digest,
        preflight_digest=preflight_digest,
        _seal=_PERMIT_SEAL,
    )


def assert_live_permit_active(permit: LiveRunPermit) -> None:
    """Re-check the sealed authorization window without consuming it."""

    if type(permit) is not LiveRunPermit:
        raise LiveBoundaryError("a sealed LiveRunPermit is required")
    permit._validate()
    start_text = permit.boundary.get("authorization_valid_from_utc")
    end_text = permit.boundary.get("authorization_expires_at_utc")
    try:
        start = datetime.fromisoformat(str(start_text).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(end_text).replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise LiveBoundaryError("live permit authorization window is invalid") from error
    now = datetime.now(timezone.utc)
    if start.tzinfo != timezone.utc or end.tzinfo != timezone.utc or now < start or now >= end:
        raise LiveBoundaryError("live permit authorization window is not active")


def consume_live_permit(permit: LiveRunPermit, *, phase: str) -> None:
    """Consume one phase-scoped permit exactly once across process restarts."""

    if type(phase) is str and phase == "formal":
        raise LiveBoundaryError(FORMAL_EXECUTION_DENIAL)
    if type(permit) is not LiveRunPermit:
        raise LiveBoundaryError("a sealed LiveRunPermit is required")
    assert_live_permit_active(permit)
    if permit.boundary.get("authorization_phase") != phase:
        raise LiveBoundaryError("live permit phase does not match the requested operation")
    generation = permit.boundary.get("experiment_generation")
    if not isinstance(generation, str) or not generation:
        raise LiveBoundaryError("live permit experiment generation is missing")
    try:
        assert_generation_open(generation)
    except GenerationTerminationError as error:
        raise LiveBoundaryError(str(error)) from error
    if phase == "canary":
        try:
            acquire_generation_lease(
                generation,
                authorization_id=str(permit.boundary.get("authorization_id", "")),
                source_digest=str(permit.boundary.get("stage_d_source_digest", "")),
                authorization_scope_digest=(
                    str(permit.boundary["authorization_scope_digest"])
                    if permit.boundary.get("authorization_scope_digest") is not None
                    else None
                ),
                boundary_digest=permit.boundary_digest,
                single_use_nonce_digest=_byte_digest(str(permit.boundary.get("single_use_nonce", "")).encode("utf-8")),
                root=generation_state_root_from_boundary(permit.boundary),
            )
        except GenerationTerminationError as error:
            raise LiveBoundaryError(str(error)) from error
    nonce = permit.boundary.get("single_use_nonce")
    if not isinstance(nonce, str) or not nonce:
        raise LiveBoundaryError("live permit single-use nonce is missing")
    registry_value = permit.boundary.get("replay_registry_path")
    if not isinstance(registry_value, str) or not Path(registry_value).is_absolute():
        raise LiveBoundaryError("live permit replay registry path is missing")
    registry = Path(registry_value)
    if registry.is_symlink():
        raise LiveBoundaryError("live permit replay registry cannot be a symlink")
    parent = registry.parent
    try:
        parent_stat = parent.stat()
    except OSError as error:
        raise LiveBoundaryError("live permit replay registry parent is unavailable") from error
    if not stat.S_ISDIR(parent_stat.st_mode) or stat.S_IMODE(parent_stat.st_mode) & 0o077:
        raise LiveBoundaryError("live permit replay registry parent must be a private directory")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(registry, flags, 0o600)
    except FileExistsError as error:
        raise LiveBoundaryError("live permit has already been consumed") from error
    except OSError as error:
        raise LiveBoundaryError("live permit replay registry cannot be created") from error
    try:
        payload = hashlib.sha256(nonce.encode("utf-8")).hexdigest().encode("ascii") + b"\n"
        os.write(fd, payload)
        os.fsync(fd)
    except OSError as error:
        raise LiveBoundaryError("live permit replay registry could not be persisted") from error
    finally:
        os.close(fd)
    with _CONSUMED_NONCES_LOCK:
        if nonce in _CONSUMED_NONCES:
            raise LiveBoundaryError("live permit has already been consumed")
        _CONSUMED_NONCES.add(nonce)


def validate_e4_first_reservation_permit(value: object) -> object:
    """Run the authorization layer before the coordinator reaches the ledger."""

    from . import authorization

    return authorization.validate_e4_first_reservation_permit(value)


# Current public selector remains historical until Task9.
validate_live_boundary = validate_historical_e3_live_boundary_v1


__all__ = [
    "LiveBoundaryError",
    "LiveRunPermit",
    "assert_live_permit_active",
    "authorize_live_run",
    "consume_live_permit",
    "validate_canary_prelive_review",
    "validate_dormant_e4_boundary",
    "validate_e4_boundary_candidate_v2",
    "validate_e4_first_reservation_permit",
    "validate_historical_e3_live_boundary_v1",
    "validate_live_boundary",
]
