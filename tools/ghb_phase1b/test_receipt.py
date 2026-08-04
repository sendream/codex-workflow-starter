"""Machine-generated Stage-D test receipt contract."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import platform
from pathlib import Path
from typing import Mapping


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


class TestReceiptError(ValueError):
    pass


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_DURATION = re.compile(rb"(Ran \d+ tests? in )\d+(?:\.\d+)?s")
_FIELDS = frozenset(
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


def _canonical_bytes(value: Mapping[str, object]) -> bytes:
    try:
        return json.dumps(
            dict(value), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise TestReceiptError("test receipt is not canonical JSON") from error


def canonical_test_receipt_digest(value: Mapping[str, object]) -> str:
    if "digest" in value:
        raise TestReceiptError("test receipt digest input must omit digest")
    return "sha256:" + hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _stable_stream_digest(value: bytes) -> str:
    """Hash test output after removing the nondeterministic runtime duration."""

    if not isinstance(value, bytes):
        raise TestReceiptError("test output must be bytes")
    normalized = _DURATION.sub(rb"\1<DURATION>", value)
    return "sha256:" + hashlib.sha256(normalized).hexdigest()


def validate_test_receipt(
    value: object,
    *,
    expected_implementation_head: str | None = None,
    expected_source_digest: str | None = None,
    expected_test_count: int | None = None,
) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise TestReceiptError("test receipt must be an object")
    if set(value) != _FIELDS:
        raise TestReceiptError("test receipt fields are not closed")
    if value["record_type"] != "stage-d-test-receipt-v2" or value["schema_version"] != 2:
        raise TestReceiptError("test receipt type or version is invalid")
    if not isinstance(value["implementation_head"], str) or not _COMMIT.fullmatch(value["implementation_head"]):
        raise TestReceiptError("test receipt implementation head is invalid")
    if expected_implementation_head is not None and value["implementation_head"] != expected_implementation_head:
        raise TestReceiptError("test receipt implementation head drifted")
    for field in ("source_digest", "stdout_digest", "stderr_digest", "digest"):
        if not isinstance(value[field], str) or not _DIGEST.fullmatch(value[field]):
            raise TestReceiptError(f"test receipt {field} is invalid")
    if not isinstance(value["runner_path"], str) or not Path(value["runner_path"]).is_absolute():
        raise TestReceiptError("test receipt runner path is invalid")
    for field in ("runner_digest", "test_tree_digest", "environment_digest"):
        if not isinstance(value[field], str) or not _DIGEST.fullmatch(value[field]):
            raise TestReceiptError(f"test receipt {field} is invalid")
    if expected_source_digest is not None and value["source_digest"] != expected_source_digest:
        raise TestReceiptError("test receipt source digest drifted")
    if value["command"] != list(TEST_COMMAND):
        raise TestReceiptError("test receipt command drifted")
    if value["exit_code"] != 0 or value["status"] != "passed":
        raise TestReceiptError("test receipt does not record a passing command")
    if type(value["test_count"]) is not int or value["test_count"] < 1:
        raise TestReceiptError("test receipt test_count is invalid")
    if type(value["executed_count"]) is not int or value["executed_count"] < 0:
        raise TestReceiptError("test receipt executed_count is invalid")
    if type(value["skip_count"]) is not int or value["skip_count"] < 0:
        raise TestReceiptError("test receipt skip_count is invalid")
    if value["executed_count"] + value["skip_count"] != value["test_count"]:
        raise TestReceiptError("test receipt execution counts are inconsistent")
    if (
        not isinstance(value["skip_reasons"], list)
        or any(type(item) is not str or not item for item in value["skip_reasons"])
        or len(value["skip_reasons"]) != value["skip_count"]
        or value["skip_reasons"] != sorted(value["skip_reasons"])
    ):
        raise TestReceiptError("test receipt skip reasons are invalid")
    if expected_test_count is not None and value["test_count"] != expected_test_count:
        raise TestReceiptError("test receipt test_count drifted")
    body = {key: item for key, item in value.items() if key != "digest"}
    if canonical_test_receipt_digest(body) != value["digest"]:
        raise TestReceiptError("test receipt digest is invalid")
    return dict(value)


def _test_tree_digest(root: Path) -> str:
    base = Path(root) / "tools" / "ghb_phase1b" / "tests"
    entries: list[tuple[str, bytes]] = []
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.suffix not in {".py", ".json"}:
            continue
        relative = path.relative_to(root).as_posix()
        entries.append((relative, path.read_bytes()))
    if not entries:
        raise TestReceiptError("test tree is empty")
    digest = hashlib.sha256()
    for relative, payload in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _runner_digest() -> str:
    try:
        payload = Path(sys.executable).read_bytes()
    except OSError as error:
        raise TestReceiptError("cannot read test runner") from error
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _test_environment(root: Path) -> dict[str, str]:
    return {
        # The receipt must be replayable from a different clean-clone path.
        # Runtime paths are fixed below; the repository-specific absolute path
        # is deliberately not part of the semantic environment contract.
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


def _environment_digest(root: Path) -> str:
    return canonical_test_receipt_digest({"environment": _test_environment(root)})


def _run_frozen_tests(
    root: Path,
) -> tuple[subprocess.CompletedProcess[bytes], int, int, list[str]]:
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str((Path(root) / ".test-home").resolve()),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": ".",
        "PYTHONHASHSEED": "0",
        "LANG": "C",
        "LC_ALL": "C",
    }
    try:
        process = subprocess.run(
            [sys.executable, *TEST_COMMAND[1:]],
            cwd=root,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=False,
            check=False,
        )
    except OSError as error:
        raise TestReceiptError("cannot run Stage-D test command") from error
    output = process.stdout + process.stderr
    match = re.search(rb"Ran (\d+) tests? in", output)
    if match is None:
        raise TestReceiptError("Stage-D test command did not produce a test count")
    discovered = int(match.group(1))
    reasons = sorted(
        item.decode("utf-8", "replace")
        for item in re.findall(rb"\.\.\. skipped '([^']+)'", output)
    )
    skip_count = len(reasons)
    executed = discovered - skip_count
    if executed < 0:
        raise TestReceiptError("Stage-D test command reported invalid skip count")
    return process, discovered, executed, reasons


def _source_closure_is_unchanged(root: Path, implementation_head: str, current_head: str) -> bool:
    """Allow unrelated root-document commits after the runtime snapshot.

    The receipt remains bound to the recorded Stage-D implementation commit;
    the current checkout may add documentation/state files, but it may not
    change the implementation path.  The working-tree source digest is checked
    separately by the caller.
    """

    ancestor = subprocess.run(
        [
            "git", "-C", str(root), "merge-base", "--is-ancestor",
            implementation_head, current_head,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if ancestor.returncode != 0:
        return False
    source_diff = subprocess.run(
        [
            "git", "-C", str(root), "diff", "--quiet",
            f"{implementation_head}..{current_head}", "--", "tools/ghb_phase1b",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    return source_diff.returncode == 0


def validate_test_receipt_against_root(value: object, root: Path) -> dict[str, object]:
    """Re-run the frozen command and compare machine-observed facts."""

    root = Path(root).resolve()
    checked = validate_test_receipt(value)
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        from .frozen_inputs import stage_d_source_digest

        source_digest = stage_d_source_digest(root)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise TestReceiptError("cannot resolve source-bound test facts") from error
    if checked["implementation_head"] != commit and not _source_closure_is_unchanged(
        root, str(checked["implementation_head"]), commit
    ):
        raise TestReceiptError("test receipt implementation head drifted")
    if checked["source_digest"] != source_digest:
        raise TestReceiptError("test receipt source digest drifted")
    if checked["runner_path"] != str(Path(sys.executable).resolve()):
        raise TestReceiptError("test receipt runner path drifted")
    if checked["runner_digest"] != _runner_digest():
        raise TestReceiptError("test receipt runner digest drifted")
    if checked["test_tree_digest"] != _test_tree_digest(root):
        raise TestReceiptError("test receipt test tree drifted")
    if checked["environment_digest"] != _environment_digest(root):
        raise TestReceiptError("test receipt environment drifted")
    process, count, executed_count, skip_reasons = _run_frozen_tests(root)
    if process.returncode != 0 or checked["exit_code"] != 0 or checked["status"] != "passed":
        raise TestReceiptError("replayed Stage-D test command did not pass")
    if checked["test_count"] != count:
        raise TestReceiptError("replayed Stage-D test count drifted")
    if checked["executed_count"] != executed_count:
        raise TestReceiptError("replayed Stage-D executed count drifted")
    if checked["skip_count"] != len(skip_reasons) or checked["skip_reasons"] != skip_reasons:
        raise TestReceiptError("replayed Stage-D skip evidence drifted")
    if checked["stdout_digest"] != _stable_stream_digest(process.stdout):
        raise TestReceiptError("replayed Stage-D stdout drifted")
    if checked["stderr_digest"] != _stable_stream_digest(process.stderr):
        raise TestReceiptError("replayed Stage-D stderr drifted")
    return checked


def emit_test_receipt(root: Path, output: Path) -> dict[str, object]:
    """Run the frozen Stage-D test command and write a closed receipt."""

    root = Path(root).resolve()
    output = Path(output).resolve()
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        from .frozen_inputs import stage_d_source_digest

        source_digest = stage_d_source_digest(root)
        process, count, executed_count, skip_reasons = _run_frozen_tests(root)
    except (OSError, subprocess.CalledProcessError, ValueError, TestReceiptError) as error:
        raise TestReceiptError("cannot generate test receipt") from error
    if process.returncode != 0:
        raise TestReceiptError("Stage-D test command did not produce a passing count")
    body: dict[str, object] = {
        "record_type": "stage-d-test-receipt-v2",
        "schema_version": 2,
        "implementation_head": commit,
        "source_digest": source_digest,
        "command": list(TEST_COMMAND),
        "exit_code": process.returncode,
        "status": "passed",
        "test_count": count,
        "executed_count": executed_count,
        "skip_count": len(skip_reasons),
        "skip_reasons": skip_reasons,
        "runner_path": str(Path(sys.executable).resolve()),
        "runner_digest": _runner_digest(),
        "test_tree_digest": _test_tree_digest(root),
        "environment_digest": _environment_digest(root),
        "stdout_digest": _stable_stream_digest(process.stdout),
        "stderr_digest": _stable_stream_digest(process.stderr),
    }
    body["digest"] = canonical_test_receipt_digest(body)
    validate_test_receipt(body)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    return body


__all__ = [
    "TEST_COMMAND",
    "TestReceiptError",
    "canonical_test_receipt_digest",
    "emit_test_receipt",
    "validate_test_receipt",
    "validate_test_receipt_against_root",
    "_stable_stream_digest",
]
