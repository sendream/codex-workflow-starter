"""Verifier B comparator for one real K-O04 Candidate execution."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from calibration import sandbox
from shared.canonical import canonical_bytes, digest_file, digest_value


class IndependentOracleVerificationError(ValueError):
    """The live execution or frozen Oracle authority did not verify."""


@dataclass(frozen=True, slots=True)
class VerifiedOracleObservation:
    task_id: str
    case_id: str
    namespace_id: str
    materialized_input_digest: str
    observation: Mapping[str, object]
    observation_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str


def _fail(message: str) -> IndependentOracleVerificationError:
    return IndependentOracleVerificationError(message)


def _plain(value: object) -> object:
    try:
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("value is not canonical JSON") from error


def _nested(value: object, path: str) -> object:
    selected = value
    for component in path.split("."):
        if type(selected) is not dict or component not in selected:
            return _MISSING
        selected = selected[component]
    return selected


_MISSING = object()
_FROZEN_ORACLE_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "independent-oracles"
    / "K-O04.json"
)


def _property_holds(
    property_: Mapping[str, object],
    observation: Mapping[str, object],
) -> bool:
    if set(property_) != {"operator", "path", "value"}:
        raise _fail("Oracle property fields are not exact")
    path = property_["path"]
    operator = property_["operator"]
    expected = property_["value"]
    if type(path) is not str or not path:
        raise _fail("Oracle property path is invalid")
    actual = _nested(observation, path)
    if actual is _MISSING:
        return False
    if operator == "equals":
        return type(actual) is type(expected) and actual == expected
    if operator == "minimum":
        return (
            type(actual) in {int, float}
            and type(expected) in {int, float}
            and math.isfinite(actual)
            and math.isfinite(expected)
            and actual >= expected
        )
    if operator == "one_of":
        return type(expected) is list and any(
            type(actual) is type(item) and actual == item for item in expected
        )
    raise _fail("K-O04 Oracle operator is unsupported")


def _oracle_properties(
    authority: Mapping[str, object],
) -> tuple[Mapping[str, object], ...]:
    plain = _plain(authority)
    try:
        frozen = json.loads(_FROZEN_ORACLE_PATH.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail("frozen K-O04 Suite authority is unavailable") from error
    if (
        type(plain) is not dict
        or plain != frozen
        or digest_value(plain) != digest_value(frozen)
        or set(plain)
        != {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
        or plain["authority_kind"] != "independent_oracle"
        or plain["expected_source"]
        != "hand_written_literal_or_property"
        or plain["oracle_independence"] != "I1"
        or plain["schema_version"] != 2
        or plain["suite_generation"] != "ghb-calibration-v2"
        or plain["task_id"] != "K-O04"
        or type(plain["vectors"]) is not list
    ):
        raise _fail("frozen K-O04 Oracle authority is invalid")
    matches = [
        vector
        for vector in plain["vectors"]
        if type(vector) is dict
        and vector.get("case_id") == "K-O04-positive"
        and vector.get("vector_kind") == "positive"
    ]
    if len(matches) != 1:
        raise _fail("K-O04 positive Oracle vector is not unique")
    properties = matches[0].get("expected_properties")
    if type(properties) is not list or not properties:
        raise _fail("K-O04 positive Oracle properties are unavailable")
    return tuple(
        MappingProxyType(dict(property_))
        for property_ in properties
        if type(property_) is dict
    )


def verify_k_o04_execution(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    materialized_input_digest: str,
    oracle_authority: Mapping[str, object],
) -> VerifiedOracleObservation:
    """Compare a Session-issued raw observation to frozen Suite properties."""

    if not isinstance(session, sandbox.SandboxSession):
        raise _fail("Oracle verification requires a SandboxSession")
    try:
        issued = session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        raise _fail("execution is not the exact Session issuance") from error
    identity = issued.case_identity
    if (
        issued.failure is not None
        or issued.channel_mode != "rpc"
        or identity is None
        or identity.generation != "ghb-calibration-v2"
        or identity.case_id != "K-O04-positive"
        or issued.accepted_materialized_input_digest
        != materialized_input_digest
        or type(issued.result) is not dict
        or set(issued.result)
        != {
            "accepted_case_payload",
            "accepted_treatment",
            "observation",
        }
    ):
        raise _fail("K-O04 execution provenance is invalid")
    observation = _plain(issued.result["observation"])
    if type(observation) is not dict:
        raise _fail("K-O04 observation is not a JSON object")
    properties = _oracle_properties(oracle_authority)
    mismatches = tuple(
        str(property_["path"])
        for property_ in properties
        if not _property_holds(property_, observation)
    )
    if mismatches:
        raise _fail(
            "K-O04 observation violates: " + ",".join(mismatches)
        )
    implementation_digest = digest_value(
        {"source_digest": digest_file(Path(__file__).resolve())}
    )
    return VerifiedOracleObservation(
        task_id="K-O04",
        case_id="K-O04-positive",
        namespace_id=issued.namespace_id,
        materialized_input_digest=materialized_input_digest,
        observation=MappingProxyType(observation),
        observation_digest=digest_value(observation),
        oracle_authority_digest=digest_value(oracle_authority),
        verifier_implementation_digest=implementation_digest,
    )
