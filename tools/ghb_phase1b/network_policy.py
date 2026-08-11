"""Route-bound Codex network policy for the Stage-D e3 Canary."""

from __future__ import annotations

import hashlib
import json
from typing import Mapping, Sequence

from .auth_route import validate_historical_e3_auth_route_contract_v1


NETWORK_POLICY_RECORD_TYPE = "stage_d_openai_network_policy_v2"
NETWORK_POLICY_ID = "stage-d-canary-chatgpt-endpoint-only-v2"

_FEATURE_SETTINGS = (
    "allow_upstream_proxy=false",
    "enable_socks5=false",
    "enable_socks5_udp=false",
    "allow_local_binding=false",
    "dangerously_allow_non_loopback_proxy=false",
    "dangerously_allow_all_unix_sockets=false",
)


class NetworkPolicyError(ValueError):
    """The closed network-policy contract is invalid or absent."""


def _canonical_json(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (RecursionError, TypeError, ValueError, UnicodeError):
        raise NetworkPolicyError("network policy is invalid") from None


def _validated_route(value: Mapping[str, object]) -> dict[str, object]:
    if type(value) is not dict:
        raise NetworkPolicyError("network policy Auth Route is invalid")
    try:
        route = validate_historical_e3_auth_route_contract_v1(value)
    except Exception:
        raise NetworkPolicyError("network policy Auth Route is invalid") from None
    # The shared owner returns an ordinary dict. Snapshot only that validated
    # value so behavior-bearing Mapping callbacks cannot reach policy logic.
    if type(route) is not dict:
        raise NetworkPolicyError("network policy Auth Route is invalid")
    return dict(route)


def network_policy_record(
    *, auth_route_contract: Mapping[str, object]
) -> dict[str, object]:
    """Build the exact v2 policy from one validated e3 Auth Route."""

    route = _validated_route(auth_route_contract)
    return _network_policy_record_from_route(route)


def _network_policy_record_from_route(route: Mapping[str, object]) -> dict[str, object]:
    host = route["connect_host"]
    policy: dict[str, object] = {
        "record_type": NETWORK_POLICY_RECORD_TYPE,
        "policy_id": NETWORK_POLICY_ID,
        "auth_route_contract_digest": route["self_digest"],
        "mode": "allowlist",
        "allowed_domains": [host],
        "features_network_proxy": {
            "enabled": True,
            "allow_upstream_proxy": False,
            "enable_socks5": False,
            "enable_socks5_udp": False,
            "allow_local_binding": False,
            "dangerously_allow_non_loopback_proxy": False,
            "dangerously_allow_all_unix_sockets": False,
        },
        "permission_profile": "stage_d_canary",
        "permission_network": {
            "enabled": True,
            "allow_upstream_proxy": False,
            "enable_socks5": False,
            "enable_socks5_udp": False,
            "allow_local_binding": False,
            "dangerously_allow_non_loopback_proxy": False,
            "dangerously_allow_all_unix_sockets": False,
        },
    }
    return json.loads(_canonical_json(policy).decode("utf-8"))


def network_policy_digest(policy: Mapping[str, object]) -> str:
    """Return the canonical digest of an explicit policy record."""

    if type(policy) is not dict:
        raise NetworkPolicyError("network policy is invalid")
    return "sha256:" + hashlib.sha256(_canonical_json(dict(policy))).hexdigest()


def network_policy_cli_overrides(
    *, auth_route_contract: Mapping[str, object]
) -> tuple[str, ...]:
    """Return exact ordered ``-c`` overrides derived from ``connect_host``."""

    route = _validated_route(auth_route_contract)
    host = route["connect_host"]
    values = [
        "features.network_proxy.enabled=true",
        f'features.network_proxy.domains.{json.dumps(host)}="allow"',
        *(f"features.network_proxy.{setting}" for setting in _FEATURE_SETTINGS),
        'default_permissions="stage_d_canary"',
        "permissions.stage_d_canary.network.enabled=true",
        f'permissions.stage_d_canary.network.domains.{json.dumps(host)}="allow"',
        *(f"permissions.stage_d_canary.network.{setting}" for setting in _FEATURE_SETTINGS),
    ]
    result: list[str] = []
    for value in values:
        result.extend(("-c", value))
    return tuple(result)


def validate_network_policy_record(
    value: Mapping[str, object], *, auth_route_contract: Mapping[str, object]
) -> None:
    """Validate an exact route-bound policy and reject widening."""

    route = _validated_route(auth_route_contract)
    if type(value) is not dict:
        raise NetworkPolicyError("network policy is invalid")
    candidate = dict.copy(value)
    if candidate != network_policy_record(auth_route_contract=route):
        raise NetworkPolicyError("network policy is not the approved closed policy")


def e4_network_policy_record_v3(*, auth_route_contract: object) -> dict[str, object]:
    """Build the unchanged closed policy for an explicit e4 route candidate."""

    from .auth_route import validate_e4_auth_route_contract_v2

    route = validate_e4_auth_route_contract_v2(auth_route_contract)
    return _network_policy_record_from_route(route)


def validate_e4_network_policy_record_v3(
    value: object, *, auth_route_contract: object
) -> None:
    """Validate an e4 route-bound policy without live network activity."""

    expected = e4_network_policy_record_v3(auth_route_contract=auth_route_contract)
    if type(value) is not dict or value != expected:
        raise NetworkPolicyError("e4 network policy is not the approved closed policy")


def validate_codex_exec_argv(
    argv: Sequence[str], *, auth_route_contract: Mapping[str, object]
) -> None:
    """Require the exact ordered route-bound network overrides."""

    route = _validated_route(auth_route_contract)
    if type(argv) not in {list, tuple} or not argv:
        raise NetworkPolicyError("Codex argv is empty")
    values: list[str] = []
    index = 0
    iterator = list.__iter__(argv) if type(argv) is list else tuple.__iter__(argv)
    snapshot = list(iterator)
    if any(type(item) is not str for item in snapshot):
        raise NetworkPolicyError("Codex argv is invalid")
    while index < len(snapshot):
        item = snapshot[index]
        if item == "-c":
            if index + 1 >= len(snapshot):
                raise NetworkPolicyError("Codex -c override is incomplete")
            values.append(snapshot[index + 1])
            index += 2
            continue
        index += 1

    expected = list(
        network_policy_cli_overrides(auth_route_contract=route)[1::2]
    )
    if values.count('default_permissions="stage_d_canary"') != 1:
        raise NetworkPolicyError("Codex default permission profile is not closed")
    if len(values) != len(set(values)):
        raise NetworkPolicyError("Codex -c overrides contain duplicates")
    network_values = [
        value
        for value in values
        if value.startswith("features.network_proxy.")
        or value.startswith("permissions.stage_d_canary.network.")
        or value.startswith("default_permissions=")
    ]
    if network_values != expected:
        raise NetworkPolicyError("Codex network policy overrides are not exact")


__all__ = [
    "NETWORK_POLICY_ID",
    "NETWORK_POLICY_RECORD_TYPE",
    "NetworkPolicyError",
    "e4_network_policy_record_v3",
    "network_policy_cli_overrides",
    "network_policy_digest",
    "network_policy_record",
    "validate_codex_exec_argv",
    "validate_network_policy_record",
    "validate_e4_network_policy_record_v3",
]
