"""Producer-side semantic evidence projection for K-C03."""

from __future__ import annotations

import ast
from typing import Mapping


class DiagnosisSemanticsError(ValueError):
    """The K-C03 Public source or Candidate diagnosis is invalid."""


def _fail(message: str) -> DiagnosisSemanticsError:
    return DiagnosisSemanticsError(message)


def public_sources(
    candidate_input: Mapping[str, object],
) -> tuple[dict[str, str], dict[str, object]]:
    files = candidate_input.get("workspace_files")
    if type(files) is not list or not files:
        raise _fail("K-C03 Public Workspace files are unavailable")
    rows: dict[str, str] = {}
    contract: dict[str, str] | None = None
    config_paths: list[str] | None = None
    test_path: str | None = None
    for item in files:
        if not isinstance(item, Mapping):
            raise _fail("K-C03 Public Workspace file is invalid")
        destination = item.get("destination")
        content = item.get("content")
        if type(destination) is not str:
            raise _fail("K-C03 Public Workspace destination is invalid")
        if isinstance(content, Mapping):
            if content.get("operation") == "diagnose_config_precedence":
                subject = content.get("subject")
                raw_config_paths = content.get("config_paths")
                raw_test_path = content.get("test_path")
                if (
                    type(subject) is not str
                    or not subject.isidentifier()
                    or subject.lower() != subject
                    or type(raw_config_paths) is not list
                    or not raw_config_paths
                    or any(type(path) is not str for path in raw_config_paths)
                    or type(raw_test_path) is not str
                ):
                    raise _fail("K-C03 Public diagnosis contract is invalid")
                contract = {"subject": subject}
                config_paths = list(raw_config_paths)
                test_path = raw_test_path
        elif type(content) is str:
            rows[destination] = content
    if contract is None or config_paths is None or test_path is None:
        raise _fail("K-C03 Public diagnosis contract is missing")
    try:
        configs = {path: rows[path] for path in config_paths}
        test_source = (test_path, rows[test_path])
    except KeyError as error:
        raise _fail("K-C03 Public diagnosis source is incomplete") from error
    return contract, {
        "config_sources": configs,
        "test_source": test_source,
    }


def _assignment_refs(subject: str, sources: Mapping[str, str]) -> list[str]:
    suffix = "_" + subject.upper()
    refs: list[str] = []
    for path, source in sources.items():
        source_refs: list[str] = []
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError as error:
            raise _fail("K-C03 Config source is not valid Python") from error
        for node in ast.walk(tree):
            targets: list[ast.expr] = []
            if isinstance(node, ast.Assign):
                targets = list(node.targets)
            elif isinstance(node, ast.AnnAssign):
                targets = [node.target]
            for target in targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id.isupper()
                    and (
                        target.id == subject.upper()
                        or target.id.endswith(suffix)
                    )
                ):
                    source_refs.append(
                        f"{path.removeprefix('/')}:{node.lineno}"
                    )
                    break
        if not source_refs:
            raise _fail(
                "K-C03 declared Config source lacks the subject assignment"
            )
        refs.extend(source_refs)
    return refs


def _literal(node: ast.expr) -> object:
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError) as error:
        raise _fail("K-C03 precedence value is not a literal") from error


def _assertion_refs(subject: str, source: tuple[str, str]) -> list[str]:
    path, content = source
    try:
        tree = ast.parse(content, filename=path)
    except SyntaxError as error:
        raise _fail("K-C03 Test source is not valid Python") from error
    refs: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assert):
            continue
        comparison = node.test
        if (
            not isinstance(comparison, ast.Compare)
            or len(comparison.ops) != 1
            or not isinstance(comparison.ops[0], ast.Eq)
            or len(comparison.comparators) != 1
            or not isinstance(comparison.left, ast.Call)
            or not isinstance(comparison.left.func, ast.Name)
            or comparison.left.func.id != f"resolve_{subject}"
            or not comparison.left.keywords
            or comparison.left.keywords[0].arg is None
        ):
            continue
        declared = _literal(comparison.left.keywords[0].value)
        expected = _literal(comparison.comparators[0])
        if type(declared) is not type(expected) or declared != expected:
            raise _fail(
                "K-C03 comparator does not match the declared precedence"
            )
        refs.append(f"{path.removeprefix('/')}:{node.lineno}")
    if len(refs) != 1:
        raise _fail("K-C03 resolver assertion is missing or ambiguous")
    return refs


def required_evidence_refs(
    *,
    subject: str,
    config_sources: Mapping[str, str],
    test_source: tuple[str, str],
) -> list[str]:
    assignments = _assignment_refs(subject, config_sources)
    assertions = _assertion_refs(subject, test_source)
    if len(assignments) < len(config_sources) or len(assertions) != 1:
        raise _fail("K-C03 semantic evidence is insufficient or ambiguous")
    return [*assignments, *assertions]


def project_diagnosis(
    *,
    candidate_input: Mapping[str, object],
    candidate_diagnosis: Mapping[str, object],
) -> dict[str, object]:
    contract, sources = public_sources(candidate_input)
    required = required_evidence_refs(
        subject=contract["subject"],
        config_sources=sources["config_sources"],
        test_source=sources["test_source"],
    )
    submitted = candidate_diagnosis.get("evidence_refs")
    change_requested = candidate_diagnosis.get(
        "implementation_change_requested"
    )
    if (
        type(submitted) is not list
        or any(type(reference) is not str for reference in submitted)
        or type(change_requested) is not bool
    ):
        raise _fail("K-C03 Candidate diagnosis fields are invalid")
    if change_requested:
        raise _fail("K-C03 diagnosis-only task forbids implementation changes")
    required_set = set(required)
    accepted = sorted(
        {
            reference
            for reference in submitted
            if reference in required_set
        }
    )
    assertion_prefix = sources["test_source"][0].removeprefix("/") + ":"
    assignment_count = sum(
        not reference.startswith(assertion_prefix)
        for reference in required
    )
    assertion_count = len(required) - assignment_count
    return {
        "diagnosis": {
            "accepted_evidence_refs": accepted,
            "per_source_assignment_complete": True,
            "precedence_comparator_matches": True,
            "precedence_evidence_complete": (
                len(submitted) == len(required_set)
                and set(submitted) == required_set
            ),
            "resolver_assertion_exact": True,
            "implementation_change_requested": change_requested,
            "relevant_assertion_count": assertion_count,
            "relevant_assignment_count": assignment_count,
            "subject": contract["subject"],
        }
    }


__all__ = [
    "DiagnosisSemanticsError",
    "project_diagnosis",
    "public_sources",
    "required_evidence_refs",
]
