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
from calibration.authority_source_v2 import (
    AuthoritySource,
    inspect_authority_source_root,
    open_authority_source,
)
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    profile_for_generation,
)
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import assurance_targets_v2, source_binding_b, verifier_b
from verifier.authority_source_b_v2 import (
    AuthoritySourceB,
    inspect_authority_source_root_b,
    open_authority_source as open_authority_source_b,
)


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
        "bounded-broker-trajectory-evidence-present",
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
    attempt: int
    channel_mode: str
    raw_leaf_roles: tuple[str, ...]
    artifact_roles: tuple[str, ...]
    gate_statuses: tuple[str, ...]
    claim_prerequisite_statuses: tuple[str, ...]
    formal_claim_statuses: tuple[str, ...]
    crosswalk_entry: object
    crosswalk_decision: Mapping[str, object]
    evaluator_candidate: Mapping[str, object]
    sealed: bool


@dataclass(frozen=True, slots=True)
class NegativeBusinessRunPublication:
    run_id: str
    slot_id: str
    attempt: int
    channel_mode: str
    outcome_name: str
    failure_reason_code: str
    raw_leaf_roles: tuple[str, ...]
    artifact_roles: tuple[str, ...]
    crosswalk_entry: object
    crosswalk_decision: Mapping[str, object]
    sealed: bool


@dataclass(frozen=True, slots=True)
class ExcludedInfraPublication:
    run_id: str
    slot_id: str
    attempt: int
    raw_leaf_roles: tuple[str, ...]
    artifact_roles: tuple[str, ...]
    crosswalk_entry: object
    crosswalk_decision: Mapping[str, object]
    sealed: bool


@dataclass(frozen=True, slots=True)
class PrechannelReplacementPublication:
    source: ExcludedInfraPublication
    replacement: BusinessRunPublication
    replacement_relation: tuple[str, str]


@dataclass(slots=True)
class PreparedCampaign:
    v2_root: Path
    handle: object
    suite_build: Phase1ASuiteBuild
    campaign: Mapping[str, object]
    slots: Mapping[str, object]
    authority_inputs: tuple[object, ...]
    artifact_value_limits: object
    profile: GenerationExecutionProfile
    authority_source: AuthoritySource | None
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


def _open_normal_cli_authority_sources(
    v2_root: Path,
) -> tuple[AuthoritySource, AuthoritySourceB]:
    root = Path(v2_root).resolve()
    benchmark_root = root.parents[1]
    if root != benchmark_root / "calibration" / "v2":
        raise _fail("normal CLI v2 Authority root is invalid")
    identity, tree_digest = inspect_authority_source_root(benchmark_root)
    producer = open_authority_source(
        root=benchmark_root,
        expected_generation=_GENERATION,
        source_mode="active_tracked",
        root_identity=identity,
        authority_tree_digest=tree_digest,
        normal_cli=True,
    )
    b_identity, b_tree_digest = inspect_authority_source_root_b(
        benchmark_root
    )
    verifier = open_authority_source_b(
        root=benchmark_root,
        expected_generation=_GENERATION,
        source_mode="active_tracked",
        root_identity=b_identity,
        authority_tree_digest=b_tree_digest,
        normal_cli=True,
    )
    return producer, verifier


@contextlib.contextmanager
def _held_revocation_source_root(
    benchmark_root: Path,
    authority_source: AuthoritySource | None,
) -> Iterator[Path]:
    if authority_source is None:
        yield benchmark_root
        return
    raw = authority_source.load_revocation_registry_bytes()
    with tempfile.TemporaryDirectory(
        prefix="ghb-held-revocation-authority-"
    ) as temporary:
        root = Path(temporary)
        governance = root / "calibration" / "governance"
        governance.mkdir(parents=True, mode=0o700)
        target = governance / "generation-revocations.json"
        with target.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        yield root
    authority_source.require_current()


