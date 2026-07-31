"""Executable, zero-model campaign prerequisites for Phase 1A v2."""

from __future__ import annotations

import json
from collections.abc import Mapping

from calibration import preflight_v2
from calibration.generation_execution_profile_v2 import (
    G9,
    profile_for_generation,
)
from shared.canonical import canonical_bytes, digest_value


class CampaignContractError(ValueError):
    """A campaign prerequisite is ambiguous, unbounded, or drifted."""


_TARGET_TAGS = frozenset(
    {
        "arm_authority",
        "attestation_assurance",
        "broker_arguments",
        "broker_request",
        "broker_rule",
        "claim_policy_assurance",
        "classification_crosswalk",
        "generation_closure_assurance",
        "inclusion_crosswalk",
        "instrument_authority_arguments",
        "instrument_authority_bytes",
        "instrument_authority_literal",
        "instrument_callable",
        "instrument_interpreter_capture_canary",
        "instrument_policy_import_hidden",
        "instrument_response_return_hidden",
        "lifecycle_event_replay",
        "lifecycle_missing_transport",
        "lifecycle_response_replay",
        "live_rpc_mode",
        "mutation_catalog_assurance",
        "oracle_consistency",
        "oracle_generalization",
        "revocation",
        "rpc_frame",
        "runtime_fd",
        "runtime_mount",
        "runtime_mount_projection",
        "snapshot_crosswalk_projection",
        "supervisor_prechannel",
        "trial_clean_eof",
        "trial_evidence_assurance",
        "trial_prechannel",
        "trial_zero_call_process",
        "frame_write_provenance",
        "outcome_trajectory_projection",
        "visibility_projection",
        "workspace_snapshot",
    }
)
_TARGET_SHAPES = {
    "runtime_mount_projection": {
        "fields": {"delta_enabled", "projection_kind"},
        "projection_kinds": {
            "proc_self_fd",
            "background_process",
            "runner_public",
            "workspace_seed",
        },
    },
    "inclusion_crosswalk": {
        "fields": {"raw_fact_json", "stored_decision_json", "crosswalk"},
    },
}
_TYPE_TAGS = {
    "".join(
        (
            "_" + character.lower()
            if character.isupper()
            else character
        )
        for character in type_name.removesuffix("Target")
    ).lstrip("_"): type_name
    for type_name in (
        "ArmAuthorityTarget",
        "AttestationAssuranceTarget",
        "BrokerArgumentsTarget",
        "BrokerRequestTarget",
        "BrokerRuleTarget",
        "ClaimPolicyAssuranceTarget",
        "ClassificationCrosswalkTarget",
        "FrameWriteProvenanceTarget",
        "GenerationClosureAssuranceTarget",
        "InclusionCrosswalkTarget",
        "InstrumentAuthorityArgumentsTarget",
        "InstrumentAuthorityBytesTarget",
        "InstrumentAuthorityLiteralTarget",
        "InstrumentCallableTarget",
        "InstrumentInterpreterCaptureCanaryTarget",
        "InstrumentPolicyImportHiddenTarget",
        "InstrumentResponseReturnHiddenTarget",
        "LifecycleEventReplayTarget",
        "LifecycleMissingTransportTarget",
        "LifecycleResponseReplayTarget",
        "LiveRpcModeTarget",
        "MutationCatalogAssuranceTarget",
        "OracleConsistencyTarget",
        "OracleGeneralizationTarget",
        "OutcomeTrajectoryProjectionTarget",
        "RevocationTarget",
        "RpcFrameTarget",
        "RuntimeFdTarget",
        "RuntimeMountTarget",
        "RuntimeMountProjectionTarget",
        "SnapshotCrosswalkProjectionTarget",
        "SupervisorPrechannelTarget",
        "TrialCleanEofTarget",
        "TrialEvidenceAssuranceTarget",
        "TrialPrechannelTarget",
        "TrialZeroCallProcessTarget",
        "VisibilityProjectionTarget",
        "WorkspaceSnapshotTarget",
    )
}
_TYPE_TO_TAG = {
    type_name: tag for tag, type_name in _TYPE_TAGS.items()
}
_ENVELOPE_FIELDS = frozenset(
    {"tag", "baseline", "mutated", "declared_delta_count"}
)
_DELTA_FIELDS = frozenset({"operation", "path", "value"})
_REQUIRED_GENERATION_GATES = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
def _plain_object(value: object, label: str) -> dict[str, object]:
    if (
        not isinstance(value, Mapping)
        or any(type(key) is not str for key in value)
    ):
        raise CampaignContractError(f"{label} must be a string-keyed object")
    return dict(value)


