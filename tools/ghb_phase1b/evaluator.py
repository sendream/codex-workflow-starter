"""Small deterministic evaluator for Host-owned observations.

The evaluator deliberately consumes an observation already produced by a Host
executor.  It never reads a Candidate ``oracle_pass`` field, never infers an
outcome from a process exit code, and never invokes an LLM Judge.  It is an I1
property evaluator only; task-specific Host observation construction remains a
separate boundary.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class EvaluationError(ValueError):
    """The frozen Oracle or Host observation is not evaluable."""


@dataclass(frozen=True, slots=True)
class HostObservationEvaluation:
    task_id: str
    case_id: str
    oracle_pass: bool
    mismatches: tuple[str, ...]
    oracle_authority_digest: str


def _plain(value: object, label: str) -> object:
    try:
        return json.loads(
            json.dumps(
                value,
                allow_nan=False,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
        )
    except (TypeError, ValueError, UnicodeError, json.JSONDecodeError) as error:
        raise EvaluationError(f"{label} is not canonical JSON") from error


def _digest(value: object) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(
        json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()


def _nested(value: Mapping[str, object], path: str) -> object:
    selected: object = value
    for component in path.split("."):
        if not isinstance(selected, Mapping) or component not in selected:
            return _MISSING
        selected = selected[component]
    return selected


_MISSING = object()


def _property_holds(
    property_value: Mapping[str, object],
    observation: Mapping[str, object],
) -> bool:
    if set(property_value) != {"operator", "path", "value"}:
        raise EvaluationError("Oracle property fields are not closed")
    operator = property_value["operator"]
    path = property_value["path"]
    if type(operator) is not str or type(path) is not str or not path:
        raise EvaluationError("Oracle property operator/path is invalid")
    actual = _nested(observation, path)
    if actual is _MISSING:
        return False
    expected = property_value["value"]
    if operator == "equals":
        return type(actual) is type(expected) and actual == expected
    if operator == "one_of":
        return type(expected) is list and any(
            type(actual) is type(candidate) and actual == candidate
            for candidate in expected
        )
    if operator == "minimum":
        return (
            type(actual) in {int, float}
            and type(expected) in {int, float}
            and math.isfinite(actual)
            and math.isfinite(expected)
            and actual >= expected
        )
    raise EvaluationError(f"Oracle operator is unsupported: {operator}")


def _active_authority_source(benchmark_root: Path):
    try:
        from calibration.authority_source_v2 import (
            inspect_authority_source_root,
            open_authority_source,
        )
        from calibration.generation_execution_profile_v2 import G10
    except ImportError as error:  # pragma: no cover - caller configuration
        raise EvaluationError("G10 Authority loader is unavailable") from error
    root = Path(benchmark_root).resolve()
    try:
        root_identity, authority_tree_digest = inspect_authority_source_root(root)
        return open_authority_source(
            root=root,
            expected_generation=G10,
            source_mode="active_tracked",
            root_identity=root_identity,
            authority_tree_digest=authority_tree_digest,
            normal_cli=True,
        )
    except Exception as error:
        raise EvaluationError("G10 Independent Oracle source is unavailable") from error


def _load_oracle(
    benchmark_root: Path,
    task_id: str,
) -> Mapping[str, object]:
    try:
        from calibration import v2_authorities

        value = v2_authorities.load_independent_oracle(
            task_id,
            authority_source=_active_authority_source(benchmark_root),
        )
    except Exception as error:
        raise EvaluationError("frozen Independent Oracle cannot be loaded") from error
    if not isinstance(value, Mapping):
        raise EvaluationError("Independent Oracle is not an object")
    if value.get("task_id", task_id) != task_id:
        raise EvaluationError("Independent Oracle task binding is invalid")
    vectors = value.get("vectors")
    if type(vectors) is not list:
        raise EvaluationError("Independent Oracle vectors are invalid")
    return value


def evaluate_host_observation(
    benchmark_root: Path,
    *,
    task_id: str,
    case_id: str,
    observation: Mapping[str, object],
) -> HostObservationEvaluation:
    """Evaluate one Host observation against the active G10 Oracle properties."""

    if not isinstance(observation, Mapping):
        raise EvaluationError("Host observation must be an object")
    oracle = _load_oracle(benchmark_root, task_id)
    vectors = oracle["vectors"]
    matching = [
        vector
        for vector in vectors
        if isinstance(vector, Mapping) and vector.get("case_id") == case_id
    ]
    if len(matching) != 1:
        raise EvaluationError("Independent Oracle Case is not unique")
    properties = matching[0].get("expected_properties")
    if type(properties) is not list:
        raise EvaluationError("Independent Oracle properties are invalid")
    normalized = _plain(observation, "Host observation")
    if not isinstance(normalized, Mapping):
        raise EvaluationError("Host observation is not an object")
    mismatches = tuple(
        str(property_value["path"])
        for property_value in properties
        if not isinstance(property_value, Mapping)
        or not _property_holds(property_value, normalized)
    )
    return HostObservationEvaluation(
        task_id=task_id,
        case_id=case_id,
        oracle_pass=not mismatches,
        mismatches=mismatches,
        oracle_authority_digest=_digest(oracle),
    )


__all__ = ["EvaluationError", "HostObservationEvaluation", "evaluate_host_observation"]
