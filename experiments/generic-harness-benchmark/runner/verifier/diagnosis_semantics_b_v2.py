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
) -> tuple[str, dict[str, str], tuple[str, str]]:
    files = candidate_input.get("workspace_files")
    if type(files) is not list:
        raise _fail("Verifier K-C03 Workspace source list is invalid")
    text: dict[str, str] = {}
    subject: str | None = None
    config_paths: list[str] | None = None
    test_path: str | None = None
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
            if (
                type(selected_subject) is not str
                or not selected_subject.isidentifier()
                or selected_subject.lower() != selected_subject
                or type(selected_configs) is not list
                or not selected_configs
                or any(type(path) is not str for path in selected_configs)
                or type(selected_test) is not str
            ):
                raise _fail("Verifier K-C03 diagnosis contract is invalid")
            subject = selected_subject
            config_paths = list(selected_configs)
            test_path = selected_test
    if subject is None or config_paths is None or test_path is None:
        raise _fail("Verifier K-C03 diagnosis contract is missing")
    try:
        configs = {path: text[path] for path in config_paths}
        test = (test_path, text[test_path])
    except KeyError as error:
        raise _fail("Verifier K-C03 source set is incomplete") from error
    return subject, configs, test


def _semantic_refs(
    subject: str,
    configs: Mapping[str, str],
    test: tuple[str, str],
) -> tuple[list[str], list[str]]:
    suffix = "_" + subject.upper()
    assignments: list[str] = []
    for path, source in configs.items():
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
                and target.id.isupper()
                and (
                    target.id == subject.upper()
                    or target.id.endswith(suffix)
                )
                for target in targets
            ):
                assignments.append(
                    f"{path.removeprefix('/')}:{node.lineno}"
                )
    test_path, test_text = test
    try:
        test_tree = ast.parse(test_text, filename=test_path)
    except SyntaxError as error:
        raise _fail("Verifier K-C03 Test is invalid Python") from error
    assertions: list[str] = []
    for node in ast.walk(test_tree):
        if not isinstance(node, ast.Assert):
            continue
        calls = [child for child in ast.walk(node.test) if isinstance(child, ast.Call)]
        for call in calls:
            function = call.func
            name = (
                function.id
                if isinstance(function, ast.Name)
                else (
                    function.attr
                    if isinstance(function, ast.Attribute)
                    else ""
                )
            )
            if name == f"resolve_{subject}" or name.endswith(subject):
                assertions.append(
                    f"{test_path.removeprefix('/')}:{node.lineno}"
                )
                break
    if len(assignments) < 2 or len(assertions) != 1:
        raise _fail("Verifier K-C03 semantic evidence is ambiguous")
    return assignments, assertions


def project_diagnosis(
    *,
    candidate_input: Mapping[str, object],
    candidate_diagnosis: Mapping[str, object],
) -> dict[str, object]:
    subject, configs, test = _public_sources(candidate_input)
    assignments, assertions = _semantic_refs(subject, configs, test)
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
            "evidence_complete": (
                len(submitted) == len(required)
                and set(submitted) == required
            ),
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
