"""Production executor for the 50-slot Phase 1A mutation campaign."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from calibration import (
    campaign_contracts,
    formal_namespace,
    preflight_v2,
)
from calibration.authority_source_v2 import AuthoritySource
from calibration.generation_execution_profile_v2 import (
    G9,
    GenerationExecutionProfile,
    profile_for_generation,
)
from shared.canonical import digest_value
from verifier import campaign_contracts_b, mutation_observer


class MutationCampaignExecutionError(ValueError):
    """A mutation slot cannot be executed from its frozen Authorities."""


@dataclass(frozen=True, slots=True)
class MutationVectorExecution:
    vector_id: str
    vector_ordinal: int
    baseline_target_digest: str
    mutated_target_digest: str
    mutation_input_digest: str
    rejection_fact_digest: str


@dataclass(frozen=True, slots=True)
class MutationSlotExecution:
    run_id: str
    mutation_id: str
    vectors: tuple[MutationVectorExecution, ...]
    crosswalk_entry: formal_namespace.PublishedFormalEntry
    run_index_digest: str
    sealed: bool


@dataclass(frozen=True, slots=True)
class MutationCampaignExecution:
    slots: tuple[MutationSlotExecution, ...]
    slot_count: int
    vector_count: int
    run_index_digests: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MutationCampaignPlan:
    slot_count: int
    vector_count: int
    ordered_mutation_ids: tuple[str, ...]


def _require_slot(
    slot: object,
    binding: object,
) -> preflight_v2.LogicalSlot:
    if (
        not isinstance(slot, preflight_v2.LogicalSlot)
        or slot.cohort != "critical_mutation"
        or slot.mutation_id is None
        or not slot.vector_ids
        or slot.arm != "known_bad"
        or binding.task_id != slot.task_id
        or binding.arm != slot.arm
        or binding.attempt != 1
        or binding.trial_descriptor_digest
        != slot.trial_descriptor_digest
    ):
        raise MutationCampaignExecutionError(
            "RunLease does not bind the critical mutation LogicalSlot"
        )
    return slot


def execute_mutation_slot(
    handle: formal_namespace.FormalRootHandle,
    lease: formal_namespace.RunLease,
    logical_slot: preflight_v2.LogicalSlot,
    *,
    instrument_policy: Mapping[str, object],
    mutation_catalog: Mapping[str, object],
    v2_root: Path,
    profile: GenerationExecutionProfile | None = None,
    authority_source: AuthoritySource | None = None,
) -> MutationSlotExecution:
    """Execute and seal one exact mutation row under its held RunLease."""

    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    try:
        binding = formal_namespace.inspect_run_lease_binding(handle, lease)
        slot = _require_slot(logical_slot, binding)
        catalog_receipts = (
            campaign_contracts_b.issue_catalog_vector_receipts(
                handle,
                lease,
                mutation_catalog,
                instrument_policy,
                expected_generation=selected_profile.generation,
            )
        )
    except Exception as error:
        raise MutationCampaignExecutionError(
            "Mutation slot Authorities are not valid"
        ) from error
    if (
        tuple(receipt.vector_id for receipt in catalog_receipts)
        != slot.vector_ids
        or {receipt.mutation_id for receipt in catalog_receipts}
        != {slot.mutation_id}
    ):
        raise MutationCampaignExecutionError(
            "Mutation vector receipts do not match the LogicalSlot"
        )

    vectors: list[MutationVectorExecution] = []
    outcome_receipts: list[
        campaign_contracts_b.MutationOutcomeReceipt
    ] = []
    for catalog_receipt in catalog_receipts:
        try:
            application = (
                campaign_contracts_b.issue_vector_application_receipt(
                    catalog_receipt,
                    v2_root,
                    authority_source=authority_source,
                )
            )
            rejection = mutation_observer.observe_for_generation(
                application,
                expected_generation=selected_profile.generation,
            )
            target_envelope = json.loads(
                application.target_envelope_bytes
            )
            mutation_input = campaign_contracts.mutation_input_payload(
                category=application.category,
                mutation_id=application.mutation_id,
                vector_id=application.vector_id,
                target_role=application.target_role,
                target_envelope=target_envelope,
                sut_implementation_digest=(
                    rejection.sut_implementation_digest
                ),
                target_task_id=(
                    application.target_task_id
                    if selected_profile.generation != G9
                    else None
                ),
            )
            sink = campaign_contracts_b.open_mutation_sink(
                handle,
                lease,
                application,
            )
            fact = sink.consume(
                mutation_input=mutation_input,
                rejection=rejection,
            )
            outcome_receipts.append(
                campaign_contracts_b.issue_mutation_outcome_receipt(fact)
            )
        except Exception as error:
            raise MutationCampaignExecutionError(
                f"Mutation vector failed: {catalog_receipt.vector_id}"
            ) from error
        vectors.append(
            MutationVectorExecution(
                vector_id=catalog_receipt.vector_id,
                vector_ordinal=catalog_receipt.vector_ordinal,
                baseline_target_digest=mutation_input[
                    "baseline_target_digest"
                ],
                mutated_target_digest=mutation_input[
                    "mutated_target_digest"
                ],
                mutation_input_digest=digest_value(mutation_input),
                rejection_fact_digest=digest_value(fact),
            )
        )

    try:
        crosswalk_authority = (
            v2_root / "trial-crosswalk.yaml"
            if authority_source is None
            else authority_source.load_crosswalk()
        )
        crosswalk_arguments = {
            "expected_run_id": binding.run_id,
            "expected_vector_ids": slot.vector_ids,
        }
        if authority_source is not None:
            crosswalk_arguments["expected_generation"] = (
                selected_profile.generation
            )
        decision = campaign_contracts_b.recompute_mutation_crosswalk(
            crosswalk_authority,
            outcome_receipts,
            **crosswalk_arguments,
        )
        crosswalk_entry = formal_namespace.publish_run_artifact(
            handle,
            lease,
            "trial-crosswalk",
            "crosswalk_decision",
            decision,
        )
        run_index = formal_namespace.seal_run(
            handle,
            lease,
            formal_namespace.RunValidity(
                execution_validity="valid",
                outcome_validity="valid",
                trajectory_evidence_validity="complete",
            ),
            "completed",
        )
    except Exception as error:
        raise MutationCampaignExecutionError(
            "Mutation Run could not be sealed"
        ) from error
    return MutationSlotExecution(
        run_id=binding.run_id,
        mutation_id=slot.mutation_id,
        vectors=tuple(vectors),
        crosswalk_entry=crosswalk_entry,
        run_index_digest=run_index.digest,
        sealed=True,
    )


def validate_mutation_campaign_plan(
    handle: formal_namespace.FormalRootHandle,
    planned_runs: Sequence[
        tuple[preflight_v2.LogicalSlot, formal_namespace.RunLease]
    ],
    *,
    instrument_policy: Mapping[str, object],
    mutation_catalog: Mapping[str, object],
    profile: GenerationExecutionProfile | None = None,
) -> MutationCampaignPlan:
    """Validate the exact 50/82 plan without publishing or consuming."""

    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    if (
        not isinstance(planned_runs, Sequence)
        or len(planned_runs) != selected_profile.mutation_row_count
        or any(
            not isinstance(item, tuple) or len(item) != 2
            for item in planned_runs
        )
    ):
        raise MutationCampaignExecutionError(
            "Mutation campaign Run count disagrees with its profile"
        )
    try:
        policy_slots = instrument_policy["campaign_requirements"][
            "logical_slots"
        ]
        catalog_rows = mutation_catalog["mutations"]
        expected_policy_ids = tuple(
            row["slot_id"].removeprefix("mutation-")
            for row in policy_slots
            if row["cohort"] == "critical_mutation"
        )
        expected_catalog_ids = tuple(
            row["mutation_id"] for row in catalog_rows
        )
        actual_ids = tuple(
            slot.mutation_id for slot, _lease in planned_runs
        )
        if (
            expected_policy_ids != expected_catalog_ids
            or actual_ids != expected_catalog_ids
        ):
            raise MutationCampaignExecutionError(
                "Mutation campaign Run order is not frozen"
            )
        for slot, lease in planned_runs:
            _require_slot(
                slot,
                formal_namespace.inspect_run_lease_binding(handle, lease),
            )
    except MutationCampaignExecutionError:
        raise
    except Exception as error:
        raise MutationCampaignExecutionError(
            "Mutation campaign preflight failed"
        ) from error
    vector_count = sum(
        len(slot.vector_ids) for slot, _lease in planned_runs
    )
    if vector_count != selected_profile.mutation_vector_count:
        raise MutationCampaignExecutionError(
            "Mutation campaign vector count disagrees with its profile"
        )
    return MutationCampaignPlan(
        slot_count=len(planned_runs),
        vector_count=vector_count,
        ordered_mutation_ids=actual_ids,
    )


def execute_mutation_campaign(
    handle: formal_namespace.FormalRootHandle,
    planned_runs: Sequence[
        tuple[preflight_v2.LogicalSlot, formal_namespace.RunLease]
    ],
    *,
    instrument_policy: Mapping[str, object],
    mutation_catalog: Mapping[str, object],
    v2_root: Path,
    profile: GenerationExecutionProfile | None = None,
    authority_source: AuthoritySource | None = None,
) -> MutationCampaignExecution:
    """Execute the exact ordered 50-slot/82-vector mutation campaign."""

    validate_mutation_campaign_plan(
        handle,
        planned_runs,
        instrument_policy=instrument_policy,
        mutation_catalog=mutation_catalog,
        profile=profile,
    )
    slots = tuple(
        execute_mutation_slot(
            handle,
            lease,
            slot,
            instrument_policy=instrument_policy,
            mutation_catalog=mutation_catalog,
            v2_root=v2_root,
            profile=profile,
            authority_source=authority_source,
        )
        for slot, lease in planned_runs
    )
    vector_count = sum(len(slot.vectors) for slot in slots)
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    if (
        vector_count != selected_profile.mutation_vector_count
        or len({slot.mutation_id for slot in slots})
        != selected_profile.mutation_row_count
    ):
        raise MutationCampaignExecutionError(
            "Mutation campaign execution disagrees with its profile"
        )
    return MutationCampaignExecution(
        slots=slots,
        slot_count=len(slots),
        vector_count=vector_count,
        run_index_digests=tuple(
            slot.run_index_digest for slot in slots
        ),
    )


__all__ = (
    "MutationCampaignExecution",
    "MutationCampaignExecutionError",
    "MutationCampaignPlan",
    "MutationSlotExecution",
    "MutationVectorExecution",
    "execute_mutation_campaign",
    "execute_mutation_slot",
    "validate_mutation_campaign_plan",
)
