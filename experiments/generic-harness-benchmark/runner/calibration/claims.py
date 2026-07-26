"""Finite M0/M1 Claim evaluation and local unsigned attestation rebuild."""

from __future__ import annotations

import stat
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
)
from .predicates import PredicateContractError, evaluate_predicate
from .revocation import require_generation_active
from .schema_validation import SchemaValidationError, require_schema


_GENERATION = "ghb-calibration-v1"
CLAIM_TYPES = {
    "instrument_integrity",
    "known_good_detected",
    "known_bad_rejected",
    "no_op_equivalence",
    "placebo_no_benefit",
    "correct_refusal_recognized",
    "candidate_infra_separated",
    "trajectory_complete_for_attribution",
}
_CLAIM_FIELDS = {
    "claim_id",
    "claim_type",
    "subject_digest",
    "claim_statement",
    "evidence_refs",
    "argument_rule_id",
    "required_evidence_profile_digest",
    "assumptions",
    "known_defeaters",
    "counterevidence_refs",
    "issued_at",
    "expiry",
}
_POLICY_FIELDS = {
    "claim_level",
    "verifier_identity",
    "allowed_claim_types",
    "claim_rules",
    "forbidden_statement_terms",
    "policy_digest",
}
_EVIDENCE_FIELDS = {
    "profile_result",
    "predicate_context",
    "artifact_root",
    "evidence_ref_digests",
    "resolved_defeaters",
    "verified_at",
    "source_retention_until",
}
_RESULT_FIELDS = {
    "claim_id",
    "claim_type",
    "subject_digest",
    "policy_digest",
    "claim_statement",
    "evidence_refs",
    "argument_rule_id",
    "required_evidence_profile_digest",
    "evidence_eligibility",
    "eligibility_reasons",
    "assumptions",
    "known_defeaters",
    "counterevidence_refs",
    "verification_status",
    "verifier_identity",
    "issued_at",
    "expiry",
    "claim_digest",
}
_FROZEN_INPUT_FIELDS = {
    "claim_level",
    "suite_generation",
    "instrument_ids",
    "arm_digests",
    "candidate_and_incumbent_digests",
    "runner_digest",
    "adapter_digest",
    "suite_and_task_digests",
    "oracle_and_grader_digests",
    "trajectory_evidence_schema_and_digest",
    "model_and_config_digest",
    "provider_epoch",
    "environment_digest",
    "budget_envelope",
    "trial_ids",
    "gate_results",
    "evidence_closure_status",
    "source_retention_until",
    "issued_at",
    "expiry",
    "issuer_identity",
    "signature_mode",
    "source_manifest_path",
    "artifact_root",
}
_REQUIRED_GATE_IDS = {
    "arm-set",
    "environment",
    "grader",
    "predicate-registry",
    "redaction-retention-policy",
    "resource-policy",
    "runner",
    "schema-set",
    "task-suite",
    "trial-crosswalk",
}
_DIGEST_PREFIX = "sha256:"


class ClaimContractError(ContractError):
    """A finite Claim or Attestation violates the calibration contract."""


def _exact(value: Mapping[str, object], fields: set[str], label: str) -> None:
    missing = sorted(fields - set(value))
    unknown = sorted(set(value) - fields)
    if missing:
        raise ClaimContractError(f"{label} missing fields: {', '.join(missing)}")
    if unknown:
        raise ClaimContractError(f"{label} has unknown fields: {', '.join(unknown)}")


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ClaimContractError(f"{label} must be an object")
    return value


def _string_list(value: object, label: str) -> list[str]:
    if (
        not isinstance(value, list)
        or any(not isinstance(item, str) or not item for item in value)
        or len(set(value)) != len(value)
    ):
        raise ClaimContractError(f"{label} must be unique non-empty strings")
    return value


def _digest(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value.startswith(_DIGEST_PREFIX)
        or len(value) != len(_DIGEST_PREFIX) + 64
        or any(character not in "0123456789abcdef" for character in value[7:])
    ):
        raise ClaimContractError(f"{label} must be a sha256 digest")
    return value


