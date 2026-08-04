"""Machine-generated Stage-D test receipt contract."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Mapping


TEST_COMMAND = (
    "python3",
    "-m",
    "unittest",
    "discover",
    "-s",
    "tools/ghb_phase1b/tests",
    "-t",
    ".",
)


class TestReceiptError(ValueError):
    pass


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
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
    if value["record_type"] != "stage-d-test-receipt-v1" or value["schema_version"] != 1:
        raise TestReceiptError("test receipt type or version is invalid")
    if not isinstance(value["implementation_head"], str) or not _COMMIT.fullmatch(value["implementation_head"]):
        raise TestReceiptError("test receipt implementation head is invalid")
    if expected_implementation_head is not None and value["implementation_head"] != expected_implementation_head:
        raise TestReceiptError("test receipt implementation head drifted")
    for field in ("source_digest", "stdout_digest", "stderr_digest", "digest"):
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
    if expected_test_count is not None and value["test_count"] != expected_test_count:
        raise TestReceiptError("test receipt test_count drifted")
    body = {key: item for key, item in value.items() if key != "digest"}
    if canonical_test_receipt_digest(body) != value["digest"]:
        raise TestReceiptError("test receipt digest is invalid")
    return dict(value)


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
        process = subprocess.run(
            [sys.executable, *TEST_COMMAND[1:]],
            cwd=root,
            env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "."},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=False,
            check=False,
        )
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise TestReceiptError("cannot generate test receipt") from error
    combined = process.stdout + process.stderr
    match = re.search(rb"Ran (\d+) tests? in", combined)
    if process.returncode != 0 or match is None:
        raise TestReceiptError("Stage-D test command did not produce a passing count")
    body: dict[str, object] = {
        "record_type": "stage-d-test-receipt-v1",
        "schema_version": 1,
        "implementation_head": commit,
        "source_digest": source_digest,
        "command": list(TEST_COMMAND),
        "exit_code": process.returncode,
        "status": "passed",
        "test_count": int(match.group(1)),
        "stdout_digest": "sha256:" + hashlib.sha256(process.stdout).hexdigest(),
        "stderr_digest": "sha256:" + hashlib.sha256(process.stderr).hexdigest(),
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
]
