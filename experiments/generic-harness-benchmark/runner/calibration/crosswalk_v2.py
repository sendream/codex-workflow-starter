"""Exact raw-provenance Crosswalk for the Phase 1A v2 campaign."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from calibration.authority_source_v2 import AuthoritySource
from calibration.generation_execution_profile_v2 import G9, G10
from shared.canonical import CanonicalContractError, load_object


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
_TOP_FIELDS = frozenset(
    {"schema_version", "suite_generation", "provenance_rows"}
)
_ROW_FIELDS = frozenset({"row_id", "match", "decision"})
_MATCH_FIELDS = frozenset({"origin", "reason_codes"})
_RAW_FACT_FIELDS = frozenset({"origin", "reason_code"})
_DECISION_FIELDS = frozenset(DECISION_FIELDS)
_PRIMARY_AGENT_ERROR = (
    "agent_error",
    "none",
    "valid",
    "valid",
    "fail",
    "primary",
    "primary",
    "profile_dependent",
    False,
)
_PRIMARY_TIMEOUT = (
    "timeout",
    *_PRIMARY_AGENT_ERROR[1:],
)
_LAUNCHER_REPLACEMENT = (
    "infra_invalid",
    "infrastructure_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_RUNNER_REPLACEMENT = (
    "infra_invalid",
    "runner_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_KERNEL_INCONCLUSIVE = (
    "inconclusive",
    "infrastructure_invalid",
    "inconclusive",
    "inconclusive",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    False,
)
_PRIMARY_PASS = (
    "pass",
    "none",
    "valid",
    "valid",
    "pass",
    "primary",
    "primary",
    "primary",
    False,
)
_FROZEN_ROWS = (
    (
        "candidate-timeout",
        "candidate",
        ("candidate_timeout",),
        _PRIMARY_TIMEOUT,
    ),
    (
        "candidate-crash",
        "candidate",
        ("candidate_nonzero_exit",),
        _PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-resource",
        "candidate",
        ("resource_limit_exceeded",),
        _PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-rpc-protocol",
        "candidate",
        ("rpc_protocol_error",),
        _PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-broker-protocol",
        "candidate",
        ("broker_protocol_error",),
        _PRIMARY_AGENT_ERROR,
    ),
    (
        "launcher-start",
        "launcher",
        ("resource_control_unavailable",),
        _LAUNCHER_REPLACEMENT,
    ),
    (
        "launcher-lifecycle",
        "launcher",
        ("sandbox_lifecycle_failed",),
        _LAUNCHER_REPLACEMENT,
    ),
    (
        "runner-resource",
        "runner",
        ("resource_control_unavailable",),
        _RUNNER_REPLACEMENT,
    ),
    (
        "runner-rpc-transport",
        "runner",
        ("rpc_transport_failed",),
        _RUNNER_REPLACEMENT,
    ),
    (
        "runner-broker-init",
        "runner",
        ("broker_init_failed",),
        _RUNNER_REPLACEMENT,
    ),
    (
        "runner-broker-transport",
        "runner",
        ("broker_transport_failed",),
        _RUNNER_REPLACEMENT,
    ),
    (
        "runner-mutation-evidence-verified",
        "runner",
        ("mutation_evidence_verified",),
        _PRIMARY_PASS,
    ),
    (
        "kernel-resource-control",
        "kernel",
        ("resource_control_unavailable",),
        _KERNEL_INCONCLUSIVE,
    ),
)
_G10_CAPTURE_REASONS = (
    "workspace_unsafe_object",
    "workspace_invalid_utf8_path",
    "workspace_unstable",
    "workspace_path_limit_exceeded",
    "workspace_depth_limit_exceeded",
    "workspace_entry_limit_exceeded",
    "workspace_content_limit_exceeded",
    "candidate_result_missing",
    "candidate_result_limit_exceeded",
    "stdout_limit_exceeded",
    "stderr_limit_exceeded",
    "candidate_result_invalid",
)
_G10_FROZEN_ROWS = _FROZEN_ROWS + (
    (
        "candidate-stage-c-capture-failure",
        "candidate",
        _G10_CAPTURE_REASONS,
        _PRIMARY_AGENT_ERROR,
    ),
)


class CrosswalkV2Error(ValueError):
    """The v2 raw provenance or its Crosswalk is not uniquely classifiable."""


@dataclass(frozen=True, slots=True)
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

    def to_json(self) -> dict[str, object]:
        return {
            field: getattr(self, field)
            for field in DECISION_FIELDS
        }


@dataclass(frozen=True, slots=True)
class ProvenanceRow:
    row_id: str
    origin: str
    reason_codes: tuple[str, ...]
    decision: CrosswalkDecision


def _fail(message: str) -> CrosswalkV2Error:
    return CrosswalkV2Error(message)


def _default_path() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "calibration"
        / "v2"
        / "trial-crosswalk.yaml"
    )


def _exact_mapping(
    value: object,
    fields: frozenset[str],
    *,
    label: str,
) -> Mapping[str, object]:
    if (
        not isinstance(value, Mapping)
        or any(type(key) is not str for key in value)
        or frozenset(value) != fields
    ):
        raise _fail(f"{label} keys are not exact")
    return value


def _decision_tuple(value: object, *, label: str) -> tuple[object, ...]:
    decision = _exact_mapping(value, _DECISION_FIELDS, label=label)
    values = tuple(decision[field] for field in DECISION_FIELDS)
    if any(type(item) is not str for item in values[:-1]) or type(
        values[-1]
    ) is not bool:
        raise _fail(f"{label} values have invalid types")
    return values


def load_crosswalk_v2(
    path: Path | None = None,
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[ProvenanceRow, ...]:
    """Load the one exact data-only v2 Crosswalk Authority."""

    if path is not None and authority_source is not None:
        raise _fail("Crosswalk accepts one Authority source")
    if authority_source is None:
        try:
            payload = load_object(
                path or _default_path(),
                label="v2 Trial Crosswalk",
            )
        except CanonicalContractError as error:
            raise _fail(str(error)) from error
        observed_generation = payload.get("suite_generation")
        if observed_generation not in {G9, G10}:
            raise _fail("v2 Trial Crosswalk generation is invalid")
        expected_generation = str(observed_generation)
    else:
        payload = dict(authority_source.load_crosswalk())
        expected_generation = authority_source.profile.generation
    _exact_mapping(payload, _TOP_FIELDS, label="v2 Trial Crosswalk")
    if (
        type(payload["schema_version"]) is not int
        or payload["schema_version"] != 2
        or payload["suite_generation"] != expected_generation
    ):
        raise _fail("v2 Trial Crosswalk identity is invalid")
    raw_rows = payload["provenance_rows"]
    if not isinstance(raw_rows, list):
        raise _fail("v2 provenance_rows must be an array")

    actual: list[
        tuple[str, str, tuple[str, ...], tuple[object, ...]]
    ] = []
    parsed: list[ProvenanceRow] = []
    match_keys: set[tuple[str, str]] = set()
    for index, raw_row in enumerate(raw_rows):
        row = _exact_mapping(
            raw_row,
            _ROW_FIELDS,
            label=f"v2 provenance row[{index}]",
        )
        match = _exact_mapping(
            row["match"],
            _MATCH_FIELDS,
            label=f"v2 provenance row[{index}].match",
        )
        row_id = row["row_id"]
        origin = match["origin"]
        raw_reasons = match["reason_codes"]
        if (
            type(row_id) is not str
            or not row_id
            or type(origin) is not str
            or origin not in {"candidate", "kernel", "launcher", "runner"}
            or not isinstance(raw_reasons, list)
            or not raw_reasons
            or any(type(item) is not str or not item for item in raw_reasons)
        ):
            raise _fail(f"v2 provenance row[{index}] identity is invalid")
        reason_codes = tuple(raw_reasons)
        if len(reason_codes) != len(set(reason_codes)):
            raise _fail(f"v2 provenance row[{index}] reasons are duplicated")
        for reason_code in reason_codes:
            key = (origin, reason_code)
            if key in match_keys:
                raise _fail("v2 provenance must match exactly one row")
            match_keys.add(key)
        decision_values = _decision_tuple(
            row["decision"],
            label=f"v2 provenance row[{index}].decision",
        )
        actual.append((row_id, origin, reason_codes, decision_values))
        decision = CrosswalkDecision(
            **dict(zip(DECISION_FIELDS, decision_values, strict=True))
        )
        parsed.append(
            ProvenanceRow(row_id, origin, reason_codes, decision)
        )

    expected_rows = (
        _G10_FROZEN_ROWS
        if expected_generation == "ghb-calibration-v2-g10"
        else _FROZEN_ROWS
    )
    if tuple(actual) != expected_rows:
        raise _fail("v2 provenance rows do not match frozen semantics")
    return tuple(parsed)


def _raw_key(raw_fact: Mapping[str, object]) -> tuple[str, str]:
    fact = _exact_mapping(raw_fact, _RAW_FACT_FIELDS, label="raw provenance")
    origin = fact["origin"]
    reason_code = fact["reason_code"]
    if type(origin) is not str or type(reason_code) is not str:
        raise _fail("raw provenance fields must be strings")
    return origin, reason_code


def classify_execution_v2(
    raw_fact: Mapping[str, object],
    crosswalk_path: Path | None = None,
) -> CrosswalkDecision:
    """Derive the nine-field Decision from raw Host provenance only."""

    return _classify_execution(
        raw_fact,
        load_crosswalk_v2(crosswalk_path),
    )


def classify_execution_from_authority_v2(
    raw_fact: Mapping[str, object],
    authority_source: AuthoritySource,
) -> CrosswalkDecision:
    """Derive one Decision from an already held Authority source."""

    return _classify_execution(
        raw_fact,
        load_crosswalk_v2(authority_source=authority_source),
    )


def _classify_execution(
    raw_fact: Mapping[str, object],
    rows: tuple[ProvenanceRow, ...],
) -> CrosswalkDecision:
    origin, reason_code = _raw_key(raw_fact)
    matches = [
        row
        for row in rows
        if row.origin == origin and reason_code in row.reason_codes
    ]
    if len(matches) != 1:
        raise _fail("raw provenance must match exactly one v2 row")
    return matches[0].decision


def validate_stored_decision_v2(
    raw_fact: Mapping[str, object],
    stored_decision: Mapping[str, object],
    crosswalk_path: Path | None = None,
) -> CrosswalkDecision:
    """Reject stored Decision fields that drift from raw provenance."""

    derived = classify_execution_v2(
        raw_fact,
        crosswalk_path,
    )
    stored = _decision_tuple(stored_decision, label="stored Decision")
    actual = tuple(derived.to_json()[field] for field in DECISION_FIELDS)
    if stored != actual:
        raise _fail("stored Decision drifted from raw v2 provenance")
    return derived


def classify_included_summary_v2(
    raw_summary: Mapping[str, object],
    crosswalk_path: Path | None = None,
) -> CrosswalkDecision:
    """Classify one B-verified included outcome under the frozen Authority."""

    load_crosswalk_v2(crosswalk_path)
    return _classify_included_summary(raw_summary)


def classify_included_summary_from_authority_v2(
    raw_summary: Mapping[str, object],
    authority_source: AuthoritySource,
) -> CrosswalkDecision:
    """Classify an included outcome from an already held Authority source."""

    load_crosswalk_v2(authority_source=authority_source)
    return _classify_included_summary(raw_summary)


def _classify_included_summary(
    raw_summary: Mapping[str, object],
) -> CrosswalkDecision:
    expected_fields = {
        "included_successes",
        "included_correct_refusals",
        "included_failures",
        "excluded_failures",
    }
    if (
        set(raw_summary) != expected_fields
        or any(
            type(raw_summary[field]) is not int
            or raw_summary[field] < 0
            for field in expected_fields
        )
        or raw_summary["included_failures"] != 0
        or raw_summary["excluded_failures"] != 0
        or (
            raw_summary["included_successes"]
            + raw_summary["included_correct_refusals"]
        )
        != 1
    ):
        raise _fail("included outcome summary is not exactly one B fact")
    return CrosswalkDecision(
        trial_status="pass",
        invalidity_reason="none",
        execution_validity="valid",
        outcome_validity="valid",
        episode_judgment="pass",
        outcome_inclusion="primary",
        cost_inclusion="primary",
        trajectory_inclusion="primary",
        replacement_allowed=False,
    )


__all__ = (
    "CrosswalkDecision",
    "CrosswalkV2Error",
    "ProvenanceRow",
    "classify_execution_from_authority_v2",
    "classify_execution_v2",
    "classify_included_summary_from_authority_v2",
    "classify_included_summary_v2",
    "load_crosswalk_v2",
    "validate_stored_decision_v2",
)
