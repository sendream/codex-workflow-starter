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
    if event_class.startswith("candidate_") and decision["replacement_allowed"]:
        raise CrosswalkContractError(f"{event_class} candidate failure cannot be replaced")


def load_crosswalk(path: Path | None = None) -> dict[str, Mapping[str, object]]:
    """Load and validate the one exhaustive Crosswalk table."""

    payload = load_object(path or _default_path(), label="trial crosswalk")
    _exact_keys(
        payload,
        {"schema_version", "suite_generation", "rows"},
        "trial crosswalk",
    )
    if payload["schema_version"] != 1 or payload["suite_generation"] != "ghb-calibration-v1":
        raise CrosswalkContractError("trial crosswalk version/generation mismatch")
    rows = payload["rows"]
    if not isinstance(rows, list):
        raise CrosswalkContractError("trial crosswalk rows must be an array")
    result: dict[str, Mapping[str, object]] = {}
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"rows[{index}]")
        _exact_keys(
            row,
            {"event_class", "requires_original", "decision"},
            f"rows[{index}]",
        )
        event_class = row["event_class"]
        if not isinstance(event_class, str) or event_class not in EVENT_CLASSES:
            raise CrosswalkContractError(f"unknown event class in row: {event_class!r}")
        if event_class in result:
            raise CrosswalkContractError(f"duplicate event class: {event_class}")
        requires_original = row["requires_original"]
        if not isinstance(requires_original, bool):
            raise CrosswalkContractError(f"{event_class}.requires_original must be boolean")
        decision = _mapping(row["decision"], f"{event_class}.decision")
        _validate_decision(event_class, decision, requires_original)
        result[event_class] = row

    missing = sorted(set(EVENT_CLASSES) - set(result))
    extra = sorted(set(result) - set(EVENT_CLASSES))
    if missing:
        raise CrosswalkContractError(f"trial crosswalk is missing event classes: {', '.join(missing)}")
    if extra:
        raise CrosswalkContractError(f"trial crosswalk has extra event classes: {', '.join(extra)}")
    return result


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