def _timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        raise ClaimContractError(f"{label} must be a timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError as error:
        raise ClaimContractError(f"{label} must be a UTC second timestamp") from error


def _relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ClaimContractError(f"{label} must be a non-empty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ClaimContractError(f"{label} must be a normalized relative path")
    return path.as_posix()


def _safe_file(root: Path, relative: object) -> Path:
    normalized = _relative(relative, "artifact path")
    try:
        metadata = root.lstat()
    except OSError as error:
        raise ClaimContractError(f"artifact root is unavailable: {root}") from error
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
        raise ClaimContractError(f"artifact root is unsafe: {root}")
    current = root
    for part in PurePosixPath(normalized).parts:
        current = current / part
        try:
            metadata = current.lstat()
        except OSError as error:
            raise ClaimContractError(f"artifact source is missing: {normalized}") from error
        if stat.S_ISLNK(metadata.st_mode):
            raise ClaimContractError(f"artifact source is symlinked: {normalized}")
    if not stat.S_ISREG(current.lstat().st_mode):
        raise ClaimContractError(f"artifact source is not a regular file: {normalized}")
    return current


def _claim_schema_path() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "schemas"
        / "v1"
        / "gate-claim-result.schema.json"
    )


def _experiment_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _attestation_schema_path() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "schemas"
        / "v1"
        / "instrument-calibration-attestation.schema.json"
    )


def _require_claim_result(result: Mapping[str, object]) -> None:
    _exact(result, _RESULT_FIELDS, "claim result")
    wrapper = {
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v1",
        "evidence_profile_results": [],
        "claim_results": [dict(result)],
        "gate": {
            "generation_eligible": result["verification_status"] == "pass",
            "failure_reasons": [],
            "evaluated_claim_ids": [result["claim_id"]],
        },
    }
    try:
        require_schema(wrapper, _claim_schema_path())
    except (SchemaValidationError, ContractError) as error:
        raise ClaimContractError(f"claim result schema invalid: {error}") from error
    body = dict(result)
    declared = body.pop("claim_digest")
    if digest_value(body) != declared:
        raise ClaimContractError("claim result digest mismatch")