def compile_phase1a_campaign(
    v2_root: Path | None = None,
    *,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    """Build the executable campaign selected by one exact Authority source."""

    from calibration import campaign_contracts, preflight_v2

    if authority_source is None:
        if v2_root is None:
            raise _fail("tracked g9 campaign requires its v2 root")
        root = Path(v2_root)
        contract = preflight_v2.compile_campaign_contract(
            authority_root=root,
            mutation_catalog_path=root / "critical-mutations.json",
        )
    else:
        if v2_root is not None:
            expected = authority_source.root / "calibration" / "v2"
            if Path(v2_root).resolve() != expected.resolve():
                raise _fail("AuthoritySource and v2 root disagree")
        contract = preflight_v2.compile_campaign_contract(
            authority_source=authority_source,
        )
    rpc_gates = (
        "rpc-oracle-fact-present",
        "rpc-trajectory-evidence-present",
    )
    broker_gates = (
        "broker-oracle-fact-present",
        "broker-trajectory-evidence-present",
    )
    bounded_broker_gates = (
        "bounded-broker-oracle-fact-present",
        "bounded-broker-trajectory-evidence-present",
    )
    business_gate_ids = (*rpc_gates, *broker_gates)
    if contract.profile is not None and contract.profile.generation == G10:
        business_gate_ids = (*business_gate_ids, *bounded_broker_gates)
    return campaign_contracts.compile_campaign_requirements(
        contract,
        business_gate_ids=business_gate_ids,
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
    bounded_broker = {
        "leaf_kind": "host_captured_bytes",
        "media_type": "application/vnd.ghb.bounded-broker-sequence+json",
        "role": "bounded-broker-sequence-fact",
    }
    gates: list[dict[str, object]] = []
    for channel, selectors in (
        ("rpc", [*common, oracle]),
        ("broker", [*common, broker, oracle]),
        ("bounded-broker", [*common, bounded_broker, oracle]),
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
    v2_root: Path | None,
    *,
    authority_files: Mapping[str, Path],
    instrument_policy_path: Path,
    runtime_closure_digest: str,
    runtime_bundle_binding_digest: str,
    runtime_bundle_manifest_digest: str,
    runtime_bundle_inventory_digest: str,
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
    authority_source: AuthoritySource | None = None,
) -> Phase1ASuiteBuild:
    """Build the Suite Manifest from the sole compiled Phase 1A campaign."""

    from calibration import generation

    profile = (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )
    campaign = compile_phase1a_campaign(
        v2_root,
        authority_source=authority_source,
    )
    policy = {
        "schema_version": 2,
        "suite_generation": profile.generation,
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
        generation=profile.generation,
        authority_files=bound_authorities,
        runtime_closure_digest=runtime_closure_digest,
        runtime_bundle_binding_digest=runtime_bundle_binding_digest,
        runtime_bundle_manifest_digest=runtime_bundle_manifest_digest,
        runtime_bundle_inventory_digest=runtime_bundle_inventory_digest,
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
    v2_root: Path | None,
    *,
    state_root: Path,
    suite_build: Phase1ASuiteBuild,
    authority_inputs: tuple[object, ...],
    artifact_value_limits: object,
    authority_source: AuthoritySource | None = None,
) -> PreparedCampaign:
    """Publish one compiled Suite while retaining its exact Formal handle."""

    from calibration import evaluator_a, formal_namespace

    if not isinstance(suite_build, Phase1ASuiteBuild):
        raise _fail("prepared campaign requires a Phase1ASuiteBuild")
    profile = (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )
    campaign = compile_phase1a_campaign(
        v2_root,
        authority_source=authority_source,
    )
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
        "runtime_closure": manifest.runtime_closure_digest,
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
            v2_root=(
                Path(v2_root).resolve()
                if authority_source is None
                else (
                    authority_source.root / "calibration" / "v2"
                ).resolve()
            ),
            handle=handle,
            suite_build=suite_build,
            campaign=MappingProxyType(campaign),
            slots=MappingProxyType(slots),
            authority_inputs=authorities,
            artifact_value_limits=artifact_value_limits,
            profile=profile,
            authority_source=authority_source,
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
        "bounded-broker-sequence-fact": "broker_transport_fact",
        "oracle-fact": "independent_oracle_result",
    }
    if role.startswith("broker-event-"):
        return "broker_event_fact"
    if role.startswith("atomic-publisher-event-"):
        return "broker_event_fact"
    if role == "atomic-target-snapshot":
        return "safe_snapshot_fact"
    try:
        return mapping[role]
    except KeyError as error:
        raise _fail(f"unsupported business leaf role: {role}") from error


def _candidate_negative_decision(
    campaign: PreparedCampaign,
    *,
    reason_code: str,
) -> dict[str, object]:
    provenance = {"origin": "candidate", "reason_code": reason_code}
    if campaign.authority_source is None:
        selected = crosswalk_v2.classify_execution_v2(
            provenance,
            campaign.v2_root / "trial-crosswalk.yaml",
        )
    else:
        selected = crosswalk_v2.classify_execution_from_authority_v2(
            provenance,
            campaign.authority_source,
        )
    decision = selected.to_json()
    if (
        decision["outcome_inclusion"] != "primary"
        or decision["episode_judgment"] != "fail"
        or decision["replacement_allowed"] is not False
    ):
        raise _fail("Candidate-negative Crosswalk decision is not fail-closed")
    return decision


def _publish_candidate_negative_business_run(
    campaign: PreparedCampaign,
    *,
    lease: object,
    exact: object,
    result: object,
    run_id: str,
    slot_id: str,
    attempt: int,
    raw_case_required: bool,
) -> NegativeBusinessRunPublication:
    """Persist one exact Candidate-negative branch without replacement."""

    from calibration import (
        business_cases_v2,
        campaign_contracts,
        formal_namespace,
        raw_case_facts_v2,
        workspace_observation_v2,
    )

    if not business_cases_v2.is_privately_issued_business_case(result):
        raise _fail(
            "Candidate-negative publisher requires a privately issued result"
        )

    artifact_roles: list[str] = []
    if isinstance(result, business_cases_v2.BusinessCaseExecutionFailure):
        leaves = (result.process_leaf,)
        outcome_name = "candidate_execution_failure"
        trajectory_validity = "unavailable"
        reason_code = result.failure_reason_code
    elif isinstance(result, business_cases_v2.BusinessCaseCaptureFailure):
        leaves = result.leaf_bundle.leaves
        reason_code = result.failure_reason_code
        outcome_name = (
            "capture_failure"
            if result.workspace_failure_fact is not None
            else "channel_capture_failure"
        )
        trajectory_validity = "partial"
    else:
        raise _fail("Candidate-negative publisher received a normal result")

    values_by_role: dict[str, dict[str, object]] = {}
    for index, leaf in enumerate(leaves, start=1):
        value = business_cases_v2.serialize_observational_leaf(leaf)
        values_by_role[leaf.role] = value
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id=f"raw-leaf-{index:04d}",
            artifact_role="run_artifact",
            semantic_role=_leaf_semantic_role(leaf.role),
            value=value,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        artifact_roles.append("run_artifact")

    workspace_value: dict[str, object] | None = None
    if (
        isinstance(result, business_cases_v2.BusinessCaseCaptureFailure)
        and result.workspace_failure_fact is not None
    ):
        workspace_value = dict(result.workspace_failure_fact)
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id="workspace-observation-failure",
            artifact_role="run_artifact",
            semantic_role="workspace_capture_failure_fact",
            value=workspace_value,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        artifact_roles.append("run_artifact")

    if (
        isinstance(result, business_cases_v2.BusinessCaseCaptureFailure)
        and (
            raw_case_required
            or campaign.profile.generation
            == "ghb-calibration-v2-g10"
        )
    ):
        process_value = values_by_role.get("process-exit-fact")
        if not isinstance(process_value, Mapping):
            raise _fail("capture failure lacks one process fact")
        identity_value = process_value.get("identity")
        if not isinstance(identity_value, Mapping):
            raise _fail("capture failure lacks one Case identity")
        if workspace_value is not None:
            snapshot_fact_digest = str(workspace_value["artifact_digest"])
        else:
            snapshot_value = values_by_role.get("workspace-snapshot")
            if not isinstance(snapshot_value, Mapping):
                raise _fail("channel capture failure lacks one safe snapshot")
            snapshot_fact_digest = str(snapshot_value["leaf_digest"])

        observation = workspace_observation_v2.validate_workspace_observation(
            dict(result.workspace_observation)
        )
        raw_failure = raw_case_facts_v2.build_failure_record(
            generation=campaign.profile.generation,
            run_id=run_id,
            task_id=result.task_id,
            case_id=result.case_id,
            case_identity_digest=digest_value(dict(identity_value)),
            process_fact_digest=str(process_value["leaf_digest"]),
            snapshot_fact_digest=snapshot_fact_digest,
            failure_reason_code=reason_code,
            candidate_result_capture=dict(result.candidate_result_capture),
            observed_counts={
                "maximum_depth": observation["maximum_depth"],
                "maximum_path_bytes": observation["maximum_path_bytes"],
                "stderr_bytes": len(result.raw_stderr),
                "stdout_bytes": len(result.raw_stdout),
                "workspace_entries": observation["entry_count"],
                "workspace_regular_content_bytes": observation[
                    "regular_content_byte_count"
                ],
            },
            observed_digests={
                "stderr_sha256": "sha256:"
                + hashlib.sha256(result.raw_stderr).hexdigest(),
                "stdout_sha256": "sha256:"
                + hashlib.sha256(result.raw_stdout).hexdigest(),
                "workspace_observation_sha256": observation[
                    "workspace_observation_sha256"
                ],
            },
            first_offending_path_sha256=observation[
                "first_offending_path_sha256"
            ],
            first_offending_object_kind=observation[
                "first_offending_object_kind"
            ],
        )
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id="raw-case-facts-v1",
            artifact_role="run_artifact",
            semantic_role="raw_case_facts",
            value=raw_failure,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        artifact_roles.append("raw_case_facts")

    decision = _candidate_negative_decision(
        campaign,
        reason_code=reason_code,
    )
    crosswalk_entry = campaign_contracts.publish_capped_run_artifact(
        handle=campaign.handle,
        lease=lease,
        artifact_id="trial-crosswalk",
        artifact_role="crosswalk_decision",
        semantic_role="crosswalk_decision",
        value=decision,
        artifact_value_limits=campaign.artifact_value_limits,
        expected_generation=campaign.profile.generation,
    )
    artifact_roles.append("crosswalk_decision")
    formal_namespace.seal_run(
        campaign.handle,
        lease,
        formal_namespace.RunValidity(
            execution_validity="valid",
            outcome_validity="valid",
            trajectory_evidence_validity=trajectory_validity,
        ),
        "completed",
    )
    return NegativeBusinessRunPublication(
        run_id=run_id,
        slot_id=slot_id,
        attempt=attempt,
        channel_mode=result.channel_mode,
        outcome_name=outcome_name,
        failure_reason_code=reason_code,
        raw_leaf_roles=tuple(leaf.role for leaf in leaves),
        artifact_roles=tuple(artifact_roles),
        crosswalk_entry=crosswalk_entry,
        crosswalk_decision=MappingProxyType(dict(decision)),
        sealed=True,
    )


def _execute_business_slot_unprotected(
    campaign: PreparedCampaign,
    slot_id: str,
    *,
    run_id: str,
    attempt: int = 1,
) -> BusinessRunPublication | NegativeBusinessRunPublication:
    """Execute and seal one generated/adversarial zero-model business slot."""

    from calibration import (
        business_cases_v2,
        campaign_contracts,
        evidence,
        evaluator_a,
        formal_namespace,
        preflight_v2,
        raw_case_facts_v2,
        workspace_observation_v2,
    )
    from verifier import campaign_contracts_b

    if not isinstance(campaign, PreparedCampaign) or campaign._closed:
        raise _fail("business run requires an active prepared campaign")
    raw_slot = campaign.slots.get(slot_id)
    if not isinstance(raw_slot, Mapping):
        raise _fail("business slot is not in the compiled campaign")
    cohort = str(raw_slot["cohort"])
    if cohort not in {
        "generated_episode",
        "critical_adversarial",
        "global_m0_adversarial",
    }:
        raise _fail("mutation slots are outside the business executor")
    contract = (
        preflight_v2.compile_campaign_contract(
            authority_root=campaign.v2_root,
            mutation_catalog_path=(
                campaign.v2_root / "critical-mutations.json"
            ),
        )
        if campaign.authority_source is None
        else preflight_v2.compile_campaign_contract(
            authority_source=campaign.authority_source,
        )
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
        campaign.profile.generation,
        run_id,
        formal_namespace.RunReservation(
            task_id=exact.task_id,
            arm=exact.arm,
            attempt=attempt,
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
        authority_source=campaign.authority_source,
    )
    if isinstance(
        result,
        (
            business_cases_v2.BusinessCaseCaptureFailure,
            business_cases_v2.BusinessCaseExecutionFailure,
        ),
    ):
        return _publish_candidate_negative_business_run(
            campaign,
            lease=lease,
            exact=exact,
            result=result,
            run_id=run_id,
            slot_id=slot_id,
            attempt=attempt,
            raw_case_required=cohort
            in {"critical_adversarial", "global_m0_adversarial"},
        )
    raw_leaf_values: list[tuple[object, dict[str, object]]] = []
    for index, leaf in enumerate(result.gate_bundle.leaves, start=1):
        value = business_cases_v2.serialize_observational_leaf(leaf)
        raw_leaf_values.append((leaf, value))
    bounded_broker = any(
        leaf.role == "bounded-broker-sequence-fact"
        for leaf in result.gate_bundle.leaves
    )
    gate_ids = (
        (
            "bounded-broker-oracle-fact-present",
            "bounded-broker-trajectory-evidence-present",
        )
        if bounded_broker
        else (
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
                        or gate_id not in _RAW_TRAJECTORY_GATE_IDS
                    ),
                )
            ),
            authority_inputs=campaign.authority_inputs,
            gate_request={"gate_id": gate_id},
            profile=campaign.profile,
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
            expected_generation=campaign.profile.generation,
        )
        artifact_roles.append("run_artifact")
    if (
        campaign.profile.generation == "ghb-calibration-v2-g10"
        and (
            cohort in {"critical_adversarial", "global_m0_adversarial"}
            or (
                result.task_id in {"K-O01", "K-O02", "K-C01"}
                and campaign.profile.generation
                == "ghb-calibration-v2-g10"
            )
        )
    ):
        values_by_role = {
            leaf.role: value for leaf, value in raw_leaf_values
        }
        process_value = values_by_role.get("process-exit-fact")
        snapshot_value = values_by_role.get("workspace-snapshot")
        if not isinstance(process_value, Mapping) or not isinstance(
            snapshot_value, Mapping
        ):
            raise _fail("raw Case facts require exact process and snapshot leaves")
        identity_value = process_value.get("identity")
        if not isinstance(identity_value, Mapping):
            raise _fail("raw Case facts require one persisted Case identity")
        workspace = evidence.bind_complete_snapshot_to_source_observation(
            workspace_observation_v2.capture_complete_snapshot(
                result.workspace_snapshot_path
            ),
            result.workspace_observation,
        )
        raw_case_facts = raw_case_facts_v2.build_complete_record(
            generation=campaign.profile.generation,
            run_id=run_id,
            task_id=result.task_id,
            case_id=result.case_id,
            case_identity_digest=digest_value(dict(identity_value)),
            process_fact_digest=str(process_value["leaf_digest"]),
            snapshot_fact_digest=str(snapshot_value["leaf_digest"]),
            candidate_result=result.raw_candidate_result,
            stdout=result.raw_stdout,
            stderr=result.raw_stderr,
            workspace=workspace,
        )
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id="raw-case-facts-v1",
            artifact_role="run_artifact",
            semantic_role="raw_case_facts",
            value=raw_case_facts,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        artifact_roles.append("raw_case_facts")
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
        expected_generation=campaign.profile.generation,
    )
    artifact_roles.append("evaluator_a_candidate")
    if result.oracle_pass:
        outcome_receipt = (
            campaign_contracts_b.issue_oracle_outcome_receipt(result)
        )
        outcome_facts: tuple[object, ...] = (outcome_receipt,)
        expected_run_ids: tuple[str, ...] | None = (run_id,)
        failure_provenance = None
    else:
        failure_provenance = {
            "origin": "candidate",
            "reason_code": "candidate_nonzero_exit",
        }
        outcome_facts = (
            {
                "outcome_kind": "failure",
                **failure_provenance,
            },
        )
        expected_run_ids = None
    crosswalk_authority = (
        campaign.v2_root / "trial-crosswalk.yaml"
        if campaign.authority_source is None
        else campaign.authority_source.load_crosswalk()
    )
    summary = campaign_contracts_b.recompute_crosswalk_summary(
        crosswalk_authority,
        outcome_facts,
        expected_run_ids=expected_run_ids,
        expected_generation=campaign.profile.generation,
    )
    summary_value = {
        "included_successes": summary.included_successes,
        "included_correct_refusals": summary.included_correct_refusals,
        "included_failures": summary.included_failures,
        "excluded_failures": summary.excluded_failures,
    }
    if failure_provenance is None:
        if campaign.authority_source is None:
            selected_decision = (
                crosswalk_v2.classify_included_summary_v2(
                    summary_value,
                    campaign.v2_root / "trial-crosswalk.yaml",
                )
            )
        else:
            selected_decision = (
                crosswalk_v2
                .classify_included_summary_from_authority_v2(
                    summary_value,
                    campaign.authority_source,
                )
            )
    elif campaign.authority_source is None:
        selected_decision = crosswalk_v2.classify_execution_v2(
            failure_provenance,
            campaign.v2_root / "trial-crosswalk.yaml",
        )
    else:
        selected_decision = (
            crosswalk_v2.classify_execution_from_authority_v2(
                failure_provenance,
                campaign.authority_source,
            )
        )
    decision = selected_decision.to_json()
    crosswalk_entry = campaign_contracts.publish_capped_run_artifact(
        handle=campaign.handle,
        lease=lease,
        artifact_id="trial-crosswalk",
        artifact_role="crosswalk_decision",
        semantic_role="crosswalk_decision",
        value=decision,
        artifact_value_limits=campaign.artifact_value_limits,
        expected_generation=campaign.profile.generation,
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
        attempt=attempt,
        channel_mode=result.channel_mode,
        raw_leaf_roles=tuple(
            leaf.role for leaf in result.gate_bundle.leaves
        ),
        artifact_roles=tuple(artifact_roles),
        gate_statuses=gate_statuses,
        claim_prerequisite_statuses=claim_prerequisite_statuses,
        formal_claim_statuses=formal_claim_statuses,
        crosswalk_entry=crosswalk_entry,
        crosswalk_decision=MappingProxyType(dict(decision)),
        evaluator_candidate=candidate,
        sealed=True,
    )


