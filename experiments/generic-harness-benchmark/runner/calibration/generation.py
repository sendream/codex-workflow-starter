"""Frozen Suite Manifest and post-Suite I2 review bindings."""

from __future__ import annotations

import re
import stat
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from shared.canonical import (
    CanonicalContractError,
    digest_file_with_identity,
    digest_value,
)

from .generation_execution_profile_v2 import (
    G9 as _PROFILE_G9,
    G10 as _PROFILE_G10,
    generation_execution_profile_value,
    parse_generation_execution_profile,
)


_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_GENERATION_PATTERN = re.compile(
    r"^ghb-calibration-v[1-9][0-9]*(?:-g[1-9][0-9]*)?$"
)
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
_REVIEWED_HANDOFF_FIELDS = (
    "reviewed_source_bundle_digest",
    "reviewed_generation_index_digest",
    "reviewed_verified_closure_digest",
    "reviewed_pre_i2_result_digest",
    "reviewed_phase1a_report_digest",
    "reviewed_evidence_manifest_digest",
    "reviewed_handoff_manifest_digest",
    "reviewed_handoff_archive_digest",
)
_FORMAL_V2_AUTHORITY_FIELDS = frozenset(
    {
        *_REVIEW_AUTHORITY_FIELDS,
        "instrument_policy_digest",
        "predicate_registry_digest",
        "trial_crosswalk_digest",
        "generation_revocation_registry_digest",
    }
)
_FORMAL_AUTHORITY_PROFILES = MappingProxyType(
    {
        "ghb-calibration-v2": _FORMAL_V2_AUTHORITY_FIELDS,
        "ghb-calibration-v2-g2": _FORMAL_V2_AUTHORITY_FIELDS,
        "ghb-calibration-v2-g3": _FORMAL_V2_AUTHORITY_FIELDS,
        "ghb-calibration-v2-g8": _FORMAL_V2_AUTHORITY_FIELDS,
        "ghb-calibration-v2-g9": _FORMAL_V2_AUTHORITY_FIELDS,
        "ghb-calibration-v2-g10": _FORMAL_V2_AUTHORITY_FIELDS,
    }
)

SUITE_MANIFEST_FIELDS = frozenset(
    {
        "manifest_version",
        "generation",
        "authority_tree_digest",
        "authority_digests",
        "runtime_closure_digest",
        "runtime_bundle_binding_digest",
        "runtime_bundle_manifest_digest",
        "runtime_bundle_inventory_digest",
        "schema_family_digest",
        "benchmark_base_commit",
        "benchmark_head_commit",
        "generated_at",
        "generator_identity",
        "bwrap_path",
        "bwrap_version",
        "bwrap_digest",
        "python_executable_path",
        "python_executable_digest",
        "formal_namespace_limits",
    }
)
FORMAL_NAMESPACE_LIMIT_FIELDS = frozenset(
    {
        "max_root_entries",
        "max_total_bytes",
        "max_single_artifact_bytes",
    }
)
I2_REVIEW_RECORD_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "suite_manifest_digest",
        "base_sha",
        "head_sha",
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
G10_I2_REVIEW_RECORD_FIELDS = frozenset(
    {
        *I2_REVIEW_RECORD_FIELDS,
        *_REVIEWED_HANDOFF_FIELDS,
    }
)

_MAX_ROOT_ENTRIES = 1024
_MAX_TOTAL_BYTES = 268435456
_MAX_SINGLE_ARTIFACT_BYTES = 4194304
_PROFILE_GENERATION_BY_MANIFEST_GENERATION = MappingProxyType(
    {
        "ghb-calibration-v2": _PROFILE_G9,
        "ghb-calibration-v2-g2": _PROFILE_G9,
        "ghb-calibration-v2-g3": _PROFILE_G9,
        "ghb-calibration-v2-g8": _PROFILE_G9,
        "ghb-calibration-v2-g9": _PROFILE_G9,
        "ghb-calibration-v2-g10": _PROFILE_G10,
    }
)


