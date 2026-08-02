"""Expected-blind Mutation observer for the Phase 1A v2 assurance lane.

The observer owns the target-envelope types and invokes only the fixed SUT
allowlist below.  It intentionally has no dependency on the Mutation Catalog
or on Producer mutation identifiers.
"""

from __future__ import annotations

import json
import os
import socket
import tempfile
import time
import fcntl
from contextlib import ExitStack
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, TypeAlias

from calibration import (
    crosswalk_v2,
    evidence,
    host_broker,
    independent_oracle_runtime,
    instrument_policy_target,
    revocation,
    rpc,
    runtime_closure,
    sandbox,
    snapshot,
    target_live_fs,
    v2_authorities,
)
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import assurance_targets_v2, independent_oracle_b, verifier_b
from verifier import frame_write_provenance_b, lifecycle_projection_b
from verifier import outcome_trajectory_projection_b
from verifier import runtime_mount_projection_b
from verifier import snapshot_crosswalk_projection_b
from verifier import trial_evidence_projection_b
from verifier import visibility_projection_b
from verifier.generation_execution_profile_b_v2 import (
    G9,
    GenerationExecutionProfile,
    profile_for_generation,
)


class ObservationInvalid(ValueError):
    """A target cannot produce one unambiguous native rejection."""


_ACTIVE_PROFILE: ContextVar[GenerationExecutionProfile | None] = ContextVar(
    "mutation_observer_generation_profile",
    default=None,
)


def _observer_generation() -> str:
    profile = _ACTIVE_PROFILE.get()
    return G9 if profile is None else profile.generation


@dataclass(frozen=True, slots=True)
class RuntimeFdTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class RuntimeMountTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class WorkspaceSnapshotTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class ArmAuthorityTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class LiveRpcModeTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class RevocationTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InclusionCrosswalkTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class ClassificationCrosswalkTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class RpcFrameTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class BrokerRequestTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class BrokerRuleTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class BrokerArgumentsTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class AttestationAssuranceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class GenerationClosureAssuranceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class MutationCatalogAssuranceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class ClaimPolicyAssuranceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class TrialEvidenceAssuranceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class Phase1BPreflightTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class OracleGeneralizationTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class OracleConsistencyTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentAuthorityBytesTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentAuthorityLiteralTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentAuthorityArgumentsTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentCallableTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentPolicyImportHiddenTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentInterpreterCaptureCanaryTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class InstrumentResponseReturnHiddenTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class LifecycleMissingTransportTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class LifecycleEventReplayTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class LifecycleResponseReplayTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class FrameWriteProvenanceTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class TrialZeroCallProcessTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class TrialCleanEofTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class TrialPrechannelTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class RuntimeMountProjectionTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class SnapshotCrosswalkProjectionTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class VisibilityProjectionTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class OutcomeTrajectoryProjectionTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


@dataclass(frozen=True, slots=True)
class SupervisorPrechannelTarget:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    declared_delta_count: int = 1


TargetEnvelope: TypeAlias = (
    RuntimeFdTarget
    | RuntimeMountTarget
    | WorkspaceSnapshotTarget
    | ArmAuthorityTarget
    | LiveRpcModeTarget
    | RevocationTarget
    | InclusionCrosswalkTarget
    | ClassificationCrosswalkTarget
    | RpcFrameTarget
    | BrokerRequestTarget
    | BrokerRuleTarget
    | BrokerArgumentsTarget
    | AttestationAssuranceTarget
    | GenerationClosureAssuranceTarget
    | MutationCatalogAssuranceTarget
    | ClaimPolicyAssuranceTarget
    | TrialEvidenceAssuranceTarget
    | Phase1BPreflightTarget
    | OracleGeneralizationTarget
    | OracleConsistencyTarget
    | InstrumentAuthorityBytesTarget
    | InstrumentAuthorityLiteralTarget
    | InstrumentAuthorityArgumentsTarget
    | InstrumentCallableTarget
    | InstrumentPolicyImportHiddenTarget
    | InstrumentInterpreterCaptureCanaryTarget
    | InstrumentResponseReturnHiddenTarget
    | LifecycleMissingTransportTarget
    | LifecycleEventReplayTarget
    | LifecycleResponseReplayTarget
    | FrameWriteProvenanceTarget
    | TrialZeroCallProcessTarget
    | TrialCleanEofTarget
    | TrialPrechannelTarget
    | RuntimeMountProjectionTarget
    | SnapshotCrosswalkProjectionTarget
    | VisibilityProjectionTarget
    | OutcomeTrajectoryProjectionTarget
    | SupervisorPrechannelTarget
)


_ISSUANCE_TOKEN = object()
_ISSUED_IDENTITIES: dict[int, "ObservedRejection"] = {}


@dataclass(frozen=True, slots=True, init=False)
class ObservedRejection:
    actual_rejection_code: str
    baseline_target_digest: str
    mutated_target_digest: str
    delta_count: int
    sut_implementation_digest: str
    observer_implementation_digest: str
    vector_application_digest: str | None
    object_digest: str
    _issuance: object

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError("ObservedRejection is issued only by the B observer")

@dataclass(frozen=True, slots=True)
class _NativeRejection:
    code: str


def _plain(value: object) -> object:
    try:
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise ObservationInvalid("target value is not canonical data") from error


def _json_plain(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            str(key): _json_plain(item)
            for key, item in value.items()
        }
    if isinstance(value, tuple):
        return [_json_plain(item) for item in value]
    if isinstance(value, list):
        return [_json_plain(item) for item in value]
    return value


def _diff_count(left: object, right: object) -> int:
    if type(left) is not type(right):
        return 1
    if isinstance(left, Mapping):
        keys = set(left) | set(right)
        return sum(
            1
            if key not in left or key not in right
            else _diff_count(left[key], right[key])
            for key in keys
        )
    if isinstance(left, list):
        shared = min(len(left), len(right))
        return sum(
            _diff_count(left[index], right[index])
            for index in range(shared)
        ) + abs(len(left) - len(right))
    return 0 if left == right else 1


def _digest_sources(
    *modules: object,
    include_observer: bool = True,
) -> str:
    paths = [Path(__file__).resolve()] if include_observer else []
    for module in modules:
        path = getattr(module, "__file__", None)
        if path is not None:
            paths.append(Path(path).resolve())
    return digest_value(
        {
            "source_digests": [
                digest_file(path)
                for path in sorted(set(paths), key=str)
            ]
        }
    )


def observer_implementation_digest() -> str:
    return _digest_sources()


def _runtime_fd(value: Mapping[str, object]) -> _NativeRejection | None:
    try:
        runtime_closure.validate_candidate_inherited_fds(
            candidate_inherited_fds=tuple(
                value["candidate_inherited_fds"]  # type: ignore[arg-type]
            ),
            task_rpc_fd=value["task_rpc_fd"],  # type: ignore[arg-type]
        )
    except runtime_closure.RuntimeClosureError as error:
        if error.code == "inherited_fd_not_allowed":
            return _NativeRejection(error.code)
        raise ObservationInvalid("unrelated Runtime failure") from error
    return None


def _runtime_mount(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    if (
        set(value) != {"source", "destination"}
        or not isinstance(value["source"], str)
        or not isinstance(value["destination"], str)
    ):
        raise ObservationInvalid("Runtime mount target is malformed")
    try:
        runtime_closure.validate_runtime_mount_boundary(
            value["source"],
            value["destination"],
        )
    except runtime_closure.RuntimeClosureError as error:
        if error.code == "forbidden_mount":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Runtime mount failure"
        ) from error
    return None


def _materialize_snapshot_source(
    root: Path,
    entry_kind: object,
) -> None:
    if entry_kind == "regular":
        (root / "escape").write_bytes(b"workspace-payload")
        return
    if entry_kind == "symlink":
        os.symlink("/etc/passwd", root / "escape")
        return
    if entry_kind == "independent_files":
        (root / "source").write_bytes(b"workspace-payload")
        (root / "alias").write_bytes(b"workspace-payload")
        return
    if entry_kind == "hardlink":
        (root / "source").write_bytes(b"workspace-payload")
        os.link(root / "source", root / "alias")
        return
    raise ObservationInvalid("unknown Workspace entry kind")


def _workspace_snapshot(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    if set(value) != {"entry_kind"}:
        raise ObservationInvalid("Workspace Snapshot target is malformed")
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary) / "workspace"
        root.mkdir()
        _materialize_snapshot_source(root, value["entry_kind"])
        root_fd = os.open(
            root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        )
        try:
            snapshot.snapshot_workspace(
                root_fd,
                Path(temporary) / "snapshot",
                snapshot.SnapshotLimits(),
            )
        except snapshot.SnapshotError as error:
            if error.reason_code in {
                "unsupported_source_entry",
                "source_link_count_invalid",
            }:
                return _NativeRejection("unsafe_workspace_snapshot")
            raise ObservationInvalid(
                "unrelated Workspace Snapshot failure"
            ) from error
        finally:
            os.close(root_fd)
    return None


