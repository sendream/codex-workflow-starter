"""Canonical handoff-evidence manifest for one frozen Phase 1A generation."""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from shared.canonical import canonical_bytes, digest_file, digest_value


_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_GENERATION = re.compile(r"^ghb-calibration-v2-g[1-9][0-9]*$")
_RESULT_SUFFIXES = frozenset({".json", ".jsonl", ".log"})


class EvidenceManifestError(ValueError):
    """The handoff evidence set is incomplete, ambiguous or drifted."""


def _fail(message: str) -> EvidenceManifestError:
    return EvidenceManifestError(message)


def _relative(value: object) -> str:
    if type(value) is not str:
        raise _fail("evidence path is invalid")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or str(path) in {"", "."}:
        raise _fail("evidence path escapes its root")
    return str(path)


def build_evidence_manifest(
    *,
    evidence_root: Path,
    implementation_commit: str,
    suite_generation: str,
    artifacts: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Validate every evidence byte and return one canonical manifest."""

    root = Path(evidence_root).resolve(strict=True)
    if not root.is_dir():
        raise _fail("evidence root is not a directory")
    if not _COMMIT.fullmatch(implementation_commit):
        raise _fail("implementation commit is invalid")
    if not _GENERATION.fullmatch(suite_generation):
        raise _fail("suite generation is invalid")
    rows: list[dict[str, object]] = []
    paths: set[str] = set()
    authoritative_logs = 0
    for artifact in artifacts:
        if set(artifact) != {
            "authority",
            "exit_code",
            "kind",
            "path",
            "sha256",
        }:
            raise _fail("evidence artifact fields are not exact")
        path = _relative(artifact["path"])
        if path in paths or path in {
            "evidence-manifest.json",
            "handoff.tar",
            "handoff.tar.gz",
        }:
            raise _fail("evidence artifact path is duplicated or reserved")
        authority = artifact["authority"]
        kind = artifact["kind"]
        exit_code = artifact["exit_code"]
        if (
            authority not in {"authoritative", "superseded"}
            or type(kind) is not str
            or not kind
            or type(exit_code) is not int
            or type(artifact["sha256"]) is not str
        ):
            raise _fail("evidence artifact metadata is invalid")
        selected = (root / path).resolve(strict=True)
        try:
            selected.relative_to(root)
        except ValueError as error:
            raise _fail("evidence artifact resolves outside its root") from error
        if not selected.is_file() or selected.is_symlink():
            raise _fail("evidence artifact is not a regular file")
        actual = digest_file(selected)
        if artifact["sha256"] != actual:
            raise _fail("evidence artifact digest drifted")
        if authority == "authoritative":
            if exit_code != 0:
                raise _fail("authoritative evidence command did not succeed")
            if kind == "full_aggregate_log":
                authoritative_logs += 1
        rows.append(
            {
                "authority": authority,
                "exit_code": exit_code,
                "kind": kind,
                "path": path,
                "sha256": actual,
            }
        )
        paths.add(path)
    if authoritative_logs != 1:
        raise _fail("exactly one authoritative full aggregate log is required")
    discovered = {
        str(path.relative_to(root))
        for path in root.rglob("*")
        if path.is_file()
        and path.name != "evidence-manifest.json"
        and path.suffix in _RESULT_SUFFIXES
    }
    if discovered != paths:
        raise _fail("evidence result/report/log inventory is not exact")
    rows.sort(key=lambda row: str(row["path"]))
    manifest = {
        "artifacts": rows,
        "implementation_commit": implementation_commit,
        "manifest_version": 1,
        "suite_generation": suite_generation,
    }
    return {
        **manifest,
        "manifest_content_digest": digest_value(manifest),
    }


def load_manifest_spec(path: Path) -> Mapping[str, object]:
    try:
        value = json.loads(Path(path).read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail("evidence manifest spec is unreadable") from error
    if not isinstance(value, Mapping):
        raise _fail("evidence manifest spec is not an object")
    return value


def write_evidence_manifest(path: Path, manifest: Mapping[str, object]) -> None:
    destination = Path(path)
    if destination.exists():
        raise _fail("evidence manifest output already exists")
    destination.write_bytes(canonical_bytes(manifest) + b"\n")


__all__ = [
    "EvidenceManifestError",
    "build_evidence_manifest",
    "load_manifest_spec",
    "write_evidence_manifest",
]
