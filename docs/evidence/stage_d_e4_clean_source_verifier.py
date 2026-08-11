#!/usr/bin/env python3
"""Independent Git-object verifier for the Stage-D e4 clean source freeze.

This file intentionally does not import ``tools.ghb_phase1b``.  It reads commit,
tree, and blob objects through ``git cat-file --batch`` and independently
reconstructs the Task8.8/Task9 closure records used by Task10.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence


TASK9_FREEZE_COMMIT = "25d0b3d7dfcffd992a535f017f5e8f565d64ad79"
TASK9_FREEZE_TREE = "e6e50111dc79bffd3b73b6188174bcc68e5faf28"
TASK9_SCOPE_BASE_COMMIT = "7534f461f8c5a5d69c7bd88b5d33c63c0bcb44f6"
TASK9_SCOPE_BASE_TREE = "99a492977565890e1dd11c70bb2da09822b75ee1"
TASK8_8_BASELINE_COMMIT = "a403161c9a8275b8202a2bbca39edc70711b1736"
TASK8_8_BASELINE_TREE = "dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3"

TASK8_8_ARTIFACT = (
    "docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json"
)
TASK9_FREEZE_ARTIFACT = (
    "docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json"
)
ACTIVE_PLAN = (
    "docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md"
)

OWNER_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
IMMUTABLE_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/adapter.py",
)
SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
BASELINE_SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/transport_canary.py",
)
SCOPE_DOCS = frozenset((ACTIVE_PLAN, "findings.md", "progress.md", "task_plan.md"))

BINDING_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "git_object_format",
        "freeze_commit_oid",
        "freeze_tree_oid",
        "task8_8_baseline_commit_oid",
        "task8_8_baseline_tree_oid",
        "baseline_closure_digest",
        "selector_change_digest",
        "post_switch_closure_digest",
    }
)
FREEZE_FIELDS = frozenset(
    {
        "task8_8_baseline_commit_oid",
        "task8_8_baseline_tree_oid",
        "task8_8_baseline_protocol_closure_record",
        "task8_8_baseline_protocol_closure_digest",
        "task9_selector_change_record",
        "task9_selector_change_digest",
        "task9_post_switch_protocol_closure_record",
        "task9_post_switch_protocol_closure_digest",
    }
)
TASK8_8_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "protocol_closure_record",
        "protocol_closure_digest",
        "immutable_owner_paths",
        "selector_owner_paths",
    }
)
CLOSURE_FIELDS = frozenset({"record_type", "schema_version", "files"})
CLOSURE_FILE_FIELDS = frozenset({"path", "size", "sha256"})
SELECTOR_FIELDS = frozenset(
    {"path", "before_size", "before_sha256", "after_size", "after_sha256"}
)
MANIFEST_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "freeze_commit_oid",
        "freeze_tree_oid",
        "clean_checkout",
        "binding_digest",
        "source_digest",
        "test_receipt_digest",
        "test_count",
        "executed_count",
        "skip_count",
        "procedure_boundary",
        "digest",
    }
)
RECEIPT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "implementation_head",
        "source_digest",
        "command",
        "exit_code",
        "status",
        "test_count",
        "executed_count",
        "skip_count",
        "skip_reasons",
        "runner_path",
        "runner_digest",
        "test_tree_digest",
        "environment_digest",
        "stdout_digest",
        "stderr_digest",
        "digest",
    }
)
REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "evidence_commit_oid",
        "evidence_tree_oid",
        "freeze_commit_oid",
        "freeze_tree_oid",
        "task8_8_baseline_commit_oid",
        "task8_8_baseline_tree_oid",
        "baseline_closure_digest",
        "selector_change_digest",
        "post_switch_closure_digest",
        "binding_digest",
        "source_manifest_digest",
        "test_receipt_digest",
        "verdict",
        "critical_findings",
        "important_findings",
        "unresolved_findings",
        "eligible_to_request_separate_push_authorization",
        "push_authorized",
        "external_actions_performed",
        "reviewer_id",
        "digest",
    }
)

OID = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
DURATION = re.compile(rb"(Ran \d+ tests? in )\d+(?:\.\d+)?s")
TEST_COMMAND = (
    "python3",
    "-m",
    "unittest",
    "discover",
    "-v",
    "-s",
    "tools/ghb_phase1b/tests",
    "-t",
    ".",
)


class VerificationError(ValueError):
    """The clean-source evidence does not satisfy the closed contract."""


def canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise VerificationError("value is not canonical JSON") from error


def _sha256(payload: bytes) -> str:
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def digest_without_self(value: Mapping[str, object]) -> str:
    body = {key: item for key, item in value.items() if key != "digest"}
    return _sha256(canonical_json_bytes(body))


def _require_oid(value: object, label: str) -> str:
    if type(value) is not str or OID.fullmatch(value) is None:
        raise VerificationError(f"{label} must be an exact lowercase SHA-1 OID")
    return value


def _require_digest(value: object, label: str) -> str:
    if type(value) is not str or DIGEST.fullmatch(value) is None:
        raise VerificationError(f"{label} must be a canonical SHA-256 digest")
    return value


def _git_environment() -> dict[str, str]:
    environment = dict(os.environ)
    environment["GIT_NO_REPLACE_OBJECTS"] = "1"
    environment["LC_ALL"] = "C"
    return environment


def _git(repo: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    process = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_git_environment(),
        check=False,
    )
    if process.returncode != 0:
        detail = process.stderr.decode("utf-8", "replace").strip()
        raise VerificationError(f"git {' '.join(args)} failed: {detail}")
    return process.stdout


def _cat_object(repo: Path, oid: str) -> tuple[str, bytes]:
    _require_oid(oid, "object OID")
    output = _git(repo, "cat-file", "--batch", input_bytes=(oid + "\n").encode())
    header_end = output.find(b"\n")
    if header_end < 0:
        raise VerificationError("git object header is truncated")
    header = output[:header_end].decode("ascii", "strict").split(" ")
    if len(header) != 3 or header[0] != oid:
        raise VerificationError("git object header is malformed")
    object_type = header[1]
    try:
        size = int(header[2])
    except ValueError as error:
        raise VerificationError("git object size is malformed") from error
    payload = output[header_end + 1 : header_end + 1 + size]
    trailer = output[header_end + 1 + size :]
    if len(payload) != size or trailer != b"\n":
        raise VerificationError("git object payload length is malformed")
    return object_type, payload


def _parse_commit(repo: Path, commit_oid: str) -> tuple[str, tuple[str, ...]]:
    object_type, payload = _cat_object(repo, commit_oid)
    if object_type != "commit":
        raise VerificationError("expected commit object")
    header = payload.split(b"\n\n", 1)[0]
    tree: str | None = None
    parents: list[str] = []
    for line in header.splitlines():
        if line.startswith(b"tree "):
            if tree is not None:
                raise VerificationError("commit has duplicate tree headers")
            tree = line[5:].decode("ascii", "strict")
        elif line.startswith(b"parent "):
            parents.append(line[7:].decode("ascii", "strict"))
    if tree is None:
        raise VerificationError("commit lacks tree header")
    _require_oid(tree, "commit tree")
    for parent in parents:
        _require_oid(parent, "commit parent")
    return tree, tuple(parents)


def _parse_tree(repo: Path, tree_oid: str) -> dict[bytes, tuple[bytes, str]]:
    object_type, payload = _cat_object(repo, tree_oid)
    if object_type != "tree":
        raise VerificationError("expected tree object")
    entries: dict[bytes, tuple[bytes, str]] = {}
    offset = 0
    while offset < len(payload):
        space = payload.find(b" ", offset)
        nul = payload.find(b"\0", space + 1)
        if space < 0 or nul < 0 or nul + 21 > len(payload):
            raise VerificationError("raw tree entry is truncated")
        mode = payload[offset:space]
        name = payload[space + 1 : nul]
        if not name or b"/" in name or name in entries:
            raise VerificationError("raw tree entry name is invalid or duplicated")
        oid = payload[nul + 1 : nul + 21].hex()
        entries[name] = (mode, oid)
        offset = nul + 21
    if offset != len(payload):
        raise VerificationError("raw tree parsing did not consume the payload")
    return entries


def _tree_blob(repo: Path, tree_oid: str, path: str) -> tuple[bytes, str, bytes]:
    components = path.encode("utf-8").split(b"/")
    current = tree_oid
    for index, component in enumerate(components):
        entry = _parse_tree(repo, current).get(component)
        if entry is None:
            raise VerificationError(f"Git tree path is missing: {path}")
        mode, oid = entry
        if index < len(components) - 1:
            if mode != b"40000":
                raise VerificationError(f"Git tree path is not a directory: {path}")
            current = oid
            continue
        if mode != b"100644":
            raise VerificationError(f"Git evidence owner is not mode 100644: {path}")
        object_type, payload = _cat_object(repo, oid)
        if object_type != "blob":
            raise VerificationError(f"Git evidence owner is not a blob: {path}")
        return mode, oid, payload
    raise VerificationError("empty Git path")


def _tree_directory(repo: Path, tree_oid: str, path: str) -> str:
    current = tree_oid
    for component in path.encode("utf-8").split(b"/"):
        entry = _parse_tree(repo, current).get(component)
        if entry is None or entry[0] != b"40000":
            raise VerificationError(f"Git tree directory is missing: {path}")
        current = entry[1]
    return current


def _walk_tree(
    repo: Path,
    tree_oid: str,
    *,
    prefix: str = "",
) -> list[tuple[str, bytes, str, bytes]]:
    result: list[tuple[str, bytes, str, bytes]] = []
    for raw_name, (mode, oid) in sorted(_parse_tree(repo, tree_oid).items()):
        try:
            name = raw_name.decode("utf-8", "strict")
        except UnicodeDecodeError as error:
            raise VerificationError("Git tree contains a non-UTF-8 path") from error
        path = f"{prefix}/{name}" if prefix else name
        if mode == b"40000":
            result.extend(_walk_tree(repo, oid, prefix=path))
        elif mode in {b"100644", b"100755"}:
            object_type, payload = _cat_object(repo, oid)
            if object_type != "blob":
                raise VerificationError(f"regular Git entry is not a blob: {path}")
            result.append((path, mode, oid, payload))
        else:
            raise VerificationError(f"unsupported Git mode {mode!r}: {path}")
    return result


def _json_blob(repo: Path, tree_oid: str, path: str) -> tuple[object, bytes]:
    _, _, payload = _tree_blob(repo, tree_oid, path)
    try:
        return json.loads(payload), payload
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError(f"tracked JSON is invalid: {path}") from error


def _closure_record(repo: Path, tree_oid: str) -> dict[str, object]:
    files: list[dict[str, object]] = []
    for path in OWNER_PATHS:
        _, _, payload = _tree_blob(repo, tree_oid, path)
        files.append({"path": path, "size": len(payload), "sha256": _sha256(payload)})
    return {
        "record_type": "stage_d_authority_protocol_commit_tree_closure_v1",
        "schema_version": 1,
        "files": files,
    }


def _validate_closure_record(value: object, expected: Mapping[str, object]) -> None:
    if type(value) is not dict or set(value) != CLOSURE_FIELDS:
        raise VerificationError("protocol closure fields are not closed")
    if value["record_type"] != "stage_d_authority_protocol_commit_tree_closure_v1":
        raise VerificationError("protocol closure type drifted")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise VerificationError("protocol closure version drifted")
    files = value["files"]
    if type(files) is not list or len(files) != len(OWNER_PATHS):
        raise VerificationError("protocol closure owner count drifted")
    for index, item in enumerate(files):
        if type(item) is not dict or set(item) != CLOSURE_FILE_FIELDS:
            raise VerificationError("protocol closure file fields are not closed")
        if item["path"] != OWNER_PATHS[index]:
            raise VerificationError("protocol closure owner order drifted")
        if type(item["size"]) is not int or item["size"] < 0:
            raise VerificationError("protocol closure file size is invalid")
        _require_digest(item["sha256"], "protocol closure file digest")
    if value != expected:
        raise VerificationError("protocol closure differs from raw Git objects")


def _selector_record(
    repo: Path,
    baseline_tree: str,
    post_tree: str,
) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for path in SELECTOR_PATHS:
        _, _, before = _tree_blob(repo, baseline_tree, path)
        _, _, after = _tree_blob(repo, post_tree, path)
        result.append(
            {
                "path": path,
                "before_size": len(before),
                "before_sha256": _sha256(before),
                "after_size": len(after),
                "after_sha256": _sha256(after),
            }
        )
    return result


def _validate_selector_record(value: object, expected: Sequence[object]) -> None:
    if type(value) is not list or len(value) != len(SELECTOR_PATHS):
        raise VerificationError("selector change count drifted")
    for index, item in enumerate(value):
        if type(item) is not dict or set(item) != SELECTOR_FIELDS:
            raise VerificationError("selector change fields are not closed")
        if item["path"] != SELECTOR_PATHS[index]:
            raise VerificationError("selector change order drifted")
        for field in ("before_size", "after_size"):
            if type(item[field]) is not int or item[field] < 0:
                raise VerificationError("selector change size is invalid")
        for field in ("before_sha256", "after_sha256"):
            _require_digest(item[field], "selector change digest")
    if value != list(expected):
        raise VerificationError("selector change differs from raw Git objects")


def _changed_paths(repo: Path, parent: str, commit: str) -> frozenset[str]:
    output = _git(
        repo,
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        parent,
        commit,
        "--",
    )
    return frozenset(line.decode("utf-8", "strict") for line in output.splitlines())


def _validate_scope_chain(repo: Path, baseline_commit: str, scope_commit: str) -> None:
    cursor = scope_commit
    reverse: list[tuple[str, str]] = []
    while cursor != baseline_commit:
        _, parents = _parse_commit(repo, cursor)
        if len(parents) != 1:
            raise VerificationError("Task9 docs chain is not linear single-parent")
        parent = parents[0]
        reverse.append((parent, cursor))
        cursor = parent
        if len(reverse) > 128:
            raise VerificationError("Task9 docs chain does not reach Task8.8")
    if not reverse:
        raise VerificationError("Task9 scope base must descend from Task8.8")
    cumulative: set[str] = set()
    for parent, commit in reversed(reverse):
        changed = _changed_paths(repo, parent, commit)
        if not changed or not changed <= SCOPE_DOCS:
            raise VerificationError("Task9 docs chain contains a non-doc step")
        cumulative.update(changed)
    if cumulative != set(SCOPE_DOCS):
        raise VerificationError("Task9 scope-base cumulative docs allowlist drifted")


def validate_tracked_freeze_payload(
    value: object,
    *,
    baseline_record: Mapping[str, object],
    baseline_digest: str,
    selector_record: Sequence[object],
    selector_digest: str,
    post_record: Mapping[str, object],
    post_digest: str,
    baseline_commit: str,
    baseline_tree: str,
) -> None:
    if type(value) is not dict or set(value) != FREEZE_FIELDS:
        raise VerificationError("Task9 source-freeze fields are not exact-eight")
    if value["task8_8_baseline_commit_oid"] != baseline_commit:
        raise VerificationError("Task9 baseline commit drifted")
    if value["task8_8_baseline_tree_oid"] != baseline_tree:
        raise VerificationError("Task9 baseline tree drifted")
    if value["task8_8_baseline_protocol_closure_record"] != baseline_record:
        raise VerificationError("Task9 baseline closure record drifted")
    if value["task8_8_baseline_protocol_closure_digest"] != baseline_digest:
        raise VerificationError("Task9 baseline closure digest drifted")
    if value["task9_selector_change_record"] != list(selector_record):
        raise VerificationError("Task9 selector record drifted")
    if value["task9_selector_change_digest"] != selector_digest:
        raise VerificationError("Task9 selector digest drifted")
    if value["task9_post_switch_protocol_closure_record"] != post_record:
        raise VerificationError("Task9 post-switch closure record drifted")
    if value["task9_post_switch_protocol_closure_digest"] != post_digest:
        raise VerificationError("Task9 post-switch closure digest drifted")


def validate_binding(
    value: object,
    *,
    expected_freeze_commit: str = TASK9_FREEZE_COMMIT,
    expected_freeze_tree: str = TASK9_FREEZE_TREE,
) -> dict[str, object]:
    if type(value) is not dict or set(value) != BINDING_FIELDS:
        raise VerificationError("Task10 binding fields are not closed")
    if value["record_type"] != "stage_d_authority_protocol_freeze_evidence_binding_v2":
        raise VerificationError("Task10 binding type drifted")
    if type(value["schema_version"]) is not int or value["schema_version"] != 2:
        raise VerificationError("Task10 binding version drifted")
    if value["git_object_format"] != "sha1":
        raise VerificationError("Task10 binding object format drifted")
    for field in (
        "freeze_commit_oid",
        "freeze_tree_oid",
        "task8_8_baseline_commit_oid",
        "task8_8_baseline_tree_oid",
    ):
        _require_oid(value[field], field)
    for field in (
        "baseline_closure_digest",
        "selector_change_digest",
        "post_switch_closure_digest",
    ):
        _require_digest(value[field], field)
    if value["freeze_commit_oid"] != expected_freeze_commit:
        raise VerificationError("Task10 binding freeze commit drifted")
    if value["freeze_tree_oid"] != expected_freeze_tree:
        raise VerificationError("Task10 binding freeze tree drifted")
    return dict(value)


def reject_own_identity(value: object, own_commit: str, own_tree: str) -> None:
    _require_oid(own_commit, "evidence commit")
    _require_oid(own_tree, "evidence tree")

    def visit(item: object) -> None:
        if type(item) is dict:
            for key, child in item.items():
                if type(key) is not str:
                    raise VerificationError("evidence mapping key is not a string")
                visit(child)
        elif type(item) is list:
            for child in item:
                visit(child)
        elif type(item) is str and item in {own_commit, own_tree}:
            raise VerificationError("evidence recursively embeds its own identity")

    visit(value)


def recompute_freeze(
    repo: Path,
    *,
    freeze_commit: str = TASK9_FREEZE_COMMIT,
    freeze_tree: str = TASK9_FREEZE_TREE,
    scope_base_commit: str = TASK9_SCOPE_BASE_COMMIT,
    scope_base_tree: str = TASK9_SCOPE_BASE_TREE,
    reviewed_baseline_commit: str = TASK8_8_BASELINE_COMMIT,
    reviewed_baseline_tree: str = TASK8_8_BASELINE_TREE,
) -> dict[str, object]:
    repo = Path(repo).resolve()
    if _git(repo, "rev-parse", "--show-object-format").strip() != b"sha1":
        raise VerificationError("repository object format is not sha1")
    for label, value in (
        ("freeze commit", freeze_commit),
        ("freeze tree", freeze_tree),
        ("scope-base commit", scope_base_commit),
        ("scope-base tree", scope_base_tree),
        ("baseline commit", reviewed_baseline_commit),
        ("baseline tree", reviewed_baseline_tree),
    ):
        _require_oid(value, label)

    resolved_freeze_tree, freeze_parents = _parse_commit(repo, freeze_commit)
    if resolved_freeze_tree != freeze_tree:
        raise VerificationError("freeze commit/tree identity drifted")
    if freeze_parents != (scope_base_commit,):
        raise VerificationError("freeze commit does not have the exact scope-base parent")
    resolved_scope_tree, _ = _parse_commit(repo, scope_base_commit)
    if resolved_scope_tree != scope_base_tree:
        raise VerificationError("scope-base commit/tree identity drifted")
    resolved_baseline_tree, _ = _parse_commit(repo, reviewed_baseline_commit)
    if resolved_baseline_tree != reviewed_baseline_tree:
        raise VerificationError("reviewed baseline commit/tree identity drifted")
    _validate_scope_chain(repo, reviewed_baseline_commit, scope_base_commit)

    baseline_record = _closure_record(repo, reviewed_baseline_tree)
    post_record = _closure_record(repo, freeze_tree)
    baseline_digest = _sha256(canonical_json_bytes(baseline_record))
    post_digest = _sha256(canonical_json_bytes(post_record))
    selector_record = _selector_record(repo, reviewed_baseline_tree, freeze_tree)
    selector_digest = _sha256(canonical_json_bytes(selector_record))

    for path in IMMUTABLE_PATHS:
        before = _tree_blob(repo, reviewed_baseline_tree, path)[2]
        after = _tree_blob(repo, freeze_tree, path)[2]
        if before != after:
            raise VerificationError(f"immutable owner changed: {path}")

    task8_value, _ = _json_blob(repo, reviewed_baseline_tree, TASK8_8_ARTIFACT)
    if type(task8_value) is not dict or set(task8_value) != TASK8_8_FIELDS:
        raise VerificationError("Task8.8 artifact fields are not exact-six")
    if (
        task8_value["record_type"] != "stage_d_e4_downstream_protocol_baseline_v1"
        or type(task8_value["schema_version"]) is not int
        or task8_value["schema_version"] != 1
    ):
        raise VerificationError("Task8.8 artifact type/version drifted")
    _validate_closure_record(task8_value["protocol_closure_record"], baseline_record)
    if task8_value["protocol_closure_digest"] != baseline_digest:
        raise VerificationError("Task8.8 artifact closure digest drifted")
    if task8_value["immutable_owner_paths"] != list(IMMUTABLE_PATHS):
        raise VerificationError("Task8.8 immutable projection drifted")
    if task8_value["selector_owner_paths"] != list(BASELINE_SELECTOR_PATHS):
        raise VerificationError("Task8.8 selector projection drifted")

    tracked_freeze, tracked_bytes = _json_blob(repo, freeze_tree, TASK9_FREEZE_ARTIFACT)
    if canonical_json_bytes(tracked_freeze) != tracked_bytes:
        raise VerificationError("Task9 source-freeze bytes are not canonical")
    _validate_closure_record(
        tracked_freeze["task8_8_baseline_protocol_closure_record"],
        baseline_record,
    )
    _validate_closure_record(
        tracked_freeze["task9_post_switch_protocol_closure_record"],
        post_record,
    )
    _validate_selector_record(tracked_freeze["task9_selector_change_record"], selector_record)
    validate_tracked_freeze_payload(
        tracked_freeze,
        baseline_record=baseline_record,
        baseline_digest=baseline_digest,
        selector_record=selector_record,
        selector_digest=selector_digest,
        post_record=post_record,
        post_digest=post_digest,
        baseline_commit=reviewed_baseline_commit,
        baseline_tree=reviewed_baseline_tree,
    )

    binding = {
        "record_type": "stage_d_authority_protocol_freeze_evidence_binding_v2",
        "schema_version": 2,
        "git_object_format": "sha1",
        "freeze_commit_oid": freeze_commit,
        "freeze_tree_oid": freeze_tree,
        "task8_8_baseline_commit_oid": reviewed_baseline_commit,
        "task8_8_baseline_tree_oid": reviewed_baseline_tree,
        "baseline_closure_digest": baseline_digest,
        "selector_change_digest": selector_digest,
        "post_switch_closure_digest": post_digest,
    }
    validate_binding(
        binding,
        expected_freeze_commit=freeze_commit,
        expected_freeze_tree=freeze_tree,
    )
    return {
        "binding": binding,
        "tracked_freeze": tracked_freeze,
        "baseline_record": baseline_record,
        "baseline_digest": baseline_digest,
        "selector_record": selector_record,
        "selector_digest": selector_digest,
        "post_switch_record": post_record,
        "post_switch_digest": post_digest,
        "immutable_owner_count": len(IMMUTABLE_PATHS),
        "selector_owner_count": len(SELECTOR_PATHS),
    }


def _stage_d_source_digest(repo: Path, tree_oid: str) -> str:
    entries: list[tuple[str, bytes]] = []
    runtime_tree = _tree_directory(repo, tree_oid, "tools/ghb_phase1b")
    for path, mode, _, payload in _walk_tree(
        repo, runtime_tree, prefix="tools/ghb_phase1b"
    ):
        if "/tests/" in f"/{path}/" or "/__pycache__/" in f"/{path}/":
            continue
        if not (path.endswith(".py") or path.endswith(".json")):
            continue
        if mode not in {b"100644", b"100755"}:
            raise VerificationError(f"Stage-D source is not a regular blob: {path}")
        entries.append((path, payload))
    if not entries:
        raise VerificationError("Stage-D source closure is empty")
    digest = hashlib.sha256()
    for path, payload in sorted(entries):
        digest.update(path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _test_tree_digest(repo: Path, tree_oid: str) -> str:
    entries: list[tuple[str, bytes]] = []
    tests_tree = _tree_directory(repo, tree_oid, "tools/ghb_phase1b/tests")
    for path, mode, _, payload in _walk_tree(
        repo, tests_tree, prefix="tools/ghb_phase1b/tests"
    ):
        if not (path.endswith(".py") or path.endswith(".json")):
            continue
        if mode not in {b"100644", b"100755"}:
            raise VerificationError(f"Stage-D test input is not a regular blob: {path}")
        entries.append((path, payload))
    if not entries:
        raise VerificationError("Stage-D test tree is empty")
    digest = hashlib.sha256()
    for path, payload in sorted(entries):
        digest.update(path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _runner_digest() -> str:
    try:
        return _sha256(Path(sys.executable).read_bytes())
    except OSError as error:
        raise VerificationError("cannot read the Python runner") from error


def _test_environment() -> dict[str, str]:
    return {
        "cwd": "<repo>",
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "path": "/usr/bin:/bin",
        "home": "<repo>/.test-home",
        "pythonpath": ".",
        "pythondontwritebytecode": "1",
        "pythonhashseed": "0",
        "lang": "C",
        "lc_all": "C",
    }


def _environment_digest() -> str:
    return _sha256(canonical_json_bytes({"environment": _test_environment()}))


def _stable_stream_digest(payload: bytes) -> str:
    return _sha256(DURATION.sub(rb"\1<DURATION>", payload))


def _run_frozen_tests(repo: Path) -> tuple[subprocess.CompletedProcess[bytes], int, list[str]]:
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str((repo / ".test-home").resolve()),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": ".",
        "PYTHONHASHSEED": "0",
        "LANG": "C",
        "LC_ALL": "C",
    }
    process = subprocess.run(
        [sys.executable, *TEST_COMMAND[1:]],
        cwd=repo,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    output = process.stdout + process.stderr
    match = re.search(rb"Ran (\d+) tests? in", output)
    if match is None:
        raise VerificationError("full discovery did not report a test count")
    reasons = sorted(
        item.decode("utf-8", "replace")
        for item in re.findall(rb"\.\.\. skipped '([^']+)'", output)
    )
    return process, int(match.group(1)), reasons


def validate_test_receipt_bytes(payload: bytes) -> dict[str, object]:
    try:
        value = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError("Test Receipt is not JSON") from error
    if type(value) is not dict or set(value) != RECEIPT_FIELDS:
        raise VerificationError("Test Receipt fields are not closed")
    if canonical_json_bytes(value) != payload:
        raise VerificationError("Test Receipt bytes are not canonical")
    if value["record_type"] != "stage-d-test-receipt-v2" or value["schema_version"] != 2:
        raise VerificationError("Test Receipt type/version drifted")
    _require_oid(value["implementation_head"], "Test Receipt implementation head")
    for field in (
        "source_digest",
        "runner_digest",
        "test_tree_digest",
        "environment_digest",
        "stdout_digest",
        "stderr_digest",
        "digest",
    ):
        _require_digest(value[field], f"Test Receipt {field}")
    if value["command"] != list(TEST_COMMAND):
        raise VerificationError("Test Receipt command drifted")
    if value["exit_code"] != 0 or value["status"] != "passed":
        raise VerificationError("Test Receipt is not passing")
    for field in ("test_count", "executed_count", "skip_count"):
        if type(value[field]) is not int or value[field] < 0:
            raise VerificationError(f"Test Receipt {field} is invalid")
    if value["test_count"] < 1:
        raise VerificationError("Test Receipt test count is empty")
    if value["executed_count"] + value["skip_count"] != value["test_count"]:
        raise VerificationError("Test Receipt counts are inconsistent")
    if (
        type(value["skip_reasons"]) is not list
        or any(type(item) is not str or not item for item in value["skip_reasons"])
        or value["skip_reasons"] != sorted(value["skip_reasons"])
        or len(value["skip_reasons"]) != value["skip_count"]
    ):
        raise VerificationError("Test Receipt skip reasons are invalid")
    if type(value["runner_path"]) is not str or not Path(value["runner_path"]).is_absolute():
        raise VerificationError("Test Receipt runner path is invalid")
    if value["digest"] != digest_without_self(value):
        raise VerificationError("Test Receipt canonical digest drifted")
    return value


def emit_test_receipt(repo: Path, *, freeze_commit: str = TASK9_FREEZE_COMMIT) -> bytes:
    repo = Path(repo).resolve()
    head = _git(repo, "rev-parse", "HEAD").decode().strip()
    if head != freeze_commit:
        raise VerificationError("receipt checkout is not the exact freeze commit")
    tree, _ = _parse_commit(repo, head)
    process, test_count, reasons = _run_frozen_tests(repo)
    if process.returncode != 0:
        raise VerificationError("full Stage-D discovery failed")
    body: dict[str, object] = {
        "record_type": "stage-d-test-receipt-v2",
        "schema_version": 2,
        "implementation_head": head,
        "source_digest": _stage_d_source_digest(repo, tree),
        "command": list(TEST_COMMAND),
        "exit_code": 0,
        "status": "passed",
        "test_count": test_count,
        "executed_count": test_count - len(reasons),
        "skip_count": len(reasons),
        "skip_reasons": reasons,
        "runner_path": str(Path(sys.executable).resolve()),
        "runner_digest": _runner_digest(),
        "test_tree_digest": _test_tree_digest(repo, tree),
        "environment_digest": _environment_digest(),
        "stdout_digest": _stable_stream_digest(process.stdout),
        "stderr_digest": _stable_stream_digest(process.stderr),
    }
    body["digest"] = _sha256(canonical_json_bytes(body))
    payload = canonical_json_bytes(body)
    validate_test_receipt_bytes(payload)
    return payload


def replay_test_receipt(repo: Path, payload: bytes) -> dict[str, object]:
    repo = Path(repo).resolve()
    receipt = validate_test_receipt_bytes(payload)
    head = _git(repo, "rev-parse", "HEAD").decode().strip()
    tree, _ = _parse_commit(repo, head)
    if receipt["implementation_head"] != TASK9_FREEZE_COMMIT:
        raise VerificationError("Test Receipt does not bind the Task9 freeze")
    if receipt["source_digest"] != _stage_d_source_digest(repo, tree):
        raise VerificationError("Test Receipt source digest drifted")
    if receipt["runner_path"] != str(Path(sys.executable).resolve()):
        raise VerificationError("Test Receipt runner path drifted")
    if receipt["runner_digest"] != _runner_digest():
        raise VerificationError("Test Receipt runner digest drifted")
    if receipt["test_tree_digest"] != _test_tree_digest(repo, tree):
        raise VerificationError("Test Receipt test tree drifted")
    if receipt["environment_digest"] != _environment_digest():
        raise VerificationError("Test Receipt environment drifted")
    process, test_count, reasons = _run_frozen_tests(repo)
    if process.returncode != 0:
        raise VerificationError("replayed full Stage-D discovery failed")
    if receipt["test_count"] != test_count:
        raise VerificationError("replayed Test Receipt count drifted")
    if receipt["executed_count"] != test_count - len(reasons):
        raise VerificationError("replayed Test Receipt executed count drifted")
    if receipt["skip_count"] != len(reasons) or receipt["skip_reasons"] != reasons:
        raise VerificationError("replayed Test Receipt skip evidence drifted")
    if receipt["stdout_digest"] != _stable_stream_digest(process.stdout):
        raise VerificationError("replayed Test Receipt stdout drifted")
    if receipt["stderr_digest"] != _stable_stream_digest(process.stderr):
        raise VerificationError("replayed Test Receipt stderr drifted")
    return receipt


def clean_checkout_observations(repo: Path, expected_head: str) -> dict[str, object]:
    repo = Path(repo).resolve()
    head = _git(repo, "rev-parse", "HEAD").decode().strip()
    detached = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "-q", "HEAD"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_git_environment(),
        check=False,
    ).returncode != 0
    status = _git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    remotes = _git(repo, "remote").splitlines()
    branches = _git(repo, "for-each-ref", "--format=%(refname)", "refs/heads").splitlines()
    result = {
        "detached_head": detached,
        "git_status_clean": status == b"",
        "local_branch_count": len(branches),
        "remote_count": len(remotes),
    }
    if head != expected_head or result != {
        "detached_head": True,
        "git_status_clean": True,
        "local_branch_count": 0,
        "remote_count": 0,
    }:
        raise VerificationError("checkout is not detached/no-remote/no-branch/clean")
    return result


def build_source_manifest(
    *,
    binding_bytes: bytes,
    receipt_bytes: bytes,
    clean_checkout: Mapping[str, object],
) -> bytes:
    binding = validate_binding(json.loads(binding_bytes))
    if canonical_json_bytes(binding) != binding_bytes:
        raise VerificationError("Task10 binding bytes are not canonical")
    receipt = validate_test_receipt_bytes(receipt_bytes)
    body: dict[str, object] = {
        "record_type": "stage_d_e4_clean_source_evidence_v1",
        "schema_version": 1,
        "freeze_commit_oid": binding["freeze_commit_oid"],
        "freeze_tree_oid": binding["freeze_tree_oid"],
        "clean_checkout": dict(clean_checkout),
        "binding_digest": _sha256(binding_bytes),
        "source_digest": receipt["source_digest"],
        "test_receipt_digest": receipt["digest"],
        "test_count": receipt["test_count"],
        "executed_count": receipt["executed_count"],
        "skip_count": receipt["skip_count"],
        "procedure_boundary": {
            "local_clone_only": True,
            "network_actions": 0,
            "push_actions": 0,
            "authority_actions": 0,
            "provider_calls": 0,
            "model_calls": 0,
            "canary_runs": 0,
            "screen_runs": 0,
        },
    }
    body["digest"] = _sha256(canonical_json_bytes(body))
    payload = canonical_json_bytes(body)
    validate_source_manifest_bytes(payload)
    return payload


def validate_source_manifest_bytes(payload: bytes) -> dict[str, object]:
    try:
        value = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError("source manifest is not JSON") from error
    if type(value) is not dict or set(value) != MANIFEST_FIELDS:
        raise VerificationError("source manifest fields are not closed")
    if canonical_json_bytes(value) != payload:
        raise VerificationError("source manifest bytes are not canonical")
    if (
        value["record_type"] != "stage_d_e4_clean_source_evidence_v1"
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
    ):
        raise VerificationError("source manifest type/version drifted")
    _require_oid(value["freeze_commit_oid"], "source manifest freeze commit")
    _require_oid(value["freeze_tree_oid"], "source manifest freeze tree")
    for field in ("binding_digest", "source_digest", "test_receipt_digest", "digest"):
        _require_digest(value[field], f"source manifest {field}")
    for field in ("test_count", "executed_count", "skip_count"):
        if type(value[field]) is not int or value[field] < 0:
            raise VerificationError(f"source manifest {field} is invalid")
    if value["test_count"] < 1 or value["executed_count"] + value["skip_count"] != value["test_count"]:
        raise VerificationError("source manifest test counts are inconsistent")
    if value["clean_checkout"] != {
        "detached_head": True,
        "git_status_clean": True,
        "local_branch_count": 0,
        "remote_count": 0,
    }:
        raise VerificationError("source manifest clean-checkout observations drifted")
    if value["procedure_boundary"] != {
        "local_clone_only": True,
        "network_actions": 0,
        "push_actions": 0,
        "authority_actions": 0,
        "provider_calls": 0,
        "model_calls": 0,
        "canary_runs": 0,
        "screen_runs": 0,
    }:
        raise VerificationError("source manifest procedure boundary drifted")
    if value["digest"] != digest_without_self(value):
        raise VerificationError("source manifest self digest drifted")
    return value


def validate_review_bytes(payload: bytes, binding: Mapping[str, object]) -> dict[str, object]:
    try:
        value = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError("source review is not JSON") from error
    if type(value) is not dict or set(value) != REVIEW_FIELDS:
        raise VerificationError("source review fields are not closed")
    if canonical_json_bytes(value) != payload:
        raise VerificationError("source review bytes are not canonical")
    if (
        value["record_type"] != "stage_d_e4_clean_source_evidence_review_v1"
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
    ):
        raise VerificationError("source review type/version drifted")
    for field in (
        "evidence_commit_oid",
        "evidence_tree_oid",
        "freeze_commit_oid",
        "freeze_tree_oid",
        "task8_8_baseline_commit_oid",
        "task8_8_baseline_tree_oid",
    ):
        _require_oid(value[field], f"source review {field}")
    for field in (
        "baseline_closure_digest",
        "selector_change_digest",
        "post_switch_closure_digest",
        "binding_digest",
        "source_manifest_digest",
        "test_receipt_digest",
        "digest",
    ):
        _require_digest(value[field], f"source review {field}")
    for field in ("critical_findings", "important_findings"):
        if type(value[field]) is not int or value[field] < 0:
            raise VerificationError(f"source review {field} is invalid")
    if type(value["unresolved_findings"]) is not list:
        raise VerificationError("source review findings are invalid")
    if type(value["reviewer_id"]) is not str or not value["reviewer_id"]:
        raise VerificationError("source review reviewer_id is invalid")
    if value["verdict"] not in {"PASS", "FAIL", "INCONCLUSIVE"}:
        raise VerificationError("source review verdict is invalid")
    for review_field, binding_field in (
        ("freeze_commit_oid", "freeze_commit_oid"),
        ("freeze_tree_oid", "freeze_tree_oid"),
        ("task8_8_baseline_commit_oid", "task8_8_baseline_commit_oid"),
        ("task8_8_baseline_tree_oid", "task8_8_baseline_tree_oid"),
        ("baseline_closure_digest", "baseline_closure_digest"),
        ("selector_change_digest", "selector_change_digest"),
        ("post_switch_closure_digest", "post_switch_closure_digest"),
    ):
        if value[review_field] != binding[binding_field]:
            raise VerificationError(f"source review {review_field} drifted")
    pass_state = (
        value["verdict"] == "PASS"
        and value["critical_findings"] == 0
        and value["important_findings"] == 0
        and value["unresolved_findings"] == []
        and value["eligible_to_request_separate_push_authorization"] is True
        and value["push_authorized"] is False
        and value["external_actions_performed"] is False
    )
    if value["eligible_to_request_separate_push_authorization"] is not pass_state:
        raise VerificationError("source review eligibility/verdict is inconsistent")
    if value["digest"] != digest_without_self(value):
        raise VerificationError("source review self digest drifted")
    return value


def verify_evidence_package(
    repo: Path,
    *,
    binding_path: Path,
    manifest_path: Path,
    receipt_path: Path,
    replay_receipt: bool,
) -> dict[str, bool]:
    repo = Path(repo).resolve()
    recomputed = recompute_freeze(repo)
    binding_bytes = Path(binding_path).read_bytes()
    try:
        binding_value = json.loads(binding_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise VerificationError("Task10 binding is not JSON") from error
    binding = validate_binding(binding_value)
    if canonical_json_bytes(binding) != binding_bytes:
        raise VerificationError("Task10 binding bytes are not canonical")
    if binding != recomputed["binding"]:
        raise VerificationError("Task10 binding differs from raw Git recomputation")

    receipt_bytes = Path(receipt_path).read_bytes()
    receipt = validate_test_receipt_bytes(receipt_bytes)
    if replay_receipt:
        receipt = replay_test_receipt(repo, receipt_bytes)
    if receipt["implementation_head"] != TASK9_FREEZE_COMMIT:
        raise VerificationError("Test Receipt implementation head drifted")
    source_digest = _stage_d_source_digest(repo, TASK9_FREEZE_TREE)
    if receipt["source_digest"] != source_digest:
        raise VerificationError("Test Receipt source digest differs from freeze tree")

    manifest = validate_source_manifest_bytes(Path(manifest_path).read_bytes())
    expected_manifest_fields = {
        "freeze_commit_oid": binding["freeze_commit_oid"],
        "freeze_tree_oid": binding["freeze_tree_oid"],
        "binding_digest": _sha256(binding_bytes),
        "source_digest": source_digest,
        "test_receipt_digest": receipt["digest"],
        "test_count": receipt["test_count"],
        "executed_count": receipt["executed_count"],
        "skip_count": receipt["skip_count"],
    }
    for field, expected in expected_manifest_fields.items():
        if manifest[field] != expected:
            raise VerificationError(f"source manifest {field} cross-binding drifted")
    return {
        "binding_verified": True,
        "source_manifest_verified": True,
        "test_receipt_verified": True,
    }


def push_gate_eligible(
    package: Mapping[str, object] | None,
    review: Mapping[str, object] | None,
) -> bool:
    if package is None or review is None:
        return False
    return (
        package.get("binding_verified") is True
        and package.get("source_manifest_verified") is True
        and package.get("test_receipt_verified") is True
        and review.get("verdict") == "PASS"
        and review.get("eligible_to_request_separate_push_authorization") is True
    )


def _write_output(path: Path, payload: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _generate(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    clean = clean_checkout_observations(repo, args.freeze_commit)
    result = recompute_freeze(
        repo,
        freeze_commit=args.freeze_commit,
        freeze_tree=args.freeze_tree,
        scope_base_commit=args.scope_base_commit,
        scope_base_tree=args.scope_base_tree,
        reviewed_baseline_commit=args.baseline_commit,
        reviewed_baseline_tree=args.baseline_tree,
    )
    binding_bytes = canonical_json_bytes(result["binding"])
    receipt_bytes = emit_test_receipt(repo, freeze_commit=args.freeze_commit)
    manifest_bytes = build_source_manifest(
        binding_bytes=binding_bytes,
        receipt_bytes=receipt_bytes,
        clean_checkout=clean,
    )
    _write_output(args.binding_out, binding_bytes)
    _write_output(args.receipt_out, receipt_bytes)
    _write_output(args.manifest_out, manifest_bytes)
    summary = {
        "binding_digest": _sha256(binding_bytes),
        "manifest_digest": json.loads(manifest_bytes)["digest"],
        "receipt_digest": json.loads(receipt_bytes)["digest"],
        "test_count": json.loads(receipt_bytes)["test_count"],
        "executed_count": json.loads(receipt_bytes)["executed_count"],
        "skip_count": json.loads(receipt_bytes)["skip_count"],
    }
    print(canonical_json_bytes(summary).decode("utf-8"))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    generate = subparsers.add_parser("generate")
    generate.add_argument("--repo", required=True)
    generate.add_argument("--freeze-commit", default=TASK9_FREEZE_COMMIT)
    generate.add_argument("--freeze-tree", default=TASK9_FREEZE_TREE)
    generate.add_argument("--scope-base-commit", default=TASK9_SCOPE_BASE_COMMIT)
    generate.add_argument("--scope-base-tree", default=TASK9_SCOPE_BASE_TREE)
    generate.add_argument("--baseline-commit", default=TASK8_8_BASELINE_COMMIT)
    generate.add_argument("--baseline-tree", default=TASK8_8_BASELINE_TREE)
    generate.add_argument("--binding-out", type=Path, required=True)
    generate.add_argument("--receipt-out", type=Path, required=True)
    generate.add_argument("--manifest-out", type=Path, required=True)
    generate.set_defaults(handler=_generate)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return int(args.handler(args))
    except VerificationError as error:
        print(f"verification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