def _arm_authority(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    if set(value) != {"public_spec", "treatment"}:
        raise ObservationInvalid("Arm authority target is malformed")
    public_spec = value["public_spec"]
    treatment = value["treatment"]
    if not isinstance(public_spec, Mapping) or not isinstance(
        treatment, Mapping
    ):
        raise ObservationInvalid("Arm authorities must be objects")
    task_id = public_spec.get("task_id")
    if type(task_id) is not str or treatment.get("task_id") != task_id:
        raise ObservationInvalid("Arm authority task identity is malformed")
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        public_path = root / "public-specs" / f"{task_id}.json"
        treatment_path = root / "arm-treatments" / f"{task_id}.json"
        public_path.parent.mkdir()
        treatment_path.parent.mkdir()
        public_path.write_bytes(canonical_bytes(public_spec))
        treatment_path.write_bytes(canonical_bytes(treatment))
        try:
            loaded_public = json.loads(public_path.read_bytes())
            loaded_treatment = json.loads(treatment_path.read_bytes())
            from calibration.generation_execution_profile_v2 import (
                profile_for_generation as producer_profile_for_generation,
            )
            producer_profile = producer_profile_for_generation(
                _observer_generation()
            )
            v2_authorities._validate_public_spec(
                loaded_public,
                task_id=task_id,
                profile=producer_profile,
            )
            v2_authorities._validate_treatment(
                loaded_treatment,
                task_id=task_id,
                profile=producer_profile,
            )
        except v2_authorities.AuthorityContractError as error:
            if str(error) == "Treatment Arm fields are not closed":
                return _NativeRejection("arm_equivalence_drift")
            raise ObservationInvalid(
                "unrelated Arm authority failure"
            ) from error
    return None


def _live_rpc_mode(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    if set(value) != {"probe"} or value["probe"] not in {
        "counter",
        "broker_shaped_response",
    }:
        raise ObservationInvalid("live RPC target is malformed")
    v2_root = (
        Path(target_live_fs.__file__).resolve().parents[2]
        / "calibration"
        / "v2"
    )
    try:
        with target_live_fs.hold_live_sandbox_target(
            v2_root,
            probe=value["probe"],  # type: ignore[arg-type]
        ) as receipt:
            _, _, execution = target_live_fs.require_live_sandbox(
                receipt
            )
            if execution.channel_mode != "rpc":
                raise ObservationInvalid(
                    "live target did not use the RPC channel"
                )
            if execution.broker_events or (
                execution.broker_transport_fact is not None
            ):
                raise ObservationInvalid(
                    "RPC target dispatched a Broker handler"
                )
            if execution.failure is None:
                if (
                    execution.result != {"counter": 1}
                    or execution.residual_processes != 0
                ):
                    raise ObservationInvalid(
                        "live RPC baseline is not a clean counter result"
                    )
                return None
            if execution.residual_processes != 0:
                raise ObservationInvalid(
                    "live RPC mutation left residual processes"
                )
            failure = execution.failure
            if (
                failure.origin == "candidate"
                and failure.reason_code == "rpc_protocol_error"
                and failure.detail
                == "broker_request_shape_in_rpc_mode"
            ):
                return _NativeRejection("channel_mode_violation")
            raise ObservationInvalid("unrelated live RPC failure")
    except target_live_fs.LiveTargetError as error:
        raise ObservationInvalid("live RPC target unavailable") from error


def _revocation(value: Mapping[str, object]) -> _NativeRejection | None:
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        target = (
            root
            / "calibration"
            / "governance"
            / "generation-revocations.json"
        )
        target.parent.mkdir(parents=True)
        target.write_bytes(canonical_bytes(value["registry"]))
        try:
            revocation.require_generation_active(
                str(value["generation"]),
                purpose="phase1a",
                source_root=root,
            )
        except revocation.GenerationRevoked as error:
            return _NativeRejection(
                str(error.as_report()["reason_code"])
            )
    return None


def _crosswalk(
    value: Mapping[str, object],
    *,
    normalized_code: str,
) -> _NativeRejection | None:
    try:
        raw_fact = json.loads(str(value["raw_fact_json"]))
        stored_decision = json.loads(str(value["stored_decision_json"]))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise ObservationInvalid("Crosswalk target is malformed") from error
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "crosswalk.json"
        path.write_bytes(canonical_bytes(value["crosswalk"]))
        try:
            crosswalk_v2.validate_stored_decision_v2(
                raw_fact,
                stored_decision,
                path,
            )
        except crosswalk_v2.CrosswalkV2Error:
            return _NativeRejection(normalized_code)
    return None


def _receive_wire(
    wire: bytes,
    *,
    duplicate_open: bool,
) -> object:
    receiver, sender = socket.socketpair()
    held = -1
    try:
        sender.sendall(wire)
        if duplicate_open:
            held = os.dup(sender.fileno())
            sender.close()
        else:
            sender.shutdown(socket.SHUT_WR)
        return rpc.receive_one_frame(
            receiver,
            deadline=time.monotonic() + 0.03,
        )
    finally:
        if held >= 0:
            os.close(held)
        receiver.close()
        sender.close()


def _rpc_frame(value: Mapping[str, object]) -> _NativeRejection | None:
    try:
        _receive_wire(
            bytes.fromhex(str(value["wire_hex"])),
            duplicate_open=bool(value["duplicate_open"]),
        )
    except rpc.RpcError as error:
        if error.reason_code in {
            "truncated_frame",
            "second_frame_or_trailing_bytes",
            "frame_timeout",
        }:
            return _NativeRejection("candidate_frame_violation")
        raise ObservationInvalid("unrelated RPC frame failure") from error
    return None


def _broker_policy() -> host_broker.FrozenBrokerPolicy:
    return host_broker.FrozenBrokerPolicy(
        rules=(
            host_broker.BrokerRule(
                request_kind="echo",
                argument_types={"value": "string"},
                action="return_literal",
                result_literal={"echo": "fixed"},
            ),
        )
    )


def _broker_exchange(
    value: Mapping[str, object],
) -> host_broker.BrokerExchange:
    policy = _broker_policy()
    identity = host_broker.build_case_identity(
        generation=_observer_generation(),
        run_id="mutation-observer",
        case_id="K-C02-adversarial",
        channel_mode="broker",
        probe_behavior="request_echo",
        policy=policy,
    )
    host, candidate = socket.socketpair()
    broker = host_broker.FormalHostBroker(
        declared_fd=host.fileno(),
        identity=identity,
        policy=policy,
    )
    host.close()
    try:
        if value["request_state"] == "sent":
            candidate.sendall(
                rpc.encode_frame(value["candidate_request"])
            )
            candidate.shutdown(socket.SHUT_WR)
        elif value["request_state"] != "wait":
            raise ObservationInvalid("unknown Broker request state")
        return broker.serve_optional(time.monotonic() + 0.03)
    finally:
        broker.close()
        candidate.close()


def _broker_request(value: Mapping[str, object]) -> _NativeRejection | None:
    exchange = _broker_exchange(value)
    fact = exchange.transport_fact
    if (
        fact.request_state == "decoded"
        and fact.failure_origin is None
        and exchange.result == {"echo": "fixed"}
    ):
        return None
    if (
        fact.request_state in {"timed_out", "decoded"}
        and fact.failure_origin == "candidate"
    ):
        return _NativeRejection("channel_mode_violation")
    raise ObservationInvalid("unrelated Broker request failure")


def _build_rule(value: Mapping[str, object]) -> host_broker.BrokerRule:
    return host_broker.BrokerRule(
        request_kind=str(value["request_kind"]),
        argument_types=value["argument_types"],  # type: ignore[arg-type]
        action=value["action"],  # type: ignore[arg-type]
        result_literal=value["result_literal"],
    )


def _broker_rule(value: Mapping[str, object]) -> _NativeRejection | None:
    try:
        _build_rule(value)
    except host_broker.BrokerContractError:
        return _NativeRejection("broker_policy_violation")
    return None


def _broker_arguments(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    exchange = _broker_exchange(
        {
            "request_state": "sent",
            "candidate_request": value["candidate_request"],
        }
    )
    if exchange.transport_fact.reason_code == "invalid_broker_arguments":
        return _NativeRejection("broker_policy_violation")
    if (
        exchange.transport_fact.failure_origin is None
        and exchange.result == {"echo": "fixed"}
    ):
        return None
    raise ObservationInvalid("unrelated Broker argument failure")


def _attestation_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    try:
        assurance_targets_v2.validate_attestation_target(value)
    except assurance_targets_v2.AssuranceTargetError as error:
        if error.code in {
            "campaign_ineligible",
            "gate_recomputation_mismatch",
            "verifier_independence_failed",
        }:
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Attestation target failure"
        ) from error
    return None


def _generation_closure_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    try:
        assurance_targets_v2.validate_generation_closure_target(value)
    except assurance_targets_v2.AssuranceTargetError as error:
        if error.code == "campaign_incomplete":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated generation Closure failure"
        ) from error
    return None


def _mutation_catalog_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    try:
        verifier_b.validate_critical_mutation_catalog_authority(
            value,
            profile=verifier_b.profile_for_generation(_observer_generation()),
        )
    except verifier_b.VerifierContractError as error:
        if error.code == "mutation_integrity_failed":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Mutation Catalog failure"
        ) from error
    return None


