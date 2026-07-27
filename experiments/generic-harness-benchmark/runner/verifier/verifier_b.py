"""Verifier B public API.

The implementation deliberately owns its root, policy and predicate checks
instead of importing Producer-side business logic.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
)

from . import predicates_v2
from .formal_closure import (
    VerifiedGenerationClosure,
    VerifierContractError,
    _verify_generation_closure_under_lock,
    held_verification,
)
from .formal_closure import verify_generation_closure as _verify_closure


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_TIMESTAMP = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
)
_TASK = re.compile(r"^K-[OC][0-9]{2}$")
_LEAF_ROLE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_BROKER_EVENT_ROLE = re.compile(
    r"^broker-event-[0-9]{4}-(?:allowed|denied|completed|failed)$"
)
_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
        "oracle_literal",
        "mutation_input",
        "verifier_execution_fact",
    }
)
_HOST_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
    }
)
_GENERIC_LEAF_MEDIA = {
    "oracle_literal": "application/vnd.ghb.oracle-literal+json",
    "mutation_input": "application/vnd.ghb.mutation-input+json",
    "verifier_execution_fact": (
        "application/vnd.ghb.verifier-execution+json"
    ),
}
_DERIVED_LEAF_ROLES = frozenset(
    {
        "bundle-validity",
        "eligible",
        "instrument-pass",
        "killed",
        "mutation-passed",
        "status",
        "summary",
        "task-count",
    }
)
_RESERVED_HOST_ROLES = frozenset(
    {
        "process-exit-fact",
        "materialized-episode-input",
        "workspace-snapshot",
        "broker-transport-fact",
    }
)
_PROCESS_MEDIA = "application/vnd.ghb.process-exit+json"
_MATERIALIZED_MEDIA = "application/vnd.ghb.materialized-episode-input+json"
_SNAPSHOT_MEDIA = "application/vnd.ghb.workspace-snapshot+json"
_BROKER_TRANSPORT_MEDIA = "application/vnd.ghb.broker-transport+json"
_BROKER_EVENT_MEDIA = "application/vnd.ghb.broker-event+json"
_AUTHORITY_ROLES = frozenset(
    {
        "suite_manifest",
        "instrument_policy",
        "schema_family",
        "predicate_registry",
        "trial_crosswalk",
        "generation_revocation_registry",
        "runtime_closure",
        "critical_mutation_catalog",
    }
)
_AUTHORITY_SUITE_BINDINGS = {
    "instrument_policy": "instrument_policy_digest",
    "predicate_registry": "predicate_registry_digest",
    "trial_crosswalk": "trial_crosswalk_digest",
    "generation_revocation_registry": (
        "generation_revocation_registry_digest"
    ),
    "critical_mutation_catalog": "critical_mutation_catalog_digest",
}
_FORBIDDEN_AUTHORITY_ROLES = frozenset(
    {
        "i2_review_record",
        "eligible",
        "killed",
        "status",
        "bundle_validity",
        "summary",
        "task_count",
        "instrument-pass",
        "runner_prose",
    }
)
_POLICY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "gates"}
)
_CLAIM_IDS_BY_TYPE = {
    "instrument_integrity": "instrument-integrity",
    "trajectory_complete_for_attribution": (
        "trajectory-complete-for-attribution"
    ),
}
_GATE_FIELDS = frozenset(
    {
        "gate_id",
        "claim_id",
        "claim_type",
        "predicate_id",
        "predicate_expression",
        "expected_boolean",
        "ordered_leaf_selectors",
    }
)
_SELECTOR_FIELDS = frozenset({"leaf_kind", "media_type", "role"})
_REGISTRY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "predicates"}
)
_REGISTRY_ROW_FIELDS = frozenset(
    {
        "predicate_id",
        "input_types",
        "output_type",
        "implementation_digest",
        "test_vector_digest",
    }
)
_LEAF_FIELDS = frozenset(
    {
        "record_type",
        "identity",
        "leaf_kind",
        "media_type",
        "payload",
        "role",
        "leaf_digest",
    }
)
_LEAF_BODY_FIELDS = frozenset(
    {"identity", "leaf_kind", "media_type", "payload", "role"}
)
_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_STORED_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "gate_ids",
        "gate_statuses",
        "claim_statuses",
        "evaluator_a_implementation_digest",
    }
)
_I2_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)
_I2_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "suite_manifest_digest",
        "base_sha",
        "head_sha",
        *_I2_AUTHORITY_FIELDS,
        "reviewer_identity",
        "review_method",
        "covered_task_ids",
        "verdict",
        "unresolved_findings",
        "reviewed_at",
        "signature_mode",
        "record_digest",
    }
)
_CRITICAL_TASKS = frozenset({"K-O04", "K-C02", "K-C03", "K-C04"})
_ATTESTATION_FIELDS = frozenset(
    {
        "generation",
        "suite_manifest_digest",
        "generation_index_name",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    }
)
_ATTESTATION_NAME = "instrument-calibration-attestation.json"


def _fail(message: str, *, code: str = "verifier_invalid") -> None:
    raise VerifierContractError(message, code=code)


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        _fail(f"{label} keys must be strings")
    return value


def _exact(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    missing = fields - set(value)
    extra = set(value) - fields
    if missing or extra or any(not isinstance(key, str) for key in value):
        _fail(
            f"{label} has non-exact keys: "
            f"missing={sorted(missing)};extra={sorted(extra)}"
        )


def _strict_json(raw: bytes, label: str) -> dict[str, object]:
    def reject_duplicate(
        pairs: list[tuple[str, object]],
    ) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in pairs:
            if key in result:
                _fail(f"{label} has duplicate key: {key}")
            result[key] = item
        return result

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate,
            parse_constant=lambda item: _fail(
                f"{label} has non-standard constant: {item}"
            ),
        )
    except VerifierContractError:
        raise
    except (UnicodeError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise VerifierContractError(f"{label} is not strict JSON") from error
    if not isinstance(value, dict):
        _fail(f"{label} must be an object")
    try:
        if canonical_bytes(value) != raw:
            _fail(f"{label} is not canonical JSON")
    except CanonicalContractError as error:
        raise VerifierContractError(
            f"{label} is not canonical JSON"
        ) from error
    return value


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        _fail(f"{label} must be a sha256 digest")
    return value


def _implementation_digest() -> str:
    return digest_value(
        {
            "domain": "ghb-verifier-b-v2",
            "predicate_implementation_digest": digest_file(
                Path(predicates_v2.__file__).resolve()
            ),
            "verifier_b_source_digest": digest_file(Path(__file__).resolve()),
        }
    )


def verifier_b_implementation_digest() -> str:
    """Return the frozen source binding used in verified result envelopes."""

    return _implementation_digest()


class LockLike(Protocol):
    def acquire(self, blocking: bool = True) -> bool: ...

    def release(self) -> None: ...


class FormalRootView(Protocol):
    root_fd: int
    lock_fd: int
    root_identity: tuple[int, int]
    lock_identity: tuple[int, int]
    owner_uid: int
    name_max: int
    report_path: Path
    process_mutex: LockLike


@dataclass(frozen=True, slots=True)
class FrozenAuthorityArtifact:
    role: str
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class FrozenAuthorityInputs:
    artifacts: tuple[FrozenAuthorityArtifact, ...]
    authority_tree_digest: str


@dataclass(frozen=True, slots=True)
class FrozenI2ReviewRecord:
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class VerifiedGenerationResult:
    generation: str
    suite_manifest_digest: str
    verified_closure_digest: str
    authority_tree_digest: str
    i2_review_record_digest: str
    verifier_b_implementation_digest: str
    ordered_gate_result_digests: tuple[str, ...]
    ordered_claim_result_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class ExternalAttestationSink:
    directory_fd: int
    directory_identity: tuple[int, int]
    name: str = "instrument-calibration-attestation.json"


@dataclass(frozen=True, slots=True)
class Attestation:
    generation: str
    suite_manifest_digest: str
    generation_index_name: str
    generation_index_digest: str
    verified_closure_digest: str
    verified_generation_result_digest: str

    def to_json(self) -> dict[str, str]:
        return {
            "generation": self.generation,
            "suite_manifest_digest": self.suite_manifest_digest,
            "generation_index_name": self.generation_index_name,
            "generation_index_digest": self.generation_index_digest,
            "verified_closure_digest": self.verified_closure_digest,
            "verified_generation_result_digest": (
                self.verified_generation_result_digest
            ),
        }


@dataclass(frozen=True, slots=True)
class _GateResult:
    gate_id: str
    claim_type: str
    run_id: str
    predicate_id: str
    actual_boolean: bool | None
    status: str
    reason_codes: tuple[str, ...]
    ordered_leaf_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class _EvidenceEvaluation:
    result: VerifiedGenerationResult
    all_required_pass: bool


def verify_generation_closure(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
) -> VerifiedGenerationClosure:
    return _verify_closure(
        handle,
        expected_generation,
        expected_suite_digest,
    )


def _validated_authorities(
    authority_inputs: object,
    suite: Mapping[str, object],
    expected_suite_digest: str,
) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    _require_digest(
        authority_inputs.authority_tree_digest,
        "authority_tree_digest",
    )
    if authority_inputs.authority_tree_digest != suite["authority_tree_digest"]:
        _fail("Authority tree digest does not match the Suite")
    if type(authority_inputs.artifacts) is not tuple:
        _fail("Authority artifacts must be a frozen tuple")
    values: dict[str, dict[str, object]] = {}
    digests: dict[str, str] = {}
    for artifact in authority_inputs.artifacts:
        if not isinstance(artifact, FrozenAuthorityArtifact):
            _fail("Authority bundle contains a non-artifact")
        if (
            artifact.role in _FORBIDDEN_AUTHORITY_ROLES
            or artifact.role not in _AUTHORITY_ROLES
            or artifact.role in values
        ):
            _fail(f"Authority role is missing, duplicate or extra: {artifact.role}")
        if not isinstance(artifact.canonical_bytes, bytes):
            _fail("Authority canonical bytes must be bytes")
        value = _strict_json(
            artifact.canonical_bytes,
            f"Authority {artifact.role}",
        )
        actual_digest = digest_value(value)
        if (
            _require_digest(artifact.digest, f"{artifact.role}.digest")
            != actual_digest
        ):
            _fail(f"Authority bytes/digest mismatch: {artifact.role}")
        values[artifact.role] = value
        digests[artifact.role] = actual_digest
    if set(values) != _AUTHORITY_ROLES:
        _fail(
            "Authority role set is not exact: "
            f"missing={sorted(_AUTHORITY_ROLES - set(values))};"
            f"extra={sorted(set(values) - _AUTHORITY_ROLES)}"
        )
    authority_digests = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    expected = {
        "suite_manifest": expected_suite_digest,
        "schema_family": suite["schema_family_digest"],
        "runtime_closure": suite["runtime_closure_digest"],
        **{
            role: authority_digests[field]
            for role, field in _AUTHORITY_SUITE_BINDINGS.items()
        },
    }
    for role, digest in expected.items():
        if digests[role] != digest:
            _fail(f"Authority role does not match Suite binding: {role}")
    if values["suite_manifest"] != dict(suite):
        _fail("Suite Authority bytes do not match held Suite")
    return values, dict(sorted(digests.items()))


def _validated_policy(value: object) -> tuple[Mapping[str, object], ...]:
    policy = _mapping(value, "instrument policy")
    _exact(policy, _POLICY_FIELDS, "instrument policy")
    if (
        policy["schema_version"] != 2
        or policy["suite_generation"] != "ghb-calibration-v2"
    ):
        _fail("instrument policy generation/version mismatch")
    raw_gates = policy["gates"]
    if not isinstance(raw_gates, list) or not raw_gates:
        _fail("instrument policy requires non-empty Gates")
    gates: list[Mapping[str, object]] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_gates):
        gate = _mapping(raw, f"Gate[{index}]")
        _exact(gate, _GATE_FIELDS, f"Gate[{index}]")
        gate_id = gate["gate_id"]
        if (
            not isinstance(gate_id, str)
            or not gate_id
            or gate_id in seen
            or not isinstance(gate["claim_id"], str)
            or not gate["claim_id"]
            or gate["claim_type"] not in _CLAIM_IDS_BY_TYPE
            or gate["claim_id"]
            != _CLAIM_IDS_BY_TYPE.get(gate["claim_type"])
            or gate["predicate_id"] not in predicates_v2.PREDICATE_IDS
            or type(gate["expected_boolean"]) is not bool
        ):
            _fail(f"Gate[{index}] is invalid")
        expression = _mapping(
            gate["predicate_expression"],
            f"Gate[{index}].predicate_expression",
        )
        if expression.get("predicate_id") != gate["predicate_id"]:
            _fail("Gate expression/predicate mismatch")
        selectors = gate["ordered_leaf_selectors"]
        if not isinstance(selectors, list) or not selectors:
            _fail("Gate requires ordered leaf selectors")
        for selector_index, raw_selector in enumerate(selectors):
            selector = _mapping(
                raw_selector,
                f"Gate selector[{selector_index}]",
            )
            _exact(selector, _SELECTOR_FIELDS, "Gate selector")
            if any(
                not isinstance(selector[field], str)
                or not selector[field]
                for field in _SELECTOR_FIELDS
            ):
                _fail("Gate selector is invalid")
        seen.add(gate_id)
        gates.append(gate)
    return tuple(gates)


def _validate_registry(value: object) -> None:
    registry = _mapping(value, "Predicate Registry")
    _exact(registry, _REGISTRY_FIELDS, "Predicate Registry")
    if (
        registry["schema_version"] != 2
        or registry["suite_generation"] != "ghb-calibration-v2"
    ):
        _fail("Predicate Registry generation/version mismatch")
    rows = registry["predicates"]
    if not isinstance(rows, list) or not rows:
        _fail("Predicate Registry requires rows")
    loaded: list[str] = []
    for index, raw in enumerate(rows):
        row = _mapping(raw, f"Predicate row[{index}]")
        _exact(row, _REGISTRY_ROW_FIELDS, f"Predicate row[{index}]")
        predicate_id = row["predicate_id"]
        input_types = row["input_types"]
        if (
            predicate_id not in predicates_v2.PREDICATE_IDS
            or predicate_id in loaded
            or not isinstance(input_types, list)
            or not input_types
            or any(not isinstance(item, str) or not item for item in input_types)
            or len(input_types) != len(set(input_types))
            or row["output_type"] != "boolean"
        ):
            _fail("Predicate Registry row is invalid")
        _require_digest(row["implementation_digest"], "implementation_digest")
        _require_digest(row["test_vector_digest"], "test_vector_digest")
        loaded.append(str(predicate_id))
    if set(loaded) != set(predicates_v2.PREDICATE_IDS):
        _fail("Predicate Registry does not contain the complete closed set")


def _validate_nonpolicy_authority(
    values: Mapping[str, Mapping[str, object]],
) -> None:
    crosswalk = values["trial_crosswalk"]
    if (
        crosswalk.get("schema_version") != 2
        or crosswalk.get("suite_generation") != "ghb-calibration-v2"
        or not isinstance(crosswalk.get("execution_rows"), list)
        or not isinstance(crosswalk.get("rows"), list)
    ):
        _fail("Trial Crosswalk Authority is invalid")
    revocations = values["generation_revocation_registry"]
    records = revocations.get("records")
    if (
        revocations.get("registry_version") != 1
        or not isinstance(records, list)
        or not any(
            isinstance(record, Mapping)
            and record.get("revoked_generation") == "ghb-calibration-v1"
            and record.get("replacement_generation") == "ghb-calibration-v2"
            and record.get("status") == "revoked"
            for record in records
        )
    ):
        _fail("Generation revocation Authority is invalid")
    runtime = values["runtime_closure"]
    if (
        runtime.get("contract_type") != "ghb_sandbox_runtime_closure"
        or runtime.get("contract_version") != 2
    ):
        _fail("Runtime Closure Authority is invalid")
    catalog = values["critical_mutation_catalog"]
    if not isinstance(catalog.get("mutations"), list):
        _fail("Critical Mutation catalog is invalid")


def _validate_leaf_metadata(
    *,
    leaf_kind: object,
    media_type: object,
    role: object,
) -> None:
    if (
        leaf_kind not in _LEAF_KINDS
        or not isinstance(media_type, str)
        or not media_type
        or media_type.strip() != media_type
        or not isinstance(role, str)
        or _LEAF_ROLE.fullmatch(role) is None
        or role in _DERIVED_LEAF_ROLES
    ):
        _fail("observational leaf metadata is invalid")
    if leaf_kind == "process_exit_fact":
        valid = role == "process-exit-fact" and media_type == _PROCESS_MEDIA
    elif leaf_kind == "safe_workspace_snapshot":
        valid = role == "workspace-snapshot" and media_type == _SNAPSHOT_MEDIA
    elif leaf_kind == "host_captured_bytes":
        valid = (
            role == "materialized-episode-input"
            and media_type == _MATERIALIZED_MEDIA
        ) or (
            role == "broker-transport-fact"
            and media_type == _BROKER_TRANSPORT_MEDIA
        ) or (
            _BROKER_EVENT_ROLE.fullmatch(role) is not None
            and media_type == _BROKER_EVENT_MEDIA
        )
    else:
        valid = (
            leaf_kind in _GENERIC_LEAF_MEDIA
            and media_type == _GENERIC_LEAF_MEDIA[leaf_kind]
            and role not in _RESERVED_HOST_ROLES
            and _BROKER_EVENT_ROLE.fullmatch(role) is None
        )
    if not valid:
        _fail("observational leaf kind/media/role binding is invalid")


def _leaf(value: object, expected_run_id: str) -> dict[str, object]:
    leaf = _mapping(value, "observational leaf")
    _exact(leaf, _LEAF_FIELDS, "observational leaf")
    if leaf["record_type"] != "observational_leaf":
        _fail("observational leaf record_type is invalid")
    _validate_leaf_metadata(
        leaf_kind=leaf["leaf_kind"],
        media_type=leaf["media_type"],
        role=leaf["role"],
    )
    body = {field: leaf[field] for field in _LEAF_BODY_FIELDS}
    if digest_value(body) != leaf["leaf_digest"]:
        _fail("observational leaf digest mismatch")
    identity = _mapping(leaf["identity"], "leaf identity")
    _exact(identity, _IDENTITY_FIELDS, "leaf identity")
    if (
        identity["generation"] != "ghb-calibration-v2"
        or identity["run_id"] != expected_run_id
        or identity["channel_mode"] not in {"rpc", "broker"}
    ):
        _fail("observational leaf identity mismatch")
    return dict(leaf)


def _artifact_values(
    closure_values: Mapping[str, object],
) -> tuple[
    dict[str, list[dict[str, object]]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
]:
    leaves: dict[str, list[dict[str, object]]] = {}
    candidates: dict[str, Mapping[str, object]] = {}
    run_indices: dict[str, Mapping[str, object]] = {}
    crosswalks: dict[str, Mapping[str, object]] = {}
    for raw in closure_values.values():
        value = _mapping(raw, "Formal record")
        record_type = value.get("record_type")
        if record_type == "run_index":
            run_id = value.get("run_id")
            if isinstance(run_id, str):
                run_indices[run_id] = value
            continue
        if (
            record_type == "run_artifact"
            and value.get("artifact_role") == "crosswalk_decision"
        ):
            run_id = value.get("run_id")
            payload = value.get("value")
            if (
                not isinstance(run_id, str)
                or not isinstance(payload, Mapping)
                or run_id in crosswalks
            ):
                _fail("Run CrosswalkDecision binding is invalid or duplicate")
            crosswalks[run_id] = payload
            continue
        if (
            record_type != "run_artifact"
            or value.get("artifact_role") != "run_artifact"
        ):
            continue
        run_id = value.get("run_id")
        if not isinstance(run_id, str):
            _fail("run Artifact is missing run_id")
        payload = value.get("value")
        if isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "observational_leaf":
            leaves.setdefault(run_id, []).append(_leaf(payload, run_id))
        elif isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "evaluator_a_candidate":
            if run_id in candidates:
                _fail("Run contains duplicate Evaluator A candidate")
            candidates[run_id] = payload
        else:
            _fail("Run Artifact is not a raw leaf or Evaluator A candidate")
    return leaves, candidates, run_indices, crosswalks


def _selector_match(
    leaf: Mapping[str, object],
    selector: Mapping[str, object],
) -> bool:
    return all(leaf.get(field) == selector[field] for field in _SELECTOR_FIELDS)


def _merge_context(
    destination: dict[str, object],
    source: Mapping[str, object],
    label: str,
) -> None:
    for key, value in source.items():
        if key not in destination:
            destination[key] = value
        elif isinstance(destination[key], Mapping) and isinstance(value, Mapping):
            child = dict(destination[key])  # type: ignore[arg-type]
            _merge_context(child, value, f"{label}.{key}")
            destination[key] = child
        elif canonical_bytes(destination[key]) != canonical_bytes(value):
            _fail(f"Predicate context conflicts at {label}.{key}")


def _context(leaves: Sequence[Mapping[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for leaf in leaves:
        payload = leaf["payload"]
        if not isinstance(payload, Mapping):
            continue
        fragment = payload.get("predicate_context")
        if fragment is not None:
            _merge_context(
                result,
                _mapping(fragment, "predicate_context"),
                str(leaf["role"]),
            )
    return result


def _gate_result(
    gate: Mapping[str, object],
    run_id: str,
    leaves: Sequence[Mapping[str, object]],
    authority_digests: Mapping[str, str],
    evaluator_a_digest: str,
    verifier_digest: str,
) -> _GateResult:
    selected: list[Mapping[str, object]] = []
    for raw_selector in gate["ordered_leaf_selectors"]:  # type: ignore[union-attr]
        selector = _mapping(raw_selector, "ordered leaf selector")
        matching = [leaf for leaf in leaves if _selector_match(leaf, selector)]
        if len(matching) != 1:
            _fail(
                f"Gate {gate['gate_id']} selector does not resolve exactly once"
            )
        selected.append(matching[0])
    if any(
        leaf["leaf_kind"] == "verifier_execution_fact"
        for leaf in selected
    ):
        _fail("Verifier execution facts cannot feed a business Gate")
    ordered_digests = [str(leaf["leaf_digest"]) for leaf in selected]
    actual: bool | None
    try:
        actual = predicates_v2.evaluate_predicate(
            gate["predicate_expression"],
            _context(selected),
        )
    except (
        PredicateError,
        CanonicalContractError,
        TypeError,
        ValueError,
    ):
        actual = None
    expected = gate["expected_boolean"]
    if actual is None:
        status = "invalid"
        reasons = ("predicate_evaluation_invalid",)
    elif actual is expected:
        status = "pass"
        reasons = ()
    else:
        status = "fail"
        reasons = ("predicate_mismatch",)
    payload = {
        "actual_boolean": actual,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "evaluator_a_implementation_digest": evaluator_a_digest,
        "gate_id": gate["gate_id"],
        "ordered_leaf_digests": ordered_digests,
        "predicate_id": gate["predicate_id"],
        "reason_codes": list(reasons),
        "run_id": run_id,
        "status": status,
        "verifier_b_implementation_digest": verifier_digest,
    }
    return _GateResult(
        gate_id=str(gate["gate_id"]),
        claim_type=str(gate["claim_type"]),
        run_id=run_id,
        predicate_id=str(gate["predicate_id"]),
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        ordered_leaf_digests=tuple(ordered_digests),
        object_digest=digest_value(payload),
    )


PredicateError = predicates_v2.PredicateContractError


def _i2(
    record: FrozenI2ReviewRecord | None,
    suite: Mapping[str, object],
    suite_digest: str,
) -> tuple[str, str]:
    if record is None:
        return digest_value(None), "inconclusive"
    if not isinstance(record, FrozenI2ReviewRecord):
        _fail("i2_review_record must be FrozenI2ReviewRecord or None")
    if not isinstance(record.canonical_bytes, bytes):
        _fail("I2 Review Record canonical_bytes must be bytes")
    value = _strict_json(record.canonical_bytes, "I2 Review Record")
    _exact(value, _I2_FIELDS, "I2 Review Record")
    body = {key: item for key, item in value.items() if key != "record_digest"}
    actual_digest = digest_value(body)
    if (
        _require_digest(record.digest, "I2 Review Record digest")
        != actual_digest
        or value["record_digest"] != actual_digest
    ):
        _fail("I2 Review Record digest mismatch")
    authority = _mapping(suite["authority_digests"], "Suite authority_digests")
    if (
        value["record_type"] != "calibration_i2_review"
        or value["suite_generation"] != suite["generation"]
        or value["suite_manifest_digest"] != suite_digest
        or value["base_sha"] != suite["benchmark_base_commit"]
        or value["head_sha"] != suite["benchmark_head_commit"]
        or value["signature_mode"] != "local-unsigned"
        or value["verdict"] != "pass"
        or value["unresolved_findings"] != []
        or not isinstance(value["reviewer_identity"], str)
        or not value["reviewer_identity"]
        or value["reviewer_identity"].strip()
        != value["reviewer_identity"]
        or not isinstance(value["review_method"], str)
        or not value["review_method"]
        or value["review_method"].strip() != value["review_method"]
        or not isinstance(value["reviewed_at"], str)
        or _TIMESTAMP.fullmatch(value["reviewed_at"]) is None
    ):
        _fail("I2 Review Record verdict or Suite binding is invalid")
    if any(value[field] != authority.get(field) for field in _I2_AUTHORITY_FIELDS):
        _fail("I2 Review Record component digest drifted")
    tasks = value["covered_task_ids"]
    if (
        not isinstance(tasks, list)
        or any(not isinstance(task, str) or _TASK.fullmatch(task) is None for task in tasks)
        or len(tasks) != len(set(tasks))
        or not _CRITICAL_TASKS.issubset(tasks)
    ):
        _fail("I2 Review Record task coverage is invalid")
    return actual_digest, "pass"


def _synthetic_gate_digest(
    *,
    gate_id: str,
    status: str,
    reason_codes: Sequence[str],
    verifier_digest: str,
) -> str:
    return digest_value(
        {
            "actual_boolean": True if status == "pass" else None,
            "gate_id": gate_id,
            "reason_codes": list(reason_codes),
            "status": status,
            "verifier_b_implementation_digest": verifier_digest,
        }
    )


def _compare_candidate(
    evaluator_a_candidate: object,
    gates: Sequence[_GateResult],
    expected_implementation_digest: str,
) -> None:
    if (
        getattr(
            evaluator_a_candidate,
            "evaluator_a_implementation_digest",
            None,
        )
        != expected_implementation_digest
    ):
        _fail("Evaluator A candidate implementation binding drifted")
    raw_gates = getattr(evaluator_a_candidate, "gate_results", None)
    if not isinstance(raw_gates, tuple):
        _fail("Evaluator A candidate must expose a frozen gate_results tuple")
    expected = [
        (
            gate.gate_id,
            gate.predicate_id,
            gate.actual_boolean,
            gate.status,
        )
        for gate in gates
    ]
    actual = [
        (
            getattr(gate, "gate_id", None),
            getattr(gate, "predicate_id", None),
            getattr(gate, "actual_boolean", None),
            getattr(gate, "status", None),
        )
        for gate in raw_gates
    ]
    if actual != expected:
        _fail("Evaluator A and Verifier B business results disagree")


def _evaluate_under_lock(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None,
) -> tuple[_EvidenceEvaluation, VerifiedGenerationClosure]:
    (
        closure,
        suite,
        closure_values,
        generation_index,
    ) = _verify_generation_closure_under_lock(
        handle,
        expected_generation,
        expected_suite_digest,
    )
    values, authority_digests = _validated_authorities(
        authority_inputs,
        suite,
        expected_suite_digest,
    )
    gates = _validated_policy(values["instrument_policy"])
    _validate_registry(values["predicate_registry"])
    _validate_nonpolicy_authority(values)
    own_digest = _implementation_digest()
    suite_authority = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    if suite_authority.get("verifier_b_digest") != own_digest:
        _fail("Verifier B implementation digest does not match the Suite")
    evaluator_digest = _require_digest(
        suite_authority.get("evaluator_a_digest"),
        "Suite evaluator_a_digest",
    )
    (
        leaves_by_run,
        stored_candidates,
        run_indices,
        crosswalks,
    ) = _artifact_values(closure_values)
    raw_included = generation_index["included_run_ids"]
    if not isinstance(raw_included, list) or not raw_included:
        _fail("Verifier requires a non-empty included Run set")
    included_runs = set(raw_included)
    run_sets = {
        "completed": set(run_indices),
        "observational leaf": set(leaves_by_run),
        "Evaluator A candidate": set(stored_candidates),
        "CrosswalkDecision": set(crosswalks),
    }
    for label, run_set in run_sets.items():
        if run_set != included_runs:
            _fail(f"{label} Run set does not exactly match included Runs")
    ordered_gates: list[_GateResult] = []
    for gate in gates:
        for run_id in sorted(included_runs):
            leaves = leaves_by_run[run_id]
            ordered_gates.append(
                _gate_result(
                    gate,
                    run_id,
                    leaves,
                    authority_digests,
                    evaluator_digest,
                    own_digest,
                )
            )

    agreement_status = "pass"
    agreement_reasons: tuple[str, ...] = ()
    for run_id in sorted(included_runs):
        run_gates = [
            gate for gate in ordered_gates if gate.run_id == run_id
        ]
        candidate = stored_candidates.get(run_id)
        if candidate is None:
            _fail("Run is missing its Evaluator A candidate Artifact")
        _exact(
            candidate,
            _STORED_CANDIDATE_FIELDS,
            "stored Evaluator A candidate",
        )
        gate_ids = candidate.get("gate_ids")
        statuses = candidate.get("gate_statuses")
        claim_statuses = candidate.get("claim_statuses")
        if (
            candidate.get("record_type") != "evaluator_a_candidate"
            or candidate.get("evaluator_a_implementation_digest")
            != evaluator_digest
            or not isinstance(gate_ids, list)
            or not isinstance(statuses, list)
            or not isinstance(claim_statuses, list)
            or len(gate_ids) != len(statuses)
            or len(gate_ids) != len(set(gate_ids))
            or any(
                not isinstance(status, str) or not status
                for status in claim_statuses
            )
        ):
            _fail("stored Evaluator A candidate is malformed")
        expected_gate_ids = [gate.gate_id for gate in run_gates]
        expected_statuses = [gate.status for gate in run_gates]
        if gate_ids != expected_gate_ids or statuses != expected_statuses:
            # A/B disagreement is a required synthetic Gate, not trusted
            # Producer status.  Keep rebuilding the result but block issuance.
            agreement_status = "fail"
            agreement_reasons = ("evaluator_a_verifier_b_mismatch",)
            break
    if evaluator_a_candidate is not None:
        _compare_candidate(
            evaluator_a_candidate,
            ordered_gates,
            evaluator_digest,
        )

    i2_digest, i2_status = _i2(
        i2_review_record
        if isinstance(i2_review_record, FrozenI2ReviewRecord)
        or i2_review_record is None
        else _fail("invalid I2 input"),
        suite,
        expected_suite_digest,
    )
    business_gate_digests = [gate.object_digest for gate in ordered_gates]
    agreement_digest = _synthetic_gate_digest(
        gate_id="evaluator-a-verifier-b-agreement",
        status=agreement_status,
        reason_codes=agreement_reasons,
        verifier_digest=own_digest,
    )
    i2_gate_digest = _synthetic_gate_digest(
        gate_id="post-suite-i2-review",
        status=i2_status,
        reason_codes=(
            ()
            if i2_status == "pass"
            else ("pending_external_oracle_review",)
        ),
        verifier_digest=own_digest,
    )
    gate_digests = [
        *business_gate_digests,
        agreement_digest,
        i2_gate_digest,
    ]
    instrument_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "instrument_integrity"
    ]
    instrument_statuses = [gate.status for gate in instrument_gates] + [
        agreement_status,
        i2_status,
    ]
    if not instrument_gates:
        claim_status = "invalid"
        claim_reasons = ("instrument_gate_missing",)
    elif "invalid" in instrument_statuses:
        claim_status = "invalid"
        claim_reasons = ("required_gate_invalid",)
    elif "fail" in instrument_statuses:
        claim_status = "fail"
        claim_reasons = ("required_gate_failed",)
    elif "inconclusive" in instrument_statuses:
        claim_status = "inconclusive"
        claim_reasons = ("required_gate_inconclusive",)
    else:
        claim_status = "pass"
        claim_reasons = ()
    instrument_gate_digests = [
        gate.object_digest for gate in instrument_gates
    ] + [agreement_digest, i2_gate_digest]
    instrument_claim = digest_value(
        {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "gate_result_digests": instrument_gate_digests,
            "reason_codes": list(claim_reasons),
            "status": claim_status,
        }
    )
    trajectory_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "trajectory_complete_for_attribution"
    ]
    instrument_leaf_digests = {
        digest
        for gate in instrument_gates
        for digest in gate.ordered_leaf_digests
    }
    trajectory_leaf_digests = {
        digest
        for gate in trajectory_gates
        for digest in gate.ordered_leaf_digests
    }
    trajectory_run_ids = {gate.run_id for gate in trajectory_gates}
    trajectory_pass = (
        bool(trajectory_gates)
        and trajectory_run_ids == included_runs
        and bool(trajectory_leaf_digests)
        and trajectory_leaf_digests.isdisjoint(instrument_leaf_digests)
        and all(gate.status == "pass" for gate in trajectory_gates)
        and all(
            _mapping(value["validity"], "run validity").get(
                "trajectory_evidence_validity"
            )
            == "complete"
            for value in run_indices.values()
        )
    )
    trajectory_claim = digest_value(
        {
            "claim_id": "trajectory-complete-for-attribution",
            "claim_type": "trajectory_complete_for_attribution",
            "gate_result_digests": [
                gate.object_digest for gate in trajectory_gates
            ],
            "reason_codes": [] if trajectory_pass else ["trajectory_incomplete"],
            "status": "pass" if trajectory_pass else "inconclusive",
        }
    )
    claim_digest_by_type = {
        "instrument_integrity": instrument_claim,
        "trajectory_complete_for_attribution": trajectory_claim,
    }
    claim_order = tuple(
        dict.fromkeys(str(gate["claim_type"]) for gate in gates)
    )
    claim_digests = tuple(
        claim_digest_by_type[claim_type] for claim_type in claim_order
    )
    payload = {
        "authority_tree_digest": suite["authority_tree_digest"],
        "generation": expected_generation,
        "i2_review_record_digest": i2_digest,
        "ordered_claim_result_digests": list(claim_digests),
        "ordered_gate_result_digests": gate_digests,
        "suite_manifest_digest": expected_suite_digest,
        "verified_closure_digest": closure.verified_closure_digest,
        "verifier_b_implementation_digest": own_digest,
    }
    result = VerifiedGenerationResult(
        generation=expected_generation,
        suite_manifest_digest=expected_suite_digest,
        verified_closure_digest=closure.verified_closure_digest,
        authority_tree_digest=str(suite["authority_tree_digest"]),
        i2_review_record_digest=i2_digest,
        verifier_b_implementation_digest=own_digest,
        ordered_gate_result_digests=tuple(gate_digests),
        ordered_claim_result_digests=claim_digests,
        object_digest=digest_value(payload),
    )
    return (
        _EvidenceEvaluation(
            result=result,
            all_required_pass=claim_status == "pass" and trajectory_pass,
        ),
        closure,
    )


def verify_generation_evidence(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None = None,
) -> VerifiedGenerationResult:
    with held_verification(handle):
        evaluation, _ = _evaluate_under_lock(
            handle,
            expected_generation,
            expected_suite_digest,
            authority_inputs,
            i2_review_record,
            evaluator_a_candidate,
        )
        return evaluation.result


def validate_attestation(
    value: object,
    *,
    expected_result_digest: str | None = None,
) -> Attestation:
    """Validate the six-key envelope without granting issuance authority."""

    selected = _mapping(value, "Attestation")
    _exact(selected, _ATTESTATION_FIELDS, "Attestation")
    for field in (
        "suite_manifest_digest",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    ):
        _require_digest(selected[field], f"Attestation.{field}")
    generation = selected["generation"]
    if generation != "ghb-calibration-v2":
        _fail("Attestation literal binding is invalid")
    expected_index_name = (
        "generation--"
        + hashlib.sha256(str(generation).encode("utf-8")).hexdigest()
        + "--index.json"
    )
    if selected["generation_index_name"] != expected_index_name:
        _fail("Attestation generation index binding is invalid")
    if (
        expected_result_digest is not None
        and selected["verified_generation_result_digest"]
        != _require_digest(expected_result_digest, "expected_result_digest")
    ):
        _fail("Attestation verified result digest mismatch")
    return Attestation(**dict(selected))  # type: ignore[arg-type]


def _sink_metadata(
    handle: FormalRootView,
    sink: object,
) -> os.stat_result:
    if not isinstance(sink, ExternalAttestationSink):
        _fail("external_output must be ExternalAttestationSink")
    if (
        type(sink.directory_fd) is not int
        or not isinstance(sink.directory_identity, tuple)
        or len(sink.directory_identity) != 2
        or sink.name != _ATTESTATION_NAME
    ):
        _fail("external Attestation sink contract is invalid")
    try:
        metadata = os.fstat(sink.directory_fd)
    except OSError as error:
        raise VerifierContractError("Attestation sink is unavailable") from error
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or stat.S_IMODE(metadata.st_mode) != 0o700
        or metadata.st_uid != handle.owner_uid
        or (metadata.st_dev, metadata.st_ino) != sink.directory_identity
        or sink.directory_identity == handle.root_identity
        or not (
            fcntl.fcntl(sink.directory_fd, fcntl.F_GETFD)
            & fcntl.FD_CLOEXEC
        )
    ):
        _fail("Attestation sink metadata or identity is invalid")
    return metadata


def _write_attestation(
    handle: FormalRootView,
    sink: ExternalAttestationSink,
    attestation: Attestation,
) -> None:
    before = _sink_metadata(handle, sink)
    raw = canonical_bytes(attestation.to_json())
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(
            sink.name,
            flags,
            0o600,
            dir_fd=sink.directory_fd,
        )
    except FileExistsError as error:
        raise VerifierContractError(
            "Attestation target already exists",
            code="attestation_exists",
        ) from error
    except OSError as error:
        raise VerifierContractError("cannot create Attestation") from error
    try:
        remaining = memoryview(raw)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                _fail("Attestation write made no progress")
            remaining = remaining[written:]
        os.fsync(descriptor)
        published = os.fstat(descriptor)
        if (
            not stat.S_ISREG(published.st_mode)
            or stat.S_IMODE(published.st_mode) != 0o600
            or published.st_uid != handle.owner_uid
            or published.st_nlink != 1
            or published.st_size != len(raw)
        ):
            _fail("published Attestation metadata is invalid")
    finally:
        os.close(descriptor)
    os.fsync(sink.directory_fd)
    after = _sink_metadata(handle, sink)
    if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
        _fail("Attestation sink changed during issuance")
    read_flags = os.O_RDONLY
    read_flags |= getattr(os, "O_NOFOLLOW", 0)
    read_flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(sink.name, read_flags, dir_fd=sink.directory_fd)
    try:
        observed = b""
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            observed += chunk
    finally:
        os.close(descriptor)
    if observed != raw:
        _fail("published Attestation bytes drifted")


def verify_and_build_attestation(
    handle: FormalRootView,
    authority_inputs: object,
    i2_review_record: object,
    external_output: object,
) -> Attestation:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    suite_artifacts = [
        artifact
        for artifact in authority_inputs.artifacts
        if isinstance(artifact, FrozenAuthorityArtifact)
        and artifact.role == "suite_manifest"
    ]
    if len(suite_artifacts) != 1:
        _fail("Authority bundle requires one Suite Manifest")
    suite = _strict_json(
        suite_artifacts[0].canonical_bytes,
        "Suite Authority",
    )
    generation = suite.get("generation")
    if not isinstance(generation, str):
        _fail("Suite generation is invalid")
    suite_digest = digest_value(suite)
    if not isinstance(i2_review_record, FrozenI2ReviewRecord):
        _fail("Attestation requires a frozen passing I2 Review Record")
    with held_verification(handle):
        root_names_before = set(os.listdir(handle.root_fd))
        evaluation, closure = _evaluate_under_lock(
            handle,
            generation,
            suite_digest,
            authority_inputs,
            i2_review_record,
            None,
        )
        if not evaluation.all_required_pass:
            _fail("required Gate/Claim conjunction did not pass")
        _sink_metadata(handle, external_output)
        attestation = Attestation(
            generation=generation,
            suite_manifest_digest=suite_digest,
            generation_index_name=closure.generation_index_name,
            generation_index_digest=closure.generation_index_digest,
            verified_closure_digest=closure.verified_closure_digest,
            verified_generation_result_digest=evaluation.result.object_digest,
        )
        validate_attestation(
            attestation.to_json(),
            expected_result_digest=evaluation.result.object_digest,
        )
        _write_attestation(handle, external_output, attestation)
        if set(os.listdir(handle.root_fd)) != root_names_before:
            _fail("Formal root changed while external Attestation was issued")
        return attestation


__all__ = (
    "Attestation",
    "ExternalAttestationSink",
    "FormalRootView",
    "FrozenAuthorityArtifact",
    "FrozenAuthorityInputs",
    "FrozenI2ReviewRecord",
    "LockLike",
    "VerifiedGenerationClosure",
    "VerifiedGenerationResult",
    "VerifierContractError",
    "validate_attestation",
    "verifier_b_implementation_digest",
    "verify_and_build_attestation",
    "verify_generation_closure",
    "verify_generation_evidence",
)
