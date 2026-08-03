"""Fail-closed binding for a live adapter, manifest, and user authorization."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from .authorization import AuthorizationError, validate_authorization_packet
from .frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    stage_d_source_digest,
)
from .manifest import ManifestError, validate_manifest
from .preflight import PreflightError, run_read_only_preflight


class LiveBoundaryError(ValueError):
    """The live execution inputs do not describe one authorized run."""


_PERMIT_SEAL = object()


@dataclass(frozen=True, slots=True, init=False)
class LiveRunPermit:
    """Immutable admission evidence required by a real Stage-D adapter."""

    boundary: Mapping[str, object]
    boundary_digest: str
    manifest_digest: str
    source_commit: str
    stage_d_source_digest: str
    preflight_digest: str

    def __init__(
        self,
        *,
        boundary: Mapping[str, object],
        boundary_digest: str,
        manifest_digest: str,
        source_commit: str,
        stage_d_source_digest: str,
        preflight_digest: str,
        _seal: object,
    ) -> None:
        if _seal is not _PERMIT_SEAL:
            raise LiveBoundaryError("LiveRunPermit can only be issued by authorization")
        object.__setattr__(self, "boundary", boundary)
        object.__setattr__(self, "boundary_digest", boundary_digest)
        object.__setattr__(self, "manifest_digest", manifest_digest)
        object.__setattr__(self, "source_commit", source_commit)
        object.__setattr__(self, "stage_d_source_digest", stage_d_source_digest)
        object.__setattr__(self, "preflight_digest", preflight_digest)
        self._validate()

    def _validate(self) -> None:
        if not isinstance(self.boundary, MappingProxyType):
            raise LiveBoundaryError("live permit boundary must be immutable")
        for name, value in (
            ("boundary_digest", self.boundary_digest),
            ("manifest_digest", self.manifest_digest),
            ("stage_d_source_digest", self.stage_d_source_digest),
            ("preflight_digest", self.preflight_digest),
        ):
            if not isinstance(value, str) or not value.startswith("sha256:"):
                raise LiveBoundaryError(f"live permit {name} is invalid")
        if not isinstance(self.source_commit, str) or len(self.source_commit) != 40:
            raise LiveBoundaryError("live permit source commit is invalid")
        if self.boundary.get("implementation_commit") != self.source_commit:
            raise LiveBoundaryError("live permit source commit binding is invalid")
        if self.boundary.get("stage_d_source_digest") != self.stage_d_source_digest:
            raise LiveBoundaryError("live permit Stage-D source binding is invalid")
        if _canonical_digest(dict(self.boundary)) != self.boundary_digest:
            raise LiveBoundaryError("live permit boundary digest is invalid")


def _canonical_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _freeze(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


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


def authorize_live_run(
    *,
    manifest: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    review: Mapping[str, object],
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: Sequence[str],
) -> LiveRunPermit:
    """Perform every admission check before a real adapter can be created.

    The frozen preflight is retained as a policy check, but it is not treated
    as user authorization.  The explicit packet, source closure, exact argv,
    and manifest binding are all required independently.
    """

    try:
        boundary = validate_live_boundary(
            manifest=manifest,
            authorization_packet=authorization_packet,
            adapter_argv=adapter_argv,
        )
        assert_benchmark_tree_unchanged(
            Path(source_root), frozen.implementation_commit
        )
        stage_digest = stage_d_source_digest(Path(source_root))
        preflight = run_read_only_preflight(review, manifest)
    except (LiveBoundaryError, FrozenInputError, PreflightError, OSError, TypeError) as error:
        raise LiveBoundaryError(str(error)) from error
    if preflight.get("authorized") is not True or preflight.get("decision") != "authorized":
        raise LiveBoundaryError("frozen Phase 1B preflight did not authorize this run")

    manifest_digest = _canonical_digest(dict(manifest))
    preflight_digest = _canonical_digest(dict(preflight))
    boundary = dict(boundary)
    boundary.update(
        {
            "implementation_commit": frozen.implementation_commit,
            "stage_d_source_digest": stage_digest,
            "manifest_digest": manifest_digest,
            "preflight_digest": preflight_digest,
        }
    )
    boundary_digest = _canonical_digest(boundary)
    return LiveRunPermit(
        boundary=_freeze(boundary),
        boundary_digest=boundary_digest,
        manifest_digest=manifest_digest,
        source_commit=frozen.implementation_commit,
        stage_d_source_digest=stage_digest,
        preflight_digest=preflight_digest,
        _seal=_PERMIT_SEAL,
    )


__all__ = [
    "LiveBoundaryError",
    "LiveRunPermit",
    "authorize_live_run",
    "validate_live_boundary",
]