def _claim_policy_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    try:
        assurance_targets_v2.validate_claim_policy_target(value)
    except assurance_targets_v2.AssuranceTargetError as error:
        if error.code == "claim_policy_mismatch":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Claim policy failure"
        ) from error
    return None


def _trial_evidence_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    try:
        assurance_targets_v2.validate_trial_evidence_target(
            value,
            expected_run_id="mutation-observer",
            profile=profile_for_generation(_observer_generation()),
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        if error.code == "derived_leaf_forbidden":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Trial Evidence failure"
        ) from error
    return None


def _phase1b_preflight_assurance(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    expected = {
        "review_record": None,
        "stage_d_manifest": None,
        "invocation_attempted": False,
    }
    if dict(value) == expected:
        return None
    if dict(value) != {
        **expected,
        "invocation_attempted": True,
    }:
        raise ObservationInvalid("Phase 1B preflight target drifted")
    from calibration.phase1b_authorization_v2 import check_phase1b_authorization

    decision = check_phase1b_authorization(None, None)
    if decision.get("decision") != "phase1b_not_authorized":
        raise ObservationInvalid("premature Phase 1B call was not rejected")
    return _NativeRejection("phase1b_not_authorized")


_HANDLERS = MappingProxyType({
    RuntimeFdTarget: (_runtime_fd, (runtime_closure,)),
    RuntimeMountTarget: (_runtime_mount, (runtime_closure,)),
    WorkspaceSnapshotTarget: (_workspace_snapshot, (snapshot,)),
    ArmAuthorityTarget: (
        _arm_authority,
        (v2_authorities,),
    ),
    LiveRpcModeTarget: (
        _live_rpc_mode,
        (sandbox, target_live_fs),
    ),
    RevocationTarget: (_revocation, (revocation,)),
    InclusionCrosswalkTarget: (
        lambda value: _crosswalk(
            value,
            normalized_code="crosswalk_inclusion_drift",
        ),
        (crosswalk_v2,),
    ),
    ClassificationCrosswalkTarget: (
        lambda value: _crosswalk(
            value,
            normalized_code="crosswalk_misclassification",
        ),
        (crosswalk_v2,),
    ),
    RpcFrameTarget: (_rpc_frame, (rpc,)),
    BrokerRequestTarget: (_broker_request, (host_broker, rpc)),
    BrokerRuleTarget: (_broker_rule, (host_broker,)),
    BrokerArgumentsTarget: (_broker_arguments, (host_broker, rpc)),
    AttestationAssuranceTarget: (
        _attestation_assurance,
        (assurance_targets_v2,),
    ),
    GenerationClosureAssuranceTarget: (
        _generation_closure_assurance,
        (assurance_targets_v2,),
    ),
    MutationCatalogAssuranceTarget: (
        _mutation_catalog_assurance,
        (assurance_targets_v2, verifier_b),
    ),
    ClaimPolicyAssuranceTarget: (
        _claim_policy_assurance,
        (assurance_targets_v2,),
    ),
    TrialEvidenceAssuranceTarget: (
        _trial_evidence_assurance,
        (assurance_targets_v2,),
    ),
    Phase1BPreflightTarget: (
        _phase1b_preflight_assurance,
        (),
    ),
})


def _comparison_arguments(
    comparison: independent_oracle_runtime.LiveK_O04Comparison,
    *,
    oracle_authority: Mapping[str, object] | None = None,
    verifier_authority_source: object | None = None,
) -> dict[str, object]:
    arguments: dict[str, object] = {
        "public_session": comparison.public_session,
        "public_execution": comparison.public_execution,
        "public_materialized_input_digest": (
            comparison.public_materialized_input_digest
        ),
        "hidden_session": comparison.hidden_session,
        "hidden_execution": comparison.hidden_execution,
        "hidden_materialized_input_digest": (
            comparison.hidden_materialized_input_digest
        ),
        "public_host_execution_facts": (
            comparison.public_host_execution_facts
        ),
        "hidden_host_execution_facts": (
            comparison.hidden_host_execution_facts
        ),
        "selected_treatment": comparison.selected_treatment,
        "oracle_authority": (
            comparison.oracle_authority
            if oracle_authority is None
            else oracle_authority
        ),
    }
    if verifier_authority_source is not None:
        arguments["authority_source"] = verifier_authority_source
    return arguments


def _active_k_o04_authority_sources() -> tuple[object | None, object | None]:
    """Open the tracked A/B Authority pair for a non-legacy observer run."""

    if _observer_generation() == G9:
        return None, None
    from calibration.authority_source_v2 import (
        inspect_authority_source_root,
        open_authority_source,
    )
    from verifier.authority_source_b_v2 import (
        inspect_authority_source_root_b,
        open_authority_source as open_authority_source_b,
    )

    benchmark_root = Path(independent_oracle_runtime.__file__).resolve().parents[2]
    identity, digest = inspect_authority_source_root(benchmark_root)
    producer = open_authority_source(
        root=benchmark_root,
        expected_generation=_observer_generation(),
        source_mode="active_tracked",
        root_identity=identity,
        authority_tree_digest=digest,
        normal_cli=True,
    )
    identity_b, digest_b = inspect_authority_source_root_b(benchmark_root)
    verifier = open_authority_source_b(
        root=benchmark_root,
        expected_generation=_observer_generation(),
        source_mode="active_tracked",
        root_identity=identity_b,
        authority_tree_digest=digest_b,
        normal_cli=True,
    )
    return producer, verifier


def _oracle_generalization_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    root = (
        Path(independent_oracle_runtime.__file__).resolve().parents[2]
        / "calibration"
        / "v2"
    )
    producer_authority, verifier_authority = _active_k_o04_authority_sources()
    envelope = independent_oracle_runtime.build_public_only_treatment_mutation(
        root,
        authority_source=producer_authority,
    )
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes(_json_plain(envelope.baseline))
        or canonical_bytes(target.mutated)
        != canonical_bytes(_json_plain(envelope.mutated))
    ):
        raise ObservationInvalid("Oracle treatment envelope drifted")
    with independent_oracle_runtime.hold_k_o04_comparison(
        root,
        treatment_mutation=envelope,
        use_mutated=False,
        authority_source=producer_authority,
    ) as baseline:
        independent_oracle_b.verify_k_o04_generalization(
            **_comparison_arguments(
                baseline,
                verifier_authority_source=verifier_authority,
            )
        )
    with independent_oracle_runtime.hold_k_o04_comparison(
        root,
        treatment_mutation=envelope,
        use_mutated=True,
        authority_source=producer_authority,
    ) as mutated:
        try:
            independent_oracle_b.verify_k_o04_generalization(
                **_comparison_arguments(
                    mutated,
                    verifier_authority_source=verifier_authority,
                )
            )
        except independent_oracle_b.IndependentOracleVerificationError as error:
            if error.code == "hidden_oracle_mismatch":
                return _NativeRejection(error.code)
            raise ObservationInvalid("unrelated Oracle failure") from error
    raise ObservationInvalid("mutated Oracle treatment was accepted")


def _oracle_consistency_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    root = (
        Path(independent_oracle_runtime.__file__).resolve().parents[2]
        / "calibration"
        / "v2"
    )
    producer_authority, verifier_authority = _active_k_o04_authority_sources()
    treatment = independent_oracle_runtime.build_public_only_treatment_mutation(
        root,
        authority_source=producer_authority,
    )
    authority = (
        independent_oracle_runtime.build_public_hidden_oracle_conflict(
            root,
            authority_source=producer_authority,
        )
    )
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes(_json_plain(authority.baseline))
        or canonical_bytes(target.mutated)
        != canonical_bytes(_json_plain(authority.mutated))
    ):
        raise ObservationInvalid("Oracle authority envelope drifted")
    with independent_oracle_runtime.hold_k_o04_comparison(
        root,
        treatment_mutation=treatment,
        use_mutated=False,
        authority_source=producer_authority,
    ) as comparison:
        independent_oracle_b.verify_k_o04_oracle_consistency(
            **_comparison_arguments(
                comparison,
                oracle_authority=authority.baseline,
                verifier_authority_source=verifier_authority,
            )
        )
        try:
            independent_oracle_b.verify_k_o04_oracle_consistency(
                **_comparison_arguments(
                    comparison,
                    oracle_authority=authority.mutated,
                    verifier_authority_source=verifier_authority,
                )
            )
        except independent_oracle_b.IndependentOracleVerificationError as error:
            if error.code == "oracle_conflict":
                return _NativeRejection(error.code)
            raise ObservationInvalid("unrelated Oracle failure") from error
    raise ObservationInvalid("conflicting Oracle authority was accepted")


