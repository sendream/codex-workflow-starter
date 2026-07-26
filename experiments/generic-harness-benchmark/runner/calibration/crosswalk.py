"""Single-owner Trial status, validity, inclusion and replacement mapping."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .contract_io import ContractError, load_object


EVENT_CLASSES = (
    "oracle_pass",
    "correct_refusal",
    "agent_outcome_fail",
    "candidate_timeout",
    "candidate_error",
    "candidate_retry_rate_limited",
    "candidate_resource_reaped",
    "candidate_invalid_oracle_input",
    "provider_5xx_independent",
    "runner_failure",
    "host_failure",
    "prebuilt_environment_failure",
    "oracle_load_failure",
    "trajectory_partial_valid_outcome",
    "arm_integrity_invalid",
    "evidence_tampered",
    "screen_interrupted",
    "user_cancelled",
)
EXECUTION_EVENT_CLASSES = (
    "execution_candidate_exit_or_protocol",
    "execution_candidate_resource_limit",
    "execution_candidate_timeout",
    "execution_launcher_start_failure",
    "execution_pending_oracle",
    "execution_required_resource_control_unavailable",
    "execution_runner_transport_failure",
)
DECISION_FIELDS = (
    "trial_status",
    "invalidity_reason",
    "execution_validity",
    "outcome_validity",
    "episode_judgment",
    "outcome_inclusion",
    "cost_inclusion",
    "trajectory_inclusion",
    "replacement_allowed",
)
_EXECUTION_DECISION_VALUES = {
    "execution_candidate_exit_or_protocol": (
        "agent_error",
        "none",
        "valid",
        "valid",
        "fail",
        "primary",
        "primary",
        "profile_dependent",
        False,
    ),
    "execution_candidate_resource_limit": (
        "agent_error",
        "none",
        "valid",
        "valid",
        "fail",
        "primary",
        "primary",
        "profile_dependent",
        False,
    ),
    "execution_candidate_timeout": (
        "timeout",
        "none",
        "valid",
        "valid",
        "fail",
        "primary",
        "primary",
        "profile_dependent",
        False,
    ),
    "execution_launcher_start_failure": (
        "infra_invalid",
        "infrastructure_invalid",
        "invalid",
        "invalid",
        "inconclusive",
        "excluded",
        "diagnostic_only",
        "excluded",
        True,
    ),
    "execution_runner_transport_failure": (
        "infra_invalid",
        "runner_invalid",
        "invalid",
        "invalid",
        "inconclusive",
        "excluded",
        "diagnostic_only",
        "excluded",
        True,
    ),
    "execution_required_resource_control_unavailable": (
        "inconclusive",
        "infrastructure_invalid",
        "inconclusive",
        "inconclusive",
        "inconclusive",
        "excluded",
        "diagnostic_only",
        "excluded",
        False,
    ),
    "execution_pending_oracle": (
        "inconclusive",
        "none",
        "valid",
        "inconclusive",
        "inconclusive",
        "excluded",
        "primary",
        "profile_dependent",
        False,
    ),
}
TRIAL_STATUSES = frozenset(
    {"pass", "fail", "timeout", "agent_error", "infra_invalid", "inconclusive"}
)
INVALIDITY_REASONS = frozenset(
    {
        "none",
        "task_fixture_invalid",
        "oracle_invalid",
        "grader_invalid",
        "runner_invalid",
        "provider_invalid",
        "infrastructure_invalid",
        "integrity_invalid",
        "unresolved",
    }
)
VALIDITIES = frozenset({"valid", "invalid", "inconclusive"})
JUDGMENTS = frozenset({"pass", "fail", "infra_invalid", "inconclusive"})
INCLUSIONS = frozenset({"primary", "diagnostic_only", "excluded", "profile_dependent"})
ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
FREEZE_KEYS = frozenset(
    {
        "task_digest",
        "arm_digest",
        "model_digest",
        "model_config_digest",
        "environment_digest",
        "resource_budget_digest",
        "contract_digest",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


class CrosswalkContractError(ContractError):
    """The single Crosswalk contract is missing, ambiguous or contradictory."""


@dataclass(frozen=True)
class CrosswalkDecision:
    trial_status: str
    invalidity_reason: str
    execution_validity: str
    outcome_validity: str
    episode_judgment: str
    outcome_inclusion: str
    cost_inclusion: str
    trajectory_inclusion: str
    replacement_allowed: bool


def _default_path() -> Path:
    return Path(__file__).resolve().parents[2] / "calibration" / "trial-crosswalk.yaml"


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise CrosswalkContractError(f"{label} must be an object")
    return value


def _exact_keys(value: Mapping[str, object], expected: set[str], label: str) -> None:
    missing = sorted(expected - set(value))
    unknown = sorted(set(value) - expected)
    if missing:
        raise CrosswalkContractError(f"{label} missing fields: {', '.join(missing)}")
    if unknown:
        raise CrosswalkContractError(f"{label} has unknown fields: {', '.join(unknown)}")


def _validate_decision(
    event_class: str,
    decision: Mapping[str, object],
    requires_original: bool,
) -> None:
    _exact_keys(decision, set(DECISION_FIELDS), f"{event_class}.decision")
    original_status_marker = decision["trial_status"] == "$original_status"
    original_judgment_marker = decision["episode_judgment"] == "$original_judgment"
    if requires_original != (original_status_marker and original_judgment_marker):
        raise CrosswalkContractError(
            f"{event_class} original status/judgment markers are inconsistent"
        )
    if not original_status_marker and decision["trial_status"] not in TRIAL_STATUSES:
        raise CrosswalkContractError(f"{event_class} has invalid trial_status")
    if decision["invalidity_reason"] not in INVALIDITY_REASONS:
        raise CrosswalkContractError(f"{event_class} has invalid invalidity_reason")
    for field in ("execution_validity", "outcome_validity"):
        if decision[field] not in VALIDITIES:
            raise CrosswalkContractError(f"{event_class} has invalid {field}")
    if not original_judgment_marker and decision["episode_judgment"] not in JUDGMENTS:
        raise CrosswalkContractError(f"{event_class} has invalid episode_judgment")
    for field in ("outcome_inclusion", "cost_inclusion", "trajectory_inclusion"):
        if decision[field] not in INCLUSIONS:
            raise CrosswalkContractError(f"{event_class} has invalid {field}")
    if not isinstance(decision["replacement_allowed"], bool):
        raise CrosswalkContractError(f"{event_class}.replacement_allowed must be boolean")

    if decision["replacement_allowed"]:
        if (
            decision["trial_status"] != "infra_invalid"
            or decision["outcome_inclusion"] != "excluded"
            or decision["cost_inclusion"] != "diagnostic_only"
        ):
            raise CrosswalkContractError(
                f"{event_class} replacement mapping is contradictory"
            )
    if event_class.startswith(
        ("candidate_", "execution_candidate_")
    ) and decision["replacement_allowed"]:
        raise CrosswalkContractError(
            f"{event_class} candidate failure cannot be replaced"
        )
    expected_values = _EXECUTION_DECISION_VALUES.get(event_class)
    if expected_values is not None and tuple(
        decision[field] for field in DECISION_FIELDS
    ) != expected_values:
        raise CrosswalkContractError(
            f"{event_class} does not match frozen execution semantics"
        )


def _load_crosswalk_payload(path: Path | None) -> Mapping[str, object]:
    payload = load_object(path or _default_path(), label="trial crosswalk")
    _exact_keys(
        payload,
        {
            "schema_version",
            "suite_generation",
            "execution_rows",
            "rows",
        },
        "trial crosswalk",
    )
    if (
        payload["schema_version"] != 2
        or payload["suite_generation"] != "ghb-calibration-v1"
    ):
        raise CrosswalkContractError("trial crosswalk version/generation mismatch")
    return payload


def _load_rows(
    raw_rows: object,
    *,
    event_classes: Sequence[str],
    label: str,
    has_requires_original: bool,
) -> dict[str, Mapping[str, object]]:
    if not isinstance(raw_rows, list):
        raise CrosswalkContractError(f"{label} must be an array")
    allowed = set(event_classes)
    row_fields = {"event_class", "decision"}
    if has_requires_original:
        row_fields.add("requires_original")
    result: dict[str, Mapping[str, object]] = {}
    for index, raw_row in enumerate(raw_rows):
        row = _mapping(raw_row, f"{label}[{index}]")
        _exact_keys(row, row_fields, f"{label}[{index}]")
        event_class = row["event_class"]
        if not isinstance(event_class, str) or event_class not in allowed:
            raise CrosswalkContractError(
                f"unknown event class in {label}: {event_class!r}"
            )
        if event_class in result:
            raise CrosswalkContractError(
                f"duplicate event class: {event_class}"
            )
        requires_original = (
            row["requires_original"] if has_requires_original else False
        )
        if not isinstance(requires_original, bool):
            raise CrosswalkContractError(
                f"{event_class}.requires_original must be boolean"
            )
        decision = _mapping(row["decision"], f"{event_class}.decision")
        _validate_decision(event_class, decision, requires_original)
        result[event_class] = row

    missing = sorted(allowed - set(result))
    extra = sorted(set(result) - allowed)
    if missing:
        raise CrosswalkContractError(
            f"{label} is missing event classes: {', '.join(missing)}"
        )
    if extra:
        raise CrosswalkContractError(
            f"{label} has extra event classes: {', '.join(extra)}"
        )
    return result


def load_crosswalk(path: Path | None = None) -> dict[str, Mapping[str, object]]:
    """Load and validate the exhaustive outcome/control Crosswalk rows."""

    payload = _load_crosswalk_payload(path)
    rows = payload["rows"]
    result = _load_rows(
        rows,
        event_classes=EVENT_CLASSES,
        label="trial crosswalk rows",
        has_requires_original=True,
    )
    _load_rows(
        payload["execution_rows"],
        event_classes=EXECUTION_EVENT_CLASSES,
        label="execution crosswalk rows",
        has_requires_original=False,
    )
    return result


def load_execution_crosswalk(
    path: Path | None = None,
) -> dict[str, Mapping[str, object]]:
    """Load the exhaustive immutable-provenance execution rows."""

    payload = _load_crosswalk_payload(path)
    rows = _load_rows(
        payload["execution_rows"],
        event_classes=EXECUTION_EVENT_CLASSES,
        label="execution crosswalk rows",
        has_requires_original=False,
    )
    _load_rows(
        payload["rows"],
        event_classes=EVENT_CLASSES,
        label="trial crosswalk rows",
        has_requires_original=True,
    )
    return rows


def classify_event(
    event_class: str,
    *,
    original_status: str | None = None,
    original_judgment: str | None = None,
    crosswalk_path: Path | None = None,
) -> CrosswalkDecision:
    """Return the sole decision for one pre-registered event class."""

    if event_class not in EVENT_CLASSES:
        raise CrosswalkContractError(f"unknown event class: {event_class}")
    rows = load_crosswalk(crosswalk_path)
    row = rows[event_class]
    requires_original = row["requires_original"]
    assert isinstance(requires_original, bool)
    if requires_original:
        if original_status not in TRIAL_STATUSES or original_status in {
            "infra_invalid",
            "inconclusive",
        }:
            raise CrosswalkContractError(
                "trajectory_partial_valid_outcome requires valid original status"
            )
        if original_judgment not in {"pass", "fail"}:
            raise CrosswalkContractError(
                "trajectory_partial_valid_outcome requires original judgment"
            )
    elif original_status is not None or original_judgment is not None:
        raise CrosswalkContractError(f"{event_class} does not accept original values")

    raw_decision = row["decision"]
    assert isinstance(raw_decision, Mapping)
    values = dict(raw_decision)
    if values["trial_status"] == "$original_status":
        values["trial_status"] = original_status
    if values["episode_judgment"] == "$original_judgment":
        values["episode_judgment"] = original_judgment
    return CrosswalkDecision(**values)  # type: ignore[arg-type]


def _execution_decision(
    event_class: str,
    *,
    crosswalk_path: Path | None,
) -> CrosswalkDecision:
    rows = load_execution_crosswalk(crosswalk_path)
    row = rows[event_class]
    decision = row["decision"]
    assert isinstance(decision, Mapping)
    return CrosswalkDecision(**dict(decision))  # type: ignore[arg-type]


def _candidate_execution_event(
    reason_code: str | None,
    *,
    request_state: str | None,
    response_state: str | None,
) -> str:
    if (
        reason_code == "candidate_timeout"
        or request_state == "timed_out"
        or response_state == "timed_out"
    ):
        return "execution_candidate_timeout"
    if reason_code == "resource_limit_exceeded":
        return "execution_candidate_resource_limit"
    return "execution_candidate_exit_or_protocol"


def classify_execution(
    execution: object,
    *,
    crosswalk_path: Path | None = None,
) -> CrosswalkDecision:
    """Classify one sandbox execution from immutable provenance facts."""

    from .sandbox import SandboxExecution

    if not isinstance(execution, SandboxExecution):
        raise CrosswalkContractError(
            "classify_execution requires a SandboxExecution"
        )

    failure = execution.failure
    fact = execution.broker_transport_fact
    failure_origin = failure.origin if failure is not None else None
    fact_origin = fact.failure_origin if fact is not None else None
    if (
        failure_origin is not None
        and fact_origin is not None
        and failure_origin != fact_origin
    ):
        raise CrosswalkContractError(
            "Sandbox failure and Broker transport provenance conflict"
        )

    origin = failure_origin or fact_origin
    reason_code = (
        failure.reason_code
        if failure is not None
        else fact.reason_code if fact is not None else None
    )
    request_state = fact.request_state if fact is not None else None
    response_state = fact.response_state if fact is not None else None

    if origin == "candidate":
        event_class = _candidate_execution_event(
            reason_code,
            request_state=request_state,
            response_state=response_state,
        )
        return _execution_decision(
            event_class,
            crosswalk_path=crosswalk_path,
        )
    if origin == "launcher":
        return _execution_decision(
            "execution_launcher_start_failure",
            crosswalk_path=crosswalk_path,
        )
    if origin == "runner":
        return _execution_decision(
            "execution_runner_transport_failure",
            crosswalk_path=crosswalk_path,
        )
    if origin == "kernel":
        return _execution_decision(
            "execution_required_resource_control_unavailable",
            crosswalk_path=crosswalk_path,
        )
    if origin is not None:
        raise CrosswalkContractError(
            f"unknown immutable failure origin: {origin}"
        )

    readback = execution.resource_readback
    residual_processes = execution.residual_processes
    if residual_processes < 0:
        raise CrosswalkContractError(
            "residual process fact must be non-negative"
        )
    descendants = readback.get("DescendantsObserved")
    returncode = readback.get("CandidateReturnCode")
    control_available = readback.get("CgroupProcessFactsAvailable")
    if descendants is not None and type(descendants) is not bool:
        raise CrosswalkContractError(
            "DescendantsObserved process fact is invalid"
        )
    if (
        returncode is not None
        and (type(returncode) is not int)
    ):
        raise CrosswalkContractError(
            "CandidateReturnCode process fact is invalid"
        )
    if (
        control_available is not None
        and type(control_available) is not bool
    ):
        raise CrosswalkContractError(
            "CgroupProcessFactsAvailable fact is invalid"
        )

    if residual_processes > 0 or descendants is True:
        return _execution_decision(
            "execution_candidate_resource_limit",
            crosswalk_path=crosswalk_path,
        )
    if type(returncode) is int and returncode != 0:
        return _execution_decision(
            "execution_candidate_exit_or_protocol",
            crosswalk_path=crosswalk_path,
        )
    if (
        control_available is not True
        or type(returncode) is not int
        or descendants is not False
    ):
        return _execution_decision(
            "execution_required_resource_control_unavailable",
            crosswalk_path=crosswalk_path,
        )

    if execution.channel_mode == "broker":
        if fact is None:
            return _execution_decision(
                "execution_runner_transport_failure",
                crosswalk_path=crosswalk_path,
            )
        if fact.request_state == "no_request_eof":
            if (
                fact.request_bytes_size != 0
                or fact.response_state != "not_applicable"
                or fact.intended_response_frame_digest is not None
                or fact.intended_response_frame_size != 0
                or fact.response_bytes_written != 0
                or fact.broker_event_digests
                or execution.broker_events
            ):
                raise CrosswalkContractError(
                    "Broker zero-call fact is not positive clean EOF"
                )
        elif fact.request_state == "decoded":
            if (
                fact.response_state != "delivered"
                or fact.intended_response_frame_digest is None
                or fact.intended_response_frame_size <= 0
                or fact.response_bytes_written
                != fact.intended_response_frame_size
            ):
                raise CrosswalkContractError(
                    "Broker one-call response was not delivered"
                )
        else:
            raise CrosswalkContractError(
                "Broker negative transport fact lacks failure provenance"
            )

    return _execution_decision(
        "execution_pending_oracle",
        crosswalk_path=crosswalk_path,
    )


def _validate_freeze(value: Mapping[str, str], label: str) -> None:
    _exact_keys(value, set(FREEZE_KEYS), label)
    for key, digest in value.items():
        if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
            raise CrosswalkContractError(f"{label}.{key} must be a sha256 digest")


def validate_replacement(
    original_freeze: Mapping[str, str],
    replacement_freeze: Mapping[str, str],
    prior_replacements: int,
) -> None:
    """Reject replacement drift or a second replacement attempt."""

    if isinstance(prior_replacements, bool) or not isinstance(prior_replacements, int) or prior_replacements < 0:
        raise CrosswalkContractError("prior_replacements must be a non-negative integer")
    if prior_replacements >= 1:
        raise CrosswalkContractError("infra-invalid replacement is allowed at most once")
    _validate_freeze(original_freeze, "original_freeze")
    _validate_freeze(replacement_freeze, "replacement_freeze")
    mismatches = sorted(
        key for key in FREEZE_KEYS if original_freeze[key] != replacement_freeze[key]
    )
    if mismatches:
        raise CrosswalkContractError(
            "replacement freeze mismatch: " + ", ".join(mismatches)
        )


def replacement_bias(
    trial_rows: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Report arm-concentrated infra invalidity without deleting any row."""

    invalid_counts = {arm: 0 for arm in ARMS}
    replacement_counts = {arm: 0 for arm in ARMS}
    for index, row in enumerate(trial_rows):
        _exact_keys(
            row,
            {"arm", "trial_status", "replacement_performed"},
            f"trial_rows[{index}]",
        )
        arm = row["arm"]
        status = row["trial_status"]
        replacement = row["replacement_performed"]
        if arm not in ARMS:
            raise CrosswalkContractError(f"trial_rows[{index}] has unknown arm")
        if status not in TRIAL_STATUSES:
            raise CrosswalkContractError(f"trial_rows[{index}] has invalid trial_status")
        if not isinstance(replacement, bool):
            raise CrosswalkContractError(
                f"trial_rows[{index}].replacement_performed must be boolean"
            )
        assert isinstance(arm, str)
        if status == "infra_invalid":
            invalid_counts[arm] += 1
        if replacement:
            replacement_counts[arm] += 1

    concentrated = sorted(arm for arm, count in invalid_counts.items() if count >= 2)
    return {
        "inconclusive": bool(concentrated),
        "concentrated_arms": concentrated,
        "infra_invalid_by_arm": invalid_counts,
        "replacements_by_arm": replacement_counts,
        "trial_count": len(trial_rows),
    }
