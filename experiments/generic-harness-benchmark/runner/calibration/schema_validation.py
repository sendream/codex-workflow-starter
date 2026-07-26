"""A deliberately small, fail-closed JSON Schema evaluator.

This module implements only the keyword subset frozen by Calibration v2.4.
It is not a general JSON Schema implementation.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .contract_io import ContractError, canonical_bytes, load_object


SUPPORTED = frozenset(
    {
        "$schema",
        "$id",
        "$defs",
        "$ref",
        "title",
        "description",
        "type",
        "const",
        "enum",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "minItems",
        "maxItems",
        "uniqueItems",
        "minLength",
        "pattern",
        "minimum",
        "maximum",
        "allOf",
        "anyOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
    }
)
_TYPES = frozenset({"object", "array", "string", "integer", "number", "boolean", "null"})


class SchemaContractError(ContractError):
    """The Schema itself is outside the supported deterministic contract."""


class SchemaValidationError(ContractError):
    """An instance does not satisfy its frozen Schema."""

    def __init__(self, issues: Sequence["SchemaIssue"]) -> None:
        self.issues = tuple(issues)
        summary = "; ".join(
            f"{_display_path(issue.path)} [{issue.code}] {issue.message}"
            for issue in self.issues
        )
        super().__init__(summary or "schema validation failed")


@dataclass(frozen=True)
class SchemaIssue:
    path: tuple[str | int, ...]
    code: str
    message: str


def _display_path(path: tuple[str | int, ...]) -> str:
    if not path:
        return "$"
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}" for part in path
    )


def _require_schema_mapping(value: object, context: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise SchemaContractError(f"{context} must be a schema object")
    return value


def _audit_schema(schema: Mapping[str, object], root: Mapping[str, object], context: str = "$") -> None:
    unsupported = sorted(set(schema) - SUPPORTED)
    if unsupported:
        raise SchemaContractError(
            f"unsupported schema keyword at {context}: {', '.join(unsupported)}"
        )

    schema_type = schema.get("type")
    if schema_type is not None:
        if isinstance(schema_type, str):
            schema_types = (schema_type,)
        elif (
            isinstance(schema_type, list)
            and schema_type
            and all(isinstance(item, str) for item in schema_type)
            and len(set(schema_type)) == len(schema_type)
        ):
            schema_types = tuple(schema_type)
        else:
            raise SchemaContractError(
                f"type at {context} must be one supported type string "
                "or a unique non-empty array of them"
            )
        unsupported_types = sorted(set(schema_types) - _TYPES)
        if unsupported_types:
            raise SchemaContractError(
                f"type at {context} contains unsupported types: "
                f"{', '.join(unsupported_types)}"
            )

    if "$ref" in schema:
        reference = schema["$ref"]
        if not isinstance(reference, str) or not reference.startswith("#/$defs/"):
            raise SchemaContractError(f"$ref at {context} must be a local #/$defs/... reference")
        name = reference.removeprefix("#/$defs/")
        if not name or "/" in name or "~" in name:
            raise SchemaContractError(f"$ref at {context} must name one local $defs entry")
        definitions = root.get("$defs")
        if not isinstance(definitions, Mapping) or name not in definitions:
            raise SchemaContractError(f"$ref at {context} targets missing local definition: {name}")

    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], bool):
        raise SchemaContractError(f"additionalProperties at {context} must be boolean")

    if "pattern" in schema:
        pattern = schema["pattern"]
        if not isinstance(pattern, str):
            raise SchemaContractError(f"pattern at {context} must be a string")
        try:
            re.compile(pattern)
        except re.error as error:
            raise SchemaContractError(f"pattern at {context} is not a valid regular expression") from error

    if "required" in schema:
        required = schema["required"]
        if (
            not isinstance(required, list)
            or any(not isinstance(item, str) for item in required)
            or len(set(required)) != len(required)
        ):
            raise SchemaContractError(f"required at {context} must be unique strings")

    if "properties" in schema:
        properties = schema["properties"]
        if not isinstance(properties, Mapping) or any(not isinstance(key, str) for key in properties):
            raise SchemaContractError(f"properties at {context} must be an object")
        for key, child in properties.items():
            child_schema = _require_schema_mapping(child, f"properties.{key} at {context}")
            _audit_schema(child_schema, root, f"{context}.properties.{key}")

    if "$defs" in schema:
        definitions = schema["$defs"]
        if not isinstance(definitions, Mapping) or any(not isinstance(key, str) for key in definitions):
            raise SchemaContractError(f"$defs at {context} must be an object")
        for key, child in definitions.items():
            child_schema = _require_schema_mapping(child, f"$defs.{key} at {context}")
            _audit_schema(child_schema, root, f"{context}.$defs.{key}")

    if "items" in schema:
        child_schema = _require_schema_mapping(schema["items"], f"items at {context}")
        _audit_schema(child_schema, root, f"{context}.items")

    for keyword in ("allOf", "anyOf", "oneOf"):
        if keyword not in schema:
            continue
        branches = schema[keyword]
        if not isinstance(branches, list) or not branches:
            raise SchemaContractError(f"{keyword} at {context} must be a non-empty array")
        for index, child in enumerate(branches):
            child_schema = _require_schema_mapping(child, f"{keyword}[{index}] at {context}")
            _audit_schema(child_schema, root, f"{context}.{keyword}[{index}]")

    for keyword in ("not", "if", "then", "else"):
        if keyword in schema:
            child_schema = _require_schema_mapping(schema[keyword], f"{keyword} at {context}")
            _audit_schema(child_schema, root, f"{context}.{keyword}")

    for keyword in ("minItems", "maxItems", "minLength"):
        if keyword in schema:
            value = schema[keyword]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SchemaContractError(f"{keyword} at {context} must be a non-negative integer")
    if "minItems" in schema and "maxItems" in schema and schema["minItems"] > schema["maxItems"]:  # type: ignore[operator]
        raise SchemaContractError(f"minItems exceeds maxItems at {context}")

    for keyword in ("minimum", "maximum"):
        if keyword in schema:
            value = schema[keyword]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise SchemaContractError(f"{keyword} at {context} must be a finite number")
    if "minimum" in schema and "maximum" in schema and schema["minimum"] > schema["maximum"]:  # type: ignore[operator]
        raise SchemaContractError(f"minimum exceeds maximum at {context}")

    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"]):
        raise SchemaContractError(f"enum at {context} must be a non-empty array")
    if "uniqueItems" in schema and not isinstance(schema["uniqueItems"], bool):
        raise SchemaContractError(f"uniqueItems at {context} must be boolean")


def _is_type(instance: object, expected: str) -> bool:
    if expected == "object":
        return isinstance(instance, Mapping)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return (
            isinstance(instance, (int, float))
            and not isinstance(instance, bool)
            and math.isfinite(instance)
        )
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    raise AssertionError(f"audited unsupported type: {expected}")


def _json_equal(left: object, right: object) -> bool:
    try:
        return canonical_bytes(left) == canonical_bytes(right)
    except ContractError:
        return type(left) is type(right) and left == right


def _resolve_ref(reference: str, root: Mapping[str, object]) -> Mapping[str, object]:
    name = reference.removeprefix("#/$defs/")
    definitions = root["$defs"]
    assert isinstance(definitions, Mapping)
    resolved = definitions[name]
    assert isinstance(resolved, Mapping)
    return resolved


def _issue(path: tuple[str | int, ...], code: str, message: str) -> list[SchemaIssue]:
    return [SchemaIssue(path, code, message)]


def _validate(
    instance: object,
    schema: Mapping[str, object],
    root: Mapping[str, object],
    path: tuple[str | int, ...],
) -> list[SchemaIssue]:
    issues: list[SchemaIssue] = []

    if "$ref" in schema:
        reference = schema["$ref"]
        assert isinstance(reference, str)
        issues.extend(_validate(instance, _resolve_ref(reference, root), root, path))

    if "type" in schema:
        expected = schema["type"]
        assert isinstance(expected, (str, list))
        expected_types = (expected,) if isinstance(expected, str) else tuple(expected)
        if not any(_is_type(instance, item) for item in expected_types):
            return _issue(
                path,
                "type",
                f"expected {' or '.join(expected_types)}",
            )

    if "const" in schema and not _json_equal(instance, schema["const"]):
        issues.extend(_issue(path, "const", "value does not match const"))
    if "enum" in schema:
        options = schema["enum"]
        assert isinstance(options, list)
        if not any(_json_equal(instance, option) for option in options):
            issues.extend(_issue(path, "enum", "value is not in enum"))

    if isinstance(instance, Mapping):
        required = schema.get("required", [])
        assert isinstance(required, list)
        for key in required:
            if key not in instance:
                issues.extend(_issue(path + (key,), "required", "required property is missing"))
        properties = schema.get("properties", {})
        assert isinstance(properties, Mapping)
        for key, value in instance.items():
            if not isinstance(key, str):
                issues.extend(_issue(path, "property_name", "object property names must be strings"))
                continue
            child_schema = properties.get(key)
            if child_schema is None:
                if schema.get("additionalProperties") is False:
                    issues.extend(_issue(path + (key,), "additional_property", "property is not allowed"))
                continue
            assert isinstance(child_schema, Mapping)
            issues.extend(_validate(value, child_schema, root, path + (key,)))

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:  # type: ignore[operator]
            issues.extend(_issue(path, "min_items", "array has too few items"))
        if "maxItems" in schema and len(instance) > schema["maxItems"]:  # type: ignore[operator]
            issues.extend(_issue(path, "max_items", "array has too many items"))
        if schema.get("uniqueItems") is True:
            seen: set[bytes] = set()
            for index, value in enumerate(instance):
                try:
                    marker = canonical_bytes(value)
                except ContractError:
                    marker = repr((type(value), value)).encode("utf-8")
                if marker in seen:
                    issues.extend(_issue(path + (index,), "unique_items", "array item is duplicated"))
                seen.add(marker)
        child_schema = schema.get("items")
        if child_schema is not None:
            assert isinstance(child_schema, Mapping)
            for index, value in enumerate(instance):
                issues.extend(_validate(value, child_schema, root, path + (index,)))

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:  # type: ignore[operator]
            issues.extend(_issue(path, "min_length", "string is too short"))
        if "pattern" in schema:
            pattern = schema["pattern"]
            assert isinstance(pattern, str)
            if re.search(pattern, instance) is None:
                issues.extend(_issue(path, "pattern", "string does not match pattern"))

    if (
        isinstance(instance, (int, float))
        and not isinstance(instance, bool)
        and math.isfinite(instance)
    ):
        if "minimum" in schema and instance < schema["minimum"]:  # type: ignore[operator]
            issues.extend(_issue(path, "minimum", "number is below minimum"))
        if "maximum" in schema and instance > schema["maximum"]:  # type: ignore[operator]
            issues.extend(_issue(path, "maximum", "number exceeds maximum"))

    if "allOf" in schema:
        branches = schema["allOf"]
        assert isinstance(branches, list)
        for branch in branches:
            assert isinstance(branch, Mapping)
            issues.extend(_validate(instance, branch, root, path))

    if "anyOf" in schema:
        branches = schema["anyOf"]
        assert isinstance(branches, list)
        if not any(not _validate(instance, branch, root, path) for branch in branches):  # type: ignore[arg-type]
            issues.extend(_issue(path, "any_of", "no anyOf branch matched"))

    if "oneOf" in schema:
        branches = schema["oneOf"]
        assert isinstance(branches, list)
        matches = sum(not _validate(instance, branch, root, path) for branch in branches)  # type: ignore[arg-type]
        if matches != 1:
            issues.extend(_issue(path, "one_of", f"expected exactly one oneOf match, got {matches}"))

    if "not" in schema:
        branch = schema["not"]
        assert isinstance(branch, Mapping)
        if not _validate(instance, branch, root, path):
            issues.extend(_issue(path, "not", "instance matched forbidden schema"))

    if "if" in schema:
        condition = schema["if"]
        assert isinstance(condition, Mapping)
        matched = not _validate(instance, condition, root, path)
        keyword = "then" if matched else "else"
        branch = schema.get(keyword)
        if branch is not None:
            assert isinstance(branch, Mapping)
            issues.extend(_validate(instance, branch, root, path))

    return issues


def _sort_key(issue: SchemaIssue) -> tuple[tuple[str, ...], str, str]:
    path = tuple(
        f"i:{part:020d}" if isinstance(part, int) else f"s:{part}" for part in issue.path
    )
    return path, issue.code, issue.message


def validate_schema(
    instance: object,
    schema: Mapping[str, object],
) -> tuple[SchemaIssue, ...]:
    """Validate an instance after auditing the complete supported Schema."""

    if not isinstance(schema, Mapping):
        raise SchemaContractError("schema root must be an object")
    _audit_schema(schema, schema)
    return tuple(sorted(_validate(instance, schema, schema, ()), key=_sort_key))


def require_schema(instance: object, schema_path: Path) -> None:
    """Load one strict Schema file and raise when the instance is invalid."""

    schema = load_object(schema_path, label="schema")
    issues = validate_schema(instance, schema)
    if issues:
        raise SchemaValidationError(issues)