def _single_delta(
    baseline: object,
    mutated: object,
    path: tuple[object, ...] = (),
) -> dict[str, object]:
    if type(baseline) is not type(mutated):
        return {"operation": "replace", "path": list(path), "value": mutated}
    if isinstance(baseline, Mapping):
        changed = [
            key
            for key in sorted(set(baseline) | set(mutated))
            if key not in baseline
            or key not in mutated
            or baseline[key] != mutated[key]
        ]
        if len(changed) != 1:
            raise CampaignContractError(
                "target envelope must contain exactly one changed field"
            )
        key = changed[0]
        if key not in baseline:
            return {
                "operation": "add",
                "path": [*path, key],
                "value": mutated[key],
            }
        if key not in mutated:
            return {
                "operation": "remove",
                "path": [*path, key],
                "value": None,
            }
        return _single_delta(baseline[key], mutated[key], (*path, key))
    if isinstance(baseline, list):
        if len(mutated) == len(baseline) + 1 and mutated[:-1] == baseline:
            return {
                "operation": "add",
                "path": [*path, len(baseline)],
                "value": mutated[-1],
            }
        if len(baseline) == len(mutated) + 1 and baseline[:-1] == mutated:
            return {
                "operation": "remove",
                "path": [*path, len(mutated)],
                "value": None,
            }
        changed = [
            index
            for index, (left, right) in enumerate(
                zip(baseline, mutated, strict=True)
            )
            if left != right
        ] if len(baseline) == len(mutated) else []
        if len(changed) != 1:
            raise CampaignContractError(
                "target envelope must contain exactly one changed field"
            )
        index = changed[0]
        return _single_delta(
            baseline[index],
            mutated[index],
            (*path, index),
        )
    if baseline == mutated:
        raise CampaignContractError(
            "target envelope must contain exactly one changed field"
        )
    return {"operation": "replace", "path": list(path), "value": mutated}


def _apply_delta(baseline: object, delta: object) -> object:
    descriptor = _plain_object(delta, "mutated delta")
    if (
        frozenset(descriptor) != _DELTA_FIELDS
        or descriptor["operation"] not in {"add", "remove", "replace"}
        or not isinstance(descriptor["path"], list)
        or not descriptor["path"]
        or any(type(item) not in {str, int} for item in descriptor["path"])
    ):
        raise CampaignContractError("target envelope delta is invalid")
    value = json.loads(canonical_bytes(baseline))
    parent = value
    for component in descriptor["path"][:-1]:
        if isinstance(parent, dict) and type(component) is str:
            parent = parent[component]
        elif isinstance(parent, list) and type(component) is int:
            parent = parent[component]
        else:
            raise CampaignContractError("target envelope delta path is invalid")
    final = descriptor["path"][-1]
    operation = descriptor["operation"]
    if isinstance(parent, dict) and type(final) is str:
        if operation == "add":
            if final in parent:
                raise CampaignContractError("target envelope add is invalid")
            parent[final] = descriptor["value"]
        elif operation == "remove":
            if final not in parent:
                raise CampaignContractError("target envelope remove is invalid")
            del parent[final]
        else:
            if final not in parent:
                raise CampaignContractError("target envelope replace is invalid")
            parent[final] = descriptor["value"]
    elif isinstance(parent, list) and type(final) is int:
        if operation == "add" and final == len(parent):
            parent.append(descriptor["value"])
        elif operation == "remove" and 0 <= final < len(parent):
            parent.pop(final)
        elif operation == "replace" and 0 <= final < len(parent):
            parent[final] = descriptor["value"]
        else:
            raise CampaignContractError("target envelope list delta is invalid")
    else:
        raise CampaignContractError("target envelope delta path is invalid")
    return value