def _evaluate_claim_historical_v1(
    claim: Mapping[str, object],
    evidence: Mapping[str, object],
    policy: Mapping[str, object],
) -> dict[str, object]:
    """Evaluate one finite M0/M1 Claim without mutating Episode validity."""

    _exact(claim, _CLAIM_FIELDS, "claim")
    _exact(policy, _POLICY_FIELDS, "claim policy")
    _exact(evidence, _EVIDENCE_FIELDS, "claim evidence")

    claim_type = claim["claim_type"]
    if claim_type not in CLAIM_TYPES:
        raise ClaimContractError(f"unsupported claim type: {claim_type}")
    allowed_types = _string_list(policy["allowed_claim_types"], "allowed_claim_types")
    if set(allowed_types) != CLAIM_TYPES or claim_type not in allowed_types:
        raise ClaimContractError("claim policy does not bind the exact finite claim set")
    if policy["claim_level"] not in {"M0", "M1"}:
        raise ClaimContractError("claim policy level exceeds M1")

    policy_body = dict(policy)
    declared_policy_digest = _digest(
        policy_body.pop("policy_digest"),
        "policy_digest",
    )
    if digest_value(policy_body) != declared_policy_digest:
        raise ClaimContractError("claim policy digest mismatch")

    statement = claim["claim_statement"]
    if not isinstance(statement, str) or not statement:
        raise ClaimContractError("claim statement must be non-empty")
    forbidden_terms = _string_list(
        policy["forbidden_statement_terms"],
        "forbidden_statement_terms",
    )
    folded_statement = statement.casefold()
    if any(term.casefold() in folded_statement for term in forbidden_terms):
        raise ClaimContractError("forbidden claim wording exceeds M0/M1 scope")

    rules = _mapping(policy["claim_rules"], "claim_rules")
    if set(rules) != CLAIM_TYPES:
        raise ClaimContractError("claim policy rules do not cover the exact finite set")
    rule = _mapping(rules[claim_type], f"claim_rules.{claim_type}")
    _exact(
        rule,
        {
            "argument_rule_id",
            "required_evidence_profile_digest",
            "expression",
        },
        "claim rule",
    )
    if (
        claim["argument_rule_id"] != rule["argument_rule_id"]
        or claim["required_evidence_profile_digest"]
        != rule["required_evidence_profile_digest"]
    ):
        raise ClaimContractError("claim does not match its frozen argument rule")
    expression = _mapping(rule["expression"], "claim rule expression")
    if expression.get("predicate_id") != claim["argument_rule_id"]:
        raise ClaimContractError("argument_rule_id does not bind expression predicate")

    profile = _mapping(evidence["profile_result"], "evidence profile result")
    if (
        profile.get("required_evidence_profile_digest")
        != claim["required_evidence_profile_digest"]
    ):
        profile_status = "ineligible"
        reasons = ["required_evidence_profile_mismatch"]
    else:
        profile_status = profile.get("attribution_eligibility")
        reasons = list(
            _string_list(
                profile.get("eligibility_reasons", []),
                "profile eligibility reasons",
            )
        )

    artifact_root = evidence["artifact_root"]
    if not isinstance(artifact_root, Path):
        raise ClaimContractError("artifact_root must be a Path")
    expected_ref_digests = _mapping(
        evidence["evidence_ref_digests"],
        "evidence_ref_digests",
    )
    evidence_refs = _string_list(claim["evidence_refs"], "claim evidence_refs")
    for reference in evidence_refs:
        expected = expected_ref_digests.get(reference)
        if expected is None:
            reasons.append("evidence_source_digest_missing")
            continue
        try:
            path = _safe_file(artifact_root, reference)
        except ClaimContractError:
            reasons.append("evidence_source_missing")
            continue
        if digest_file(path) != expected:
            reasons.append("evidence_source_digest_mismatch")

    issued_at = _timestamp(claim["issued_at"], "claim.issued_at")
    expiry = _timestamp(claim["expiry"], "claim.expiry")
    verified_at = _timestamp(evidence["verified_at"], "evidence.verified_at")
    retained_until = _timestamp(
        evidence["source_retention_until"],
        "evidence.source_retention_until",
    )
    if issued_at > expiry or verified_at > expiry:
        reasons.append("claim_expired_before_verification")
    if retained_until < expiry:
        reasons.append("source_retention_insufficient")

    defeaters = _string_list(claim["known_defeaters"], "known_defeaters")
    resolved = set(
        _string_list(evidence["resolved_defeaters"], "resolved_defeaters")
    )
    if any(defeater not in resolved for defeater in defeaters):
        reasons.append("unresolved_defeater")

    profile_eligibility = (
        profile_status
        if profile_status in {"eligible", "ineligible", "inconclusive"}
        else "ineligible"
    )
    hard_reasons = sorted(set(reasons))
    if profile_eligibility == "inconclusive" and not hard_reasons:
        eligibility = "inconclusive"
        verification = "inconclusive"
    elif profile_eligibility != "eligible" or hard_reasons:
        eligibility = "ineligible"
        verification = "invalid"
    else:
        try:
            predicate_passed = evaluate_predicate(
                expression,
                _mapping(evidence["predicate_context"], "predicate_context"),
            )
        except PredicateContractError as error:
            raise ClaimContractError(f"claim predicate is invalid: {error}") from error
        eligibility = "eligible"
        counterevidence = _string_list(
            claim["counterevidence_refs"],
            "counterevidence_refs",
        )
        verification = "pass" if predicate_passed and not counterevidence else "fail"
        if counterevidence:
            hard_reasons.append("counterevidence_present")
            hard_reasons = sorted(set(hard_reasons))

    result = {
        "claim_id": claim["claim_id"],
        "claim_type": claim_type,
        "subject_digest": claim["subject_digest"],
        "policy_digest": declared_policy_digest,
        "claim_statement": statement,
        "evidence_refs": evidence_refs,
        "argument_rule_id": claim["argument_rule_id"],
        "required_evidence_profile_digest": claim[
            "required_evidence_profile_digest"
        ],
        "evidence_eligibility": eligibility,
        "eligibility_reasons": hard_reasons,
        "assumptions": _string_list(claim["assumptions"], "assumptions"),
        "known_defeaters": defeaters,
        "counterevidence_refs": _string_list(
            claim["counterevidence_refs"],
            "counterevidence_refs",
        ),
        "verification_status": verification,
        "verifier_identity": policy["verifier_identity"],
        "issued_at": claim["issued_at"],
        "expiry": claim["expiry"],
    }
    result["claim_digest"] = digest_value(result)
    _require_claim_result(result)
    return result


def evaluate_claim(
    claim: Mapping[str, object],
    evidence: Mapping[str, object],
    policy: Mapping[str, object],
) -> dict[str, object]:
    """Reject current evaluation through the revoked v1 Claim API."""

    require_generation_active(
        _GENERATION,
        purpose="evaluate-claim",
        source_root=_experiment_root(),
    )
    return _evaluate_claim_historical_v1(claim, evidence, policy)


