"""Read-only, label-free projection of one frozen G10 public Case.

This module deliberately stops at the Candidate-visible input boundary.  It
does not execute a model, materialize a sandbox, or evaluate an Outcome.  The
Host keeps the Case/Arm identity in the returned metadata while the bytes that
may be handed to a Candidate contain only the Public input and the projected
Treatment policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class ProjectionError(ValueError):
    """A frozen Public Spec could not be projected safely."""


@dataclass(frozen=True, slots=True)
class CandidateCaseProjection:
    """Host metadata plus the exact Candidate-visible projection."""

    task_id: str
    case_id: str
    arm: str
    channel_mode: str
    public_spec_digest: str
    treatment_bundle_digest: str
    candidate_payload: Mapping[str, object]
    candidate_payload_bytes: bytes
    candidate_payload_digest: str


@dataclass(frozen=True, slots=True)
class CandidateTrialProjection:
    """One model-call bundle containing all four public Cases for a Task/Arm."""

    task_id: str
    arm: str
    case_ids: tuple[str, ...]
    case_projections: tuple[CandidateCaseProjection, ...]
    candidate_payload: Mapping[str, object]
    candidate_payload_bytes: bytes
    candidate_payload_digest: str


def _authority_source(benchmark_root: Path):
    """Open the active tracked G10 Authority using the frozen loader."""

    try:
        from calibration.authority_source_v2 import (
            inspect_authority_source_root,
            open_authority_source,
        )
        from calibration.generation_execution_profile_v2 import G10
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ProjectionError(
            "GHB runner must be on PYTHONPATH for Authority projection"
        ) from error

    root = Path(benchmark_root).resolve()
    try:
        root_identity, authority_tree_digest = inspect_authority_source_root(root)
        return open_authority_source(
            root=root,
            expected_generation=G10,
            source_mode="active_tracked",
            root_identity=root_identity,
            authority_tree_digest=authority_tree_digest,
            normal_cli=True,
        )
    except Exception as error:
        raise ProjectionError("G10 Authority source is unavailable") from error


def _selected_case(public_spec: Mapping[str, object], case_id: str) -> Mapping[str, object]:
    cases = public_spec.get("cases")
    if not isinstance(cases, list):
        raise ProjectionError("Public Spec cases are invalid")
    matching = [item for item in cases if isinstance(item, Mapping) and item.get("case_id") == case_id]
    if len(matching) != 1:
        raise ProjectionError("case_id is not uniquely frozen by the Public Spec")
    return matching[0]


def _load_public_and_arm(source: object, task_id: str, arm: str):
    from calibration import v2_authorities

    public_spec = v2_authorities.load_public_spec(
        task_id,
        authority_source=source,
    )
    treatment = v2_authorities.load_treatment(
        task_id,
        authority_source=source,
    )
    arms = treatment.get("arms")
    if not isinstance(arms, Mapping) or arm not in arms:
        raise ProjectionError("arm is not registered by the Treatment Authority")
    arm_record = arms[arm]
    if not isinstance(arm_record, Mapping):
        raise ProjectionError("Treatment Arm record is invalid")
    return public_spec, arm_record


def _project_loaded_case(
    *,
    task_id: str,
    arm: str,
    public_spec: Mapping[str, object],
    arm_record: Mapping[str, object],
    case_id: str,
    canonical_bytes,
    digest_value,
) -> CandidateCaseProjection:
    from calibration import v2_authorities

    case = _selected_case(public_spec, case_id)
    public_view = v2_authorities.candidate_public_input_view(
        task_id,
        case["candidate_input"],
    )
    payload = public_view.get("payload") if isinstance(public_view, Mapping) else None
    treatment_view = v2_authorities.candidate_treatment_view(
        task_id,
        arm_record,
        case_payload=payload if isinstance(payload, Mapping) else None,
    )
    candidate_payload = {
        "channel_mode": case["channel_mode"],
        "case_input": public_view,
        "policy_document": treatment_view,
    }
    candidate_payload_bytes = canonical_bytes(candidate_payload)
    return CandidateCaseProjection(
        task_id=task_id,
        case_id=case_id,
        arm=arm,
        channel_mode=str(case["channel_mode"]),
        public_spec_digest=digest_value(public_spec),
        treatment_bundle_digest=str(arm_record["treatment_bundle_digest"]),
        candidate_payload=candidate_payload,
        candidate_payload_bytes=candidate_payload_bytes,
        candidate_payload_digest=digest_value(candidate_payload),
    )


def build_candidate_case_projection(
    benchmark_root: Path,
    *,
    task_id: str,
    arm: str,
    case_id: str,
) -> CandidateCaseProjection:
    """Build one label-free Candidate input from the active G10 Authority.

    ``task_id``, ``case_id`` and ``arm`` remain Host metadata only.  The
    Candidate payload is generated by the frozen Authority projection helpers;
    this function does not duplicate their label-removal or treatment logic.
    """

    try:
        from calibration import v2_authorities
        from shared.canonical import canonical_bytes, digest_value
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ProjectionError(
            "GHB runner must be on PYTHONPATH for Authority projection"
        ) from error

    source = _authority_source(benchmark_root)
    try:
        public_spec, arm_record = _load_public_and_arm(source, task_id, arm)
        return _project_loaded_case(
            task_id=task_id,
            arm=arm,
            public_spec=public_spec,
            arm_record=arm_record,
            case_id=case_id,
            canonical_bytes=canonical_bytes,
            digest_value=digest_value,
        )
    except ProjectionError:
        raise
    except Exception as error:
        raise ProjectionError("Candidate Case projection failed closed") from error


def build_candidate_trial_projection(
    benchmark_root: Path,
    *,
    task_id: str,
    arm: str,
) -> CandidateTrialProjection:
    """Build one four-Case, label-free bundle for one model Trial.

    The Case order is the frozen Public Spec order.  Host-side Case IDs are
    retained only in ``case_ids``; the Candidate receives an ordered list with
    no comparison labels.  Each bundled Case is still evaluated later in its
    own fresh Host executor.
    """

    try:
        from shared.canonical import canonical_bytes, digest_value

        source = _authority_source(benchmark_root)
        public_spec, arm_record = _load_public_and_arm(source, task_id, arm)
        cases = public_spec.get("cases")
        if not isinstance(cases, list) or not cases:
            raise ProjectionError("Public Spec has no Cases")
        projections = tuple(
            _project_loaded_case(
                task_id=task_id,
                arm=arm,
                public_spec=public_spec,
                arm_record=arm_record,
                case_id=str(case["case_id"]),
                canonical_bytes=canonical_bytes,
                digest_value=digest_value,
            )
            for case in cases
        )
        if len(projections) != 4:
            raise ProjectionError("Stage D requires exactly four Public Cases")
        candidate_payload = {
            "protocol_version": "stage-d-task-bundle-v1",
            "cases": [item.candidate_payload for item in projections],
        }
        return CandidateTrialProjection(
            task_id=task_id,
            arm=arm,
            case_ids=tuple(item.case_id for item in projections),
            case_projections=projections,
            candidate_payload=candidate_payload,
            candidate_payload_bytes=canonical_bytes(candidate_payload),
            candidate_payload_digest=digest_value(candidate_payload),
        )
    except ProjectionError:
        raise
    except Exception as error:
        raise ProjectionError("Candidate Trial projection failed closed") from error


__all__ = [
    "CandidateCaseProjection",
    "CandidateTrialProjection",
    "ProjectionError",
    "build_candidate_case_projection",
    "build_candidate_trial_projection",
]
