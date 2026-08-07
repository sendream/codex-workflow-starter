#!/usr/bin/env python3

import hashlib
import json
import os
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Protocol


RUNTIME_COMMIT = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
SOURCE_ROOT = Path(f"/opt/ghb-stage-d/live-source/{RUNTIME_COMMIT}")
SOURCE_DIGEST = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
DEPLOYMENT_RECORD_DIGEST = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
BINDING_SET_DIGEST = "sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f"
EXACT_ARGV_DIGEST = "sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e"

RUNNER_TRACKED_PATH = "docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py"
VERIFIER_TRACKED_PATH = "docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py"
TEST_RECEIPT_TRACKED_PATH = "docs/evidence/20260805-ghb-stage-d-test-receipt.json"
EVIDENCE_PARENT = Path("/var/lib/ghb-stage-d/deployment-reviews")
EXPECTED_UID = 997
EXPECTED_GID = 988
EXPECTED_ENVIRONMENT = {
    "LC_ALL": "C.UTF-8",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONPATH": str(SOURCE_ROOT),
}

_SHA256_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")
_RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_UTC_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
_NETNS_PATTERN = re.compile(r"net:\[([0-9]+)\]\Z")
_ERROR_CODE_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
_MAX_REVIEW_BYTES = 1024 * 1024
_MAX_DEPLOYMENT_RECORD_BYTES = 4 * 1024 * 1024
_MAX_SOURCE_BYTES = 16 * 1024 * 1024
_MAX_CHILD_STREAM_BYTES = 16 * 1024 * 1024
_MAX_TRANSCRIPT_NODES = 100_000
_MAX_TRANSCRIPT_DEPTH = 128
_MAX_FD = 2_147_483_647
_CHILD_TOTAL_DEADLINE_SECONDS = 120
_CHILD_TERMINATION_CONFIRM_SECONDS = 5
_CHILD_PROCESS_GROUP_POLL_SECONDS = 0.01

_REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "verdict",
        "implementation_commit",
        "reviewed_sources",
        "frozen_boundary",
        "unresolved_findings",
    }
)
_REVIEWED_SOURCES_FIELDS = frozenset({"runner", "verifier"})
_REVIEWED_SOURCE_FIELDS = frozenset({"tracked_path", "digest"})
_FROZEN_BOUNDARY_FIELDS = frozenset(
    {
        "runtime_commit",
        "runtime_diff_status",
        "test_receipt_path",
        "test_receipt_diff_status",
    }
)
_DEPLOYMENT_TOP_LEVEL_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "status",
        "observed_at_utc",
        "generation",
        "runbook",
        "client_identity",
        "source",
        "runtime",
        "provider_home",
        "exact_argv",
        "exact_argv_digest",
        "exact_argv_digest_algorithm",
        "exact_argv_validation",
        "binding_set",
        "binding_set_digest",
        "binding_set_digest_algorithm",
        "host_runtime_validation",
        "state_roots",
        "future_single_use_paths",
        "completion_authority_probe",
        "gate_state",
    }
)
_SOURCE_FIELDS = frozenset(
    {
        "runtime_commit",
        "stage_d_source_digest",
        "path",
        "uid",
        "gid",
        "mode",
        "recursive_write_bits",
        "git_head",
        "git_status",
        "git_remote_count",
    }
)
_CLIENT_IDENTITY_FIELDS = frozenset({"uid", "gid", "supplementary_groups"})
_VERIFICATION_FIELDS = frozenset(
    {
        "record_type", "status", "runtime_commit", "source_digest",
        "deployment_record_digest", "binding_set_digest", "exact_argv_digest",
        "verifier_digest", "client_uids", "client_gids", "supplementary_groups",
        "no_new_privs", "capability_sets_zero", "network_namespace",
        "credential_file_hashed", "credential_semantics_inspected",
        "credential_content_emitted", "authority_probe_digest",
        "provider_invocation_by_verifier", "canary_invocation_by_verifier",
        "replay_target", "canary_target", "deployment_record_canary_status", "checks",
    }
)
_CHECK_FIELDS = frozenset({"check_id", "source_kind", "source_digest", "result"})
_CHECK_RESULT_FIELDS = (
    frozenset(
        {"runtime_commit", "source_digest", "binding_set_digest", "exact_argv_digest"}
    ),
    frozenset(
        {
            "uids", "gids", "groups", "capabilities", "no_new_privs", "cwd",
            "umask", "environment",
        }
    ),
    frozenset(
        {"netns_inode", "interfaces", "ipv4_external_routes", "ipv6_external_routes"}
    ),
    frozenset(
        {
            "device", "inode", "mode", "uid", "gid", "link_count", "size",
            "mtime_ns", "ctime_ns", "digest", "access_mode",
        }
    ),
    frozenset(
        {
            "record_type", "path", "runtime_commit", "git_head", "git_status",
            "git_remote_count", "stage_d_source_digest",
        }
    ),
    frozenset(
        {
            "record_type", "path", "uid", "gid", "mode", "allowed_files",
            "file_count", "total_bytes", "digest", "credential_file",
            "credential_file_hashed", "credential_semantics_inspected",
            "credential_content_emitted",
        }
    ),
    frozenset({"path", "device", "inode", "uid", "gid", "mode"}),
    frozenset(
        {
            "record_type", "authority_root", "authority_id", "algorithm", "key_id",
            "ledger_head", "ready", "append_only", "client_uid", "client_gid",
            "supplementary_groups", "authority_probe_digest",
        }
    ),
    frozenset({"parent_path", "target_name", "target"}),
    frozenset({"parent_path", "target_name", "target"}),
    frozenset(
        {
            "provider_invocation_by_verifier", "canary_invocation_by_verifier",
            "replay_target", "canary_target", "deployment_record_canary_status",
        }
    ),
)
_CREDENTIAL_FILE_FIELDS = frozenset(
    {"name", "uid", "gid", "mode", "link_count", "size", "digest"}
)


class _TranscriptInvalid(ValueError):
    pass


@dataclass(frozen=True)
class RunnerOutcome:
    evidence_path: Path
    sha256sums_digest: str
    child_returncode: int | None
    runner_error_code: str | None


@dataclass(frozen=True)
class _ChildExecutionResult:
    returncode: int | None
    child_completion: str
    child_process_group_termination: str
    runner_error_code: str | None


class RunnerError(ValueError):
    def __init__(self, code: str, *, outcome: RunnerOutcome | None = None):
        super().__init__(code)
        self.code = code
        self.outcome = outcome

    @property
    def evidence_path(self) -> Path | None:
        return None if self.outcome is None else self.outcome.evidence_path


class Executor(Protocol):
    def __call__(
        self,
        argv: Sequence[str],
        *,
        close_fds: bool,
        pass_fds: tuple[int, ...],
        stdin: int,
        stdout: BinaryIO,
        stderr: BinaryIO,
        cwd: str,
        env: dict[str, str],
        umask: int,
        check: bool,
    ) -> object: ...


@dataclass
class _ChildStreamBudget:
    maximum_bytes: int
    written_bytes: int = 0
    exceeded: bool = False


class _BoundedChildStream:
    def __init__(self, stream: BinaryIO, budget: _ChildStreamBudget):
        self._stream = stream
        self._budget = budget

    def write(self, data: bytes | bytearray | memoryview) -> int:
        view = memoryview(data).cast("B")
        requested = len(view)
        remaining = max(0, self._budget.maximum_bytes - self._budget.written_bytes)
        accepted = min(requested, remaining)
        offset = 0
        while offset < accepted:
            written = self._stream.write(view[offset:accepted])
            if written is None:
                written = 0
            if written <= 0:
                raise OSError("bounded-child-stream-write-failed")
            offset += written
            self._budget.written_bytes += written
        if requested > accepted:
            self._budget.exceeded = True
        return requested

    def flush(self) -> None:
        self._stream.flush()


