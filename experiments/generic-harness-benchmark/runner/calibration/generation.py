"""Sealed calibration generations and strict I2 review bindings."""

from __future__ import annotations

import ctypes
import os
import re
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from shared.canonical import (
    CanonicalContractError,
    digest_file_with_identity,
    digest_file_at,
    digest_value,
    load_object_at,
    write_once_json_at,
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
_FORMAL_V2_AUTHORITY_FIELDS = frozenset(
    {
        *_REVIEW_AUTHORITY_FIELDS,
        # calibration-contract.yaml has exactly this one Authority role.
        "instrument_policy_digest",
        "predicate_registry_digest",
        "trial_crosswalk_digest",
        "generation_revocation_registry_digest",
    }
)
_FORMAL_AUTHORITY_PROFILES = MappingProxyType(
    {"ghb-calibration-v2": _FORMAL_V2_AUTHORITY_FIELDS}
)
_RENAME_NOREPLACE = 1
_LIBC = ctypes.CDLL(None, use_errno=True)
try:
    _RENAMEAT2 = _LIBC.renameat2
except AttributeError:
    _RENAMEAT2 = None
else:
    _RENAMEAT2.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    _RENAMEAT2.restype = ctypes.c_int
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
class SuiteManifest:
    generation: str
    authority_tree_digest: str
    authority_digests: Mapping[str, str]
    runtime_closure_digest: str
    schema_family_digest: str

    def __post_init__(self) -> None:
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
    authority_digests = dict(sorted(authority_digests.items()))
    return SuiteManifest(
        generation=generation,
        authority_tree_digest=digest_value(authority_digests),
        authority_digests=authority_digests,
        runtime_closure_digest=runtime_closure_digest,
        schema_family_digest=schema_family_digest,
    )


def _directory_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    return flags


def _safe_path_components(path: Path) -> tuple[str, tuple[str, ...]]:
    if path.is_absolute():
        start = path.anchor
        components = path.parts[1:]
    else:
        start = "."
        components = path.parts
    if any(
        not component
        or component in {".", ".."}
        or os.sep in component
        or (os.altsep is not None and os.altsep in component)
        for component in components
    ):
        raise FormalGenerationError(
            "formal_root must contain only safe path components"
        )
    return start, tuple(components)


def _require_directory_metadata(
    metadata: os.stat_result,
    label: str,
) -> None:
    if not stat.S_ISDIR(metadata.st_mode):
        raise FormalGenerationError(f"{label} is not a safe directory")


def _bound_directory_metadata(
    parent_descriptor: int,
    name: str,
    child_descriptor: int,
    label: str,
) -> os.stat_result:
    try:
        opened = os.fstat(child_descriptor)
        bound = os.stat(
            name,
            dir_fd=parent_descriptor,
            follow_symlinks=False,
        )
    except OSError as error:
        raise FormalGenerationError(
            f"{label} is unavailable or unsafe"
        ) from error
    _require_directory_metadata(opened, label)
    _require_directory_metadata(bound, label)
    if (
        bound.st_dev != opened.st_dev
        or bound.st_ino != opened.st_ino
    ):
        raise FormalGenerationError(f"{label} changed while opening")
    return opened


@dataclass(frozen=True)
class _DirectoryBinding:
    parent_descriptor: int
    name: str
    child_descriptor: int
    device: int
    inode: int
    label: str


class _DirectoryChain:
    def __init__(self, start: str) -> None:
        try:
            descriptor = os.open(start, _directory_flags())
        except OSError as error:
            raise FormalGenerationError(
                f"trusted path root is unavailable: {start}"
            ) from error
        try:
            _require_directory_metadata(
                os.fstat(descriptor),
                "trusted path root",
            )
        except Exception:
            os.close(descriptor)
            raise
        self._descriptors = [descriptor]
        self._bindings: list[_DirectoryBinding] = []

    @property
    def descriptor(self) -> int:
        return self._descriptors[-1]

    def open_child(self, name: str, label: str) -> int:
        try:
            descriptor = os.open(
                name,
                _directory_flags(),
                dir_fd=self.descriptor,
            )
        except OSError as error:
            raise FormalGenerationError(
                f"{label} is unavailable or unsafe"
            ) from error
        try:
            return self.adopt_open_child(name, descriptor, label)
        except Exception:
            os.close(descriptor)
            raise

    def adopt_open_child(
        self,
        name: str,
        descriptor: int,
        label: str,
    ) -> int:
        parent_descriptor = self.descriptor
        opened = _bound_directory_metadata(
            parent_descriptor,
            name,
            descriptor,
            label,
        )
        self._descriptors.append(descriptor)
        self._bindings.append(
            _DirectoryBinding(
                parent_descriptor=parent_descriptor,
                name=name,
                child_descriptor=descriptor,
                device=opened.st_dev,
                inode=opened.st_ino,
                label=label,
            )
        )
        return descriptor

    def verify(self) -> None:
        for binding in self._bindings:
            try:
                opened = os.fstat(binding.child_descriptor)
                bound = os.stat(
                    binding.name,
                    dir_fd=binding.parent_descriptor,
                    follow_symlinks=False,
                )
            except OSError as error:
                raise FormalGenerationError(
                    f"{binding.label} binding changed"
                ) from error
            _require_directory_metadata(opened, binding.label)
            _require_directory_metadata(bound, binding.label)
            if (
                opened.st_dev != binding.device
                or opened.st_ino != binding.inode
                or bound.st_dev != binding.device
                or bound.st_ino != binding.inode
            ):
                raise FormalGenerationError(
                    f"{binding.label} binding changed"
                )

    def close(self) -> None:
        while self._descriptors:
            os.close(self._descriptors.pop())

    def __enter__(self) -> _DirectoryChain:
        return self

    def __exit__(
        self,
        exception_type: object,
        exception: object,
        traceback: object,
    ) -> None:
        self.close()


def _open_formal_root(
    formal_root: Path,
    *,
    create: bool,
) -> _DirectoryChain:
    start, components = _safe_path_components(formal_root)
    chain = _DirectoryChain(start)
    try:
        for index, component in enumerate(components):
            label = (
                "formal root"
                if index == len(components) - 1
                else "formal root ancestor"
            )
            try:
                os.stat(
                    component,
                    dir_fd=chain.descriptor,
                    follow_symlinks=False,
                )
            except FileNotFoundError:
                if not create:
                    raise FormalGenerationError(
                        f"{label} is unavailable"
                    ) from None
                try:
                    os.mkdir(component, 0o700, dir_fd=chain.descriptor)
                    os.fsync(chain.descriptor)
                except FileExistsError:
                    pass
                except OSError as error:
                    raise FormalGenerationError(
                        f"cannot create {label}"
                    ) from error
            except OSError as error:
                raise FormalGenerationError(
                    f"{label} is unavailable"
                ) from error
            chain.open_child(component, label)
        return chain
    except Exception:
        chain.close()
        raise


def _create_bound_directory(
    chain: _DirectoryChain,
    name: str,
    label: str,
) -> int:
    parent_descriptor = chain.descriptor
    staging_name: str | None = None
    staging_identity: tuple[int, int] | None = None
    descriptor: int | None = None
    published = False
    try:
        for _ in range(16):
            candidate = f".{name}.{secrets.token_hex(16)}.staging"
            try:
                os.mkdir(candidate, 0o700, dir_fd=parent_descriptor)
            except FileExistsError:
                continue
            staging_name = candidate
            break
        if staging_name is None:
            raise FormalGenerationError(
                f"cannot allocate staging directory for {label}"
            )
        descriptor = os.open(
            staging_name,
            _directory_flags(),
            dir_fd=parent_descriptor,
        )
        opened = _bound_directory_metadata(
            parent_descriptor,
            staging_name,
            descriptor,
            label,
        )
        staging_identity = (opened.st_dev, opened.st_ino)
        os.fsync(descriptor)
        _rename_directory_noreplace(
            parent_descriptor,
            staging_name,
            parent_descriptor,
            name,
        )
        published = True
        os.fsync(parent_descriptor)
        adopted = chain.adopt_open_child(name, descriptor, label)
        descriptor = None
        return adopted
    except FormalGenerationError:
        raise
    except OSError as error:
        raise FormalGenerationError(
            f"{label} already exists or is unavailable"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if (
            staging_name is not None
            and staging_identity is not None
            and not published
        ):
            try:
                metadata = os.stat(
                    staging_name,
                    dir_fd=parent_descriptor,
                    follow_symlinks=False,
                )
                if (
                    metadata.st_dev == staging_identity[0]
                    and metadata.st_ino == staging_identity[1]
                ):
                    os.rmdir(staging_name, dir_fd=parent_descriptor)
                    os.fsync(parent_descriptor)
            except OSError:
                pass


def _rename_directory_noreplace(
    source_directory_fd: int,
    source_name: str,
    destination_directory_fd: int,
    destination_name: str,
) -> None:
    if _RENAMEAT2 is None:
        raise FormalGenerationError(
            "atomic no-replace directory publication is unavailable"
        )
    ctypes.set_errno(0)
    result = _RENAMEAT2(
        source_directory_fd,
        os.fsencode(source_name),
        destination_directory_fd,
        os.fsencode(destination_name),
        _RENAME_NOREPLACE,
    )
    if result != 0:
        error_number = ctypes.get_errno()
        raise OSError(
            error_number,
            os.strerror(error_number),
            destination_name,
        )


def seal_generation(
    formal_root: Path,
    manifest: SuiteManifest,
) -> Path:
    """Create a generation exactly once; interrupted roots stay poisoned."""

    if not isinstance(formal_root, Path):
        raise FormalGenerationError("formal_root must be a Path")
    if not isinstance(manifest, SuiteManifest):
        raise FormalGenerationError("manifest must be a SuiteManifest")
    _require_authority_roles(
        manifest.generation,
        manifest.authority_digests,
        label="authority_digests",
    )
    generation_root = formal_root / manifest.generation
    with _open_formal_root(formal_root, create=True) as chain:
        generation_descriptor = _create_bound_directory(
            chain,
            manifest.generation,
            "generation root",
        )
        try:
            chain.verify()
            write_once_json_at(
                generation_descriptor,
                "suite-manifest.json",
                manifest.to_json(),
            )
            runs_descriptor = _create_bound_directory(
                chain,
                "runs",
                "runs root",
            )
            os.fsync(runs_descriptor)
            chain.verify()
        except FormalGenerationError:
            raise
        except (CanonicalContractError, OSError) as error:
            raise FormalGenerationError(
                "generation sealing failed and cannot be resumed: "
                f"{generation_root}"
            ) from error
    return generation_root


def _open_sealed_generation(
    chain: _DirectoryChain,
    generation: str,
    manifest: SuiteManifest,
) -> tuple[int, int]:
    generation_descriptor = chain.open_child(
        generation,
        "generation root",
    )
    chain.verify()
    try:
        entries = set(os.listdir(generation_descriptor))
    except OSError as error:
        raise FormalGenerationError(
            "cannot inspect generation root"
        ) from error
    if entries != {"suite-manifest.json", "runs"}:
        raise FormalGenerationError(
            "generation root is partial or contains non-formal state"
        )
    try:
        stored = load_object_at(
            generation_descriptor,
            "suite-manifest.json",
            label="sealed suite manifest",
        )
        stored_digest = digest_file_at(
            generation_descriptor,
            "suite-manifest.json",
        )
    except CanonicalContractError as error:
        raise FormalGenerationError("sealed suite manifest is invalid") from error
    if stored != manifest.to_json() or stored_digest != manifest.digest:
        raise FormalGenerationError("sealed suite manifest drift")
    runs_descriptor = chain.open_child("runs", "runs root")
    chain.verify()
    return generation_descriptor, runs_descriptor


def create_formal_run(
    formal_root: Path,
    generation: str,
    run_id: str,
    manifest: SuiteManifest,
) -> Path:
    """Create a fresh run root; any prior directory permanently blocks reuse."""

    if not isinstance(formal_root, Path):
        raise FormalGenerationError("formal_root must be a Path")
    selected_generation = _require_generation(generation)
    selected_run = _require_identifier(run_id, "run_id")
    if not isinstance(manifest, SuiteManifest):
        raise FormalGenerationError("manifest must be a SuiteManifest")
    if selected_generation != manifest.generation:
        raise FormalGenerationError("run generation does not match manifest")
    _require_authority_roles(
        manifest.generation,
        manifest.authority_digests,
        label="authority_digests",
    )
    runs_root = formal_root / selected_generation / "runs"
    run_root = runs_root / selected_run
    with _open_formal_root(formal_root, create=False) as chain:
        generation_descriptor, _ = _open_sealed_generation(
            chain,
            selected_generation,
            manifest,
        )
        run_descriptor = _create_bound_directory(
            chain,
            selected_run,
            "run root",
        )
        try:
            chain.verify()
            write_once_json_at(
                run_descriptor,
                "suite-manifest.json",
                manifest.to_json(),
            )
            chain.verify()
            if set(os.listdir(generation_descriptor)) != {
                "suite-manifest.json",
                "runs",
            }:
                raise FormalGenerationError(
                    "generation root changed during run creation"
                )
        except FormalGenerationError:
            raise
        except (CanonicalContractError, OSError) as error:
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
