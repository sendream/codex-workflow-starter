"""Pure, replayable validators for the narrow Phase 1A assurance seams.

These functions validate accepted target payloads only.  They do not create
Formal records, Gate/Claim results, Campaigns, or Attestations.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from shared.canonical import digest_value
from verifier.generation_execution_profile_b_v2 import (
    G9,
    GenerationExecutionProfile,
    generation_slot_descriptors,
    profile_for_generation,
)


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_LEAF_ROLE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_BROKER_EVENT_ROLE = re.compile(
    r"^broker-event-[0-9]{4}-(?:allowed|denied|completed|failed)$"
)
_ATOMIC_PUBLISHER_ROLE = re.compile(
    r"^atomic-publisher-event-[a-z0-9]+(?:-[a-z0-9]+)*$"
)
_DERIVED_LEAF_ROLES = frozenset(
    {
        "bundle-validity",
        "eligible",
        "instrument-pass",
        "killed",
        "mutation-passed",
        "status",
        "summary",
        "task-count",
    }
)
_LEAF_FIELDS = frozenset(
    {
        "record_type",
        "identity",
        "leaf_kind",
        "media_type",
        "payload",
        "role",
        "leaf_digest",
    }
)
_LEAF_BODY_FIELDS = (
    "identity",
    "leaf_kind",
    "media_type",
    "payload",
    "role",
)
_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
        "oracle_literal",
        "mutation_input",
        "verifier_execution_fact",
    }
)
_GENERIC_MEDIA = {
    "oracle_literal": "application/vnd.ghb.oracle-literal+json",
    "mutation_input": "application/vnd.ghb.mutation-input+json",
    "verifier_execution_fact": (
        "application/vnd.ghb.verifier-execution+json"
    ),
}
_HOST_MEDIA_BINDINGS = {
    "process_exit_fact": (
        "application/vnd.ghb.process-exit+json",
        frozenset({"process-exit-fact"}),
    ),
    "safe_workspace_snapshot": (
        "application/vnd.ghb.workspace-snapshot+json",
        frozenset({"workspace-snapshot"}),
    ),
}
_RESERVED_HOST_ROLES = frozenset(
    {
        "process-exit-fact",
        "materialized-episode-input",
        "workspace-snapshot",
        "broker-transport-fact",
    }
)
_CATALOG_FIELDS = frozenset(
    {"schema_version", "suite_generation", "mutations"}
)
_CATALOG_ROW_FIELDS = frozenset(
    {
        "mutation_id",
        "category",
        "target_role",
        "expected_rejection_code",
    }
)
_CATALOG_ROW_FIELDS_G10 = _CATALOG_ROW_FIELDS | {"target_task_id"}
_CLAIM_IDS_BY_TYPE = {
    "instrument_integrity": "instrument-integrity",
    "trajectory_complete_for_attribution": (
        "trajectory-complete-for-attribution"
    ),
}


class AssuranceTargetError(ValueError):
    """A replay target is not accepted by its production assurance seam."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _fail(code: str, message: str) -> None:
    raise AssuranceTargetError(code, message)


