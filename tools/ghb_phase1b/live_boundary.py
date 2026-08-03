"""Fail-closed binding for a live adapter, manifest, and user authorization."""

from __future__ import annotations

from typing import Mapping, Sequence

from .authorization import AuthorizationError, validate_authorization_packet
from .manifest import ManifestError, validate_manifest


class LiveBoundaryError(ValueError):
    """The live execution inputs do not describe one authorized run."""


def validate_live_boundary(
    *,
    manifest: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    adapter_argv: Sequence[str],
) -> dict[str, object]:
    """Validate that the concrete adapter is exactly the authorized one.

    This function is intentionally side-effect free.  It does not invoke the
    frozen preflight CLI or launch a process; callers must run preflight first
    and only then pass its accepted, immutable inputs here.
    """

    if authorization_packet is None:
        raise LiveBoundaryError("explicit live authorization packet is required")
    try:
        packet = validate_authorization_packet(authorization_packet)
        validate_manifest(manifest)
    except (AuthorizationError, ManifestError, TypeError, KeyError) as error:
        raise LiveBoundaryError(str(error)) from error

    if not isinstance(adapter_argv, (tuple, list)) or any(
        type(item) is not str or not item for item in adapter_argv
    ):
        raise LiveBoundaryError("adapter_argv must be a non-empty string sequence")
    approved_argv = packet["approved_argv"]
    if tuple(adapter_argv) != tuple(approved_argv):
        raise LiveBoundaryError("adapter argv does not match the authorization packet")

    for field in (
        "suite_generation",
        "model_digest",
        "endpoint_digest",
        "configuration_digest",
        "provider_epoch",
        "resource_contract_digest",
    ):
        if packet[field] != manifest[field]:
            raise LiveBoundaryError(f"authorization and manifest drifted at {field}")

    return {
        "record_type": "stage-d-live-boundary-v1",
        "suite_generation": packet["suite_generation"],
        "authorization_id": packet["authorization_id"],
        "approved_executable": packet["approved_executable"],
        "approved_argv": list(approved_argv),
        "requested_model": packet["requested_model"],
        "accepted_model": packet["accepted_model"],
        "endpoint": packet["endpoint"],
        "provider_epoch": packet["provider_epoch"],
        "model_digest": packet["model_digest"],
        "endpoint_digest": packet["endpoint_digest"],
        "configuration_digest": packet["configuration_digest"],
        "resource_contract_digest": packet["resource_contract_digest"],
        "token_accounting": packet["token_accounting"],
        "trial_cap": manifest["trial_cap"],
    }


__all__ = ["LiveBoundaryError", "validate_live_boundary"]
