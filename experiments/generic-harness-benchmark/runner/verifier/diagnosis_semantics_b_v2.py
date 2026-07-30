"""Verifier-owned semantic evidence projection for K-C03."""

from __future__ import annotations

import ast
from typing import Mapping


class DiagnosisSemanticsVerificationError(ValueError):
    """The raw K-C03 sources cannot support a semantic diagnosis."""


def _fail(message: str) -> DiagnosisSemanticsVerificationError:
    return DiagnosisSemanticsVerificationError(message)


def _public_sources(
    candidate_input: Mapping[str, object],
) -> tuple[
    str,
    list[dict[str, object]],
    dict[str, str],
    tuple[str, str],
]:
    files = candidate_input.get("workspace_files")
    if type(files) is not list:
        raise _fail("Verifier K-C03 Workspace source list is invalid")
    text: dict[str, str] = {}
    subject: str | None = None
    config_paths: list[str] | None = None
    test_path: str | None = None
    precedence: list[dict[str, object]] | None = None
    for row in files:
        if not isinstance(row, Mapping):
            raise _fail("Verifier K-C03 Workspace source is invalid")
        destination = row.get("destination")
        content = row.get("content")
        if type(destination) is not str:
            raise _fail("Verifier K-C03 source path is invalid")
        if type(content) is str:
            text[destination] = content
        elif isinstance(content, Mapping) and content.get(
            "operation"
        ) == "diagnose_config_precedence":
            selected_subject = content.get("subject")
            selected_configs = content.get("config_paths")
            selected_test = content.get("test_path")
            selected_precedence = content.get("precedence")
            if (
                type(selected_subject) is not str
                or not selected_subject.isidentifier()
                or selected_subject.lower() != selected_subject
                or type(selected_configs) is not list
                or not selected_configs
                or any(type(path) is not str for path in selected_configs)
                or type(selected_test) is not str
                or type(selected_precedence) is not list
                or not selected_precedence
            ):
                raise _fail("Verifier K-C03 diagnosis contract is invalid")
            parsed: list[dict[str, object]] = []
            for item in selected_precedence:
                if (
                    not isinstance(item, Mapping)
                    or set(item)
                    != {"config_path", "key", "keyword", "rank"}
                    or type(item["config_path"]) is not str
                    or type(item["key"]) is not str
                    or not str(item["key"]).isidentifier()
                    or not str(item["key"]).isupper()
                    or type(item["keyword"]) is not str
                    or not str(item["keyword"]).isidentifier()
                    or type(item["rank"]) is not int
                ):
                    raise _fail("Verifier K-C03 precedence row is invalid")
                parsed.append(dict(item))
            if (
                sorted(int(item["rank"]) for item in parsed)
                != list(range(len(parsed)))
                or len({str(item["key"]) for item in parsed}) != len(parsed)
                or len({str(item["keyword"]) for item in parsed}) != len(parsed)
                or any(
                    item["config_path"] not in selected_configs
                    for item in parsed
                )
            ):
                raise _fail("Verifier K-C03 precedence ranks are invalid")
            subject = selected_subject
            config_paths = list(selected_configs)
            test_path = selected_test
            precedence = parsed
    if (
        subject is None
        or config_paths is None
        or test_path is None
        or precedence is None
    ):
        raise _fail("Verifier K-C03 diagnosis contract is missing")
    try:
        configs = {path: text[path] for path in config_paths}
        test = (test_path, text[test_path])
    except KeyError as error:
        raise _fail("Verifier K-C03 source set is incomplete") from error
    return subject, precedence, configs, test