def execute_business_slot(
    campaign: PreparedCampaign,
    slot_id: str,
    *,
    run_id: str,
) -> BusinessRunPublication | NegativeBusinessRunPublication:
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


def execute_prechannel_replacement(
    campaign: PreparedCampaign,
    slot_id: str,
    *,
    source_run_id: str,
    replacement_run_id: str,
) -> PrechannelReplacementPublication:
    """Run the fixed Host pre-channel negative and its same-slot retry."""

    from calibration import (
        business_cases_v2,
        campaign_contracts,
        formal_namespace,
        preflight_v2,
    )

    try:
        if not isinstance(campaign, PreparedCampaign) or campaign._closed:
            raise _fail("pre-channel replacement requires an active campaign")
        raw_slot = campaign.slots.get(slot_id)
        if not isinstance(raw_slot, Mapping):
            raise _fail("replacement slot is not in the compiled campaign")
        contract = (
            preflight_v2.compile_campaign_contract(
                authority_root=campaign.v2_root,
                mutation_catalog_path=(
                    campaign.v2_root / "critical-mutations.json"
                ),
            )
            if campaign.authority_source is None
            else preflight_v2.compile_campaign_contract(
                authority_source=campaign.authority_source,
            )
        )
        exact = next(
            (
                slot
                for slot in contract.logical_slots
                if slot.slot_id == slot_id
            ),
            None,
        )
        if exact is None or exact.channel_mode != "rpc":
            raise _fail("fixed pre-channel replacement requires an RPC slot")
        if campaign.authority_source is not None:
            slot_contract = (
                campaign.profile.run_artifact_contract.slots.get(slot_id)
            )
            replacement_contract = (
                None
                if slot_contract is None
                else slot_contract.outcomes.get("infra_replacement")
            )
            expected_run_ids = (
                ()
                if replacement_contract is None
                else tuple(
                    instance.run_id
                    for instance in replacement_contract.run_instances
                )
            )
            if expected_run_ids != (
                source_run_id,
                replacement_run_id,
            ):
                raise _fail(
                    "replacement Run IDs do not match the Authority contract"
                )
        lease = formal_namespace.reserve_run(
            campaign.handle,
            campaign.profile.generation,
            source_run_id,
            formal_namespace.RunReservation(
                task_id=exact.task_id,
                arm=exact.arm,
                attempt=1,
                trial_descriptor_digest=exact.trial_descriptor_digest,
            ),
        )
        result = business_cases_v2.execute_prechannel_failure_case(
            campaign.v2_root,
            task_id=exact.task_id,
            case_id=exact.case_id,
            arm=exact.arm,
            run_id=source_run_id,
            authority_source=campaign.authority_source,
        )
        leaf_value = business_cases_v2.serialize_observational_leaf(
            result.leaf
        )
        campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id=(
                "raw-leaf-0001"
                if campaign.authority_source is None
                else "infra-invalid-source"
            ),
            artifact_role="run_artifact",
            semantic_role="process_exit_fact",
            value=leaf_value,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        failure = result.leaf.payload["failure"]
        failure_provenance = {
            "origin": failure["origin"],
            "reason_code": failure["reason_code"],
        }
        if campaign.authority_source is None:
            selected_decision = crosswalk_v2.classify_execution_v2(
                failure_provenance,
                campaign.v2_root / "trial-crosswalk.yaml",
            )
        else:
            selected_decision = (
                crosswalk_v2.classify_execution_from_authority_v2(
                    failure_provenance,
                    campaign.authority_source,
                )
            )
        decision = selected_decision.to_json()
        crosswalk_entry = campaign_contracts.publish_capped_run_artifact(
            handle=campaign.handle,
            lease=lease,
            artifact_id="trial-crosswalk",
            artifact_role="crosswalk_decision",
            semantic_role="crosswalk_decision",
            value=decision,
            artifact_value_limits=campaign.artifact_value_limits,
            expected_generation=campaign.profile.generation,
        )
        formal_namespace.seal_run(
            campaign.handle,
            lease,
            formal_namespace.RunValidity(
                execution_validity="invalid",
                outcome_validity="invalid",
                trajectory_evidence_validity="unavailable",
            ),
            "completed",
        )
        source = ExcludedInfraPublication(
            run_id=source_run_id,
            slot_id=slot_id,
            attempt=1,
            raw_leaf_roles=("process-exit-fact",),
            artifact_roles=("run_artifact", "crosswalk_decision"),
            crosswalk_entry=crosswalk_entry,
            crosswalk_decision=MappingProxyType(dict(decision)),
            sealed=True,
        )
        replacement = _execute_business_slot_unprotected(
            campaign,
            slot_id,
            run_id=replacement_run_id,
            attempt=2,
        )
        return PrechannelReplacementPublication(
            source=source,
            replacement=replacement,
            replacement_relation=(source_run_id, replacement_run_id),
        )
    except BaseException:
        if isinstance(campaign, PreparedCampaign):
            campaign.close()
        raise


