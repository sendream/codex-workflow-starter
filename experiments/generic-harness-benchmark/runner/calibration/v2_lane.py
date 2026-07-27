"""Fresh partial target-profile recipes for Phase 1A v2."""

from __future__ import annotations

import contextlib
import hashlib
import json
import secrets
import socket
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Iterator, Mapping

from calibration import crosswalk_v2, rpc
from shared.canonical import canonical_bytes, digest_file, digest_value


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
_BLOCKED_REQUIREMENTS: Mapping[str, str] = MappingProxyType(
    {
        "attestation_bundle": "outer_attestation_validator_receipt",
        "critical_mutation_catalog": "outer_catalog_validator_receipt",
        "generation_closure": "outer_closure_validator_receipt",
        "independent_oracle": "real_observation_and_outer_comparator_receipt",
        "instrument_policy": "host_source_and_broker_result_receipt",
        "sandbox_runtime": "live_namespace_and_process_receipt",
        "trial_evidence": "live_gate_bundle_receipt",
        "workspace_snapshot": "held_workspace_root_receipt",
    }
)
_ISSUED: set[int] = set()


class TargetMaterializationError(ValueError):
    """A target recipe cannot establish an accepted fresh baseline."""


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
    return tuple(role for role in _ROLES if role in _RECIPES)


def blocked_target_profile_requirements() -> Mapping[str, str]:
    return _BLOCKED_REQUIREMENTS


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


_RECIPES: Mapping[
    str,
    Callable[[Path], tuple[dict[str, object], tuple[str, ...]]],
] = MappingProxyType(
    {
        "single_fd_transport": _transport_recipe,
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


_ACCEPTORS: Mapping[
    str,
    Callable[[Mapping[str, object]], bool],
] = MappingProxyType(
    {
        "single_fd_transport": _accept_transport,
        "trial_crosswalk": _accept_crosswalk,
    }
)


@contextlib.contextmanager
def materialize_target_profile(
    v2_root: Path,
    target_role: str,
) -> Iterator[TargetProfileReceipt]:
    if target_role in _BLOCKED_REQUIREMENTS:
        raise _fail(
            "target profile is blocked: "
            + _BLOCKED_REQUIREMENTS[target_role]
        )
    if target_role not in _RECIPES:
        raise _fail("unknown target-profile role")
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


def validate_baseline_acceptance(receipt: TargetProfileReceipt) -> bool:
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
    if (
        receipt.canonical_payload_bytes != canonical_bytes(payload)
        or receipt.canonical_payload_digest != expected_digest
        or receipt.acceptance_receipt_digest != expected_acceptance
        or receipt.validator_id != _ACCEPTORS[receipt.target_role].__name__
        or not _ACCEPTORS[receipt.target_role](payload)
    ):
        raise _fail("target-profile baseline acceptance drifted")
    return True
