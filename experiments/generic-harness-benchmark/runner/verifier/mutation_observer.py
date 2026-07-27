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
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, TypeAlias

from calibration import (
    crosswalk_v2,
    host_broker,
    revocation,
    rpc,
    runtime_closure,
    snapshot,
)
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import assurance_targets_v2, verifier_b


class ObservationInvalid(ValueError):
    """A target cannot produce one unambiguous native rejection."""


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


TargetEnvelope: TypeAlias = (
    RuntimeFdTarget
    | RuntimeMountTarget
    | WorkspaceSnapshotTarget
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
        runtime_closure.build_bwrap_argv(
            value["closure"],  # type: ignore[arg-type]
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
    if set(value) != {"closure"} or not isinstance(
        value["closure"], Mapping
    ):
        raise ObservationInvalid("Runtime mount target is malformed")
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "runtime.json"
        path.write_bytes(canonical_bytes(value["closure"]))
        try:
            runtime_closure.validate_runtime_closure(path)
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
        generation="ghb-calibration-v2",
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
        verifier_b.validate_critical_mutation_catalog_authority(value)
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
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        if error.code == "derived_leaf_forbidden":
            return _NativeRejection(error.code)
        raise ObservationInvalid(
            "unrelated Trial Evidence failure"
        ) from error
    return None


_HANDLERS = MappingProxyType({
    RuntimeFdTarget: (_runtime_fd, (runtime_closure,)),
    RuntimeMountTarget: (_runtime_mount, (runtime_closure,)),
    WorkspaceSnapshotTarget: (_workspace_snapshot, (snapshot,)),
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
})


def observe(target_envelope: TargetEnvelope) -> ObservedRejection:
    """Accept one good baseline and privately issue one native rejection."""

    selected_type = type(target_envelope)
    selected = _HANDLERS.get(selected_type)
    if selected is None:
        raise ObservationInvalid("target envelope type is not allowlisted")
    handler, dependencies = selected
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
        baseline_result = handler(baseline)
        mutated_result = handler(mutated)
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
    }
    for name, item in (
        *unsigned.items(),
        ("object_digest", digest_value(unsigned)),
        ("_issuance", _ISSUANCE_TOKEN),
    ):
        object.__setattr__(value, name, item)
    _ISSUED_IDENTITIES[id(value)] = value
    return value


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
            }
        )
    )


__all__ = (
    "AttestationAssuranceTarget",
    "BrokerArgumentsTarget",
    "BrokerRequestTarget",
    "BrokerRuleTarget",
    "ClaimPolicyAssuranceTarget",
    "ClassificationCrosswalkTarget",
    "InclusionCrosswalkTarget",
    "GenerationClosureAssuranceTarget",
    "ObservationInvalid",
    "ObservedRejection",
    "MutationCatalogAssuranceTarget",
    "RevocationTarget",
    "RpcFrameTarget",
    "RuntimeFdTarget",
    "RuntimeMountTarget",
    "TargetEnvelope",
    "TrialEvidenceAssuranceTarget",
    "WorkspaceSnapshotTarget",
    "is_privately_issued",
    "observe",
    "observer_implementation_digest",
)
