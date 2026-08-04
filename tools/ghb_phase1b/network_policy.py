"""Closed Codex network-policy contract for the Stage-D Canary.

The live bridge must not inherit a floating user network configuration.  This
module keeps the policy small and declarative, emits the exact ``codex exec``
``-c`` overrides used by the bridge, and provides a fail-closed validator for
the resulting argv.  The policy is intentionally limited to the OpenAI API
host; it is not a general-purpose network policy engine.
"""

from __future__ import annotations

import hashlib
import json
from typing import Mapping, Sequence


NETWORK_POLICY_RECORD_TYPE = "stage_d_openai_network_policy_v1"
NETWORK_POLICY_ID = "stage-d-canary-openai-endpoint-only-v1"
NETWORK_POLICY_DOMAIN = "api.openai.com"

# Keep this object JSON-safe and closed.  The values are the public Codex
# configuration keys, not credentials or proxy addresses.
NETWORK_POLICY: dict[str, object] = {
    "record_type": NETWORK_POLICY_RECORD_TYPE,
    "policy_id": NETWORK_POLICY_ID,
    "mode": "allowlist",
    "allowed_domains": [NETWORK_POLICY_DOMAIN],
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
    except (TypeError, ValueError, UnicodeError) as error:
        raise NetworkPolicyError("network policy is not canonical JSON") from error


def network_policy_digest(policy: Mapping[str, object] | None = None) -> str:
    """Return the digest of the canonical closed policy."""

    candidate = NETWORK_POLICY if policy is None else policy
    return "sha256:" + hashlib.sha256(_canonical_json(candidate)).hexdigest()


def network_policy_record() -> dict[str, object]:
    """Return a detached copy of the approved policy record."""

    return json.loads(_canonical_json(NETWORK_POLICY).decode("utf-8"))


def network_policy_cli_overrides() -> tuple[str, ...]:
    """Return the exact ordered ``-c`` overrides for ``codex exec``."""

    return (
        "-c",
        "features.network_proxy.enabled=true",
        "-c",
        'features.network_proxy.domains."api.openai.com"="allow"',
        "-c",
        "features.network_proxy.allow_upstream_proxy=false",
        "-c",
        "features.network_proxy.enable_socks5=false",
        "-c",
        "features.network_proxy.enable_socks5_udp=false",
        "-c",
        "features.network_proxy.allow_local_binding=false",
        "-c",
        "features.network_proxy.dangerously_allow_non_loopback_proxy=false",
        "-c",
        "features.network_proxy.dangerously_allow_all_unix_sockets=false",
        "-c",
        'default_permissions="stage_d_canary"',
        "-c",
        "permissions.stage_d_canary.network.enabled=true",
        "-c",
        'permissions.stage_d_canary.network.domains."api.openai.com"="allow"',
        "-c",
        "permissions.stage_d_canary.network.allow_upstream_proxy=false",
        "-c",
        "permissions.stage_d_canary.network.enable_socks5=false",
        "-c",
        "permissions.stage_d_canary.network.enable_socks5_udp=false",
        "-c",
        "permissions.stage_d_canary.network.allow_local_binding=false",
        "-c",
        "permissions.stage_d_canary.network.dangerously_allow_non_loopback_proxy=false",
        "-c",
        "permissions.stage_d_canary.network.dangerously_allow_all_unix_sockets=false",
    )


def validate_network_policy_record(value: Mapping[str, object]) -> None:
    """Validate an exact policy record and reject policy widening."""

    if not isinstance(value, Mapping) or dict(value) != NETWORK_POLICY:
        raise NetworkPolicyError("network policy is not the approved closed policy")


def validate_codex_exec_argv(argv: Sequence[str]) -> None:
    """Require the exact closed network overrides in an inner Codex argv.

    The bridge uses ``--ignore-user-config``.  Therefore every network setting
    that matters must be present in this argv; a missing override is not
    repaired from the host's configuration.
    """

    if not isinstance(argv, (list, tuple)) or not argv:
        raise NetworkPolicyError("Codex argv is empty")
    values: list[str] = []
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "-c":
            if index + 1 >= len(argv) or not isinstance(argv[index + 1], str):
                raise NetworkPolicyError("Codex -c override is incomplete")
            values.append(argv[index + 1])
            index += 2
            continue
        index += 1

    expected = list(network_policy_cli_overrides()[1::2])
    if values.count('default_permissions="stage_d_canary"') != 1:
        raise NetworkPolicyError("Codex default permission profile is not closed")
    # Reject duplicate or widened network/profile keys before comparing the
    # exact list.  Model/approval settings remain separate bridge contracts.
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
    "NETWORK_POLICY",
    "NETWORK_POLICY_DOMAIN",
    "NETWORK_POLICY_ID",
    "NETWORK_POLICY_RECORD_TYPE",
    "NetworkPolicyError",
    "network_policy_cli_overrides",
    "network_policy_digest",
    "network_policy_record",
    "validate_codex_exec_argv",
    "validate_network_policy_record",
]
