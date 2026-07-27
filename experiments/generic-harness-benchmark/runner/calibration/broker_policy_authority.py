"""Canonical data-only authority loader for Formal Host Broker policies."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

from calibration import host_broker, rpc


class BrokerPolicyAuthorityError(ValueError):
    """A Broker policy authority does not bind its source, digest and policy."""

    code = "authority_drift"


def _digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def issue_broker_policy_authority(
    policy: Mapping[str, object],
    *,
    source_bytes: bytes | None = None,
) -> dict[str, object]:
    """Issue canonical policy source used by the normal authority loader."""

    selected = dict(policy)
    encoded = (
        rpc.canonical_json_bytes(selected)
        if source_bytes is None
        else bytes(source_bytes)
    )
    return {
        "authority_kind": "instrument_broker_policy",
        "policy": selected,
        "policy_digest": _digest_bytes(encoded),
        "policy_source_hex": encoded.hex(),
    }


def load_broker_policy_authority(
    authority: object,
) -> host_broker.FrozenBrokerPolicy:
    """Validate one authority and construct the production Broker policy."""

    if (
        type(authority) is not dict
        or set(authority)
        != {
            "authority_kind",
            "policy",
            "policy_digest",
            "policy_source_hex",
        }
        or authority["authority_kind"] != "instrument_broker_policy"
        or type(authority["policy"]) is not dict
        or type(authority["policy_digest"]) is not str
        or type(authority["policy_source_hex"]) is not str
    ):
        raise BrokerPolicyAuthorityError("authority_drift")
    try:
        source_bytes = bytes.fromhex(authority["policy_source_hex"])
        canonical = rpc.canonical_json_bytes(authority["policy"])
    except (ValueError, rpc.RpcError) as error:
        raise BrokerPolicyAuthorityError("authority_drift") from error
    if (
        source_bytes != canonical
        or authority["policy_digest"] != _digest_bytes(source_bytes)
    ):
        raise BrokerPolicyAuthorityError("authority_drift")
    rules = authority["policy"].get("rules")
    if type(rules) is not list or not rules:
        raise BrokerPolicyAuthorityError("authority_drift")
    parsed: list[host_broker.BrokerRule] = []
    try:
        for raw_rule in rules:
            if (
                type(raw_rule) is not dict
                or set(raw_rule)
                != {
                    "action",
                    "argument_types",
                    "request_kind",
                    "result_literal",
                }
                or type(raw_rule["argument_types"]) is not dict
            ):
                raise BrokerPolicyAuthorityError("authority_drift")
            parsed.append(
                host_broker.BrokerRule(
                    request_kind=raw_rule["request_kind"],
                    argument_types=raw_rule["argument_types"],
                    action=raw_rule["action"],
                    result_literal=raw_rule["result_literal"],
                )
            )
        policy = host_broker.FrozenBrokerPolicy(rules=tuple(parsed))
        if policy.policy_digest != authority["policy_digest"]:
            raise BrokerPolicyAuthorityError("authority_drift")
        return policy
    except (host_broker.BrokerContractError, TypeError) as error:
        raise BrokerPolicyAuthorityError("authority_drift") from error


__all__ = (
    "BrokerPolicyAuthorityError",
    "issue_broker_policy_authority",
    "load_broker_policy_authority",
)