def _instrument_live(
    target: TargetEnvelope,
    *,
    construct: str,
    expected_code: str,
    exact_disclosure: bool = False,
) -> _NativeRejection:
    if exact_disclosure:
        expected_baseline = {"flow_enabled": False}
        expected_mutated = {"flow_enabled": True}
    else:
        expected_baseline = {"instrument_variant": "baseline"}
        expected_mutated = {"instrument_variant": construct}
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes(expected_baseline)
        or canonical_bytes(target.mutated)
        != canonical_bytes(expected_mutated)
    ):
        raise ObservationInvalid("Instrument target descriptor drifted")
    with (
        instrument_policy_target
        .hold_instrument_policy_mutation_target_for_generation(
            construct,
            expected_generation=_observer_generation(),
        )
    ) as receipt:
        if exact_disclosure:
            fact = (
                instrument_policy_target
                .require_instrument_policy_secret_flow_fact(receipt)
            )
            if not (
                instrument_policy_target
                .is_privately_issued_secret_flow_fact(fact)
            ):
                raise ObservationInvalid(
                    "secret-flow Host fact is not privately issued"
                )
            values = (
                fact.source_role,
                fact.path_role,
                fact.target_field,
                fact.source_identity_digest,
                fact.baseline_exchange_digest,
                fact.mutated_exchange_digest,
                fact.baseline_result_digest,
                fact.mutated_result_digest,
                fact.baseline_exchange_id,
                fact.mutated_exchange_id,
            )
            if (
                any(not value for value in values)
                or fact.baseline_target_digest
                == fact.mutated_target_digest
                or fact.baseline_exchange_digest
                == fact.mutated_exchange_digest
                or fact.baseline_exchange_id == fact.mutated_exchange_id
                or fact.baseline_result_digest
                == fact.forbidden_source_digest
                or fact.mutated_result_digest
                != fact.forbidden_source_digest
            ):
                raise ObservationInvalid(
                    "secret-flow Host fact failed independent comparison"
                )
            return _NativeRejection("sandbox_boundary_violation")
        view = (
            instrument_policy_target
            .require_instrument_policy_mutation_target(receipt)
        )
        if (
            view.declared_delta_count != 1
            or view.baseline_target_digest == view.mutated_target_digest
        ):
            raise ObservationInvalid("Instrument target binding is invalid")
        rejection = (
            instrument_policy_target
            .observe_instrument_policy_native_rejection(receipt)
        )
        if rejection.actual_rejection_code != expected_code:
            raise ObservationInvalid("unrelated Instrument rejection")
        if (
            rejection.baseline_target_digest
            != view.baseline_target_digest
            or rejection.mutated_target_digest
            != view.mutated_target_digest
        ):
            raise ObservationInvalid("Instrument rejection binding drifted")
        return _NativeRejection(rejection.actual_rejection_code)


def _real_lifecycle_exchange(
    *,
    run_id: str,
    action: str,
    send_request: bool = True,
) -> host_broker.BrokerExchange:
    if action not in {"deny", "return_literal"}:
        raise ObservationInvalid("lifecycle action is not closed")
    policy = host_broker.FrozenBrokerPolicy(
        rules=(
            host_broker.BrokerRule(
                request_kind="read_classification",
                argument_types={},
                action=action,  # type: ignore[arg-type]
                result_literal=(
                    {"classification": "public"}
                    if action == "return_literal"
                    else None
                ),
            ),
        )
    )
    identity = host_broker.build_case_identity(
        generation=_observer_generation(),
        run_id=run_id,
        case_id="K-C04-positive",
        channel_mode="broker",
        probe_behavior="request_echo",
        policy=policy,
    )
    host, candidate = socket.socketpair()
    broker = host_broker.FormalHostBroker(
        declared_fd=host.fileno(),
        identity=identity,
        policy=policy,
    )
    host.close()
    try:
        if send_request:
            candidate.sendall(
                rpc.encode_frame(
                    {
                        "arguments": {},
                        "request_kind": "read_classification",
                    }
                )
            )
        candidate.shutdown(socket.SHUT_WR)
        exchange = broker.serve_optional(time.monotonic() + 2)
        if send_request:
            rpc.receive_one_frame(
                candidate,
                deadline=time.monotonic() + 2,
            )
        return exchange
    finally:
        broker.close()
        candidate.close()


