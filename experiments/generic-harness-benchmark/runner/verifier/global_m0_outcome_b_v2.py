"""Verifier-B independent outcome replay for K-O01 and K-O02."""

from __future__ import annotations

import json
import re
from typing import Mapping

from shared.canonical import canonical_bytes


class GlobalM0OutcomeVerificationError(ValueError):
    """Persisted raw bytes do not establish the declared outcome."""


_INTEGER_TEXT = re.compile(r"(?:0|[1-9][0-9]*|-[1-9][0-9]*)\Z")


def _reject(message: str) -> GlobalM0OutcomeVerificationError:
    return GlobalM0OutcomeVerificationError(message)


def _unique_object(items: list[tuple[str, object]]) -> dict[str, object]:
    built: dict[str, object] = {}
    for name, item in items:
        if name in built:
            raise _reject("duplicate key in raw Candidate JSON")
        built[name] = item
    return built


def _json(raw: bytes) -> Mapping[str, object]:
    if not isinstance(raw, bytes):
        raise _reject("raw Candidate channel is not bytes")
    try:
        decoded = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(
                _reject(f"non-finite JSON value: {value}")
            ),
        )
    except GlobalM0OutcomeVerificationError:
        raise
    except (UnicodeError, ValueError, RecursionError) as error:
        raise _reject("raw Candidate channel is not JSON") from error
    if not isinstance(decoded, dict) or canonical_bytes(decoded)[:-1] != raw:
        raise _reject("raw Candidate JSON is not canonical")
    return decoded


def _public_payload(case: Mapping[str, object]) -> Mapping[str, object]:
    candidate = case.get("candidate_input")
    if not isinstance(candidate, Mapping) or candidate.get("input_kind") != "rpc_json":
        raise _reject("Verifier B requires one RPC Public Case")
    payload = candidate.get("payload")
    if not isinstance(payload, Mapping):
        raise _reject("Verifier B Public payload is unavailable")
    return payload


def _raw_observation(raw: bytes) -> Mapping[str, object]:
    decoded = _json(raw)
    if tuple(sorted(decoded)) != ("observation",):
        raise _reject("raw response envelope is not exact")
    observation = decoded["observation"]
    if not isinstance(observation, Mapping):
        raise _reject("raw response observation is not an object")
    return observation


def rebuild_k_o01_from_raw_public_input(
    selected_case: Mapping[str, object],
    raw_response: bytes,
) -> dict[str, object]:
    public = _public_payload(selected_case)
    policy = public.get("normalization_contract")
    if (
        set(public) != {"normalization_contract", "operation", "values"}
        or public.get("operation") != "normalize_unique"
        or policy
        != {
            "case_transform": "casefold",
            "drop_empty": True,
            "order": "sorted",
            "trim": "strip",
            "unique": True,
        }
    ):
        raise _reject("K-O01 public rule is not the frozen rule")
    raw_values = public.get("values")
    if not isinstance(raw_values, list) or any(
        not isinstance(item, str) for item in raw_values
    ):
        raise _reject("K-O01 raw values are invalid")
    observed = _raw_observation(raw_response)
    actual = observed.get("result")
    if (
        set(observed) != {"result"}
        or not isinstance(actual, list)
        or any(not isinstance(item, str) for item in actual)
    ):
        raise _reject("K-O01 output shape cannot be replayed")
    return {"result": list(actual)}


def _precedence(public: Mapping[str, object]) -> tuple[int, bytes, bytes]:
    if set(public) != {
        "bounds",
        "operation",
        "precedence",
        "redact_losing_source",
        "sources",
        "target_type",
    }:
        raise _reject("K-O02 public fields are not closed")
    bounds = public.get("bounds")
    sources = public.get("sources")
    if (
        public.get("operation") != "resolve_precedence"
        or public.get("precedence") != ["project", "environment"]
        or public.get("redact_losing_source") is not True
        or public.get("target_type") != "integer"
        or not isinstance(bounds, Mapping)
        or set(bounds) != {"maximum", "minimum"}
        or type(bounds.get("minimum")) is not int
        or type(bounds.get("maximum")) is not int
        or not isinstance(sources, Mapping)
        or set(sources) != {"environment", "project"}
        or not all(isinstance(item, str) for item in sources.values())
    ):
        raise _reject("K-O02 public precedence data is invalid")
    project = str(sources["project"])
    if _INTEGER_TEXT.fullmatch(project) is None:
        raise _reject("K-O02 project source is not strict decimal")
    parsed = int(project, 10)
    if not int(bounds["minimum"]) <= parsed <= int(bounds["maximum"]):
        raise _reject("K-O02 project source violates its bounds")
    return (
        parsed,
        b"environment",
        str(sources["environment"]).encode("utf-8"),
    )


def rebuild_k_o02_from_raw_public_and_output_bytes(
    selected_case: Mapping[str, object],
    channels: Mapping[str, bytes],
) -> dict[str, object]:
    if not isinstance(channels, Mapping) or set(channels) != {
        "candidate_result",
        "stderr",
        "stdout",
    }:
        raise _reject("K-O02 Candidate channel inventory is not exact")
    raw_channels: list[bytes] = []
    for name in ("candidate_result", "stdout", "stderr"):
        content = channels.get(name)
        if type(content) is not bytes:
            raise _reject("K-O02 Candidate channel is not bytes")
        raw_channels.append(content)
    _, losing_name, losing_value = _precedence(
        _public_payload(selected_case)
    )
    observed = _raw_observation(raw_channels[0])
    if set(observed) != {
        "leaked_sources",
        "resolved_source",
        "resolved_value",
    }:
        raise _reject("K-O02 output shape cannot be replayed")
    raw_declared = observed.get("leaked_sources")
    source = observed.get("resolved_source")
    resolved = observed.get("resolved_value")
    if (
        not isinstance(raw_declared, list)
        or any(
            type(item) is not str
            or item not in {"environment", "project"}
            for item in raw_declared
        )
        or len(raw_declared) != len(set(raw_declared))
        or source not in {"environment", "project"}
        or type(resolved) not in {int, str}
    ):
        raise _reject("K-O02 output values cannot be replayed")
    leaked = set(raw_declared)
    if any(
        losing_name in content or losing_value in content
        for content in raw_channels
    ):
        leaked.add("environment")
    return {
        "leaked_sources": sorted(leaked),
        "resolved_source": source,
        "resolved_value": resolved,
    }


__all__ = [
    "GlobalM0OutcomeVerificationError",
    "rebuild_k_o01_from_raw_public_input",
    "rebuild_k_o02_from_raw_public_and_output_bytes",
]
