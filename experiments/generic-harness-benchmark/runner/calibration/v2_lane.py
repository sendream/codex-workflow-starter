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


class TargetMaterializationError(ValueError):
    """A target recipe cannot establish an accepted fresh baseline."""


@dataclass(frozen=True, slots=True)
class Phase1ASuiteBuild:
    manifest: object
    campaign_digest: str
    instrument_policy_digest: str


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
    return campaign_contracts.compile_campaign_requirements(contract)


def _phase1a_business_gates() -> list[dict[str, object]]:
    return [
        {
            "gate_id": "oracle-fact-present",
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "predicate_id": "step_exists",
            "predicate_expression": {
                "predicate_id": "step_exists",
                "selector": {"tool_or_component_ref": "oracle-fact"},
            },
            "expected_boolean": True,
            "ordered_leaf_selectors": [
                {
                    "leaf_kind": "oracle_literal",
                    "media_type": (
                        "application/vnd.ghb.oracle-literal+json"
                    ),
                    "role": "oracle-fact",
                }
            ],
        },
        {
            "gate_id": "trajectory-profile-present",
            "claim_id": "trajectory-complete-for-attribution",
            "claim_type": "trajectory_complete_for_attribution",
            "predicate_id": "step_exists",
            "predicate_expression": {
                "predicate_id": "step_exists",
                "selector": {
                    "tool_or_component_ref": "trajectory-profile"
                },
            },
            "expected_boolean": True,
            "ordered_leaf_selectors": [
                {
                    "leaf_kind": "oracle_literal",
                    "media_type": (
                        "application/vnd.ghb.oracle-literal+json"
                    ),
                    "role": "trajectory-profile",
                }
            ],
        },
    ]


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
