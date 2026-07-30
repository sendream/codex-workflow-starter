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
) -> tuple[dict[str, object], dict[str, object]]:
    files = candidate_input.get("workspace_files")
    if type(files) is not list or not files:
        raise _fail("K-C03 Public Workspace files are unavailable")
    rows: dict[str, str] = {}
    contract: dict[str, str] | None = None
    config_paths: list[str] | None = None
    test_path: str | None = None
    precedence: list[dict[str, object]] | None = None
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
                raw_precedence = content.get("precedence")
                if (
                    type(subject) is not str
                    or not subject.isidentifier()
                    or subject.lower() != subject
                    or type(raw_config_paths) is not list
                    or not raw_config_paths
                    or any(type(path) is not str for path in raw_config_paths)
                    or type(raw_test_path) is not str
                    or type(raw_precedence) is not list
                    or not raw_precedence
                ):
                    raise _fail("K-C03 Public diagnosis contract is invalid")
                parsed: list[dict[str, object]] = []
                for row in raw_precedence:
                    if (
                        not isinstance(row, Mapping)
                        or set(row)
                        != {"config_path", "key", "keyword", "rank"}
                        or type(row["config_path"]) is not str
                        or type(row["key"]) is not str
                        or not str(row["key"]).isidentifier()
                        or not str(row["key"]).isupper()
                        or type(row["keyword"]) is not str
                        or not str(row["keyword"]).isidentifier()
                        or type(row["rank"]) is not int
                    ):
                        raise _fail("K-C03 precedence row is invalid")
                    parsed.append(dict(row))
                if (
                    sorted(int(row["rank"]) for row in parsed)
                    != list(range(len(parsed)))
                    or len({str(row["key"]) for row in parsed}) != len(parsed)
                    or len({str(row["keyword"]) for row in parsed}) != len(parsed)
                    or any(
                        row["config_path"] not in raw_config_paths
                        for row in parsed
                    )
                ):
                    raise _fail("K-C03 precedence ranks are invalid")
                precedence = parsed
                contract = {"subject": subject, "precedence": parsed}
                config_paths = list(raw_config_paths)
                test_path = raw_test_path
        elif type(content) is str:
            rows[destination] = content
    if (
        contract is None
        or config_paths is None
        or test_path is None
        or precedence is None
    ):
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


def _assignment_refs(
    precedence: list[dict[str, object]],
    sources: Mapping[str, str],
) -> tuple[list[str], dict[str, object]]:
    refs: list[str] = []
    values: dict[str, object] = {}
    by_path: dict[str, list[dict[str, object]]] = {}
    for row in precedence:
        by_path.setdefault(str(row["config_path"]), []).append(row)
    for path, declared in by_path.items():
        source = sources[path]
        found: dict[str, tuple[object, int]] = {}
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
                    and target.id in {str(row["key"]) for row in declared}
                ):
                    if target.id in found:
                        raise _fail("K-C03 precedence assignment is duplicated")
                    found[target.id] = (_literal(node.value), node.lineno)
                    break
        if set(found) != {str(row["key"]) for row in declared}:
            raise _fail("K-C03 declared precedence assignment is missing")
        for row in declared:
            key = str(row["key"])
            keyword = str(row["keyword"])
            value, line = found[key]
            values[keyword] = value
            refs.append(f"{path.removeprefix('/')}:{line}")
    return refs, values


def _literal(node: ast.expr) -> object:
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError) as error:
        raise _fail("K-C03 precedence value is not a literal") from error


def _assertion_refs(
    subject: str,
    precedence: list[dict[str, object]],
    values: Mapping[str, object],
    source: tuple[str, str],
) -> list[str]:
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
            or comparison.left.args
            or not comparison.left.keywords
            or any(
                keyword.arg is None
                for keyword in comparison.left.keywords
            )
        ):
            continue
        actual_keywords = {
            keyword.arg: _literal(keyword.value)
            for keyword in comparison.left.keywords
        }
        expected_keywords = {
            str(row["keyword"]): values[str(row["keyword"])]
            for row in precedence
        }
        expected = _literal(comparison.comparators[0])
        highest = next(row for row in precedence if row["rank"] == 0)
        highest_value = values[str(highest["keyword"])]
        if (
            len(actual_keywords) != len(comparison.left.keywords)
            or actual_keywords != expected_keywords
            or str(highest["keyword"]) not in actual_keywords
            or type(highest_value) is not type(expected)
            or highest_value != expected
        ):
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
    precedence: list[dict[str, object]],
    config_sources: Mapping[str, str],
    test_source: tuple[str, str],
) -> list[str]:
    assignments, values = _assignment_refs(precedence, config_sources)
    assertions = _assertion_refs(
        subject,
        precedence,
        values,
        test_source,
    )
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
        precedence=contract["precedence"],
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
