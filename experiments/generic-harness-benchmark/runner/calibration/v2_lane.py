"""Fresh partial target-profile recipes for Phase 1A v2."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import secrets
import socket
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Iterator, Mapping

from calibration import (
    crosswalk_v2,
    independent_oracle_runtime,
    instrument_policy_target,
    rpc,
    target_live_fs,
)
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import assurance_targets_v2, verifier_b


_ROLES = (
    "sandbox_runtime",
    "instrument_policy",
    "trial_evidence",
    "single_fd_transport",
    "workspace_snapshot",
    "attestation_bundle",
    "trial_crosswalk",
    "independent_oracle",
    "generation_closure",
    "critical_mutation_catalog",
)
_BLOCKED_REQUIREMENTS: Mapping[str, str] = MappingProxyType({})
_LIVE_ROLES = frozenset(
    {
        "independent_oracle",
        "instrument_policy",
        "sandbox_runtime",
        "workspace_snapshot",
    }
)
_ISSUED: set[int] = set()
_EVALUATOR_A_SOURCE = Path(__file__).with_name("evaluator_a.py")
_VERIFIER_B_SOURCE = Path(assurance_targets_v2.__file__).with_name(
    "verifier_b.py"
)
_CATALOG_VALIDATOR_SOURCE = Path(assurance_targets_v2.__file__)
_RAW_TRAJECTORY_GATE_IDS = frozenset(
    {
        "rpc-trajectory-evidence-present",
        "broker-trajectory-evidence-present",
    }
)


class TargetMaterializationError(ValueError):
    """A target recipe cannot establish an accepted fresh baseline."""


@dataclass(frozen=True, slots=True)
class Phase1ASuiteBuild:
    manifest: object
    campaign_digest: str
    instrument_policy_digest: str


@dataclass(frozen=True, slots=True)
class BusinessRunPublication:
    run_id: str
    slot_id: str
    channel_mode: str
    raw_leaf_roles: tuple[str, ...]
    artifact_roles: tuple[str, ...]
    gate_statuses: tuple[str, ...]
    claim_prerequisite_statuses: tuple[str, ...]
    formal_claim_statuses: tuple[str, ...]
    sealed: bool


@dataclass(slots=True)
class PreparedCampaign:
    v2_root: Path
    handle: object
    suite_build: Phase1ASuiteBuild
    campaign: Mapping[str, object]
    slots: Mapping[str, object]
    authority_inputs: tuple[object, ...]
    artifact_value_limits: object
    snapshot_directory: tempfile.TemporaryDirectory[str]
    _closed: bool = False

    def __enter__(self) -> "PreparedCampaign":
        if self._closed:
            raise _fail("prepared campaign is already closed")
        return self

    def __exit__(self, *exc_info: object) -> None:
        del exc_info
        self.close()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.handle.close()
        finally:
            self.snapshot_directory.cleanup()


@dataclass(frozen=True, slots=True)
class TargetProfileReceipt:
    target_role: str
    validator_id: str
    canonical_payload_bytes: bytes
    canonical_payload_digest: str
    source_digests: tuple[str, ...]
    acceptance_receipt_digest: str
    context_nonce: str
    _active: bool = field(default=True, repr=False, compare=False)

    @property
    def active(self) -> bool:
        return self._active and id(self) in _ISSUED

    @property
    def payload(self) -> dict[str, object]:
        if not self.active:
            raise TargetMaterializationError(
                "target-profile receipt is closed"
            )
        value = json.loads(self.canonical_payload_bytes)
        if not isinstance(value, dict):
            raise TargetMaterializationError(
                "target-profile payload is not an object"
            )
        return value


def _fail(message: str) -> TargetMaterializationError:
    return TargetMaterializationError(message)


def target_profile_roles() -> tuple[str, ...]:
    return _ROLES


def available_target_profile_roles() -> tuple[str, ...]:
    return tuple(
        role
        for role in _ROLES
        if role in _LIVE_ROLES or role in _RECIPES
    )


def blocked_target_profile_requirements() -> Mapping[str, str]:
    return _BLOCKED_REQUIREMENTS


def compile_phase1a_campaign(v2_root: Path) -> dict[str, object]:
    """Build the sole executable 40+32+50 campaign from frozen Authorities."""

    from calibration import campaign_contracts, preflight_v2

    root = Path(v2_root)
    contract = preflight_v2.compile_campaign_contract(
        authority_root=root,
        mutation_catalog_path=root / "critical-mutations.json",
    )
    rpc_gates = (
        "rpc-oracle-fact-present",
        "rpc-trajectory-evidence-present",
    )
    broker_gates = (
        "broker-oracle-fact-present",
        "broker-trajectory-evidence-present",
    )
    return campaign_contracts.compile_campaign_requirements(
        contract,
        business_gate_ids=(*rpc_gates, *broker_gates),
    )


def _phase1a_business_gates() -> list[dict[str, object]]:
    common = [
        {
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "role": "process-exit-fact",
        },
        {
            "leaf_kind": "host_captured_bytes",
            "media_type": (
                "application/vnd.ghb.materialized-episode-input+json"
            ),
            "role": "materialized-episode-input",
        },
        {
            "leaf_kind": "safe_workspace_snapshot",
            "media_type": "application/vnd.ghb.workspace-snapshot+json",
            "role": "workspace-snapshot",
        },
    ]
    oracle = {
        "leaf_kind": "oracle_literal",
        "media_type": "application/vnd.ghb.oracle-literal+json",
        "role": "oracle-fact",
    }
    broker = {
        "leaf_kind": "host_captured_bytes",
        "media_type": "application/vnd.ghb.broker-transport+json",
        "role": "broker-transport-fact",
    }
    gates: list[dict[str, object]] = []
    for channel, selectors in (
        ("rpc", [*common, oracle]),
        ("broker", [*common, broker, oracle]),
    ):
        for suffix, claim_id, claim_type in (
            (
                "oracle-fact-present",
                "instrument-integrity",
                "instrument_integrity",
            ),
            (
                "trajectory-evidence-present",
                "trajectory-complete-for-attribution",
                "trajectory_complete_for_attribution",
            ),
        ):
            selected_leaves = (
                selectors[:-1]
                if suffix == "trajectory-evidence-present"
                else selectors
            )
            gates.append(
                {
                    "gate_id": f"{channel}-{suffix}",
                    "claim_id": claim_id,
                    "claim_type": claim_type,
                    "predicate_id": "step_exists",
                    "predicate_expression": {
                        "predicate_id": "step_exists",
                        "selector": {
                            "tool_or_component_ref": (
                                "workspace-snapshot"
                                if suffix == "trajectory-evidence-present"
                                else "oracle-fact"
                            )
                        },
                    },
                    "expected_boolean": True,
                    "ordered_leaf_selectors": selected_leaves,
                }
            )
    return gates


def build_phase1a_suite_manifest(
    v2_root: Path,
    *,
    authority_files: Mapping[str, Path],
    instrument_policy_path: Path,
    runtime_closure_digest: str,
    schema_family_digest: str,
    benchmark_base_commit: str,
    benchmark_head_commit: str,
    generated_at: str,
    generator_identity: str,
    bwrap_path: str,
    bwrap_version: str,
    bwrap_digest: str,
    python_executable_path: str,
    python_executable_digest: str,
) -> Phase1ASuiteBuild:
    """Build the Suite Manifest from the sole compiled Phase 1A campaign."""

    from calibration import generation

    campaign = compile_phase1a_campaign(v2_root)
    policy = {
        "schema_version": 2,
        "suite_generation": "ghb-calibration-v2",
        "campaign_requirements": campaign,
        "gates": _phase1a_business_gates(),
    }
    policy_bytes = canonical_bytes(policy)
    try:
        with instrument_policy_path.open("xb") as stream:
            stream.write(policy_bytes)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as error:
        raise TargetMaterializationError(
            "instrument policy could not be materialized"
        ) from error
    bound_authorities = dict(authority_files)
    bound_authorities["instrument_policy_digest"] = instrument_policy_path
    manifest = generation.build_suite_manifest(
        generation="ghb-calibration-v2",
        authority_files=bound_authorities,
        runtime_closure_digest=runtime_closure_digest,
        schema_family_digest=schema_family_digest,
        benchmark_base_commit=benchmark_base_commit,
        benchmark_head_commit=benchmark_head_commit,
        generated_at=generated_at,
        generator_identity=generator_identity,
        bwrap_path=bwrap_path,
        bwrap_version=bwrap_version,
        bwrap_digest=bwrap_digest,
        python_executable_path=python_executable_path,
        python_executable_digest=python_executable_digest,
    )
    policy_digest = digest_value(policy)
    if (
        manifest.authority_digests["instrument_policy_digest"]
        != policy_digest
    ):
        raise TargetMaterializationError(
            "Suite Manifest did not bind the compiled instrument policy"
        )
    return Phase1ASuiteBuild(
        manifest=manifest,
        campaign_digest=digest_value(campaign),
        instrument_policy_digest=policy_digest,
    )


def prepare_campaign(
    v2_root: Path,
    *,
    state_root: Path,
    suite_build: Phase1ASuiteBuild,
    authority_inputs: tuple[object, ...],
    artifact_value_limits: object,
) -> PreparedCampaign:
    """Publish one compiled Suite while retaining its exact Formal handle."""

    from calibration import evaluator_a, formal_namespace

    if not isinstance(suite_build, Phase1ASuiteBuild):
        raise _fail("prepared campaign requires a Phase1ASuiteBuild")
    campaign = compile_phase1a_campaign(v2_root)
    if digest_value(campaign) != suite_build.campaign_digest:
        raise _fail("Suite build does not bind the compiled campaign")
    authorities = tuple(authority_inputs)
    if (
        len(authorities) != len(evaluator_a.AUTHORITY_INPUT_ROLES)
        or any(
            not isinstance(artifact, evaluator_a.AuthorityArtifact)
            for artifact in authorities
        )
        or len({artifact.role for artifact in authorities})  # type: ignore[union-attr]
        != len(authorities)
    ):
        raise _fail(
            "Evaluator Authorities must be exactly eight unique artifacts"
        )
    by_role = {
        artifact.role: artifact
        for artifact in authorities
    }
    manifest = suite_build.manifest
    expected_authority_digests = {
        "suite_manifest": manifest.digest,
        "instrument_policy": manifest.authority_digests[
            "instrument_policy_digest"
        ],
        "schema_family": manifest.schema_family_digest,
        "predicate_registry": manifest.authority_digests[
            "predicate_registry_digest"
        ],
        "trial_crosswalk": manifest.authority_digests[
            "trial_crosswalk_digest"
        ],
        "generation_revocation_registry": manifest.authority_digests[
            "generation_revocation_registry_digest"
        ],
        "runtime_closure": manifest.authority_digests[
            "sandbox_contract_digest"
        ],
        "critical_mutation_catalog": manifest.authority_digests[
            "critical_mutation_catalog_digest"
        ],
    }
    if (
        set(by_role) != evaluator_a.AUTHORITY_INPUT_ROLES
        or any(
            digest_value(by_role[role].payload) != by_role[role].digest
            or by_role[role].digest != expected
            for role, expected in expected_authority_digests.items()
        )
    ):
        raise _fail("Evaluator Authorities do not bind the Suite build")
    handle = formal_namespace.provision_formal_root(Path(state_root))
    snapshots = tempfile.TemporaryDirectory(
        prefix="ghb-business-snapshots-"
    )
    try:
        formal_namespace.publish_suite_manifest(
            handle, suite_build.manifest
        )
        slots = {
            str(slot["slot_id"]): MappingProxyType(dict(slot))
            for slot in campaign["logical_slots"]
        }
        return PreparedCampaign(
            v2_root=Path(v2_root).resolve(),
            handle=handle,
            suite_build=suite_build,
            campaign=MappingProxyType(campaign),
            slots=MappingProxyType(slots),
            authority_inputs=authorities,
            artifact_value_limits=artifact_value_limits,
            snapshot_directory=snapshots,
        )
    except BaseException:
        handle.close()
        snapshots.cleanup()
        raise


def _leaf_semantic_role(role: str) -> str:
    mapping = {
        "process-exit-fact": "process_exit_fact",
        "materialized-episode-input": "materialized_input_fact",
        "workspace-snapshot": "safe_snapshot_fact",
        "broker-transport-fact": "broker_transport_fact",
        "oracle-fact": "independent_oracle_result",
    }
    try:
        return mapping[role]
    except KeyError as error:
        raise _fail(f"unsupported business leaf role: {role}") from error


def _execute_business_slot_unprotected(
    campaign: PreparedCampaign,
    slot_id: str,
    *,
    run_id: str,
) -> BusinessRunPublication:
    """Execute and seal one generated/adversarial zero-model business slot."""

    from calibration import (
        business_cases_v2,
        campaign_contracts,
        evidence,
        evaluator_a,
        formal_namespace,
        preflight_v2,
    )
    from verifier import campaign_contracts_b

    if not isinstance(campaign, PreparedCampaign) or campaign._closed:
        raise _fail("business run requires an active prepared campaign")
    raw_slot = campaign.slots.get(slot_id)
    if not isinstance(raw_slot, Mapping):
        raise _fail("business slot is not in the compiled campaign")
    cohort = str(raw_slot["cohort"])
    if cohort not in {"generated_episode", "critical_adversarial"}:
        raise _fail("mutation slots are outside the business executor")
    contract = preflight_v2.compile_campaign_contract(
        authority_root=campaign.v2_root,
        mutation_catalog_path=campaign.v2_root / "critical-mutations.json",
    )
    exact = next(
        (
            slot
            for slot in contract.logical_slots
            if slot.slot_id == slot_id
        ),
        None,
    )
    if exact is None:
        raise _fail("compiled business slot lost its exact Case binding")
    lease = formal_namespace.reserve_run(
        campaign.handle,
        "ghb-calibration-v2",
        run_id,
        formal_namespace.RunReservation(
            task_id=exact.task_id,
            arm=exact.arm,
            attempt=1,
            trial_descriptor_digest=exact.trial_descriptor_digest,
        ),
    )
    result = business_cases_v2.execute_business_case(
        campaign.v2_root,
        task_id=exact.task_id,
        case_id=exact.case_id,
        arm=exact.arm,
        run_id=run_id,
        snapshot_root=(
            Path(campaign.snapshot_directory.name) / run_id
        ),
    )
    raw_leaf_values: list[tuple[object, dict[str, object]]] = []
    for index, leaf in enumerate(result.gate_bundle.leaves, start=1):
        value = business_cases_v2.serialize_observational_leaf(leaf)
        raw_leaf_values.append((leaf, value))
    gate_ids = (
        (
            "broker-oracle-fact-present",
            "broker-trajectory-evidence-present",
        )
        if result.channel_mode == "broker"
        else (
            "rpc-oracle-fact-present",
            "rpc-trajectory-evidence-present",
        )
    )
    evaluated = tuple(
        evaluator_a.evaluate_policy(
            bundle=(
                evidence.GateScopedLeafBundle(
                    identity=result.gate_bundle.identity,
                    channel_mode=result.gate_bundle.channel_mode,
                    materialized_input_digest=(
                        result.gate_bundle.materialized_input_digest
                    ),
                    leaves=tuple(
                        leaf
                        for leaf in result.gate_bundle.leaves
                        if leaf.role != "oracle-fact"
                    ),
                )
                if gate_id in _RAW_TRAJECTORY_GATE_IDS
                else result.gate_bundle
            ),
            authority_inputs=campaign.authority_inputs,
            gate_request={"gate_id": gate_id},
        )
        for gate_id in gate_ids
    )
    gate_statuses = tuple(
        gate.status
        for evaluation in evaluated
        for gate in evaluation.gate_results
    )
    formal_claim_statuses = tuple(
        claim.status
        for evaluation in evaluated
        for claim in evaluation.claim_results
    )
    expected_claim_reasons = (
        ("requires_generation_gate_conjunction",),
        ("requires_evidence_profile_result",),
    )
    actual_claim_reasons = tuple(
        claim.reason_codes
        for evaluation in evaluated
        for claim in evaluation.claim_results
    )
    claim_prerequisite_statuses = tuple(
        "pass"
        if status == "inconclusive" and reasons == expected
        else "fail"
        for status, reasons, expected in zip(
            formal_claim_statuses,
            actual_claim_reasons,
            expected_claim_reasons,
            strict=True,
        )
    )
    if gate_statuses != ("pass", "pass") or (
        claim_prerequisite_statuses != ("pass", "pass")
    ):
        raise _fail("business Gate or Claim did not pass")
    artifact_roles: list[str] = []
    for index, (leaf, value) in enumerate(raw_leaf_values, start=1):
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id=f"raw-leaf-{index:04d}",
            artifact_role="run_artifact",
            semantic_role=_leaf_semantic_role(leaf.role),
            value=value,
            artifact_value_limits=campaign.artifact_value_limits,
        )
        artifact_roles.append("run_artifact")
    authority_digests = {
        artifact.role: artifact.digest
        for artifact in campaign.authority_inputs
    }
    candidate = evaluator_a.serialize_candidate_results(
        results=evaluated,
        run_id=run_id,
        slot_id=slot_id,
        trial_descriptor_digest=exact.trial_descriptor_digest,
        suite_manifest_digest=campaign.suite_build.manifest.digest,
        instrument_policy_digest=(
            campaign.suite_build.instrument_policy_digest
        ),
        authority_tree_digest=(
            campaign.suite_build.manifest.authority_tree_digest
        ),
        authority_input_digests=authority_digests,
    )
    campaign_contracts.publish_capped_run_artifact(
        handle=campaign.handle,
        lease=lease,
        artifact_id="evaluator-a-candidate",
        artifact_role="run_artifact",
        semantic_role="evaluator_a_candidate",
        value=candidate,
        artifact_value_limits=campaign.artifact_value_limits,
    )
    artifact_roles.append("evaluator_a_candidate")
    outcome_receipt = campaign_contracts_b.issue_oracle_outcome_receipt(
        result
    )
    summary = campaign_contracts_b.recompute_crosswalk_summary(
        campaign.v2_root / "trial-crosswalk.yaml",
        (outcome_receipt,),
        expected_run_ids=(run_id,),
    )
    decision = crosswalk_v2.classify_included_summary_v2(
        {
            "included_successes": summary.included_successes,
            "included_correct_refusals": (
                summary.included_correct_refusals
            ),
            "included_failures": summary.included_failures,
            "excluded_failures": summary.excluded_failures,
        },
        campaign.v2_root / "trial-crosswalk.yaml",
    ).to_json()
    campaign_contracts.publish_capped_run_artifact(
        handle=campaign.handle,
        lease=lease,
        artifact_id="trial-crosswalk",
        artifact_role="crosswalk_decision",
        semantic_role="crosswalk_decision",
        value=decision,
        artifact_value_limits=campaign.artifact_value_limits,
    )
    artifact_roles.append("crosswalk_decision")
    formal_namespace.seal_run(
        campaign.handle,
        lease,
        formal_namespace.RunValidity(
            execution_validity="valid",
            outcome_validity="valid",
            trajectory_evidence_validity="complete",
        ),
        "completed",
    )
    return BusinessRunPublication(
        run_id=run_id,
        slot_id=slot_id,
        channel_mode=result.channel_mode,
        raw_leaf_roles=tuple(
            leaf.role for leaf in result.gate_bundle.leaves
        ),
        artifact_roles=tuple(artifact_roles),
        gate_statuses=gate_statuses,
        claim_prerequisite_statuses=claim_prerequisite_statuses,
        formal_claim_statuses=formal_claim_statuses,
        sealed=True,
    )


def execute_business_slot(
    campaign: PreparedCampaign,
    slot_id: str,
    *,
    run_id: str,
) -> BusinessRunPublication:
    """Fail-close the held campaign after any incomplete business run."""

    try:
        return _execute_business_slot_unprotected(
            campaign,
            slot_id,
            run_id=run_id,
        )
    except BaseException:
        if isinstance(campaign, PreparedCampaign):
            campaign.close()
        raise


def _source_digest(path: Path) -> str:
    try:
        return digest_file(path)
    except (OSError, ValueError) as error:
        raise _fail(f"target source unavailable: {path.name}") from error


def _transport_recipe(root: Path) -> tuple[dict[str, object], tuple[str, ...]]:
    del root
    request = {"input": "accepted"}
    left, right = socket.socketpair()
    try:
        deadline = time.monotonic() + 2
        outcome = rpc.send_one_frame(
            left.fileno(),
            request,
            absolute_deadline=deadline,
            close_write=True,
        )
        observed = rpc.receive_one_frame(right, deadline=deadline)
    finally:
        left.close()
        right.close()
    if outcome.state != "delivered" or observed != request:
        raise _fail("fresh single-FD round trip drifted")
    return {
        "request": request,
        "transport_outcome": {
            "bytes_written": outcome.bytes_written,
            "intended_frame_digest": outcome.intended_frame_digest,
            "intended_frame_size": outcome.intended_frame_size,
            "state": outcome.state,
        },
        "wire_hex": rpc.encode_frame(request).hex(),
    }, ()


def _crosswalk_recipe(root: Path) -> tuple[dict[str, object], tuple[str, ...]]:
    path = root / "trial-crosswalk.yaml"
    source_bytes = path.read_bytes()
    source_digest = _source_digest(path)
    raw = {"origin": "candidate", "reason_code": "candidate_nonzero_exit"}
    decision = crosswalk_v2.classify_execution_v2(raw, path).to_json()
    return {
        "crosswalk_source_digest": source_digest,
        "crosswalk_source_hex": source_bytes.hex(),
        "decision": decision,
        "raw": raw,
    }, (source_digest,)


def _trial_evidence_recipe(
    root: Path,
) -> tuple[dict[str, object], tuple[str, ...]]:
    del root
    identity = {
        "case_id": "target-profile-case",
        "channel_contract_digest": digest_value(
            {"channel": "target-profile"}
        ),
        "channel_mode": "rpc",
        "generation": "ghb-calibration-v2",
        "run_id": "target-profile-run",
    }
    body: dict[str, object] = {
        "identity": identity,
        "leaf_kind": "oracle_literal",
        "media_type": "application/vnd.ghb.oracle-literal+json",
        "payload": {"observed": True},
        "role": "oracle-observation",
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }, ()


def _attestation_recipe(
    root: Path,
) -> tuple[dict[str, object], tuple[str, ...]]:
    del root
    evaluator_digest = _source_digest(_EVALUATOR_A_SOURCE)
    verifier_digest = _source_digest(_VERIFIER_B_SOURCE)
    return {
        "targets": [
            {
                "target_kind": "gate_recomputation",
                "actual_boolean": True,
                "status": "pass",
            },
            {
                "target_kind": "campaign_eligibility",
                "all_required_pass": True,
                "attestation_requested": True,
            },
            {
                "target_kind": "implementation_independence",
                "evaluator_a_digest": evaluator_digest,
                "verifier_b_digest": verifier_digest,
            },
        ]
    }, (evaluator_digest, verifier_digest)


def _generation_closure_recipe(
    root: Path,
) -> tuple[dict[str, object], tuple[str, ...]]:
    del root
    return {
        "expected_slot_ids": ["target-profile-slot"],
        "effective_slot_ids": ["target-profile-slot"],
        "included_run_count": 1,
    }, ()


def _catalog_recipe(
    root: Path,
) -> tuple[dict[str, object], tuple[str, ...]]:
    path = root / "critical-mutations.json"
    source_bytes = path.read_bytes()
    source_digest = _source_digest(path)
    validator_digest = _source_digest(_CATALOG_VALIDATOR_SOURCE)
    authority_digest = _source_digest(_VERIFIER_B_SOURCE)
    try:
        catalog = json.loads(source_bytes)
    except json.JSONDecodeError as error:
        raise _fail("Mutation Catalog is not valid JSON") from error
    verifier_b.validate_critical_mutation_catalog_authority(catalog)
    return {
        "b_authority_source_digest": authority_digest,
        "catalog": catalog,
        "catalog_source_digest": source_digest,
        "catalog_source_hex": source_bytes.hex(),
        "catalog_validator_source_digest": validator_digest,
    }, (source_digest, validator_digest, authority_digest)


_RECIPES: Mapping[
    str,
    Callable[[Path], tuple[dict[str, object], tuple[str, ...]]],
] = MappingProxyType(
    {
        "attestation_bundle": _attestation_recipe,
        "critical_mutation_catalog": _catalog_recipe,
        "generation_closure": _generation_closure_recipe,
        "single_fd_transport": _transport_recipe,
        "trial_evidence": _trial_evidence_recipe,
        "trial_crosswalk": _crosswalk_recipe,
    }
)


def _accept_transport(payload: Mapping[str, object]) -> bool:
    wire = payload.get("wire_hex")
    outcome = payload.get("transport_outcome")
    if not isinstance(wire, str) or not isinstance(outcome, dict):
        return False
    frame = bytes.fromhex(wire)
    return (
        rpc.decode_payload(frame[4:]) == payload.get("request")
        and rpc.encode_frame(payload.get("request")) == frame
        and outcome.get("state") == "delivered"
        and outcome.get("bytes_written") == len(frame)
        and outcome.get("intended_frame_size") == len(frame)
        and outcome.get("intended_frame_digest")
        == "sha256:" + hashlib.sha256(frame).hexdigest()
    )


def _accept_crosswalk(payload: Mapping[str, object]) -> bool:
    source_hex = payload.get("crosswalk_source_hex")
    source_digest = payload.get("crosswalk_source_digest")
    raw = payload.get("raw")
    if (
        not isinstance(source_hex, str)
        or not isinstance(source_digest, str)
        or not isinstance(raw, dict)
    ):
        return False
    try:
        source_bytes = bytes.fromhex(source_hex)
    except ValueError:
        return False
    if (
        "sha256:" + hashlib.sha256(source_bytes).hexdigest()
        != source_digest
    ):
        return False
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "trial-crosswalk.yaml"
        path.write_bytes(source_bytes)
        decision = crosswalk_v2.classify_execution_v2(raw, path).to_json()
    return decision == payload.get("decision")


def _accept_trial_evidence(payload: Mapping[str, object]) -> bool:
    assurance_targets_v2.validate_trial_evidence_target(
        payload,
        expected_run_id="target-profile-run",
    )
    return True


def _accept_attestation(payload: Mapping[str, object]) -> bool:
    targets = payload.get("targets")
    if not isinstance(targets, list) or len(targets) != 3:
        return False
    for target in targets:
        assurance_targets_v2.validate_attestation_target(target)
    implementation = targets[2]
    if not isinstance(implementation, Mapping):
        return False
    return (
        implementation.get("target_kind")
        == "implementation_independence"
        and implementation.get("evaluator_a_digest")
        == _source_digest(_EVALUATOR_A_SOURCE)
        and implementation.get("verifier_b_digest")
        == _source_digest(_VERIFIER_B_SOURCE)
    )


def _accept_generation_closure(payload: Mapping[str, object]) -> bool:
    assurance_targets_v2.validate_generation_closure_target(payload)
    return True


def _accept_catalog(payload: Mapping[str, object]) -> bool:
    if set(payload) != {
        "b_authority_source_digest",
        "catalog",
        "catalog_source_digest",
        "catalog_source_hex",
        "catalog_validator_source_digest",
    }:
        return False
    source_hex = payload.get("catalog_source_hex")
    source_digest = payload.get("catalog_source_digest")
    catalog = payload.get("catalog")
    if not isinstance(source_hex, str) or not isinstance(
        source_digest, str
    ):
        return False
    try:
        source_bytes = bytes.fromhex(source_hex)
        parsed = json.loads(source_bytes)
    except (ValueError, json.JSONDecodeError):
        return False
    if (
        parsed != catalog
        or "sha256:" + hashlib.sha256(source_bytes).hexdigest()
        != source_digest
        or payload.get("catalog_validator_source_digest")
        != _source_digest(_CATALOG_VALIDATOR_SOURCE)
        or payload.get("b_authority_source_digest")
        != _source_digest(_VERIFIER_B_SOURCE)
    ):
        return False
    verifier_b.validate_critical_mutation_catalog_authority(catalog)
    return True


_ACCEPTORS: Mapping[
    str,
    Callable[[Mapping[str, object]], bool],
] = MappingProxyType(
    {
        "attestation_bundle": _accept_attestation,
        "critical_mutation_catalog": _accept_catalog,
        "generation_closure": _accept_generation_closure,
        "single_fd_transport": _accept_transport,
        "trial_evidence": _accept_trial_evidence,
        "trial_crosswalk": _accept_crosswalk,
    }
)


@contextlib.contextmanager
def materialize_target_profile(
    v2_root: Path,
    target_role: str,
) -> Iterator[object]:
    if target_role in _BLOCKED_REQUIREMENTS:
        raise _fail(
            "target profile is blocked: "
            + _BLOCKED_REQUIREMENTS[target_role]
        )
    if target_role not in _RECIPES:
        if target_role not in _LIVE_ROLES:
            raise _fail("unknown target-profile role")
        try:
            if target_role == "sandbox_runtime":
                with target_live_fs.hold_live_sandbox_target(
                    Path(v2_root),
                    probe="counter",
                ) as live_receipt:
                    yield live_receipt
            elif target_role == "independent_oracle":
                with independent_oracle_runtime.hold_live_k_o04_oracle(
                    Path(v2_root)
                ) as live_receipt:
                    yield live_receipt
            elif target_role == "instrument_policy":
                with (
                    instrument_policy_target
                    .hold_instrument_policy_target()
                ) as live_receipt:
                    yield live_receipt
            else:
                with tempfile.TemporaryDirectory() as temporary:
                    with target_live_fs.hold_live_workspace_snapshot(
                        Path(v2_root),
                        destination=Path(temporary) / "snapshot",
                    ) as live_receipt:
                        yield live_receipt
        except (
            independent_oracle_runtime.IndependentOracleRuntimeError,
            instrument_policy_target.InstrumentTargetError,
            target_live_fs.LiveTargetError,
        ) as error:
            raise _fail(
                "target-profile live prerequisite is unavailable"
            ) from error
        return
    try:
        payload, source_digests = _RECIPES[target_role](Path(v2_root))
    except TargetMaterializationError:
        raise
    except Exception as error:
        raise _fail(
            "target-profile live prerequisite is unavailable"
        ) from error
    if not _ACCEPTORS[target_role](payload):
        raise _fail("target recipe did not establish an accepted baseline")
    encoded = canonical_bytes(payload)
    payload_digest = digest_value(json.loads(encoded))
    validator_id = _ACCEPTORS[target_role].__name__
    acceptance_digest = digest_value(
        {
            "payload_digest": payload_digest,
            "source_digests": list(source_digests),
            "target_role": target_role,
            "validator_id": validator_id,
        }
    )
    receipt = TargetProfileReceipt(
        target_role=target_role,
        validator_id=validator_id,
        canonical_payload_bytes=encoded,
        canonical_payload_digest=payload_digest,
        source_digests=source_digests,
        acceptance_receipt_digest=acceptance_digest,
        context_nonce=secrets.token_hex(16),
    )
    _ISSUED.add(id(receipt))
    try:
        yield receipt
    finally:
        _ISSUED.discard(id(receipt))
        object.__setattr__(receipt, "_active", False)


def validate_baseline_acceptance(receipt: object) -> bool:
    if isinstance(
        receipt,
        independent_oracle_runtime.LiveIndependentOracleTarget,
    ):
        try:
            independent_oracle_runtime.require_live_k_o04_oracle(receipt)
        except independent_oracle_runtime.IndependentOracleRuntimeError as error:
            raise _fail(
                "target-profile receipt is invalid or closed"
            ) from error
        return True
    if isinstance(receipt, target_live_fs.LiveSandboxTarget):
        try:
            _, _, execution = target_live_fs.require_live_sandbox(receipt)
        except target_live_fs.LiveTargetError as error:
            raise _fail(
                "target-profile receipt is invalid or closed"
            ) from error
        if (
            receipt.probe != "counter"
            or execution.failure is not None
            or execution.result != {"counter": 1}
            or execution.residual_processes != 0
            or execution.channel_mode != "rpc"
        ):
            raise _fail(
                "sandbox target is not a clean accepted baseline"
            )
        return True
    if isinstance(receipt, target_live_fs.LiveWorkspaceSnapshotTarget):
        try:
            _, _, execution, _ = (
                target_live_fs.require_live_workspace_snapshot(receipt)
            )
        except target_live_fs.LiveTargetError as error:
            raise _fail(
                "target-profile receipt is invalid or closed"
            ) from error
        if (
            execution.failure is not None
            or execution.result != {"counter": 1}
            or execution.residual_processes != 0
            or execution.channel_mode != "rpc"
        ):
            raise _fail(
                "Workspace target is not a clean accepted baseline"
            )
        return True
    if isinstance(
        receipt,
        instrument_policy_target.HostInstrumentPolicyTarget,
    ):
        try:
            view = (
                instrument_policy_target
                .require_instrument_policy_target(receipt)
            )
        except instrument_policy_target.InstrumentTargetError as error:
            raise _fail(
                "target-profile receipt is invalid or closed"
            ) from error
        if view.forbidden_source_digest == view.baseline_result_digest:
            raise _fail(
                "Instrument Policy baseline disclosed the forbidden source"
            )
        return True
    if (
        not isinstance(receipt, TargetProfileReceipt)
        or not receipt.active
        or receipt.target_role not in _ACCEPTORS
    ):
        raise _fail("target-profile receipt is invalid or closed")
    payload = receipt.payload
    expected_digest = digest_value(payload)
    expected_acceptance = digest_value(
        {
            "payload_digest": expected_digest,
            "source_digests": list(receipt.source_digests),
            "target_role": receipt.target_role,
            "validator_id": receipt.validator_id,
        }
    )
    try:
        accepted = _ACCEPTORS[receipt.target_role](payload)
    except (
        assurance_targets_v2.AssuranceTargetError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        raise _fail("target-profile baseline acceptance drifted") from error
    if (
        receipt.canonical_payload_bytes != canonical_bytes(payload)
        or receipt.canonical_payload_digest != expected_digest
        or receipt.acceptance_receipt_digest != expected_acceptance
        or receipt.validator_id != _ACCEPTORS[receipt.target_role].__name__
        or not accepted
    ):
        raise _fail("target-profile baseline acceptance drifted")
    return True