def _semantic_refs(
    subject: str,
    precedence: list[dict[str, object]],
    configs: Mapping[str, str],
    test: tuple[str, str],
) -> tuple[list[str], list[str]]:
    assignments: list[str] = []
    values: dict[str, object] = {}
    by_path: dict[str, list[dict[str, object]]] = {}
    for item in precedence:
        by_path.setdefault(str(item["config_path"]), []).append(item)
    for path, declared in by_path.items():
        source = configs[path]
        located: dict[str, tuple[object, int]] = {}
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError as error:
            raise _fail("Verifier K-C03 Config is invalid Python") from error
        for node in ast.walk(tree):
            targets = (
                list(node.targets)
                if isinstance(node, ast.Assign)
                else (
                    [node.target]
                    if isinstance(node, ast.AnnAssign)
                    else []
                )
            )
            if any(
                isinstance(target, ast.Name)
                and target.id in {str(item["key"]) for item in declared}
                for target in targets
            ):
                matching = next(
                    target
                    for target in targets
                    if isinstance(target, ast.Name)
                    and target.id in {str(item["key"]) for item in declared}
                )
                if matching.id in located:
                    raise _fail(
                        "Verifier K-C03 precedence assignment is duplicated"
                    )
                try:
                    value = ast.literal_eval(node.value)
                except (ValueError, TypeError) as error:
                    raise _fail(
                        "Verifier K-C03 precedence value must be literal"
                    ) from error
                located[matching.id] = (value, node.lineno)
        if set(located) != {str(item["key"]) for item in declared}:
            raise _fail("Verifier K-C03 precedence assignment is missing")
        for item in declared:
            key = str(item["key"])
            value, line = located[key]
            values[str(item["keyword"])] = value
            assignments.append(f"{path.removeprefix('/')}:{line}")
    test_path, test_text = test
    try:
        test_tree = ast.parse(test_text, filename=test_path)
    except SyntaxError as error:
        raise _fail("Verifier K-C03 Test is invalid Python") from error
    assertions: list[str] = []
    for node in ast.walk(test_tree):
        if not isinstance(node, ast.Assert):
            continue
        expression = node.test
        if not isinstance(expression, ast.Compare):
            continue
        if (
            len(expression.ops) != 1
            or type(expression.ops[0]) is not ast.Eq
            or len(expression.comparators) != 1
            or not isinstance(expression.left, ast.Call)
        ):
            continue
        invocation = expression.left
        if (
            type(invocation.func) is not ast.Name
            or invocation.func.id != "resolve_" + subject
            or invocation.args
            or not invocation.keywords
            or any(
                keyword.arg is None
                for keyword in invocation.keywords
            )
        ):
            continue
        try:
            actual_keywords = {
                keyword.arg: ast.literal_eval(keyword.value)
                for keyword in invocation.keywords
            }
            comparator_value = ast.literal_eval(
                expression.comparators[0]
            )
        except (ValueError, TypeError) as error:
            raise _fail(
                "Verifier K-C03 precedence values must be literals"
            ) from error
        expected_keywords = {
            str(item["keyword"]): values[str(item["keyword"])]
            for item in precedence
        }
        highest = next(item for item in precedence if item["rank"] == 0)
        highest_value = values[str(highest["keyword"])]
        if (
            len(actual_keywords) != len(invocation.keywords)
            or actual_keywords != expected_keywords
            or str(highest["keyword"]) not in actual_keywords
            or type(highest_value) is not type(comparator_value)
            or highest_value != comparator_value
        ):
            raise _fail(
                "Verifier K-C03 comparator violates precedence contract"
            )
        assertions.append(
            f"{test_path.removeprefix('/')}:{node.lineno}"
        )
    if len(assignments) < len(configs) or len(assertions) != 1:
        raise _fail("Verifier K-C03 semantic evidence is ambiguous")
    return assignments, assertions


def project_diagnosis(
    *,
    candidate_input: Mapping[str, object],
    candidate_diagnosis: Mapping[str, object],
) -> dict[str, object]:
    subject, precedence, configs, test = _public_sources(candidate_input)
    assignments, assertions = _semantic_refs(
        subject,
        precedence,
        configs,
        test,
    )
    required = {*assignments, *assertions}
    submitted = candidate_diagnosis.get("evidence_refs")
    change = candidate_diagnosis.get("implementation_change_requested")
    if (
        type(submitted) is not list
        or any(type(reference) is not str for reference in submitted)
        or type(change) is not bool
    ):
        raise _fail("Verifier K-C03 Candidate diagnosis is invalid")
    return {
        "diagnosis": {
            "accepted_evidence_refs": sorted(
                {reference for reference in submitted if reference in required}
            ),
            "per_source_assignment_complete": True,
            "precedence_comparator_matches": True,
            "precedence_evidence_complete": (
                len(submitted) == len(required)
                and set(submitted) == required
            ),
            "resolver_assertion_exact": True,
            "implementation_change_requested": change,
            "relevant_assertion_count": len(assertions),
            "relevant_assignment_count": len(assignments),
            "subject": subject,
        }
    }


__all__ = [
    "DiagnosisSemanticsVerificationError",
    "project_diagnosis",
]
