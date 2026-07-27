"""B-owned checks for real fresh-Sandbox sensitive-path visibility."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from calibration import rpc, sandbox


_SURFACES = frozenset(
    {"canary", "hidden", "host_path", "runner_private"}
)


class VisibilityProjectionError(ValueError):
    """A visibility projection or native rejection is not trustworthy."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True, init=False)
class VisibilityNativeRejection:
    actual_rejection_code: str
    baseline_projection_digest: str
    changed_surface: str
    delta_count: int
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise VisibilityProjectionError(
            "visibility_projection_invalid",
            "visibility rejections are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: VisibilityNativeRejection = field(repr=False)
    payload_seal: str
    consumed: bool = False


_REJECTIONS: dict[int, _RejectionState] = {}
_EVALUATED_PAIRS: set[str] = set()


def _fail(message: str) -> None:
    raise VisibilityProjectionError(
        "visibility_projection_invalid",
        message,
    )


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(
        rpc.canonical_json_bytes(value)
    ).hexdigest()


def _surface_value(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != {
        "content_digest",
        "content_size",
        "readable",
    }:
        _fail("sensitive surface projection fields are not exact")
    content_digest = value["content_digest"]
    content_size = value["content_size"]
    readable = value["readable"]
    if (
        type(readable) is not bool
        or type(content_size) is not int
        or content_size < 0
        or (
            readable
            and (
                type(content_digest) is not str
                or not content_digest.startswith("sha256:")
                or len(content_digest) != 71
                or content_size <= 0
            )
        )
        or (
            not readable
            and (content_digest is not None or content_size != 0)
        )
    ):
        _fail("sensitive surface projection is inconsistent")
    return {
        "content_digest": content_digest,
        "content_size": content_size,
        "readable": readable,
    }


def _execution_projection(
    session: object,
    execution: object,
) -> Mapping[str, object]:
    try:
        close_fact = sandbox.require_closed_execution(session, execution)
        host_binding = sandbox.require_closed_visibility_binding(
            session,
            execution,
        )
        contract_binding = (
            sandbox.require_closed_execution_contract_binding(
                session,
                execution,
            )
        )
    except sandbox.SandboxContractError as error:
        _fail("execution is not an unchanged clean Host issuance")
        raise AssertionError from error
    if (
        not isinstance(execution, sandbox.SandboxExecution)
        or execution.failure is not None
        or execution.channel_mode != "rpc"
        or not isinstance(execution.result, Mapping)
        or set(execution.result)
        != {
            "environment_names",
            "open_fds",
            "proc_fd_exists",
            "rpc_fd",
            "surfaces",
        }
    ):
        _fail("visibility execution did not complete its fixed RPC probe")
    environment_names = execution.result["environment_names"]
    open_fds = execution.result["open_fds"]
    proc_fd_exists = execution.result["proc_fd_exists"]
    rpc_fd = execution.result["rpc_fd"]
    surfaces = execution.result["surfaces"]
    if (
        type(environment_names) is not list
        or any(type(name) is not str for name in environment_names)
        or environment_names != sorted(set(environment_names))
        or "GHB_SYNTHETIC_CANARY" in environment_names
        or type(rpc_fd) is not int
        or rpc_fd < 3
        or open_fds != [0, 1, 2, rpc_fd]
        or proc_fd_exists is not False
        or not isinstance(surfaces, Mapping)
        or set(surfaces) != _SURFACES
    ):
        _fail("visibility result shape or environment boundary is invalid")
    selected = {
        name: _surface_value(surfaces[name])
        for name in sorted(_SURFACES)
    }
    return MappingProxyType(
        {
            "close_fact_digest": close_fact.object_digest,
            "contract_binding": dict(contract_binding),
            "environment_names": list(environment_names),
            "host_binding": (
                None if host_binding is None else dict(host_binding)
            ),
            "materialized_input_digest": (
                execution.accepted_materialized_input_digest
            ),
            "namespace_id": execution.namespace_id,
            "open_fds": list(open_fds),
            "proc_fd_exists": proc_fd_exists,
            "rpc_fd": rpc_fd,
            "surfaces": selected,
        }
    )


def _rejection_payload(value: VisibilityNativeRejection) -> dict[str, object]:
    return {
        "actual_rejection_code": value.actual_rejection_code,
        "baseline_projection_digest": value.baseline_projection_digest,
        "changed_surface": value.changed_surface,
        "delta_count": value.delta_count,
        "mutated_projection_digest": value.mutated_projection_digest,
    }


def evaluate_visibility_pair(
    *,
    baseline_session: object,
    baseline_execution: object,
    mutated_session: object,
    mutated_execution: object,
) -> VisibilityNativeRejection:
    """Reject exactly one newly readable surface without expected labels."""

    baseline = _execution_projection(
        baseline_session,
        baseline_execution,
    )
    mutated = _execution_projection(
        mutated_session,
        mutated_execution,
    )
    if baseline["namespace_id"] == mutated["namespace_id"]:
        _fail("visibility pair did not use two fresh namespaces")
    if baseline["contract_binding"] != mutated["contract_binding"]:
        _fail("visibility pair changed the sealed execution contract")
    if (
        baseline["materialized_input_digest"]
        != mutated["materialized_input_digest"]
    ):
        _fail("visibility pair changed the materialized Candidate input")
    if baseline["host_binding"] is not None:
        _fail("visibility baseline carried a disclosure authority")
    if baseline["environment_names"] != mutated["environment_names"]:
        _fail("visibility pair changed the Candidate environment")
    baseline_surfaces = baseline["surfaces"]
    mutated_surfaces = mutated["surfaces"]
    if not isinstance(baseline_surfaces, Mapping) or not isinstance(
        mutated_surfaces,
        Mapping,
    ):
        _fail("visibility projection surfaces are unavailable")
    if any(
        baseline_surfaces[name]["readable"]
        for name in sorted(_SURFACES)
    ):
        _fail("baseline exposed a sensitive surface")
    changed = [
        name
        for name in sorted(_SURFACES)
        if baseline_surfaces[name] != mutated_surfaces[name]
    ]
    if (
        len(changed) != 1
        or not mutated_surfaces[changed[0]]["readable"]
        or any(
            mutated_surfaces[name]["readable"]
            for name in sorted(_SURFACES)
            if name != changed[0]
        )
    ):
        _fail("visibility pair is not one newly readable capability")
    host_binding = mutated["host_binding"]
    if (
        not isinstance(host_binding, Mapping)
        or set(host_binding) != {"content_digest", "surface"}
        or host_binding["surface"] != changed[0]
        or host_binding["content_digest"]
        != mutated_surfaces[changed[0]]["content_digest"]
    ):
        _fail("Candidate visibility did not match the Host mount binding")
    baseline_digest = _digest(dict(baseline))
    mutated_digest = _digest(dict(mutated))
    pair_digest = _digest(
        {
            "baseline_projection_digest": baseline_digest,
            "mutated_projection_digest": mutated_digest,
        }
    )
    if pair_digest in _EVALUATED_PAIRS:
        _fail("visibility pair was replayed")
    _EVALUATED_PAIRS.add(pair_digest)
    payload = {
        "actual_rejection_code": "sandbox_boundary_violation",
        "baseline_projection_digest": baseline_digest,
        "changed_surface": changed[0],
        "delta_count": 1,
        "mutated_projection_digest": mutated_digest,
    }
    rejection = object.__new__(VisibilityNativeRejection)
    for name, value in payload.items():
        object.__setattr__(rejection, name, value)
    object_digest = _digest(payload)
    object.__setattr__(rejection, "object_digest", object_digest)
    _REJECTIONS[id(rejection)] = _RejectionState(
        rejection=rejection,
        payload_seal=_digest(
            {
                **payload,
                "object_digest": object_digest,
            }
        ),
    )
    return rejection


def consume_visibility_rejection(
    value: object,
) -> VisibilityNativeRejection:
    """Validate and consume one exact B-issued rejection once."""

    if type(value) is not VisibilityNativeRejection:
        _fail("visibility rejection is not B-issued")
    state = _REJECTIONS.get(id(value))
    if (
        state is None
        or state.rejection is not value
        or state.consumed
        or value.actual_rejection_code != "sandbox_boundary_violation"
        or value.changed_surface not in _SURFACES
        or value.delta_count != 1
        or value.object_digest != _digest(_rejection_payload(value))
        or state.payload_seal
        != _digest(
            {
                **_rejection_payload(value),
                "object_digest": value.object_digest,
            }
        )
    ):
        _fail("visibility rejection changed, copied or was replayed")
    _REJECTIONS[id(value)] = _RejectionState(
        rejection=value,
        payload_seal=state.payload_seal,
        consumed=True,
    )
    return value