class FormalGenerationError(ValueError):
    """A formal generation contract is invalid or cannot be published safely."""

    def __init__(self, message: str, *, code: str = "formal_generation_error"):
        super().__init__(message)
        self.code = code


def _require_exact_keys(
    value: Mapping[object, object],
    expected: frozenset[str],
    label: str,
) -> None:
    supplied = set(value)
    if any(not isinstance(key, str) for key in supplied):
        raise FormalGenerationError(f"{label} keys must be strings")
    missing = sorted(expected - supplied)
    unknown = sorted(supplied - expected)
    if missing or unknown:
        details: list[str] = []
        if missing:
            details.append("missing=" + ",".join(missing))
        if unknown:
            details.append("unknown=" + ",".join(unknown))
        raise FormalGenerationError(
            f"{label} must have exact keys: " + "; ".join(details)
        )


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


@lru_cache(maxsize=6)
def _formal_limits_for_generation(generation: str) -> Mapping[str, int]:
    try:
        profile_generation = _PROFILE_GENERATION_BY_MANIFEST_GENERATION[
            generation
        ]
    except KeyError as exc:
        raise FormalGenerationError(
            f"no generation execution profile is registered for {generation}"
        ) from exc
    profile = parse_generation_execution_profile(
        generation_execution_profile_value(profile_generation),
        expected_generation=profile_generation,
    )
    return MappingProxyType(profile.formal_namespace_limits.to_json())


def _require_commit(value: object, label: str) -> str:
    if not isinstance(value, str) or _COMMIT_PATTERN.fullmatch(value) is None:
        raise FormalGenerationError(f"{label} must be 40 lowercase hex")
    return value


def _require_timestamp(value: object, label: str) -> str:
    if not isinstance(value, str) or _TIMESTAMP_PATTERN.fullmatch(value) is None:
        raise FormalGenerationError(f"{label} must use the UTC seconds contract")
    return value


def _require_nonempty_string(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value.strip() != value
    ):
        raise FormalGenerationError(f"{label} must be a normalized string")
    return value


def _require_absolute_path(value: object, label: str) -> str:
    selected = _require_nonempty_string(value, label)
    if "\x00" in selected or not Path(selected).is_absolute():
        raise FormalGenerationError(f"{label} must be an absolute path")
    return selected


def _require_authority_roles(
    generation: str,
    authority: Mapping[object, object],
    *,
    label: str,
) -> None:
    try:
        expected = _FORMAL_AUTHORITY_PROFILES[generation]
    except KeyError as error:
        raise FormalGenerationError(
            f"no formal Authority profile is registered for {generation}"
        ) from error
    supplied = set(authority)
    if any(not isinstance(name, str) for name in supplied):
        raise FormalGenerationError(f"{label} role names must be strings")
    missing = sorted(expected - supplied)
    unknown = sorted(supplied - expected)
    if missing or unknown:
        details: list[str] = []
        if missing:
            details.append("missing=" + ",".join(missing))
        if unknown:
            details.append("unknown=" + ",".join(unknown))
        raise FormalGenerationError(
            f"{label} must match the registered Authority roles: "
            + "; ".join(details)
        )