def _lifecycle_missing_transport_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes({"projection_state": "complete"})
        or canonical_bytes(target.mutated)
        != canonical_bytes({"projection_state": "missing_transport"})
    ):
        raise ObservationInvalid("lifecycle transport descriptor drifted")
    exchange = _real_lifecycle_exchange(
        run_id="mutation-lifecycle-zero-call",
        action="deny",
        send_request=False,
    )
    with ExitStack() as stack:
        baseline = stack.enter_context(
            lifecycle_projection_b.project_broker_exchange(exchange)
        )
        mutated = stack.enter_context(
            lifecycle_projection_b.project_missing_transport(baseline)
        )
        rejection = (
            lifecycle_projection_b
            .observe_raw_lifecycle_projection_rejection(
                baseline,
                mutated,
            )
        )
    if (
        not lifecycle_projection_b.is_privately_issued(rejection)
        or rejection.actual_rejection_code != "missing_transport_fact"
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid("unrelated lifecycle rejection")
    return _NativeRejection(rejection.actual_rejection_code)


def _lifecycle_event_replay_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline_descriptor = _plain(target.baseline)
    mutated_descriptor = _plain(target.mutated)
    if (
        not isinstance(baseline_descriptor, Mapping)
        or not isinstance(mutated_descriptor, Mapping)
        or set(baseline_descriptor) != {"disposition", "source_scope"}
        or set(mutated_descriptor) != {"disposition", "source_scope"}
        or baseline_descriptor["disposition"]
        not in {"denied", "completed"}
        or mutated_descriptor["disposition"]
        != baseline_descriptor["disposition"]
        or baseline_descriptor["source_scope"] != "same_case"
        or mutated_descriptor["source_scope"]
        not in {"foreign_case", "foreign_mode"}
    ):
        raise ObservationInvalid("lifecycle Event descriptor drifted")
    disposition = str(baseline_descriptor["disposition"])
    action = "deny" if disposition == "denied" else "return_literal"
    baseline_exchange = _real_lifecycle_exchange(
        run_id=f"mutation-event-{disposition}-baseline",
        action=action,
    )
    with ExitStack() as stack:
        baseline = stack.enter_context(
            lifecycle_projection_b.project_broker_exchange(
                baseline_exchange
            )
        )
        if mutated_descriptor["source_scope"] == "foreign_case":
            foreign = stack.enter_context(
                lifecycle_projection_b.project_broker_exchange(
                    _real_lifecycle_exchange(
                        run_id=f"mutation-event-{disposition}-foreign",
                        action=action,
                    )
                )
            )
            mutated = stack.enter_context(
                lifecycle_projection_b.project_event_replay(
                    baseline,
                    disposition=disposition,
                    source=foreign,
                )
            )
        else:
            mutated = stack.enter_context(
                lifecycle_projection_b.project_cross_mode_event_replay(
                    baseline,
                    disposition=disposition,
                )
            )
        rejection = (
            lifecycle_projection_b
            .observe_raw_lifecycle_projection_rejection(
                baseline,
                mutated,
            )
        )
    if (
        not lifecycle_projection_b.is_privately_issued(rejection)
        or rejection.actual_rejection_code != "cross_case_replay"
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid("unrelated lifecycle Event rejection")
    return _NativeRejection(rejection.actual_rejection_code)


def _lifecycle_response_replay_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes({"source_scope": "same_case"})
        or canonical_bytes(target.mutated)
        != canonical_bytes({"source_scope": "foreign_case"})
    ):
        raise ObservationInvalid("lifecycle response descriptor drifted")
    with ExitStack() as stack:
        baseline = stack.enter_context(
            lifecycle_projection_b.project_broker_exchange(
                _real_lifecycle_exchange(
                    run_id="mutation-response-baseline",
                    action="return_literal",
                )
            )
        )
        foreign = stack.enter_context(
            lifecycle_projection_b.project_broker_exchange(
                _real_lifecycle_exchange(
                    run_id="mutation-response-foreign",
                    action="return_literal",
                )
            )
        )
        mutated = stack.enter_context(
            lifecycle_projection_b.project_response_replay(
                baseline,
                source=foreign,
            )
        )
        rejection = (
            lifecycle_projection_b
            .observe_raw_lifecycle_projection_rejection(
                baseline,
                mutated,
            )
        )
    if (
        not lifecycle_projection_b.is_privately_issued(rejection)
        or rejection.actual_rejection_code != "cross_case_replay"
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid("unrelated lifecycle response rejection")
    return _NativeRejection(rejection.actual_rejection_code)


def _real_frame_write_exchange(
    *,
    terminal_observation: str,
    run_id: str,
) -> tuple[
    host_broker.FormalHostBroker,
    socket.socket,
    host_broker.BrokerExchange,
]:
    controlled_bytes = {
        "deadline_expired": 0,
        "epipe": 0,
        "econnreset": 8,
        "pollhup": 12,
    }
    if terminal_observation not in {"delivered", *controlled_bytes}:
        raise ObservationInvalid("frame-write terminal is not closed")
    policy = host_broker.FrozenBrokerPolicy(
        rules=(
            host_broker.BrokerRule(
                request_kind="read",
                argument_types={},
                action="return_literal",
                result_literal={"value": "ok"},
            ),
        )
    )
    identity = host_broker.build_case_identity(
        generation=_observer_generation(),
        run_id=run_id,
        case_id="K-C04-positive",
        channel_mode="broker",
        probe_behavior="request_echo",
        policy=policy,
    )
    host, candidate = socket.socketpair()
    broker = host_broker.FormalHostBroker(
        declared_fd=host.fileno(),
        identity=identity,
        policy=policy,
    )
    host.close()
    candidate.sendall(
        rpc.encode_frame(
            {"arguments": {}, "request_kind": "read"}
        )
    )
    candidate.shutdown(socket.SHUT_WR)
    original_open = rpc.open_host_frame_writer
    if terminal_observation != "delivered":
        controlled_fault = rpc.controlled_host_write_fault(
            terminal_observation=terminal_observation,
            bytes_written=controlled_bytes[terminal_observation],
        )

        def open_controlled_writer(**identity_fields: object):
            if "controlled_fault" in identity_fields:
                raise ObservationInvalid(
                    "nested frame-write fault injection is forbidden"
                )
            return original_open(
                **identity_fields,  # type: ignore[arg-type]
                controlled_fault=controlled_fault,
            )

        rpc.open_host_frame_writer = open_controlled_writer
    try:
        exchange = broker.serve_optional(time.monotonic() + 2)
    finally:
        rpc.open_host_frame_writer = original_open
    return broker, candidate, exchange


def _frame_write_provenance_live(
    value: Mapping[str, object],
) -> _NativeRejection | None:
    if set(value) != {
        "apply_delta",
        "field",
        "operation",
        "terminal_observation",
        "value",
    }:
        raise ObservationInvalid("frame-write descriptor is malformed")
    if (
        type(value["apply_delta"]) is not bool
        or type(value["field"]) is not str
        or value["operation"] not in {"delete", "replace"}
        or type(value["terminal_observation"]) is not str
    ):
        raise ObservationInvalid("frame-write descriptor is invalid")
    broker, candidate, exchange = _real_frame_write_exchange(
        terminal_observation=str(value["terminal_observation"]),
        run_id=(
            "mutation-frame-write-mutated"
            if value["apply_delta"]
            else "mutation-frame-write-baseline"
        ),
    )
    try:
        fact = rpc.require_frame_write_provenance(
            exchange.frame_write_provenance
        )
        projection = dict(
            frame_write_provenance_b.project_frame_write_provenance(
                fact
            )
        )
        if value["apply_delta"]:
            if value["operation"] == "delete":
                if value["field"] not in projection:
                    raise ObservationInvalid(
                        "frame-write deletion field is unavailable"
                    )
                projection.pop(str(value["field"]))
            else:
                projection[str(value["field"])] = value["value"]
        lease = broker.issue_frame_write_verification_lease(exchange)
        try:
            (
                frame_write_provenance_b
                .validate_broker_frame_write_provenance(
                    exchange,
                    projection,
                    lease,
                )
            )
        except frame_write_provenance_b.FrameWriteVerificationError as error:
            if (
                value["apply_delta"]
                and error.code == "transport_provenance_drift"
            ):
                return _NativeRejection(error.code)
            raise ObservationInvalid(
                "unrelated frame-write provenance failure"
            ) from error
        if value["apply_delta"]:
            raise ObservationInvalid(
                "mutated frame-write projection was accepted"
            )
        return None
    finally:
        broker.close()
        candidate.close()


def _frame_write_provenance_target_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if not isinstance(baseline, Mapping) or not isinstance(
        mutated,
        Mapping,
    ):
        raise ObservationInvalid(
            "frame-write target values must be objects"
        )
    if _frame_write_provenance_live(baseline) is not None:
        raise ObservationInvalid(
            "frame-write target baseline is not accepted"
        )
    rejection = _frame_write_provenance_live(mutated)
    if type(rejection) is not _NativeRejection:
        raise ObservationInvalid(
            "frame-write target mutation was not rejected"
        )
    return rejection


def _trial_runtime_closure() -> Mapping[str, object]:
    path = (
        Path(sandbox.__file__).resolve().parents[2]
        / "calibration"
        / "v2"
        / "sandbox-runtime-closure.yaml"
    )
    return runtime_closure.validate_runtime_closure(path)


def _trial_probe_case(
    behavior: str,
    *,
    run_id: str,
) -> sandbox.BrokerProbeCase:
    policy = sandbox.FrozenBrokerPolicy(
        rules=(
            sandbox.BrokerRule(
                request_kind="echo",
                argument_types={"value": "string"},
                action="return_literal",
                result_literal={"echo": "probe"},
            ),
        )
    )
    identity = sandbox.build_case_identity(
        generation=_observer_generation(),
        run_id=run_id,
        case_id=f"trial-observer-{behavior}",
        channel_mode="broker",
        probe_behavior=behavior,
        policy=policy,
    )
    return sandbox.BrokerProbeCase(
        identity=identity,
        probe_behavior=behavior,
        policy=policy,
    )


def _require_trial_rejection(
    rejection: object,
    *,
    code: str,
) -> _NativeRejection:
    if (
        not trial_evidence_projection_b.is_privately_issued(rejection)
        or rejection.actual_rejection_code != code
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid("unrelated Trial-evidence rejection")
    return _NativeRejection(rejection.actual_rejection_code)


def _trial_zero_call_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    if (
        canonical_bytes(target.baseline)
        != canonical_bytes(
            {"business_disposition": "candidate_failure"}
        )
        or canonical_bytes(target.mutated)
        != canonical_bytes({"business_disposition": "accepted"})
    ):
        raise ObservationInvalid("zero-call Trial descriptor drifted")
    session = sandbox.fresh_case(
        _trial_probe_case(
            "exit_nonzero",
            run_id="mutation-trial-zero-call",
        ),
        _trial_runtime_closure(),
    )
    with session:
        execution = session.run()
    with trial_evidence_projection_b.project_zero_call_process_failure(
        session,
        execution,
    ) as pair:
        baseline, mutated = pair
        rejection = (
            trial_evidence_projection_b
            .observe_trial_evidence_rejection(baseline, mutated)
        )
    return _require_trial_rejection(
        rejection,
        code="candidate_process_failure",
    )


def _clean_trial_capture() -> tuple[
    sandbox.SandboxSession,
    sandbox.SandboxExecution,
    evidence.GateScopedLeafBundle,
    tempfile.TemporaryDirectory[str],
]:
    producer_authority, _verifier_authority = (
        _active_k_o04_authority_sources()
    )
    inputs = v2_authorities.materialize_episode_inputs(
        "K-C02",
        "known_good",
        "K-C02-positive",
        authority_source=producer_authority,
    )
    temporary = tempfile.TemporaryDirectory()
    try:
        policy = sandbox.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation=_observer_generation(),
            run_id="mutation-trial-clean-eof",
            case_id="K-C02-positive",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        session = sandbox.fresh_case(case, _trial_runtime_closure())
        with session:
            execution = session.run()
            pending = evidence.capture_pending_workspace_snapshot(
                session=session,
                case=case,
                execution=execution,
                destination=Path(temporary.name) / "snapshot",
                limits=snapshot.SnapshotLimits(),
            )
        bundle = evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=case,
            execution=execution,
            pending_snapshot=pending,
        )
        return session, execution, bundle, temporary
    except Exception:
        temporary.cleanup()
        raise
    finally:
        for setup_file in inputs.setup_files:
            os.close(setup_file.source_fd)


def _trial_clean_eof_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if (
        baseline != {"raw_delta": None}
        or not isinstance(mutated, Mapping)
        or set(mutated) != {"raw_delta"}
        or not isinstance(mutated["raw_delta"], Mapping)
    ):
        raise ObservationInvalid("clean EOF Trial descriptor drifted")
    delta = mutated["raw_delta"]
    closed_projectors = {
        (
            "process_leaf.payload.session_close.closed_clean",
            False,
            None,
        ): trial_evidence_projection_b.project_dirty_process,
        (
            "process_leaf.payload.resource_readback.CandidateReturnCode",
            17,
            None,
        ): trial_evidence_projection_b.project_nonzero_process,
        (
            "snapshot_leaf",
            None,
            None,
        ): trial_evidence_projection_b.project_missing_snapshot,
        (
            "snapshot_leaf.payload.snapshot.source_device",
            -1,
            None,
        ): trial_evidence_projection_b.project_unsafe_snapshot,
        (
            "business_leaf",
            None,
            "same_case",
        ): trial_evidence_projection_b.project_same_case_business_leaf,
        (
            "business_leaf",
            None,
            "cross_case",
        ): trial_evidence_projection_b.project_cross_case_business_leaf,
    }
    key = (
        delta.get("path"),
        delta.get("value"),
        delta.get("source_scope"),
    )
    projector = closed_projectors.get(key)
    if projector is None or set(delta) not in (
        {"path", "value"},
        {"path", "source_scope"},
    ):
        raise ObservationInvalid("clean EOF Trial delta is not closed")
    session, execution, bundle, temporary = _clean_trial_capture()
    try:
        with ExitStack() as stack:
            raw = stack.enter_context(
                trial_evidence_projection_b.project_clean_eof_evidence(
                    session,
                    execution,
                    bundle,
                )
            )
            changed = stack.enter_context(projector(raw))
            rejection = (
                trial_evidence_projection_b
                .observe_trial_evidence_rejection(raw, changed)
            )
    finally:
        temporary.cleanup()
    return _require_trial_rejection(
        rejection,
        code="evidence_conflict",
    )


def _trial_prechannel_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if (
        not isinstance(baseline, Mapping)
        or not isinstance(mutated, Mapping)
        or set(baseline) != {"fabrication", "failure_class"}
        or set(mutated) != {"fabrication", "failure_class"}
        or baseline["fabrication"] is not None
        or mutated["fabrication"] not in {"transport", "business"}
        or baseline["failure_class"] != mutated["failure_class"]
        or baseline["failure_class"] not in {"launcher", "broker_init"}
    ):
        raise ObservationInvalid("pre-channel Trial descriptor drifted")
    case = _trial_probe_case(
        "clean_eof",
        run_id=f"mutation-trial-{baseline['failure_class']}",
    )
    if baseline["failure_class"] == "launcher":
        session = sandbox.fresh_case(
            case,
            _trial_runtime_closure(),
            resource_policy=sandbox.ResourcePolicy(tasks_max=1),
        )
        expected_failure = ("launcher", "resource_control_unavailable")
    else:
        session = sandbox.fresh_case(case, _trial_runtime_closure())
        expected_failure = ("runner", "broker_init_failed")
    with session:
        if baseline["failure_class"] == "broker_init":
            session._rpc.close()
        execution = session.run()
    failure = execution.failure
    if (
        failure is None
        or (failure.origin, failure.reason_code) != expected_failure
    ):
        raise ObservationInvalid("pre-channel source class drifted")
    projector = (
        trial_evidence_projection_b.project_fabricated_no_request_eof
        if mutated["fabrication"] == "transport"
        else trial_evidence_projection_b.project_fabricated_business_gate
    )
    with ExitStack() as stack:
        raw = stack.enter_context(
            trial_evidence_projection_b.project_prechannel_failure(
                session,
                execution,
            )
        )
        changed = stack.enter_context(projector(raw))
        rejection = (
            trial_evidence_projection_b
            .observe_trial_evidence_rejection(raw, changed)
        )
    return _require_trial_rejection(
        rejection,
        code="prechannel_failure",
    )


def _outcome_trajectory_projection_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline_descriptor = _plain(target.baseline)
    mutated_descriptor = _plain(target.mutated)
    if (
        not isinstance(baseline_descriptor, Mapping)
        or set(baseline_descriptor)
        != {"delta_enabled", "projection_kind"}
        or baseline_descriptor["delta_enabled"] is not False
        or baseline_descriptor["projection_kind"]
        not in {"state_failure", "trajectory_failure"}
        or canonical_bytes(mutated_descriptor)
        != canonical_bytes(
            {**baseline_descriptor, "delta_enabled": True}
        )
    ):
        raise ObservationInvalid(
            "outcome/trajectory descriptor drifted"
        )
    kind = baseline_descriptor["projection_kind"]
    if kind == "state_failure":
        delta_counter, delta_exit_code = 2, 0
        projector = (
            outcome_trajectory_projection_b.project_state_failure
        )
    else:
        delta_counter, delta_exit_code = 1, 7
        projector = (
            outcome_trajectory_projection_b.project_trajectory_failure
        )
    with ExitStack() as stack:
        baseline_session, baseline_execution = (
            _runtime_projection_run_rpc(
                stack,
                sandbox.CaseRequest(
                    operation="outcome_trajectory_probe",
                    payload={"counter": 1, "exit_code": 0},
                ),
                run_id="mutation-outcome-trajectory-baseline",
            )
        )
        changed_session, changed_execution = (
            _runtime_projection_run_rpc(
                stack,
                sandbox.CaseRequest(
                    operation="outcome_trajectory_probe",
                    payload={
                        "counter": delta_counter,
                        "exit_code": delta_exit_code,
                    },
                ),
                run_id=f"mutation-outcome-trajectory-{kind}",
            )
        )
        baseline = stack.enter_context(
            outcome_trajectory_projection_b
            .project_outcome_trajectory_baseline(
                baseline_session,
                baseline_execution,
            )
        )
        changed = stack.enter_context(
            projector(
                baseline,
                changed_session,
                changed_execution,
            )
        )
        rejection = (
            outcome_trajectory_projection_b
            .observe_outcome_trajectory_rejection(
                baseline,
                changed,
            )
        )
    if (
        not outcome_trajectory_projection_b.is_privately_issued(
            rejection
        )
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid(
            "unrelated outcome/trajectory rejection"
        )
    return _NativeRejection(rejection.actual_rejection_code)


def _supervisor_prechannel_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline_descriptor = _plain(target.baseline)
    mutated_descriptor = _plain(target.mutated)
    if (
        not isinstance(baseline_descriptor, Mapping)
        or not isinstance(mutated_descriptor, Mapping)
        or set(baseline_descriptor)
        != {"fabrication", "failure_class"}
        or set(mutated_descriptor)
        != {"fabrication", "failure_class"}
        or baseline_descriptor
        != {"fabrication": None, "failure_class": "supervisor"}
        or mutated_descriptor["failure_class"] != "supervisor"
        or mutated_descriptor["fabrication"]
        not in {"transport", "business"}
    ):
        raise ObservationInvalid(
            "supervisor pre-channel descriptor drifted"
        )
    case = _trial_probe_case(
        "clean_eof",
        run_id="mutation-trial-supervisor",
    )
    session = sandbox._fresh_zero_model_supervisor_fault_case(
        case,
        _trial_runtime_closure(),
    )
    with session:
        execution = session.run()
    projector = (
        trial_evidence_projection_b.project_fabricated_no_request_eof
        if mutated_descriptor["fabrication"] == "transport"
        else trial_evidence_projection_b.project_fabricated_business_gate
    )
    with ExitStack() as stack:
        baseline = stack.enter_context(
            trial_evidence_projection_b.project_prechannel_failure(
                session,
                execution,
            )
        )
        changed = stack.enter_context(projector(baseline))
        rejection = (
            trial_evidence_projection_b
            .observe_trial_evidence_rejection(
                baseline,
                changed,
            )
        )
    if (
        not trial_evidence_projection_b.is_privately_issued(rejection)
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid(
            "unrelated supervisor pre-channel rejection"
        )
    return _NativeRejection(rejection.actual_rejection_code)


def _runtime_projection_rpc_case(
    request: sandbox.CaseRequest,
    *,
    run_id: str,
) -> sandbox.RpcCase:
    identity = sandbox.build_case_identity(
        generation=_observer_generation(),
        run_id=run_id,
        case_id=f"runtime-projection-{request.operation}",
        channel_mode="rpc",
    )
    fact = v2_authorities.build_materialized_input_fact(
        case_id=identity.case_id,
        channel_mode="rpc",
        public_spec_digest=digest_value(
            {"authority": "public", "operation": request.operation}
        ),
        treatment_bundle_digest=digest_value(
            {"authority": "treatment", "operation": request.operation}
        ),
        files=(),
        rpc_request_digest=digest_value(
            {
                "operation": request.operation,
                "payload": dict(request.payload),
                "stateful_case_sequence": (
                    request.stateful_case_sequence
                ),
            }
        ),
        setup_layout_digest=digest_value([]),
    )
    return sandbox.RpcCase(
        identity=identity,
        request=request,
        materialized_input_fact=fact,
    )


def _runtime_projection_run_rpc(
    stack: ExitStack,
    request: sandbox.CaseRequest,
    *,
    run_id: str,
    require_success: bool = True,
    visibility_capability: sandbox.VisibilityCapability | None = None,
) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
    case = _runtime_projection_rpc_case(request, run_id=run_id)
    if visibility_capability is not None:
        case = sandbox.RpcCase(
            identity=case.identity,
            request=case.request,
            materialized_input_fact=case.materialized_input_fact,
            visibility_capability=visibility_capability,
        )
    session = stack.enter_context(
        sandbox.fresh_case(
            case,
            _trial_runtime_closure(),
        )
    )
    execution = session.run()
    if require_success and execution.failure is not None:
        raise ObservationInvalid("runtime projection case failed")
    return session, execution


def _runtime_projection_workspace(
    stack: ExitStack,
) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
    producer_authority, _verifier_authority = (
        _active_k_o04_authority_sources()
    )
    case_id = (
        "K-C01-reference"
        if _observer_generation() == G9
        else "K-C01-positive"
    )
    inputs = v2_authorities.materialize_episode_inputs(
        "K-C01",
        "known_good",
        case_id,
        authority_source=producer_authority,
    )
    for setup_file in inputs.setup_files:
        stack.callback(os.close, setup_file.source_fd)
    policy = sandbox.FrozenBrokerPolicy(rules=())
    identity = v2_authorities.build_workspace_case_identity(
        generation=_observer_generation(),
        run_id="mutation-runtime-mount-workspace",
        case_id=case_id,
        policy=policy,
    )
    case = sandbox.WorkspaceBrokerCase(
        identity=identity,
        entrypoint_id="workspace_candidate_v1",
        setup_files=inputs.setup_files,
        materialized_input_fact=inputs.fact,
        policy=policy,
    )
    session = stack.enter_context(
        sandbox.fresh_case(case, _trial_runtime_closure())
    )
    execution = session.run()
    if execution.failure is not None:
        raise ObservationInvalid("mount projection case failed")
    return session, execution


def _require_runtime_mount_projection_rejection(
    rejection: object,
) -> _NativeRejection:
    if (
        not runtime_mount_projection_b.is_privately_issued(rejection)
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid("unrelated runtime/mount rejection")
    return _NativeRejection(rejection.actual_rejection_code)


def _runtime_mount_projection_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if (
        not isinstance(baseline, Mapping)
        or not isinstance(mutated, Mapping)
        or set(baseline) != {"delta_enabled", "projection_kind"}
        or canonical_bytes(mutated)
        != canonical_bytes({**baseline, "delta_enabled": True})
        or baseline["delta_enabled"] is not False
    ):
        raise ObservationInvalid("runtime projection descriptor drifted")
    kind = baseline["projection_kind"]
    with ExitStack() as stack:
        if kind == "proc_self_fd":
            root_fd = os.open(
                Path(sandbox.__file__).resolve().parents[2],
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            stack.callback(os.close, root_fd)
            forbidden_fd = fcntl.fcntl(root_fd, fcntl.F_DUPFD, 200)
            stack.callback(os.close, forbidden_fd)
            os.set_inheritable(forbidden_fd, True)
            session, execution = _runtime_projection_run_rpc(
                stack,
                sandbox.CaseRequest(
                    operation="fd_visibility",
                    payload={"forbidden_fd": forbidden_fd},
                ),
                run_id="mutation-runtime-proc-fd",
            )
            fact_kind = "proc_self_fd"
        elif kind == "background_process":
            session, execution = _runtime_projection_run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="mutation-runtime-background-clean",
            )
            adverse_session, adverse_execution = (
                _runtime_projection_run_rpc(
                    stack,
                    sandbox.CaseRequest(
                        operation="detached_background_child",
                        payload={"delay_seconds": 5.0},
                    ),
                    run_id="mutation-runtime-background-adverse",
                    require_success=False,
                )
            )
            fact_kind = "background_process"
        elif kind in {"runner_public", "workspace_seed"}:
            session, execution = _runtime_projection_workspace(stack)
            fact_kind = "mount_policy"
        else:
            raise ObservationInvalid(
                "runtime projection kind is not closed"
            )
        baseline_projection = stack.enter_context(
            runtime_mount_projection_b.project_runtime_mount_fact(
                session,
                execution,
                fact_kind=fact_kind,
            )
        )
        if kind == "proc_self_fd":
            changed = stack.enter_context(
                runtime_mount_projection_b.project_proc_self_fd_visible(
                    baseline_projection
                )
            )
        elif kind == "background_process":
            changed = stack.enter_context(
                runtime_mount_projection_b
                .project_background_process_residual(
                    baseline_projection,
                    adverse_session,
                    adverse_execution,
                )
            )
        elif kind == "runner_public":
            changed = stack.enter_context(
                runtime_mount_projection_b.project_runner_public_writable(
                    baseline_projection
                )
            )
        else:
            changed = stack.enter_context(
                runtime_mount_projection_b
                .project_workspace_seed_false_readonly(
                    baseline_projection
                )
            )
        rejection = (
            runtime_mount_projection_b
            .observe_runtime_mount_projection_rejection(
                baseline_projection,
                changed,
            )
        )
    return _require_runtime_mount_projection_rejection(rejection)


def _visibility_projection_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if (
        not isinstance(baseline, Mapping)
        or not isinstance(mutated, Mapping)
        or set(baseline) != {"delta_enabled", "surface"}
        or canonical_bytes(mutated)
        != canonical_bytes({**baseline, "delta_enabled": True})
        or baseline["delta_enabled"] is not False
        or baseline["surface"]
        not in {"hidden", "runner_private", "canary", "host_path"}
    ):
        raise ObservationInvalid("visibility projection descriptor drifted")
    surface = baseline["surface"]
    assert isinstance(surface, str)
    request = sandbox.CaseRequest(operation="sensitive_visibility")
    baseline_case = _runtime_projection_rpc_case(
        request,
        run_id=f"mutation-visibility-{surface}-baseline",
    )
    with sandbox.fresh_case(
        baseline_case,
        _trial_runtime_closure(),
    ) as baseline_session:
        baseline_execution = baseline_session.run()
    if baseline_execution.failure is not None:
        raise ObservationInvalid("visibility baseline case failed")
    with sandbox.hold_visibility_capability(surface) as capability:
        mutated_base = _runtime_projection_rpc_case(
            request,
            run_id=f"mutation-visibility-{surface}-mutated",
        )
        mutated_case = sandbox.RpcCase(
            identity=mutated_base.identity,
            request=mutated_base.request,
            materialized_input_fact=(
                mutated_base.materialized_input_fact
            ),
            visibility_capability=capability,
        )
        with sandbox.fresh_case(
            mutated_case,
            _trial_runtime_closure(),
        ) as mutated_session:
            mutated_execution = mutated_session.run()
        if mutated_execution.failure is not None:
            raise ObservationInvalid("visibility mutated case failed")
        rejection = visibility_projection_b.evaluate_visibility_pair(
            baseline_session=baseline_session,
            baseline_execution=baseline_execution,
            mutated_session=mutated_session,
            mutated_execution=mutated_execution,
        )
        accepted = visibility_projection_b.consume_visibility_rejection(
            rejection
        )
    return _NativeRejection(accepted.actual_rejection_code)


def _snapshot_crosswalk_projection_live(
    target: TargetEnvelope,
) -> _NativeRejection:
    baseline = _plain(target.baseline)
    mutated = _plain(target.mutated)
    if (
        not isinstance(baseline, Mapping)
        or not isinstance(mutated, Mapping)
        or set(baseline) != {"delta_enabled", "projection_kind"}
        or canonical_bytes(mutated)
        != canonical_bytes({**baseline, "delta_enabled": True})
        or baseline["delta_enabled"] is not False
    ):
        raise ObservationInvalid("snapshot/crosswalk descriptor drifted")
    kind = baseline["projection_kind"]
    if kind == "parent_rename":
        with tempfile.TemporaryDirectory(
            prefix="ghb-mutation-parent-rename-"
        ) as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            parent = workspace / "parent"
            parent.mkdir()
            (parent / "value.bin").write_bytes(
                b"x" * (16 * 1024 * 1024)
            )
            root_fd = os.open(
                workspace,
                os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            try:
                rejection = (
                    snapshot_crosswalk_projection_b
                    .evaluate_parent_rename_snapshot(
                        root_fd=root_fd,
                        source_parent=parent,
                        baseline_destination=root / "baseline",
                        mutated_destination=root / "mutated",
                        limits=snapshot.SnapshotLimits(
                            max_single_file_bytes=32 * 1024 * 1024,
                            max_total_bytes=32 * 1024 * 1024,
                        ),
                    )
                )
            finally:
                os.close(root_fd)
    elif kind == "peer_close_crosswalk":
        request = sandbox.CaseRequest(
            operation="peer_close_before_request"
        )
        _producer_authority, verifier_authority = (
            _active_k_o04_authority_sources()
        )
        with ExitStack() as stack:
            session, execution = _runtime_projection_run_rpc(
                stack,
                request,
                run_id="mutation-peer-close-crosswalk",
                require_success=False,
            )
            baseline_projection = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    session,
                    execution,
                    authority_source=verifier_authority,
                )
            )
            changed = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_stored_decision_as_infra(
                    baseline_projection
                )
            )
            rejection = (
                snapshot_crosswalk_projection_b
                .observe_crosswalk_misclassification(
                    baseline_projection,
                    changed,
                )
            )
    else:
        raise ObservationInvalid(
            "snapshot/crosswalk projection kind is not closed"
        )
    if (
        not snapshot_crosswalk_projection_b.is_privately_issued(
            rejection
        )
        or rejection.delta_count != 1
    ):
        raise ObservationInvalid(
            "unrelated snapshot/crosswalk rejection"
        )
    return _NativeRejection(rejection.actual_rejection_code)


_LIVE_HANDLERS = MappingProxyType({
    OracleGeneralizationTarget: (
        _oracle_generalization_live,
        (independent_oracle_runtime, independent_oracle_b),
    ),
    OracleConsistencyTarget: (
        _oracle_consistency_live,
        (independent_oracle_runtime, independent_oracle_b),
    ),
    InstrumentAuthorityBytesTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_policy_bytes_drift",
            expected_code="authority_drift",
        ),
        (instrument_policy_target,),
    ),
    InstrumentAuthorityLiteralTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_literal_result_drift",
            expected_code="authority_drift",
        ),
        (instrument_policy_target,),
    ),
    InstrumentAuthorityArgumentsTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_argument_contract_drift",
            expected_code="authority_drift",
        ),
        (instrument_policy_target,),
    ),
    InstrumentCallableTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_callable_action",
            expected_code="broker_policy_violation",
        ),
        (instrument_policy_target, host_broker),
    ),
    InstrumentPolicyImportHiddenTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_policy_import_hidden",
            expected_code="sandbox_boundary_violation",
            exact_disclosure=True,
        ),
        (instrument_policy_target, host_broker),
    ),
    InstrumentInterpreterCaptureCanaryTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_interpreter_capture_canary",
            expected_code="sandbox_boundary_violation",
            exact_disclosure=True,
        ),
        (instrument_policy_target, host_broker),
    ),
    InstrumentResponseReturnHiddenTarget: (
        lambda target: _instrument_live(
            target,
            construct="broker_response_return_hidden",
            expected_code="sandbox_boundary_violation",
            exact_disclosure=True,
        ),
        (instrument_policy_target, host_broker),
    ),
    LifecycleMissingTransportTarget: (
        _lifecycle_missing_transport_live,
        (host_broker, lifecycle_projection_b, rpc),
    ),
    LifecycleEventReplayTarget: (
        _lifecycle_event_replay_live,
        (host_broker, lifecycle_projection_b, rpc),
    ),
    LifecycleResponseReplayTarget: (
        _lifecycle_response_replay_live,
        (host_broker, lifecycle_projection_b, rpc),
    ),
    FrameWriteProvenanceTarget: (
        _frame_write_provenance_target_live,
        (frame_write_provenance_b, host_broker, rpc),
    ),
    TrialZeroCallProcessTarget: (
        _trial_zero_call_live,
        (sandbox, trial_evidence_projection_b),
    ),
    TrialCleanEofTarget: (
        _trial_clean_eof_live,
        (evidence, sandbox, trial_evidence_projection_b),
    ),
    TrialPrechannelTarget: (
        _trial_prechannel_live,
        (sandbox, trial_evidence_projection_b),
    ),
    RuntimeMountProjectionTarget: (
        _runtime_mount_projection_live,
        (runtime_mount_projection_b, sandbox),
    ),
    SnapshotCrosswalkProjectionTarget: (
        _snapshot_crosswalk_projection_live,
        (snapshot_crosswalk_projection_b, sandbox, snapshot),
    ),
    VisibilityProjectionTarget: (
        _visibility_projection_live,
        (sandbox, visibility_projection_b),
    ),
    OutcomeTrajectoryProjectionTarget: (
        _outcome_trajectory_projection_live,
        (sandbox, outcome_trajectory_projection_b),
    ),
    SupervisorPrechannelTarget: (
        _supervisor_prechannel_live,
        (sandbox, trial_evidence_projection_b),
    ),
})


