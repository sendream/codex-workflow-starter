"""Fail-closed calibration generation revocation controls."""

from __future__ import annotations

import math
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .contract_io import ContractError, digest_value, load_object


_REGISTRY_FIELDS = frozenset({"records", "registry_version"})
_RECORD_FIELDS = frozenset(
    {
        "evidence_commit",
        "issuer_identity",
        "reason_codes",
        "record_type",
        "replacement_generation",
        "revoked_generation",
        "status",
    }
)
_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
_GENERATION_PATTERN = re.compile(
    r"^ghb-calibration-v[1-9][0-9]*(?:-g[1-9][0-9]*)?$"
)
_REASON_CODE_PATTERN = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
_HISTORICAL_MEASUREMENT_FIELDS = (
    "primary_episode_count",
    "task_count",
    "arm_count",
    "model_call_count",
    "critical_grader_mutation_count",
    "critical_grader_mutation_killed",
    "critical_grader_mutation_kill_rate",
    "critical_trace_mutation_count",
    "critical_trace_mutation_killed",
    "critical_trace_mutation_kill_rate",
    "measured_wall_ms",
)
_HISTORICAL_RATE_FIELDS = frozenset(
    {
        "critical_grader_mutation_kill_rate",
        "critical_trace_mutation_kill_rate",
    }
)


class RevocationContractError(ContractError):
    """The tracked generation revocation registry is invalid."""


@dataclass(frozen=True)
class RevocationRecord:
    revoked_generation: str
    replacement_generation: str
    status: str
    reason_codes: tuple[str, ...]
    evidence_commit: str
    issuer_identity: str
    record_type: str
    record_digest: str