@dataclass(frozen=True)
class FormalNamespaceLimits:
    max_root_entries: int = _MAX_ROOT_ENTRIES
    max_total_bytes: int = _MAX_TOTAL_BYTES
    max_single_artifact_bytes: int = _MAX_SINGLE_ARTIFACT_BYTES

    def __post_init__(self) -> None:
        actual = (
            self.max_root_entries,
            self.max_total_bytes,
            self.max_single_artifact_bytes,
        )
        allowed = (
            (
                _MAX_ROOT_ENTRIES,
                _MAX_TOTAL_BYTES,
                _MAX_SINGLE_ARTIFACT_BYTES,
            ),
            (1536, 536870912, 4194304),
        )
        if any(type(item) is not int for item in actual) or actual not in allowed:
            raise FormalGenerationError(
                "formal_namespace_limits must equal a frozen profile"
            )

    @classmethod
    def from_json(
        cls,
        value: Mapping[str, object],
        *,
        expected_generation: str = _PROFILE_G9,
    ) -> FormalNamespaceLimits:
        if not isinstance(value, Mapping):
            raise FormalGenerationError(
                "formal_namespace_limits must be an object"
            )
        _require_exact_keys(
            value,
            FORMAL_NAMESPACE_LIMIT_FIELDS,
            "formal_namespace_limits",
        )
        result = cls(
            max_root_entries=value["max_root_entries"],  # type: ignore[arg-type]
            max_total_bytes=value["max_total_bytes"],  # type: ignore[arg-type]
            max_single_artifact_bytes=value[  # type: ignore[arg-type]
                "max_single_artifact_bytes"
            ],
        )
        if result.to_json() != _formal_limits_for_generation(
            expected_generation
        ):
            raise FormalGenerationError(
                "formal_namespace_limits do not match the generation profile"
            )
        return result

    @classmethod
    def for_generation(cls, generation: str) -> FormalNamespaceLimits:
        return cls.from_json(
            _formal_limits_for_generation(generation),
            expected_generation=generation,
        )

    def to_json(self) -> dict[str, int]:
        return {
            "max_root_entries": self.max_root_entries,
            "max_total_bytes": self.max_total_bytes,
            "max_single_artifact_bytes": self.max_single_artifact_bytes,
        }