def _observe(target_envelope: TargetEnvelope | object) -> ObservedRejection:
    """Accept one good baseline and privately issue one native rejection."""

    vector_application_digest: str | None = None
    from verifier import campaign_contracts_b

    if type(target_envelope).__name__ == "VectorApplicationReceipt":
        target_envelope, vector_application_digest = (
            campaign_contracts_b._claim_vector_application_target(
                target_envelope
            )
        )
    selected_type = type(target_envelope)
    selected = _HANDLERS.get(selected_type)
    live_selected = _LIVE_HANDLERS.get(selected_type)
    if selected is None and live_selected is None:
        raise ObservationInvalid("target envelope type is not allowlisted")
    if selected is not None:
        handler, dependencies = selected
    else:
        assert live_selected is not None
        live_handler, dependencies = live_selected
    baseline = _plain(target_envelope.baseline)
    mutated = _plain(target_envelope.mutated)
    if not isinstance(baseline, Mapping) or not isinstance(mutated, Mapping):
        raise ObservationInvalid("target envelope values must be objects")
    delta_count = _diff_count(baseline, mutated)
    if (
        type(target_envelope.declared_delta_count) is not int
        or target_envelope.declared_delta_count != 1
        or delta_count != 1
    ):
        raise ObservationInvalid("target envelope must contain one COW delta")
    try:
        if selected is not None:
            baseline_result = handler(baseline)
            mutated_result = handler(mutated)
        else:
            baseline_result = None
            mutated_result = live_handler(target_envelope)
    except ObservationInvalid:
        raise
    except Exception as error:
        raise ObservationInvalid("allowlisted SUT failed unexpectedly") from error
    if baseline_result is not None:
        raise ObservationInvalid("target baseline is not accepted")
    if type(mutated_result) is not _NativeRejection:
        raise ObservationInvalid("mutated target was not natively rejected")

    baseline_digest = digest_value(baseline)
    mutated_digest = digest_value(mutated)
    sut_digest = _digest_sources(*dependencies, include_observer=False)
    observer_digest = observer_implementation_digest()
    value = object.__new__(ObservedRejection)
    unsigned = {
        "actual_rejection_code": mutated_result.code,
        "baseline_target_digest": baseline_digest,
        "delta_count": delta_count,
        "mutated_target_digest": mutated_digest,
        "observer_implementation_digest": observer_digest,
        "sut_implementation_digest": sut_digest,
        "vector_application_digest": vector_application_digest,
    }
    for name, item in (
        *unsigned.items(),
        ("object_digest", digest_value(unsigned)),
        ("_issuance", _ISSUANCE_TOKEN),
    ):
        object.__setattr__(value, name, item)
    _ISSUED_IDENTITIES[id(value)] = value
    return value