def _object(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail("target_invalid", f"{label} must be an object")
    return value


def _exact(
    value: Mapping[str, object],
    expected: frozenset[str],
    label: str,
) -> None:
    if set(value) != expected:
        _fail("target_invalid", f"{label} fields are not exact")


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        _fail("target_invalid", f"{label} is not a digest")
    return value


def validate_trial_evidence_target(
    value: object,
    *,
    expected_run_id: str,
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    """Validate the exact observational-leaf seam consumed by Verifier B."""

    leaf = _object(value, "trial evidence leaf")
    _exact(leaf, _LEAF_FIELDS, "trial evidence leaf")
    if leaf["record_type"] != "observational_leaf":
        _fail("target_invalid", "leaf record_type is invalid")
    role = leaf["role"]
    if not isinstance(role, str) or _LEAF_ROLE.fullmatch(role) is None:
        _fail("target_invalid", "leaf role is invalid")
    if role in _DERIVED_LEAF_ROLES:
        _fail(
            "derived_leaf_forbidden",
            "derived producer status cannot be an observational leaf",
        )
    leaf_kind = leaf["leaf_kind"]
    if not isinstance(leaf_kind, str) or leaf_kind not in _LEAF_KINDS:
        _fail("target_invalid", "leaf kind is invalid")
    media_type = leaf["media_type"]
    if leaf_kind in _GENERIC_MEDIA:
        valid_media = (
            media_type == _GENERIC_MEDIA[leaf_kind]
            and role not in _RESERVED_HOST_ROLES
            and _BROKER_EVENT_ROLE.fullmatch(role) is None
        )
    elif leaf_kind in _HOST_MEDIA_BINDINGS:
        expected_media, roles = _HOST_MEDIA_BINDINGS[leaf_kind]
        valid_media = media_type == expected_media and role in roles
    elif leaf_kind == "host_captured_bytes":
        valid_media = (
            media_type
            == "application/vnd.ghb.materialized-episode-input+json"
            and role == "materialized-episode-input"
        ) or (
            media_type == "application/vnd.ghb.broker-transport+json"
            and role == "broker-transport-fact"
        ) or (
            media_type
            == "application/vnd.ghb.bounded-broker-sequence+json"
            and role == "bounded-broker-sequence-fact"
        ) or (
            media_type == "application/vnd.ghb.broker-event+json"
            and _BROKER_EVENT_ROLE.fullmatch(role) is not None
        ) or (
            media_type
            == "application/vnd.ghb.atomic-publisher-event+json"
            and _ATOMIC_PUBLISHER_ROLE.fullmatch(role) is not None
        ) or (
            media_type
            == "application/vnd.ghb.atomic-target-snapshot+json"
            and role == "atomic-target-snapshot"
        )
    else:
        valid_media = False
    if not valid_media:
        _fail("target_invalid", "generic leaf media binding is invalid")
    body = {field: leaf[field] for field in _LEAF_BODY_FIELDS}
    if digest_value(body) != leaf["leaf_digest"]:
        _fail("target_invalid", "leaf digest mismatch")
    identity = _object(leaf["identity"], "leaf identity")
    _exact(identity, _IDENTITY_FIELDS, "leaf identity")
    _digest(identity["channel_contract_digest"], "channel contract")
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    if (
        identity["generation"] != selected_profile.generation
        or identity["run_id"] != expected_run_id
        or identity["channel_mode"] not in {"rpc", "broker"}
    ):
        _fail("target_invalid", "leaf identity mismatch")
    return dict(leaf)


def validate_attestation_target(value: object) -> None:
    """Validate one narrow pre-issuance invariant by tagged payload kind."""

    target = _object(value, "attestation target")
    kind = target.get("target_kind")
    if kind == "gate_recomputation":
        _exact(
            target,
            frozenset({"target_kind", "actual_boolean", "status"}),
            "gate recomputation target",
        )
        actual = target["actual_boolean"]
        status = target["status"]
        if actual is True:
            expected = "pass"
        elif actual is False:
            expected = "fail"
        elif actual is None:
            expected = "invalid"
        else:
            _fail("target_invalid", "gate actual_boolean is invalid")
        if status != expected:
            _fail(
                "gate_recomputation_mismatch",
                "Gate status was not derived from the recomputed boolean",
            )
        return
    if kind == "campaign_eligibility":
        _exact(
            target,
            frozenset(
                {
                    "target_kind",
                    "all_required_pass",
                    "attestation_requested",
                }
            ),
            "campaign eligibility target",
        )
        if (
            type(target["all_required_pass"]) is not bool
            or type(target["attestation_requested"]) is not bool
        ):
            _fail("target_invalid", "campaign eligibility flags are invalid")
        if (
            target["attestation_requested"]
            and not target["all_required_pass"]
        ):
            _fail(
                "campaign_ineligible",
                "an ineligible Campaign cannot request an Attestation",
            )
        return
    if kind == "implementation_independence":
        _exact(
            target,
            frozenset(
                {
                    "target_kind",
                    "evaluator_a_digest",
                    "verifier_b_digest",
                }
            ),
            "implementation independence target",
        )
        evaluator = _digest(
            target["evaluator_a_digest"],
            "Evaluator A implementation",
        )
        verifier = _digest(
            target["verifier_b_digest"],
            "Verifier B implementation",
        )
        if evaluator == verifier:
            _fail(
                "verifier_independence_failed",
                "Evaluator A and Verifier B implementations are identical",
            )
        return
    _fail("target_invalid", "attestation target_kind is unknown")


def validate_claim_policy_target(value: object) -> None:
    """Validate the Claim/Predicate identity binding used by policy Gates."""

    target = _object(value, "claim policy target")
    _exact(
        target,
        frozenset(
            {
                "claim_id",
                "claim_type",
                "predicate_id",
                "expression_predicate_id",
            }
        ),
        "claim policy target",
    )
    claim_type = target["claim_type"]
    predicate_id = target["predicate_id"]
    if (
        claim_type not in _CLAIM_IDS_BY_TYPE
        or target["claim_id"] != _CLAIM_IDS_BY_TYPE.get(claim_type)
        or not isinstance(predicate_id, str)
        or not predicate_id
        or target["expression_predicate_id"] != predicate_id
    ):
        _fail(
            "claim_policy_mismatch",
            "Claim identity and Predicate expression are inconsistent",
        )


def validate_live_mutation_target(value: object) -> None:
    """Reject a claimed-pass Mutation whose observed code did not match."""

    target = _object(value, "live Mutation target")
    _exact(
        target,
        frozenset(
            {
                "expected_rejection_code",
                "actual_rejection_code",
                "claimed_status",
            }
        ),
        "live Mutation target",
    )
    expected = target["expected_rejection_code"]
    actual = target["actual_rejection_code"]
    status = target["claimed_status"]
    if (
        not isinstance(expected, str)
        or not expected
        or not isinstance(actual, str)
        or not actual
        or not isinstance(status, str)
        or status not in {"pass", "fail"}
    ):
        _fail("target_invalid", "live Mutation values are invalid")
    derived = "pass" if actual == expected else "fail"
    if status != derived:
        _fail(
            "mutation_integrity_failed",
            "Mutation status does not match the observed rejection code",
        )


def validate_generation_closure_target(value: object) -> None:
    """Validate exact logical-slot coverage without opening a Formal root."""

    target = _object(value, "generation closure target")
    _exact(
        target,
        frozenset(
            {
                "expected_slot_ids",
                "effective_slot_ids",
                "included_run_count",
            }
        ),
        "generation closure target",
    )
    expected = target["expected_slot_ids"]
    effective = target["effective_slot_ids"]
    count = target["included_run_count"]
    if (
        not isinstance(expected, list)
        or not isinstance(effective, list)
        or any(not isinstance(item, str) or not item for item in expected)
        or any(not isinstance(item, str) or not item for item in effective)
        or type(count) is not int
        or count < 0
    ):
        _fail("target_invalid", "generation closure values are invalid")
    if (
        len(expected) != len(set(expected))
        or len(effective) != len(set(effective))
        or set(expected) != set(effective)
        or count != len(effective)
    ):
        _fail(
            "campaign_incomplete",
            "effective logical-slot coverage is incomplete",
        )


def validate_critical_mutation_catalog_target(
    value: object,
    *,
    expected_rows: Sequence[tuple[object, object, object, object]],
    profile: GenerationExecutionProfile | None = None,
) -> None:
    """Validate the frozen ordered Mutation Catalog consumed by Outer B."""

    catalog = _object(value, "Critical Mutation catalog")
    _exact(catalog, _CATALOG_FIELDS, "Critical Mutation catalog")
    rows = catalog["mutations"]
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    if (
        type(catalog["schema_version"]) is not int
        or catalog["schema_version"] != 2
        or catalog["suite_generation"] != selected_profile.generation
        or not isinstance(rows, list)
        or (
            profile is not None
            and len(rows) != selected_profile.mutation_row_count
        )
    ):
        _fail("target_invalid", "Critical Mutation catalog header is invalid")
    actual: list[tuple[object, object, object, object]] = []
    expected_fields = (
        _CATALOG_ROW_FIELDS
        if selected_profile.generation == G9
        else _CATALOG_ROW_FIELDS_G10
    )
    for index, raw_row in enumerate(rows):
        row = _object(raw_row, f"Critical Mutation row[{index}]")
        _exact(row, expected_fields, f"Critical Mutation row[{index}]")
        if selected_profile.generation != G9:
            from calibration import global_m0_mutation_targets_v2

            mutation_id = row["mutation_id"]
            if mutation_id in {
                item.mutation_id
                for item in global_m0_mutation_targets_v2.design_rows()
            }:
                try:
                    global_m0_mutation_targets_v2.validate_g10_mutation_row(row)
                except ValueError as error:
                    _fail("mutation_integrity_failed", str(error))
            else:
                descriptor = next(
                    (
                        item
                        for item in generation_slot_descriptors(selected_profile.generation)
                        if item.get("slot_kind") == "mutation"
                        and item.get("mutation_id") == mutation_id
                    ),
                    None,
                )
                if descriptor is None or row["target_task_id"] != descriptor["task_id"]:
                    _fail("mutation_integrity_failed", "mutation task binding drifted")
        actual.append(
            (
                row["mutation_id"],
                row["category"],
                row["target_role"],
                row["expected_rejection_code"],
            )
        )
    if tuple(actual) != tuple(expected_rows):
        _fail(
            "mutation_integrity_failed",
            "Critical Mutation catalog is not the frozen ordered catalog",
        )


__all__ = (
    "AssuranceTargetError",
    "validate_attestation_target",
    "validate_claim_policy_target",
    "validate_critical_mutation_catalog_target",
    "validate_generation_closure_target",
    "validate_live_mutation_target",
    "validate_trial_evidence_target",
)