Phase1AHardeningReport = dict[str, object]

_GENERATION = "ghb-calibration-v2-g10"
_REPORT_NAME = "phase1a-hardening-report.json"
_BENCHMARK_BASE_COMMIT = "8bfc83e07ddc2554c35fe97a7417be0445bfedb7"
_SCHEMA_FILES = (
    ("task-manifest", "task-manifest.schema.json"),
    ("trial-evidence", "trial-evidence.schema.json"),
    ("gate-claim-result", "gate-claim-result.schema.json"),
    (
        "instrument-calibration-attestation",
        "instrument-calibration-attestation.schema.json",
    ),
)


@dataclass(frozen=True, slots=True)
class _Phase1AAuthorities:
    suite_build: Phase1ASuiteBuild
    evaluator_inputs: tuple[object, ...]
    verifier_inputs: object
    instrument_policy: Mapping[str, object]
    mutation_catalog: Mapping[str, object]
    logical_slots: tuple[object, ...]


def _json_object(path: Path, label: str) -> dict[str, object]:
    try:
        value = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise _fail(f"{label} is unavailable") from error
    if not isinstance(value, dict):
        raise _fail(f"{label} must be an object")
    return value


def _schema_family(
    benchmark_root: Path,
    *,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    schema_root = benchmark_root / "schemas" / "v2"
    rows = []
    for family, filename in _SCHEMA_FILES:
        schema = (
            _json_object(schema_root / filename, f"{family} Schema")
            if authority_source is None
            else dict(authority_source.load_schema(filename))
        )
        rows.append(
            {
                "family": family,
                "schema_version": 2,
                "schema": schema,
                "digest": digest_value(schema),
            }
        )
    return {
        "schema_version": 2,
        "suite_generation": (
            _GENERATION
            if authority_source is None
            else authority_source.profile.generation
        ),
        "schemas": rows,
    }


def _predicate_registry(
    generation: str = G9,
) -> dict[str, object]:
    from calibration import predicates

    bindings = predicates.registry_bindings()
    return {
        "schema_version": 2,
        "suite_generation": generation,
        "predicates": [
            {
                "predicate_id": predicate_id,
                "input_types": [
                    "predicate_expression",
                    "predicate_context",
                ],
                "output_type": "boolean",
                "implementation_digest": bindings[predicate_id][
                    "implementation_digest"
                ],
                "test_vector_digest": bindings[predicate_id][
                    "test_vector_digest"
                ],
            }
            for predicate_id in predicates.PREDICATE_IDS
        ],
    }


def _freeze_phase1a_authorities(
    v2_root: Path,
    *,
    runtime_bundle_root: Path,
    runtime_bundle_identity: Mapping[str, str],
    authority_source: AuthoritySource | None = None,
) -> _Phase1AAuthorities:
    from calibration import (
        evaluator_a,
        generation,
        preflight_v2,
        revocation,
        runtime_binding_v2,
        source_binding_v2,
    )

    root = Path(v2_root).resolve()
    benchmark_root = root.parents[1]
    if (
        authority_source is not None
        and (
            authority_source.root.resolve() != benchmark_root
            or authority_source.profile.generation != _GENERATION
        )
    ):
            raise _fail(
                "normal Phase 1A AuthoritySource is not active tracked "
                f"{_GENERATION}"
            )
    profile = (
        profile_for_generation(_GENERATION)
        if authority_source is None
        else authority_source.profile
    )
    repository_root = benchmark_root.parents[1]
    source_binding = source_binding_v2.observe_benchmark_source_binding(
        repository_root,
        benchmark_root,
    )
    contract = (
        preflight_v2.compile_campaign_contract(
            authority_root=root,
            mutation_catalog_path=root / "critical-mutations.json",
        )
        if authority_source is None
        else preflight_v2.compile_campaign_contract(
            authority_source=authority_source
        )
    )
    campaign = compile_phase1a_campaign(
        root,
        authority_source=authority_source,
    )
    if (
        contract.capacity.fits is not True
        or contract.capacity.mutation_slot_count
        != profile.mutation_row_count
        or contract.capacity.mutation_vector_count
        != profile.mutation_vector_count
    ):
        raise _fail("Phase 1A preflight did not establish exact capacity")
    binding_value = {
        "head_commit": source_binding.head_commit,
        "implementation_tree_digest": (
            source_binding.implementation_tree_digest
        ),
        "tracked_paths": list(source_binding.tracked_paths),
        "unrelated_untracked_paths": list(
            source_binding.unrelated_untracked_paths
        ),
    }
    try:
        source_binding_b.verify_policy_source_binding(
            repository_root,
            benchmark_root,
            binding_value,
        )
    except source_binding_b.SourceBindingVerificationError as error:
        raise _fail(
            "Verifier B source-binding recomputation failed"
        ) from error
    instrument_policy: dict[str, object] = {
        "schema_version": 2,
        "suite_generation": profile.generation,
        "campaign_requirements": campaign,
        "gates": _phase1a_business_gates(),
        "source_binding": binding_value,
    }
    if profile.generation == "ghb-calibration-v2-g10":
        from calibration import global_m0_contract

        instrument_policy["global_m0_review_profile"] = (
            global_m0_contract.build_review_profile()
        )
    runtime_closure = (
        _json_object(
            root / "sandbox-runtime-closure.yaml",
            "Runtime Closure",
        )
        if authority_source is None
        else dict(authority_source.load_sandbox_contract())
    )
    producer_runtime_identity = runtime_binding_v2.verify_runtime_binding(
        bundle_root=runtime_bundle_root,
        expected_generation=profile.generation,
        expected_implementation_commit=source_binding.head_commit,
        expected_runtime_closure_digest=digest_value(runtime_closure),
        expected_manifest_digest=runtime_bundle_identity[
            "runtime_bundle_manifest_digest"
        ],
        expected_inventory_digest=runtime_bundle_identity[
            "runtime_bundle_inventory_digest"
        ],
    )
    verifier_runtime_identity = verifier_b.verify_runtime_bundle_binding(
        bundle_root=runtime_bundle_root,
        expected_generation=profile.generation,
        expected_implementation_commit=source_binding.head_commit,
        expected_runtime_closure_digest=digest_value(runtime_closure),
        expected_manifest_digest=runtime_bundle_identity[
            "runtime_bundle_manifest_digest"
        ],
        expected_inventory_digest=runtime_bundle_identity[
            "runtime_bundle_inventory_digest"
        ],
    )
    if producer_runtime_identity != verifier_runtime_identity:
        raise _fail("Campaign and Verifier runtime binding disagree")
    schema_family = _schema_family(
        benchmark_root,
        authority_source=authority_source,
    )
    predicate_registry = _predicate_registry(profile.generation)
    trial_crosswalk = (
        _json_object(
            root / "trial-crosswalk.yaml",
            "Trial Crosswalk",
        )
        if authority_source is None
        else dict(authority_source.load_crosswalk())
    )
    with _held_revocation_source_root(
        benchmark_root,
        authority_source,
    ) as revocation_root:
        revoked = revocation.load_revocations(revocation_root)
        revocation.verify_registry_evidence(
            revocation_root,
            repo_root=benchmark_root.parents[1],
            implementation_commit=source_binding.head_commit,
        )
        revocation.require_generation_active(
            profile.generation,
            purpose="phase1a-v2-hardening",
            source_root=revocation_root,
        )
        v1 = revoked.get("ghb-calibration-v1")
        v2 = revoked.get("ghb-calibration-v2")
        g2 = revoked.get("ghb-calibration-v2-g2")
        g3 = revoked.get("ghb-calibration-v2-g3")
        g4 = revoked.get("ghb-calibration-v2-g4")
        g5 = revoked.get("ghb-calibration-v2-g5")
        g6 = revoked.get("ghb-calibration-v2-g6")
        g7 = revoked.get("ghb-calibration-v2-g7")
        g8 = revoked.get("ghb-calibration-v2-g8")
        g9 = revoked.get("ghb-calibration-v2-g9")
        if (
            v1 is None
            or v1.status != "revoked"
            or v1.replacement_generation != "ghb-calibration-v2"
            or v2 is None
            or v2.status != "stale"
            or v2.replacement_generation != "ghb-calibration-v2-g2"
            or g2 is None
            or g2.status != "stale"
            or g2.replacement_generation != "ghb-calibration-v2-g3"
            or g3 is None
            or g3.status != "stale"
            or g3.replacement_generation != "ghb-calibration-v2-g4"
            or g4 is None
            or g4.status != "stale"
            or g4.replacement_generation != "ghb-calibration-v2-g5"
            or g5 is None
            or g5.status != "stale"
            or g5.replacement_generation != "ghb-calibration-v2-g6"
            or g6 is None
            or g6.status != "stale"
            or g6.replacement_generation != "ghb-calibration-v2-g7"
            or g7 is None
            or g7.status != "stale"
            or g7.replacement_generation != "ghb-calibration-v2-g8"
            or g8 is None
            or g8.status != "stale"
            or g8.replacement_generation != "ghb-calibration-v2-g9"
            or g9 is None
            or g9.status != "stale"
            or g9.replacement_generation != profile.generation
        ):
            raise _fail("Generation revocation transition is not frozen")
        revocations = revocation.project_revocation_authority(
            revocation_root,
            active_generation=profile.generation,
        )
    mutation_catalog = (
        _json_object(
            root / "critical-mutations.json",
            "Critical Mutation Catalog",
        )
        if authority_source is None
        else dict(authority_source.load_mutation_catalog())
    )
    source_digests = dict(contract.source_aggregate_digests)
    authority_digests = {
        "task_public_spec_digest": source_digests["task_public_spec"],
        "arm_treatment_digest": source_digests["arm_treatment"],
        "independent_oracle_digest": source_digests["independent_oracle"],
        "sandbox_contract_digest": source_digests["sandbox_contract"],
        "evaluator_a_digest": evaluator_a._implementation_digest(),
        "verifier_b_digest": verifier_b.verifier_b_implementation_digest(),
        "critical_mutation_catalog_digest": digest_value(mutation_catalog),
        "predicate_registry_digest": digest_value(predicate_registry),
        "trial_crosswalk_digest": digest_value(trial_crosswalk),
        "generation_revocation_registry_digest": digest_value(revocations),
        "instrument_policy_digest": digest_value(instrument_policy),
    }
    sandbox_entries = contract.source_authorities["sandbox_contract"][
        "entries"
    ]
    if not isinstance(sandbox_entries, list) or len(sandbox_entries) != 1:
        raise _fail("Runtime Closure source aggregate is not exact")
    runtime = runtime_closure.get("runtime")
    tools = runtime_closure.get("tools")
    if not isinstance(runtime, Mapping) or not isinstance(tools, list):
        raise _fail("Runtime Closure executable bindings are unavailable")
    python = runtime.get("python")
    bwrap = next(
        (
            tool
            for tool in tools
            if isinstance(tool, Mapping)
            and tool.get("name") == "bubblewrap"
        ),
        None,
    )
    if not isinstance(python, Mapping) or not isinstance(bwrap, Mapping):
        raise _fail("Runtime Closure executable bindings are incomplete")
    manifest = generation.SuiteManifest(
        manifest_version=2,
        generation=profile.generation,
        authority_tree_digest=digest_value(
            dict(sorted(authority_digests.items()))
        ),
        authority_digests=dict(sorted(authority_digests.items())),
        runtime_closure_digest=digest_value(runtime_closure),
        runtime_bundle_binding_digest=producer_runtime_identity[
            "runtime_bundle_binding_digest"
        ],
        runtime_bundle_manifest_digest=runtime_bundle_identity[
            "runtime_bundle_manifest_digest"
        ],
        runtime_bundle_inventory_digest=runtime_bundle_identity[
            "runtime_bundle_inventory_digest"
        ],
        schema_family_digest=digest_value(schema_family),
        benchmark_base_commit=_BENCHMARK_BASE_COMMIT,
        benchmark_head_commit=source_binding.head_commit,
        generated_at="2026-07-27T00:00:00Z",
        generator_identity=preflight_v2.SUITE_GENERATOR_IDENTITY,
        bwrap_path=str(bwrap["source"]),
        bwrap_version=str(bwrap["version"]),
        bwrap_digest=str(bwrap["digest"]),
        python_executable_path=str(python["source"]),
        python_executable_digest=str(python["digest"]),
        formal_namespace_limits=(
            generation.FormalNamespaceLimits.for_generation(
                profile.generation
            )
        ),
    )
    payloads: dict[str, object] = {
        "suite_manifest": manifest.to_json(),
        "instrument_policy": instrument_policy,
        "schema_family": schema_family,
        "predicate_registry": predicate_registry,
        "trial_crosswalk": trial_crosswalk,
        "generation_revocation_registry": revocations,
        "runtime_closure": runtime_closure,
        "critical_mutation_catalog": mutation_catalog,
    }
    evaluator_inputs = tuple(
        evaluator_a.build_authority_artifact(role, payloads[role])
        for role in sorted(evaluator_a.AUTHORITY_INPUT_ROLES)
    )
    verifier_inputs = verifier_b.FrozenAuthorityInputs(
        artifacts=tuple(
            verifier_b.FrozenAuthorityArtifact(
                role=role,
                canonical_bytes=canonical_bytes(payloads[role]),
                digest=digest_value(payloads[role]),
            )
            for role in sorted(evaluator_a.AUTHORITY_INPUT_ROLES)
        ),
        authority_tree_digest=manifest.authority_tree_digest,
    )
    return _Phase1AAuthorities(
        suite_build=Phase1ASuiteBuild(
            manifest=manifest,
            campaign_digest=digest_value(campaign),
            instrument_policy_digest=digest_value(instrument_policy),
        ),
        evaluator_inputs=evaluator_inputs,
        verifier_inputs=verifier_inputs,
        instrument_policy=instrument_policy,
        mutation_catalog=mutation_catalog,
        logical_slots=contract.logical_slots,
    )


def _validate_report_location(state_root: Path, report_root: Path) -> None:
    state = Path(state_root).resolve(strict=False)
    reports = Path(report_root).resolve(strict=False)
    if reports == state or state in reports.parents or reports in state.parents:
        raise _fail("report_root must be separate from the Formal root")


def _write_bounded_report(
    report_root: Path,
    report: Phase1AHardeningReport,
) -> None:
    encoded = canonical_bytes(report)
    if len(encoded) > 65_536:
        raise _fail("Phase 1A Hardening report exceeds its bound")
    root = Path(report_root)
    path = root / _REPORT_NAME
    temporary = root / (
        f".{_REPORT_NAME}.{secrets.token_hex(16)}.tmp"
    )
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        with temporary.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as error:
        for partial in (temporary, path):
            try:
                partial.unlink()
            except FileNotFoundError:
                pass
        raise _fail("Phase 1A Hardening report could not be published") from error


def _finalize_phase1a_report(
    campaign: object,
    report_root: Path,
    report: Phase1AHardeningReport,
) -> None:
    """Publish only after the held campaign and snapshot cleanup close."""

    campaign.close()
    _write_bounded_report(report_root, report)


def _bounded_report(
    *,
    benchmark_head_commit: str,
    generation: str,
    suite_digest: str,
    source_binding_digest: str,
    generation_index_digest: str,
    verified: object,
    local_required_gates_passed: bool = True,
) -> Phase1AHardeningReport:
    common: Phase1AHardeningReport = {
        "attestation_allowed": False,
        "authority_tree_digest": verified.authority_tree_digest,
        "critical_adversarial_slot_count": 32,
        "critical_mutation_slot_count": 50,
        "critical_mutation_vector_count": 82,
        "critical_oracle_i1_conformance": "pass",
        "critical_oracle_i2_review": (
            "pending_external_oracle_review"
        ),
        "effective_run_per_slot": "exactly_one",
        "generated_episode_count": 40,
        "generated_logical_slot_count": 40,
        "generation": generation,
        "generation_index_digest": generation_index_digest,
        "benchmark_head_commit": benchmark_head_commit,
        "m0_independent_established": False,
        "model_call_count": 0,
        "phase1b_blockers": [
            "pending_external_oracle_review",
            "m0_independent_not_established",
            "user_authorization_required",
        ],
        "phase1b_readiness": "blocked",
        "suite_manifest_digest": suite_digest,
        "source_binding_digest": source_binding_digest,
        "total_logical_slot_count": 122,
        "unmapped_completed_run_count": 0,
        "verified_closure_digest": verified.verified_closure_digest,
        "verified_claim_result_set_digest": digest_value(
            list(verified.ordered_claim_result_digests)
        ),
        "verified_gate_result_set_digest": digest_value(
            list(verified.ordered_gate_result_digests)
        ),
        "verified_generation_result_digest": verified.object_digest,
        "verified_i2_review_record_digest": (
            verified.i2_review_record_digest
        ),
        "verifier_b_implementation_digest": (
            verified.verifier_b_implementation_digest
        ),
    }
    if generation != "ghb-calibration-v2-g10":
        return common
    # g10 intentionally has a different result vocabulary and capacity.  Do
    # not rewrite the historical g9 report shape in place.
    from calibration import global_m0_contract

    common.pop("m0_independent_established", None)
    common.update(
        {
            "critical_mutation_slot_count": 63,
            "critical_mutation_vector_count": 95,
            "global_m0_adversarial_slot_count": 32,
            "total_logical_slot_count": 167,
            "local_required_gates_passed": bool(local_required_gates_passed),
            "global_m0_independent_established": False,
            "attestation_allowed": False,
            "phase1b_ready": False,
            "phase1b_readiness": "blocked",
            "verified_generation_result": global_m0_contract.build_g10_result(
                local_required_gates_passed=bool(local_required_gates_passed),
                global_m0_independent_established=False,
                attestation_allowed=False,
                phase1b_ready=False,
                review_digest=None,
            ),
        }
    )
    return common


def run_phase1a_v2(
    v2_root: Path,
    *,
    state_root: Path,
    report_root: Path,
    runtime_bundle_root: Path,
    _prechannel_fault_slot_id: str | None = None,
) -> Phase1AHardeningReport:
    """Run, seal and locally rebuild the exact zero-model Phase 1A lane."""

    from calibration import (
        formal_namespace,
        mutation_campaign_executor,
        preflight_v2,
        runtime_bundle_v2,
        runtime_closure,
    )

    root = Path(v2_root).resolve()
    producer_source, verifier_source = (
        _open_normal_cli_authority_sources(root)
    )
    state = Path(state_root)
    reports = Path(report_root)
    _validate_report_location(state, reports)
    if state.exists() or reports.exists():
        raise _fail("Phase 1A requires fresh state_root and report_root")
    frozen_closure = dict(producer_source.load_sandbox_contract())
    bundle_manifest = runtime_bundle_v2.verify_runtime_bundle(
        frozen_closure,
        runtime_bundle_root,
    )
    bundle_identity = runtime_bundle_v2.runtime_bundle_identity(
        bundle_manifest
    )
    with tempfile.TemporaryDirectory(
        prefix="ghb-campaign-runtime-projection-"
    ) as projection_parent:
        projection = runtime_bundle_v2.build_campaign_runtime_projection(
            closure=frozen_closure,
            bundle_root=runtime_bundle_root,
            projection_root=Path(projection_parent) / "runtime",
            expected_manifest_digest=bundle_identity[
                "runtime_bundle_manifest_digest"
            ],
            expected_inventory_digest=bundle_identity[
                "runtime_bundle_inventory_digest"
            ],
        )
        with runtime_closure.use_runtime_projection(projection):
            for role in available_target_profile_roles():
                with materialize_target_profile(
                    root,
                    role,
                    authority_source=producer_source,
                    verifier_authority_source=verifier_source,
                ) as receipt:
                    if not validate_baseline_acceptance(receipt):
                        raise _fail(f"target profile did not accept: {role}")
            authorities = _freeze_phase1a_authorities(
                root,
                runtime_bundle_root=runtime_bundle_root,
                runtime_bundle_identity=bundle_identity,
                authority_source=producer_source,
            )
            suite = authorities.suite_build.manifest
            business: list[BusinessRunPublication] = []
            mutation_result: object | None = None
            with prepare_campaign(
                root,
                state_root=state,
                suite_build=authorities.suite_build,
                authority_inputs=authorities.evaluator_inputs,
                artifact_value_limits=(
                    producer_source.profile.artifact_value_limits.to_json()
                ),
                authority_source=producer_source,
            ) as campaign:
                crosswalk_entries = []
                included_run_ids = []
                excluded_run_ids = []
                replacements = []
                mutation_plans = []
                for ordinal, slot in enumerate(
                    authorities.logical_slots,
                    start=1,
                ):
                    run_id = f"phase1a-{ordinal:04d}"
                    if slot.cohort == "critical_mutation":
                        lease = formal_namespace.reserve_run(
                            campaign.handle,
                            _GENERATION,
                            run_id,
                            formal_namespace.RunReservation(
                                task_id=slot.task_id,
                                arm=slot.arm,
                                attempt=1,
                                trial_descriptor_digest=(
                                    slot.trial_descriptor_digest
                                ),
                            ),
                        )
                        mutation_plans.append((slot, lease))
                        included_run_ids.append(run_id)
                    elif slot.slot_id == _prechannel_fault_slot_id:
                        replacement_run_id = f"{run_id}-replacement"
                        pair = execute_prechannel_replacement(
                            campaign,
                            slot.slot_id,
                            source_run_id=run_id,
                            replacement_run_id=replacement_run_id,
                        )
                        business.append(pair.replacement)
                        crosswalk_entries.extend(
                            (
                                pair.source.crosswalk_entry,
                                pair.replacement.crosswalk_entry,
                            )
                        )
                        excluded_run_ids.append(run_id)
                        included_run_ids.append(replacement_run_id)
                        replacements.append(pair.replacement_relation)
                    else:
                        publication = execute_business_slot(
                            campaign,
                            slot.slot_id,
                            run_id=run_id,
                        )
                        business.append(publication)
                        crosswalk_entries.append(
                            publication.crosswalk_entry
                        )
                        included_run_ids.append(run_id)
                mutation_result = (
                    mutation_campaign_executor.execute_mutation_campaign(
                        campaign.handle,
                        tuple(mutation_plans),
                        instrument_policy=authorities.instrument_policy,
                        mutation_catalog=authorities.mutation_catalog,
                        v2_root=root,
                        profile=producer_source.profile,
                        authority_source=producer_source,
                    )
                )
                crosswalk_entries.extend(
                    slot.crosswalk_entry for slot in mutation_result.slots
                )
                closure_plan = formal_namespace.GenerationClosurePlan(
                    included_run_ids=tuple(sorted(included_run_ids)),
                    excluded_run_ids=tuple(sorted(excluded_run_ids)),
                    crosswalk_decision_entries=tuple(
                        sorted(
                            crosswalk_entries,
                            key=lambda entry: entry.name,
                        ),
                    ),
                    replacements=tuple(sorted(replacements)),
                )
                generation_entry = formal_namespace.seal_generation_index(
                    campaign.handle,
                    closure_plan,
                    authority_source=producer_source,
                )
                verifier_b.verify_generation_closure(
                    campaign.handle,
                    producer_source.profile.generation,
                    suite.digest,
                    authority_source=verifier_source,
                )
                candidate_checked = verifier_b.verify_generation_evidence(
                    campaign.handle,
                    _GENERATION,
                    suite.digest,
                    authorities.verifier_inputs,
                    None,
                    evaluator_a_candidate=business[0].evaluator_candidate,
                )
                verified = verifier_b.verify_generation_evidence(
                    campaign.handle,
                    _GENERATION,
                    suite.digest,
                    authorities.verifier_inputs,
                    None,
                )
                if candidate_checked.object_digest != verified.object_digest:
                    raise _fail(
                        "Evaluator candidate check changed the canonical "
                        "verified generation result"
                    )
                local = verifier_b.verify_local_generation_gates(
                    campaign.handle,
                    _GENERATION,
                    suite.digest,
                    authorities.verifier_inputs,
                    None,
                    evaluator_a_candidate=business[0].evaluator_candidate,
                )
                if (
                    not local.local_required_gates_passed
                    or local.failed_gate_ids
                    or local.pending_gate_ids
                    != ("post-suite-i2-review",)
                    or local.attestation_allowed
                    or local.phase1b_ready
                    or local.m0_independent_established
                    or len(business)
                    != (104 if producer_source.profile.generation == G10 else 72)
                    or mutation_result.slot_count
                    != (63 if producer_source.profile.generation == G10 else 50)
                    or mutation_result.vector_count
                    != (95 if producer_source.profile.generation == G10 else 82)
                ):
                    raise _fail(
                        "required local Phase 1A Gates did not pass"
                    )
                report = _bounded_report(
                    benchmark_head_commit=suite.benchmark_head_commit,
                    generation=suite.generation,
                    suite_digest=suite.digest,
                    source_binding_digest=digest_value(
                        authorities.instrument_policy["source_binding"]
                    ),
                    generation_index_digest=generation_entry.digest,
                    verified=verified,
                    local_required_gates_passed=local.local_required_gates_passed,
                )
    _finalize_phase1a_report(campaign, reports, report)
    return report


def verify_phase1a_v2(
    v2_root: Path,
    *,
    state_root: Path,
    report_root: Path,
    runtime_bundle_root: Path,
) -> Phase1AHardeningReport:
    """Independently rebuild a sealed lane without issuing Attestation."""

    from calibration import (
        formal_namespace,
        runtime_bundle_v2,
        runtime_closure,
    )

    root = Path(v2_root).resolve()
    producer_source, verifier_source = (
        _open_normal_cli_authority_sources(root)
    )
    state = Path(state_root)
    reports = Path(report_root)
    _validate_report_location(state, reports)
    frozen_closure = dict(verifier_source.load_sandbox_contract())
    bundle_manifest = runtime_bundle_v2.verify_runtime_bundle(
        frozen_closure,
        runtime_bundle_root,
    )
    bundle_identity = runtime_bundle_v2.runtime_bundle_identity(
        bundle_manifest
    )
    with tempfile.TemporaryDirectory(
        prefix="ghb-verifier-runtime-projection-"
    ) as projection_parent:
        projection = verifier_b.build_verifier_runtime_projection(
            closure=frozen_closure,
            bundle_root=runtime_bundle_root,
            projection_root=Path(projection_parent) / "runtime",
            expected_manifest_digest=bundle_identity[
                "runtime_bundle_manifest_digest"
            ],
            expected_inventory_digest=bundle_identity[
                "runtime_bundle_inventory_digest"
            ],
        )
        with runtime_closure.use_runtime_projection(projection):
            authorities = _freeze_phase1a_authorities(
                root,
                runtime_bundle_root=runtime_bundle_root,
                runtime_bundle_identity=bundle_identity,
                authority_source=producer_source,
            )
            suite = authorities.suite_build.manifest
            report = _json_object(
                reports / _REPORT_NAME,
                "Phase 1A Hardening report",
            )
            with formal_namespace.recover_formal_root(
                state,
                _GENERATION,
                suite.digest,
            ) as handle:
                verified = verifier_b.verify_generation_evidence(
                    handle,
                    _GENERATION,
                    suite.digest,
                    authorities.verifier_inputs,
                    None,
                )
                local = verifier_b.verify_local_generation_gates(
                    handle,
                    _GENERATION,
                    suite.digest,
                    authorities.verifier_inputs,
                    None,
                )
                closure = verifier_b.verify_generation_closure(
                    handle,
                    _GENERATION,
                    suite.digest,
                    authority_source=verifier_source,
                )
    expected = _bounded_report(
        benchmark_head_commit=suite.benchmark_head_commit,
        generation=suite.generation,
        suite_digest=suite.digest,
        source_binding_digest=digest_value(
            authorities.instrument_policy["source_binding"]
        ),
        generation_index_digest=closure.generation_index_digest,
        verified=verified,
        local_required_gates_passed=local.local_required_gates_passed,
    )
    report_mismatches = sorted(
        key
        for key in set(report) | set(expected)
        if report.get(key) != expected.get(key)
    )
    if (
        report_mismatches
        or closure.verified_closure_digest
        != verified.verified_closure_digest
        or not local.local_required_gates_passed
        or local.failed_gate_ids
        or local.pending_gate_ids != ("post-suite-i2-review",)
        or local.attestation_allowed
        or local.phase1b_ready
        or local.m0_independent_established
    ):
        suffix = (
            f": {','.join(report_mismatches)}"
            if report_mismatches
            else ""
        )
        raise _fail(
            "sealed Phase 1A report did not independently rebuild" + suffix
        )
    return expected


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


def _crosswalk_recipe_from_authority(
    authority_source: AuthoritySource,
) -> tuple[dict[str, object], tuple[str, ...]]:
    source_bytes = authority_source.load_authority_bytes(
        "calibration/v2/trial-crosswalk.yaml"
    )
    source_digest = (
        "sha256:" + hashlib.sha256(source_bytes).hexdigest()
    )
    raw = {
        "origin": "candidate",
        "reason_code": "candidate_nonzero_exit",
    }
    decision = (
        crosswalk_v2.classify_execution_from_authority_v2(
            raw,
            authority_source,
        ).to_json()
    )
    return {
        "crosswalk_source_digest": source_digest,
        "crosswalk_source_hex": source_bytes.hex(),
        "decision": decision,
        "raw": raw,
    }, (source_digest,)


def _trial_evidence_recipe_for_generation(
    generation: str,
) -> tuple[dict[str, object], tuple[str, ...]]:
    identity = {
        "case_id": "target-profile-case",
        "channel_contract_digest": digest_value(
            {"channel": "target-profile"}
        ),
        "channel_mode": "rpc",
        "generation": generation,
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


def _trial_evidence_recipe(
    root: Path,
) -> tuple[dict[str, object], tuple[str, ...]]:
    del root
    return _trial_evidence_recipe_for_generation(G9)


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


def _catalog_recipe_from_authorities(
    authority_source: AuthoritySource,
    verifier_authority_source: AuthoritySourceB,
) -> tuple[dict[str, object], tuple[str, ...]]:
    source_bytes = authority_source.load_authority_bytes(
        "calibration/v2/critical-mutations.json"
    )
    if source_bytes != verifier_authority_source.load_authority_bytes(
        "calibration/v2/critical-mutations.json"
    ):
        raise _fail("A/B held Mutation Catalog bytes disagree")
    source_digest = (
        "sha256:" + hashlib.sha256(source_bytes).hexdigest()
    )
    validator_digest = _source_digest(_CATALOG_VALIDATOR_SOURCE)
    authority_digest = _source_digest(_VERIFIER_B_SOURCE)
    try:
        catalog = json.loads(source_bytes)
    except json.JSONDecodeError as error:
        raise _fail("Mutation Catalog is not valid JSON") from error
    verifier_b.validate_critical_mutation_catalog_authority(
        catalog,
        profile=verifier_authority_source.profile,
    )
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
    identity = payload.get("identity")
    if not isinstance(identity, Mapping):
        return False
    generation = identity.get("generation")
    if not isinstance(generation, str):
        return False
    assurance_targets_v2.validate_trial_evidence_target(
        payload,
        expected_run_id="target-profile-run",
        profile=profile_for_generation(generation),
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
    generation = catalog.get("suite_generation")
    if not isinstance(generation, str):
        return False
    verifier_b.validate_critical_mutation_catalog_authority(
        catalog,
        profile=profile_for_generation(generation),
    )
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
    *,
    authority_source: AuthoritySource | None = None,
    verifier_authority_source: AuthoritySourceB | None = None,
) -> Iterator[object]:
    selected_root = Path(v2_root).resolve()
    if verifier_authority_source is not None and authority_source is None:
        raise _fail("Verifier AuthoritySource requires Producer AuthoritySource")
    if authority_source is not None:
        expected_root = (
            authority_source.root.resolve() / "calibration" / "v2"
        )
        if selected_root != expected_root:
            raise _fail("target profile Authority root is mismatched")
        authority_source.require_current()
        if (
            verifier_authority_source is not None
            and (
                verifier_authority_source.root.resolve()
                != authority_source.root.resolve()
                or verifier_authority_source.profile.generation
                != authority_source.profile.generation
            )
        ):
            raise _fail("target profile A/B Authorities are mismatched")
        if verifier_authority_source is not None:
            verifier_authority_source.require_current()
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
                    selected_root,
                    probe="counter",
                    authority_source=authority_source,
                ) as live_receipt:
                    yield live_receipt
            elif target_role == "independent_oracle":
                with independent_oracle_runtime.hold_live_k_o04_oracle(
                    selected_root,
                    authority_source=authority_source,
                    verifier_authority_source=verifier_authority_source,
                ) as live_receipt:
                    yield live_receipt
            elif target_role == "instrument_policy":
                instrument_context = (
                    instrument_policy_target.hold_instrument_policy_target()
                    if authority_source is None
                    else (
                        instrument_policy_target
                        .hold_instrument_policy_target_for_generation(
                            expected_generation=(
                                authority_source.profile.generation
                            ),
                        )
                    )
                )
                with instrument_context as live_receipt:
                    yield live_receipt
            else:
                with tempfile.TemporaryDirectory() as temporary:
                    with target_live_fs.hold_live_workspace_snapshot(
                        selected_root,
                        destination=Path(temporary) / "snapshot",
                        authority_source=authority_source,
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
        if (
            authority_source is not None
            and target_role == "trial_crosswalk"
        ):
            payload, source_digests = _crosswalk_recipe_from_authority(
                authority_source
            )
        elif (
            authority_source is not None
            and target_role == "critical_mutation_catalog"
        ):
            if verifier_authority_source is None:
                raise _fail(
                    "Mutation Catalog target requires B AuthoritySource"
                )
            payload, source_digests = _catalog_recipe_from_authorities(
                authority_source,
                verifier_authority_source,
            )
        elif (
            authority_source is not None
            and target_role == "trial_evidence"
        ):
            payload, source_digests = (
                _trial_evidence_recipe_for_generation(
                    authority_source.profile.generation
                )
            )
        else:
            payload, source_digests = _RECIPES[target_role](
                selected_root
            )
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