class GenerationRevoked(ContractError):
    """A current entry point requested a revoked calibration generation."""

    def __init__(
        self,
        generation: str,
        purpose: str,
        record: RevocationRecord,
    ) -> None:
        self.generation = generation
        self.purpose = purpose
        self.record = record
        super().__init__(
            f"{generation} is revoked for {purpose}; "
            f"use {record.replacement_generation}"
        )

    def as_report(self) -> dict[str, object]:
        return {
            "evidence_commit": self.record.evidence_commit,
            "generation": self.generation,
            "purpose": self.purpose,
            "reason_code": "generation_revoked",
            "reason_codes": list(self.record.reason_codes),
            "record_digest": self.record.record_digest,
            "replacement_generation": self.record.replacement_generation,
        }


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise RevocationContractError(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise RevocationContractError(f"{label} keys must be strings")
    return value


def _exact_keys(
    value: Mapping[str, object],
    expected: frozenset[str],
    label: str,
) -> None:
    missing = sorted(expected - set(value))
    unknown = sorted(set(value) - expected)
    if missing:
        raise RevocationContractError(
            f"{label} missing fields: {', '.join(missing)}"
        )
    if unknown:
        raise RevocationContractError(
            f"{label} has unknown fields: {', '.join(unknown)}"
        )


def _string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise RevocationContractError(
            f"{label} must be a normalized non-empty string"
        )
    return value


def _generation(value: object, label: str) -> str:
    generation = _string(value, label)
    if _GENERATION_PATTERN.fullmatch(generation) is None:
        raise RevocationContractError(
            f"{label} must be a calibration generation identifier"
        )
    return generation


def _reason_codes(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise RevocationContractError(f"{label} must be a non-empty array")
    result: list[str] = []
    for index, item in enumerate(value):
        reason = _string(item, f"{label}[{index}]")
        if _REASON_CODE_PATTERN.fullmatch(reason) is None:
            raise RevocationContractError(
                f"{label}[{index}] must be a reason code"
            )
        result.append(reason)
    if len(set(result)) != len(result):
        raise RevocationContractError(f"{label} must not contain duplicates")
    return tuple(result)


def _git(
    repository_root: Path,
    *arguments: str,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", "-C", str(repository_root), *arguments],
            check=check,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise RevocationContractError(
            f"Git revocation evidence verification failed: {' '.join(arguments)}"
        ) from error


def verify_evidence_commit(
    repo_root: Path,
    commit: str,
    implementation_commit: str,
) -> str:
    """Return a full evidence commit proven to precede the implementation."""

    if _COMMIT_PATTERN.fullmatch(commit) is None:
        raise RevocationContractError(
            "evidence commit must be a full lowercase commit"
        )
    if _COMMIT_PATTERN.fullmatch(implementation_commit) is None:
        raise RevocationContractError(
            "implementation commit must be a full lowercase commit"
        )
    _git(repo_root, "cat-file", "-e", f"{commit}^{{commit}}")
    _git(
        repo_root,
        "cat-file",
        "-e",
        f"{implementation_commit}^{{commit}}",
    )
    relationship = _git(
        repo_root,
        "merge-base",
        "--is-ancestor",
        commit,
        implementation_commit,
        check=False,
    )
    if relationship.returncode != 0:
        raise RevocationContractError(
            "evidence commit is not an ancestor of the implementation commit"
        )
    return commit


def load_revocations(source_root: Path) -> dict[str, RevocationRecord]:
    """Load the strict tracked registry and compute canonical record digests."""

    registry = load_object(
        source_root
        / "calibration"
        / "governance"
        / "generation-revocations.json",
        label="generation revocation registry",
    )
    _exact_keys(registry, _REGISTRY_FIELDS, "revocation registry")
    version = registry["registry_version"]
    if type(version) is not int or version != 1:
        raise RevocationContractError(
            "revocation registry.registry_version must be integer 1"
        )
    values = registry["records"]
    if not isinstance(values, list) or not values:
        raise RevocationContractError(
            "revocation registry.records must be a non-empty array"
        )

    records: dict[str, RevocationRecord] = {}
    for index, value in enumerate(values):
        label = f"revocation registry.records[{index}]"
        payload = _mapping(value, label)
        _exact_keys(payload, _RECORD_FIELDS, label)
        if payload["record_type"] != "calibration_generation_revocation":
            raise RevocationContractError(
                f"{label}.record_type is unsupported"
            )
        status = payload["status"]
        if status not in {"revoked", "stale"}:
            raise RevocationContractError(
                f"{label}.status must be revoked or stale"
            )
        issuer_identity = _string(
            payload["issuer_identity"],
            f"{label}.issuer_identity",
        )
        evidence_commit = _string(
            payload["evidence_commit"],
            f"{label}.evidence_commit",
        )
        if _COMMIT_PATTERN.fullmatch(evidence_commit) is None:
            raise RevocationContractError(
                f"{label}.evidence_commit must be a full lowercase commit"
            )
        revoked = _generation(
            payload["revoked_generation"],
            f"{label}.revoked_generation",
        )
        replacement = _generation(
            payload["replacement_generation"],
            f"{label}.replacement_generation",
        )
        if revoked == replacement:
            raise RevocationContractError(
                f"{label} replacement must differ from revoked generation"
            )
        if revoked in records:
            raise RevocationContractError(
                f"duplicate revoked generation: {revoked}"
            )
        records[revoked] = RevocationRecord(
            revoked_generation=revoked,
            replacement_generation=replacement,
            status=status,
            reason_codes=_reason_codes(
                payload["reason_codes"],
                f"{label}.reason_codes",
            ),
            evidence_commit=evidence_commit,
            issuer_identity=issuer_identity,
            record_type="calibration_generation_revocation",
            record_digest=digest_value(dict(payload)),
        )
    return records


def verify_registry_evidence(
    source_root: Path,
    *,
    repo_root: Path,
    implementation_commit: str,
) -> tuple[str, ...]:
    """Verify every parsed registry evidence commit against one implementation."""

    records = load_revocations(source_root)
    return tuple(
        verify_evidence_commit(
            repo_root,
            record.evidence_commit,
            implementation_commit,
        )
        for record in records.values()
    )


def require_generation_active(
    generation: str,
    *,
    purpose: str,
    source_root: Path,
) -> None:
    record = load_revocations(source_root).get(generation)
    if record is not None:
        raise GenerationRevoked(generation, purpose, record)


def project_revocation_authority(
    source_root: Path,
    *,
    active_generation: str,
) -> dict[str, object]:
    """Project the complete tracked registry into Formal Authority."""

    active = _generation(active_generation, "active_generation")
    records = load_revocations(source_root)
    if active in records:
        raise GenerationRevoked(
            active,
            "formal-authority-projection",
            records[active],
        )
    registry = load_object(
        source_root
        / "calibration"
        / "governance"
        / "generation-revocations.json",
        label="generation revocation registry",
    )
    return {
        "active_generation": active,
        "records": [dict(row) for row in registry["records"]],
        "registry_digest": digest_value(registry),
        "registry_version": registry["registry_version"],
    }


def historical_replay_report(
    report: Mapping[str, object],
) -> dict[str, object]:
    """Build a non-qualifying envelope from a preserved v1 report."""

    if any(not isinstance(key, str) for key in report):
        raise RevocationContractError("historical report keys must be strings")
    measurements: dict[str, object] = {}
    for field in _HISTORICAL_MEASUREMENT_FIELDS:
        if field not in report:
            continue
        value = report[field]
        if field in _HISTORICAL_RATE_FIELDS:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise RevocationContractError(
                    f"historical measurement {field} must be a finite rate"
                )
        elif type(value) is not int or value < 0:
            raise RevocationContractError(
                f"historical measurement {field} must be a non-negative integer"
            )
        measurements[field] = value
    return {
        "schema_version": 1,
        "artifact_type": "revoked_generation_historical_replay",
        "revoked_generation": "ghb-calibration-v1",
        "generation_status": "revoked",
        "attestation_allowed": False,
        "phase1b_readiness": "blocked",
        "m0_independent_established": False,
        "audit_scope": (
            "revoked-generation historical execution evidence only; "
            "not an attestation or qualification"
        ),
        "historical_measurements": measurements,
    }
