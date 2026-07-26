"""Sealed calibration generations and strict I2 review bindings."""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from shared.canonical import (
    CanonicalContractError,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)


_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_GENERATION_PATTERN = re.compile(r"^ghb-calibration-v[1-9][0-9]*$")
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_AUTHORITY_NAME_PATTERN = re.compile(
    r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*_digest$"
)
_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
_TASK_PATTERN = re.compile(r"^K-[OC][0-9]{2}$")
_TIMESTAMP_PATTERN = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
)
_REVIEW_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)
_I2_REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "suite_manifest_digest",
        "reviewed_authority_head_sha",
        "reviewed_authority_tree_digest",
        "record_commit_sha",
        *_REVIEW_AUTHORITY_FIELDS,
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


class FormalGenerationError(ValueError):
    """A formal generation operation is unsafe or would reuse state."""


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST_PATTERN.fullmatch(value) is None:
        raise FormalGenerationError(f"{label} must be a sha256 digest")
    return value


def _require_generation(value: object) -> str:
    if (
        not isinstance(value, str)
        or _GENERATION_PATTERN.fullmatch(value) is None
    ):
        raise FormalGenerationError(
            "generation must be a calibration generation identifier"
        )
    return value


def _require_identifier(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or value in {".", ".."}
        or _IDENTIFIER_PATTERN.fullmatch(value) is None
    ):
        raise FormalGenerationError(f"{label} must be a safe identifier")
    return value


@dataclass(frozen=True)
class SuiteManifest:
    generation: str
    authority_tree_digest: str
    authority_digests: Mapping[str, str]
    runtime_closure_digest: str
    schema_family_digest: str

    def __post_init__(self) -> None:
        _require_generation(self.generation)
        if not isinstance(self.authority_digests, Mapping):
            raise FormalGenerationError("authority_digests must be an object")
        normalized: dict[str, str] = {}
        for name, value in self.authority_digests.items():
            if (
                not isinstance(name, str)
                or _AUTHORITY_NAME_PATTERN.fullmatch(name) is None
            ):
                raise FormalGenerationError(
                    "authority digest names must be normalized *_digest fields"
                )
            normalized[name] = _require_digest(
                value,
                f"authority_digests.{name}",
            )
        if not normalized:
            raise FormalGenerationError("authority_digests cannot be empty")
        normalized = dict(sorted(normalized.items()))
        expected_tree_digest = digest_value(normalized)
        declared_tree_digest = _require_digest(
            self.authority_tree_digest,
            "authority_tree_digest",
        )
        if declared_tree_digest != expected_tree_digest:
            raise FormalGenerationError("authority_tree_digest mismatch")
        _require_digest(
            self.runtime_closure_digest,
            "runtime_closure_digest",
        )
        _require_digest(
            self.schema_family_digest,
            "schema_family_digest",
        )
        object.__setattr__(
            self,
            "authority_digests",
            MappingProxyType(normalized),
        )

    def to_json(self) -> dict[str, object]:
        return {
            "generation": self.generation,
            "authority_tree_digest": self.authority_tree_digest,
            "authority_digests": dict(self.authority_digests),
            "runtime_closure_digest": self.runtime_closure_digest,
            "schema_family_digest": self.schema_family_digest,
        }

    @property
    def digest(self) -> str:
        return digest_value(self.to_json())


@dataclass(frozen=True)
class I2ReviewValidation:
    valid: bool
    reason_codes: tuple[str, ...]


def build_suite_manifest(
    generation: str,
    authority_files: Mapping[str, Path],
    runtime_closure_digest: str,
    schema_family_digest: str,
) -> SuiteManifest:
    """Hash frozen Authority files without binding their host root paths."""

    _require_generation(generation)
    if not isinstance(authority_files, Mapping) or not authority_files:
        raise FormalGenerationError("authority_files must be a non-empty mapping")
    authority_digests: dict[str, str] = {}
    for name, path in authority_files.items():
        if (
            not isinstance(name, str)
            or _AUTHORITY_NAME_PATTERN.fullmatch(name) is None
        ):
            raise FormalGenerationError(
                "authority file names must be normalized *_digest fields"
            )
        if not isinstance(path, Path):
            raise FormalGenerationError(
                f"authority_files.{name} must be a Path"
            )
        try:
            authority_digests[name] = digest_file(path)
        except CanonicalContractError as error:
            raise FormalGenerationError(
                f"authority file is unavailable or unsafe: {name}"
            ) from error
    authority_digests = dict(sorted(authority_digests.items()))
    return SuiteManifest(
        generation=generation,
        authority_tree_digest=digest_value(authority_digests),
        authority_digests=authority_digests,
        runtime_closure_digest=runtime_closure_digest,
        schema_family_digest=schema_family_digest,
    )


