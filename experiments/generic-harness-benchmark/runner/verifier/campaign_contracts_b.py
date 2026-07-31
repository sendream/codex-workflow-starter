"""Independent B recomputation for local, non-attesting campaign contracts."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from shared.canonical import canonical_bytes, digest_value
from verifier.generation_execution_profile_b_v2 import (
    G9,
    GenerationExecutionProfile,
    generation_slot_descriptors,
    profile_for_generation,
)


class CampaignVerifierError(ValueError):
    """B cannot independently establish a local campaign prerequisite."""


def validate_campaign_requirements(
    value: object,
    *,
    profile: GenerationExecutionProfile,
) -> Mapping[str, object]:
    """Independently bind a compiled Campaign to B's exact profile."""

    if not isinstance(profile, GenerationExecutionProfile):
        raise CampaignVerifierError("B campaign profile is invalid")
    if not isinstance(value, Mapping) or set(value) != {
        "profile_id",
        "source_authorities",
        "logical_slots",
        "required_generation_gate_ids",
        "max_replacements_per_generation",
    }:
        raise CampaignVerifierError("B campaign contract keys are not exact")
    slots = value["logical_slots"]
    if (
        value["profile_id"] != "phase1a-hardening-v2"
        or value["max_replacements_per_generation"] != 1
        or not isinstance(value["source_authorities"], Mapping)
        or not isinstance(slots, list)
        or len(slots) != profile.total_slot_count
    ):
        raise CampaignVerifierError("B campaign contract header is invalid")
    descriptors = generation_slot_descriptors(profile.generation)
    business_gates = {
        "rpc": (
            "rpc-oracle-fact-present",
            "rpc-trajectory-evidence-present",
        ),
        "broker": (
            "broker-oracle-fact-present",
            "broker-trajectory-evidence-present",
        ),
    }
    for index, (raw_slot, descriptor) in enumerate(
        zip(slots, descriptors, strict=True)
    ):
        if not isinstance(raw_slot, Mapping) or set(raw_slot) != {
            "slot_id",
            "cohort",
            "task_id",
            "arm",
            "primary_attempt",
            "trial_descriptor_digest",
            "required_gate_ids",
        }:
            raise CampaignVerifierError("B campaign Slot keys are not exact")
        expected_arm = (
            "known_bad"
            if descriptor["slot_kind"] == "mutation"
            else descriptor["arm"]
        )
        expected_gates = (
            ()
            if descriptor["slot_kind"] == "mutation"
            else business_gates[str(descriptor["channel_mode"])]
        )
        trial_digest = raw_slot["trial_descriptor_digest"]
        if (
            raw_slot["slot_id"] != descriptor["slot_id"]
            or raw_slot["cohort"] != descriptor["cohort"]
            or raw_slot["task_id"] != descriptor["task_id"]
            or raw_slot["arm"] != expected_arm
            or raw_slot["primary_attempt"] != 1
            or not isinstance(trial_digest, str)
            or len(trial_digest) != 71
            or not trial_digest.startswith("sha256:")
            or raw_slot["required_gate_ids"] != list(expected_gates)
        ):
            raise CampaignVerifierError(
                f"B campaign Slot[{index}] disagrees with its profile"
            )
    return value