@dataclass(frozen=True)
class SuiteManifest:
    manifest_version: int
    generation: str
    authority_tree_digest: str
    authority_digests: Mapping[str, str]
    runtime_closure_digest: str
    runtime_bundle_binding_digest: str
    runtime_bundle_manifest_digest: str
    runtime_bundle_inventory_digest: str
    schema_family_digest: str
    benchmark_base_commit: str
    benchmark_head_commit: str
    generated_at: str
    generator_identity: str
    bwrap_path: str
    bwrap_version: str
    bwrap_digest: str
    python_executable_path: str
    python_executable_digest: str
    formal_namespace_limits: FormalNamespaceLimits

    def __post_init__(self) -> None:
        if type(self.manifest_version) is not int or self.manifest_version != 2:
            raise FormalGenerationError("manifest_version must be exactly 2")
        selected_generation = _require_generation(self.generation)
        if not isinstance(self.authority_digests, Mapping):
            raise FormalGenerationError("authority_digests must be an object")
        _require_authority_roles(
            selected_generation,
            self.authority_digests,
            label="authority_digests",
        )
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
            self.runtime_bundle_binding_digest,
            "runtime_bundle_binding_digest",
        )
        _require_digest(
            self.runtime_bundle_manifest_digest,
            "runtime_bundle_manifest_digest",
        )
        _require_digest(
            self.runtime_bundle_inventory_digest,
            "runtime_bundle_inventory_digest",
        )
        _require_digest(
            self.schema_family_digest,
            "schema_family_digest",
        )
        _require_commit(self.benchmark_base_commit, "benchmark_base_commit")
        _require_commit(self.benchmark_head_commit, "benchmark_head_commit")
        _require_timestamp(self.generated_at, "generated_at")
        _require_nonempty_string(self.generator_identity, "generator_identity")
        _require_absolute_path(self.bwrap_path, "bwrap_path")
        _require_nonempty_string(self.bwrap_version, "bwrap_version")
        _require_digest(self.bwrap_digest, "bwrap_digest")
        _require_absolute_path(
            self.python_executable_path,
            "python_executable_path",
        )
        _require_digest(
            self.python_executable_digest,
            "python_executable_digest",
        )
        if not isinstance(self.formal_namespace_limits, FormalNamespaceLimits):
            raise FormalGenerationError(
                "formal_namespace_limits must be FormalNamespaceLimits"
            )
        if self.formal_namespace_limits.to_json() != _formal_limits_for_generation(
            selected_generation
        ):
            raise FormalGenerationError(
                "formal_namespace_limits do not match the generation profile"
            )
        object.__setattr__(
            self,
            "authority_digests",
            MappingProxyType(normalized),
        )

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> SuiteManifest:
        if not isinstance(value, Mapping):
            raise FormalGenerationError("Suite Manifest must be an object")
        _require_exact_keys(value, SUITE_MANIFEST_FIELDS, "Suite Manifest")
        generation = _require_generation(value["generation"])
        limits = FormalNamespaceLimits.from_json(
            value["formal_namespace_limits"],  # type: ignore[arg-type]
            expected_generation=generation,
        )
        return cls(
            manifest_version=value["manifest_version"],  # type: ignore[arg-type]
            generation=generation,
            authority_tree_digest=value["authority_tree_digest"],  # type: ignore[arg-type]
            authority_digests=value["authority_digests"],  # type: ignore[arg-type]
            runtime_closure_digest=value["runtime_closure_digest"],  # type: ignore[arg-type]
            runtime_bundle_binding_digest=value[  # type: ignore[arg-type]
                "runtime_bundle_binding_digest"
            ],
            runtime_bundle_manifest_digest=value[  # type: ignore[arg-type]
                "runtime_bundle_manifest_digest"
            ],
            runtime_bundle_inventory_digest=value[  # type: ignore[arg-type]
                "runtime_bundle_inventory_digest"
            ],
            schema_family_digest=value["schema_family_digest"],  # type: ignore[arg-type]
            benchmark_base_commit=value["benchmark_base_commit"],  # type: ignore[arg-type]
            benchmark_head_commit=value["benchmark_head_commit"],  # type: ignore[arg-type]
            generated_at=value["generated_at"],  # type: ignore[arg-type]
            generator_identity=value["generator_identity"],  # type: ignore[arg-type]
            bwrap_path=value["bwrap_path"],  # type: ignore[arg-type]
            bwrap_version=value["bwrap_version"],  # type: ignore[arg-type]
            bwrap_digest=value["bwrap_digest"],  # type: ignore[arg-type]
            python_executable_path=value["python_executable_path"],  # type: ignore[arg-type]
            python_executable_digest=value["python_executable_digest"],  # type: ignore[arg-type]
            formal_namespace_limits=limits,
        )

    def to_json(self) -> dict[str, object]:
        return {
            "manifest_version": self.manifest_version,
            "generation": self.generation,
            "authority_tree_digest": self.authority_tree_digest,
            "authority_digests": dict(self.authority_digests),
            "runtime_closure_digest": self.runtime_closure_digest,
            "runtime_bundle_binding_digest": (
                self.runtime_bundle_binding_digest
            ),
            "runtime_bundle_manifest_digest": (
                self.runtime_bundle_manifest_digest
            ),
            "runtime_bundle_inventory_digest": (
                self.runtime_bundle_inventory_digest
            ),
            "schema_family_digest": self.schema_family_digest,
            "benchmark_base_commit": self.benchmark_base_commit,
            "benchmark_head_commit": self.benchmark_head_commit,
            "generated_at": self.generated_at,
            "generator_identity": self.generator_identity,
            "bwrap_path": self.bwrap_path,
            "bwrap_version": self.bwrap_version,
            "bwrap_digest": self.bwrap_digest,
            "python_executable_path": self.python_executable_path,
            "python_executable_digest": self.python_executable_digest,
            "formal_namespace_limits": self.formal_namespace_limits.to_json(),
        }

    @property
    def digest(self) -> str:
        return digest_value(self.to_json())


@dataclass(frozen=True)
class I2ReviewValidation:
    valid: bool
    status: str
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class ReviewBindingResult:
    valid: bool
    reason_codes: tuple[str, ...]