def _process_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for_process_group_exit(process_group: int, deadline: float) -> bool:
    while _process_group_exists(process_group):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(_CHILD_PROCESS_GROUP_POLL_SECONDS, remaining))
    return True


def _terminate_child_process_group(
    process: subprocess.Popen[bytes],
    *,
    returncode: int | None,
    child_completion: str,
    runner_error_code: str,
) -> _ChildExecutionResult:
    process_group = process.pid
    termination_deadline = time.monotonic() + _CHILD_TERMINATION_CONFIRM_SECONDS
    pending_base_exception: BaseException | None = None

    def remember_base_exception(error: BaseException) -> None:
        nonlocal pending_base_exception
        if not isinstance(error, Exception) and pending_base_exception is None:
            pending_base_exception = error

    try:
        os.killpg(process_group, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except BaseException as error:
        remember_base_exception(error)
        try:
            process.kill()
        except BaseException as kill_error:
            remember_base_exception(kill_error)

    if returncode is None:
        try:
            returncode = process.wait(
                timeout=max(0.0, termination_deadline - time.monotonic())
            )
        except BaseException as error:
            remember_base_exception(error)
            try:
                returncode = process.poll()
            except BaseException as poll_error:
                remember_base_exception(poll_error)
                returncode = None

    process_group_terminated = False
    if type(returncode) is int:
        try:
            process_group_terminated = _wait_for_process_group_exit(
                process_group, termination_deadline
            )
        except BaseException as error:
            remember_base_exception(error)
            process_group_terminated = False
    if not process_group_terminated:
        return _ChildExecutionResult(
            returncode=returncode,
            child_completion=child_completion,
            child_process_group_termination="failed",
            runner_error_code="child-process-group-termination-failed",
        )
    if pending_base_exception is not None:
        raise pending_base_exception
    return _ChildExecutionResult(
        returncode=returncode,
        child_completion=child_completion,
        child_process_group_termination="confirmed",
        runner_error_code=runner_error_code,
    )


def _execute_child_with_deadline(
    argv: Sequence[str],
    *,
    close_fds: bool,
    pass_fds: tuple[int, ...],
    stdin: int,
    stdout: BinaryIO,
    stderr: BinaryIO,
    cwd: str,
    env: dict[str, str],
    umask: int,
    check: bool,
) -> _ChildExecutionResult:
    if check is not False:
        raise ValueError("check-must-be-false")
    total_deadline = time.monotonic() + _CHILD_TOTAL_DEADLINE_SECONDS
    executor_output_budget = _ChildStreamBudget(_MAX_CHILD_STREAM_BYTES)
    executor_stdout = _BoundedChildStream(stdout, executor_output_budget)
    executor_stderr = _BoundedChildStream(stderr, executor_output_budget)
    process = subprocess.Popen(
        argv,
        close_fds=close_fds,
        pass_fds=pass_fds,
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        env=env,
        umask=umask,
        start_new_session=True,
    )
    process_group = process.pid
    returncode: int | None = None
    if process.stdout is None or process.stderr is None:
        outcome = _terminate_child_process_group(
            process,
            returncode=None,
            child_completion="supervisor-error",
            runner_error_code="child-supervision-failed",
        )
        if outcome.runner_error_code == "child-process-group-termination-failed":
            raise RunnerError("child-process-group-termination-failed")
        return outcome
    stream_selector = selectors.DefaultSelector()
    try:
        for source, sink in (
            (process.stdout, executor_stdout),
            (process.stderr, executor_stderr),
        ):
            os.set_blocking(source.fileno(), False)
            stream_selector.register(source, selectors.EVENT_READ, sink)
        while stream_selector.get_map():
            remaining = total_deadline - time.monotonic()
            if remaining <= 0:
                return _terminate_child_process_group(
                    process,
                    returncode=returncode,
                    child_completion="deadline-exceeded",
                    runner_error_code="child-deadline-exceeded",
                )
            for key, _mask in stream_selector.select(timeout=min(0.05, remaining)):
                try:
                    chunk = os.read(key.fileobj.fileno(), 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    stream_selector.unregister(key.fileobj)
                    continue
                key.data.write(chunk)
                key.data.flush()
                if executor_output_budget.exceeded:
                    return _terminate_child_process_group(
                        process,
                        returncode=process.poll(),
                        child_completion="output-limit-exceeded",
                        runner_error_code="child-output-too-large",
                    )
            if returncode is None:
                try:
                    returncode = process.wait(timeout=0)
                except subprocess.TimeoutExpired:
                    pass
        if returncode is None:
            try:
                returncode = process.wait(
                    timeout=max(0.0, total_deadline - time.monotonic())
                )
            except subprocess.TimeoutExpired:
                return _terminate_child_process_group(
                    process,
                    returncode=None,
                    child_completion="deadline-exceeded",
                    runner_error_code="child-deadline-exceeded",
                )
        if _wait_for_process_group_exit(process_group, total_deadline):
            return _ChildExecutionResult(
                returncode=returncode,
                child_completion="exited",
                child_process_group_termination="not-required",
                runner_error_code=None,
            )
        return _terminate_child_process_group(
            process,
            returncode=returncode,
            child_completion="deadline-exceeded",
            runner_error_code="child-deadline-exceeded",
        )
    except BaseException as error:
        outcome = _terminate_child_process_group(
            process,
            returncode=returncode,
            child_completion="supervisor-error",
            runner_error_code="child-supervision-failed",
        )
        if outcome.runner_error_code == "child-process-group-termination-failed":
            raise RunnerError("child-process-group-termination-failed") from error
        if isinstance(error, Exception):
            return outcome
        raise
    finally:
        stream_selector.close()
        process.stdout.close()
        process.stderr.close()


@dataclass(frozen=True)
class RunnerConfig:
    source_review_path: Path
    deployment_record_path: Path
    expected_implementation_commit: str
    runner_path: Path = Path(os.path.abspath(__file__))
    verifier_path: Path = Path(os.path.abspath(__file__)).with_name(
        "20260806-ghb-stage-d-e2-private-state-verifier.py"
    )
    evidence_parent: Path = EVIDENCE_PARENT
    run_id: str | None = None
    started_at_utc: str | None = None
    parent_netns_path: Path = Path("/proc/self/ns/net")
    expected_deployment_record_digest: str = DEPLOYMENT_RECORD_DIGEST
    expected_parent_mode: int = 0o755


@dataclass(frozen=True)
class _HeldSource:
    label: str
    path: Path
    fd: int
    before: dict[str, object]
    data: bytes
    digest: str
    require_read_only_source: bool


def _root_uid() -> int:
    return 0


def _root_gid() -> int:
    return 0


def canonical_json_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _require_exact_fields(value: object, expected: frozenset[str], code: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != expected:
        raise RunnerError(code)
    return value


def _duplicate_rejecting_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise RunnerError("json-duplicate-key")
        result[key] = value
    return result


def _parse_json_object(data: bytes, *, canonical: bool, code: str) -> dict[str, object]:
    try:
        value = json.loads(data, object_pairs_hook=_duplicate_rejecting_object)
    except RunnerError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise RunnerError(code) from error
    if not isinstance(value, dict):
        raise RunnerError(code)
    if canonical:
        try:
            observed_canonical = canonical_json_bytes(value)
        except (TypeError, ValueError) as error:
            raise RunnerError(code) from error
        if observed_canonical != data:
            raise RunnerError("review-record-not-canonical")
    return value


def _transcript_mapping(value: object, fields: frozenset[str] | None = None) -> dict[str, object]:
    if type(value) is not dict or (fields is not None and frozenset(value) != fields):
        raise _TranscriptInvalid
    return value


def _transcript_sha256(value: object) -> None:
    if type(value) is not str or _SHA256_PATTERN.fullmatch(value) is None:
        raise _TranscriptInvalid


def _transcript_integer(value: object, *, minimum: int) -> None:
    if type(value) is not int or value < minimum:
        raise _TranscriptInvalid


def _transcript_exact(value: object, expected: object) -> None:
    if type(value) is not type(expected):
        raise _TranscriptInvalid
    if type(expected) is dict:
        observed_mapping = _transcript_mapping(value, frozenset(expected))
        for key, expected_item in expected.items():
            _transcript_exact(observed_mapping[key], expected_item)
    elif type(expected) is list:
        if len(value) != len(expected):
            raise _TranscriptInvalid
        for observed_item, expected_item in zip(value, expected):
            _transcript_exact(observed_item, expected_item)
    elif value != expected:
        raise _TranscriptInvalid


def _parse_transcript_line(data: bytes) -> dict[str, object]:
    if not data.endswith(b"\n") or b"\n" in data[:-1]:
        raise _TranscriptInvalid
    body = data[:-1]
    try:
        value = json.loads(body, object_pairs_hook=_duplicate_rejecting_object)
        if type(value) is not dict or canonical_json_bytes(value) != body:
            raise _TranscriptInvalid
    except (
        RunnerError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
        TypeError,
        ValueError,
    ) as error:
        raise _TranscriptInvalid from error
    return value


def _forbidden_transcript_key(value: object) -> bool:
    allowed_category_keys_by_path = {
        (): frozenset(
            {
                "provider_invocation_by_verifier",
                "canary_invocation_by_verifier",
                "replay_target",
                "canary_target",
                "deployment_record_canary_status",
                "credential_file_hashed",
                "credential_semantics_inspected",
                "credential_content_emitted",
            }
        ),
        ("checks", 5, "result"): frozenset(
            {
                "credential_file",
                "credential_file_hashed",
                "credential_semantics_inspected",
                "credential_content_emitted",
            }
        ),
        ("checks", 10, "result"): frozenset(
            {
                "provider_invocation_by_verifier",
                "canary_invocation_by_verifier",
                "replay_target",
                "canary_target",
                "deployment_record_canary_status",
            }
        ),
    }
    forbidden_fragments = (
        "provider", "canary", "replay", "m0", "attestation", "phase1b", "token",
        "secret", "password", "credential", "api_key", "apikey",
        "authorization", "bearer",
    )
    stack: list[tuple[object, tuple[object, ...], int]] = [(value, (), 0)]
    visited = 0
    while stack:
        current, path, depth = stack.pop()
        visited += 1
        if visited > _MAX_TRANSCRIPT_NODES or depth > _MAX_TRANSCRIPT_DEPTH:
            return True
        if type(current) is dict:
            if len(current) > _MAX_TRANSCRIPT_NODES - visited - len(stack):
                return True
            for key, item in current.items():
                normalized = key.casefold()
                allowed_here = allowed_category_keys_by_path.get(path, frozenset())
                if key not in allowed_here and any(
                    fragment in normalized for fragment in forbidden_fragments
                ):
                    return True
                stack.append((item, (*path, key), depth + 1))
        elif type(current) is list:
            if len(current) > _MAX_TRANSCRIPT_NODES - visited - len(stack):
                return True
            stack.extend(
                (item, (*path, index), depth + 1)
                for index, item in enumerate(current)
            )
    return False


def _validate_success_transcript(
    value: dict[str, object],
    *,
    binding: dict[str, object],
    deployment_record: dict[str, object],
    verifier_source_fact: dict[str, object],
) -> None:
    if type(value) is not dict or _forbidden_transcript_key(value):
        raise _TranscriptInvalid
    value = _transcript_mapping(value, _VERIFICATION_FIELDS)
    expected_credentials = {
        "credential_file_hashed": True,
        "credential_semantics_inspected": False,
        "credential_content_emitted": False,
    }
    expected_claims = {
        "provider_invocation_by_verifier": "not-invoked",
        "canary_invocation_by_verifier": "not-invoked",
        "replay_target": "absent",
        "canary_target": "absent",
        "deployment_record_canary_status": "blocked",
    }
    expected_top_level = {
        "record_type": "stage-d-private-deployment-verification-v1",
        "status": "pass",
        "runtime_commit": binding["runtime_commit"],
        "source_digest": binding["source_digest"],
        "deployment_record_digest": binding["deployment_record_digest"],
        "binding_set_digest": binding["binding_set_digest"],
        "exact_argv_digest": binding["exact_argv_digest"],
        "verifier_digest": binding["verifier_digest"],
        "client_uids": [binding["expected_uid"]] * 4,
        "client_gids": [binding["expected_gid"]] * 4,
        "supplementary_groups": [],
        "no_new_privs": True,
        "capability_sets_zero": True,
        "network_namespace": "isolated-no-external-route",
        **expected_credentials,
        **expected_claims,
    }
    for field, expected in expected_top_level.items():
        _transcript_exact(value[field], expected)
    _transcript_sha256(value["authority_probe_digest"])

    check_contract = (
        ("input-deployment-binding", "deployment-record-bytes"),
        ("process-contract", "proc-self-status-and-process-state"),
        ("network-namespace", "proc-self-network-namespace"),
        ("verifier-binding", "inherited-verifier-bytes"),
        ("deployed-source", "deployed-source-git-and-source-bytes"),
        ("provider-home", "provider-home-descriptor-scan"),
        ("termination-root", "termination-root-descriptor-scan"),
        ("authority-probe", "authority-closed-projection"),
        ("replay-target", "replay-target-descriptor-absence"),
        ("canary-target", "canary-target-descriptor-absence"),
        ("claim-boundary", "verifier-claim-projection"),
    )
    checks = value["checks"]
    if type(checks) is not list or len(checks) != len(check_contract):
        raise _TranscriptInvalid
    for index, (observed, (check_id, source_kind)) in enumerate(
        zip(checks, check_contract)
    ):
        check = _transcript_mapping(observed, _CHECK_FIELDS)
        if check["check_id"] != check_id or check["source_kind"] != source_kind:
            raise _TranscriptInvalid
        _transcript_sha256(check["source_digest"])
        _transcript_mapping(check["result"], _CHECK_RESULT_FIELDS[index])

    _transcript_exact(
        checks[0]["result"],
        {
            "runtime_commit": binding["runtime_commit"],
            "source_digest": binding["source_digest"],
            "binding_set_digest": binding["binding_set_digest"],
            "exact_argv_digest": binding["exact_argv_digest"],
        },
    )
    _transcript_exact(
        checks[1]["result"],
        {
            "uids": [binding["expected_uid"]] * 4,
            "gids": [binding["expected_gid"]] * 4,
            "groups": [],
            "capabilities": {
                "CapInh": 0,
                "CapPrm": 0,
                "CapEff": 0,
                "CapBnd": 0,
                "CapAmb": 0,
            },
            "no_new_privs": 1,
            "cwd": "/",
            "umask": "0077",
            "environment": binding["expected_environment"],
        },
    )

    network_result = checks[2]["result"]
    _transcript_integer(network_result["netns_inode"], minimum=1)
    if network_result["netns_inode"] == binding["parent_netns_inode"]:
        raise _TranscriptInvalid
    for field, expected in (
        ("interfaces", ["lo"]),
        ("ipv4_external_routes", []),
        ("ipv6_external_routes", []),
    ):
        _transcript_exact(network_result[field], expected)

    expected_verifier_result = {
        **verifier_source_fact,
        "digest": binding["verifier_digest"],
        "access_mode": "read-only",
    }
    _transcript_exact(checks[3]["result"], expected_verifier_result)

    source = deployment_record["source"]
    _transcript_exact(
        checks[4]["result"],
        {
            "record_type": "stage-d-deployed-source-verification-v1",
            "path": source["path"],
            "runtime_commit": source["runtime_commit"],
            "git_head": source["git_head"],
            "git_status": source["git_status"],
            "git_remote_count": source["git_remote_count"],
            "stage_d_source_digest": source["stage_d_source_digest"],
        },
    )

    provider = deployment_record["provider_home"]
    provider_result = checks[5]["result"]
    for field, expected in {
        "record_type": "stage-d-provider-home-verification-v1",
        "path": provider["path"],
        "uid": provider["uid"],
        "gid": provider["gid"],
        "mode": provider["mode"],
        "allowed_files": provider["allowed_files"],
        "file_count": provider["file_count"],
        "total_bytes": provider["total_bytes"],
        "digest": provider["digest"],
        **expected_credentials,
    }.items():
        _transcript_exact(provider_result[field], expected)
    credential_file = _transcript_mapping(
        provider_result["credential_file"], _CREDENTIAL_FILE_FIELDS
    )
    for field, expected in {
        "name": provider["allowed_files"][0],
        "uid": provider["uid"],
        "gid": provider["gid"],
        "mode": "0600",
        "link_count": 1,
        "size": provider["total_bytes"],
    }.items():
        _transcript_exact(credential_file[field], expected)
    _transcript_sha256(credential_file["digest"])
    provider_digest = hashlib.sha256()
    try:
        for item in (
            credential_file["name"],
            credential_file["digest"],
            str(credential_file["size"]),
        ):
            provider_digest.update(item.encode("ascii"))
            provider_digest.update(b"\0")
    except (AttributeError, UnicodeEncodeError):
        raise _TranscriptInvalid
    expected_provider_digest = "sha256:" + provider_digest.hexdigest()
    if (
        provider_result["digest"] != expected_provider_digest
        or provider["digest"] != expected_provider_digest
    ):
        raise _TranscriptInvalid

    termination = deployment_record["state_roots"]["termination_root"]
    termination_result = checks[6]["result"]
    for field in ("path", "uid", "gid", "mode"):
        _transcript_exact(termination_result[field], termination[field])
    _transcript_integer(termination_result["device"], minimum=0)
    _transcript_integer(termination_result["inode"], minimum=1)

    authority_contract = deployment_record["completion_authority_probe"]
    authority_result = checks[7]["result"]
    for field, expected in {
        "record_type": "stage-d-private-authority-probe-v1",
        "authority_root": authority_contract["authority_root"],
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "ready": True,
        "append_only": True,
        "client_uid": authority_contract["client_uid"],
        "client_gid": authority_contract["client_gid"],
        "supplementary_groups": authority_contract["supplementary_groups"],
    }.items():
        _transcript_exact(authority_result[field], expected)
    for field in ("key_id", "ledger_head", "authority_probe_digest"):
        _transcript_sha256(authority_result[field])
    authority_projection = {
        "record_type": "stage-d-private-authority-probe-v1",
        "status": "pass",
        "authority_root": authority_result["authority_root"],
        "authority_id": authority_result["authority_id"],
        "algorithm": authority_result["algorithm"],
        "key_id": authority_result["key_id"],
        "ledger_head": authority_result["ledger_head"],
        "ready": authority_result["ready"],
        "append_only": authority_result["append_only"],
        "client_uid": authority_result["client_uid"],
        "client_gid": authority_result["client_gid"],
        "supplementary_groups": authority_result["supplementary_groups"],
        "provider_calls": 0,
    }
    if authority_result["authority_probe_digest"] != sha256_digest(
        canonical_json_bytes(authority_projection)
    ):
        raise _TranscriptInvalid

    state_roots = deployment_record["state_roots"]
    future_paths = deployment_record["future_single_use_paths"]
    _transcript_exact(
        checks[8]["result"],
        {
            "parent_path": state_roots["replay_root"]["path"],
            "target_name": Path(future_paths["replay_registry_path"]).name,
            "target": "absent",
        },
    )
    _transcript_exact(
        checks[9]["result"],
        {
            "parent_path": state_roots["canary_parent"]["path"],
            "target_name": Path(future_paths["canary_root"]).name,
            "target": "absent",
        },
    )
    _transcript_exact(checks[10]["result"], expected_claims)

    expected_source_digests = {
        0: binding["deployment_record_digest"],
        1: sha256_digest(canonical_json_bytes(checks[1]["result"])),
        2: sha256_digest(canonical_json_bytes(checks[2]["result"])),
        3: binding["verifier_digest"],
        4: binding["source_digest"],
        5: provider["digest"],
        6: sha256_digest(canonical_json_bytes(checks[6]["result"])),
        7: authority_result["authority_probe_digest"],
        8: sha256_digest(canonical_json_bytes(checks[8]["result"])),
        9: sha256_digest(canonical_json_bytes(checks[9]["result"])),
        10: sha256_digest(canonical_json_bytes(checks[10]["result"])),
    }
    for index, expected in expected_source_digests.items():
        _transcript_exact(checks[index]["source_digest"], expected)
    if value["authority_probe_digest"] != authority_result["authority_probe_digest"]:
        raise _TranscriptInvalid


def _validate_transcript(
    *,
    stdout_bytes: bytes,
    stderr_bytes: bytes,
    returncode: int,
    binding: dict[str, object],
    deployment_record: dict[str, object],
    verifier_source_fact: dict[str, object],
) -> tuple[str, str | None]:
    if returncode == 0:
        if stderr_bytes != b"":
            raise _TranscriptInvalid
        value = _parse_transcript_line(stdout_bytes)
        _validate_success_transcript(
            value,
            binding=binding,
            deployment_record=deployment_record,
            verifier_source_fact=verifier_source_fact,
        )
        return "success", None
    if stdout_bytes != b"":
        raise _TranscriptInvalid
    value = _transcript_mapping(_parse_transcript_line(stderr_bytes), frozenset({"error"}))
    error_code = value["error"]
    if type(error_code) is not str or _ERROR_CODE_PATTERN.fullmatch(error_code) is None:
        raise _TranscriptInvalid
    return "failure", error_code


def _read_fd(fd: int, maximum_bytes: int) -> bytes:
    chunks: list[bytes] = []
    offset = 0
    while True:
        chunk = os.pread(fd, min(65536, maximum_bytes + 1 - offset), offset)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)
        offset += len(chunk)
        if offset > maximum_bytes:
            raise RunnerError("held-file-too-large")


def _stat_fact(observed: os.stat_result) -> dict[str, object]:
    return {
        "device": observed.st_dev,
        "inode": observed.st_ino,
        "mode": f"{stat.S_IMODE(observed.st_mode):04o}",
        "uid": observed.st_uid,
        "gid": observed.st_gid,
        "link_count": observed.st_nlink,
        "size": observed.st_size,
        "mtime_ns": observed.st_mtime_ns,
        "ctime_ns": observed.st_ctime_ns,
    }


def _open_absolute_nofollow(
    path: Path,
    *,
    expected_uid: int,
    expected_gid: int,
    require_read_only_source: bool,
) -> int:
    if not path.is_absolute() or any(part in ("", ".", "..") for part in path.parts[1:]):
        raise RunnerError("reviewed-source-path-invalid")
    flags = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
    directory_flags = flags | os.O_DIRECTORY
    current_fd = os.open("/", directory_flags)
    try:
        for component in path.parts[1:-1]:
            next_fd = os.open(component, directory_flags, dir_fd=current_fd)
            os.close(current_fd)
            current_fd = next_fd
        result = os.open(path.name, flags, dir_fd=current_fd)
    except OSError as error:
        raise RunnerError("reviewed-source-open-failed") from error
    finally:
        os.close(current_fd)
    observed = os.fstat(result)
    if not stat.S_ISREG(observed.st_mode):
        os.close(result)
        raise RunnerError("reviewed-source-not-regular")
    if observed.st_nlink != 1:
        os.close(result)
        raise RunnerError("reviewed-source-link-count")
    if (observed.st_uid, observed.st_gid) != (expected_uid, expected_gid):
        os.close(result)
        raise RunnerError("reviewed-source-owner")
    observed_mode = stat.S_IMODE(observed.st_mode)
    if require_read_only_source and observed_mode != 0o444:
        os.close(result)
        raise RunnerError("reviewed-source-mode")
    if not require_read_only_source and observed_mode & 0o022:
        os.close(result)
        raise RunnerError("reviewed-source-writable")
    return result


def _hold_source(
    label: str,
    path: Path,
    *,
    expected_uid: int,
    expected_gid: int,
    maximum_bytes: int,
    require_read_only_source: bool = False,
) -> _HeldSource:
    fd = _open_absolute_nofollow(
        path,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        require_read_only_source=require_read_only_source,
    )
    try:
        before_stat = os.fstat(fd)
        data = _read_fd(fd, maximum_bytes)
        after_read = os.fstat(fd)
        if _stat_fact(before_stat) != _stat_fact(after_read):
            raise RunnerError("reviewed-source-unstable")
        return _HeldSource(
            label=label,
            path=path,
            fd=fd,
            before=_stat_fact(before_stat),
            data=data,
            digest=sha256_digest(data),
            require_read_only_source=require_read_only_source,
        )
    except BaseException:
        os.close(fd)
        raise


def _close_held(sources: Sequence[_HeldSource]) -> None:
    for source in sources:
        try:
            os.close(source.fd)
        except OSError:
            pass


def _postflight_source(source: _HeldSource) -> dict[str, object]:
    data = _read_fd(source.fd, _MAX_SOURCE_BYTES)
    after_stat = os.fstat(source.fd)
    after = _stat_fact(after_stat)
    try:
        path_fd = _open_absolute_nofollow(
            source.path,
            expected_uid=int(source.before["uid"]),
            expected_gid=int(source.before["gid"]),
            require_read_only_source=source.require_read_only_source,
        )
        try:
            path_stat = os.fstat(path_fd)
        finally:
            os.close(path_fd)
    except RunnerError as error:
        raise RunnerError("reviewed-source-drift") from error
    if (
        after != source.before
        or sha256_digest(data) != source.digest
        or _stat_fact(path_stat) != source.before
    ):
        raise RunnerError("reviewed-source-drift")
    return after


def _parse_review_record(
    data: bytes, *, expected_implementation_commit: str
) -> dict[str, object]:
    if not isinstance(expected_implementation_commit, str) or not _COMMIT_PATTERN.fullmatch(
        expected_implementation_commit
    ):
        raise RunnerError("expected-implementation-commit-invalid")
    record = _require_exact_fields(
        _parse_json_object(data, canonical=True, code="review-record-json-invalid"),
        _REVIEW_FIELDS,
        "review-fields-invalid",
    )
    if (
        record["record_type"] != "stage-d-private-deployment-source-review-v1"
        or type(record["schema_version"]) is not int
        or record["schema_version"] != 1
    ):
        raise RunnerError("review-record-type-invalid")
    if record["verdict"] != "PASS":
        raise RunnerError("review-verdict-not-pass")
    if not isinstance(record["implementation_commit"], str) or not _COMMIT_PATTERN.fullmatch(
        record["implementation_commit"]
    ):
        raise RunnerError("review-implementation-commit-invalid")
    if record["implementation_commit"] != expected_implementation_commit:
        raise RunnerError("review-implementation-commit-mismatch")
    if record["unresolved_findings"] != []:
        raise RunnerError("review-findings-unresolved")

    reviewed = _require_exact_fields(
        record["reviewed_sources"], _REVIEWED_SOURCES_FIELDS, "review-sources-invalid"
    )
    for label, tracked_path in (
        ("runner", RUNNER_TRACKED_PATH),
        ("verifier", VERIFIER_TRACKED_PATH),
    ):
        source = _require_exact_fields(
            reviewed[label], _REVIEWED_SOURCE_FIELDS, "review-source-fields-invalid"
        )
        if source["tracked_path"] != tracked_path:
            raise RunnerError("review-source-path-invalid")
        if not isinstance(source["digest"], str) or not _SHA256_PATTERN.fullmatch(source["digest"]):
            raise RunnerError("review-source-digest-invalid")

    frozen = _require_exact_fields(
        record["frozen_boundary"], _FROZEN_BOUNDARY_FIELDS, "review-frozen-boundary-invalid"
    )
    if frozen != {
        "runtime_commit": RUNTIME_COMMIT,
        "runtime_diff_status": "clean",
        "test_receipt_path": TEST_RECEIPT_TRACKED_PATH,
        "test_receipt_diff_status": "clean",
    }:
        raise RunnerError("review-frozen-boundary-invalid")
    return record


def _parse_deployment_record(data: bytes) -> dict[str, object]:
    record = _require_exact_fields(
        _parse_json_object(data, canonical=False, code="deployment-record-json-invalid"),
        _DEPLOYMENT_TOP_LEVEL_FIELDS,
        "deployment-record-fields-invalid",
    )
    if (
        record["record_type"] != "stage-d-e2-live-client-runtime-deployment-v1"
        or type(record["schema_version"]) is not int
        or record["schema_version"] != 1
        or record["status"] != "prepared-not-authorized"
    ):
        raise RunnerError("deployment-record-contract-invalid")
    source = _require_exact_fields(record["source"], _SOURCE_FIELDS, "deployment-source-fields-invalid")
    identity = _require_exact_fields(
        record["client_identity"], _CLIENT_IDENTITY_FIELDS, "deployment-identity-fields-invalid"
    )
    if identity != {"uid": EXPECTED_UID, "gid": EXPECTED_GID, "supplementary_groups": []}:
        raise RunnerError("deployment-identity-invalid")
    if (
        source["runtime_commit"] != RUNTIME_COMMIT
        or source["stage_d_source_digest"] != SOURCE_DIGEST
        or source["path"] != str(SOURCE_ROOT)
        or record["binding_set_digest"] != BINDING_SET_DIGEST
        or record["exact_argv_digest"] != EXACT_ARGV_DIGEST
    ):
        raise RunnerError("deployment-binding-invalid")
    gate_state = record["gate_state"]
    if not isinstance(gate_state, dict) or gate_state.get("canary") != "blocked":
        raise RunnerError("deployment-gate-invalid")
    return record


def build_child_argv(
    *, verifier_fd: int, binding_fd: int, deployment_record_fd: int
) -> tuple[str, ...]:
    descriptors = (verifier_fd, binding_fd, deployment_record_fd)
    if (
        any(type(fd) is not int or fd < 3 or fd > _MAX_FD for fd in descriptors)
        or len(set(descriptors)) != 3
    ):
        raise RunnerError("child-fd-invalid")
    return (
        "/usr/bin/unshare",
        "--net",
        "--",
        "/usr/bin/setpriv",
        "--reuid=997",
        "--regid=988",
        "--clear-groups",
        "--no-new-privs",
        "--inh-caps=-all",
        "--ambient-caps=-all",
        "--bounding-set=-all",
        "/usr/bin/env",
        "-i",
        "PYTHONDONTWRITEBYTECODE=1",
        f"PYTHONPATH={SOURCE_ROOT}",
        "LC_ALL=C.UTF-8",
        "/usr/bin/python3.12",
        f"/proc/self/fd/{verifier_fd}",
        "--binding-fd",
        str(binding_fd),
        "--deployment-record-fd",
        str(deployment_record_fd),
    )


def _validate_directory(
    fd: int, *, expected_uid: int, expected_gid: int, modes: frozenset[int], code: str
) -> None:
    observed = os.fstat(fd)
    if (
        not stat.S_ISDIR(observed.st_mode)
        or observed.st_uid != expected_uid
        or observed.st_gid != expected_gid
        or stat.S_IMODE(observed.st_mode) not in modes
    ):
        raise RunnerError(code)


def _open_absolute_directory_nofollow(path: Path, *, error_code: str) -> int:
    if not path.is_absolute() or any(part in ("", ".", "..") for part in path.parts[1:]):
        raise RunnerError(error_code)
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
    current_fd = os.open("/", flags)
    try:
        for component in path.parts[1:]:
            next_fd = os.open(component, flags, dir_fd=current_fd)
            os.close(current_fd)
            current_fd = next_fd
        return current_fd
    except OSError as error:
        os.close(current_fd)
        raise RunnerError(error_code) from error


def _create_run_directory_held(
    parent: Path, *, deployment_record_digest: str, run_id: str
) -> tuple[Path, int, int, int]:
    if not parent.is_absolute():
        raise RunnerError("evidence-parent-path-invalid")
    if not _SHA256_PATTERN.fullmatch(deployment_record_digest):
        raise RunnerError("deployment-record-digest-invalid")
    if not _RUN_ID_PATTERN.fullmatch(run_id):
        raise RunnerError("run-id-invalid")
    try:
        parent_lstat = os.lstat(parent)
    except OSError as error:
        raise RunnerError("evidence-parent-missing") from error
    if stat.S_ISLNK(parent_lstat.st_mode):
        raise RunnerError("evidence-parent-symlink")
    parent_fd = _open_absolute_directory_nofollow(
        parent, error_code="evidence-parent-symlink"
    )
    try:
        _validate_directory(
            parent_fd,
            expected_uid=_root_uid(),
            expected_gid=_root_gid(),
            modes=frozenset({0o755}),
            code="evidence-parent-mode",
        )
        digest_created = False
        try:
            os.mkdir(deployment_record_digest, mode=0o755, dir_fd=parent_fd)
            digest_created = True
            os.fsync(parent_fd)
        except FileExistsError:
            pass
        try:
            digest_stat = os.stat(
                deployment_record_digest, dir_fd=parent_fd, follow_symlinks=False
            )
            if stat.S_ISLNK(digest_stat.st_mode):
                raise RunnerError("digest-directory-symlink")
            digest_fd = os.open(
                deployment_record_digest,
                os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=parent_fd,
            )
        except RunnerError:
            raise
        except OSError as error:
            raise RunnerError("digest-directory-contract-invalid") from error
        try:
            if digest_created:
                os.fchmod(digest_fd, 0o755)
                os.fsync(digest_fd)
            _validate_directory(
                digest_fd,
                expected_uid=_root_uid(),
                expected_gid=_root_gid(),
                modes=frozenset({0o755, 0o555}),
                code="digest-directory-contract-invalid",
            )
            try:
                os.mkdir(run_id, mode=0o700, dir_fd=digest_fd)
                os.fsync(digest_fd)
            except FileExistsError as error:
                raise RunnerError("run-directory-exists") from error
            run_fd = os.open(
                run_id,
                os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=digest_fd,
            )
            os.fchmod(run_fd, 0o700)
            os.fsync(run_fd)
            _validate_directory(
                run_fd,
                expected_uid=_root_uid(),
                expected_gid=_root_gid(),
                modes=frozenset({0o700}),
                code="run-directory-contract-invalid",
            )
            return parent / deployment_record_digest / run_id, parent_fd, digest_fd, run_fd
        except BaseException:
            os.close(digest_fd)
            raise
    except BaseException:
        os.close(parent_fd)
        raise


def create_run_directory(
    parent: Path, *, deployment_record_digest: str, run_id: str
) -> Path:
    path, parent_fd, digest_fd, run_fd = _create_run_directory_held(
        parent,
        deployment_record_digest=deployment_record_digest,
        run_id=run_id,
    )
    os.close(run_fd)
    os.close(digest_fd)
    os.close(parent_fd)
    return path


def _write_all(fd: int, data: bytes) -> None:
    offset = 0
    while offset < len(data):
        written = os.write(fd, data[offset:])
        if written <= 0:
            raise RunnerError("artifact-write-failed")
        offset += written


def _sha256_hex_fd(fd: int) -> str:
    hasher = hashlib.sha256()
    offset = 0
    while True:
        chunk = os.pread(fd, 65536, offset)
        if not chunk:
            return hasher.hexdigest()
        hasher.update(chunk)
        offset += len(chunk)


def _create_artifact(run_fd: int, name: str, data: bytes) -> int:
    try:
        fd = os.open(
            name,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=run_fd,
        )
    except FileExistsError as error:
        raise RunnerError("artifact-exists") from error
    try:
        if data:
            _write_all(fd, data)
        os.fsync(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _write_artifact(run_fd: int, name: str, data: bytes) -> None:
    fd = _create_artifact(run_fd, name, data)
    os.close(fd)


def _read_netns_inode(path: Path) -> int:
    try:
        target = os.readlink(path)
    except OSError as error:
        raise RunnerError("parent-netns-unavailable") from error
    match = _NETNS_PATTERN.fullmatch(target)
    if match is None:
        raise RunnerError("parent-netns-invalid")
    return int(match.group(1))


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex


def _validate_timestamp(value: str) -> None:
    if not _UTC_PATTERN.fullmatch(value):
        raise RunnerError("started-at-invalid")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise RunnerError("started-at-invalid") from error


def _freeze_bundle(run_fd: int, digest_fd: int, parent_fd: int) -> str:
    names = sorted(os.listdir(run_fd))
    if "SHA256SUMS" in names:
        raise RunnerError("artifact-exists")
    lines: list[str] = []
    for name in names:
        artifact_fd = os.open(
            name,
            os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0),
            dir_fd=run_fd,
        )
        try:
            observed = os.fstat(artifact_fd)
            if not stat.S_ISREG(observed.st_mode) or observed.st_nlink != 1:
                raise RunnerError("artifact-contract-invalid")
            lines.append(f"{_sha256_hex_fd(artifact_fd)}  {name}\n")
        finally:
            os.close(artifact_fd)
    checksum_bytes = "".join(lines).encode("ascii")
    checksum_fd = _create_artifact(run_fd, "SHA256SUMS", checksum_bytes)
    os.close(checksum_fd)
    for name in sorted(os.listdir(run_fd)):
        artifact_fd = os.open(
            name,
            os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0),
            dir_fd=run_fd,
        )
        try:
            os.fchmod(artifact_fd, 0o444)
            os.fsync(artifact_fd)
        finally:
            os.close(artifact_fd)
    os.fsync(run_fd)
    os.fchmod(run_fd, 0o555)
    os.fsync(run_fd)
    os.fchmod(digest_fd, 0o555)
    os.fsync(digest_fd)
    os.fsync(parent_fd)
    return sha256_digest(checksum_bytes)


def _run_reviewed_verifier_outcome(
    config: RunnerConfig, *, executor: Executor | None = None
) -> RunnerOutcome:
    if (os.geteuid(), os.getegid()) != (_root_uid(), _root_gid()):
        raise RunnerError("runner-identity-invalid")
    if config.expected_parent_mode != 0o755:
        raise RunnerError("evidence-parent-mode-contract-invalid")
    run_id = config.run_id or _new_run_id()
    started_at = config.started_at_utc or _now_utc()
    _validate_timestamp(started_at)
    parent_netns_inode = _read_netns_inode(config.parent_netns_path)

    held: list[_HeldSource] = []
    parent_fd = -1
    run_fd = -1
    digest_fd = -1
    binding_fd = -1
    stdout_fd = -1
    stderr_fd = -1
    evidence_path: Path | None = None
    binding_source: _HeldSource | None = None
    try:
        review = _hold_source(
            "source-review",
            config.source_review_path,
            expected_uid=_root_uid(),
            expected_gid=_root_gid(),
            maximum_bytes=_MAX_REVIEW_BYTES,
        )
        held.append(review)
        review_record = _parse_review_record(
            review.data,
            expected_implementation_commit=config.expected_implementation_commit,
        )

        deployment = _hold_source(
            "deployment-record",
            config.deployment_record_path,
            expected_uid=_root_uid(),
            expected_gid=_root_gid(),
            maximum_bytes=_MAX_DEPLOYMENT_RECORD_BYTES,
        )
        held.append(deployment)
        if deployment.digest != config.expected_deployment_record_digest:
            raise RunnerError("deployment-record-digest-mismatch")
        deployment_record = _parse_deployment_record(deployment.data)

        runner_source = _hold_source(
            "runner",
            config.runner_path,
            expected_uid=_root_uid(),
            expected_gid=_root_gid(),
            maximum_bytes=_MAX_SOURCE_BYTES,
            require_read_only_source=True,
        )
        held.append(runner_source)
        verifier_source = _hold_source(
            "verifier",
            config.verifier_path,
            expected_uid=_root_uid(),
            expected_gid=_root_gid(),
            maximum_bytes=_MAX_SOURCE_BYTES,
            require_read_only_source=True,
        )
        held.append(verifier_source)
        reviewed_sources = review_record["reviewed_sources"]
        if runner_source.digest != reviewed_sources["runner"]["digest"]:
            raise RunnerError("runner-digest-mismatch")
        if verifier_source.digest != reviewed_sources["verifier"]["digest"]:
            raise RunnerError("verifier-digest-mismatch")

        evidence_path, parent_fd, digest_fd, run_fd = _create_run_directory_held(
            config.evidence_parent,
            deployment_record_digest=deployment.digest,
            run_id=run_id,
        )
        _write_artifact(run_fd, "runner.py", runner_source.data)
        _write_artifact(run_fd, "runner.sha256", (runner_source.digest + "\n").encode("ascii"))
        _write_artifact(run_fd, "verifier.py", verifier_source.data)
        _write_artifact(run_fd, "verifier.sha256", (verifier_source.digest + "\n").encode("ascii"))
        _write_artifact(run_fd, "source-review.json", review.data)
        _write_artifact(run_fd, "deployment-record.json", deployment.data)

        binding = {
            "record_type": "stage-d-private-deployment-input-binding-v1",
            "run_id": run_id,
            "started_at_utc": started_at,
            "review_record_digest": review.digest,
            "runner_digest": runner_source.digest,
            "verifier_digest": verifier_source.digest,
            "deployment_record_digest": deployment.digest,
            "deployment_record_path": str(config.deployment_record_path),
            "source_root": deployment_record["source"]["path"],
            "runtime_commit": deployment_record["source"]["runtime_commit"],
            "source_digest": deployment_record["source"]["stage_d_source_digest"],
            "binding_set_digest": deployment_record["binding_set_digest"],
            "exact_argv_digest": deployment_record["exact_argv_digest"],
            "parent_netns_inode": parent_netns_inode,
            "expected_uid": EXPECTED_UID,
            "expected_gid": EXPECTED_GID,
            "expected_environment": EXPECTED_ENVIRONMENT,
        }
        writable_binding_fd = _create_artifact(
            run_fd, "input-binding.json", canonical_json_bytes(binding)
        )
        os.close(writable_binding_fd)
        binding_fd = os.open(
            "input-binding.json",
            os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0),
            dir_fd=run_fd,
        )
        binding_data = canonical_json_bytes(binding)
        binding_source = _HeldSource(
            label="input-binding",
            path=evidence_path / "input-binding.json",
            fd=binding_fd,
            before=_stat_fact(os.fstat(binding_fd)),
            data=binding_data,
            digest=sha256_digest(binding_data),
            require_read_only_source=False,
        )
        stdout_fd = _create_artifact(run_fd, "stdout.json", b"")
        stderr_fd = _create_artifact(run_fd, "stderr.txt", b"")

        child_argv = build_child_argv(
            verifier_fd=verifier_source.fd,
            binding_fd=binding_fd,
            deployment_record_fd=deployment.fd,
        )
        selected_executor = _execute_child_with_deadline if executor is None else executor
        executor_error: RunnerError | None = None
        returncode: int | None = None
        child_completion = "not-started"
        child_process_group_termination = "not-required"
        try:
            with os.fdopen(os.dup(stdout_fd), "wb", buffering=0) as stdout_stream, os.fdopen(
                os.dup(stderr_fd), "wb", buffering=0
            ) as stderr_stream:
                output_budget = _ChildStreamBudget(_MAX_CHILD_STREAM_BYTES)
                bounded_stdout = _BoundedChildStream(stdout_stream, output_budget)
                bounded_stderr = _BoundedChildStream(stderr_stream, output_budget)
                completed = selected_executor(
                    child_argv,
                    close_fds=True,
                    pass_fds=(verifier_source.fd, binding_fd, deployment.fd),
                    stdin=subprocess.DEVNULL,
                    stdout=bounded_stdout,
                    stderr=bounded_stderr,
                    cwd="/",
                    env={},
                    umask=0o077,
                    check=False,
                )
            observed_returncode = getattr(completed, "returncode", None)
            child_completion = getattr(completed, "child_completion", "exited")
            child_process_group_termination = getattr(
                completed, "child_process_group_termination", "not-required"
            )
            reported_error_code = getattr(completed, "runner_error_code", None)
            if output_budget.exceeded and reported_error_code is None:
                child_completion = "output-limit-exceeded"
                child_process_group_termination = "not-required"
                reported_error_code = "child-output-too-large"
            if reported_error_code == "child-process-group-termination-failed":
                raise RunnerError("child-process-group-termination-failed")
            lifecycle = (
                child_completion,
                child_process_group_termination,
                reported_error_code,
            )
            if lifecycle not in {
                ("exited", "not-required", None),
                (
                    "deadline-exceeded",
                    "confirmed",
                    "child-deadline-exceeded",
                ),
                (
                    "supervisor-error",
                    "confirmed",
                    "child-supervision-failed",
                ),
                (
                    "output-limit-exceeded",
                    "confirmed",
                    "child-output-too-large",
                ),
                (
                    "output-limit-exceeded",
                    "not-required",
                    "child-output-too-large",
                ),
            }:
                child_completion = "executor-result-invalid"
                child_process_group_termination = "not-required"
                executor_error = RunnerError("executor-returncode-invalid")
            elif type(observed_returncode) is not int or observed_returncode < -255 or observed_returncode > 255:
                child_completion = "executor-result-invalid"
                child_process_group_termination = "not-required"
                executor_error = RunnerError("executor-returncode-invalid")
            else:
                returncode = observed_returncode
                if reported_error_code is not None:
                    executor_error = RunnerError(reported_error_code)
        except RunnerError as error:
            if error.code == "child-process-group-termination-failed":
                raise
            executor_error = error
        except Exception:
            executor_error = RunnerError("executor-invocation-failed")
        os.fsync(stdout_fd)
        os.fsync(stderr_fd)

        integrity_errors: list[str] = []
        postflight: dict[str, object] = {}
        for source in held:
            try:
                postflight[source.label] = _postflight_source(source)
            except RunnerError as error:
                integrity_errors.append(error.code)
                postflight[source.label] = {"integrity_error": error.code}
        try:
            postflight[binding_source.label] = _postflight_source(binding_source)
        except RunnerError:
            integrity_errors.append("input-binding-drift")
            postflight[binding_source.label] = {"integrity_error": "input-binding-drift"}
        stdout_size = os.fstat(stdout_fd).st_size
        stderr_size = os.fstat(stderr_fd).st_size
        child_output_too_large = False
        for stream_size in (stdout_size, stderr_size):
            if stream_size > _MAX_CHILD_STREAM_BYTES:
                integrity_errors.append("child-output-too-large")
                child_output_too_large = True

        transcript_fact: dict[str, object] = {
            "envelope": "not-checked-executor-error",
            "error_code": None,
            "verifier_error_code": None,
            "stdout_size": stdout_size,
            "stdout_digest": "sha256:" + _sha256_hex_fd(stdout_fd),
            "stderr_size": stderr_size,
            "stderr_digest": "sha256:" + _sha256_hex_fd(stderr_fd),
        }
        if executor_error is None:
            if child_output_too_large:
                transcript_fact["envelope"] = "invalid"
                transcript_fact["error_code"] = "verifier-transcript-invalid"
                integrity_errors.append("verifier-transcript-invalid")
            else:
                try:
                    envelope, verifier_error_code = _validate_transcript(
                        stdout_bytes=_read_fd(stdout_fd, _MAX_CHILD_STREAM_BYTES),
                        stderr_bytes=_read_fd(stderr_fd, _MAX_CHILD_STREAM_BYTES),
                        returncode=returncode,
                        binding=binding,
                        deployment_record=deployment_record,
                        verifier_source_fact=verifier_source.before,
                    )
                    transcript_fact["envelope"] = envelope
                    transcript_fact["verifier_error_code"] = verifier_error_code
                except _TranscriptInvalid:
                    transcript_fact["envelope"] = "invalid"
                    transcript_fact["error_code"] = "verifier-transcript-invalid"
                    integrity_errors.append("verifier-transcript-invalid")

        execution_record = {
            "record_type": "stage-d-private-deployment-runner-execution-v1",
            "run_id": run_id,
            "started_at_utc": started_at,
            "finished_at_utc": _now_utc(),
            "child_argv": list(child_argv),
            "child_returncode": returncode,
            "child_completion": child_completion,
            "child_deadline_seconds": _CHILD_TOTAL_DEADLINE_SECONDS,
            "child_process_group_termination": child_process_group_termination,
            "executor_error_code": None if executor_error is None else executor_error.code,
            "integrity_error_codes": sorted(set(integrity_errors)),
            "verifier_transcript": transcript_fact,
            "close_fds": True,
            "pass_fd_roles": ["verifier", "input-binding", "deployment-record"],
            "parent_netns_inode": parent_netns_inode,
            "source_facts_before": {
                **{source.label: source.before for source in held},
                binding_source.label: binding_source.before,
            },
            "source_facts_after": postflight,
            "source_digests": {
                **{source.label: source.digest for source in held},
                binding_source.label: binding_source.digest,
            },
        }
        _write_artifact(run_fd, "execution-record.json", canonical_json_bytes(execution_record))
        exit_code_bytes = (
            b"not-started\n"
            if returncode is None
            else f"{returncode}\n".encode("ascii")
        )
        _write_artifact(run_fd, "exit-code.txt", exit_code_bytes)
        os.close(binding_fd)
        binding_fd = -1
        os.close(stdout_fd)
        stdout_fd = -1
        os.close(stderr_fd)
        stderr_fd = -1
        sha256sums_digest = _freeze_bundle(run_fd, digest_fd, parent_fd)
        runner_error_code = (
            executor_error.code
            if executor_error is not None
            else (integrity_errors[0] if integrity_errors else None)
        )
        return RunnerOutcome(
            evidence_path=evidence_path,
            sha256sums_digest=sha256sums_digest,
            child_returncode=returncode,
            runner_error_code=runner_error_code,
        )
    finally:
        for fd in (binding_fd, stdout_fd, stderr_fd, run_fd, digest_fd, parent_fd):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
        _close_held(held)


