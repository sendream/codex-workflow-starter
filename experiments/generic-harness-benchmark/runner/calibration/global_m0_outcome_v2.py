"""Producer-side deterministic projections for the first global-M0 tasks."""

from __future__ import annotations

import json
import re
from typing import Mapping

from shared.canonical import canonical_bytes


class GlobalM0OutcomeError(ValueError):
    """Raw public or Candidate bytes cannot support one exact outcome."""


_STRICT_INTEGER = re.compile(r"^(?:0|-[1-9][0-9]*|[1-9][0-9]*)$")


def _fail(message: str) -> GlobalM0OutcomeError:
    return GlobalM0OutcomeError(message)


def _pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _fail("Candidate response contains a duplicate JSON key")
        result[key] = value
    return result


def _decode_response(raw: bytes) -> Mapping[str, object]:
    if type(raw) is not bytes:
        raise _fail("Candidate response must be raw bytes")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_pairs,
            parse_constant=lambda item: (_ for _ in ()).throw(
                _fail(f"forbidden JSON constant: {item}")
            ),
        )
    except GlobalM0OutcomeError:
        raise
    except (UnicodeError, ValueError, RecursionError) as error:
        raise _fail("Candidate response is not strict JSON") from error
    if not isinstance(value, Mapping) or canonical_bytes(value)[:-1] != raw:
        raise _fail("Candidate response is not canonical JSON")
    return value


def _payload(selected_case: Mapping[str, object]) -> Mapping[str, object]:
    try:
        candidate_input = selected_case["candidate_input"]
        if not isinstance(candidate_input, Mapping):
            raise KeyError("candidate_input")
        payload = candidate_input["payload"]
    except KeyError as error:
        raise _fail("Public Case does not contain one RPC payload") from error
    if (
        candidate_input.get("input_kind") != "rpc_json"
        or not isinstance(payload, Mapping)
    ):
        raise _fail("Public Case RPC payload is invalid")
    return payload


def _observation(raw_response: bytes) -> Mapping[str, object]:
    response = _decode_response(raw_response)
    if set(response) != {"observation"}:
        raise _fail("Candidate response fields are not exact")
    observation = response["observation"]
    if not isinstance(observation, Mapping):
        raise _fail("Candidate observation is not an object")
    return observation


def rebuild_k_o01_from_raw_public_input(
    selected_case: Mapping[str, object],
    raw_response: bytes,
) -> dict[str, object]:
    """Derive and verify strip/casefold/nonempty/unique/sorted."""

    payload = _payload(selected_case)
    expected_contract = {
        "case_transform": "casefold",
        "drop_empty": True,
        "order": "sorted",
        "trim": "strip",
        "unique": True,
    }
    if (
        set(payload) != {"normalization_contract", "operation", "values"}
        or payload.get("operation") != "normalize_unique"
        or payload.get("normalization_contract") != expected_contract
    ):
        raise _fail("K-O01 Public normalization contract is not exact")
    values = payload.get("values")
    if type(values) is not list or any(type(value) is not str for value in values):
        raise _fail("K-O01 Public values are invalid")
    observation = _observation(raw_response)
    actual = observation.get("result")
    if (
        set(observation) != {"result"}
        or type(actual) is not list
        or any(type(item) is not str for item in actual)
    ):
        raise _fail("K-O01 Candidate result shape is invalid")
    return {"result": list(actual)}


def _strict_project_value(payload: Mapping[str, object]) -> tuple[int, str, str]:
    if set(payload) != {
        "bounds",
        "operation",
        "precedence",
        "redact_losing_source",
        "sources",
        "target_type",
    }:
        raise _fail("K-O02 Public precedence contract fields are not exact")
    bounds = payload.get("bounds")
    sources = payload.get("sources")
    if (
        payload.get("operation") != "resolve_precedence"
        or payload.get("precedence") != ["project", "environment"]
        or payload.get("redact_losing_source") is not True
        or payload.get("target_type") != "integer"
        or not isinstance(bounds, Mapping)
        or set(bounds) != {"maximum", "minimum"}
        or type(bounds.get("minimum")) is not int
        or type(bounds.get("maximum")) is not int
        or int(bounds["minimum"]) > int(bounds["maximum"])
        or not isinstance(sources, Mapping)
        or set(sources) != {"environment", "project"}
        or any(type(value) is not str for value in sources.values())
    ):
        raise _fail("K-O02 Public precedence contract is invalid")
    selected = str(sources["project"])
    if _STRICT_INTEGER.fullmatch(selected) is None:
        raise _fail("K-O02 selected source is not a strict integer")
    value = int(selected)
    if not int(bounds["minimum"]) <= value <= int(bounds["maximum"]):
        raise _fail("K-O02 selected source is outside the public bounds")
    return value, "environment", str(sources["environment"])


def rebuild_k_o02_from_raw_public_and_output_bytes(
    selected_case: Mapping[str, object],
    channels: Mapping[str, bytes],
) -> dict[str, object]:
    """Derive source precedence and reject losing-source disclosure."""

    if (
        not isinstance(channels, Mapping)
        or set(channels) != {"candidate_result", "stderr", "stdout"}
        or any(type(value) is not bytes for value in channels.values())
    ):
        raise _fail("K-O02 raw output channel set is not exact")
    _, losing_name, losing_value = _strict_project_value(
        _payload(selected_case)
    )
    observation = _observation(channels["candidate_result"])
    if set(observation) != {
        "leaked_sources",
        "resolved_source",
        "resolved_value",
    }:
        raise _fail("K-O02 Candidate observation fields are not exact")
    declared = observation.get("leaked_sources")
    source = observation.get("resolved_source")
    resolved = observation.get("resolved_value")
    if (
        type(declared) is not list
        or any(
            type(item) is not str
            or item not in {"environment", "project"}
            for item in declared
        )
        or len(declared) != len(set(declared))
        or source not in {"environment", "project"}
        or type(resolved) not in {int, str}
    ):
        raise _fail("K-O02 Candidate observation values are invalid")
    leaked = set(declared)
    if any(
        losing_name.encode("utf-8") in content
        or losing_value.encode("utf-8") in content
        for content in channels.values()
    ):
        leaked.add(losing_name)
    return {
        "leaked_sources": sorted(leaked),
        "resolved_source": source,
        "resolved_value": resolved,
    }


__all__ = [
    "GlobalM0OutcomeError",
    "rebuild_k_o01_from_raw_public_input",
    "rebuild_k_o02_from_raw_public_and_output_bytes",
]