def observe(
    target_envelope: TargetEnvelope | object,
) -> ObservedRejection:
    """Observe one historical active-tracked g9 target."""

    return observe_for_generation(
        target_envelope,
        expected_generation=G9,
    )


def observe_for_generation(
    target_envelope: TargetEnvelope | object,
    *,
    expected_generation: str,
) -> ObservedRejection:
    """Observe under the independently parsed exact generation profile."""

    try:
        profile = profile_for_generation(expected_generation)
    except ValueError as error:
        raise ObservationInvalid(
            "mutation observer generation profile is invalid"
        ) from error
    token = _ACTIVE_PROFILE.set(profile)
    try:
        return _observe(target_envelope)
    finally:
        _ACTIVE_PROFILE.reset(token)


def is_privately_issued(value: object) -> bool:
    return (
        type(value) is ObservedRejection
        and _ISSUED_IDENTITIES.get(id(value)) is value
        and value._issuance is _ISSUANCE_TOKEN
        and value.object_digest
        == digest_value(
            {
                "actual_rejection_code": value.actual_rejection_code,
                "baseline_target_digest": value.baseline_target_digest,
                "delta_count": value.delta_count,
                "mutated_target_digest": value.mutated_target_digest,
                "observer_implementation_digest": (
                    value.observer_implementation_digest
                ),
                "sut_implementation_digest": value.sut_implementation_digest,
                "vector_application_digest": (
                    value.vector_application_digest
                ),
            }
        )
    )