def _validate_source_manifest(
    root: Path,
    relative: object,
) -> tuple[Mapping[str, object], Path]:
    path = _safe_file(root, relative)
    manifest = load_object(path, label="attestation source manifest")
    _exact(
        manifest,
        {"schema_version", "suite_generation", "sources", "claim_results"},
        "attestation source manifest",
    )
    if (
        manifest["schema_version"] != 1
        or manifest["suite_generation"] != "ghb-calibration-v1"
    ):
        raise ClaimContractError("attestation source manifest generation mismatch")
    for field in ("sources", "claim_results"):
        if not isinstance(manifest[field], list):
            raise ClaimContractError(f"source manifest {field} must be an array")
    return manifest, path


def _manifest_entries(
    values: object,
    fields: set[str],
    label: str,
) -> list[Mapping[str, object]]:
    if not isinstance(values, list):
        raise ClaimContractError(f"{label} must be an array")
    result: list[Mapping[str, object]] = []
    seen_paths: set[str] = set()
    for index, value in enumerate(values):
        entry = _mapping(value, f"{label}[{index}]")
        _exact(entry, fields, f"{label}[{index}]")
        path = _relative(entry["path"], f"{label}[{index}].path")
        if path in seen_paths:
            raise ClaimContractError(f"duplicate source path: {path}")
        seen_paths.add(path)
        _digest(entry["digest"], f"{label}[{index}].digest")
        result.append(entry)
    return result


def _verify_manifest_files(
    root: Path,
    manifest: Mapping[str, object],
) -> tuple[
    list[Mapping[str, object]],
    list[Mapping[str, object]],
]:
    sources = _manifest_entries(
        manifest["sources"],
        {"path", "digest", "role"},
        "sources",
    )
    claims = _manifest_entries(
        manifest["claim_results"],
        {"path", "digest"},
        "claim_results",
    )
    roles: set[str] = set()
    for entry in sources:
        role = entry["role"]
        if not isinstance(role, str) or not role:
            raise ClaimContractError("source role must be non-empty")
        if role in roles:
            raise ClaimContractError(f"duplicate source role: {role}")
        roles.add(role)
    for entry in (*sources, *claims):
        path = _safe_file(root, entry["path"])
        if digest_file(path) != entry["digest"]:
            raise ClaimContractError(
                f"source digest mismatch: {entry['path']}"
            )
    return sources, claims


def _frozen_inputs_without_runtime(
    frozen_inputs: Mapping[str, object],
) -> dict[str, object]:
    return {
        key: value
        for key, value in frozen_inputs.items()
        if key != "artifact_root"
    }


