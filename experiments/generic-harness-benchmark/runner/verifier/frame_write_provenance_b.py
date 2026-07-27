"""Independent truth-table checks for sealed Host frame-write facts."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from types import MappingProxyType

from calibration import rpc


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_FIELDS = frozenset(
    {
        "absolute_deadline_identity",
        "bytes_written",
        "case_id",
        "channel_contract_digest",
        "channel_established",
        "channel_mode",
        "generation",
        "intended_frame_digest",
        "intended_frame_size",
        "invocation_nonce",
        "object_digest",
        "run_id",
        "state",
        "terminal_observation",
    }
)
_TERMINAL_TO_STATE = {
    "delivered": "delivered",
    "deadline_expired": "timed_out",
    "epipe": "peer_closed",
    "econnreset": "peer_closed",
    "pollhup": "peer_closed",
    "prechannel_failure": "host_transport_failed",
    "host_transport_failure": "host_transport_failed",
}


class FrameWriteVerificationError(ValueError):
    """A persisted frame-write projection diverges from the Host fact."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _fail(message: str) -> None:
    raise FrameWriteVerificationError(
        "transport_provenance_drift",
        message,
    )


def _payload(value: Mapping[str, object]) -> dict[str, object]:
    return {
        name: value[name]
        for name in sorted(_FIELDS - {"object_digest"})
    }


def _digest(value: Mapping[str, object]) -> str:
    return (
        "sha256:"
        + hashlib.sha256(rpc.canonical_json_bytes(_payload(value))).hexdigest()
    )


def _fact_value(fact: rpc.FrameWriteProvenance) -> dict[str, object]:
    return {
        "absolute_deadline_identity": fact.absolute_deadline_identity,
        "bytes_written": fact.bytes_written,
        "case_id": fact.case_id,
        "channel_contract_digest": fact.channel_contract_digest,
        "channel_established": fact.channel_established,
        "channel_mode": fact.channel_mode,
        "generation": fact.generation,
        "intended_frame_digest": fact.intended_frame_digest,
        "intended_frame_size": fact.intended_frame_size,
        "invocation_nonce": fact.invocation_nonce,
        "object_digest": fact.object_digest,
        "run_id": fact.run_id,
        "state": fact.state,
        "terminal_observation": fact.terminal_observation,
    }


def _validate_truth(value: Mapping[str, object]) -> None:
    terminal = value["terminal_observation"]
    state = value["state"]
    channel_established = value["channel_established"]
    size = value["intended_frame_size"]
    written = value["bytes_written"]
    if (
        type(value["absolute_deadline_identity"]) is not str
        or _DIGEST.fullmatch(value["absolute_deadline_identity"]) is None
        or type(value["generation"]) is not str
        or not value["generation"]
        or type(value["run_id"]) is not str
        or not value["run_id"]
        or type(value["case_id"]) is not str
        or not value["case_id"]
        or value["channel_mode"] not in {"rpc", "broker"}
        or type(value["channel_contract_digest"]) is not str
        or _DIGEST.fullmatch(value["channel_contract_digest"]) is None
        or type(value["invocation_nonce"]) is not str
        or re.fullmatch(r"[0-9a-f]{64}", value["invocation_nonce"]) is None
        or type(value["intended_frame_digest"]) is not str
        or _DIGEST.fullmatch(value["intended_frame_digest"]) is None
        or type(channel_established) is not bool
        or type(terminal) is not str
        or _TERMINAL_TO_STATE.get(terminal) != state
        or type(size) is not int
        or size <= 0
        or type(written) is not int
        or written < 0
        or written > size
        or (terminal == "delivered" and written != size)
        or (
            terminal
            in {
                "delivered",
                "deadline_expired",
                "epipe",
                "econnreset",
                "pollhup",
                "host_transport_failure",
            }
            and not channel_established
        )
        or (
            terminal == "prechannel_failure"
            and (channel_established or written != 0)
        )
        or type(value["object_digest"]) is not str
        or value["object_digest"] != _digest(value)
    ):
        _fail("frame-write terminal truth table is inconsistent")