def build_suite_manifest(
    generation: str,
    authority_files: Mapping[str, Path],
    runtime_closure_digest: str,
    runtime_bundle_binding_digest: str,
    runtime_bundle_manifest_digest: str,
    runtime_bundle_inventory_digest: str,
    schema_family_digest: str,
    benchmark_base_commit: str,
    benchmark_head_commit: str,
    generated_at: str,
    generator_identity: str,
    bwrap_path: str,
    bwrap_version: str,
    bwrap_digest: str,
    python_executable_path: str,
    python_executable_digest: str,
) -> SuiteManifest:
    """Hash frozen Authority files without binding their Host root paths."""

    selected_generation = _require_generation(generation)
    if not isinstance(authority_files, Mapping) or not authority_files:
        raise FormalGenerationError("authority_files must be a non-empty mapping")
    _require_authority_roles(
        selected_generation,
        authority_files,
        label="authority_files",
    )
    authority_digests: dict[str, str] = {}
    identities: dict[tuple[int, int], str] = {}
    bindings: dict[str, tuple[Path, tuple[int, int]]] = {}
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
            file_digest = digest_file_with_identity(path)
        except CanonicalContractError as error:
            raise FormalGenerationError(
                f"authority file is unavailable or unsafe: {name}"
            ) from error
        identity = file_digest.identity
        prior_role = identities.get(identity)
        if prior_role is not None:
            raise FormalGenerationError(
                "one Authority file cannot fill multiple roles: "
                f"{prior_role},{name}"
            )
        identities[identity] = name
        bindings[name] = (path, identity)
        authority_digests[name] = file_digest.digest

    for name, (path, identity) in bindings.items():
        try:
            metadata = path.lstat()
        except OSError as error:
            raise FormalGenerationError(
                f"authority file binding changed after hashing: {name}"
            ) from error
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or (metadata.st_dev, metadata.st_ino) != identity
        ):
            raise FormalGenerationError(
                f"authority file binding changed after hashing: {name}"
            )
    normalized_digests = dict(sorted(authority_digests.items()))
    return SuiteManifest(
        manifest_version=2,
        generation=selected_generation,
        authority_tree_digest=digest_value(normalized_digests),
        authority_digests=normalized_digests,
        runtime_closure_digest=runtime_closure_digest,
        runtime_bundle_binding_digest=runtime_bundle_binding_digest,
        runtime_bundle_manifest_digest=runtime_bundle_manifest_digest,
        runtime_bundle_inventory_digest=runtime_bundle_inventory_digest,
        schema_family_digest=schema_family_digest,
        benchmark_base_commit=benchmark_base_commit,
        benchmark_head_commit=benchmark_head_commit,
        generated_at=generated_at,
        generator_identity=generator_identity,
        bwrap_path=bwrap_path,
        bwrap_version=bwrap_version,
        bwrap_digest=bwrap_digest,
        python_executable_path=python_executable_path,
        python_executable_digest=python_executable_digest,
        formal_namespace_limits=FormalNamespaceLimits.for_generation(
            selected_generation
        ),
    )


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


def validate_global_m0_review_binding(
    record: Mapping[str, object],
    handoff: object,
) -> ReviewBindingResult:
    """Bind g10 review fields to one live, exact Stage C archive."""

    from .stage_c_handoff_v2 import _held_handoff_status

    handoff_status = _held_handoff_status(handoff)
    if handoff_status is not None:
        return ReviewBindingResult(False, (handoff_status,))
    if not isinstance(record, Mapping):
        return ReviewBindingResult(False, ("record_not_object",))
    if any(not isinstance(key, str) for key in record):
        return ReviewBindingResult(False, ("record_key_not_string",))
    reasons: list[str] = []
    supplied = set(record)
    for field in sorted(G10_I2_REVIEW_RECORD_FIELDS - supplied):
        reasons.append(f"missing_field:{field}")
    for field in sorted(supplied - G10_I2_REVIEW_RECORD_FIELDS):
        reasons.append(f"unknown_field:{field}")
    for field in _REVIEWED_HANDOFF_FIELDS:
        if field not in record:
            continue
        selected = record[field]
        if not isinstance(selected, str) or _DIGEST_PATTERN.fullmatch(
            selected
        ) is None:
            reasons.append(f"invalid_digest:{field}")
            continue
        if selected != handoff.review_digests[field]:  # type: ignore[union-attr]
            reasons.append(f"{field}_mismatch")
    if "record_digest" in record:
        selected_digest = record["record_digest"]
        if (
            not isinstance(selected_digest, str)
            or _DIGEST_PATTERN.fullmatch(selected_digest) is None
        ):
            reasons.append("invalid_digest:record_digest")
        body = {
            key: value
            for key, value in record.items()
            if key != "record_digest"
        }
        try:
            expected_digest = digest_value(body)
        except CanonicalContractError:
            reasons.append("record_not_canonical_json")
        else:
            if selected_digest != expected_digest:
                reasons.append("record_digest_mismatch")
    unique = tuple(dict.fromkeys(reasons))
    return ReviewBindingResult(not unique, unique)