def _directory(path: Path, label: str) -> None:
    try:
        metadata = path.lstat()
    except OSError as error:
        raise FormalGenerationError(f"{label} is unavailable: {path}") from error
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
        raise FormalGenerationError(f"{label} is not a safe directory: {path}")


def _prepare_formal_root(formal_root: Path) -> None:
    try:
        formal_root.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        _directory(formal_root, "formal root")
    except OSError as error:
        raise FormalGenerationError(
            f"cannot create formal root: {formal_root}"
        ) from error


def seal_generation(
    formal_root: Path,
    manifest: SuiteManifest,
) -> Path:
    """Create a generation exactly once; interrupted roots stay poisoned."""

    if not isinstance(formal_root, Path):
        raise FormalGenerationError("formal_root must be a Path")
    if not isinstance(manifest, SuiteManifest):
        raise FormalGenerationError("manifest must be a SuiteManifest")
    _prepare_formal_root(formal_root)
    generation_root = formal_root / manifest.generation
    try:
        os.mkdir(generation_root, 0o700)
    except OSError as error:
        raise FormalGenerationError(
            f"generation root already exists or is unavailable: {generation_root}"
        ) from error

    try:
        write_once_json(
            generation_root / "suite-manifest.json",
            manifest.to_json(),
        )
        os.mkdir(generation_root / "runs", 0o700)
    except (CanonicalContractError, OSError) as error:
        raise FormalGenerationError(
            f"generation sealing failed and cannot be resumed: {generation_root}"
        ) from error
    return generation_root


def _validate_sealed_generation(
    formal_root: Path,
    generation: str,
    manifest: SuiteManifest,
) -> Path:
    _directory(formal_root, "formal root")
    generation_root = formal_root / generation
    _directory(generation_root, "generation root")
    try:
        entries = {entry.name for entry in generation_root.iterdir()}
    except OSError as error:
        raise FormalGenerationError(
            f"cannot inspect generation root: {generation_root}"
        ) from error
    if entries != {"suite-manifest.json", "runs"}:
        raise FormalGenerationError(
            "generation root is partial or contains non-formal state"
        )
    runs_root = generation_root / "runs"
    _directory(runs_root, "runs root")
    manifest_path = generation_root / "suite-manifest.json"
    try:
        stored = load_object(
            manifest_path,
            label="sealed suite manifest",
        )
        stored_digest = digest_file(manifest_path)
    except CanonicalContractError as error:
        raise FormalGenerationError("sealed suite manifest is invalid") from error
    if stored != manifest.to_json() or stored_digest != manifest.digest:
        raise FormalGenerationError("sealed suite manifest drift")
    return runs_root


def create_formal_run(
    formal_root: Path,
    generation: str,
    run_id: str,
    manifest: SuiteManifest,
) -> Path:
    """Create a fresh run root; any prior directory permanently blocks reuse."""

    selected_generation = _require_generation(generation)
    selected_run = _require_identifier(run_id, "run_id")
    if not isinstance(manifest, SuiteManifest):
        raise FormalGenerationError("manifest must be a SuiteManifest")
    if selected_generation != manifest.generation:
        raise FormalGenerationError("run generation does not match manifest")
    runs_root = _validate_sealed_generation(
        formal_root,
        selected_generation,
        manifest,
    )
    run_root = runs_root / selected_run
    try:
        os.mkdir(run_root, 0o700)
    except OSError as error:
        raise FormalGenerationError(
            f"run root already exists or is unavailable: {run_root}"
        ) from error
    try:
        write_once_json(
            run_root / "suite-manifest.json",
            manifest.to_json(),
        )
    except CanonicalContractError as error:
        raise FormalGenerationError(
            f"run creation failed and cannot be resumed: {run_root}"
        ) from error
    return run_root


def _normalized_strings(
    value: object,
    *,
    allow_empty: bool,
) -> tuple[str, ...] | None:
    if not isinstance(value, list) or (not allow_empty and not value):
        return None
    if any(
        not isinstance(item, str)
        or not item
        or item.strip() != item
        for item in value
    ):
        return None
    if len(set(value)) != len(value):
        return None
    return tuple(value)