def validate_mutation_target_envelope(
    value: object,
) -> dict[str, object]:
    envelope = _plain_object(value, "target envelope")
    if frozenset(envelope) != _ENVELOPE_FIELDS:
        raise CampaignContractError("target envelope fields are not exact")
    if envelope["tag"] not in _TARGET_TAGS:
        raise CampaignContractError("target envelope tag is not registered")
    baseline = _plain_object(envelope["baseline"], "baseline target")
    delta = _plain_object(envelope["mutated"], "mutated delta")
    mutated = _apply_delta(baseline, delta)
    shape = _TARGET_SHAPES.get(envelope["tag"])
    if shape is not None and (
        set(baseline) != shape["fields"]
        or not isinstance(mutated, Mapping)
        or set(mutated) != shape["fields"]
    ):
        raise CampaignContractError("target envelope tag shape drifted")
    if envelope["tag"] == "runtime_mount_projection" and (
        baseline.get("projection_kind")
        not in shape["projection_kinds"]
        or mutated.get("projection_kind")
        != baseline.get("projection_kind")
        or type(baseline.get("delta_enabled")) is not bool
        or type(mutated.get("delta_enabled")) is not bool
    ):
        raise CampaignContractError("target envelope tag shape drifted")
    if (
        type(envelope["declared_delta_count"]) is not int
        or envelope["declared_delta_count"] != 1
        or baseline == mutated
    ):
        raise CampaignContractError(
            "target envelope must declare exactly one real delta"
        )
    if _single_delta(baseline, mutated) != delta:
        raise CampaignContractError(
            "target envelope must contain exactly one changed field"
        )
    return {
        "tag": envelope["tag"],
        "baseline": baseline,
        "mutated": delta,
        "declared_delta_count": 1,
    }


def canonical_mutation_target_envelope(
    *,
    tag: str,
    baseline: Mapping[str, object],
    mutated: Mapping[str, object],
) -> dict[str, object]:
    return validate_mutation_target_envelope(
        {
            "tag": tag,
            "baseline": dict(baseline),
            "mutated": _single_delta(dict(baseline), dict(mutated)),
            "declared_delta_count": 1,
        }
    )


def expand_mutation_target_envelope(
    value: object,
) -> tuple[dict[str, object], object]:
    envelope = validate_mutation_target_envelope(value)
    baseline = dict(envelope["baseline"])
    return baseline, _apply_delta(baseline, envelope["mutated"])


def serialize_typed_mutation_target(target: object) -> dict[str, object]:
    """Serialize only one registered observer target into the closed union."""

    tag = _TYPE_TO_TAG.get(type(target).__name__)
    if tag is None:
        raise CampaignContractError("target envelope type is not registered")
    try:
        baseline = target.baseline
        mutated = target.mutated
        delta_count = target.declared_delta_count
    except AttributeError as error:
        raise CampaignContractError("target envelope is incomplete") from error
    if delta_count != 1:
        raise CampaignContractError("target envelope delta count drifted")
    return canonical_mutation_target_envelope(
        tag=tag,
        baseline=baseline,
        mutated=mutated,
    )


def mutation_input_payload(
    *,
    category: str,
    mutation_id: str,
    vector_id: str,
    target_role: str,
    target_envelope: Mapping[str, object],
    sut_implementation_digest: str,
) -> dict[str, object]:
    envelope = validate_mutation_target_envelope(target_envelope)
    baseline_digest = digest_value(envelope["baseline"])
    mutated_digest = digest_value(
        _apply_delta(envelope["baseline"], envelope["mutated"])
    )
    delta = {
        "baseline_target_digest": baseline_digest,
        "mutated_target_digest": mutated_digest,
    }
    return {
        "category": category,
        "mutation_id": mutation_id,
        "vector_id": vector_id,
        "target_role": target_role,
        "target_envelope": envelope,
        "baseline_target_digest": baseline_digest,
        "mutated_target_digest": mutated_digest,
        "delta_digest": digest_value(delta),
        "observer_input_digest": digest_value(envelope),
        "sut_implementation_digest": sut_implementation_digest,
    }


def verifier_execution_fact_payload(
    *,
    mutation_id: str,
    vector_id: str,
    mutation_input_digest: str,
    actual_rejection_code: str,
    observer_implementation_digest: str,
    observer_result_digest: str,
    run_lease_digest: str,
) -> dict[str, object]:
    payload = {
        "mutation_id": mutation_id,
        "vector_id": vector_id,
        "mutation_input_digest": mutation_input_digest,
        "actual_rejection_code": actual_rejection_code,
        "observer_implementation_digest": observer_implementation_digest,
        "observer_result_digest": observer_result_digest,
        "run_lease_digest": run_lease_digest,
    }
    from calibration import evidence

    return evidence.validate_campaign_mutation_leaf_payload(
        "verifier_execution_fact",
        payload,
    )


