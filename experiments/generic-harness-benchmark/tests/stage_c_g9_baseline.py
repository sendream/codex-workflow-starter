from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Mapping


ROOT = Path(__file__).resolve().parents[3]
RUNNER_ROOT = ROOT / "experiments" / "generic-harness-benchmark" / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from shared.canonical import digest_value  # noqa: E402


class BaselineMismatch(AssertionError):
    """The immutable Stage C g9 artifact baseline changed."""


def _sha256(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _inspect_target(relative_path: str) -> dict[str, object]:
    target = ROOT / relative_path
    try:
        metadata = os.lstat(target)
    except OSError as error:
        raise BaselineMismatch(f"missing baseline target: {relative_path}") from error

    entries: list[dict[str, object]] = []
    total_bytes = 0
    file_count = 0
    content_sha256: str | None = None
    if stat.S_ISREG(metadata.st_mode):
        content = target.read_bytes()
        content_sha256 = _sha256(content)
        total_bytes = len(content)
        file_count = 1
        entries.append(
            {
                "relative_path": ".",
                "object_kind": "regular",
                "byte_count": len(content),
                "sha256": content_sha256,
            }
        )
        object_kind = "regular"
    elif stat.S_ISDIR(metadata.st_mode):
        object_kind = "directory"
        for path in sorted(target.rglob("*")):
            relative = path.relative_to(target).as_posix()
            entry_metadata = os.lstat(path)
            if stat.S_ISDIR(entry_metadata.st_mode):
                entries.append(
                    {
                        "relative_path": relative,
                        "object_kind": "directory",
                    }
                )
                continue
            if not stat.S_ISREG(entry_metadata.st_mode):
                raise BaselineMismatch(
                    f"unsafe baseline object: {relative_path}/{relative}"
                )
            content = path.read_bytes()
            entries.append(
                {
                    "relative_path": relative,
                    "object_kind": "regular",
                    "byte_count": len(content),
                    "sha256": _sha256(content),
                }
            )
            total_bytes += len(content)
            file_count += 1
    else:
        raise BaselineMismatch(f"unsafe baseline target: {relative_path}")

    result: dict[str, object] = {
        "entry_count": len(entries),
        "file_count": file_count,
        "object_kind": object_kind,
        "path": relative_path,
        "total_bytes": total_bytes,
        "tree_digest": digest_value(entries),
    }
    if content_sha256 is not None:
        result["content_sha256"] = content_sha256
    return result


def verify_manifest(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BaselineMismatch("baseline manifest is unavailable") from error
    if not isinstance(value, Mapping):
        raise BaselineMismatch("baseline manifest must be an object")
    manifest = dict(value)
    expected_fields = {
        "capture_head_commit",
        "generation",
        "handoff_repack_byte_identical",
        "manifest_digest",
        "record_type",
        "schema_version",
        "targets",
        "tree_digest_algorithm",
    }
    if set(manifest) != expected_fields:
        raise BaselineMismatch("baseline manifest fields changed")
    if (
        manifest["record_type"] != "stage_c_g9_baseline"
        or manifest["schema_version"] != 1
        or manifest["generation"] != "ghb-calibration-v2-g9"
        or manifest["handoff_repack_byte_identical"] is not True
        or manifest["tree_digest_algorithm"]
        != "canonical-json-v1-relative-path-object-kind-byte-count-content-sha256"
    ):
        raise BaselineMismatch("baseline manifest identity changed")
    body = {
        key: item
        for key, item in manifest.items()
        if key != "manifest_digest"
    }
    if digest_value(body) != manifest["manifest_digest"]:
        raise BaselineMismatch("baseline manifest digest mismatch")
    targets = manifest["targets"]
    if (
        not isinstance(targets, list)
        or len(targets) != 8
        or any(not isinstance(item, dict) for item in targets)
    ):
        raise BaselineMismatch("baseline target inventory changed")
    observed = [_inspect_target(str(item["path"])) for item in targets]
    if observed != targets:
        differences = [
            str(expected["path"])
            for expected, actual in zip(targets, observed, strict=True)
            if expected != actual
        ]
        raise BaselineMismatch(
            "changed baseline targets: " + ",".join(differences)
        )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = verify_manifest(args.manifest.resolve())
    except BaselineMismatch as error:
        print(f"stage-c-g9-baseline: FAIL: {error}", file=sys.stderr)
        return 1
    print(
        "stage-c-g9-baseline: PASS: "
        f"{manifest['manifest_digest']} targets={len(manifest['targets'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