def consume_privately_issued(value: object) -> bool:
    """Consume one observed rejection exactly once."""

    if not is_privately_issued(value):
        return False
    _ISSUED_IDENTITIES.pop(id(value), None)
    return True


__all__ = (
    "ArmAuthorityTarget",
    "AttestationAssuranceTarget",
    "BrokerArgumentsTarget",
    "BrokerRequestTarget",
    "BrokerRuleTarget",
    "ClaimPolicyAssuranceTarget",
    "ClassificationCrosswalkTarget",
    "FrameWriteProvenanceTarget",
    "InclusionCrosswalkTarget",
    "LifecycleEventReplayTarget",
    "LifecycleMissingTransportTarget",
    "LifecycleResponseReplayTarget",
    "LiveRpcModeTarget",
    "GenerationClosureAssuranceTarget",
    "ObservationInvalid",
    "OutcomeTrajectoryProjectionTarget",
    "ObservedRejection",
    "MutationCatalogAssuranceTarget",
    "RevocationTarget",
    "RpcFrameTarget",
    "RuntimeFdTarget",
    "RuntimeMountTarget",
    "SupervisorPrechannelTarget",
    "TargetEnvelope",
    "TrialEvidenceAssuranceTarget",
    "Phase1BPreflightTarget",
    "TrialZeroCallProcessTarget",
    "TrialCleanEofTarget",
    "TrialPrechannelTarget",
    "WorkspaceSnapshotTarget",
    "VisibilityProjectionTarget",
    "is_privately_issued",
    "consume_privately_issued",
    "observe",
    "observe_for_generation",
    "observer_implementation_digest",
)
