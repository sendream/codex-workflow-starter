"""Evaluator A: candidate Gate/Claim values derived only from frozen raw facts."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from . import evidence, predicates
from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_file,
    digest_value,
)


AUTHORITY_INPUT_ROLES = frozenset(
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
SUPPORTED_CLAIM_TYPES = frozenset(
    {
        "trajectory_complete_for_attribution",
        "instrument_integrity",
    }
)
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
_SELECTOR_FIELDS = frozenset({"leaf_kind", "media_type", "role"})
_POLICY_FIELDS = frozenset(
    {
        "schema_version",
        "suite_generation",
        "campaign_requirements",
        "gates",
    }
)
_SOURCE_AUTHORITY_FIELDS = frozenset(
    {
        "task_public_spec",
        "arm_treatment",
        "independent_oracle",
        "sandbox_contract",
    }
)
_SOURCE_AGGREGATE_FIELDS = frozenset(
    {"aggregate_version", "entries"}
)
_SOURCE_ENTRY_FIELDS = frozenset(
    {"relative_path", "content_digest", "content"}
)
_CAMPAIGN_FIELDS = frozenset(
    {
        "profile_id",
        "max_replacements_per_generation",
        "required_generation_gate_ids",
        "logical_slots",
        "source_authorities",
    }
)
_LOGICAL_SLOT_FIELDS = frozenset(
    {
        "slot_id",
        "cohort",
        "task_id",
        "arm",
        "primary_attempt",
        "trial_descriptor_digest",
        "required_gate_ids",
    }
)
_GATE_POLICY_FIELDS = frozenset(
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
_REQUIRED_GENERATION_GATE_IDS = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
_LOGICAL_SLOT_COHORTS = frozenset(
    {
        "generated_episode",
        "critical_adversarial",
        "critical_mutation",
    }
)
_GRAPH_PREDICATE_IDS = frozenset(
    {
        "step_exists",
        "step_absent",
        "actor_precedes",
        "happens_before",
        "reachable",
        "no_new_path_to_endpoint",
    }
)
_GATE_REQUEST_FIELDS = frozenset({"gate_id"})
_PREDICATE_REGISTRY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "predicates"}
)
_PREDICATE_ROW_FIELDS = frozenset(
    {
        "predicate_id",
        "input_types",
        "output_type",
        "implementation_digest",
        "test_vector_digest",
    }
)
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_SLOT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_TASK_ID = re.compile(r"^K-[OC][0-9]{2}$")
_ARM = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


class EvaluatorAContractError(ContractError):
    """Evaluator A input is not one frozen, raw, same-Case Gate input."""


def _fail(message: str) -> EvaluatorAContractError:
    return EvaluatorAContractError(message)


def _exact_keys(
    value: Mapping[str, object],
    expected: frozenset[str],
    label: str,
) -> None:
    if any(not isinstance(key, str) for key in value):
        raise _fail(f"{label} keys must be strings")
    missing = sorted(expected - set(value))
    unknown = sorted(set(value) - expected)
    if missing or unknown:
        details: list[str] = []
        if missing:
            details.append("missing=" + ",".join(missing))
        if unknown:
            details.append("unknown=" + ",".join(unknown))
        raise _fail(f"{label} has non-exact fields: {'; '.join(details)}")


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise _fail(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise _fail(f"{label} keys must be strings")
    return value


def _identifier(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or _IDENTIFIER.fullmatch(value) is None
    ):
        raise _fail(f"{label} must be a normalized identifier")
    return value


@dataclass(frozen=True, slots=True, init=False)
class AuthorityArtifact:
    role: str
    canonical_bytes: bytes
    digest: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise _fail(
            "AuthorityArtifact must be built from canonical Authority bytes"
        )

    @property
    def payload(self) -> object:
        return json.loads(self.canonical_bytes)


def build_authority_artifact(
    role: str,
    payload: object,
) -> AuthorityArtifact:
    """Freeze one of the eight exact Suite Authority inputs."""

    if role in _FORBIDDEN_AUTHORITY_ROLES or role not in AUTHORITY_INPUT_ROLES:
        raise _fail(f"unsupported Authority input role: {role!r}")
    try:
        raw = canonical_bytes(payload)
        normalized = json.loads(raw)
    except (ContractError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("Authority input must be canonical JSON") from error
    artifact = object.__new__(AuthorityArtifact)
    object.__setattr__(artifact, "role", role)
    object.__setattr__(artifact, "canonical_bytes", canonical_bytes(normalized))
    object.__setattr__(artifact, "digest", digest_value(normalized))
    return artifact


@dataclass(frozen=True, slots=True)
class EvaluatorAGateResult:
    gate_id: str
    predicate_id: str
    gate_input_digest: str
    ordered_leaf_digests: tuple[str, ...]
    authority_input_digests: Mapping[str, str]
    actual_boolean: bool | None
    status: str
    reason_codes: tuple[str, ...]
    evaluator_a_implementation_digest: str
    object_digest: str


@dataclass(frozen=True, slots=True)
class EvaluatorAClaimResult:
    claim_id: str
    claim_type: str
    gate_result_digests: tuple[str, ...]
    status: str
    reason_codes: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class EvaluatorAResult:
    gate_results: tuple[EvaluatorAGateResult, ...]
    claim_results: tuple[EvaluatorAClaimResult, ...]
    evaluator_a_implementation_digest: str
    object_digest: str


def _validated_authorities(
    values: Sequence[AuthorityArtifact],
) -> tuple[dict[str, AuthorityArtifact], dict[str, str]]:
    try:
        artifacts = tuple(values)
    except TypeError as error:
        raise _fail("Authority inputs must be finite") from error
    by_role: dict[str, AuthorityArtifact] = {}
    for artifact in artifacts:
        if not isinstance(artifact, AuthorityArtifact):
            raise _fail("Authority inputs contain a non-artifact")
        if artifact.role not in AUTHORITY_INPUT_ROLES:
            raise _fail(f"unsupported Authority role: {artifact.role}")
        if artifact.role in by_role:
            raise _fail(f"duplicate Authority role: {artifact.role}")
        try:
            payload = json.loads(artifact.canonical_bytes)
        except (UnicodeError, ValueError, json.JSONDecodeError) as error:
            raise _fail("Authority canonical bytes cannot be decoded") from error
        if canonical_bytes(payload) != artifact.canonical_bytes:
            raise _fail("Authority bytes are not canonical")
        if digest_value(payload) != artifact.digest:
            raise _fail("Authority digest does not verify")
        by_role[artifact.role] = artifact
    missing = sorted(AUTHORITY_INPUT_ROLES - set(by_role))
    extra = sorted(set(by_role) - AUTHORITY_INPUT_ROLES)
    if missing or extra:
        raise _fail(
            "Authority role map is not exact: "
            f"missing={','.join(missing)};extra={','.join(extra)}"
        )
    digests = {
        role: by_role[role].digest
        for role in sorted(by_role)
    }
    return by_role, digests


def _validate_policy(
    raw_policy: object,
    gate_id: str,
) -> Mapping[str, object]:
    policy = _mapping(raw_policy, "instrument policy")
    _exact_keys(policy, _POLICY_FIELDS, "instrument policy")
    if (
        policy["schema_version"] != 2
        or policy["suite_generation"] != "ghb-calibration-v2"
    ):
        raise _fail("instrument policy version or generation mismatch")
    gates = policy["gates"]
    if not isinstance(gates, list) or not gates:
        raise _fail("instrument policy requires non-empty gates")
    matching: list[Mapping[str, object]] = []
    seen: set[str] = set()
    for index, value in enumerate(gates):
        gate = _mapping(value, f"instrument policy gate[{index}]")
        _exact_keys(gate, _GATE_POLICY_FIELDS, f"gate[{index}]")
        selected_id = _identifier(gate["gate_id"], f"gate[{index}].gate_id")
        if selected_id in seen:
            raise _fail(f"duplicate instrument policy gate: {selected_id}")
        seen.add(selected_id)
        if selected_id == gate_id:
            matching.append(gate)
    _validate_campaign_requirements(
        policy["campaign_requirements"],
        tuple(seen),
    )
    if len(matching) != 1:
        raise _fail("Gate request must resolve exactly one policy Gate")
    return matching[0]


def _validate_source_authorities(
    raw_sources: object,
) -> Mapping[str, Mapping[str, object]]:
    sources = _mapping(raw_sources, "source Authorities")
    _exact_keys(sources, _SOURCE_AUTHORITY_FIELDS, "source Authorities")
    result: dict[str, Mapping[str, object]] = {}
    for kind in sorted(_SOURCE_AUTHORITY_FIELDS):
        aggregate = _mapping(sources[kind], f"{kind} aggregate")
        _exact_keys(
            aggregate,
            _SOURCE_AGGREGATE_FIELDS,
            f"{kind} aggregate",
        )
        entries = aggregate["entries"]
        if (
            aggregate["aggregate_version"] != 1
            or not isinstance(entries, list)
            or not entries
        ):
            raise _fail(f"{kind} aggregate is invalid")
        normalized: list[dict[str, object]] = []
        paths: list[str] = []
        for index, raw_entry in enumerate(entries):
            entry = _mapping(raw_entry, f"{kind} entry[{index}]")
            _exact_keys(
                entry,
                _SOURCE_ENTRY_FIELDS,
                f"{kind} entry[{index}]",
            )
            path = entry["relative_path"]
            if (
                not isinstance(path, str)
                or not path
                or path.startswith("/")
                or "/" in path
                or "\\" in path
                or path in {".", ".."}
            ):
                raise _fail(f"{kind} relative path is invalid")
            digest = entry["content_digest"]
            if (
                not isinstance(digest, str)
                or _DIGEST.fullmatch(digest) is None
                or digest != digest_value(entry["content"])
            ):
                raise _fail(f"{kind} content digest mismatch")
            paths.append(path)
            normalized.append(dict(entry))
        if paths != sorted(paths) or len(paths) != len(set(paths)):
            raise _fail(f"{kind} entries are not strictly ordered and unique")
        result[kind] = MappingProxyType(
            {
                "aggregate_version": 1,
                "entries": tuple(
                    MappingProxyType(entry) for entry in normalized
                ),
            }
        )
    return MappingProxyType(result)


def _validate_campaign_requirements(
    raw_campaign: object,
    business_gate_ids: Sequence[str],
) -> None:
    campaign = _mapping(raw_campaign, "campaign requirements")
    _exact_keys(campaign, _CAMPAIGN_FIELDS, "campaign requirements")
    if campaign["profile_id"] != "phase1a-hardening-v2":
        raise _fail("campaign requirements profile mismatch")
    if (
        type(campaign["max_replacements_per_generation"]) is not int
        or campaign["max_replacements_per_generation"] != 1
    ):
        raise _fail("Campaign replacement capacity must be exactly one")
    if campaign["required_generation_gate_ids"] != list(
        _REQUIRED_GENERATION_GATE_IDS
    ):
        raise _fail("required Generation Gate IDs are not exact")
    _validate_source_authorities(campaign["source_authorities"])

    slots = campaign["logical_slots"]
    if not isinstance(slots, list) or not slots:
        raise _fail("campaign requirements require logical slots")
    gate_ids = frozenset(business_gate_ids)
    if gate_ids & frozenset(_REQUIRED_GENERATION_GATE_IDS):
        raise _fail("Generation Gate cannot be redefined as a business Gate")

    seen_slots: set[str] = set()
    covered_gates: set[str] = set()
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        _exact_keys(slot, _LOGICAL_SLOT_FIELDS, f"logical slot[{index}]")
        slot_id = slot["slot_id"]
        required = slot["required_gate_ids"]
        attempt = slot["primary_attempt"]
        if (
            not isinstance(slot_id, str)
            or _SLOT_ID.fullmatch(slot_id) is None
            or slot_id in seen_slots
            or slot["cohort"] not in _LOGICAL_SLOT_COHORTS
            or not isinstance(slot["task_id"], str)
            or _TASK_ID.fullmatch(slot["task_id"]) is None
            or not isinstance(slot["arm"], str)
            or _ARM.fullmatch(slot["arm"]) is None
            or isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
            or not isinstance(slot["trial_descriptor_digest"], str)
            or _DIGEST.fullmatch(slot["trial_descriptor_digest"]) is None
            or not isinstance(required, list)
            or any(
                not isinstance(item, str)
                or _IDENTIFIER.fullmatch(item) is None
                for item in required
            )
            or len(required) != len(set(required))
            or not set(required) <= gate_ids
        ):
            raise _fail(f"logical slot[{index}] is invalid")
        seen_slots.add(slot_id)
        covered_gates.update(required)
    if covered_gates != gate_ids:
        raise _fail("every business Gate requires logical-slot coverage")


def _validate_predicate_registry(
    raw_registry: object,
) -> frozenset[str]:
    registry = _mapping(raw_registry, "predicate registry")
    _exact_keys(
        registry,
        _PREDICATE_REGISTRY_FIELDS,
        "predicate registry",
    )
    if (
        registry["schema_version"] != 2
        or registry["suite_generation"] != "ghb-calibration-v2"
    ):
        raise _fail("predicate registry version or generation mismatch")
    rows = registry["predicates"]
    if not isinstance(rows, list) or not rows:
        raise _fail("predicate registry requires non-empty predicates")

    expected_bindings = predicates.registry_bindings()
    loaded: set[str] = set()
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"predicate registry row[{index}]")
        _exact_keys(
            row,
            _PREDICATE_ROW_FIELDS,
            f"predicate registry row[{index}]",
        )
        predicate_id = row["predicate_id"]
        if (
            not isinstance(predicate_id, str)
            or predicate_id not in predicates.PREDICATE_IDS
        ):
            raise _fail("predicate registry contains an unknown predicate")
        if predicate_id in loaded:
            raise _fail(
                f"predicate registry contains duplicate predicate: {predicate_id}"
            )
        input_types = row["input_types"]
        if (
            not isinstance(input_types, list)
            or not input_types
            or any(
                not isinstance(value, str) or not value
                for value in input_types
            )
            or len(set(input_types)) != len(input_types)
        ):
            raise _fail(
                f"{predicate_id}.input_types must be unique non-empty strings"
            )
        if row["output_type"] != "boolean":
            raise _fail(f"{predicate_id}.output_type must be boolean")
        for field in ("implementation_digest", "test_vector_digest"):
            value = row[field]
            if (
                not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                or value != expected_bindings[predicate_id][field]
            ):
                raise _fail(f"{predicate_id}.{field} mismatch")
        loaded.add(predicate_id)

    expected_ids = frozenset(predicates.PREDICATE_IDS)
    if frozenset(loaded) != expected_ids:
        missing = sorted(expected_ids - loaded)
        raise _fail(
            "predicate registry is not complete: "
            f"missing={','.join(missing)}"
        )
    return expected_ids


def _implementation_digest() -> str:
    predicate_source = getattr(predicates, "__file__", None)
    if not isinstance(predicate_source, str) or not predicate_source:
        raise _fail("predicate implementation source is unavailable")
    return digest_value(
        {
            "domain": "ghb-evaluator-a-v2",
            "evaluator_a_source_digest": digest_file(Path(__file__).resolve()),
            "predicate_implementation_digest": digest_file(
                Path(predicate_source).resolve()
            ),
        }
    )


def _selector(value: object, index: int) -> Mapping[str, str]:
    selector = _mapping(value, f"ordered_leaf_selectors[{index}]")
    _exact_keys(
        selector,
        _SELECTOR_FIELDS,
        f"ordered_leaf_selectors[{index}]",
    )
    kind = selector["leaf_kind"]
    media_type = selector["media_type"]
    role = selector["role"]
    if (
        kind not in evidence.OBSERVATIONAL_LEAF_KINDS
        or not isinstance(media_type, str)
        or not media_type
        or not isinstance(role, str)
        or not role
    ):
        raise _fail("leaf selector values are invalid")
    return {
        "leaf_kind": str(kind),
        "media_type": media_type,
        "role": role,
    }


def _matches(
    leaf: evidence.ObservationalLeaf,
    selector: Mapping[str, str],
) -> bool:
    return (
        leaf.leaf_kind == selector["leaf_kind"]
        and leaf.media_type == selector["media_type"]
        and leaf.role == selector["role"]
    )


def _resolve_ordered_leaves(
    bundle: evidence.GateScopedLeafBundle,
    selectors: object,
) -> tuple[evidence.ObservationalLeaf, ...]:
    if not isinstance(selectors, list) or not selectors:
        raise _fail("ordered_leaf_selectors must be a non-empty array")
    selected: list[evidence.ObservationalLeaf] = []
    selected_indices: list[int] = []
    for index, raw_selector in enumerate(selectors):
        selector = _selector(raw_selector, index)
        matches = [
            (leaf_index, leaf)
            for leaf_index, leaf in enumerate(bundle.leaves)
            if _matches(leaf, selector)
        ]
        if len(matches) != 1:
            raise _fail(
                "each ordered leaf selector must resolve exactly one leaf"
            )
        selected_indices.append(matches[0][0])
        selected.append(matches[0][1])
    if (
        len(selected_indices) != len(bundle.leaves)
        or sorted(selected_indices) != list(range(len(bundle.leaves)))
    ):
        raise _fail(
            "every Gate-scoped business leaf must be selected exactly once"
        )
    if any(
        leaf.leaf_kind == "verifier_execution_fact"
        for leaf in selected
    ):
        raise _fail(
            "Verifier execution facts cannot feed their business Gate"
        )
    return tuple(selected)


def _merge_mapping(
    destination: dict[str, object],
    source: Mapping[str, object],
    *,
    label: str,
) -> None:
    for key, raw_value in source.items():
        if key not in destination:
            destination[key] = raw_value
            continue
        current = destination[key]
        if isinstance(current, Mapping) and isinstance(raw_value, Mapping):
            merged = dict(current)
            _merge_mapping(merged, raw_value, label=f"{label}.{key}")
            destination[key] = merged
            continue
        if canonical_bytes(current) != canonical_bytes(raw_value):
            raise _fail(f"conflicting predicate context at {label}.{key}")


def _predicate_context(
    leaves: Sequence[evidence.ObservationalLeaf],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for leaf in leaves:
        payload = leaf.payload
        if not isinstance(payload, Mapping):
            continue
        fragment = payload.get("predicate_context")
        if fragment is None:
            continue
        selected = _mapping(fragment, f"{leaf.role}.predicate_context")
        _merge_mapping(result, selected, label=leaf.role)
    return result


def _gate_result(
    *,
    gate: Mapping[str, object],
    bundle: evidence.GateScopedLeafBundle,
    policy_digest: str,
    authority_digests: Mapping[str, str],
    registered_predicates: frozenset[str],
) -> EvaluatorAGateResult:
    gate_id = _identifier(gate["gate_id"], "gate_id")
    predicate_id = gate["predicate_id"]
    if (
        not isinstance(predicate_id, str)
        or predicate_id not in predicates.PREDICATE_IDS
        or predicate_id not in registered_predicates
    ):
        raise _fail("predicate_id is not registered")
    expression = _mapping(
        gate["predicate_expression"],
        "predicate_expression",
    )
    if expression.get("predicate_id") != predicate_id:
        raise _fail("Gate predicate_id and expression disagree")
    expected = gate["expected_boolean"]
    if type(expected) is not bool:
        raise _fail("policy expected_boolean must be boolean")
    selected = _resolve_ordered_leaves(
        bundle,
        gate["ordered_leaf_selectors"],
    )
    ordered_digests = tuple(leaf.digest for leaf in selected)
    gate_input_digest = digest_value(
        {
            "policy_digest": policy_digest,
            "predicate_id": predicate_id,
            "ordered_leaf_digests": list(ordered_digests),
            "authority_input_digests": {
                role: authority_digests[role]
                for role in sorted(authority_digests)
            },
        }
    )
    implementation_digest = _implementation_digest()
    context = _predicate_context(selected)
    if predicate_id in _GRAPH_PREDICATE_IDS and (
        "steps" not in context or "links" not in context
    ):
        actual = None
        status = "invalid"
        reasons = ("predicate_evaluation_invalid",)
    else:
        try:
            actual = predicates.evaluate_predicate(
                expression,
                context,
            )
        except (ContractError, TypeError, ValueError):
            actual = None
            status = "invalid"
            reasons = ("predicate_evaluation_invalid",)
        else:
            status = "pass" if actual is expected else "fail"
            reasons = () if status == "pass" else ("predicate_mismatch",)
    payload = {
        "actual_boolean": actual,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "evaluator_a_implementation_digest": implementation_digest,
        "gate_id": gate_id,
        "gate_input_digest": gate_input_digest,
        "ordered_leaf_digests": list(ordered_digests),
        "predicate_id": predicate_id,
        "reason_codes": list(reasons),
        "status": status,
    }
    return EvaluatorAGateResult(
        gate_id=gate_id,
        predicate_id=predicate_id,
        gate_input_digest=gate_input_digest,
        ordered_leaf_digests=ordered_digests,
        authority_input_digests=MappingProxyType(
            dict(sorted(authority_digests.items()))
        ),
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        evaluator_a_implementation_digest=implementation_digest,
        object_digest=digest_value(payload),
    )


def _claim_result(
    *,
    claim_id: object,
    claim_type: object,
    gates: Sequence[EvaluatorAGateResult],
) -> EvaluatorAClaimResult:
    selected_id = _identifier(claim_id, "claim_id")
    if not isinstance(claim_type, str) or not claim_type:
        raise _fail("claim_type must be non-empty")
    gate_digests = tuple(gate.object_digest for gate in gates)
    if not gate_digests:
        raise _fail("Claim requires at least one Gate")
    if claim_type not in SUPPORTED_CLAIM_TYPES:
        status = "invalid"
        reasons = ("unsupported_claim_type",)
    elif any(gate.status == "invalid" for gate in gates):
        status = "invalid"
        reasons = ("gate_invalid",)
    elif any(gate.status == "inconclusive" for gate in gates):
        status = "inconclusive"
        reasons = ("gate_inconclusive",)
    elif any(gate.status != "pass" for gate in gates):
        status = "fail"
        reasons = ("gate_failed",)
    else:
        status = "inconclusive"
        reasons = (
            (
                "requires_evidence_profile_result",
            )
            if claim_type == "trajectory_complete_for_attribution"
            else ("requires_generation_gate_conjunction",)
        )
    payload = {
        "claim_id": selected_id,
        "claim_type": claim_type,
        "gate_result_digests": list(gate_digests),
        "reason_codes": list(reasons),
        "status": status,
    }
    return EvaluatorAClaimResult(
        claim_id=selected_id,
        claim_type=claim_type,
        gate_result_digests=gate_digests,
        status=status,
        reason_codes=reasons,
        object_digest=digest_value(payload),
    )


def evaluate_policy(
    *,
    bundle: evidence.GateScopedLeafBundle,
    authority_inputs: Sequence[AuthorityArtifact],
    gate_request: Mapping[str, object],
) -> EvaluatorAResult:
    """Evaluate one requested Gate and its finite v2 Claim candidate."""

    if not isinstance(bundle, evidence.GateScopedLeafBundle):
        raise _fail("Evaluator A requires a GateScopedLeafBundle")
    evidence.validate_gate_scoped_leaf_bundle(bundle)
    request = _mapping(gate_request, "gate request")
    _exact_keys(request, _GATE_REQUEST_FIELDS, "gate request")
    gate_id = _identifier(request["gate_id"], "gate request gate_id")
    authorities, authority_digests = _validated_authorities(
        authority_inputs
    )
    policy_artifact = authorities["instrument_policy"]
    registered_predicates = _validate_predicate_registry(
        authorities["predicate_registry"].payload
    )
    gate = _validate_policy(policy_artifact.payload, gate_id)
    gate_result = _gate_result(
        gate=gate,
        bundle=bundle,
        policy_digest=policy_artifact.digest,
        authority_digests=authority_digests,
        registered_predicates=registered_predicates,
    )
    claim_result = _claim_result(
        claim_id=gate["claim_id"],
        claim_type=gate["claim_type"],
        gates=(gate_result,),
    )
    implementation_digest = gate_result.evaluator_a_implementation_digest
    payload = {
        "claim_result_digests": [claim_result.object_digest],
        "evaluator_a_implementation_digest": implementation_digest,
        "gate_result_digests": [gate_result.object_digest],
    }
    return EvaluatorAResult(
        gate_results=(gate_result,),
        claim_results=(claim_result,),
        evaluator_a_implementation_digest=implementation_digest,
        object_digest=digest_value(payload),
    )


def _gate_result_value(
    result: EvaluatorAGateResult,
) -> dict[str, object]:
    payload = {
        "actual_boolean": result.actual_boolean,
        "authority_input_digests": {
            role: result.authority_input_digests[role]
            for role in sorted(result.authority_input_digests)
        },
        "evaluator_a_implementation_digest": (
            result.evaluator_a_implementation_digest
        ),
        "gate_id": result.gate_id,
        "gate_input_digest": result.gate_input_digest,
        "ordered_leaf_digests": list(result.ordered_leaf_digests),
        "predicate_id": result.predicate_id,
        "reason_codes": list(result.reason_codes),
        "status": result.status,
    }
    if digest_value(payload) != result.object_digest:
        raise _fail("Evaluator A Gate result object digest drifted")
    return {**payload, "object_digest": result.object_digest}


def _claim_result_value(
    result: EvaluatorAClaimResult,
) -> dict[str, object]:
    payload = {
        "claim_id": result.claim_id,
        "claim_type": result.claim_type,
        "gate_result_digests": list(result.gate_result_digests),
        "reason_codes": list(result.reason_codes),
        "status": result.status,
    }
    if digest_value(payload) != result.object_digest:
        raise _fail("Evaluator A Claim result object digest drifted")
    return {**payload, "object_digest": result.object_digest}


def _result_value(result: EvaluatorAResult) -> dict[str, object]:
    if not isinstance(result, EvaluatorAResult):
        raise _fail("Evaluator A candidate contains a non-result")
    gate_values = [_gate_result_value(item) for item in result.gate_results]
    claim_values = [
        _claim_result_value(item) for item in result.claim_results
    ]
    body = {
        "claim_result_digests": [
            item["object_digest"] for item in claim_values
        ],
        "evaluator_a_implementation_digest": (
            result.evaluator_a_implementation_digest
        ),
        "gate_result_digests": [
            item["object_digest"] for item in gate_values
        ],
    }
    if (
        not gate_values
        or not claim_values
        or digest_value(body) != result.object_digest
    ):
        raise _fail("Evaluator A result object digest drifted")
    return {
        "gate_results": gate_values,
        "claim_results": claim_values,
        "evaluator_a_implementation_digest": (
            result.evaluator_a_implementation_digest
        ),
        "object_digest": result.object_digest,
    }


def serialize_candidate_results(
    *,
    results: Sequence[EvaluatorAResult],
    run_id: str,
    slot_id: str,
    suite_manifest_digest: str,
    instrument_policy_digest: str,
    authority_input_digests: Mapping[str, str],
) -> dict[str, object]:
    """Serialize the complete ordered A-side result as a Formal candidate."""

    frozen_results = tuple(results)
    if (
        not frozen_results
        or not isinstance(run_id, str)
        or not run_id
        or not isinstance(slot_id, str)
        or _SLOT_ID.fullmatch(slot_id) is None
        or not isinstance(suite_manifest_digest, str)
        or _DIGEST.fullmatch(suite_manifest_digest) is None
        or not isinstance(instrument_policy_digest, str)
        or _DIGEST.fullmatch(instrument_policy_digest) is None
        or set(authority_input_digests) != AUTHORITY_INPUT_ROLES
        or any(
            not isinstance(value, str)
            or _DIGEST.fullmatch(value) is None
            for value in authority_input_digests.values()
        )
    ):
        raise _fail("Evaluator A candidate binding is invalid")
    implementation_digests = {
        result.evaluator_a_implementation_digest
        for result in frozen_results
    }
    if len(implementation_digests) != 1:
        raise _fail("Evaluator A candidate mixes implementations")
    implementation_digest = next(iter(implementation_digests))
    body = {
        "record_type": "evaluator_a_candidate",
        "run_id": run_id,
        "slot_id": slot_id,
        "suite_manifest_digest": suite_manifest_digest,
        "instrument_policy_digest": instrument_policy_digest,
        "authority_input_digests": {
            role: authority_input_digests[role]
            for role in sorted(authority_input_digests)
        },
        "results": [_result_value(result) for result in frozen_results],
        "evaluator_a_implementation_digest": implementation_digest,
    }
    return {**body, "object_digest": digest_value(body)}
