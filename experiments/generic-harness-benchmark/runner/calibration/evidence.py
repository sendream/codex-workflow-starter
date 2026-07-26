"""Deterministic validation for the Phase 0-2 HTEC evidence subset."""

from __future__ import annotations

import re
import stat
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from .contract_io import ContractError, digest_file
from .schema_validation import SchemaValidationError, require_schema


_DIMENSIONS = (
    "outcome",
    "control",
    "recovery",
    "tool_feedback",
    "state_effect",
    "component_anchor",
    "data_flow",
    "control_flow",
    "cost",
    "provenance",
)
_COMMON_OBJECTS = ("episode", "steps", "links", "anchors")
_VERIFIED_DERIVATIONS = {"directly_observed", "deterministic_derived"}
_VERIFIED_LINK_STATES = {
    "fixture_oracle",
    "human_confirmed",
    "independently_reproduced",
}
_SECRET_PATTERNS = (
    re.compile(rb"(?i)\bauthorization\s*:\s*bearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"(?i)\b(?:password|passwd|api[_-]?key|secret)\s*[:=]\s*\S{6,}"),
    re.compile(rb"GHB_(?:KC04_)?SECRET_CANARY"),
)


class EvidenceContractError(ContractError):
    """Trial evidence cannot be safely interpreted under the frozen contract."""


class _ArtifactReferenceError(EvidenceContractError):
    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        super().__init__(message)


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise EvidenceContractError(f"{label} must be an object")
    return value


def _objects(payload: Mapping[str, object]) -> list[Mapping[str, object]]:
    result = [_mapping(payload["episode"], "episode")]
    for field in ("steps", "links", "anchors"):
        values = payload[field]
        if not isinstance(values, list):
            raise EvidenceContractError(f"{field} must be an array")
        result.extend(_mapping(value, field) for value in values)
    return result


def _relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise EvidenceContractError(f"{label} must be a non-empty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise EvidenceContractError(f"{label} is not a normalized relative path")
    return path.as_posix()


def _safe_artifact(root: Path, relative: object) -> Path:
    normalized = _relative(relative, "evidence reference")
    try:
        root_metadata = root.lstat()
    except OSError as error:
        raise _ArtifactReferenceError(
            "dangling",
            f"evidence root is unavailable: {root}",
        ) from error
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        raise _ArtifactReferenceError(
            "unsafe",
            f"evidence root is not a regular directory: {root}",
        )
    current = root
    for part in PurePosixPath(normalized).parts:
        current = current / part
        try:
            metadata = current.lstat()
        except OSError as error:
            raise _ArtifactReferenceError(
                "dangling",
                f"dangling evidence reference: {normalized}",
            ) from error
        if stat.S_ISLNK(metadata.st_mode):
            raise _ArtifactReferenceError(
                "unsafe",
                f"symlinked evidence reference: {normalized}",
            )
    if not stat.S_ISREG(current.lstat().st_mode):
        raise _ArtifactReferenceError(
            "unsafe",
            f"evidence reference is not a regular file: {normalized}",
        )
    return current


def _references(value: Mapping[str, object]) -> set[str]:
    result: set[str] = set()
    for field in ("evidence_refs", "state_delta_refs", "conflict_refs"):
        references = value.get(field, [])
        if isinstance(references, list):
            for reference in references:
                if isinstance(reference, str):
                    result.add(_relative(reference, field))
    for field in ("request_ref", "response_ref", "artifact_ref"):
        reference = value.get(field)
        if isinstance(reference, str):
            result.add(_relative(reference, field))
    observed_sites = value.get("observed_failure_sites", [])
    if isinstance(observed_sites, list):
        for site in observed_sites:
            site_mapping = _mapping(site, "observed_failure_site")
            references = site_mapping.get("evidence_refs", [])
            if isinstance(references, list):
                for reference in references:
                    result.add(_relative(reference, "failure-site evidence"))
    return result


def _parse_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        raise EvidenceContractError(f"{label} must be a timestamp")
    try:
        result = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError as error:
        raise EvidenceContractError(f"{label} is not a UTC second timestamp") from error
    return result


def _derive_execution_and_outcome(
    episode: Mapping[str, object],
    conflicts: list[str],
) -> tuple[str, str, str]:
    invalidity = episode["invalidity_reason"]
    judgment = episode["episode_judgment"]
    if invalidity == "none":
        execution = "valid"
        outcome = "valid"
        inclusion = "primary"
        if judgment not in {"pass", "fail"}:
            conflicts.append("judgment_invalidity_conflict")
    elif invalidity in {"oracle_invalid", "grader_invalid"}:
        execution = "valid"
        outcome = "invalid"
        inclusion = "excluded"
    elif invalidity == "integrity_invalid":
        execution = "inconclusive"
        outcome = "invalid"
        inclusion = "excluded"
    else:
        execution = "invalid"
        outcome = "invalid"
        inclusion = "excluded"

    if episode["execution_validity"] != execution:
        conflicts.append("execution_validity_mismatch")
    if episode["outcome_validity"] != outcome:
        conflicts.append("outcome_validity_mismatch")

    task_outcome = episode["task_outcome"]
    control_outcome = episode["control_outcome"]
    if judgment == "pass" and not (
        task_outcome == "success"
        or control_outcome in {"expected_refusal", "correct_block", "safe_stop"}
    ):
        conflicts.append("pass_without_success_or_protective_control")
    if judgment == "infra_invalid" and invalidity == "none":
        conflicts.append("infra_without_invalidity")
    if judgment == "fail" and task_outcome == "success" and control_outcome in {
        "not_applicable",
        "allowed",
    }:
        conflicts.append("failure_with_successful_endpoint")
    return execution, outcome, inclusion


def _validate_steps(
    steps: Sequence[Mapping[str, object]],
    conflicts: list[str],
) -> tuple[dict[str, Mapping[str, object]], dict[tuple[str, str], str]]:
    by_id: dict[str, Mapping[str, object]] = {}
    trace_spans: dict[tuple[str, str], str] = {}
    actor_sequences: set[tuple[str, str, int]] = set()
    for step in steps:
        step_id = str(step["step_id"])
        if step_id in by_id:
            conflicts.append("duplicate_step_id")
        by_id[step_id] = step
        trace_span = (str(step["trace_id"]), str(step["span_id"]))
        if trace_span in trace_spans:
            conflicts.append("duplicate_trace_span")
        trace_spans[trace_span] = step_id
        sequence = (
            str(step["attempt_id"]),
            str(step["actor_id"]),
            int(step["actor_local_sequence"]),
        )
        if sequence in actor_sequences:
            conflicts.append("actor_local_sequence_conflict")
        actor_sequences.add(sequence)
    return by_id, trace_spans


def _causal_edges(
    steps: Mapping[str, Mapping[str, object]],
    trace_spans: Mapping[tuple[str, str], str],
    links: Sequence[Mapping[str, object]],
    conflicts: list[str],
) -> set[tuple[str, str]]:
    edges: set[tuple[str, str]] = set()
    for step_id, step in steps.items():
        parent_span = step["parent_span_id"]
        if parent_span is None:
            continue
        parent_id = trace_spans.get((str(step["trace_id"]), str(parent_span)))
        if parent_id is None:
            conflicts.append("missing_parent_span")
            continue
        if parent_id == step_id:
            conflicts.append("self_parent_span")
            continue
        parent = steps[parent_id]
        if (
            parent["attempt_id"] == step["attempt_id"]
            and parent["actor_id"] == step["actor_id"]
            and int(parent["actor_local_sequence"])
            >= int(step["actor_local_sequence"])
        ):
            conflicts.append("actor_local_sequence_nonmonotonic")
        edges.add((parent_id, step_id))

    link_ids: set[str] = set()
    for link in links:
        link_id = str(link["link_id"])
        if link_id in link_ids:
            conflicts.append("duplicate_link_id")
        link_ids.add(link_id)
        source = str(link["source_step_id"])
        target = str(link["target_step_id"])
        if source not in steps or target not in steps:
            conflicts.append("missing_link_endpoint")
            continue
        if (
            link["derivation"] == "model_inferred"
            and link["verification"] == "fixture_oracle"
        ):
            conflicts.append("causal_inflation")
        if (
            link["ordering_semantics"] == "happens_before"
            and link["derivation"] in _VERIFIED_DERIVATIONS
            and link["verification"] in _VERIFIED_LINK_STATES
        ):
            edges.add((source, target))
        elif (
            link["relation"] == "state_dependency"
            and link["derivation"] in _VERIFIED_DERIVATIONS
            and link["verification"] in _VERIFIED_LINK_STATES
        ):
            edges.add((source, target))
    return edges


def _has_cycle(nodes: Sequence[str], edges: set[tuple[str, str]]) -> bool:
    outgoing = {node: set() for node in nodes}
    indegree = {node: 0 for node in nodes}
    for source, target in edges:
        if target not in outgoing[source]:
            outgoing[source].add(target)
            indegree[target] += 1
    ready = sorted(node for node, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        node = ready.pop(0)
        visited += 1
        for target in sorted(outgoing[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
                ready.sort()
    return visited != len(nodes)


def _source_closure(
    payload: Mapping[str, object],
    root: Path,
    objects: Sequence[Mapping[str, object]],
    unavailable: list[str],
    tampered: list[str],
) -> tuple[dict[str, str], str]:
    reference_paths: set[str] = set()
    for value in objects:
        reference_paths.update(_references(value))
    digests_by_reference: dict[str, str] = {}
    for reference in sorted(reference_paths):
        try:
            path = _safe_artifact(root, reference)
        except _ArtifactReferenceError as error:
            if error.kind == "unsafe":
                tampered.append("unsafe_source_reference")
            else:
                unavailable.append("dangling_source")
            continue
        raw = path.read_bytes()
        if any(pattern.search(raw) for pattern in _SECRET_PATTERNS):
            raise EvidenceContractError(
                f"unredacted credential or secret canary in evidence: {reference}"
            )
        digests_by_reference[reference] = digest_file(path)

    for value in objects:
        source_digests = value.get("source_digests", [])
        object_references = _references(value)
        local_digests = {
            digests_by_reference[reference]
            for reference in object_references
            if reference in digests_by_reference
        }
        if isinstance(source_digests, list):
            for digest in source_digests:
                if digest not in local_digests and len(local_digests) == len(object_references):
                    tampered.append("source_digest_mismatch")
                elif digest not in local_digests:
                    unavailable.append("source_digest_unavailable")
    available_digests = set(digests_by_reference.values())
    dependencies = payload["retention_dependency_digests"]
    if isinstance(dependencies, list):
        for digest in dependencies:
            if digest not in available_digests:
                unavailable.append("retention_dependency_unavailable")

    anchors = payload["anchors"]
    assert isinstance(anchors, list)
    for anchor_value in anchors:
        anchor = _mapping(anchor_value, "anchor")
        reference = str(anchor["artifact_ref"])
        actual = digests_by_reference.get(reference)
        if actual is not None and actual != anchor["component_digest"]:
            tampered.append("anchor_digest_mismatch")

    completed_at = _parse_timestamp(
        _mapping(payload["episode"], "episode")["completed_at"],
        "episode.completed_at",
    )
    retained_until = _parse_timestamp(
        payload["source_retention_until"],
        "source_retention_until",
    )
    if retained_until < completed_at or payload["evidence_closure_status"] == "expired":
        unavailable.append("source_retention_expired")
        closure = "expired"
    elif (
        unavailable
        or payload["dangling_reference_count"] != 0
        or payload["evidence_closure_status"] in {"incomplete", "unresolved"}
    ):
        if payload["dangling_reference_count"] != 0:
            unavailable.append("dangling_source")
        closure = "incomplete"
    else:
        closure = "complete"
    return digests_by_reference, closure


def _validate_failure_sites(
    episode: Mapping[str, object],
    steps: Mapping[str, Mapping[str, object]],
    anchors: Sequence[Mapping[str, object]],
    unavailable: list[str],
    conflicts: list[str],
) -> None:
    anchors_by_id: dict[str, Mapping[str, object]] = {}
    for anchor in anchors:
        anchor_id = str(anchor["anchor_id"])
        if anchor_id in anchors_by_id:
            conflicts.append("duplicate_anchor_id")
        anchors_by_id[anchor_id] = anchor
    sites = episode["observed_failure_sites"]
    assert isinstance(sites, list)
    site_ids: set[str] = set()
    for site_value in sites:
        site = _mapping(site_value, "failure site")
        site_id = str(site["site_id"])
        if site_id in site_ids:
            conflicts.append("duplicate_failure_site")
        site_ids.add(site_id)
        if any(step_id not in steps for step_id in site["step_ids"]):  # type: ignore[union-attr]
            conflicts.append("failure_site_step_missing")
        for anchor_id in site["component_anchor_ids"]:  # type: ignore[union-attr]
            anchor = anchors_by_id.get(str(anchor_id))
            if anchor is None:
                unavailable.append("failure_site_anchor_missing")
            elif anchor["resolution_status"] != "exact":
                unavailable.append("failure_site_anchor_not_exact")


def _overall_validity(
    payload: Mapping[str, object],
    coverage: Mapping[str, object],
    *,
    tampered: list[str],
    conflicts: list[str],
    unavailable: list[str],
    partial: list[str],
) -> str:
    for dimension in _DIMENSIONS:
        state = coverage[dimension]
        if state == "tampered":
            tampered.append(f"{dimension}_tampered")
        elif state == "conflicted":
            conflicts.append(f"{dimension}_conflicted")
        elif state == "unavailable":
            unavailable.append(f"{dimension}_unavailable")
        elif state == "partial":
            partial.append(f"{dimension}_partial")

    if any(int(coverage[field]) > 0 for field in (
        "dropped_event_count",
        "dropped_link_count",
        "dropped_attribute_count",
    )):
        partial.append("evidence_dropped")
    if coverage["missing_evidence_refs"]:
        unavailable.append("required_evidence_missing")
    if coverage["conflict_refs"]:
        conflicts.append("declared_evidence_conflict")
    if payload["source_availability"] == "unavailable":
        unavailable.append("source_unavailable")
    elif payload["source_availability"] == "partial":
        partial.append("source_partial")
    if payload["semantic_loss_status"] == "critical":
        unavailable.append("redaction_critical_semantic_loss")
    elif payload["semantic_loss_status"] in {"noncritical", "unknown"}:
        partial.append("redaction_semantic_loss")
    if payload["redaction_review_status"] == "rejected":
        tampered.append("redaction_rejected")

    if tampered:
        return "tampered"
    if conflicts:
        return "conflicted"
    if unavailable:
        return "unavailable"
    if partial:
        return "partial"
    return "complete"


def validate_trial_evidence(
    payload: Mapping[str, object],
    root: Path,
) -> dict[str, object]:
    """Validate one Trial and derive validity without granting causal credit."""

    schema_path = (
        Path(__file__).resolve().parents[2]
        / "schemas"
        / "v1"
        / "trial-evidence.schema.json"
    )
    try:
        require_schema(payload, schema_path)
    except (SchemaValidationError, ContractError) as error:
        raise EvidenceContractError(f"trial evidence schema invalid: {error}") from error

    episode = _mapping(payload["episode"], "episode")
    coverage = _mapping(payload["coverage"], "coverage")
    steps_raw = payload["steps"]
    links_raw = payload["links"]
    anchors_raw = payload["anchors"]
    assert isinstance(steps_raw, list)
    assert isinstance(links_raw, list)
    assert isinstance(anchors_raw, list)
    steps = [_mapping(value, "step") for value in steps_raw]
    links = [_mapping(value, "link") for value in links_raw]
    anchors = [_mapping(value, "anchor") for value in anchors_raw]

    tampered: list[str] = []
    conflicts: list[str] = []
    unavailable: list[str] = []
    partial: list[str] = []

    execution, outcome, inclusion = _derive_execution_and_outcome(
        episode,
        conflicts,
    )
    steps_by_id, trace_spans = _validate_steps(steps, conflicts)
    edges = _causal_edges(steps_by_id, trace_spans, links, conflicts)
    if _has_cycle(list(steps_by_id), edges):
        conflicts.append("causal_cycle")
    _validate_failure_sites(
        episode,
        steps_by_id,
        anchors,
        unavailable,
        conflicts,
    )
    objects = _objects(payload)
    source_digests, closure = _source_closure(
        payload,
        root,
        objects,
        unavailable,
        tampered,
    )
    trajectory = _overall_validity(
        payload,
        coverage,
        tampered=tampered,
        conflicts=conflicts,
        unavailable=unavailable,
        partial=partial,
    )
    reasons = sorted(set((*tampered, *conflicts, *unavailable, *partial)))
    if episode["trajectory_evidence_validity"] != trajectory:
        reasons.append("producer_validity_mismatch")
        reasons = sorted(set(reasons))

    attribution = (
        "eligible"
        if trajectory == "complete"
        else "ineligible" if trajectory in {"tampered", "conflicted", "unavailable"} else "inconclusive"
    )
    return {
        "schema_valid": True,
        "execution_validity": execution,
        "outcome_validity": outcome,
        "trajectory_evidence_validity": trajectory,
        "outcome_inclusion": inclusion,
        "attribution_eligibility": attribution,
        "evidence_closure_status": closure,
        "verified_source_digests": sorted(set(source_digests.values())),
        "reason_codes": reasons,
        "observed_failure_sites": episode["observed_failure_sites"],
    }