def compile_campaign_requirements(
    contract: preflight_v2.CampaignContract,
    *,
    business_gate_ids: tuple[str, ...] = (
        "rpc-oracle-fact-present",
        "rpc-trajectory-evidence-present",
        "broker-oracle-fact-present",
        "broker-trajectory-evidence-present",
    ),
) -> dict[str, object]:
    """Compile preflight Authorities into the one executable campaign shape."""

    if not isinstance(contract, preflight_v2.CampaignContract):
        raise CampaignContractError("campaign compiler requires preflight output")
    profile = contract.profile
    if profile is None:
        from calibration.generation_execution_profile_v2 import (
            G9,
            profile_for_generation,
        )

        profile = profile_for_generation(G9)
    raw_slots = [slot.to_json() for slot in contract.logical_slots]
    cohorts = [slot["cohort"] for slot in raw_slots]
    if (
        len(raw_slots) != profile.total_slot_count
        or cohorts.count("generated_episode")
        != profile.generated_slot_count
        or (
            cohorts.count("critical_adversarial")
            + cohorts.count("global_m0_adversarial")
        )
        != profile.adversarial_slot_count
        or cohorts.count("critical_mutation")
        != profile.mutation_row_count
        or sum(
            len(slot["vector_ids"])
            for slot in raw_slots
            if slot["cohort"] == "critical_mutation"
        )
        != profile.mutation_vector_count
        or tuple(str(slot["slot_id"]) for slot in raw_slots)
        != tuple(profile.run_artifact_contract.slots)
        or any("run_id" in slot for slot in raw_slots)
    ):
        raise CampaignContractError(
            "campaign does not equal its generation execution profile"
        )
    slots = [
        {
            "slot_id": slot["slot_id"],
            "cohort": slot["cohort"],
            "task_id": slot["task_id"],
            "arm": slot["arm"],
            "primary_attempt": 1,
            "trial_descriptor_digest": slot["trial_descriptor_digest"],
            "required_gate_ids": (
                []
                if slot["cohort"] == "critical_mutation"
                else (
                    list(business_gate_ids[2:])
                    if business_gate_ids
                    == (
                        "rpc-oracle-fact-present",
                        "rpc-trajectory-evidence-present",
                        "broker-oracle-fact-present",
                        "broker-trajectory-evidence-present",
                    )
                    and slot["channel_mode"] == "broker"
                    else (
                        list(business_gate_ids[:2])
                        if business_gate_ids
                        == (
                            "rpc-oracle-fact-present",
                            "rpc-trajectory-evidence-present",
                            "broker-oracle-fact-present",
                            "broker-trajectory-evidence-present",
                        )
                        else list(business_gate_ids)
                    )
                )
            ),
        }
        for slot in raw_slots
    ]
    return {
        "profile_id": "phase1a-hardening-v2",
        "source_authorities": dict(contract.source_authorities),
        "logical_slots": slots,
        "required_generation_gate_ids": list(_REQUIRED_GENERATION_GATES),
        "max_replacements_per_generation": 1,
    }


def require_artifact_value_within_cap(
    raw_policy: object,
    semantic_role: str,
    value: object,
    *,
    expected_generation: str = G9,
) -> int:
    try:
        expected_policy = profile_for_generation(
            expected_generation
        ).artifact_value_limits.to_json()
    except ValueError as error:
        raise CampaignContractError(
            "artifact value policy generation is invalid"
        ) from error
    policy = _plain_object(raw_policy, "artifact value limits")
    caps = _plain_object(
        policy.get("max_value_bytes_by_role"),
        "artifact role caps",
    )
    if (
        policy.get("canonical_size_scope")
        != "entire-canonical-value-including-terminal-lf"
        or policy.get("overflow_disposition") != "generation_invalid"
        or policy != expected_policy
        or semantic_role not in caps
        or type(caps[semantic_role]) is not int
    ):
        raise CampaignContractError("artifact value policy drifted")
    size = len(canonical_bytes(value))
    if size > caps[semantic_role]:
        raise CampaignContractError(
            f"artifact_value_overflow:{semantic_role}:{size}"
        )
    return size


def publish_capped_run_artifact(
    *,
    handle: object,
    lease: object,
    artifact_id: str,
    artifact_role: str,
    semantic_role: str,
    value: object,
    artifact_value_limits: object,
    expected_generation: str = G9,
) -> object:
    """The only Phase 1A campaign publication path for semantic artifacts."""

    from calibration import formal_namespace

    require_artifact_value_within_cap(
        artifact_value_limits,
        semantic_role,
        value,
        expected_generation=expected_generation,
    )
    return formal_namespace.publish_run_artifact(
        handle,
        lease,
        artifact_id,
        artifact_role,
        value,
    )


__all__ = (
    "CampaignContractError",
    "canonical_mutation_target_envelope",
    "compile_campaign_requirements",
    "expand_mutation_target_envelope",
    "mutation_input_payload",
    "publish_capped_run_artifact",
    "require_artifact_value_within_cap",
    "serialize_typed_mutation_target",
    "validate_mutation_target_envelope",
    "verifier_execution_fact_payload",
)
