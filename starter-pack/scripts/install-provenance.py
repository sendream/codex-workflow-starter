#!/usr/bin/env python3
"""Write and verify deterministic provenance for starter-pack installations.

The installer intentionally keeps project-local workflow files out of normal Git
history. This helper records which exact starter-pack bytes and installation
selection produced the local overlay so upgrades can be audited later.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence

SCHEMA_VERSION = 1
PROVENANCE_TYPE = "codex-workflow-install-provenance"
VERIFICATION_TYPE = "codex-workflow-install-provenance-verification"
PROVENANCE_RELATIVE_PATH = Path(".agents/install-provenance.json")
INSTALL_CONTRACT_RELATIVE_PATH = Path(".agents/install-contract")

EXCLUDED_DIRECTORY_NAMES = {
    ".git",
    ".hg",
    ".svn",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "__pycache__",
    ".codegraph",
    "codegraph-out",
    "graphify-out",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


class ProvenanceError(RuntimeError):
    """Raised when provenance cannot be produced or verified safely."""


def _run_git(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str] | None:
    environment = os.environ.copy()
    environment["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(
            ["git", "-c", "core.fsmonitor=false", *args],
            cwd=cwd,
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def resolve_within(root: Path, path: Path, label: str) -> Path:
    root = root.resolve()
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ProvenanceError(f"{label} escapes project root: {resolved}") from exc
    return resolved


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _framed_update(digest: "hashlib._Hash", label: bytes, payload: bytes) -> None:
    digest.update(len(label).to_bytes(4, "big"))
    digest.update(label)
    digest.update(len(payload).to_bytes(8, "big"))
    digest.update(payload)


def _is_excluded(relative_path: Path) -> bool:
    if any(part in EXCLUDED_DIRECTORY_NAMES for part in relative_path.parts):
        return True
    return relative_path.suffix in EXCLUDED_SUFFIXES


def _source_entries(pack_dir: Path) -> Iterable[tuple[str, bytes, Path]]:
    paths = sorted(
        pack_dir.rglob("*"),
        key=lambda item: item.relative_to(pack_dir).as_posix(),
    )
    for path in paths:
        relative_path = path.relative_to(pack_dir)
        if _is_excluded(relative_path):
            continue
        if path.is_symlink():
            yield relative_path.as_posix(), b"symlink", path
        elif path.is_file():
            yield relative_path.as_posix(), b"file", path


def compute_tree_identity(pack_dir: Path) -> tuple[str, int]:
    """Return a path-and-content digest plus the included file count."""

    pack_dir = pack_dir.resolve()
    if not pack_dir.is_dir():
        raise ProvenanceError(f"starter-pack directory not found: {pack_dir}")

    digest = hashlib.sha256()
    count = 0
    for relative_path, kind, path in _source_entries(pack_dir):
        count += 1
        _framed_update(digest, b"path", relative_path.encode("utf-8"))
        _framed_update(digest, b"kind", kind)
        if kind == b"symlink":
            _framed_update(digest, b"target", os.readlink(path).encode("utf-8"))
            continue

        size = path.stat().st_size
        _framed_update(digest, b"size", str(size).encode("ascii"))
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)

    if count == 0:
        raise ProvenanceError(f"starter-pack contains no source files: {pack_dir}")
    return digest.hexdigest(), count


def read_manifest(pack_dir: Path) -> tuple[dict[str, Any], str]:
    manifest_path = pack_dir / "workflow.manifest.yaml"
    try:
        manifest_bytes = manifest_path.read_bytes()
    except OSError as exc:
        raise ProvenanceError(
            f"cannot read workflow manifest {manifest_path}: {exc}"
        ) from exc

    try:
        payload = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProvenanceError(
            "workflow.manifest.yaml must remain UTF-8 JSON-compatible YAML"
        ) from exc
    if not isinstance(payload, dict):
        raise ProvenanceError("workflow.manifest.yaml must contain a JSON object")
    version = payload.get("manifestVersion")
    if not isinstance(version, int) or version < 1:
        raise ProvenanceError(
            "workflow.manifest.yaml manifestVersion must be a positive integer"
        )
    return payload, hashlib.sha256(manifest_bytes).hexdigest()


def read_install_contract(project_dir: Path) -> str:
    project_dir = project_dir.resolve()
    path = resolve_within(
        project_dir, project_dir / INSTALL_CONTRACT_RELATIVE_PATH, "install contract"
    )
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ProvenanceError(f"cannot read install contract {path}: {exc}") from exc

    values: dict[str, str] = {}
    for line in lines:
        if not line or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    contract = values.get("contract", "")
    if not contract:
        raise ProvenanceError(f"install contract is missing contract=<value>: {path}")
    return contract


def git_source_metadata(pack_dir: Path) -> tuple[str | None, bool | None]:
    root_result = _run_git(["rev-parse", "--show-toplevel"], cwd=pack_dir)
    if (
        root_result is None
        or root_result.returncode != 0
        or not root_result.stdout.strip()
    ):
        return None, None

    git_root = Path(root_result.stdout.strip()).resolve()
    try:
        relative_pack = pack_dir.resolve().relative_to(git_root).as_posix()
    except ValueError:
        return None, None

    revision_result = _run_git(["rev-parse", "HEAD"], cwd=git_root)
    revision = (
        revision_result.stdout.strip()
        if revision_result is not None
        and revision_result.returncode == 0
        and revision_result.stdout.strip()
        else None
    )
    status_result = _run_git(
        ["status", "--porcelain=v1", "--untracked-files=all", "--", relative_pack],
        cwd=git_root,
    )
    dirty = (
        bool(status_result.stdout.strip())
        if status_result is not None and status_result.returncode == 0
        else None
    )
    return revision, dirty


def normalize_profiles(values: Sequence[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        profile = value.strip()
        if not profile or profile == "base" or profile in seen:
            continue
        seen.add(profile)
        normalized.append(profile)
    return normalized


def build_provenance(
    *,
    pack_dir: Path,
    project_dir: Path,
    profiles: Sequence[str],
    hook_preset: str,
    hook_root_strategy: str,
    merge_hooks: bool,
    include_assurance_requested: bool,
    global_dir_configured: bool,
) -> dict[str, Any]:
    pack_dir = pack_dir.resolve()
    project_dir = project_dir.resolve()
    try:
        project_dir.relative_to(pack_dir)
    except ValueError:
        pass
    else:
        raise ProvenanceError(
            f"project directory must not be nested inside starter-pack: {project_dir}"
        )

    manifest, manifest_sha256 = read_manifest(pack_dir)
    tree_sha256, file_count = compute_tree_identity(pack_dir)
    source_revision, source_dirty = git_source_metadata(pack_dir)
    contract = read_install_contract(project_dir)

    return {
        "schema_version": SCHEMA_VERSION,
        "type": PROVENANCE_TYPE,
        "written_by": "install-starter-pack.sh",
        "contract": contract,
        "starter": {
            "manifest_version": manifest["manifestVersion"],
            "manifest_sha256": manifest_sha256,
            "tree_sha256": tree_sha256,
            "source_file_count": file_count,
            "source_revision": source_revision,
            "source_dirty": source_dirty,
        },
        "selection": {
            "profiles": normalize_profiles(profiles),
            "hook_preset": hook_preset,
            "hook_root_strategy": hook_root_strategy,
            "merge_hooks": merge_hooks,
            "include_assurance_requested": include_assurance_requested,
            "global_dir_configured": global_dir_configured,
        },
    }


def atomic_write_json(
    path: Path, payload: dict[str, Any], *, sort_keys: bool = True
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = (
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=sort_keys) + "\n"
    )
    mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            try:
                os.fchmod(handle.fileno(), mode)
            except (AttributeError, OSError):
                pass
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        try:
            directory_descriptor = os.open(path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            try:
                os.fsync(directory_descriptor)
            except OSError:
                pass
        finally:
            os.close(directory_descriptor)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def _append_backup_manifest_record(
    *,
    manifest_path: Path,
    project_dir: Path,
    output_path: Path,
    before_bytes: bytes | None,
    after_sha256: str,
) -> None:
    try:
        manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProvenanceError(
            f"cannot update backup manifest {manifest_path}: {exc}"
        ) from exc
    if not isinstance(manifest_payload, dict):
        raise ProvenanceError(f"backup manifest must be a JSON object: {manifest_path}")

    declared_project = Path(str(manifest_payload.get("project_dir") or "")).resolve()
    if declared_project != project_dir:
        raise ProvenanceError(
            f"backup manifest project mismatch: declared={declared_project} expected={project_dir}"
        )
    try:
        manifest_path.relative_to(project_dir / ".agent-state" / "runs")
    except ValueError as exc:
        raise ProvenanceError(
            f"backup manifest must live below {project_dir / '.agent-state' / 'runs'}"
        ) from exc

    records = manifest_payload.setdefault("files", [])
    if not isinstance(records, list):
        raise ProvenanceError(f"backup manifest files must be an array: {manifest_path}")
    target_text = str(output_path)
    if any(
        isinstance(record, dict)
        and (
            record.get("path") == PROVENANCE_RELATIVE_PATH.as_posix()
            or record.get("target") == target_text
        )
        for record in records
    ):
        raise ProvenanceError(
            f"backup manifest already records {PROVENANCE_RELATIVE_PATH.as_posix()}"
        )

    backup_relative = ""
    before_sha256 = ""
    if before_bytes is not None:
        before_sha256 = hashlib.sha256(before_bytes).hexdigest()
        backup_dir = manifest_path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_name = f"install-provenance.{before_sha256[:12]}.bak"
        backup_path = backup_dir / backup_name
        if backup_path.exists() and backup_path.read_bytes() != before_bytes:
            raise ProvenanceError(f"backup collision: {backup_path}")
        backup_path.write_bytes(before_bytes)
        backup_relative = backup_path.relative_to(project_dir).as_posix()

    records.append(
        {
            "path": PROVENANCE_RELATIVE_PATH.as_posix(),
            "target": target_text,
            "action": "modified" if before_bytes is not None else "created",
            "existed_before": before_bytes is not None,
            "backup_path": backup_relative,
            "before_sha256": before_sha256,
            "after_sha256": after_sha256,
        }
    )
    atomic_write_json(manifest_path, manifest_payload, sort_keys=False)


def write_provenance(args: argparse.Namespace) -> int:
    pack_dir = Path(args.pack_dir).resolve()
    project_dir = Path(args.project_dir).resolve()
    payload = build_provenance(
        pack_dir=pack_dir,
        project_dir=project_dir,
        profiles=args.profile,
        hook_preset=args.hook_preset,
        hook_root_strategy=args.hook_root_strategy,
        merge_hooks=args.merge_hooks,
        include_assurance_requested=args.include_assurance_requested,
        global_dir_configured=args.global_dir_configured,
    )
    output_path = resolve_within(
        project_dir, project_dir / PROVENANCE_RELATIVE_PATH, "provenance path"
    )
    before_bytes = output_path.read_bytes() if output_path.is_file() else None
    atomic_write_json(output_path, payload)
    try:
        if args.backup_manifest:
            _append_backup_manifest_record(
                manifest_path=Path(args.backup_manifest).resolve(),
                project_dir=project_dir,
                output_path=output_path,
                before_bytes=before_bytes,
                after_sha256=_sha256_file(output_path),
            )
    except Exception:
        if before_bytes is None:
            output_path.unlink(missing_ok=True)
        else:
            output_path.write_bytes(before_bytes)
        raise
    print(output_path)
    return 0


def _load_json_object(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ProvenanceError(f"provenance file not found: {path}") from exc
    except OSError as exc:
        raise ProvenanceError(f"cannot read provenance file {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ProvenanceError(f"invalid provenance JSON {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ProvenanceError(f"provenance must be a JSON object: {path}")
    return payload


def verify_provenance_payload(
    *, pack_dir: Path, project_dir: Path, payload: dict[str, Any]
) -> dict[str, Any]:
    errors: list[str] = []
    manifest, manifest_sha256 = read_manifest(pack_dir)
    tree_sha256, file_count = compute_tree_identity(pack_dir)
    contract = read_install_contract(project_dir)

    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"schema_version mismatch: recorded={payload.get('schema_version')!r} expected={SCHEMA_VERSION}"
        )
    if payload.get("type") != PROVENANCE_TYPE:
        errors.append(f"type mismatch: recorded={payload.get('type')!r}")
    if payload.get("contract") != contract:
        errors.append(
            f"install contract mismatch: recorded={payload.get('contract')!r} current={contract!r}"
        )

    starter = payload.get("starter")
    if not isinstance(starter, dict):
        errors.append("starter must be an object")
        starter = {}
    expected_starter = {
        "manifest_version": manifest["manifestVersion"],
        "manifest_sha256": manifest_sha256,
        "tree_sha256": tree_sha256,
        "source_file_count": file_count,
    }
    for key, expected in expected_starter.items():
        if starter.get(key) != expected:
            errors.append(
                f"starter.{key} mismatch: recorded={starter.get(key)!r} expected={expected!r}"
            )

    selection = payload.get("selection")
    if not isinstance(selection, dict):
        errors.append("selection must be an object")
    else:
        profiles = selection.get("profiles")
        if not isinstance(profiles, list) or not all(
            isinstance(profile, str) and profile for profile in profiles
        ):
            errors.append("selection.profiles must be an array of non-empty strings")
        for key in ("merge_hooks", "include_assurance_requested", "global_dir_configured"):
            if not isinstance(selection.get(key), bool):
                errors.append(f"selection.{key} must be boolean")
        hook_preset = selection.get("hook_preset")
        if hook_preset not in {"full", "assist"}:
            errors.append("selection.hook_preset must be full or assist")
        hook_root_strategy = selection.get("hook_root_strategy")
        if hook_root_strategy not in {
            "git-root",
            "workspace-absolute",
            "manifest-default",
            "not-applied",
        }:
            errors.append("selection.hook_root_strategy is invalid")

    return {
        "schema_version": SCHEMA_VERSION,
        "type": VERIFICATION_TYPE,
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "expected_starter": expected_starter,
    }


def print_verification(report: dict[str, Any], output_format: str) -> None:
    if output_format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return
    print(f"status: {report['status']}")
    for error in report["errors"]:
        print(f"error: {error}")


def verify_provenance(args: argparse.Namespace) -> int:
    pack_dir = Path(args.pack_dir).resolve()
    project_dir = Path(args.project_dir).resolve()
    provenance_path = resolve_within(
        project_dir, project_dir / PROVENANCE_RELATIVE_PATH, "provenance path"
    )
    payload = _load_json_object(provenance_path)
    report = verify_provenance_payload(
        pack_dir=pack_dir, project_dir=project_dir, payload=payload
    )
    print_verification(report, args.format)
    return 0 if report["status"] == "pass" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    write_parser = subparsers.add_parser("write", help="Write installation provenance.")
    write_parser.add_argument("--pack-dir", required=True, help="Path to starter-pack.")
    write_parser.add_argument(
        "--project-dir", required=True, help="Installed project root."
    )
    write_parser.add_argument(
        "--profile", action="append", default=[], help="Selected profile; may repeat."
    )
    write_parser.add_argument(
        "--hook-preset", choices=("full", "assist"), default="full"
    )
    write_parser.add_argument(
        "--hook-root-strategy",
        default="not-applied",
        choices=("git-root", "workspace-absolute", "manifest-default", "not-applied"),
    )
    write_parser.add_argument("--merge-hooks", action="store_true")
    write_parser.add_argument("--include-assurance-requested", action="store_true")
    write_parser.add_argument("--global-dir-configured", action="store_true")
    write_parser.add_argument(
        "--backup-manifest",
        help="Optional apply-starter-pack backup manifest to extend for rollback.",
    )
    write_parser.set_defaults(handler=write_provenance)

    verify_parser = subparsers.add_parser(
        "verify", help="Verify provenance against current source bytes."
    )
    verify_parser.add_argument("--pack-dir", required=True, help="Path to starter-pack.")
    verify_parser.add_argument(
        "--project-dir", required=True, help="Installed project root."
    )
    verify_parser.add_argument("--format", choices=("json", "text"), default="json")
    verify_parser.set_defaults(handler=verify_provenance)
    return parser


def main(argv: Sequence[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except ProvenanceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