def run_reviewed_verifier(
    config: RunnerConfig, *, executor: Executor | None = None
) -> Path:
    outcome = _run_reviewed_verifier_outcome(config, executor=executor)
    if outcome.runner_error_code is not None:
        raise RunnerError(outcome.runner_error_code, outcome=outcome)
    return outcome.evidence_path


def _parse_cli(argv: Sequence[str]) -> tuple[Path, Path, str]:
    if len(argv) != 6:
        raise RunnerError("cli-arguments-invalid")
    values: dict[str, str] = {}
    for index in (0, 2, 4):
        option = argv[index]
        if option not in (
            "--source-review",
            "--deployment-record",
            "--expected-implementation-commit",
        ) or option in values:
            raise RunnerError("cli-arguments-invalid")
        values[option] = argv[index + 1]
    if set(values) != {
        "--source-review",
        "--deployment-record",
        "--expected-implementation-commit",
    }:
        raise RunnerError("cli-arguments-invalid")
    paths = (Path(values["--source-review"]), Path(values["--deployment-record"]))
    if not all(path.is_absolute() for path in paths):
        raise RunnerError("cli-path-invalid")
    expected_implementation_commit = values["--expected-implementation-commit"]
    if _COMMIT_PATTERN.fullmatch(expected_implementation_commit) is None:
        raise RunnerError("expected-implementation-commit-invalid")
    return paths[0], paths[1], expected_implementation_commit