def _build_attestation_historical_v1(
    frozen_inputs: Mapping[str, object],
    claim_results: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Build a local-unsigned M0/M1 bundle from verified finite Claims."""

    _exact(frozen_inputs, _FROZEN_INPUT_FIELDS, "frozen input")
    if frozen_inputs["claim_level"] not in {"M0", "M1"}:
        raise ClaimContractError("attestation claim level exceeds M1")
    if frozen_inputs["signature_mode"] != "local-unsigned":
        raise ClaimContractError("only local-unsigned attestations are supported")
    if frozen_inputs["suite_generation"] != "ghb-calibration-v1":
        raise ClaimContractError("suite generation mismatch")
    if frozen_inputs["evidence_closure_status"] != "complete":
        raise ClaimContractError("attestation evidence closure is not complete")

    issued_at = _timestamp(frozen_inputs["issued_at"], "attestation.issued_at")
    expiry = _timestamp(frozen_inputs["expiry"], "attestation.expiry")
    retention = _timestamp(
        frozen_inputs["source_retention_until"],
        "attestation.source_retention_until",
    )
    if issued_at > expiry:
        raise ClaimContractError("attestation expires before issue")
    if retention < expiry:
        raise ClaimContractError("attestation source retention is insufficient")

    artifact_root = frozen_inputs["artifact_root"]
    if not isinstance(artifact_root, Path):
        raise ClaimContractError("frozen input artifact_root must be a Path")
    manifest, manifest_path = _validate_source_manifest(
        artifact_root,
        frozen_inputs["source_manifest_path"],
    )
    sources, claim_entries = _verify_manifest_files(artifact_root, manifest)
    sources_by_role = {str(entry["role"]): entry for entry in sources}
    if set(sources_by_role) != _REQUIRED_GATE_IDS | {"frozen-inputs"}:
        raise ClaimContractError("source manifest does not bind the required frozen inputs")

    frozen_entry = sources_by_role["frozen-inputs"]
    persisted_frozen = load_object(
        _safe_file(artifact_root, frozen_entry["path"]),
        label="persisted frozen inputs",
    )
    if canonical_bytes(persisted_frozen) != canonical_bytes(
        _frozen_inputs_without_runtime(frozen_inputs)
    ):
        raise ClaimContractError("persisted frozen input snapshot mismatch")

    gate_results = frozen_inputs["gate_results"]
    if not isinstance(gate_results, list):
        raise ClaimContractError("gate_results must be an array")
    gates_by_id: dict[str, Mapping[str, object]] = {}
    for value in gate_results:
        gate = _mapping(value, "gate result")
        _exact(gate, {"gate_id", "status", "digest"}, "gate result")
        gate_id = str(gate["gate_id"])
        if gate_id in gates_by_id:
            raise ClaimContractError(f"duplicate gate result: {gate_id}")
        if gate["status"] != "pass":
            raise ClaimContractError(f"required gate is not pass: {gate_id}")
        gates_by_id[gate_id] = gate
    if set(gates_by_id) != _REQUIRED_GATE_IDS:
        raise ClaimContractError("gate_results do not cover the exact required gate set")
    for gate_id, gate in gates_by_id.items():
        if sources_by_role[gate_id]["digest"] != gate["digest"]:
            raise ClaimContractError(f"gate/source digest mismatch: {gate_id}")
    if frozen_inputs["runner_digest"] != gates_by_id["runner"]["digest"]:
        raise ClaimContractError("runner digest is not bound to runner gate")
    if frozen_inputs["environment_digest"] != gates_by_id["environment"]["digest"]:
        raise ClaimContractError("environment digest is not bound to environment gate")

    results: list[Mapping[str, object]] = []
    seen_claim_ids: set[str] = set()
    entries_by_digest = {
        str(entry["digest"]): entry for entry in claim_entries
    }
    if len(entries_by_digest) != len(claim_entries):
        raise ClaimContractError("duplicate claim-result source digest")
    for result in claim_results:
        _require_claim_result(result)
        claim_id = str(result["claim_id"])
        if claim_id in seen_claim_ids:
            raise ClaimContractError(f"duplicate claim id: {claim_id}")
        seen_claim_ids.add(claim_id)
        if (
            result["evidence_eligibility"] != "eligible"
            or result["verification_status"] != "pass"
        ):
            raise ClaimContractError("attestation accepts only verified eligible Claims")
        if _timestamp(result["expiry"], "claim.expiry") < expiry:
            raise ClaimContractError("claim expires before attestation")
        serialized_digest = digest_value(result)
        matching_entry = entries_by_digest.get(serialized_digest)
        if matching_entry is None:
            raise ClaimContractError("claim result is not closed by source manifest")
        persisted = load_object(
            _safe_file(artifact_root, matching_entry["path"]),
            label="persisted claim result",
        )
        if canonical_bytes(persisted) != canonical_bytes(result):
            raise ClaimContractError("persisted claim result differs from evaluated Claim")
        results.append(result)
    if len(results) != len(claim_entries):
        raise ClaimContractError("source manifest contains unclaimed Claim results")

    ordered_results = sorted(results, key=lambda result: str(result["claim_id"]))
    claim_digests = [str(result["claim_digest"]) for result in ordered_results]
    source_manifest_gate = {
        "gate_id": "source-manifest",
        "status": "pass",
        "digest": digest_file(manifest_path),
    }
    attestation = {
        key: frozen_inputs[key]
        for key in (
            "claim_level",
            "suite_generation",
            "instrument_ids",
            "arm_digests",
            "candidate_and_incumbent_digests",
            "runner_digest",
            "adapter_digest",
            "suite_and_task_digests",
            "oracle_and_grader_digests",
            "trajectory_evidence_schema_and_digest",
            "model_and_config_digest",
            "provider_epoch",
            "environment_digest",
            "budget_envelope",
            "trial_ids",
        )
    }
    attestation.update(
        {
            "schema_version": 1,
            "gate_results": [
                dict(gates_by_id[gate_id])
                for gate_id in sorted(gates_by_id)
            ]
            + [source_manifest_gate],
            "claim_digests": claim_digests,
            "claim_bundle_digest": digest_value(ordered_results),
            "bundle_validity": "valid",
            "evidence_closure_status": "complete",
            "source_retention_until": frozen_inputs["source_retention_until"],
            "issued_at": frozen_inputs["issued_at"],
            "expiry": frozen_inputs["expiry"],
            "issuer_identity": frozen_inputs["issuer_identity"],
            "signature_mode": "local-unsigned",
        }
    )
    try:
        require_schema(attestation, _attestation_schema_path())
    except (SchemaValidationError, ContractError) as error:
        raise ClaimContractError(f"attestation schema invalid: {error}") from error
    return attestation


def build_attestation(
    frozen_inputs: Mapping[str, object],
    claim_results: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Reject current construction through the revoked v1 Attestation API."""

    require_generation_active(
        _GENERATION,
        purpose="build-attestation",
        source_root=_experiment_root(),
    )
    return _build_attestation_historical_v1(frozen_inputs, claim_results)


def _verification_failure(
    mismatches: Sequence[str],
    rebuilt: Mapping[str, object] | None = None,
) -> dict[str, object]:
    return {
        "valid": False,
        "mismatches": sorted(set(mismatches)),
        "rebuilt_attestation": rebuilt,
    }


def _verify_attestation_historical_v1(
    attestation: Mapping[str, object],
    artifact_root: Path,
) -> dict[str, object]:
    """Rebuild from retained sources; never trust only the outer object."""

    mismatches: list[str] = []
    try:
        require_schema(attestation, _attestation_schema_path())
    except (SchemaValidationError, ContractError):
        return _verification_failure(["attestation_schema_invalid"])

    manifest_path = artifact_root / "attestation-source-manifest.json"
    try:
        manifest = load_object(manifest_path, label="attestation source manifest")
    except ContractError:
        return _verification_failure(["source_manifest_missing"])
    manifest_gates = [
        gate
        for gate in attestation["gate_results"]  # type: ignore[union-attr]
        if isinstance(gate, Mapping) and gate.get("gate_id") == "source-manifest"
    ]
    if len(manifest_gates) != 1:
        return _verification_failure(["source_manifest_gate_invalid"])
    if digest_file(manifest_path) != manifest_gates[0]["digest"]:
        mismatches.append("source_manifest_digest_mismatch")

    try:
        _exact(
            manifest,
            {"schema_version", "suite_generation", "sources", "claim_results"},
            "source manifest",
        )
        sources = _manifest_entries(
            manifest["sources"],
            {"path", "digest", "role"},
            "sources",
        )
        claim_entries = _manifest_entries(
            manifest["claim_results"],
            {"path", "digest"},
            "claim_results",
        )
    except ClaimContractError:
        return _verification_failure([*mismatches, "source_manifest_contract_invalid"])

    for entry in (*sources, *claim_entries):
        relative = str(entry["path"])
        try:
            path = _safe_file(artifact_root, relative)
        except ClaimContractError:
            mismatches.append(f"source_missing:{relative}")
            continue
        if digest_file(path) != entry["digest"]:
            mismatches.append(f"source_digest_mismatch:{relative}")
    if mismatches:
        return _verification_failure(mismatches)

    frozen_entries = [
        entry for entry in sources if entry.get("role") == "frozen-inputs"
    ]
    if len(frozen_entries) != 1:
        return _verification_failure(["frozen_inputs_source_invalid"])
    try:
        frozen_inputs = load_object(
            _safe_file(artifact_root, frozen_entries[0]["path"]),
            label="frozen inputs",
        )
        claim_results = [
            load_object(
                _safe_file(artifact_root, entry["path"]),
                label="claim result",
            )
            for entry in claim_entries
        ]
        runtime_inputs = dict(frozen_inputs)
        runtime_inputs["artifact_root"] = artifact_root
        rebuilt = _build_attestation_historical_v1(
            runtime_inputs,
            claim_results,
        )
    except (ClaimContractError, ContractError):
        return _verification_failure(["attestation_rebuild_failed"])
    if canonical_bytes(rebuilt) != canonical_bytes(attestation):
        return _verification_failure(["attestation_content_mismatch"], rebuilt)
    return {
        "valid": True,
        "mismatches": [],
        "rebuilt_attestation": rebuilt,
    }


def verify_attestation(
    attestation: Mapping[str, object],
    artifact_root: Path,
) -> dict[str, object]:
    """Reject current verification through the revoked v1 Attestation API."""

    require_generation_active(
        _GENERATION,
        purpose="verify-attestation",
        source_root=_experiment_root(),
    )
    return _verify_attestation_historical_v1(attestation, artifact_root)