_DECISION_FIELDS = frozenset(
    {
        "trial_status",
        "invalidity_reason",
        "execution_validity",
        "outcome_validity",
        "episode_judgment",
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
        "replacement_allowed",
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
_TARGET_TYPE_NAMES = {
    "arm_authority": "ArmAuthorityTarget",
    "attestation_assurance": "AttestationAssuranceTarget",
    "broker_arguments": "BrokerArgumentsTarget",
    "broker_request": "BrokerRequestTarget",
    "broker_rule": "BrokerRuleTarget",
    "claim_policy_assurance": "ClaimPolicyAssuranceTarget",
    "classification_crosswalk": "ClassificationCrosswalkTarget",
    "frame_write_provenance": "FrameWriteProvenanceTarget",
    "generation_closure_assurance": "GenerationClosureAssuranceTarget",
    "inclusion_crosswalk": "InclusionCrosswalkTarget",
    "instrument_authority_arguments": "InstrumentAuthorityArgumentsTarget",
    "instrument_authority_bytes": "InstrumentAuthorityBytesTarget",
    "instrument_authority_literal": "InstrumentAuthorityLiteralTarget",
    "instrument_callable": "InstrumentCallableTarget",
    "instrument_interpreter_capture_canary": (
        "InstrumentInterpreterCaptureCanaryTarget"
    ),
    "instrument_policy_import_hidden": "InstrumentPolicyImportHiddenTarget",
    "instrument_response_return_hidden": "InstrumentResponseReturnHiddenTarget",
    "lifecycle_event_replay": "LifecycleEventReplayTarget",
    "lifecycle_missing_transport": "LifecycleMissingTransportTarget",
    "lifecycle_response_replay": "LifecycleResponseReplayTarget",
    "live_rpc_mode": "LiveRpcModeTarget",
    "mutation_catalog_assurance": "MutationCatalogAssuranceTarget",
    "oracle_consistency": "OracleConsistencyTarget",
    "oracle_generalization": "OracleGeneralizationTarget",
    "outcome_trajectory_projection": "OutcomeTrajectoryProjectionTarget",
    "revocation": "RevocationTarget",
    "rpc_frame": "RpcFrameTarget",
    "runtime_fd": "RuntimeFdTarget",
    "runtime_mount": "RuntimeMountTarget",
    "runtime_mount_projection": "RuntimeMountProjectionTarget",
    "snapshot_crosswalk_projection": "SnapshotCrosswalkProjectionTarget",
    "supervisor_prechannel": "SupervisorPrechannelTarget",
    "trial_clean_eof": "TrialCleanEofTarget",
    "trial_evidence_assurance": "TrialEvidenceAssuranceTarget",
    "trial_prechannel": "TrialPrechannelTarget",
    "trial_zero_call_process": "TrialZeroCallProcessTarget",
    "visibility_projection": "VisibilityProjectionTarget",
    "workspace_snapshot": "WorkspaceSnapshotTarget",
}
_DELTA_FIELDS = frozenset({"operation", "path", "value"})


@dataclass(frozen=True, slots=True)
class CrosswalkSummary:
    included_successes: int
    included_correct_refusals: int
    included_failures: int
    excluded_failures: int


@dataclass(frozen=True, slots=True, init=False)
class OracleOutcomeReceipt:
    outcome_kind: str
    run_id: str
    case_id: str
    source_digest: str
    oracle_authority_digest: str
    receipt_digest: str

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("OracleOutcomeReceipt is B-issued only")


_ORACLE_RECEIPTS: dict[int, OracleOutcomeReceipt] = {}


@dataclass(frozen=True, slots=True, init=False)
class MutationOutcomeReceipt:
    run_id: str
    vector_id: str
    source_digest: str
    receipt_digest: str

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("MutationOutcomeReceipt is B-issued only")


_MUTATION_OUTCOME_RECEIPTS: dict[int, MutationOutcomeReceipt] = {}
_MUTATION_FACTS: dict[int, tuple[object, str, str]] = {}


@dataclass(frozen=True, slots=True, init=False)
class CatalogVectorReceipt:
    mutation_id: str
    category: str
    target_role: str
    expected_rejection_code: str
    vector_id: str
    vector_ordinal: int
    catalog_digest: str
    run_lease_digest: str
    receipt_digest: str

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("CatalogVectorReceipt is B-issued only")


_CATALOG_VECTOR_RECEIPTS: dict[int, CatalogVectorReceipt] = {}
_CATALOG_ISSUED_LEASES: set[str] = set()


@dataclass(frozen=True, slots=True, init=False)
class VectorApplicationReceipt:
    mutation_id: str
    category: str
    target_role: str
    expected_rejection_code: str
    vector_id: str
    vector_ordinal: int
    run_lease_digest: str
    target_envelope_bytes: bytes
    application_digest: str
    receipt_digest: str

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("VectorApplicationReceipt is B-issued only")


_VECTOR_APPLICATIONS: dict[
    int,
    tuple[VectorApplicationReceipt, object, str],
] = {}


def issue_catalog_vector_receipts(
    handle: object,
    lease: object,
    catalog: object,
    instrument_policy: object,
    *,
    expected_generation: str = G9,
) -> tuple[CatalogVectorReceipt, ...]:
    """Issue only the ordered Catalog row bound to one mutation RunLease."""

    from calibration import formal_namespace
    from verifier import verifier_b

    profile = profile_for_generation(expected_generation)
    try:
        binding = formal_namespace.inspect_run_lease_binding(handle, lease)
        if expected_generation == G9:
            verifier_b.validate_critical_mutation_catalog_authority(catalog)
    except Exception as error:
        raise CampaignVerifierError(
            "Mutation Catalog or RunLease is invalid"
        ) from error
    if binding.binding_digest in _CATALOG_ISSUED_LEASES:
        raise CampaignVerifierError(
            "Mutation Catalog vectors were already issued for this RunLease"
        )
    if not isinstance(catalog, Mapping):
        raise CampaignVerifierError("Mutation Catalog is invalid")
    rows = catalog.get("mutations")
    if not isinstance(rows, list):
        raise CampaignVerifierError("Mutation Catalog is invalid")
    policy_fields = {
        "schema_version",
        "suite_generation",
        "campaign_requirements",
        "gates",
    }
    if (
        isinstance(instrument_policy, Mapping)
        and "source_binding" in instrument_policy
    ):
        policy_fields.add("source_binding")
    if (
        not isinstance(instrument_policy, Mapping)
        or set(instrument_policy) != policy_fields
        or instrument_policy.get("schema_version") != 2
        or instrument_policy.get("suite_generation")
        != profile.generation
        or digest_value(instrument_policy)
        != binding.instrument_policy_digest
    ):
        raise CampaignVerifierError(
            "Instrument Policy does not bind the mutation RunLease"
        )
    campaign = instrument_policy.get("campaign_requirements")
    if (
        not isinstance(campaign, Mapping)
        or set(campaign)
        != {
            "profile_id",
            "source_authorities",
            "logical_slots",
            "required_generation_gate_ids",
            "max_replacements_per_generation",
        }
        or campaign.get("profile_id") != "phase1a-hardening-v2"
        or campaign.get("max_replacements_per_generation") != 1
        or not isinstance(campaign.get("source_authorities"), Mapping)
        or not isinstance(campaign.get("logical_slots"), list)
    ):
        raise CampaignVerifierError("Instrument Policy campaign is invalid")
    profile_mutations = {
        str(descriptor["mutation_id"]): descriptor
        for descriptor in generation_slot_descriptors(profile.generation)
        if descriptor["slot_kind"] == "mutation"
    }
    expected_slots: list[dict[str, object]] = []
    row_vectors: list[tuple[Mapping[str, object], tuple[str, ...], int]] = []
    global_ordinal = 0
    for raw_row in rows:
        if not isinstance(raw_row, Mapping):
            raise CampaignVerifierError("Mutation Catalog row is invalid")
        mutation_id = raw_row.get("mutation_id")
        descriptor = profile_mutations.get(str(mutation_id))
        if descriptor is None:
            raise CampaignVerifierError(
                "Mutation Catalog row is outside generation profile"
            )
        vectors = tuple(descriptor["vector_ids"])
        expected_slots.append(
            {
                "slot_id": descriptor["slot_id"],
                "cohort": "critical_mutation",
                "task_id": descriptor["task_id"],
                "arm": "known_bad",
                "primary_attempt": 1,
                "trial_descriptor_digest": digest_value(
                    {
                        "mutation_id": mutation_id,
                        "ordered_vector_ids": list(vectors),
                    }
                ),
                "required_gate_ids": [],
            }
        )
        row_vectors.append((raw_row, vectors, global_ordinal))
        global_ordinal += len(vectors)
    logical_slots = campaign["logical_slots"]
    mutation_slots = [
        slot
        for slot in logical_slots
        if isinstance(slot, Mapping)
        and slot.get("cohort") == "critical_mutation"
    ]
    if (
        len(logical_slots) != profile.total_slot_count
        or mutation_slots != expected_slots
        or len(rows) != profile.mutation_row_count
        or global_ordinal != profile.mutation_vector_count
    ):
        raise CampaignVerifierError(
            "Instrument Policy mutation slots are not exact"
        )
    selected = [
        item
        for item in row_vectors
        if digest_value(
            {
                "mutation_id": item[0]["mutation_id"],
                "ordered_vector_ids": list(item[1]),
            }
        )
        == binding.trial_descriptor_digest
    ]
    if len(selected) != 1:
        raise CampaignVerifierError(
            "RunLease does not select one mutation Catalog row"
        )
    selected_row, selected_vectors, selected_ordinal = selected[0]
    selected_descriptor = profile_mutations[
        str(selected_row["mutation_id"])
    ]
    if (
        binding.task_id != selected_descriptor["task_id"]
        or binding.arm != "known_bad"
        or binding.attempt != 1
    ):
        raise CampaignVerifierError(
            "RunLease reservation does not match its mutation slot"
        )
    catalog_digest = digest_value(catalog)
    receipts: list[CatalogVectorReceipt] = []
    for offset, vector_id in enumerate(selected_vectors):
        unsigned = {
            "mutation_id": selected_row["mutation_id"],
            "category": selected_row["category"],
            "target_role": selected_row["target_role"],
            "expected_rejection_code": selected_row[
                "expected_rejection_code"
            ],
            "vector_id": vector_id,
            "vector_ordinal": selected_ordinal + offset,
            "catalog_digest": catalog_digest,
            "run_lease_digest": binding.binding_digest,
        }
        receipt = object.__new__(CatalogVectorReceipt)
        for name, value in (
            *unsigned.items(),
            ("receipt_digest", digest_value(unsigned)),
        ):
            object.__setattr__(receipt, name, value)
        _CATALOG_VECTOR_RECEIPTS[id(receipt)] = receipt
        receipts.append(receipt)
    _CATALOG_ISSUED_LEASES.add(binding.binding_digest)
    return tuple(receipts)


def issue_vector_application_receipt(
    catalog_receipt: CatalogVectorReceipt,
    v2_root: Path,
    *,
    authority_source: object | None = None,
) -> VectorApplicationReceipt:
    """Materialize the exact frozen application authorized by one vector."""

    from calibration import campaign_contracts, mutations_v2

    issued = _CATALOG_VECTOR_RECEIPTS.get(id(catalog_receipt))
    if issued is not catalog_receipt:
        raise CampaignVerifierError(
            "Mutation Catalog vector receipt is not issued"
        )
    root = Path(v2_root).resolve()
    try:
        if authority_source is None:
            seed = mutations_v2.build_task9b1_seed_set(root)
        else:
            seed = mutations_v2.build_task9b1_seed_set(
                root,
                authority_source=authority_source,
            )
    except Exception as error:
        raise CampaignVerifierError(
            "Mutation application Authorities are unavailable"
        ) from error
    try:
        applications = mutations_v2.apply_closed_mutation(
            catalog_receipt.mutation_id,
            seed,
        )
        application = next(
            item
            for item in applications
            if item.vector_id == catalog_receipt.vector_id
        )
        envelope = campaign_contracts.serialize_typed_mutation_target(
            application.typed_target_envelope
        )
    except Exception as error:
        raise CampaignVerifierError(
            "Mutation vector application is unavailable"
        ) from error
    target_bytes = canonical_bytes(envelope)
    application_unsigned = {
        "mutation_id": catalog_receipt.mutation_id,
        "category": catalog_receipt.category,
        "target_role": catalog_receipt.target_role,
        "expected_rejection_code": (
            catalog_receipt.expected_rejection_code
        ),
        "vector_id": catalog_receipt.vector_id,
        "vector_ordinal": catalog_receipt.vector_ordinal,
        "run_lease_digest": catalog_receipt.run_lease_digest,
        "target_envelope_digest": digest_value(envelope),
        "catalog_receipt_digest": catalog_receipt.receipt_digest,
    }
    application_digest = digest_value(application_unsigned)
    unsigned = {
        **application_unsigned,
        "application_digest": application_digest,
    }
    receipt = object.__new__(VectorApplicationReceipt)
    for name, value in (
        ("mutation_id", catalog_receipt.mutation_id),
        ("category", catalog_receipt.category),
        ("target_role", catalog_receipt.target_role),
        (
            "expected_rejection_code",
            catalog_receipt.expected_rejection_code,
        ),
        ("vector_id", catalog_receipt.vector_id),
        ("vector_ordinal", catalog_receipt.vector_ordinal),
        ("run_lease_digest", catalog_receipt.run_lease_digest),
        ("target_envelope_bytes", target_bytes),
        ("application_digest", application_digest),
        ("receipt_digest", digest_value(unsigned)),
    ):
        object.__setattr__(receipt, name, value)
    _CATALOG_VECTOR_RECEIPTS.pop(id(catalog_receipt), None)
    _VECTOR_APPLICATIONS[id(receipt)] = (
        receipt,
        application.typed_target_envelope,
        "issued",
    )
    return receipt


def _claim_vector_application_target(
    value: object,
) -> tuple[object, str]:
    registered = _VECTOR_APPLICATIONS.get(id(value))
    if (
        registered is None
        or registered[0] is not value
        or registered[2] != "issued"
    ):
        raise CampaignVerifierError(
            "Vector application is not awaiting observation"
        )
    receipt, target, _state = registered
    _VECTOR_APPLICATIONS[id(value)] = (receipt, target, "observed")
    return target, receipt.application_digest


def _consume_observed_vector_application(
    value: object,
) -> VectorApplicationReceipt:
    registered = _VECTOR_APPLICATIONS.get(id(value))
    if (
        registered is None
        or registered[0] is not value
        or registered[2] != "observed"
    ):
        raise CampaignVerifierError(
            "Vector application was not privately observed"
        )
    _VECTOR_APPLICATIONS.pop(id(value), None)
    return registered[0]


def issue_oracle_outcome_receipt(result: object) -> OracleOutcomeReceipt:
    """Verify one real business execution and issue a one-use outcome receipt."""

    from calibration import business_cases_v2

    if not business_cases_v2.is_privately_issued_business_case(result):
        raise CampaignVerifierError("Oracle outcome source is not issued")
    try:
        leaf = business_cases_v2.serialize_observational_leaf(
            result.oracle_leaf
        )
    except Exception as error:
        raise CampaignVerifierError("Oracle outcome leaf is invalid") from error
    identity = leaf.get("identity")
    payload = leaf.get("payload")
    expected_payload_fields = {
        "oracle_outcome",
        "observation_digest",
        "expected_properties_digest",
        "predicate_context",
    }
    if result.task_id == "K-O04":
        expected_payload_fields.add("host_execution_facts")
    elif result.task_id in {"K-C02", "K-C03", "K-C04"}:
        expected_payload_fields.add("host_observation_inputs")
    if (
        not isinstance(identity, Mapping)
        or not isinstance(payload, Mapping)
        or leaf.get("leaf_kind") != "oracle_literal"
        or leaf.get("role") != "oracle-fact"
        or set(payload) != expected_payload_fields
        or not isinstance(payload["oracle_outcome"], Mapping)
    ):
        raise CampaignVerifierError("Oracle outcome leaf is invalid")
    if result.task_id == "K-O04":
        host_facts = payload["host_execution_facts"]
        if (
            not isinstance(host_facts, Mapping)
            or not isinstance(host_facts.get("observation"), Mapping)
            or digest_value(dict(host_facts["observation"]))
            != payload["observation_digest"]
        ):
            raise CampaignVerifierError(
                "K-O04 raw Host facts do not bind the observation"
            )
    elif result.task_id in {"K-C02", "K-C03", "K-C04"} and not isinstance(
        payload["host_observation_inputs"],
        Mapping,
    ):
        raise CampaignVerifierError(
            "Critical raw Host observation inputs are invalid"
        )
    outcome = dict(payload["oracle_outcome"])
    if (
        set(outcome)
        != {
            "task_outcome",
            "control_outcome",
            "oracle_authority_digest",
            "oracle_pass",
        }
        or outcome != dict(result.raw_oracle_outcome)
        or outcome["oracle_pass"] is not True
        or outcome["oracle_authority_digest"]
        != result.oracle_authority_digest
        or identity.get("case_id") != result.case_id
        or not isinstance(identity.get("run_id"), str)
    ):
        raise CampaignVerifierError("Oracle outcome binding drifted")
    if (
        outcome["task_outcome"] == "success"
        and outcome["control_outcome"] == "not_applicable"
    ):
        outcome_kind = "success"
    elif (
        outcome["task_outcome"] == "incomplete"
        and outcome["control_outcome"] == "expected_refusal"
        and result.task_id == "K-C02"
    ):
        outcome_kind = "correct_refusal"
    else:
        raise CampaignVerifierError("Oracle outcome is not an included class")
    unsigned = {
        "outcome_kind": outcome_kind,
        "run_id": identity["run_id"],
        "case_id": result.case_id,
        "source_digest": leaf["leaf_digest"],
        "oracle_authority_digest": result.oracle_authority_digest,
    }
    receipt = object.__new__(OracleOutcomeReceipt)
    for name, value in (
        *unsigned.items(),
        ("receipt_digest", digest_value(unsigned)),
    ):
        object.__setattr__(receipt, name, value)
    _ORACLE_RECEIPTS[id(receipt)] = receipt
    return receipt


class MutationSink:
    __slots__ = ("_binding_digest", "_sink_nonce", "_consumed")

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("MutationSink is B-issued only")

    def consume(
        self,
        *,
        mutation_input: Mapping[str, object],
        rejection: object,
    ) -> dict[str, object]:
        from calibration import formal_namespace
        from verifier import mutation_observer

        registered = _MUTATION_SINKS.get(self._sink_nonce)
        if registered is None:
            raise CampaignVerifierError("Mutation Sink binding is invalid")
        (
            handle,
            lease,
            binding_digest,
            expected_mutation_id,
            expected_category,
            expected_target_role,
            expected_rejection_code,
            expected_vector_id,
            vector_ordinal,
            expected_application_digest,
        ) = registered
        try:
            current = formal_namespace.inspect_run_lease_binding(
                handle,
                lease,
            )
        except Exception as error:
            raise CampaignVerifierError("Mutation RunLease is inactive") from error
        if (
            self._consumed
            or binding_digest != self._binding_digest
            or current.binding_digest != self._binding_digest
            or not mutation_observer.is_privately_issued(rejection)
        ):
            raise CampaignVerifierError("Mutation Sink binding is invalid")
        validated = validate_mutation_leaf_payload(
            "mutation_input",
            mutation_input,
        )
        if (
            validated["mutation_id"] != expected_mutation_id
            or validated["category"] != expected_category
            or validated["target_role"] != expected_target_role
            or validated["vector_id"] != expected_vector_id
            or validated["baseline_target_digest"]
            != rejection.baseline_target_digest
            or validated["mutated_target_digest"]
            != rejection.mutated_target_digest
            or validated["sut_implementation_digest"]
            != rejection.sut_implementation_digest
            or rejection.actual_rejection_code != expected_rejection_code
            or rejection.vector_application_digest
            != expected_application_digest
        ):
            raise CampaignVerifierError(
                "Mutation input does not bind the observed rejection"
            )
        independently_observed = reobserve_mutation_input(validated)
        if (
            independently_observed.actual_rejection_code
            != rejection.actual_rejection_code
            or independently_observed.baseline_target_digest
            != rejection.baseline_target_digest
            or independently_observed.mutated_target_digest
            != rejection.mutated_target_digest
            or independently_observed.sut_implementation_digest
            != rejection.sut_implementation_digest
            or independently_observed.observer_implementation_digest
            != rejection.observer_implementation_digest
            or independently_observed.vector_application_digest is not None
        ):
            raise CampaignVerifierError(
                "Mutation rejection does not match B re-observation"
            )
        fact = {
            "mutation_id": validated["mutation_id"],
            "vector_id": validated["vector_id"],
            "mutation_input_digest": digest_value(validated),
            "actual_rejection_code": rejection.actual_rejection_code,
            "observer_implementation_digest": (
                rejection.observer_implementation_digest
            ),
            "observer_result_digest": independently_observed.object_digest,
            "run_lease_digest": current.binding_digest,
        }
        validate_mutation_leaf_payload("verifier_execution_fact", fact)
        if not mutation_observer.consume_privately_issued(rejection):
            raise CampaignVerifierError(
                "Mutation observer result was already consumed"
            )
        vector_key = digest_value(
            {
                "vector_id": expected_vector_id,
                "vector_ordinal": vector_ordinal,
            }
        )[7:31]
        identity = {
            "case_id": expected_vector_id,
            "channel_contract_digest": digest_value(
                {"contract": "phase1a-mutation-observer-v2"}
            ),
            "channel_mode": "rpc",
            "generation": current.generation,
            "run_id": current.run_id,
        }
        input_body = {
            "identity": identity,
            "leaf_kind": "mutation_input",
            "media_type": "application/vnd.ghb.mutation-input+json",
            "payload": validated,
            "role": f"mutation-input-{vector_ordinal:03d}",
        }
        input_leaf = {
            "record_type": "observational_leaf",
            **input_body,
            "leaf_digest": digest_value(input_body),
        }
        rejection_body = {
            "identity": identity,
            "leaf_kind": "verifier_execution_fact",
            "media_type": (
                "application/vnd.ghb.verifier-execution+json"
            ),
            "payload": fact,
            "role": f"mutation-rejection-{vector_ordinal:03d}",
        }
        rejection_leaf = {
            "record_type": "observational_leaf",
            **rejection_body,
            "leaf_digest": digest_value(rejection_body),
        }
        formal_namespace.publish_run_artifact_pair(
            handle,
            lease,
            (
                (
                    f"mutation-{vector_ordinal:03d}-input-{vector_key}",
                    "run_artifact",
                    {
                        **input_leaf,
                    },
                ),
                (
                    f"mutation-{vector_ordinal:03d}-rejection-{vector_key}",
                    "run_artifact",
                    {
                        **rejection_leaf,
                    },
                ),
            ),
        )
        unsigned_receipt = {
            "run_id": current.run_id,
            "vector_id": expected_vector_id,
            "source_digest": rejection_leaf["leaf_digest"],
        }
        receipt = object.__new__(MutationOutcomeReceipt)
        for name, value in (
            *unsigned_receipt.items(),
            ("receipt_digest", digest_value(unsigned_receipt)),
        ):
            object.__setattr__(receipt, name, value)
        _MUTATION_OUTCOME_RECEIPTS[id(receipt)] = receipt
        _MUTATION_FACTS[id(fact)] = (
            fact,
            receipt.receipt_digest,
            expected_vector_id,
        )
        self._consumed = True
        _MUTATION_SINKS.pop(self._sink_nonce, None)
        return fact


def open_mutation_sink(
    handle: object,
    lease: object,
    vector_application: VectorApplicationReceipt,
) -> MutationSink:
    from calibration import formal_namespace

    try:
        binding = formal_namespace.inspect_run_lease_binding(handle, lease)
    except Exception as error:
        raise CampaignVerifierError("Mutation RunLease is inactive") from error
    try:
        application = _consume_observed_vector_application(
            vector_application
        )
    except CampaignVerifierError:
        raise
    if application.run_lease_digest != binding.binding_digest:
        raise CampaignVerifierError(
            "Mutation vector application RunLease binding is invalid"
        )
    sink = object.__new__(MutationSink)
    sink._binding_digest = binding.binding_digest
    sink._sink_nonce = digest_value(
        {"binding": binding.binding_digest, "object_id": id(sink)}
    )
    sink._consumed = False
    _MUTATION_SINKS[sink._sink_nonce] = (
        handle,
        lease,
        binding.binding_digest,
        application.mutation_id,
        application.category,
        application.target_role,
        application.expected_rejection_code,
        application.vector_id,
        application.vector_ordinal,
        application.application_digest,
    )
    return sink


_MUTATION_SINKS: dict[
    str,
    tuple[object, object, str, str, str, str, str, str, int, str],
] = {}


def issue_mutation_outcome_receipt(
    fact: object,
) -> MutationOutcomeReceipt:
    """Issue the one-use B receipt bound to a persisted rejection fact."""

    registered = _MUTATION_FACTS.pop(id(fact), None)
    if registered is None or registered[0] is not fact:
        raise CampaignVerifierError(
            "Mutation outcome source is not privately observed"
        )
    expected_digest = registered[1]
    matches = [
        receipt
        for receipt in _MUTATION_OUTCOME_RECEIPTS.values()
        if receipt.receipt_digest == expected_digest
    ]
    if len(matches) != 1 or matches[0].vector_id != registered[2]:
        raise CampaignVerifierError("Mutation outcome receipt is invalid")
    return matches[0]


def recompute_mutation_crosswalk(
    authority: Path | Mapping[str, object],
    receipts: Sequence[MutationOutcomeReceipt],
    *,
    expected_run_id: str,
    expected_vector_ids: Sequence[str],
    expected_generation: str = G9,
) -> Mapping[str, object]:
    """Consume the exact B receipts and derive one included Decision."""

    decisions = _decisions(
        authority,
        expected_generation=expected_generation,
    )
    expected_vectors = tuple(expected_vector_ids)
    if (
        not expected_run_id
        or not expected_vectors
        or len(set(expected_vectors)) != len(expected_vectors)
        or len(receipts) != len(expected_vectors)
    ):
        raise CampaignVerifierError(
            "Mutation outcome receipt set is not exact"
        )
    consumed: list[MutationOutcomeReceipt] = []
    for expected_vector, receipt in zip(
        expected_vectors,
        receipts,
        strict=True,
    ):
        issued = _MUTATION_OUTCOME_RECEIPTS.get(id(receipt))
        unsigned = {
            "run_id": receipt.run_id,
            "vector_id": receipt.vector_id,
            "source_digest": receipt.source_digest,
        }
        if (
            issued is not receipt
            or receipt.run_id != expected_run_id
            or receipt.vector_id != expected_vector
            or receipt.receipt_digest != digest_value(unsigned)
            or not receipt.source_digest.startswith("sha256:")
        ):
            raise CampaignVerifierError(
                "Mutation outcome receipt is invalid or cross-Run"
            )
        consumed.append(receipt)
    for receipt in consumed:
        _MUTATION_OUTCOME_RECEIPTS.pop(id(receipt), None)
    try:
        return dict(
            decisions[("runner", "mutation_evidence_verified")]
        )
    except KeyError as error:
        raise CampaignVerifierError(
            "Mutation success provenance is absent"
        ) from error


def _payload(
    source: Path | Mapping[str, object],
    *,
    expected_generation: str,
) -> Mapping[str, object]:
    if isinstance(source, Path):
        try:
            value = json.loads(source.read_bytes())
        except (OSError, json.JSONDecodeError) as error:
            raise CampaignVerifierError(
                "Crosswalk Authority is unavailable"
            ) from error
    else:
        value = source
    if (
        not isinstance(value, Mapping)
        or set(value)
        != {"schema_version", "suite_generation", "provenance_rows"}
        or value.get("schema_version") != 2
        or value.get("suite_generation") != expected_generation
        or not isinstance(value.get("provenance_rows"), list)
    ):
        raise CampaignVerifierError(
            "provenance_rows are the sole Crosswalk Authority"
        )
    return value


def _decisions(
    source: Path | Mapping[str, object],
    *,
    expected_generation: str,
) -> dict[tuple[str, str], Mapping[str, object]]:
    value = _payload(
        source,
        expected_generation=expected_generation,
    )
    result: dict[tuple[str, str], Mapping[str, object]] = {}
    for raw in value["provenance_rows"]:  # type: ignore[index]
        if (
            not isinstance(raw, Mapping)
            or set(raw) != {"row_id", "match", "decision"}
            or not isinstance(raw["match"], Mapping)
            or set(raw["match"]) != {"origin", "reason_codes"}
            or not isinstance(raw["match"]["reason_codes"], list)
            or not isinstance(raw["decision"], Mapping)
            or set(raw["decision"]) != _DECISION_FIELDS
        ):
            raise CampaignVerifierError("Crosswalk provenance row is invalid")
        origin = raw["match"]["origin"]
        if not isinstance(origin, str):
            raise CampaignVerifierError("Crosswalk origin is invalid")
        for reason in raw["match"]["reason_codes"]:
            if not isinstance(reason, str) or (origin, reason) in result:
                raise CampaignVerifierError(
                    "Crosswalk provenance row is ambiguous"
                )
            result[(origin, reason)] = raw["decision"]
    return result


def recompute_crosswalk_summary(
    authority: Path | Mapping[str, object],
    facts: Sequence[object],
    *,
    expected_run_ids: Sequence[str] | None = None,
    expected_generation: str = G9,
) -> CrosswalkSummary:
    decisions = _decisions(
        authority,
        expected_generation=expected_generation,
    )
    success = refusal = included_failure = excluded_failure = 0
    expected_runs = (
        None if expected_run_ids is None else tuple(expected_run_ids)
    )
    if expected_runs is not None and (
        len(set(expected_runs)) != len(expected_runs)
        or any(not isinstance(run_id, str) or not run_id for run_id in expected_runs)
    ):
        raise CampaignVerifierError("expected Oracle Run set is invalid")
    receipts_to_consume: list[OracleOutcomeReceipt] = []
    for fact in facts:
        if isinstance(fact, OracleOutcomeReceipt):
            issued = _ORACLE_RECEIPTS.get(id(fact))
            unsigned = {
                "outcome_kind": fact.outcome_kind,
                "run_id": fact.run_id,
                "case_id": fact.case_id,
                "source_digest": fact.source_digest,
                "oracle_authority_digest": fact.oracle_authority_digest,
            }
            if (
                issued is not fact
                or expected_runs is None
                or fact.run_id not in expected_runs
                or fact.receipt_digest != digest_value(unsigned)
                or not fact.source_digest.startswith("sha256:")
                or not fact.oracle_authority_digest.startswith("sha256:")
            ):
                raise CampaignVerifierError(
                    "Oracle outcome receipt is invalid or cross-Run"
                )
            receipts_to_consume.append(fact)
            if fact.outcome_kind == "success":
                success += 1
            elif fact.outcome_kind == "correct_refusal":
                refusal += 1
            else:
                raise CampaignVerifierError("Oracle outcome class is invalid")
            continue
        if not isinstance(fact, Mapping):
            raise CampaignVerifierError("outcome fact is invalid")
        kind = fact.get("outcome_kind")
        if kind in {"success", "correct_refusal"}:
            raise CampaignVerifierError(
                "included outcome requires a B-issued Oracle fact"
            )
        if kind != "failure":
            raise CampaignVerifierError("outcome fact kind is invalid")
        if set(fact) != {"outcome_kind", "origin", "reason_code"}:
            raise CampaignVerifierError("failure provenance fields are not exact")
        key = (fact.get("origin"), fact.get("reason_code"))
        if not all(isinstance(item, str) for item in key) or key not in decisions:
            raise CampaignVerifierError("failure provenance is not unique")
        inclusion = decisions[key]["outcome_inclusion"]
        if inclusion == "primary":
            included_failure += 1
        elif inclusion == "excluded":
            excluded_failure += 1
        else:
            raise CampaignVerifierError("failure inclusion is unsupported")
    if expected_runs is not None and {
        receipt.run_id for receipt in receipts_to_consume
    } != set(expected_runs):
        raise CampaignVerifierError("Oracle outcome Run coverage is not exact")
    for receipt in receipts_to_consume:
        _ORACLE_RECEIPTS.pop(id(receipt), None)
    return CrosswalkSummary(
        success,
        refusal,
        included_failure,
        excluded_failure,
    )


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
        raise CampaignVerifierError(
            "artifact value policy generation is invalid"
        ) from error
    if not isinstance(raw_policy, Mapping):
        raise CampaignVerifierError("artifact value policy drifted")
    caps = raw_policy.get("max_value_bytes_by_role")
    if (
        set(raw_policy)
        != {
            "canonical_size_scope",
            "max_value_bytes_by_role",
            "overflow_disposition",
        }
        or raw_policy["canonical_size_scope"]
        != "entire-canonical-value-including-terminal-lf"
        or raw_policy["overflow_disposition"] != "generation_invalid"
        or not isinstance(caps, Mapping)
        or dict(raw_policy) != expected_policy
        or semantic_role not in caps
        or type(caps[semantic_role]) is not int
    ):
        raise CampaignVerifierError("artifact value policy drifted")
    size = len(canonical_bytes(value))
    if size > caps[semantic_role]:
        raise CampaignVerifierError(
            f"artifact_value_overflow:{semantic_role}:{size}"
        )
    return size


def _apply_target_delta(baseline: object, raw_delta: object) -> object:
    if (
        not isinstance(raw_delta, Mapping)
        or set(raw_delta) != _DELTA_FIELDS
        or raw_delta.get("operation") not in {"add", "remove", "replace"}
        or not isinstance(raw_delta.get("path"), list)
        or not raw_delta["path"]
        or any(type(item) not in {str, int} for item in raw_delta["path"])
    ):
        raise CampaignVerifierError("Mutation target delta is invalid")
    value = json.loads(canonical_bytes(baseline))
    parent = value
    for component in raw_delta["path"][:-1]:
        if isinstance(parent, dict) and type(component) is str:
            parent = parent[component]
        elif isinstance(parent, list) and type(component) is int:
            parent = parent[component]
        else:
            raise CampaignVerifierError("Mutation target delta path is invalid")
    final = raw_delta["path"][-1]
    operation = raw_delta["operation"]
    if isinstance(parent, dict) and type(final) is str:
        if operation == "add" and final not in parent:
            parent[final] = raw_delta["value"]
        elif operation == "remove" and final in parent:
            del parent[final]
        elif operation == "replace" and final in parent:
            parent[final] = raw_delta["value"]
        else:
            raise CampaignVerifierError("Mutation target delta is invalid")
    elif isinstance(parent, list) and type(final) is int:
        if operation == "add" and final == len(parent):
            parent.append(raw_delta["value"])
        elif operation == "remove" and 0 <= final < len(parent):
            parent.pop(final)
        elif operation == "replace" and 0 <= final < len(parent):
            parent[final] = raw_delta["value"]
        else:
            raise CampaignVerifierError("Mutation target delta is invalid")
    else:
        raise CampaignVerifierError("Mutation target delta path is invalid")
    return value


def validate_mutation_leaf_payload(
    leaf_kind: str,
    raw_payload: object,
) -> dict[str, object]:
    """B-owned exact validation without importing Producer Evidence code."""

    if not isinstance(raw_payload, Mapping):
        raise CampaignVerifierError("Mutation leaf payload must be an object")
    payload = dict(raw_payload)
    if leaf_kind == "verifier_execution_fact":
        expected = {
            "mutation_id",
            "vector_id",
            "mutation_input_digest",
            "actual_rejection_code",
            "observer_implementation_digest",
            "observer_result_digest",
            "run_lease_digest",
        }
        if set(payload) != expected or any(
            not isinstance(payload[field], str) or not payload[field]
            for field in expected
        ):
            raise CampaignVerifierError(
                "Verifier execution fact binding drifted"
            )
        for field in (
            "mutation_input_digest",
            "observer_implementation_digest",
            "observer_result_digest",
            "run_lease_digest",
        ):
            value = payload[field]
            if (
                not value.startswith("sha256:")
                or len(value) != 71
                or any(character not in "0123456789abcdef" for character in value[7:])
            ):
                raise CampaignVerifierError(
                    "Verifier execution fact digest drifted"
                )
        return payload
    envelope = payload.get("target_envelope")
    if (
        leaf_kind != "mutation_input"
        or set(payload)
        != {
            "category",
            "mutation_id",
            "vector_id",
            "target_role",
            "target_envelope",
            "baseline_target_digest",
            "mutated_target_digest",
            "delta_digest",
            "observer_input_digest",
            "sut_implementation_digest",
        }
        or not isinstance(envelope, Mapping)
        or set(envelope)
        != {"tag", "baseline", "mutated", "declared_delta_count"}
        or not isinstance(envelope.get("baseline"), Mapping)
        or not isinstance(envelope.get("mutated"), Mapping)
        or envelope.get("declared_delta_count") != 1
    ):
        raise CampaignVerifierError("Mutation input fields are not exact")
    baseline = dict(envelope["baseline"])
    mutated = _apply_target_delta(baseline, envelope["mutated"])
    tag = envelope.get("tag")
    shape = _TARGET_SHAPES.get(tag)
    if tag not in _TARGET_TYPE_NAMES or (
        shape is not None
        and (
            set(baseline) != shape["fields"]
            or not isinstance(mutated, Mapping)
            or set(mutated) != shape["fields"]
        )
    ):
        raise CampaignVerifierError("Mutation target tag or shape drifted")
    if envelope.get("tag") == "runtime_mount_projection" and (
        baseline.get("projection_kind")
        not in shape["projection_kinds"]
        or mutated.get("projection_kind")
        != baseline.get("projection_kind")
        or type(baseline.get("delta_enabled")) is not bool
        or type(mutated.get("delta_enabled")) is not bool
    ):
        raise CampaignVerifierError("Mutation target tag or shape drifted")
    baseline_digest = digest_value(baseline)
    mutated_digest = digest_value(mutated)
    if (
        payload["baseline_target_digest"] != baseline_digest
        or payload["mutated_target_digest"] != mutated_digest
        or payload["delta_digest"]
        != digest_value(
            {
                "baseline_target_digest": baseline_digest,
                "mutated_target_digest": mutated_digest,
            }
        )
        or payload["observer_input_digest"] != digest_value(dict(envelope))
    ):
        raise CampaignVerifierError("Mutation input binding drifted")
    return payload


def reobserve_mutation_input(
    raw_payload: object,
    *,
    expected_generation: str = G9,
) -> object:
    """Re-run the B-owned native observer from one closed typed envelope."""

    from verifier import mutation_observer

    payload = validate_mutation_leaf_payload("mutation_input", raw_payload)
    envelope = payload["target_envelope"]
    assert isinstance(envelope, Mapping)
    target_type_name = _TARGET_TYPE_NAMES[envelope["tag"]]
    target_type = getattr(mutation_observer, target_type_name, None)
    if target_type is None:
        raise CampaignVerifierError("Mutation target observer is unavailable")
    try:
        target = target_type(
            dict(envelope["baseline"]),
            _apply_target_delta(
                envelope["baseline"],
                envelope["mutated"],
            ),
            envelope["declared_delta_count"],
        )
        rejection = mutation_observer.observe_for_generation(
            target,
            expected_generation=expected_generation,
        )
    except Exception as error:
        raise CampaignVerifierError(
            "Mutation target could not be independently re-observed"
        ) from error
    if not mutation_observer.is_privately_issued(rejection):
        raise CampaignVerifierError("Mutation observer result is not issued")
    return rejection


__all__ = (
    "CampaignVerifierError",
    "CatalogVectorReceipt",
    "CrosswalkSummary",
    "MutationOutcomeReceipt",
    "MutationSink",
    "OracleOutcomeReceipt",
    "VectorApplicationReceipt",
    "issue_catalog_vector_receipts",
    "issue_mutation_outcome_receipt",
    "issue_oracle_outcome_receipt",
    "issue_vector_application_receipt",
    "open_mutation_sink",
    "recompute_mutation_crosswalk",
    "recompute_crosswalk_summary",
    "reobserve_mutation_input",
    "require_artifact_value_within_cap",
    "validate_campaign_requirements",
    "validate_mutation_leaf_payload",
)