def validate_i2_review_record(
    record: Mapping[str, object],
    manifest: SuiteManifest,
    *,
    handoff: object | None = None,
) -> I2ReviewValidation:
    """Validate post-Suite I2 evidence without changing the frozen Suite."""

    if not isinstance(manifest, SuiteManifest):
        raise FormalGenerationError("manifest must be a SuiteManifest")
    if record is None:
        return I2ReviewValidation(False, "pending", ("record_missing",))
    if not isinstance(record, Mapping):
        return I2ReviewValidation(
            False,
            "inconclusive",
            ("record_not_object",),
        )
    if any(not isinstance(key, str) for key in record):
        return I2ReviewValidation(
            False,
            "inconclusive",
            ("record_key_not_string",),
        )

    reasons: list[str] = []
    expected_fields = (
        G10_I2_REVIEW_RECORD_FIELDS
        if manifest.generation == _PROFILE_G10
        else I2_REVIEW_RECORD_FIELDS
    )
    missing = sorted(expected_fields - set(record))
    unknown = sorted(set(record) - expected_fields)
    reasons.extend(f"missing_field:{field}" for field in missing)
    reasons.extend(f"unknown_field:{field}" for field in unknown)

    def present(field: str) -> bool:
        return field in record

    if present("record_type") and record["record_type"] != "calibration_i2_review":
        reasons.append("unsupported_record_type")
    if (
        present("suite_generation")
        and record["suite_generation"] != manifest.generation
    ):
        reasons.append("suite_generation_mismatch")
    if (
        present("suite_manifest_digest")
        and record["suite_manifest_digest"] != manifest.digest
    ):
        reasons.append("suite_manifest_digest_mismatch")
    if present("base_sha") and record["base_sha"] != manifest.benchmark_base_commit:
        reasons.append("base_sha_mismatch")
    if present("head_sha") and record["head_sha"] != manifest.benchmark_head_commit:
        reasons.append("head_sha_mismatch")

    for field in _REVIEW_AUTHORITY_FIELDS:
        if not present(field):
            continue
        expected = manifest.authority_digests.get(field)
        if expected is None:
            reasons.append(f"current_authority_missing:{field}")
        elif record[field] != expected:
            reasons.append(f"authority_digest_mismatch:{field}")

    for field in (
        "suite_manifest_digest",
        *_REVIEW_AUTHORITY_FIELDS,
        *(
            _REVIEWED_HANDOFF_FIELDS
            if manifest.generation == _PROFILE_G10
            else ()
        ),
        "record_digest",
    ):
        if present(field) and (
            not isinstance(record[field], str)
            or _DIGEST_PATTERN.fullmatch(record[field]) is None
        ):
            reasons.append(f"invalid_digest:{field}")

    for field in ("base_sha", "head_sha"):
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

    if manifest.generation == _PROFILE_G10:
        binding = validate_global_m0_review_binding(record, handoff)
        reasons.extend(binding.reason_codes)

    unique_reasons = tuple(dict.fromkeys(reasons))
    valid = not unique_reasons
    status = verdict if valid and isinstance(verdict, str) else "inconclusive"
    return I2ReviewValidation(valid, status, unique_reasons)