def validate_i2_review_record(
    record: Mapping[str, object],
    frozen_authority: SuiteManifest,
) -> I2ReviewValidation:
    """Validate an exact I2 record against one frozen Authority tree."""

    reasons: list[str] = []
    if not isinstance(record, Mapping):
        return I2ReviewValidation(False, ("record_not_object",))
    if any(not isinstance(key, str) for key in record):
        return I2ReviewValidation(False, ("record_key_not_string",))
    if not isinstance(frozen_authority, SuiteManifest):
        raise FormalGenerationError(
            "frozen_authority must be a SuiteManifest"
        )

    missing = sorted(_I2_REVIEW_FIELDS - set(record))
    unknown = sorted(set(record) - _I2_REVIEW_FIELDS)
    reasons.extend(f"missing_field:{field}" for field in missing)
    reasons.extend(f"unknown_field:{field}" for field in unknown)

    def present(field: str) -> bool:
        return field in record

    if present("record_type") and record["record_type"] != "calibration_i2_review":
        reasons.append("unsupported_record_type")
    if (
        present("suite_generation")
        and record["suite_generation"] != frozen_authority.generation
    ):
        reasons.append("suite_generation_mismatch")
    if (
        present("suite_manifest_digest")
        and record["suite_manifest_digest"] != frozen_authority.digest
    ):
        reasons.append("suite_manifest_digest_mismatch")
    if (
        present("reviewed_authority_tree_digest")
        and record["reviewed_authority_tree_digest"]
        != frozen_authority.authority_tree_digest
    ):
        reasons.append("authority_tree_digest_mismatch")

    for field in _REVIEW_AUTHORITY_FIELDS:
        if not present(field):
            continue
        expected = frozen_authority.authority_digests.get(field)
        if expected is None:
            reasons.append(f"current_authority_missing:{field}")
        elif record[field] != expected:
            reasons.append(f"authority_digest_mismatch:{field}")

    for field in (
        "suite_manifest_digest",
        "reviewed_authority_tree_digest",
        *_REVIEW_AUTHORITY_FIELDS,
        "record_digest",
    ):
        if present(field) and (
            not isinstance(record[field], str)
            or _DIGEST_PATTERN.fullmatch(record[field]) is None
        ):
            reasons.append(f"invalid_digest:{field}")

    for field in ("reviewed_authority_head_sha", "record_commit_sha"):
        if present(field) and (
            not isinstance(record[field], str)
            or _COMMIT_PATTERN.fullmatch(record[field]) is None
        ):
            reasons.append(f"invalid_commit:{field}")

    for field in ("reviewer_identity", "review_method"):
        if present(field) and (
            not isinstance(record[field], str)
            or not record[field]
            or record[field].strip() != record[field]
        ):
            reasons.append(f"invalid_string:{field}")

    covered = (
        _normalized_strings(record["covered_task_ids"], allow_empty=False)
        if present("covered_task_ids")
        else None
    )
    if present("covered_task_ids") and (
        covered is None
        or any(_TASK_PATTERN.fullmatch(item) is None for item in covered)
    ):
        reasons.append("invalid_covered_task_ids")

    verdict = record.get("verdict")
    if present("verdict") and verdict not in {"pass", "fail", "inconclusive"}:
        reasons.append("invalid_verdict")
    findings = (
        _normalized_strings(record["unresolved_findings"], allow_empty=True)
        if present("unresolved_findings")
        else None
    )
    if present("unresolved_findings") and findings is None:
        reasons.append("invalid_unresolved_findings")
    if verdict == "pass" and findings:
        reasons.append("pass_with_unresolved_findings")

    if present("reviewed_at") and (
        not isinstance(record["reviewed_at"], str)
        or _TIMESTAMP_PATTERN.fullmatch(record["reviewed_at"]) is None
    ):
        reasons.append("invalid_reviewed_at")
    if present("signature_mode") and record["signature_mode"] != "local-unsigned":
        reasons.append("invalid_signature_mode")

    if present("record_digest"):
        body = {
            key: value
            for key, value in record.items()
            if key != "record_digest"
        }
        try:
            rebuilt_digest = digest_value(body)
        except CanonicalContractError:
            reasons.append("record_not_canonical_json")
        else:
            if record["record_digest"] != rebuilt_digest:
                reasons.append("record_digest_mismatch")

    unique_reasons = tuple(dict.fromkeys(reasons))
    return I2ReviewValidation(not unique_reasons, unique_reasons)