def _emit_error(code: str) -> None:
    record = {
        "record_type": "stage-d-private-deployment-runner-error-v1",
        "error_code": code,
    }
    line = canonical_json_bytes(record).decode("utf-8") + "\n"
    sys.stderr.write(line)
    sys.stderr.flush()


def _emit_handoff(outcome: RunnerOutcome) -> None:
    handoff = {
        "record_type": "stage-d-private-deployment-evidence-handoff-v1",
        "evidence_directory": str(outcome.evidence_path),
        "sha256sums_digest": outcome.sha256sums_digest,
    }
    sys.stdout.write(canonical_json_bytes(handoff).decode("utf-8") + "\n")
    sys.stdout.flush()


def main(argv: Sequence[str] | None = None) -> int:
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    try:
        (
            source_review_path,
            deployment_record_path,
            expected_implementation_commit,
        ) = _parse_cli(arguments)
        outcome = _run_reviewed_verifier_outcome(
            RunnerConfig(
                source_review_path=source_review_path,
                deployment_record_path=deployment_record_path,
                expected_implementation_commit=expected_implementation_commit,
            )
        )
        _emit_handoff(outcome)
        if outcome.runner_error_code is not None:
            _emit_error(outcome.runner_error_code)
            return 2
        returncode = outcome.child_returncode
        if returncode is None:
            _emit_error("runner-outcome-invalid")
            return 2
        return 0 if returncode == 0 else (returncode if returncode > 0 else 1)
    except RunnerError as error:
        if error.outcome is not None:
            try:
                _emit_handoff(error.outcome)
            except Exception:
                _emit_error("handoff-output-error")
                return 2
        _emit_error(error.code)
        return 2
    except Exception:
        _emit_error("runner-internal-error")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