def project_frame_write_provenance(
    fact: rpc.FrameWriteProvenance,
) -> Mapping[str, object]:
    """Project a sealed fact without adding a verdict field."""

    selected = rpc.require_frame_write_provenance(fact)
    value = _fact_value(selected)
    _validate_truth(value)
    return MappingProxyType(value)


def validate_frame_write_provenance(
    fact: rpc.FrameWriteProvenance,
    projection: Mapping[str, object],
) -> None:
    """Bind one persisted raw projection to the sealed Host observation."""

    try:
        selected = rpc.require_frame_write_provenance(fact)
    except rpc.RpcError as error:
        _fail("frame-write fact is not Host-issued")
        raise AssertionError from error
    if not isinstance(projection, Mapping) or set(projection) != _FIELDS:
        _fail("frame-write projection fields are not exact")
    _validate_truth(projection)
    if dict(projection) != _fact_value(selected):
        _fail("frame-write projection changed after Host issuance")


def validate_broker_frame_write_provenance(
    exchange: object,
    projection: Mapping[str, object],
    current_lease: object,
) -> None:
    """Bind a Formal Broker response fact to its sealed write observation."""

    from calibration import host_broker

    if not isinstance(exchange, host_broker.BrokerExchange):
        _fail("Broker exchange is not a typed Host value")
    try:
        lease = host_broker.consume_frame_write_verification_lease(
            current_lease
        )
    except host_broker.BrokerContractError as error:
        _fail("current Host frame-write lease is invalid")
        raise AssertionError from error
    provenance = exchange.frame_write_provenance
    if provenance is None:
        _fail("Broker exchange has no frame-write provenance")
    validate_frame_write_provenance(provenance, projection)
    fact = exchange.transport_fact
    selected = rpc.require_frame_write_provenance(provenance)
    binding_payload = {
        "identity": {
            "case_id": fact.identity.case_id,
            "channel_contract_digest": (
                fact.identity.channel_contract_digest
            ),
            "channel_mode": fact.identity.channel_mode,
            "generation": fact.identity.generation,
            "run_id": fact.identity.run_id,
        },
        "intended_response_frame_digest": (
            fact.intended_response_frame_digest
        ),
        "intended_response_frame_size": (
            fact.intended_response_frame_size
        ),
        "invocation_nonce": selected.invocation_nonce,
        "provenance_digest": selected.object_digest,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }
    expected_binding_digest = (
        "sha256:"
        + hashlib.sha256(
            rpc.canonical_json_bytes(binding_payload)
        ).hexdigest()
    )
    if (
        lease.generation != fact.identity.generation
        or lease.run_id != fact.identity.run_id
        or lease.case_id != fact.identity.case_id
        or lease.channel_mode != fact.identity.channel_mode
        or lease.channel_contract_digest
        != fact.identity.channel_contract_digest
        or lease.transport_fact_digest != fact.object_digest
        or lease.frame_write_provenance_digest
        != selected.object_digest
        or lease.frame_write_invocation_nonce
        != selected.invocation_nonce
        or fact.response_state != selected.state
        or fact.identity.generation != selected.generation
        or fact.identity.run_id != selected.run_id
        or fact.identity.case_id != selected.case_id
        or fact.identity.channel_mode != selected.channel_mode
        or fact.identity.channel_contract_digest
        != selected.channel_contract_digest
        or fact.frame_write_provenance_digest != selected.object_digest
        or fact.frame_write_invocation_nonce != selected.invocation_nonce
        or fact.frame_write_binding_digest != expected_binding_digest
        or fact.intended_response_frame_digest
        != selected.intended_frame_digest
        or fact.intended_response_frame_size
        != selected.intended_frame_size
        or fact.response_bytes_written != selected.bytes_written
        or not exchange.response_present
        or len(exchange.response_bytes) != selected.intended_frame_size
        or "sha256:"
        + hashlib.sha256(exchange.response_bytes).hexdigest()
        != selected.intended_frame_digest
    ):
        _fail("Broker response and frame-write provenance diverge")


__all__ = (
    "FrameWriteVerificationError",
    "project_frame_write_provenance",
    "validate_broker_frame_write_provenance",
    "validate_frame_write_provenance",
)
