#!/usr/bin/env python3

import contextlib
import copy
import dataclasses
import errno
import fcntl
import hashlib
import importlib._bootstrap_external
import importlib.util
import inspect
import json
import os
import selectors
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock


HERE = Path(__file__).resolve().parent
REPOSITORY_ROOT = HERE.parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))
VERIFIER_PATH = HERE / "20260806-ghb-stage-d-e2-private-state-verifier.py"
RUNNER_PATH = HERE / "20260806-ghb-stage-d-e2-private-state-runner.py"
VERIFIER_TEST_PATH = Path(__file__).resolve()
_MAX_HELD_MODULE_SOURCE_BYTES = 16 * 1024 * 1024


@dataclasses.dataclass(frozen=True)
class HeldModuleSource:
    name: str
    path: Path
    fd: int
    source_bytes: bytes
    stat_signature: tuple[int, ...]
    fact: dict[str, object]


_HELD_MODULE_SOURCES: dict[str, HeldModuleSource] = {}


def _module_source_stat_signature(metadata: os.stat_result) -> tuple[int, ...]:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_nlink,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _read_held_module_source(fd: int, maximum_bytes: int) -> bytes:
    chunks = []
    offset = 0
    while True:
        chunk = os.pread(fd, min(65536, maximum_bytes + 1 - offset), offset)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)
        offset += len(chunk)
        if offset > maximum_bytes:
            raise AssertionError("module-source-too-large")


def _open_held_module_source(name: str, path: Path) -> HeldModuleSource:
    fd = -1
    try:
        path_before = os.stat(path, follow_symlinks=False)
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        held_before = os.fstat(fd)
        source_bytes = _read_held_module_source(fd, _MAX_HELD_MODULE_SOURCE_BYTES)
        held_after = os.fstat(fd)
        signature = _module_source_stat_signature(held_before)
        if (
            not stat.S_ISREG(held_before.st_mode)
            or held_before.st_nlink != 1
            or _module_source_stat_signature(path_before) != signature
            or _module_source_stat_signature(held_after) != signature
            or len(source_bytes) != held_before.st_size
        ):
            raise AssertionError("module-source-invalid")
        fact = {
            "path": str(path),
            "device": held_before.st_dev,
            "inode": held_before.st_ino,
            "mode": f"{stat.S_IMODE(held_before.st_mode):04o}",
            "uid": held_before.st_uid,
            "gid": held_before.st_gid,
            "link_count": held_before.st_nlink,
            "size": held_before.st_size,
            "mtime_ns": held_before.st_mtime_ns,
            "ctime_ns": held_before.st_ctime_ns,
            "digest": "sha256:" + hashlib.sha256(source_bytes).hexdigest(),
        }
        return HeldModuleSource(name, path, fd, source_bytes, signature, fact)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        raise


def _recheck_held_module_source(source: HeldModuleSource) -> None:
    if (
        _module_source_stat_signature(os.fstat(source.fd)) != source.stat_signature
        or _read_held_module_source(source.fd, _MAX_HELD_MODULE_SOURCE_BYTES)
        != source.source_bytes
    ):
        raise AssertionError("module-source-drift")
    path_fd = -1
    try:
        path_fd = os.open(
            source.path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
        )
        if (
            _module_source_stat_signature(os.fstat(path_fd))
            != source.stat_signature
            or _read_held_module_source(path_fd, _MAX_HELD_MODULE_SOURCE_BYTES)
            != source.source_bytes
        ):
            raise AssertionError("module-source-drift")
    except OSError as error:
        raise AssertionError("module-source-drift") from error
    finally:
        if path_fd >= 0:
            os.close(path_fd)


def held_runner_verifier_source_facts() -> dict[str, dict[str, object]]:
    return {
        label: dict(_HELD_MODULE_SOURCES[module_name].fact)
        for label, module_name in (
            ("runner", "stage_d_private_state_runner"),
            ("verifier", "stage_d_private_state_verifier"),
        )
    }


def _recheck_held_runner_verifier_sources() -> None:
    for source in (
        _HELD_MODULE_SOURCES["stage_d_private_state_runner"],
        _HELD_MODULE_SOURCES["stage_d_private_state_verifier"],
    ):
        _recheck_held_module_source(source)


def _release_held_module_source(name: str) -> None:
    source = _HELD_MODULE_SOURCES.pop(name, None)
    if source is not None:
        os.close(source.fd)


def load_module(name: str, path: Path):
    source = _open_held_module_source(name, path)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = None
    module.__cached__ = None
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        exec(
            compile(source.source_bytes, str(path), "exec", dont_inherit=True),
            module.__dict__,
            module.__dict__,
        )
    except BaseException:
        os.close(source.fd)
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous
        raise
    old_source = _HELD_MODULE_SOURCES.pop(name, None)
    if old_source is not None:
        os.close(old_source.fd)
    _HELD_MODULE_SOURCES[name] = source
    return module


verifier = load_module("stage_d_private_state_verifier", VERIFIER_PATH)
runner = load_module("stage_d_private_state_runner", RUNNER_PATH)


RUNTIME_COMMIT = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
SOURCE_ROOT = f"/opt/ghb-stage-d/live-source/{RUNTIME_COMMIT}"
SOURCE_DIGEST = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
DEPLOYMENT_RECORD_DIGEST = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
BINDING_SET_DIGEST = "sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f"
EXACT_ARGV_DIGEST = "sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e"
CODEX_BINARY_DIGEST = "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477"
CODEX_HOME_DIGEST = "sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23"
OUTER_EXECUTABLE_DIGEST = "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118"
CONFIGURATION_CONTRACT_DIGEST = "sha256:e592e555b3fa8906cec2c5b7c14a4f4e7c79e04114009b602efcdf1f96e59733"
MATERIALS_PREVIEW_DIGEST = "sha256:d38a68d774484c76b3e22b9285a6559357f98ea33c6e8aa5f30e3de1f4a5ca0c"
PROVIDER_HOME = "/var/lib/ghb-stage-d/adapter-home/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065"
TERMINATION_ROOT = "/var/lib/ghb-stage-d/client-state/997/termination"
REPLAY_ROOT = "/var/lib/ghb-stage-d/replay/997"
CANARY_PARENT = "/var/lib/ghb-stage-d/canary-runs/997"
REPLAY_REGISTRY_PATH = f"{REPLAY_ROOT}/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065-20260806T071045Z.used"
CANARY_ROOT = f"{CANARY_PARENT}/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065-20260806T071045Z"


class SourceOnlyModuleLoaderTests(unittest.TestCase):
    def test_timestamp_pyc_cannot_override_reported_source_bytes(self):
        legitimate_source = b'VALUE = "legitimate"\n'
        alternate_code = compile('VALUE = "forged"\n', "forged.py", "exec")
        with tempfile.TemporaryDirectory() as temporary:
            source_path = Path(temporary) / "reviewed.py"
            source_path.write_bytes(legitimate_source)
            source_stat = source_path.stat()
            pyc_path = Path(importlib.util.cache_from_source(str(source_path)))
            pyc_path.parent.mkdir()
            pyc_path.write_bytes(
                importlib._bootstrap_external._code_to_timestamp_pyc(
                    alternate_code,
                    int(source_stat.st_mtime),
                    len(legitimate_source),
                )
            )
            module_name = "stage_d_forged_timestamp_pyc_probe"
            loaded = load_module(module_name, source_path)
            self.addCleanup(_release_held_module_source, module_name)
            self.addCleanup(sys.modules.pop, module_name, None)

            self.assertEqual(
                hashlib.sha256(source_path.read_bytes()).digest(),
                hashlib.sha256(legitimate_source).digest(),
            )
            self.assertEqual(loaded.VALUE, "legitimate")


# Navigation only: every row points to executable behavior tests and concrete
# closed rejection families.  The table never substitutes for those tests.
ADVERSARIAL_MATRIX_COVERAGE = (
    (
        "wrong real/effective/saved/filesystem UID or GID",
        ("ProcessContractTests.test_each_uid_and_gid_slot_has_a_distinct_closed_rejection",),
        (
            "uid-real-mismatch", "uid-effective-mismatch", "uid-saved-mismatch",
            "uid-filesystem-mismatch", "gid-real-mismatch", "gid-effective-mismatch",
            "gid-saved-mismatch", "gid-filesystem-mismatch",
        ),
    ),
    (
        "non-empty supplementary groups",
        ("ProcessContractTests.test_status_groups_and_runtime_groups_are_independently_empty",),
        ("groups-not-empty",),
    ),
    (
        "any non-zero capability set or NoNewPrivs=0",
        (
            "ProcessContractTests.test_each_capability_set_is_independently_zero",
            "ProcessContractTests.test_no_new_privileges_cwd_and_umask_are_closed",
        ),
        (
            "capinh-not-zero", "capprm-not-zero", "capeff-not-zero",
            "capbnd-not-zero", "capamb-not-zero", "no-new-privs-not-one",
        ),
    ),
    (
        "cwd/umask/environment drift",
        (
            "ProcessContractTests.test_no_new_privileges_cwd_and_umask_are_closed",
            "ProcessContractTests.test_each_expected_environment_value_has_a_distinct_rejection",
            "ProcessContractTests.test_environment_is_exact_and_rejects_unknown_keys",
        ),
        (
            "cwd-mismatch", "umask-mismatch", "environment-lc-all-mismatch",
            "environment-pythondontwritebytecode-mismatch",
            "environment-pythonpath-mismatch", "environment-keys-mismatch",
        ),
    ),
    (
        "parent/child network namespace reuse or external route",
        (
            "NetworkNamespaceTests.test_network_contract_rejects_frozen_parent_namespace_reuse",
            "NetworkNamespaceTests.test_ipv4_default_route_is_rejected",
            "NetworkNamespaceTests.test_ipv6_default_route_is_rejected",
        ),
        (
            "network-namespace-not-isolated",
            "ipv4-external-routes-present",
            "ipv6-external-routes-present",
        ),
    ),
    (
        "AF_INET/AF_INET6 socket creation",
        ("SocketAuditHookTests.test_inet_socket_creation_terminates_before_connect",),
        ("network-family-forbidden",),
    ),
    (
        "runner/verifier source replacement or digest drift",
        (
            "RootRunnerTests.test_review_record_is_closed_and_must_bind_both_exact_sources",
            "RootRunnerTests.test_reviewed_source_preflight_and_postflight_drift_fail_closed",
            "SourceOnlyModuleLoaderTests.test_timestamp_pyc_cannot_override_reported_source_bytes",
        ),
        ("runner-digest-mismatch", "verifier-digest-mismatch", "reviewed-source-drift"),
    ),
    (
        "existing run directory/artifact overwrite attempt",
        (
            "RootRunnerTests.test_create_run_directory_is_fresh_and_rejects_reuse",
            "RootRunnerTests.test_record_digest_mismatch_and_existing_artifact_fail_before_execution",
        ),
        ("run-directory-exists", "artifact-exists"),
    ),
    (
        "Deployment Record field/digest/path drift",
        (
            "DeploymentRecordTests.test_every_mapping_boundary_rejects_missing_and_unknown_fields",
            "DeploymentRecordTests.test_top_level_metadata_is_strict",
            "DeploymentRecordTests.test_fixed_runtime_digests_paths_and_validation_states_reject_drift",
            "RootRunnerTests.test_record_digest_mismatch_and_existing_artifact_fail_before_execution",
        ),
        (
            "deployment-record-fields-invalid", "deployment-record-type-invalid",
            "source-path-mismatch", "exact-argv-digest-mismatch",
            "binding-set-digest-mismatch", "deployment-record-digest-mismatch",
        ),
    ),
    (
        "Source HEAD/dirty/remote/source-digest drift",
        (
            "DeployedSourceVerificationTests.test_wrong_head_is_rejected_before_deployed_imports",
            "DeployedSourceVerificationTests.test_dirty_tracked_or_untracked_source_is_rejected",
            "DeployedSourceVerificationTests.test_any_configured_remote_is_rejected",
            "DeployedSourceVerificationTests.test_runtime_source_digest_drift_is_rejected",
        ),
        (
            "source-git-head-mismatch",
            "source-git-dirty",
            "source-git-remotes-present",
            "source-digest-mismatch",
        ),
    ),
    (
        "Provider Home symlink/hardlink/special-file/rename/content drift",
        (
            "DescriptorRelativePathTests.test_symlink_at_each_controlled_parent_level_and_leaf_is_rejected",
            "DescriptorRelativePathTests.test_hardlinked_file_leaf_is_rejected",
            "DescriptorRelativePathTests.test_fifo_and_socket_file_leaves_are_rejected",
            "DescriptorRelativePathContinuationTests.test_parent_rename_to_directory_or_symlink_swap_fails_closed_in_a_loop",
            "DescriptorRelativePathContinuationTests.test_byte_change_between_hash_read_and_final_stat_fails_closed",
        ),
        (
            "symlink-forbidden",
            "hardlink-forbidden",
            "special-file-forbidden",
            "directory-binding-changed",
            "file-changed-while-read",
        ),
    ),
    (
        "Termination/Replay/Canary owner/mode/path drift",
        (
            "TerminationRootVerificationTests.test_descriptor_scan_returns_only_closed_directory_facts",
            "DescriptorRelativePathContinuationTests.test_wrong_directory_owner_is_rejected",
            "DescriptorRelativePathTests.test_permissive_directory_and_file_modes_are_rejected",
            "DeploymentRecordTests.test_state_roots_are_fixed_and_future_targets_are_record_derived_absent_children",
        ),
        (
            "directory-owner-mismatch", "directory-mode-mismatch",
            "termination-root-path-mismatch", "replay-registry-path-invalid",
            "canary-root-invalid",
        ),
    ),
    (
        "Authority extra/missing/unready/stale projection",
        (
            "AuthorityVerificationTests.test_raw_probe_projection_rejects_missing_extra_and_natural_language_fields",
            "AuthorityVerificationTests.test_raw_probe_projection_rejects_identity_digest_and_readiness_drift",
        ),
        (
            "authority-probe-fields-invalid",
            "authority-probe-not-ready",
            "authority-probe-ledger-head-invalid",
        ),
    ),
    (
        "replay or Canary exact target exists",
        ("DescriptorRelativePathContinuationTests.test_absent_target_rejects_an_existing_exact_file_or_symlink",),
        ("target-present",),
    ),
    (
        "credential bytes appear in stdout/stderr",
        (
            "RootRunnerTests.test_transcript_schema_is_closed_and_raw_credential_evidence_is_not_republished",
            "RootRunnerTests.test_credential_bytes_in_either_child_stream_fail_closed_without_republication",
        ),
        ("verifier-transcript-invalid",),
    ),
    (
        "global Provider/Canary/M0/Attestation claim appears",
        (
            "PrivateDeploymentAggregationTests.test_global_claim_mutations_are_rejected_by_the_final_claim_boundary",
            "RootRunnerTests.test_transcript_schema_is_closed_and_raw_credential_evidence_is_not_republished",
            "RootRunnerTests.test_credential_flags_and_category_keys_are_value_and_path_closed",
        ),
        ("claim-boundary-invalid", "verifier-transcript-invalid"),
    ),
)

RUNNER_VERIFIER_DISAGREEMENT_COVERAGE = (
    (
        "exit/status/stdout/stderr disagreement",
        ("RootRunnerTests.test_verifier_transcript_disagreements_fail_closed_with_raw_evidence",),
        ("verifier-transcript-invalid",),
    ),
    (
        "mutated post-run reviewed-source descriptor",
        ("RootRunnerTests.test_reviewed_source_preflight_and_postflight_drift_fail_closed",),
        ("reviewed-source-drift",),
    ),
)

TASK6_TRANSCRIPT_RESOURCE_REGRESSION_COVERAGE = (
    (
        "closed success transcript semantics",
        (
            "RootRunnerTests.test_ordinary_result_key_cannot_hide_credential_sentinel",
            "RootRunnerTests.test_nested_result_mappings_reject_ordinary_unknown_fields",
            "RootRunnerTests.test_every_top_level_success_leaf_is_value_bound",
            "RootRunnerTests.test_each_check_result_has_a_closed_typed_value_bound_envelope",
            "RootRunnerTests.test_runner_held_check_source_digests_are_cross_bound",
        ),
        ("verifier-transcript-invalid",),
    ),
    (
        "canonical dynamic transcript provenance",
        (
            "RootRunnerTests.test_process_check_source_digest_is_recomputed",
            "RootRunnerTests.test_network_check_source_digest_is_recomputed",
            "RootRunnerTests.test_termination_check_source_digest_is_recomputed",
            "RootRunnerTests.test_replay_check_source_digest_is_recomputed",
            "RootRunnerTests.test_canary_check_source_digest_is_recomputed",
            "RootRunnerTests.test_claim_check_source_digest_is_recomputed",
            "RootRunnerTests.test_provider_aggregate_is_recomputed_from_credential_fact",
            "RootRunnerTests.test_authority_projection_digest_is_recomputed",
        ),
        ("verifier-transcript-invalid",),
    ),
    (
        "bounded child lifecycle and supervisor cleanup",
        (
            "ProcessCleanupSafetyTests.test_cleanup_never_signals_a_reaped_or_disarmed_process_group",
            "RootRunnerTests.test_deadline_failure_freezes_partial_streams_with_real_killed_returncode",
            "RootRunnerTests.test_deadline_transcript_is_never_relabelled_as_success",
            "RootRunnerTests.test_default_executor_kills_entire_process_group_before_returning",
            "RootRunnerTests.test_supervisor_wait_error_terminates_group_before_freezing_bundle",
            "RootRunnerTests.test_cleanup_base_exceptions_rethrow_only_after_confirmed_termination",
            "RootRunnerTests.test_process_group_termination_failure_never_emits_immutable_handoff",
        ),
        (
            "child-deadline-exceeded",
            "child-supervision-failed",
            "child-process-group-termination-failed",
        ),
    ),
    (
        "bounded Git subprocess output and lifetime",
        (
            "DeployedSourceVerificationTests.test_source_git_stdout_is_hard_bounded_while_draining",
            "DeployedSourceVerificationTests.test_source_git_stderr_is_hard_bounded_while_draining",
            "DeployedSourceVerificationTests.test_source_git_timeout_kills_helper_and_its_child_before_returning",
            "DeployedSourceVerificationTests.test_source_git_success_waits_for_the_entire_process_group",
            "DeployedSourceVerificationTests.test_source_git_success_output_requires_strict_utf8",
        ),
        (
            "source-git-output-too-large",
            "source-git-timeout",
            "source-git-output-invalid",
        ),
    ),
    (
        "bounded Provider Home enumeration",
        (
            "DescriptorRelativePathTests.test_private_home_cardinality_reads_only_allowed_count_plus_one",
            "DescriptorRelativePathTests.test_many_private_home_entries_reject_before_file_or_deployed_scan",
            "DescriptorRelativePathTests.test_valid_private_home_uses_two_bounded_enumerations",
        ),
        ("directory-entries-invalid",),
    ),
)

@contextlib.contextmanager
def fd_containing(data: bytes):
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, data)
    finally:
        os.close(write_fd)
    try:
        yield read_fd
    finally:
        os.close(read_fd)


def valid_input_binding() -> dict[str, object]:
    return {
        "record_type": "stage-d-private-deployment-input-binding-v1",
        "run_id": "synthetic-run-001",
        "started_at_utc": "2026-08-06T12:34:56Z",
        "review_record_digest": f"sha256:{'1' * 64}",
        "runner_digest": f"sha256:{'2' * 64}",
        "verifier_digest": f"sha256:{'3' * 64}",
        "deployment_record_digest": DEPLOYMENT_RECORD_DIGEST,
        "deployment_record_path": "/synthetic/deployment-record.json",
        "source_root": SOURCE_ROOT,
        "runtime_commit": RUNTIME_COMMIT,
        "source_digest": SOURCE_DIGEST,
        "binding_set_digest": BINDING_SET_DIGEST,
        "exact_argv_digest": EXACT_ARGV_DIGEST,
        "parent_netns_inode": 4026533000,
        "expected_uid": 997,
        "expected_gid": 988,
        "expected_environment": {
            "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": SOURCE_ROOT,
        },
    }


def valid_proc_status() -> str:
    return """Name:\tpython3
Uid:\t997\t997\t997\t997
Gid:\t988\t988\t988\t988
Groups:\t
CapInh:\t0000000000000000
CapPrm:\t0000000000000000
CapEff:\t0000000000000000
CapBnd:\t0000000000000000
CapAmb:\t0000000000000000
NoNewPrivs:\t1
"""


def valid_process_kwargs() -> dict[str, object]:
    return {
        "groups": [],
        "cwd": Path("/"),
        "umask": 0o077,
        "environment": {
            "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": SOURCE_ROOT,
        },
        "expected": verifier.parse_input_binding(valid_input_binding()),
    }


class SyntheticUmask:
    def __init__(self, current: int):
        self.current = current
        self.calls: list[int] = []

    def __call__(self, replacement: int) -> int:
        previous = self.current
        self.current = replacement
        self.calls.append(replacement)
        return previous


class ScandirAfterEnumeration:
    def __init__(self, iterator, callback):
        self.iterator = iterator
        self.callback = callback
        self.finished = False

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.iterator.close()

    def __iter__(self):
        return self

    def __next__(self):
        try:
            return next(self.iterator)
        except StopIteration:
            if not self.finished:
                self.finished = True
                self.callback()
            raise


class AnchoredProcessGroupCleanup:
    def __init__(self):
        self.process = None
        self.process_group = None
        self.armed = False

    def arm(self, process):
        self.process = process
        self.process_group = process.pid
        self.armed = True

    def disarm(self):
        self.armed = False

    def __call__(self):
        if not self.armed or self.process is None or self.process_group is None:
            return
        if self.process_group == os.getpgrp() or self.process.poll() is not None:
            return
        try:
            observed_process_group = os.getpgid(self.process.pid)
        except OSError:
            return
        if observed_process_group != self.process_group:
            return
        try:
            os.killpg(self.process_group, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            self.process.wait(timeout=2.0)
        except (OSError, subprocess.TimeoutExpired):
            pass


def write_fake_proc(
    root: Path,
    *,
    child_inode: int = 4026533001,
    parent_inode: int = 4026533000,
    interfaces: tuple[str, ...] = ("lo",),
    ipv4_routes: tuple[str, ...] = (),
    ipv6_routes: tuple[str, ...] = (),
) -> None:
    (root / "self/ns").mkdir(parents=True)
    (root / "1/ns").mkdir(parents=True)
    (root / "net").mkdir()
    (root / "self/ns/net").symlink_to(f"net:[{child_inode}]")
    (root / "1/ns/net").symlink_to(f"net:[{parent_inode}]")
    device_rows = "".join(
        f"  {name}: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n" for name in interfaces
    )
    (root / "net/dev").write_text(
        "Inter-|   Receive                                                |  Transmit\n"
        " face |bytes packets errs drop fifo frame compressed multicast|bytes packets errs drop fifo colls carrier compressed\n"
        + device_rows,
        encoding="ascii",
    )
    (root / "net/route").write_text(
        "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
        + "".join(ipv4_routes),
        encoding="ascii",
    )
    (root / "net/ipv6_route").write_text("".join(ipv6_routes), encoding="ascii")


def write_captured_fresh_netns_proc(root: Path) -> None:
    write_fake_proc(root)
    (root / "net/dev").write_text(
        "Inter-|   Receive                                                |  Transmit\n"
        " face |bytes    packets errs drop fifo frame compressed multicast|"
        "bytes    packets errs drop fifo colls carrier compressed\n"
        "    lo:       0       0    0    0    0     0          0         0"
        "        0       0    0    0    0     0       0          0\n",
        encoding="ascii",
    )
    (root / "net/route").write_bytes(b"")
    sentinel = (
        "00000000000000000000000000000000 00 "
        "00000000000000000000000000000000 00 "
        "00000000000000000000000000000000 ffffffff 00000001 00000000 "
        "00200200       lo\n"
    )
    (root / "net/ipv6_route").write_text(sentinel + sentinel, encoding="ascii")


def valid_deployment_record() -> dict[str, object]:
    codex_path = (
        "/opt/ghb-stage-d/codex-runtime/node-v22.22.2-codex-0.146.0/"
        "lib/node_modules/@openai/codex/bin/codex.js"
    )
    return {
        "record_type": "stage-d-e2-live-client-runtime-deployment-v1",
        "schema_version": 1,
        "status": "prepared-not-authorized",
        "observed_at_utc": "2026-08-06T07:10:45Z",
        "generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
        "runbook": "docs/evidence/20260806-ghb-stage-d-e2-live-client-runtime-runbook.md",
        "client_identity": {"uid": 997, "gid": 988, "supplementary_groups": []},
        "source": {
            "runtime_commit": RUNTIME_COMMIT,
            "stage_d_source_digest": SOURCE_DIGEST,
            "path": SOURCE_ROOT,
            "uid": 0,
            "gid": 0,
            "mode": "0555",
            "recursive_write_bits": "none",
            "git_head": RUNTIME_COMMIT,
            "git_status": "clean",
            "git_remote_count": 0,
        },
        "runtime": {
            "node": {
                "path": "/opt/ghb-stage-d/codex-runtime/node-v22.22.2-codex-0.146.0",
                "version": "v22.22.2",
                "uid": 0,
                "gid": 0,
                "mode": "0555",
                "recursive_write_bits": "none",
            },
            "outer_executable": {
                "path": "/usr/bin/python3.12",
                "digest": OUTER_EXECUTABLE_DIGEST,
                "uid": 0,
                "gid": 0,
                "mode": "0755",
                "link_count": 1,
                "file_type": "regular",
            },
            "codex_cli": {
                "path": codex_path,
                "version": "0.146.0",
                "digest": CODEX_BINARY_DIGEST,
                "uid": 0,
                "gid": 0,
                "mode": "0555",
                "link_count": 1,
                "file_type": "regular",
            },
        },
        "provider_home": {
            "path": PROVIDER_HOME,
            "uid": 997,
            "gid": 988,
            "mode": "0700",
            "allowed_files": ["auth.json"],
            "file_count": 1,
            "total_bytes": 4344,
            "digest": CODEX_HOME_DIGEST,
            "credential_content_in_record": False,
            "credential_content_emitted": False,
        },
        "exact_argv": [
            "/usr/bin/python3.12",
            f"{SOURCE_ROOT}/tools/ghb_phase1b/codex_bridge.py",
            "--codex-executable",
            codex_path,
            "--codex-home",
            PROVIDER_HOME,
            "--codex-binary-digest",
            CODEX_BINARY_DIGEST,
            "--codex-home-digest",
            CODEX_HOME_DIGEST,
            "--timeout-seconds",
            "120",
            "--model",
            "gpt-5.6-sol",
            "--reasoning-effort",
            "high",
        ],
        "exact_argv_digest": EXACT_ARGV_DIGEST,
        "exact_argv_digest_algorithm": "sha256(utf8(json.dumps(argv,ensure_ascii=false,separators=(',',':'))))",
        "exact_argv_validation": "pass-not-executed",
        "binding_set": {
            "codex_binary_digest": CODEX_BINARY_DIGEST,
            "codex_home_digest": CODEX_HOME_DIGEST,
            "configuration_contract_digest": CONFIGURATION_CONTRACT_DIGEST,
            "exact_argv_digest": EXACT_ARGV_DIGEST,
            "outer_executable_digest": OUTER_EXECUTABLE_DIGEST,
            "runtime_commit": RUNTIME_COMMIT,
            "stage_d_source_digest": SOURCE_DIGEST,
        },
        "binding_set_digest": BINDING_SET_DIGEST,
        "binding_set_digest_algorithm": "sha256(canonical-json(binding_set))",
        "host_runtime_validation": {
            "status": "pass",
            "materials_preview_digest": MATERIALS_PREVIEW_DIGEST,
            "materials_status": "prepared-not-authorized",
            "provider_calls": 0,
        },
        "state_roots": {
            "client_state_parent": {
                "path": "/var/lib/ghb-stage-d/client-state/997",
                "uid": 997,
                "gid": 988,
                "mode": "0700",
            },
            "termination_root": {"path": TERMINATION_ROOT, "uid": 997, "gid": 988, "mode": "0700"},
            "replay_root": {"path": REPLAY_ROOT, "uid": 997, "gid": 988, "mode": "0700"},
            "canary_parent": {"path": CANARY_PARENT, "uid": 997, "gid": 988, "mode": "0700"},
        },
        "future_single_use_paths": {
            "replay_registry_path": REPLAY_REGISTRY_PATH,
            "replay_registry_exists": False,
            "canary_root": CANARY_ROOT,
            "canary_root_exists": False,
        },
        "completion_authority_probe": {
            "status": "pass",
            "authority_root": TERMINATION_ROOT,
            "client_uid": 997,
            "client_gid": 988,
            "supplementary_groups": [],
            "provider_calls": 0,
        },
        "gate_state": {
            "permit_issued": False,
            "user_authorized": False,
            "provider_calls": 0,
            "canary": "blocked",
            "screen": "blocked",
            "formal": "blocked",
            "current_head_source_bound_review": "required",
            "fresh_authority_attestation": "required",
            "fresh_user_canary_approval": "required",
        },
    }


def nested_value(value: dict[str, object], path: tuple[str, ...]):
    current = value
    for component in path:
        current = current[component]
    return current


def run_temp_git(repository: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    resolved = repository.resolve()
    return subprocess.run(
        [
            "/usr/bin/git",
            "-c",
            f"safe.directory={resolved}",
            "-C",
            str(resolved),
            *arguments,
        ],
        check=True,
        capture_output=True,
        text=True,
        env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
    )


def initialize_temp_git(repository: Path) -> str:
    repository.mkdir()
    run_temp_git(repository, "init", "--quiet")
    run_temp_git(repository, "config", "user.name", "Stage D Test")
    run_temp_git(repository, "config", "user.email", "stage-d-test@example.invalid")
    tracked = repository / "tracked.txt"
    tracked.write_text("frozen source\n", encoding="utf-8")
    run_temp_git(repository, "add", "tracked.txt")
    run_temp_git(repository, "commit", "--quiet", "-m", "frozen source")
    return run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()


def install_fake_deployed_modules(
    repository: Path,
    *,
    source_digest: str,
    forbidden_adapter_body: str | None = None,
    import_log: Path | None = None,
) -> str:
    package = repository / "tools/ghb_phase1b"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    bridge_import = "from . import adapter\n" if forbidden_adapter_body is not None else ""
    bridge_log = (
        ""
        if import_log is None
        else (
            "from pathlib import Path\n"
            f"with Path({str(import_log)!r}).open('a', encoding='utf-8') as stream:\n"
            "    stream.write(__name__ + '\\n')\n"
        )
    )
    (package / "codex_bridge.py").write_text(
        bridge_import
        + bridge_log
        + "def validate_provider_home_shape(path):\n"
        + "    return {'allowed_files': ('auth.json',), 'file_count': 1, 'total_bytes': 0, 'digest': 'sha256:' + '0' * 64}\n",
        encoding="utf-8",
    )
    (package / "frozen_inputs.py").write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "if str(Path(__file__).resolve().parents[2]) in sys.path:\n"
        "    raise RuntimeError('source root leaked into top-level sys.path')\n"
        f"SOURCE_DIGEST = {source_digest!r}\n"
        "def stage_d_source_digest(path):\n"
        "    if Path(path).resolve() != Path(__file__).resolve().parents[2]:\n"
        "        raise RuntimeError('digest called for a different root')\n"
        "    return SOURCE_DIGEST\n",
        encoding="utf-8",
    )
    (package / "generation_termination.py").write_text(
        "from pathlib import Path\n"
        "def authority_root():\n"
        f"    return Path({TERMINATION_ROOT!r})\n"
        "def get_completion_authority():\n"
        "    raise RuntimeError('probe seam not installed')\n",
        encoding="utf-8",
    )
    if forbidden_adapter_body is not None:
        (package / "adapter.py").write_text(forbidden_adapter_body, encoding="utf-8")
    run_temp_git(repository, "add", "tools")
    run_temp_git(repository, "commit", "--quiet", "-m", "fake deployed modules")
    return run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()


def install_ignored_timestamp_pyc(source_path: Path, bytecode_source: str) -> Path:
    observed = source_path.stat()
    code = compile(bytecode_source, str(source_path), "exec", dont_inherit=True)
    bytecode = importlib._bootstrap_external._code_to_timestamp_pyc(
        code, int(observed.st_mtime), observed.st_size
    )
    cache_path = Path(importlib.util.cache_from_source(str(source_path)))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(bytecode)
    return cache_path


def temp_deployment_record(
    *, source_root: Path, runtime_commit: str, source_digest: str
) -> verifier.DeploymentRecord:
    return dataclasses.replace(
        verifier.parse_deployment_record(valid_deployment_record()),
        runtime_commit=runtime_commit,
        source_digest=source_digest,
        source_root=source_root,
    )


def fake_deployed_imports(*, source_digest: str):
    return types.SimpleNamespace(
        validate_provider_home_shape=lambda _path: None,
        stage_d_source_digest=lambda _path: source_digest,
        authority_root=lambda: Path(TERMINATION_ROOT),
        get_completion_authority=lambda: None,
    )


class ProcessCleanupSafetyTests(unittest.TestCase):
    def test_cleanup_never_signals_a_reaped_or_disarmed_process_group(self):
        process = mock.Mock(pid=424242)
        cleanup = AnchoredProcessGroupCleanup()
        cleanup.arm(process)

        process.poll.return_value = 0
        with mock.patch.object(os, "getpgid") as getpgid, mock.patch.object(
            os, "killpg"
        ) as killpg:
            cleanup()
        getpgid.assert_not_called()
        killpg.assert_not_called()

        process.poll.return_value = None
        cleanup.disarm()
        with mock.patch.object(os, "getpgid") as getpgid, mock.patch.object(
            os, "killpg"
        ) as killpg:
            cleanup()
        getpgid.assert_not_called()
        killpg.assert_not_called()


class CanonicalJsonTests(unittest.TestCase):
    def test_canonical_json_sorts_keys_and_preserves_utf8(self):
        self.assertEqual(
            verifier.canonical_json_bytes({"z": 1, "a": "中"}),
            b'{"a":"\xe4\xb8\xad","z":1}',
        )

    def test_sha256_digest_uses_prefixed_lowercase_hex(self):
        self.assertEqual(
            verifier.sha256_digest(b"abc"),
            "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )


class DeployedSourceVerificationTests(unittest.TestCase):
    SOURCE_DIGEST = "sha256:" + "a" * 64

    def make_repository(self, root: Path) -> tuple[Path, str]:
        repository = root / "deployed-source"
        commit = initialize_temp_git(repository)
        return repository, commit

    def verify_with_fake_imports(
        self,
        record: verifier.DeploymentRecord,
        *,
        source_digest: str | None = None,
    ) -> dict[str, object]:
        imports = fake_deployed_imports(
            source_digest=self.SOURCE_DIGEST if source_digest is None else source_digest
        )
        with mock.patch.object(
            verifier,
            "_import_deployed_runtime",
            return_value=imports,
            create=True,
        ):
            return verifier.verify_deployed_source(record)

    def test_clean_exact_commit_without_remotes_accepts_and_every_git_call_is_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, commit = self.make_repository(Path(temporary))
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            real_popen = subprocess.Popen
            observed_calls: list[tuple[tuple[str, ...], dict[str, object]]] = []

            def capture_popen(command, **kwargs):
                observed_calls.append((tuple(command), dict(kwargs)))
                return real_popen(command, **kwargs)

            with mock.patch.object(verifier.subprocess, "Popen", side_effect=capture_popen):
                result = self.verify_with_fake_imports(record)

            self.assertEqual(
                result,
                {
                    "record_type": "stage-d-deployed-source-verification-v1",
                    "status": "pass",
                    "path": str(repository),
                    "runtime_commit": commit,
                    "git_head": commit,
                    "git_status": "clean",
                    "git_remote_count": 0,
                    "stage_d_source_digest": self.SOURCE_DIGEST,
                },
            )
            self.assertGreaterEqual(len(observed_calls), 4)
            for command, kwargs in observed_calls:
                self.assertEqual(command[0], "/usr/bin/git")
                self.assertEqual(command[1:3], ("-c", f"safe.directory={repository}"))
                self.assertEqual(command[3:5], ("-C", str(repository)))
                self.assertEqual(kwargs.get("stdin"), subprocess.DEVNULL)
                self.assertEqual(kwargs.get("stdout"), subprocess.PIPE)
                self.assertEqual(kwargs.get("stderr"), subprocess.PIPE)
                self.assertIs(kwargs.get("close_fds"), True)
                self.assertIs(kwargs.get("start_new_session"), True)
                self.assertEqual(
                    kwargs.get("env"), {"LC_ALL": "C", "PATH": "/usr/bin:/bin"}
                )
                self.assertNotIn("text", kwargs)

    def test_source_git_stdout_is_hard_bounded_while_draining(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, _commit = self.make_repository(Path(temporary))
            for index in range(8):
                run_temp_git(
                    repository,
                    "branch",
                    f"bounded-output-{index}-" + "x" * 24,
                )
            with mock.patch.object(
                verifier, "_MAX_SOURCE_GIT_STDOUT_BYTES", 64, create=True
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^source-git-output-too-large$"
            ):
                verifier._run_source_git(
                    repository, "for-each-ref", "--format=%(refname)"
                )

    def test_source_git_stderr_is_hard_bounded_while_draining(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, _commit = self.make_repository(root)
            helper = root / "noisy-git-helper.py"
            helper.write_text(
                "#!/usr/bin/python3\n"
                "import sys\n"
                "sys.stderr.buffer.write(b'x' * 4096)\n"
                "sys.stderr.buffer.flush()\n",
                encoding="utf-8",
            )
            helper.chmod(0o755)
            run_temp_git(repository, "config", "alias.noisy", f"!{helper}")
            with mock.patch.object(
                verifier, "_MAX_SOURCE_GIT_STDERR_BYTES", 64, create=True
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^source-git-output-too-large$"
            ):
                verifier._run_source_git(repository, "noisy")

    def test_source_git_timeout_kills_helper_and_its_child_before_returning(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, _commit = self.make_repository(root)
            state_path = root / "git-process-group.txt"
            helper = root / "hanging-git-helper.py"
            helper.write_text(
                "#!/usr/bin/python3\n"
                "import os, subprocess, sys, time\n"
                "from pathlib import Path\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(2)'], stdin=subprocess.DEVNULL, "
                "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                f"Path({str(state_path)!r}).write_text("
                "f'{os.getpid()} {os.getpgrp()} {child.pid}', encoding='ascii')\n"
                "time.sleep(1.5)\n",
                encoding="utf-8",
            )
            helper.chmod(0o755)
            run_temp_git(repository, "config", "alias.hang", f"!{helper}")
            real_popen = verifier.subprocess.Popen
            process_cleanup = AnchoredProcessGroupCleanup()
            self.addCleanup(process_cleanup)

            def capture_popen(command, **kwargs):
                process = real_popen(command, **kwargs)
                process_cleanup.arm(process)
                return process

            started = time.monotonic()
            with mock.patch.object(
                verifier.subprocess, "Popen", side_effect=capture_popen
            ), mock.patch.object(
                verifier, "_SOURCE_GIT_TIMEOUT_SECONDS", 0.25, create=True
            ), mock.patch.object(
                verifier, "_SOURCE_GIT_TERMINATION_CONFIRM_SECONDS", 2.0, create=True
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^source-git-timeout$"
            ):
                verifier._run_source_git(repository, "hang")
            elapsed = time.monotonic() - started
            _helper_pid, process_group, _child_pid = (
                int(item) for item in state_path.read_text(encoding="ascii").split()
            )
            self.assertLess(elapsed, 1.25)
            self.assertNotEqual(process_group, os.getpgrp())
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)
            process_cleanup.disarm()

    def test_source_git_success_waits_for_the_entire_process_group(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, _commit = self.make_repository(root)
            state_path = root / "git-success-process-group.txt"
            helper = root / "background-git-helper.py"
            helper.write_text(
                "#!/usr/bin/python3\n"
                "import os, subprocess, sys\n"
                "from pathlib import Path\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(2)'], stdin=subprocess.DEVNULL, "
                "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                f"Path({str(state_path)!r}).write_text("
                "f'{os.getpgrp()} {child.pid}', encoding='ascii')\n",
                encoding="utf-8",
            )
            helper.chmod(0o755)
            run_temp_git(repository, "config", "alias.background", f"!{helper}")
            real_popen = verifier.subprocess.Popen
            process_cleanup = AnchoredProcessGroupCleanup()
            self.addCleanup(process_cleanup)

            def capture_popen(command, **kwargs):
                process = real_popen(command, **kwargs)
                process_cleanup.arm(process)
                return process

            with mock.patch.object(
                verifier.subprocess, "Popen", side_effect=capture_popen
            ), mock.patch.object(
                verifier, "_SOURCE_GIT_TIMEOUT_SECONDS", 0.25, create=True
            ), mock.patch.object(
                verifier, "_SOURCE_GIT_TERMINATION_CONFIRM_SECONDS", 2.0, create=True
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^source-git-timeout$"
            ):
                verifier._run_source_git(repository, "background")
            process_group, _child_pid = (
                int(item) for item in state_path.read_text(encoding="ascii").split()
            )
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)
            process_cleanup.disarm()

    def test_source_git_success_output_requires_strict_utf8(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, _commit = self.make_repository(root)
            helper = root / "invalid-output-git-helper.py"
            helper.write_bytes(
                b"#!/usr/bin/python3\n"
                b"import sys\n"
                b"sys.stdout.buffer.write(b'\\xff')\n"
                b"sys.stdout.buffer.flush()\n"
            )
            helper.chmod(0o755)
            run_temp_git(repository, "config", "alias.invalid-output", f"!{helper}")
            with self.assertRaisesRegex(
                verifier.VerificationError, "^source-git-output-invalid$"
            ) as caught:
                verifier._run_source_git(repository, "invalid-output")
            self.assertIs(type(caught.exception), verifier.VerificationError)

    def test_wrong_head_is_rejected_before_deployed_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, _commit = self.make_repository(Path(temporary))
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit="0" * 40,
                source_digest=self.SOURCE_DIGEST,
            )
            with mock.patch.object(
                verifier,
                "_import_deployed_runtime",
                side_effect=AssertionError("imports ran before Git HEAD gate"),
                create=True,
            ), self.assertRaisesRegex(verifier.VerificationError, "source-git-head-mismatch"):
                verifier.verify_deployed_source(record)

    def test_dirty_tracked_or_untracked_source_is_rejected(self):
        mutations = (
            ("tracked", lambda repository: (repository / "tracked.txt").write_text("drift\n")),
            ("untracked", lambda repository: (repository / "untracked.txt").write_text("drift\n")),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                repository, commit = self.make_repository(Path(temporary))
                mutate(repository)
                record = temp_deployment_record(
                    source_root=repository,
                    runtime_commit=commit,
                    source_digest=self.SOURCE_DIGEST,
                )
                with self.assertRaisesRegex(verifier.VerificationError, "source-git-dirty"):
                    self.verify_with_fake_imports(record)

    def test_any_configured_remote_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, commit = self.make_repository(Path(temporary))
            run_temp_git(repository, "remote", "add", "origin", "https://example.invalid/repo.git")
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            with self.assertRaisesRegex(verifier.VerificationError, "source-git-remotes-present"):
                self.verify_with_fake_imports(record)

    def test_runtime_source_digest_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, commit = self.make_repository(Path(temporary))
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            with self.assertRaisesRegex(verifier.VerificationError, "source-digest-mismatch"):
                self.verify_with_fake_imports(record, source_digest="sha256:" + "b" * 64)

    def test_symlink_source_root_is_rejected_before_git_or_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, commit = self.make_repository(root)
            link = root / "deployed-source-link"
            link.symlink_to(repository, target_is_directory=True)
            record = temp_deployment_record(
                source_root=link,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            with mock.patch.object(
                verifier,
                "_import_deployed_runtime",
                side_effect=AssertionError("imports ran for symlink source"),
                create=True,
            ), self.assertRaisesRegex(verifier.VerificationError, "source-root-symlink"):
                verifier.verify_deployed_source(record)

    def test_record_path_must_be_the_git_repository_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, commit = self.make_repository(Path(temporary))
            nested = repository / "nested"
            nested.mkdir()
            record = temp_deployment_record(
                source_root=nested,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            with self.assertRaisesRegex(verifier.VerificationError, "source-path-mismatch"):
                self.verify_with_fake_imports(record)

    def test_fake_deployed_modules_are_loaded_from_the_exact_verified_source_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, _commit = self.make_repository(Path(temporary))
            commit = install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            result = verifier.verify_deployed_source(record)

            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["path"], str(repository))
            self.assertEqual(result["stage_d_source_digest"], self.SOURCE_DIGEST)

    def test_forbidden_deployed_module_is_blocked_before_its_body_executes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, _commit = self.make_repository(root)
            sentinel = root / "forbidden-module-executed"
            commit = install_fake_deployed_modules(
                repository,
                source_digest=self.SOURCE_DIGEST,
                forbidden_adapter_body=(
                    "from pathlib import Path\n"
                    f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n"
                ),
            )
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            with self.assertRaisesRegex(
                verifier.VerificationError, "deployed-import-forbidden"
            ):
                verifier.verify_deployed_source(record)
            self.assertFalse(sentinel.exists(), "forbidden adapter module body executed")
            self.assertFalse(
                any(name.startswith("_stage_d_deployed_") for name in sys.modules)
            )


class ProviderHomeVerificationTests(unittest.TestCase):
    SOURCE_DIGEST = "sha256:" + "c" * 64
    CREDENTIAL_BYTES = b'{"token":"CREDENTIAL-SENTINEL","account":"private"}'
    CREDENTIAL_DIGEST = "sha256:bdd31e0684530aeb24bb89c3fbda896b52306d7f1dcba364737b8f927a8a0c12"
    HOME_DIGEST = "sha256:a793b543673d57f253e316f086f2dd33087027c7b756bbd45dc87096475a6b66"

    def prepare_verified_home(
        self, root: Path
    ) -> tuple[verifier.DeploymentRecord, types.SimpleNamespace, Path]:
        repository = root / "deployed-source"
        commit = initialize_temp_git(repository)
        home = root / "provider-home"
        home.mkdir(mode=0o700)
        credential = home / "auth.json"
        credential.write_bytes(self.CREDENTIAL_BYTES)
        credential.chmod(0o600)

        def validate_shape(path: Path) -> dict[str, object]:
            self.assertEqual(path, home)
            return {
                "allowed_files": ("auth.json",),
                "file_count": 1,
                "total_bytes": 51,
                "digest": self.HOME_DIGEST,
            }

        imports = fake_deployed_imports(source_digest=self.SOURCE_DIGEST)
        imports.validate_provider_home_shape = validate_shape
        record = dataclasses.replace(
            temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            ),
            provider_home=home,
            provider_home_digest=self.HOME_DIGEST,
            provider_home_allowed_files=("auth.json",),
            provider_home_file_count=1,
            provider_home_total_bytes=51,
        )
        with mock.patch.object(
            verifier, "_import_deployed_runtime", return_value=imports
        ):
            verifier.verify_deployed_source(record)
        return record, imports, home

    @contextlib.contextmanager
    def simulated_deployed_identity(self):
        real_scan = verifier.scan_directory_twice

        def scan_as_deployed_identity(
            path: Path,
            *,
            expected_uid: int,
            expected_gid: int,
            expected_mode: int,
            deployed_validator,
        ):
            self.assertEqual(expected_uid, 997)
            self.assertEqual(expected_gid, 988)
            self.assertEqual(expected_mode, 0o700)
            observed = real_scan(
                path,
                expected_uid=os.getuid(),
                expected_gid=os.getgid(),
                expected_mode=expected_mode,
                deployed_validator=deployed_validator,
            )
            files = tuple(
                dataclasses.replace(fact, uid=997, gid=988) for fact in observed.files
            )
            yield_value = dataclasses.replace(observed, uid=997, gid=988, files=files)
            return yield_value

        with mock.patch.object(
            verifier, "scan_directory_twice", side_effect=scan_as_deployed_identity
        ):
            yield

    def test_exact_home_shape_and_hashed_bytes_emit_only_closed_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            record, imports, home = self.prepare_verified_home(Path(temporary))
            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ), self.simulated_deployed_identity():
                result = verifier.verify_provider_home(record)

            self.assertEqual(
                result,
                {
                    "record_type": "stage-d-provider-home-verification-v1",
                    "status": "pass",
                    "path": str(home),
                    "uid": 997,
                    "gid": 988,
                    "mode": "0700",
                    "allowed_files": ["auth.json"],
                    "file_count": 1,
                    "total_bytes": 51,
                    "digest": self.HOME_DIGEST,
                    "credential_file": {
                        "name": "auth.json",
                        "uid": 997,
                        "gid": 988,
                        "mode": "0600",
                        "link_count": 1,
                        "size": 51,
                        "digest": self.CREDENTIAL_DIGEST,
                    },
                    "credential_file_hashed": True,
                    "credential_semantics_inspected": False,
                    "credential_content_emitted": False,
                },
            )
            serialized = verifier.canonical_json_bytes(result).decode("utf-8")
            for forbidden in (
                "CREDENTIAL-SENTINEL",
                '"token"',
                '"account"',
                "authenticated",
                "authentication_status",
                self.CREDENTIAL_BYTES[:12].decode("ascii"),
            ):
                with self.subTest(forbidden=forbidden):
                    self.assertNotIn(forbidden, serialized)

    def test_home_record_size_digest_inventory_and_count_must_match_scans(self):
        mutations = (
            ("allowed", {"provider_home_allowed_files": ("auth.json", "config.toml")}),
            ("count", {"provider_home_file_count": 2}),
            ("size", {"provider_home_total_bytes": 52}),
            ("digest", {"provider_home_digest": "sha256:" + "0" * 64}),
        )
        for label, changes in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                record, imports, _home = self.prepare_verified_home(Path(temporary))
                record = dataclasses.replace(record, **changes)
                with mock.patch.object(
                    verifier, "_import_deployed_runtime", return_value=imports
                ), self.simulated_deployed_identity(), self.assertRaisesRegex(
                    verifier.VerificationError, "provider-home-record-mismatch"
                ):
                    verifier.verify_provider_home(record)

    def test_wrong_scanned_owner_is_rejected_even_if_scanner_seam_returns_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            record, imports, _home = self.prepare_verified_home(Path(temporary))
            real_scan = verifier.scan_directory_twice

            def wrong_owner(*args, **kwargs):
                observed = real_scan(
                    args[0],
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                    deployed_validator=kwargs["deployed_validator"],
                )
                files = tuple(
                    dataclasses.replace(fact, uid=998, gid=988) for fact in observed.files
                )
                return dataclasses.replace(observed, uid=998, gid=988, files=files)

            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ), mock.patch.object(
                verifier, "scan_directory_twice", side_effect=wrong_owner
            ), self.assertRaisesRegex(
                verifier.VerificationError, "provider-home-observation-invalid"
            ):
                verifier.verify_provider_home(record)

    def test_change_during_fake_deployed_validator_is_rejected_by_second_real_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            record, imports, home = self.prepare_verified_home(Path(temporary))
            credential = home / "auth.json"

            def mutate_shape(_path: Path) -> dict[str, object]:
                before = credential.stat()
                credential.write_bytes(b"x" * 51)
                credential.chmod(0o600)
                os.utime(
                    credential,
                    ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000),
                )
                return {
                    "allowed_files": ("auth.json",),
                    "file_count": 1,
                    "total_bytes": 51,
                    "digest": self.HOME_DIGEST,
                }

            imports.validate_provider_home_shape = mutate_shape
            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ), self.simulated_deployed_identity(), self.assertRaisesRegex(
                verifier.VerificationError,
                "deployed-shape-mismatch|directory-scan-changed|directory-changed-during-scan",
            ):
                verifier.verify_provider_home(record)


class AuthorityVerificationTests(unittest.TestCase):
    SOURCE_DIGEST = "sha256:" + "d" * 64
    KEY_ID = "sha256:" + "a" * 64
    LEDGER_HEAD = "sha256:" + "b" * 64

    @classmethod
    def setUpClass(cls):
        verifier.install_socket_audit_hook()

    def valid_raw_probe(self) -> dict[str, object]:
        return {
            "status": "ok",
            "authority_id": "ghb-completion-authority-v1",
            "algorithm": "external-hmac-sha256-v1",
            "key_id": self.KEY_ID,
            "ledger_head": self.LEDGER_HEAD,
            "ready": True,
            "append_only": True,
        }

    def prepare_verified_record(
        self, root: Path, probe_details=None
    ) -> tuple[verifier.DeploymentRecord, types.SimpleNamespace]:
        repository = root / "deployed-source"
        commit = initialize_temp_git(repository)
        record = temp_deployment_record(
            source_root=repository,
            runtime_commit=commit,
            source_digest=self.SOURCE_DIGEST,
        )
        imports = fake_deployed_imports(source_digest=self.SOURCE_DIGEST)
        authority = types.SimpleNamespace(
            probe_details=(
                (lambda: self.valid_raw_probe())
                if probe_details is None
                else probe_details
            )
        )
        imports.get_completion_authority = lambda: authority
        imports.authority_root = lambda: record.termination_root
        with mock.patch.object(
            verifier, "_import_deployed_runtime", return_value=imports
        ):
            verifier.verify_deployed_source(record)
        return record, imports

    def test_raw_probe_projection_accepts_only_the_seven_typed_authority_fields(self):
        self.assertEqual(
            verifier.closed_authority_projection(self.valid_raw_probe()),
            self.valid_raw_probe(),
        )

    def test_raw_probe_projection_rejects_missing_extra_and_natural_language_fields(self):
        mutations = []
        for field in self.valid_raw_probe():
            value = self.valid_raw_probe()
            value.pop(field)
            mutations.append((f"missing-{field}", value))
        extra = self.valid_raw_probe()
        extra["summary"] = "Authority is healthy and ready"
        mutations.append(("natural-language-summary", extra))
        unknown = self.valid_raw_probe()
        unknown["socket_response"] = {"raw": "private"}
        mutations.append(("raw-extra", unknown))
        for label, value in mutations:
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "authority-probe-fields-invalid"
            ):
                verifier.closed_authority_projection(value)

    def test_raw_probe_projection_rejects_identity_digest_and_readiness_drift(self):
        mutations = (
            ("status", "pass", "authority-probe-status-invalid"),
            ("authority_id", "operator-summary", "authority-probe-identity-invalid"),
            ("algorithm", "sha256", "authority-probe-algorithm-invalid"),
            ("key_id", "sha256:ABC", "authority-probe-key-id-invalid"),
            ("ledger_head", "sha256:" + "0" * 63, "authority-probe-ledger-head-invalid"),
            ("ready", False, "authority-probe-not-ready"),
            ("ready", 1, "authority-probe-not-ready"),
            ("append_only", False, "authority-probe-not-append-only"),
            ("append_only", 1, "authority-probe-not-append-only"),
        )
        for field, replacement, error in mutations:
            value = self.valid_raw_probe()
            value[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.closed_authority_projection(value)

    def test_verified_authority_emits_only_closed_projection_and_canonical_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            record, imports = self.prepare_verified_record(Path(temporary))
            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ):
                result = verifier.verify_authority(record)

        expected_projection = {
            "record_type": "stage-d-private-authority-probe-v1",
            "status": "pass",
            "authority_root": TERMINATION_ROOT,
            "authority_id": "ghb-completion-authority-v1",
            "algorithm": "external-hmac-sha256-v1",
            "key_id": self.KEY_ID,
            "ledger_head": self.LEDGER_HEAD,
            "ready": True,
            "append_only": True,
            "client_uid": 997,
            "client_gid": 988,
            "supplementary_groups": [],
            "provider_calls": 0,
        }
        self.assertEqual(
            result,
            {
                **expected_projection,
                "authority_probe_digest": "sha256:8dab21855d6d225f3cece415c13a81014d05626e87a1673bd32afbe31c7abf54",
            },
        )
        self.assertEqual(
            result["authority_probe_digest"],
            verifier.sha256_digest(verifier.canonical_json_bytes(expected_projection)),
        )
        serialized = verifier.canonical_json_bytes(result).decode("utf-8")
        for forbidden in ("summary", "socket_response", "raw", "healthy"):
            self.assertNotIn(forbidden, serialized)

    def test_wrong_deployed_authority_root_is_rejected_before_probe(self):
        with tempfile.TemporaryDirectory() as temporary:
            probe = mock.Mock(return_value=self.valid_raw_probe())
            record, imports = self.prepare_verified_record(Path(temporary), probe)
            imports.authority_root = lambda: Path("/tmp/wrong-authority")
            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ), self.assertRaisesRegex(
                verifier.VerificationError, "authority-root-mismatch"
            ):
                verifier.verify_authority(record)
            probe.assert_not_called()

    def test_authority_requires_preinstalled_socket_audit_hook(self):
        with tempfile.TemporaryDirectory() as temporary:
            probe = mock.Mock(return_value=self.valid_raw_probe())
            record, _imports = self.prepare_verified_record(Path(temporary), probe)
            with mock.patch.object(verifier, "_socket_audit_hook_installed", False), self.assertRaisesRegex(
                verifier.VerificationError, "socket-audit-hook-required"
            ):
                verifier.verify_authority(record)
            probe.assert_not_called()

    def test_fake_probe_attempting_af_inet_is_stopped_by_audit_hook(self):
        def probe_over_inet():
            opened = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            opened.close()
            return self.valid_raw_probe()

        with tempfile.TemporaryDirectory() as temporary:
            record, imports = self.prepare_verified_record(
                Path(temporary), probe_over_inet
            )
            with mock.patch.object(
                verifier, "_import_deployed_runtime", return_value=imports
            ), self.assertRaisesRegex(
                verifier.VerificationError, "network-family-forbidden"
            ):
                verifier.verify_authority(record)


class DeployedImportReviewRegressionTests(unittest.TestCase):
    SOURCE_DIGEST = "sha256:" + "e" * 64
    HOME_DIGEST = ProviderHomeVerificationTests.HOME_DIGEST
    CREDENTIAL_BYTES = ProviderHomeVerificationTests.CREDENTIAL_BYTES
    NAMESPACE_PREFIX = "_stage_d_deployed_"

    @classmethod
    def setUpClass(cls):
        verifier.install_socket_audit_hook()

    def prepare_cached_fixture(
        self, root: Path
    ) -> tuple[verifier.DeploymentRecord, types.SimpleNamespace, dict[str, str]]:
        repository = root / "deployed-source"
        commit = initialize_temp_git(repository)
        home = root / "provider-home"
        home.mkdir(mode=0o700)
        credential = home / "auth.json"
        credential.write_bytes(self.CREDENTIAL_BYTES)
        credential.chmod(0o600)
        digest_state = {"value": self.SOURCE_DIGEST}
        raw_probe = {
            "status": "ok",
            "authority_id": "ghb-completion-authority-v1",
            "algorithm": "external-hmac-sha256-v1",
            "key_id": "sha256:" + "a" * 64,
            "ledger_head": "sha256:" + "b" * 64,
            "ready": True,
            "append_only": True,
        }
        authority = types.SimpleNamespace(probe_details=lambda: dict(raw_probe))
        imports = types.SimpleNamespace(
            validate_provider_home_shape=lambda _path: {
                "allowed_files": ("auth.json",),
                "file_count": 1,
                "total_bytes": 51,
                "digest": self.HOME_DIGEST,
            },
            stage_d_source_digest=lambda _path: digest_state["value"],
            authority_root=lambda: Path(TERMINATION_ROOT),
            get_completion_authority=lambda: authority,
        )
        record = dataclasses.replace(
            temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            ),
            provider_home=home,
            provider_home_digest=self.HOME_DIGEST,
            provider_home_allowed_files=("auth.json",),
            provider_home_file_count=1,
            provider_home_total_bytes=51,
        )
        with mock.patch.object(
            verifier, "_import_deployed_runtime", return_value=imports
        ):
            verifier.verify_deployed_source(record)
        return record, imports, digest_state

    @contextlib.contextmanager
    def provider_identity_seam(self):
        real_scan = verifier.scan_directory_twice

        def scan_as_deployed(
            path: Path,
            *,
            expected_uid: int,
            expected_gid: int,
            expected_mode: int,
            deployed_validator,
        ):
            self.assertEqual((expected_uid, expected_gid), (997, 988))
            observed = real_scan(
                path,
                expected_uid=os.getuid(),
                expected_gid=os.getgid(),
                expected_mode=expected_mode,
                deployed_validator=deployed_validator,
            )
            return dataclasses.replace(
                observed,
                uid=997,
                gid=988,
                files=tuple(
                    dataclasses.replace(fact, uid=997, gid=988)
                    for fact in observed.files
                ),
            )

        with mock.patch.object(
            verifier, "scan_directory_twice", side_effect=scan_as_deployed
        ):
            yield

    def mutate_source(
        self,
        label: str,
        record: verifier.DeploymentRecord,
        digest_state: dict[str, str],
    ) -> str:
        repository = record.source_root
        if label == "dirty":
            (repository / "tracked.txt").write_text("dirty after source pass\n", encoding="utf-8")
            return "source-git-dirty"
        if label == "head":
            (repository / "tracked.txt").write_text("new committed head\n", encoding="utf-8")
            run_temp_git(repository, "add", "tracked.txt")
            run_temp_git(repository, "commit", "--quiet", "-m", "head drift")
            return "source-git-head-mismatch"
        if label == "remote":
            run_temp_git(
                repository,
                "remote",
                "add",
                "origin",
                "https://example.invalid/drift.git",
            )
            return "source-git-remotes-present"
        if label == "digest":
            digest_state["value"] = "sha256:" + "f" * 64
            return "source-digest-mismatch"
        raise AssertionError(label)

    def test_provider_and_authority_revalidate_every_source_fact_after_prior_pass(self):
        for consumer in ("provider", "authority"):
            for drift in ("dirty", "head", "remote", "digest"):
                with self.subTest(consumer=consumer, drift=drift), tempfile.TemporaryDirectory() as temporary:
                    record, imports, digest_state = self.prepare_cached_fixture(Path(temporary))
                    expected_error = self.mutate_source(drift, record, digest_state)
                    with mock.patch.object(
                        verifier, "_import_deployed_runtime", return_value=imports
                    ):
                        if consumer == "provider":
                            with self.provider_identity_seam(), self.assertRaisesRegex(
                                verifier.VerificationError, expected_error
                            ):
                                verifier.verify_provider_home(record)
                        else:
                            with self.assertRaisesRegex(
                                verifier.VerificationError, expected_error
                            ):
                                verifier.verify_authority(record)

    def test_preexisting_approved_or_forbidden_same_prefix_module_is_rejected(self):
        injected_names = (
            self.NAMESPACE_PREFIX + "attacker.tools.ghb_phase1b.codex_bridge",
            self.NAMESPACE_PREFIX + "attacker.tools.ghb_phase1b.adapter",
        )
        for injected_name in injected_names:
            with self.subTest(name=injected_name), tempfile.TemporaryDirectory() as temporary:
                repository = Path(temporary) / "deployed-source"
                initialize_temp_git(repository)
                commit = install_fake_deployed_modules(
                    repository, source_digest=self.SOURCE_DIGEST
                )
                record = temp_deployment_record(
                    source_root=repository,
                    runtime_commit=commit,
                    source_digest=self.SOURCE_DIGEST,
                )
                sys.modules[injected_name] = types.ModuleType(injected_name)
                try:
                    with self.assertRaisesRegex(
                        verifier.VerificationError,
                        "deployed-import-namespace-contaminated",
                    ):
                        verifier.verify_deployed_source(record)
                finally:
                    sys.modules.pop(injected_name, None)

    def test_preexisting_top_level_tools_prefix_is_rejected(self):
        injected_names = (
            "tools",
            "tools.ghb_phase1b",
            "tools.ghb_phase1b.stale",
        )
        for injected_name in injected_names:
            with self.subTest(name=injected_name), tempfile.TemporaryDirectory() as temporary:
                repository = Path(temporary) / "deployed-source"
                initialize_temp_git(repository)
                commit = install_fake_deployed_modules(
                    repository, source_digest=self.SOURCE_DIGEST
                )
                record = temp_deployment_record(
                    source_root=repository,
                    runtime_commit=commit,
                    source_digest=self.SOURCE_DIGEST,
                )
                original = sys.modules.get(injected_name)
                sys.modules[injected_name] = types.ModuleType(injected_name)
                try:
                    with self.assertRaisesRegex(
                        verifier.VerificationError,
                        "deployed-import-top-level-contaminated",
                    ):
                        verifier.verify_deployed_source(record)
                finally:
                    if original is None:
                        sys.modules.pop(injected_name, None)
                    else:
                        sys.modules[injected_name] = original

    def test_top_level_tools_fallback_is_blocked_without_import_residue(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            bridge = repository / "tools/ghb_phase1b/codex_bridge.py"
            bridge.write_text(
                "try:\n"
                "    from .compat_bridge import validate_provider_home_shape\n"
                "except ImportError:\n"
                "    import sys\n"
                "    from pathlib import Path\n"
                "    source_root = str(Path(__file__).resolve().parents[2])\n"
                "    if source_root not in sys.path:\n"
                "        sys.path.insert(0, source_root)\n"
                "    from tools.ghb_phase1b.fallback_bridge import validate_provider_home_shape\n",
                encoding="utf-8",
            )
            (repository / "tools/ghb_phase1b/compat_bridge.py").write_text(
                "raise ImportError('force compatibility fallback')\n", encoding="utf-8"
            )
            run_temp_git(repository, "add", "tools/ghb_phase1b")
            run_temp_git(repository, "commit", "--quiet", "-m", "top-level fallback fixture")
            commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            fallback_root = root / "fallback-root"
            fallback_package = fallback_root / "tools/ghb_phase1b"
            fallback_package.mkdir(parents=True)
            (fallback_root / "tools/__init__.py").write_text("", encoding="utf-8")
            (fallback_package / "__init__.py").write_text("", encoding="utf-8")
            sentinel = root / "top-level-fallback-executed"
            (fallback_package / "fallback_bridge.py").write_text(
                "from pathlib import Path\n"
                f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n"
                "def validate_provider_home_shape(path): return {}\n",
                encoding="utf-8",
            )

            original_tools = {
                name: module
                for name, module in sys.modules.items()
                if name == "tools" or name.startswith("tools.ghb_phase1b")
            }
            for name in tuple(original_tools):
                sys.modules.pop(name, None)
            sys.path.insert(0, str(fallback_root))
            observed_error = None
            try:
                try:
                    verifier.verify_deployed_source(record)
                except verifier.VerificationError as error:
                    observed_error = str(error)
                self.assertFalse(sentinel.exists(), "top-level fallback body executed")
                self.assertFalse(
                    any(
                        name == "tools" or name.startswith("tools.ghb_phase1b")
                        for name in sys.modules
                    ),
                    "top-level fallback imports remained in sys.modules",
                )
                self.assertNotIn(
                    str(repository), sys.path, "fallback source root remained in sys.path"
                )
                self.assertEqual(
                    observed_error, "deployed-import-top-level-forbidden"
                )
            finally:
                sys.path.remove(str(fallback_root))
                for name in tuple(sys.modules):
                    if name == "tools" or name.startswith("tools.ghb_phase1b"):
                        sys.modules.pop(name, None)
                sys.modules.update(original_tools)
                while str(repository) in sys.path:
                    sys.path.remove(str(repository))

    def test_deployed_body_cannot_seed_top_level_tools_or_leave_residue(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository = Path(temporary) / "deployed-source"
            initialize_temp_git(repository)
            install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            bridge = repository / "tools/ghb_phase1b/codex_bridge.py"
            bridge.write_text(
                "import sys\n"
                "import types\n"
                "sys.modules['tools'] = types.ModuleType('tools')\n"
                "def validate_provider_home_shape(path): return {}\n",
                encoding="utf-8",
            )
            run_temp_git(repository, "add", "tools/ghb_phase1b/codex_bridge.py")
            run_temp_git(repository, "commit", "--quiet", "-m", "top-level seed fixture")
            commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            original_tools = {
                name: module
                for name, module in sys.modules.items()
                if name == "tools" or name.startswith("tools.ghb_phase1b")
            }
            for name in tuple(original_tools):
                sys.modules.pop(name, None)
            observed_error = None
            residue: tuple[str, ...] = ()
            try:
                try:
                    verifier.verify_deployed_source(record)
                except verifier.VerificationError as error:
                    observed_error = str(error)
                residue = tuple(
                    name
                    for name in sys.modules
                    if name == "tools" or name.startswith("tools.ghb_phase1b")
                )
            finally:
                for name in tuple(sys.modules):
                    if name == "tools" or name.startswith("tools.ghb_phase1b"):
                        sys.modules.pop(name, None)
                sys.modules.update(original_tools)

            self.assertEqual(residue, (), "deployed top-level module residue remained")
            self.assertEqual(observed_error, "deployed-import-top-level-residue")
            self.assertFalse(
                any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
            )

    def test_wrong_origin_module_body_never_executes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            commit = install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            sentinel = root / "wrong-origin-executed"
            wrong_module = root / "wrong-codex-bridge.py"
            wrong_module.write_text(
                "from pathlib import Path\n"
                f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n"
                "def validate_provider_home_shape(path): return {}\n",
                encoding="utf-8",
            )
            real_find_spec = verifier.importlib.machinery.PathFinder.find_spec

            def redirect_codex_bridge(fullname, path=None, target=None):
                if fullname.endswith(".tools.ghb_phase1b.codex_bridge"):
                    return importlib.util.spec_from_file_location(fullname, wrong_module)
                return real_find_spec(fullname, path, target)

            with mock.patch.object(
                verifier.importlib.machinery.PathFinder,
                "find_spec",
                side_effect=redirect_codex_bridge,
            ):
                result = verifier.verify_deployed_source(record)
            self.assertEqual(result["status"], "pass")
            self.assertFalse(sentinel.exists(), "wrong-origin module body executed")
            self.assertFalse(
                any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
            )

    def test_same_root_alias_cannot_select_the_codex_bridge_body(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            sentinel = root / "same-root-alias-executed"
            alias = repository / "tools/ghb_phase1b/alias.py"
            alias.write_text(
                "from pathlib import Path\n"
                f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n"
                "def validate_provider_home_shape(path): return {}\n",
                encoding="utf-8",
            )
            run_temp_git(repository, "add", "tools/ghb_phase1b/alias.py")
            run_temp_git(repository, "commit", "--quiet", "-m", "tracked alias fixture")
            commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            real_find_spec = verifier.importlib.machinery.PathFinder.find_spec

            def select_same_root_alias(fullname, path=None, target=None):
                if fullname.endswith(".tools.ghb_phase1b.codex_bridge"):
                    return importlib.util.spec_from_file_location(fullname, alias)
                return real_find_spec(fullname, path, target)

            with mock.patch.object(
                verifier.importlib.machinery.PathFinder,
                "find_spec",
                side_effect=select_same_root_alias,
            ):
                result = verifier.verify_deployed_source(record)
            self.assertEqual(result["status"], "pass")
            self.assertFalse(sentinel.exists(), "same-root alias body executed")

    def test_custom_loader_cannot_execute_despite_declaring_the_exact_origin(self):
        class SentinelLoader:
            def __init__(self, sentinel: Path):
                self.sentinel = sentinel

            def create_module(self, _spec):
                return None

            def exec_module(self, module):
                self.sentinel.write_text("executed", encoding="utf-8")
                module.validate_provider_home_shape = lambda _path: {}

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            commit = install_fake_deployed_modules(
                repository, source_digest=self.SOURCE_DIGEST
            )
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )
            sentinel = root / "custom-loader-executed"
            exact_bridge = repository / "tools/ghb_phase1b/codex_bridge.py"
            real_find_spec = verifier.importlib.machinery.PathFinder.find_spec

            def select_custom_loader(fullname, path=None, target=None):
                if fullname.endswith(".tools.ghb_phase1b.codex_bridge"):
                    return importlib.util.spec_from_loader(
                        fullname,
                        SentinelLoader(sentinel),
                        origin=str(exact_bridge),
                    )
                return real_find_spec(fullname, path, target)

            with mock.patch.object(
                verifier.importlib.machinery.PathFinder,
                "find_spec",
                side_effect=select_custom_loader,
            ):
                result = verifier.verify_deployed_source(record)
            self.assertEqual(result["status"], "pass")
            self.assertFalse(sentinel.exists(), "custom loader body executed")

    def prepare_ignored_pyc_fixture(
        self, root: Path, source_kind: str
    ) -> tuple[verifier.DeploymentRecord, Path, Path]:
        repository = root / "deployed-source"
        initialize_temp_git(repository)
        install_fake_deployed_modules(
            repository, source_digest=self.SOURCE_DIGEST
        )
        package = repository / "tools/ghb_phase1b"
        source_marker = root / f"{source_kind}-source-executed"
        cache_marker = root / f"{source_kind}-pyc-executed"
        marker_source = (
            "from pathlib import Path\n"
            f"Path({str(source_marker)!r}).write_text('source', encoding='utf-8')\n"
        )

        if source_kind == "module":
            source_path = package / "codex_bridge.py"
            source_path.write_text(
                marker_source
                + "def validate_provider_home_shape(path):\n"
                + "    return {'allowed_files': ('auth.json',), 'file_count': 1, 'total_bytes': 0, 'digest': 'sha256:' + '0' * 64}\n",
                encoding="utf-8",
            )
            cached_source = (
                "from pathlib import Path\n"
                f"Path({str(cache_marker)!r}).write_text('pyc', encoding='utf-8')\n"
                "def validate_provider_home_shape(path): return {'cached': True}\n"
            )
        elif source_kind == "package":
            source_path = package / "__init__.py"
            source_path.write_text(marker_source, encoding="utf-8")
            cached_source = (
                "from pathlib import Path\n"
                f"Path({str(cache_marker)!r}).write_text('pyc', encoding='utf-8')\n"
            )
        elif source_kind == "transitive":
            source_path = package / "transitive_helper.py"
            source_path.write_text(marker_source + "VALUE = 'source'\n", encoding="utf-8")
            bridge = package / "codex_bridge.py"
            bridge.write_text(
                "from . import transitive_helper\n" + bridge.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            cached_source = (
                "from pathlib import Path\n"
                f"Path({str(cache_marker)!r}).write_text('pyc', encoding='utf-8')\n"
                "VALUE = 'cached'\n"
            )
        else:
            raise AssertionError(source_kind)

        (repository / ".gitignore").write_text(
            "__pycache__/\n*.py[cod]\n", encoding="utf-8"
        )
        run_temp_git(repository, "add", ".gitignore", "tools")
        run_temp_git(repository, "commit", "--quiet", "-m", f"{source_kind} pyc fixture")
        commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
        install_ignored_timestamp_pyc(source_path, cached_source)
        self.assertEqual(
            run_temp_git(
                repository, "status", "--porcelain=v1", "--untracked-files=all"
            ).stdout,
            "",
        )
        return (
            temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            ),
            source_marker,
            cache_marker,
        )

    def assert_ignored_pyc_is_never_executed(self, source_kind: str) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            record, source_marker, cache_marker = self.prepare_ignored_pyc_fixture(
                Path(temporary), source_kind
            )
            with mock.patch.object(sys, "dont_write_bytecode", True):
                result = verifier.verify_deployed_source(record)
            self.assertEqual(result["status"], "pass")
            self.assertFalse(cache_marker.exists(), f"{source_kind} pyc was executed")
            self.assertTrue(source_marker.exists(), f"{source_kind} .py was not executed")

    def test_approved_module_ignores_valid_timestamp_pyc(self):
        self.assert_ignored_pyc_is_never_executed("module")

    def test_package_init_ignores_valid_timestamp_pyc(self):
        self.assert_ignored_pyc_is_never_executed("package")

    def test_transitive_dependency_ignores_valid_timestamp_pyc(self):
        self.assert_ignored_pyc_is_never_executed("transitive")

    def test_any_executed_source_changed_before_final_recheck_is_rejected(self):
        for source_kind, target_name in (
            ("module", "codex_bridge.py"),
            ("package", "__init__.py"),
            ("transitive", "transitive_helper.py"),
        ):
            with self.subTest(source_kind=source_kind), tempfile.TemporaryDirectory() as temporary:
                repository = Path(temporary) / "deployed-source"
                initialize_temp_git(repository)
                install_fake_deployed_modules(
                    repository, source_digest=self.SOURCE_DIGEST
                )
                package = repository / "tools/ghb_phase1b"
                if source_kind == "transitive":
                    (package / target_name).write_text("VALUE = 'source'\n", encoding="utf-8")
                    bridge = package / "codex_bridge.py"
                    bridge.write_text(
                        "from . import transitive_helper\n"
                        + bridge.read_text(encoding="utf-8"),
                        encoding="utf-8",
                    )
                (package / "frozen_inputs.py").write_text(
                    "from pathlib import Path\n"
                    f"SOURCE_DIGEST = {self.SOURCE_DIGEST!r}\n"
                    "def stage_d_source_digest(path):\n"
                    f"    target = Path(__file__).with_name({target_name!r})\n"
                    "    target.write_bytes(target.read_bytes() + b'# changed after compile\\n')\n"
                    "    return SOURCE_DIGEST\n",
                    encoding="utf-8",
                )
                run_temp_git(repository, "add", "tools")
                run_temp_git(
                    repository,
                    "commit",
                    "--quiet",
                    "-m",
                    f"{source_kind} post-compile mutation fixture",
                )
                commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
                record = temp_deployment_record(
                    source_root=repository,
                    runtime_commit=commit,
                    source_digest=self.SOURCE_DIGEST,
                )

                with self.assertRaisesRegex(
                    verifier.VerificationError, "deployed-import-source-changed"
                ):
                    verifier.verify_deployed_source(record)
                self.assertFalse(
                    any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
                )

    def test_consecutive_successes_use_unique_namespaces_and_leave_no_modules(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            import_log = root / "import-names.txt"
            commit = install_fake_deployed_modules(
                repository,
                source_digest=self.SOURCE_DIGEST,
                import_log=import_log,
            )
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            verifier.verify_deployed_source(record)
            self.assertFalse(
                any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
            )
            verifier.verify_deployed_source(record)
            self.assertFalse(
                any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
            )
            imported_names = import_log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(imported_names), 2)
            self.assertNotEqual(imported_names[0], imported_names[1])

    def test_concurrent_verifications_serialize_full_revalidation_and_cleanup(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "deployed-source"
            initialize_temp_git(repository)
            import_log = root / "concurrent-import-names.txt"
            install_fake_deployed_modules(
                repository,
                source_digest=self.SOURCE_DIGEST,
                import_log=import_log,
            )
            bridge = repository / "tools/ghb_phase1b/codex_bridge.py"
            bridge.write_text(
                "import stage_d_concurrency_probe\n"
                "stage_d_concurrency_probe.enter()\n"
                + bridge.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            run_temp_git(repository, "add", "tools/ghb_phase1b/codex_bridge.py")
            run_temp_git(repository, "commit", "--quiet", "-m", "concurrency fixture")
            commit = run_temp_git(repository, "rev-parse", "HEAD").stdout.strip()
            record = temp_deployment_record(
                source_root=repository,
                runtime_commit=commit,
                source_digest=self.SOURCE_DIGEST,
            )

            first_import_entered = threading.Event()
            release_first_import = threading.Event()
            second_verification_attempted = threading.Event()
            second_git_entered = threading.Event()
            probe_lock = threading.Lock()
            probe_entries = 0
            probe = types.ModuleType("stage_d_concurrency_probe")

            def enter_probe():
                nonlocal probe_entries
                with probe_lock:
                    probe_entries += 1
                    ordinal = probe_entries
                if ordinal == 1:
                    first_import_entered.set()
                    if not release_first_import.wait(5):
                        raise RuntimeError("timed out waiting to release first import")

            probe.enter = enter_probe
            real_verify_once = verifier._verify_deployed_source_once
            real_run_source_git = verifier._run_source_git

            def observe_verify_once(candidate_record):
                if threading.current_thread().name == "task4-second-verification":
                    second_verification_attempted.set()
                return real_verify_once(candidate_record)

            def observe_source_git(source_root, *arguments):
                if threading.current_thread().name == "task4-second-verification":
                    second_git_entered.set()
                return real_run_source_git(source_root, *arguments)

            results: list[dict[str, object]] = []
            errors: list[BaseException] = []

            def run_verification():
                try:
                    results.append(verifier.verify_deployed_source(record))
                except BaseException as error:
                    errors.append(error)

            original_probe = sys.modules.get("stage_d_concurrency_probe")
            sys.modules["stage_d_concurrency_probe"] = probe
            first = threading.Thread(
                target=run_verification, name="task4-first-verification"
            )
            second = threading.Thread(
                target=run_verification, name="task4-second-verification"
            )
            entered_while_first_active = False
            try:
                with mock.patch.object(
                    verifier,
                    "_verify_deployed_source_once",
                    side_effect=observe_verify_once,
                ), mock.patch.object(
                    verifier, "_run_source_git", side_effect=observe_source_git
                ):
                    first.start()
                    self.assertTrue(first_import_entered.wait(5))
                    second.start()
                    self.assertTrue(second_verification_attempted.wait(5))
                    entered_while_first_active = second_git_entered.wait(0.5)
                    release_first_import.set()
                    first.join(5)
                    second.join(5)
            finally:
                release_first_import.set()
                first.join(5)
                second.join(5)
                if original_probe is None:
                    sys.modules.pop("stage_d_concurrency_probe", None)
                else:
                    sys.modules["stage_d_concurrency_probe"] = original_probe

            self.assertFalse(first.is_alive() or second.is_alive())
            self.assertFalse(
                entered_while_first_active,
                "second verification entered Git before first import cleanup",
            )
            self.assertEqual(errors, [])
            self.assertEqual([result["status"] for result in results], ["pass", "pass"])
            imported_names = import_log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(imported_names), 2)
            self.assertNotEqual(imported_names[0], imported_names[1])
            self.assertFalse(
                any(name.startswith(self.NAMESPACE_PREFIX) for name in sys.modules)
            )


class ExactJsonFdTests(unittest.TestCase):
    def assert_json_invalid(self, data: bytes):
        with fd_containing(data) as read_fd:
            try:
                verifier.read_exact_json_fd(read_fd, maximum_bytes=max(len(data), 1))
            except Exception as error:
                self.assertIs(type(error), verifier.VerificationError)
                self.assertEqual(str(error), "json-invalid")
            else:
                self.fail("VerificationError('json-invalid') was not raised")

    def test_short_object_read_reaches_eof_and_parses(self):
        with fd_containing(b'{"ok":true}') as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64),
                {"ok": True},
            )

    def test_object_at_exact_size_limit_is_accepted(self):
        data = b'{"ok":true}'
        with fd_containing(data) as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=len(data)),
                {"ok": True},
            )

    def test_oversized_input_is_rejected(self):
        with fd_containing(b'{"a":123}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "input-too-large"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=8)

    def test_duplicate_json_key_is_rejected(self):
        with fd_containing(b'{"a":1,"a":2}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "duplicate-json-key"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_nested_duplicate_json_key_is_rejected(self):
        with fd_containing(b'{"outer":{"key":1,"key":2}}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "duplicate-json-key"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_trailing_json_value_is_rejected(self):
        with fd_containing(b'{"a":1}{"b":2}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_non_object_json_is_rejected(self):
        with fd_containing(b'["not", "an", "object"]') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-object-required"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_invalid_utf8_is_rejected(self):
        with fd_containing(b'{"a":"\xff"}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_non_finite_json_numbers_are_rejected(self):
        for token in (b"NaN", b"Infinity", b"-Infinity", b"1e9999"):
            with self.subTest(token=token):
                self.assert_json_invalid(b'{"value":' + token + b"}")

    def test_finite_json_float_is_accepted(self):
        with fd_containing(b'{"value":1.25}') as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64),
                {"value": 1.25},
            )

    def test_huge_json_integer_value_error_is_normalized(self):
        self.assert_json_invalid(b'{"value":' + (b"9" * 5000) + b"}")

    def test_deep_json_recursion_error_is_normalized(self):
        depth = 10000
        self.assert_json_invalid(
            b'{"value":' + (b"[" * depth) + b"0" + (b"]" * depth) + b"}"
        )

    def test_non_positive_limit_is_rejected(self):
        with fd_containing(b"{}") as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "maximum-bytes-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=0)


class InputBindingTests(unittest.TestCase):
    def test_valid_binding_is_normalized_into_a_frozen_value(self):
        binding = verifier.parse_input_binding(valid_input_binding())

        self.assertEqual(binding.run_id, "synthetic-run-001")
        self.assertEqual(binding.deployment_record_path, Path("/synthetic/deployment-record.json"))
        self.assertEqual(binding.source_root, Path(SOURCE_ROOT))
        self.assertEqual(
            binding.expected_environment,
            (
                ("LC_ALL", "C.UTF-8"),
                ("PYTHONDONTWRITEBYTECODE", "1"),
                ("PYTHONPATH", SOURCE_ROOT),
            ),
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            binding.run_id = "mutated"

    def test_binding_requires_an_object(self):
        with self.assertRaisesRegex(verifier.VerificationError, "binding-object-required"):
            verifier.parse_input_binding([])

    def test_binding_rejects_missing_and_unknown_fields(self):
        for label, mutate in (
            ("missing", lambda value: value.pop("runner_digest")),
            ("unknown", lambda value: value.__setitem__("operator_provider_home", "/tmp/home")),
        ):
            value = valid_input_binding()
            mutate(value)
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "binding-fields-invalid"
            ):
                verifier.parse_input_binding(value)


class ProcessContractTests(unittest.TestCase):
    def verify_current_process(self, **kwargs):
        function = getattr(verifier, "verify_current_process_contract", None)
        if function is None:
            self.fail("current process contract wrapper is missing")
        return function(**kwargs)

    def test_valid_process_contract_reports_closed_observed_facts(self):
        observed = verifier.verify_process_contract(
            status_text=valid_proc_status(), **valid_process_kwargs()
        )

        self.assertEqual(
            observed,
            {
                "uids": [997, 997, 997, 997],
                "gids": [988, 988, 988, 988],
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
                "environment": {
                    "LC_ALL": "C.UTF-8",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": SOURCE_ROOT,
                },
            },
        )

    def test_each_uid_and_gid_slot_has_a_distinct_closed_rejection(self):
        slots = ("real", "effective", "saved", "filesystem")
        for field, valid_id in (("Uid", 997), ("Gid", 988)):
            for index, slot in enumerate(slots):
                values = [valid_id] * 4
                values[index] += 1
                mutated = valid_proc_status().replace(
                    f"{field}:\t{valid_id}\t{valid_id}\t{valid_id}\t{valid_id}",
                    f"{field}:\t" + "\t".join(str(value) for value in values),
                )
                error = f"{field.lower()}-{slot}-mismatch"
                with self.subTest(field=field, slot=slot), self.assertRaisesRegex(
                    verifier.VerificationError, f"^{error}$"
                ):
                    verifier.verify_process_contract(
                        status_text=mutated, **valid_process_kwargs()
                    )

    def test_status_groups_and_runtime_groups_are_independently_empty(self):
        cases = (
            ("status", {"status_text": valid_proc_status().replace("Groups:\t\n", "Groups:\t44\n")}),
            ("runtime", {"groups": [44]}),
        )
        for label, overrides in cases:
            kwargs = valid_process_kwargs()
            status_text = overrides.pop("status_text", valid_proc_status())
            kwargs.update(overrides)
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "^groups-not-empty$"
            ):
                verifier.verify_process_contract(status_text=status_text, **kwargs)

    def test_each_capability_set_is_independently_zero(self):
        for field in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
            mutated = valid_proc_status().replace(
                f"{field}:\t0000000000000000", f"{field}:\t0000000000000001"
            )
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, f"^{field.lower()}-not-zero$"
            ):
                verifier.verify_process_contract(
                    status_text=mutated, **valid_process_kwargs()
                )

    def test_no_new_privileges_cwd_and_umask_are_closed(self):
        cases = (
            ("no-new-privs", {"status_text": valid_proc_status().replace("NoNewPrivs:\t1", "NoNewPrivs:\t0")}, "no-new-privs-not-one"),
            ("cwd", {"cwd": Path("/tmp")}, "cwd-mismatch"),
            ("umask", {"umask": 0o022}, "umask-mismatch"),
        )
        for label, overrides, error in cases:
            kwargs = valid_process_kwargs()
            status_text = overrides.pop("status_text", valid_proc_status())
            kwargs.update(overrides)
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, f"^{error}$"
            ):
                verifier.verify_process_contract(status_text=status_text, **kwargs)

    def test_each_expected_environment_value_has_a_distinct_rejection(self):
        for key in ("LC_ALL", "PYTHONDONTWRITEBYTECODE", "PYTHONPATH"):
            kwargs = valid_process_kwargs()
            kwargs["environment"] = dict(kwargs["environment"])
            kwargs["environment"][key] = "mutated"
            error = f"environment-{key.lower().replace('_', '-')}-mismatch"
            with self.subTest(key=key), self.assertRaisesRegex(
                verifier.VerificationError, f"^{error}$"
            ):
                verifier.verify_process_contract(
                    status_text=valid_proc_status(), **kwargs
                )

    def test_environment_is_exact_and_rejects_unknown_keys(self):
        kwargs = valid_process_kwargs()
        kwargs["environment"] = dict(kwargs["environment"])
        kwargs["environment"]["HOME"] = "/synthetic/home"
        with self.assertRaisesRegex(verifier.VerificationError, "^environment-keys-mismatch$"):
            verifier.verify_process_contract(status_text=valid_proc_status(), **kwargs)

    def test_proc_status_requires_each_field_once_and_well_formed(self):
        cases = (
            ("missing", valid_proc_status().replace("CapAmb:\t0000000000000000\n", "")),
            ("duplicate", valid_proc_status() + "Uid:\t997\t997\t997\t997\n"),
            ("malformed", valid_proc_status().replace("Uid:\t997\t997\t997\t997", "Uid:\t997\t997\t997")),
        )
        for label, status_text in cases:
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "^proc-status-invalid$"
            ):
                verifier.read_proc_status(status_text)

    def test_capability_hex_values_are_exactly_sixteen_digits(self):
        for encoded in ("0", "00000000000000000"):
            status_text = valid_proc_status().replace(
                "CapEff:\t0000000000000000", f"CapEff:\t{encoded}"
            )
            with self.subTest(encoded=encoded), self.assertRaisesRegex(
                verifier.VerificationError, "^proc-status-invalid$"
            ):
                verifier.read_proc_status(status_text)

    def test_current_process_wrapper_collects_os_facts_and_restores_umask(self):
        with tempfile.TemporaryDirectory() as directory:
            status_path = Path(directory) / "status"
            status_path.write_text(valid_proc_status(), encoding="ascii")
            synthetic_umask = SyntheticUmask(0o077)

            observed = self.verify_current_process(
                expected=verifier.parse_input_binding(valid_input_binding()),
                status_path=status_path,
                getgroups=lambda: [],
                getcwd=lambda: "/",
                environment={
                    "LC_ALL": "C.UTF-8",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": SOURCE_ROOT,
                },
                umask_function=synthetic_umask,
            )

        self.assertEqual(observed["umask"], "0077")
        self.assertEqual(synthetic_umask.calls, [0, 0o077])
        self.assertEqual(synthetic_umask.current, 0o077)

    def test_current_process_wrapper_restores_umask_when_verification_rejects(self):
        with tempfile.TemporaryDirectory() as directory:
            status_path = Path(directory) / "status"
            status_path.write_text(valid_proc_status(), encoding="ascii")
            synthetic_umask = SyntheticUmask(0o077)

            with self.assertRaisesRegex(verifier.VerificationError, "^cwd-mismatch$"):
                self.verify_current_process(
                    expected=verifier.parse_input_binding(valid_input_binding()),
                    status_path=status_path,
                    getgroups=lambda: [],
                    getcwd=lambda: "/tmp",
                    environment={
                        "LC_ALL": "C.UTF-8",
                        "PYTHONDONTWRITEBYTECODE": "1",
                        "PYTHONPATH": SOURCE_ROOT,
                    },
                    umask_function=synthetic_umask,
                )

        self.assertEqual(synthetic_umask.calls, [0, 0o077])
        self.assertEqual(synthetic_umask.current, 0o077)


class NetworkNamespaceTests(unittest.TestCase):
    def valid_network_facts(self) -> dict[str, object]:
        return {
            "netns_inode": 4026533001,
            "interfaces": ["lo"],
            "ipv4_external_routes": [],
            "ipv6_external_routes": [],
        }

    def verify_network_contract(self, *, facts, expected):
        function = getattr(verifier, "verify_network_namespace_contract", None)
        if function is None:
            self.fail("network contract helper is missing")
        return function(facts=facts, expected=expected)

    def test_captured_fresh_netns_fixture_passes_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_captured_fresh_netns_proc(root)
            try:
                facts = verifier.read_network_namespace_facts(root)
            except verifier.VerificationError as error:
                self.fail(f"captured fresh netns was rejected: {error}")

        self.assertEqual(
            self.verify_network_contract(
                facts=facts,
                expected=verifier.parse_input_binding(valid_input_binding()),
            ),
            self.valid_network_facts(),
        )

    def test_isolated_loopback_only_namespace_has_no_external_routes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(root)

            self.assertEqual(
                verifier.read_network_namespace_facts(root),
                {
                    "netns_inode": 4026533001,
                    "interfaces": ["lo"],
                    "ipv4_external_routes": [],
                    "ipv6_external_routes": [],
                },
            )

    def test_pid1_network_namespace_is_not_a_source_of_parent_identity(self):
        for replacement in (None, "not-a-netns"):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "1/ns/net").unlink()
                if replacement is not None:
                    (root / "1/ns/net").symlink_to(replacement)

                with self.subTest(replacement=replacement):
                    try:
                        facts = verifier.read_network_namespace_facts(root)
                    except verifier.VerificationError as error:
                        self.fail(f"PID 1 netns affected child facts: {error}")
                    self.assertEqual(facts["netns_inode"], 4026533001)

    def test_network_contract_accepts_child_distinct_from_frozen_parent(self):
        observed = self.verify_network_contract(
            facts=self.valid_network_facts(),
            expected=verifier.parse_input_binding(valid_input_binding()),
        )
        self.assertEqual(observed, self.valid_network_facts())

    def test_network_contract_rejects_frozen_parent_namespace_reuse(self):
        binding = valid_input_binding()
        binding["parent_netns_inode"] = 4026533001
        with self.assertRaisesRegex(
            verifier.VerificationError, "^network-namespace-not-isolated$"
        ):
            self.verify_network_contract(
                facts=self.valid_network_facts(),
                expected=verifier.parse_input_binding(binding),
            )

    def test_network_contract_rejects_missing_and_unknown_facts(self):
        for mutation in ("missing", "unknown"):
            facts = self.valid_network_facts()
            if mutation == "missing":
                facts.pop("interfaces")
            else:
                facts["parent_netns_inode"] = 4026533000
            with self.subTest(mutation=mutation), self.assertRaisesRegex(
                verifier.VerificationError, "^network-facts-invalid$"
            ):
                self.verify_network_contract(
                    facts=facts,
                    expected=verifier.parse_input_binding(valid_input_binding()),
                )

    def test_non_loopback_interface_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(root, interfaces=("lo", "eth0"))
            with self.assertRaisesRegex(
                verifier.VerificationError, "^network-interfaces-invalid$"
            ):
                verifier.read_network_namespace_facts(root)

    def test_netdev_requires_exact_headers_and_sixteen_decimal_counters(self):
        valid_headers = (
            "Inter-|   Receive                                                |  Transmit\n"
            " face |bytes packets errs drop fifo frame compressed multicast|bytes packets errs drop fifo colls carrier compressed\n"
        )
        cases = (
            ("header", "wrong header\nwrong columns\n  lo: " + "0 " * 15 + "0\n"),
            ("column", valid_headers + "  lo: " + "0 " * 14 + "0\n"),
            ("value", valid_headers + "  lo: x " + "0 " * 14 + "0\n"),
        )
        for label, contents in cases:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/dev").write_text(contents, encoding="ascii")
                with self.subTest(label=label), self.assertRaisesRegex(
                    verifier.VerificationError, "^network-interfaces-invalid$"
                ):
                    verifier.read_network_namespace_facts(root)

    def test_netdev_header_normalization_preserves_pipe_and_token_semantics(self):
        valid_row = "  lo: " + "0 " * 15 + "0\n"
        malformed_headers = (
            (
                "first-line-order",
                "Inter-| Transmit | Receive\n"
                "face |bytes packets errs drop fifo frame compressed multicast|"
                "bytes packets errs drop fifo colls carrier compressed\n",
            ),
            (
                "second-line-order",
                "Inter-| Receive | Transmit\n"
                "face |packets bytes errs drop fifo frame compressed multicast|"
                "bytes packets errs drop fifo colls carrier compressed\n",
            ),
            (
                "missing-pipe",
                "Inter- Receive | Transmit\n"
                "face |bytes packets errs drop fifo frame compressed multicast|"
                "bytes packets errs drop fifo colls carrier compressed\n",
            ),
            (
                "extra-pipe",
                "Inter-| Receive | Transmit | Extra\n"
                "face |bytes packets errs drop fifo frame compressed multicast|"
                "bytes packets errs drop fifo colls carrier compressed\n",
            ),
        )
        for label, header in malformed_headers:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/dev").write_text(header + valid_row, encoding="ascii")
                with self.subTest(label=label), self.assertRaisesRegex(
                    verifier.VerificationError, "^network-interfaces-invalid$"
                ):
                    verifier.read_network_namespace_facts(root)

    def test_ipv4_routes_require_exact_header_and_all_eleven_column_types(self):
        valid_header = (
            "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
        )
        valid_fields = [
            "lo", "0000007F", "00000000", "0001", "0", "0", "0",
            "000000FF", "0", "0", "0",
        ]
        replacements = (
            (0, "lo!"),
            (1, "0000000"),
            (2, "0000000"),
            (3, "001"),
            (4, "x"),
            (5, "x"),
            (6, "x"),
            (7, "0000000"),
            (8, "x"),
            (9, "x"),
            (10, "x"),
        )
        cases: list[tuple[str, str]] = [
            ("header", "wrong header\n"),
            ("column", valid_header + "\t".join(valid_fields[:-1]) + "\n"),
        ]
        for index, replacement in replacements:
            fields = list(valid_fields)
            fields[index] = replacement
            cases.append((f"value-{index}", valid_header + "\t".join(fields) + "\n"))

        for label, contents in cases:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/route").write_text(contents, encoding="ascii")
                with self.subTest(label=label), self.assertRaisesRegex(
                    verifier.VerificationError, "^ipv4-routes-invalid$"
                ):
                    verifier.read_network_namespace_facts(root)

    def test_ipv4_route_file_accepts_empty_or_whitespace_only_as_zero_routes(self):
        for contents in ("", " \t\n\n"):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/route").write_text(contents, encoding="ascii")
                with self.subTest(contents=contents):
                    try:
                        facts = verifier.read_network_namespace_facts(root)
                    except verifier.VerificationError as error:
                        self.fail(f"empty IPv4 route table was rejected: {error}")
                    self.assertEqual(facts["ipv4_external_routes"], [])

    def test_ipv4_header_normalizes_whitespace_but_keeps_exact_token_order(self):
        valid_header = (
            "  Iface   Destination Gateway  Flags RefCnt Use Metric Mask MTU Window IRTT  \n"
        )
        malformed_headers = (
            "Iface Gateway Destination Flags RefCnt Use Metric Mask MTU Window IRTT\n",
            "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window\n",
            "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT Extra\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(root)
            (root / "net/route").write_text(valid_header, encoding="ascii")
            try:
                facts = verifier.read_network_namespace_facts(root)
            except verifier.VerificationError as error:
                self.fail(f"normalized IPv4 header was rejected: {error}")
            self.assertEqual(facts["ipv4_external_routes"], [])

        for header in malformed_headers:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/route").write_text(header, encoding="ascii")
                with self.subTest(header=header), self.assertRaisesRegex(
                    verifier.VerificationError, "^ipv4-routes-invalid$"
                ):
                    verifier.read_network_namespace_facts(root)

    def test_ipv6_routes_require_all_ten_column_widths_and_types(self):
        valid_fields = [
            "00000000000000000000000000000001",
            "80",
            "00000000000000000000000000000000",
            "00",
            "00000000000000000000000000000000",
            "00000000",
            "00000004",
            "00000000",
            "80000001",
            "lo",
        ]
        replacements = (
            (0, "0" * 31),
            (1, "8"),
            (2, "0" * 31),
            (3, "0"),
            (4, "0" * 31),
            (5, "0" * 7),
            (6, "0" * 7),
            (7, "0" * 7),
            (8, "0" * 7),
            (9, "lo!"),
        )
        cases: list[tuple[str, str]] = [
            ("column", " ".join(valid_fields[:-1]) + "\n")
        ]
        for index, replacement in replacements:
            fields = list(valid_fields)
            fields[index] = replacement
            cases.append((f"value-{index}", " ".join(fields) + "\n"))

        for label, contents in cases:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                write_fake_proc(root)
                (root / "net/ipv6_route").write_text(contents, encoding="ascii")
                with self.subTest(label=label), self.assertRaisesRegex(
                    verifier.VerificationError, "^ipv6-routes-invalid$"
                ):
                    verifier.read_network_namespace_facts(root)

    def test_ipv4_default_route_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(
                root,
                ipv4_routes=("eth0\t00000000\t0100007F\t0003\t0\t0\t0\t00000000\t0\t0\t0\n",),
            )
            with self.assertRaisesRegex(
                verifier.VerificationError, "^ipv4-external-routes-present$"
            ):
                verifier.read_network_namespace_facts(root)

    def test_ipv6_default_route_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(
                root,
                ipv6_routes=(
                    "00000000000000000000000000000000 00 00000000000000000000000000000000 00 "
                    "00000000000000000000000000000000 00000064 00000000 00000000 00000001 eth0\n",
                ),
            )
            with self.assertRaisesRegex(
                verifier.VerificationError, "^ipv6-external-routes-present$"
            ):
                verifier.read_network_namespace_facts(root)

    def test_fresh_unshare_ipv6_reject_sentinels_are_not_external_routes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_fake_proc(
                root,
                ipv6_routes=(
                    "00000000000000000000000000000000 00 00000000000000000000000000000000 00 "
                    "00000000000000000000000000000000 7fffffff 00000001 00000000 00200200 lo\n",
                    "00000000000000000000000000000001 80 00000000000000000000000000000000 00 "
                    "00000000000000000000000000000000 00000000 00000004 00000000 80000001 lo\n",
                ),
            )

            try:
                facts = verifier.read_network_namespace_facts(root)
            except verifier.VerificationError as error:
                self.fail(f"kernel IPv6 reject sentinel was treated as external: {error}")
            self.assertEqual(facts["ipv6_external_routes"], [])


_ISOLATED_VERIFIER_SOURCE_BOOTSTRAP = r'''
import os
import stat
import sys
import types

source_fd = int(sys.argv[1])
source_path = sys.argv[2]
maximum_source_bytes = int(sys.argv[3])

def source_signature(metadata):
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_nlink,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )

metadata_before = os.fstat(source_fd)
if (
    source_fd <= 2
    or maximum_source_bytes <= 0
    or not stat.S_ISREG(metadata_before.st_mode)
    or metadata_before.st_nlink != 1
    or metadata_before.st_size < 0
    or metadata_before.st_size > maximum_source_bytes
):
    raise SystemExit(97)

chunks = []
offset = 0
while offset < metadata_before.st_size:
    chunk = os.pread(
        source_fd,
        min(65536, metadata_before.st_size - offset),
        offset,
    )
    if not chunk:
        raise SystemExit(97)
    chunks.append(chunk)
    offset += len(chunk)
source_bytes = b"".join(chunks)
metadata_after = os.fstat(source_fd)
if (
    len(source_bytes) != metadata_before.st_size
    or source_signature(metadata_after) != source_signature(metadata_before)
):
    raise SystemExit(97)

module = types.ModuleType("isolated_verifier")
module.__file__ = source_path
module.__package__ = None
module.__cached__ = None
sys.modules[module.__name__] = module
exec(
    compile(source_bytes, source_path, "exec", dont_inherit=True),
    module.__dict__,
    module.__dict__,
)
'''


def run_isolated_verifier_program(
    program: str, *, timeout: float = 2.0
) -> subprocess.CompletedProcess[str]:
    source = _open_held_module_source("isolated_verifier", VERIFIER_PATH)
    try:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    _ISOLATED_VERIFIER_SOURCE_BOOTSTRAP + program,
                    str(source.fd),
                    str(source.path),
                    str(_MAX_HELD_MODULE_SOURCE_BYTES),
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
                close_fds=True,
                pass_fds=(source.fd,),
                env={"LC_ALL": "C"},
            )
        finally:
            _recheck_held_module_source(source)
        return completed
    finally:
        os.close(source.fd)


def isolated_socket_probe_program(family: str) -> str:
    if family not in {"AF_UNIX", "AF_INET", "AF_INET6"}:
        raise AssertionError("unsupported isolated socket probe family")
    return f"""
import socket
module.install_socket_audit_hook()
try:
    sock = socket.socket(socket.{family}, socket.SOCK_STREAM)
except module.VerificationError as error:
    sys.stderr.buffer.write(module.canonical_json_bytes({{"error": str(error)}}) + b"\\n")
    sys.stderr.buffer.flush()
    raise SystemExit(23)
else:
    sock.close()
"""


class SocketAuditHookTests(unittest.TestCase):
    def run_isolated_socket_creation(self, family: str) -> subprocess.CompletedProcess[str]:
        return run_isolated_verifier_program(isolated_socket_probe_program(family))

    def test_af_unix_socket_creation_is_allowed(self):
        result = self.run_isolated_socket_creation("AF_UNIX")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_inet_socket_creation_terminates_before_connect(self):
        for family in ("AF_INET", "AF_INET6"):
            result = self.run_isolated_socket_creation(family)
            with self.subTest(family=family):
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertEqual(
                    result.stderr,
                    '{"error":"network-family-forbidden"}\n',
                )
                self.assertEqual(
                    json.loads(result.stderr),
                    {"error": "network-family-forbidden"},
                )

    def test_other_network_socket_families_are_closed_without_a_socket_syscall(self):
        program = """
import socket
module.install_socket_audit_hook()
try:
    sys.audit("socket.__new__", None, socket.AF_PACKET, socket.SOCK_RAW, 0)
except module.VerificationError as error:
    sys.stderr.buffer.write(module.canonical_json_bytes({"error": str(error)}) + b"\\n")
    sys.stderr.buffer.flush()
    raise SystemExit(23)
"""
        result = run_isolated_verifier_program(program)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, '{"error":"network-family-forbidden"}\n')
        self.assertEqual(
            json.loads(result.stderr), {"error": "network-family-forbidden"}
        )


class DeploymentRecordTests(unittest.TestCase):
    def test_valid_record_is_normalized_into_frozen_record_derived_paths(self):
        record = verifier.parse_deployment_record(valid_deployment_record())

        self.assertEqual(record.source_root, Path(SOURCE_ROOT))
        self.assertEqual(record.provider_home, Path(PROVIDER_HOME))
        self.assertEqual(record.provider_home_digest, CODEX_HOME_DIGEST)
        self.assertEqual(record.termination_root, Path(TERMINATION_ROOT))
        self.assertEqual(record.replay_root, Path(REPLAY_ROOT))
        self.assertEqual(record.replay_registry_path, Path(REPLAY_REGISTRY_PATH))
        self.assertEqual(record.canary_parent, Path(CANARY_PARENT))
        self.assertEqual(record.canary_root, Path(CANARY_ROOT))
        self.assertEqual(record.supplementary_groups, ())
        with self.assertRaises(dataclasses.FrozenInstanceError):
            record.provider_home = Path("/synthetic/other")

    def test_record_requires_an_object(self):
        with self.assertRaisesRegex(verifier.VerificationError, "deployment-record-object-required"):
            verifier.parse_deployment_record([])

    def test_every_mapping_boundary_rejects_missing_and_unknown_fields(self):
        boundaries = (
            ((), "deployment-record"),
            (("client_identity",), "client-identity"),
            (("source",), "source"),
            (("runtime",), "runtime"),
            (("runtime", "node"), "runtime-node"),
            (("runtime", "outer_executable"), "runtime-outer-executable"),
            (("runtime", "codex_cli"), "runtime-codex-cli"),
            (("provider_home",), "provider-home"),
            (("binding_set",), "binding-set"),
            (("host_runtime_validation",), "host-runtime-validation"),
            (("state_roots",), "state-roots"),
            (("state_roots", "client_state_parent"), "client-state-parent"),
            (("state_roots", "termination_root"), "termination-root"),
            (("state_roots", "replay_root"), "replay-root"),
            (("state_roots", "canary_parent"), "canary-parent"),
            (("future_single_use_paths",), "future-single-use-paths"),
            (("completion_authority_probe",), "completion-authority-probe"),
            (("gate_state",), "gate-state"),
        )
        for path, error_context in boundaries:
            for mutation in ("missing", "unknown"):
                value = valid_deployment_record()
                target = nested_value(value, path)
                if mutation == "missing":
                    target.pop(next(iter(target)))
                else:
                    target["unexpected"] = "forbidden"
                with self.subTest(path=path, mutation=mutation), self.assertRaisesRegex(
                    verifier.VerificationError, f"{error_context}-fields-invalid"
                ):
                    verifier.parse_deployment_record(value)

    def test_top_level_metadata_is_strict(self):
        cases = (
            (("record_type",), "wrong-v1", "deployment-record-type-invalid"),
            (("schema_version",), True, "deployment-schema-version-invalid"),
            (("status",), "pass", "deployment-status-invalid"),
            (("observed_at_utc",), "2026-08-06T07:10:45+00:00", "deployment-observed-at-utc-invalid"),
            (("observed_at_utc",), "2026-02-30T07:10:45Z", "deployment-observed-at-utc-invalid"),
            (("generation",), "other-generation", "deployment-generation-invalid"),
            (("runbook",), "/tmp/operator-runbook.md", "deployment-runbook-invalid"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_all_identity_leaves_reject_uid_gid_group_or_mode_drift(self):
        cases = (
            (("client_identity", "uid"), 998, "client-uid-mismatch"),
            (("client_identity", "gid"), 989, "client-gid-mismatch"),
            (("client_identity", "supplementary_groups"), [1], "client-groups-mismatch"),
            (("source", "uid"), 997, "source-uid-invalid"),
            (("source", "gid"), 988, "source-gid-invalid"),
            (("source", "mode"), "0755", "source-mode-invalid"),
            (("provider_home", "uid"), 998, "provider-home-uid-mismatch"),
            (("provider_home", "gid"), 989, "provider-home-gid-mismatch"),
            (("provider_home", "mode"), "0755", "provider-home-mode-mismatch"),
            (("completion_authority_probe", "client_uid"), 998, "authority-client-uid-mismatch"),
            (("completion_authority_probe", "client_gid"), 989, "authority-client-gid-mismatch"),
            (("completion_authority_probe", "supplementary_groups"), [1], "authority-groups-mismatch"),
        )
        for root in ("client_state_parent", "termination_root", "replay_root", "canary_parent"):
            cases += (
                (("state_roots", root, "uid"), 998, f"{root.replace('_', '-')}-uid-mismatch"),
                (("state_roots", root, "gid"), 989, f"{root.replace('_', '-')}-gid-mismatch"),
                (("state_roots", root, "mode"), "0755", f"{root.replace('_', '-')}-mode-mismatch"),
            )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_fixed_runtime_digests_paths_and_validation_states_reject_drift(self):
        cases = (
            (("source", "runtime_commit"), "0" * 40, "source-runtime-commit-mismatch"),
            (("source", "stage_d_source_digest"), f"sha256:{'0' * 64}", "source-digest-mismatch"),
            (("source", "path"), "/opt/ghb-stage-d/live-source/wrong", "source-path-mismatch"),
            (("source", "git_head"), "0" * 40, "source-git-head-mismatch"),
            (("source", "git_status"), "dirty", "source-git-status-invalid"),
            (("source", "git_remote_count"), 1, "source-git-remote-count-invalid"),
            (("exact_argv_digest",), f"sha256:{'0' * 64}", "exact-argv-digest-mismatch"),
            (("binding_set_digest",), f"sha256:{'0' * 64}", "binding-set-digest-mismatch"),
            (("binding_set", "runtime_commit"), "0" * 40, "binding-set-runtime-commit-mismatch"),
            (("binding_set", "stage_d_source_digest"), f"sha256:{'0' * 64}", "binding-set-source-digest-mismatch"),
            (("binding_set", "exact_argv_digest"), f"sha256:{'0' * 64}", "binding-set-exact-argv-digest-mismatch"),
            (("host_runtime_validation", "status"), "fail", "host-runtime-status-invalid"),
            (("host_runtime_validation", "materials_status"), "authorized", "materials-status-invalid"),
            (("host_runtime_validation", "provider_calls"), 1, "host-provider-calls-invalid"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_runtime_and_provider_home_closed_values_reject_drift(self):
        cases = (
            (("runtime", "node", "version"), "v23.0.0"),
            (("runtime", "node", "path"), "/synthetic/node"),
            (("runtime", "outer_executable", "digest"), f"sha256:{'0' * 64}"),
            (("runtime", "outer_executable", "link_count"), 2),
            (("runtime", "codex_cli", "version"), "0.147.0"),
            (("runtime", "codex_cli", "digest"), f"sha256:{'0' * 64}"),
            (("provider_home", "path"), "/var/lib/ghb-stage-d/adapter-home/operator-choice"),
            (("provider_home", "allowed_files"), ["auth.json", "config.toml"]),
            (("provider_home", "file_count"), 2),
            (("provider_home", "total_bytes"), 4345),
            (("provider_home", "digest"), f"sha256:{'0' * 64}"),
            (("provider_home", "credential_content_in_record"), True),
            (("provider_home", "credential_content_emitted"), True),
        )
        for path, replacement in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(
                verifier.VerificationError, "deployment-record-value-invalid"
            ):
                verifier.parse_deployment_record(value)

    def test_exact_argv_and_binding_set_are_closed(self):
        value = valid_deployment_record()
        value["exact_argv"][11] = "121"
        with self.assertRaisesRegex(verifier.VerificationError, "exact-argv-mismatch"):
            verifier.parse_deployment_record(value)

        for field in (
            "codex_binary_digest",
            "codex_home_digest",
            "configuration_contract_digest",
            "outer_executable_digest",
        ):
            value = valid_deployment_record()
            value["binding_set"][field] = f"sha256:{'0' * 64}"
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, f"binding-set-{field.replace('_', '-')}-mismatch"
            ):
                verifier.parse_deployment_record(value)

    def test_state_roots_are_fixed_and_future_targets_are_record_derived_absent_children(self):
        cases = (
            (("state_roots", "termination_root", "path"), "/synthetic/termination", "termination-root-path-mismatch"),
            (("state_roots", "replay_root", "path"), "/synthetic/replay", "replay-root-path-mismatch"),
            (("state_roots", "canary_parent", "path"), "/synthetic/canary", "canary-parent-path-mismatch"),
            (("future_single_use_paths", "replay_registry_path"), "/tmp/operator.used", "replay-registry-path-invalid"),
            (("future_single_use_paths", "canary_root"), "/tmp/operator-canary", "canary-root-invalid"),
            (("future_single_use_paths", "replay_registry_exists"), True, "replay-registry-exists"),
            (("future_single_use_paths", "canary_root_exists"), True, "canary-root-exists"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_completion_probe_and_every_gate_remain_non_authorizing(self):
        cases = (
            (("completion_authority_probe", "status"), "fail", "authority-probe-status-invalid"),
            (("completion_authority_probe", "authority_root"), "/tmp/authority", "authority-root-mismatch"),
            (("completion_authority_probe", "provider_calls"), 1, "authority-provider-calls-invalid"),
            (("gate_state", "permit_issued"), True, "gate-permit-issued"),
            (("gate_state", "user_authorized"), True, "gate-user-authorized"),
            (("gate_state", "provider_calls"), 1, "gate-provider-calls-invalid"),
            (("gate_state", "canary"), "ready", "gate-canary-not-blocked"),
            (("gate_state", "screen"), "ready", "gate-screen-not-blocked"),
            (("gate_state", "formal"), "ready", "gate-formal-not-blocked"),
            (("gate_state", "current_head_source_bound_review"), "pass", "gate-source-review-not-required"),
            (("gate_state", "fresh_authority_attestation"), "pass", "gate-attestation-not-required"),
            (("gate_state", "fresh_user_canary_approval"), "pass", "gate-canary-approval-not-required"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

class InputBindingAdditionalTests(unittest.TestCase):
    def test_binding_rejects_wrong_record_type(self):
        value = valid_input_binding()
        value["record_type"] = "stage-d-private-deployment-input-binding-v2"
        with self.assertRaisesRegex(verifier.VerificationError, "binding-record-type-invalid"):
            verifier.parse_input_binding(value)

    def test_binding_rejects_unsafe_run_id(self):
        for run_id in ("", "../reuse", "contains space", "x" * 129, 7):
            value = valid_input_binding()
            value["run_id"] = run_id
            with self.subTest(run_id=run_id), self.assertRaisesRegex(
                verifier.VerificationError, "run-id-invalid"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_noncanonical_utc_timestamp(self):
        for timestamp in (
            "2026-08-06T12:34:56+00:00",
            "2026-08-06T12:34:56.123Z",
            "2026-08-06 12:34:56Z",
            "2026-02-30T12:34:56Z",
            7,
        ):
            value = valid_input_binding()
            value["started_at_utc"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(
                verifier.VerificationError, "started-at-utc-invalid"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_malformed_dynamic_digests(self):
        for field in ("review_record_digest", "runner_digest", "verifier_digest"):
            for malformed in ("", "sha256:ABC", "sha512:" + "1" * 64, "sha256:" + "g" * 64, 7):
                value = valid_input_binding()
                value[field] = malformed
                with self.subTest(field=field, malformed=malformed), self.assertRaisesRegex(
                    verifier.VerificationError, f"{field.replace('_', '-')}-invalid"
                ):
                    verifier.parse_input_binding(value)

    def test_binding_rejects_relative_paths_and_source_root_drift(self):
        cases = (
            ("deployment_record_path", "relative/deployment.json", "deployment-record-path-invalid"),
            ("source_root", "relative/source", "source-root-invalid"),
            ("source_root", "/opt/ghb-stage-d/live-source/wrong", "source-root-mismatch"),
        )
        for field, replacement, error in cases:
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_every_fixed_runtime_value_drift(self):
        for field in (
            "runtime_commit",
            "source_digest",
            "deployment_record_digest",
            "binding_set_digest",
            "exact_argv_digest",
        ):
            value = valid_input_binding()
            value[field] = "0" * 40 if field == "runtime_commit" else f"sha256:{'0' * 64}"
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, f"{field.replace('_', '-')}-mismatch"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_identity_and_netns_drift(self):
        for field, replacement, error in (
            ("expected_uid", 998, "expected-uid-mismatch"),
            ("expected_gid", 989, "expected-gid-mismatch"),
            ("parent_netns_inode", 0, "parent-netns-inode-invalid"),
            ("parent_netns_inode", True, "parent-netns-inode-invalid"),
        ):
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_float_uid_and_gid_values_equal_to_expected_integers(self):
        for field, replacement, error in (
            ("expected_uid", 997.0, "expected-uid-mismatch"),
            ("expected_gid", 988.0, "expected-gid-mismatch"),
        ):
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_environment_drift_and_wrong_shape(self):
        drifted = copy.deepcopy(valid_input_binding())
        drifted["expected_environment"]["HOME"] = "/synthetic/home"
        wrong_shape = valid_input_binding()
        wrong_shape["expected_environment"] = [["LC_ALL", "C.UTF-8"]]
        for label, value in (("drift", drifted), ("shape", wrong_shape)):
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "expected-environment-invalid"
            ):
                verifier.parse_input_binding(value)


class DescriptorRelativePathTests(unittest.TestCase):
    def make_home(self, root: Path, data: bytes = b"synthetic credential bytes") -> Path:
        home = root / "home"
        home.mkdir(mode=0o700)
        credential = home / "auth.json"
        credential.write_bytes(data)
        credential.chmod(0o600)
        return home

    def test_symlink_at_each_controlled_parent_level_and_leaf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            real_leaf = root / "real-leaf"
            real_leaf.mkdir(mode=0o700)
            (root / "leaf-link").symlink_to(real_leaf, target_is_directory=True)

            real_parent = root / "real-parent"
            parent_home = real_parent / "home"
            parent_home.mkdir(parents=True, mode=0o700)
            (root / "parent-link").symlink_to(real_parent, target_is_directory=True)

            real_grandparent = root / "real-grandparent"
            grandparent_home = real_grandparent / "parent" / "home"
            grandparent_home.mkdir(parents=True, mode=0o700)
            (root / "grandparent-link").symlink_to(
                real_grandparent, target_is_directory=True
            )

            attacked_paths = (
                root / "leaf-link",
                root / "parent-link" / "home",
                root / "grandparent-link" / "parent" / "home",
            )
            for attacked_path in attacked_paths:
                with self.subTest(path=attacked_path), self.assertRaisesRegex(
                    verifier.VerificationError, "symlink-forbidden"
                ):
                    verifier.scan_directory_twice(
                        attacked_path,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )

    def test_symlink_file_leaf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home"
            home.mkdir(mode=0o700)
            target = root / "credential"
            target.write_bytes(b"synthetic")
            target.chmod(0o600)
            (home / "auth.json").symlink_to(target)

            with self.assertRaisesRegex(verifier.VerificationError, "symlink-forbidden"):
                verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )

    def test_hardlinked_file_leaf_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home"
            home.mkdir(mode=0o700)
            source = root / "credential"
            source.write_bytes(b"synthetic")
            source.chmod(0o600)
            os.link(source, home / "auth.json")

            with self.assertRaisesRegex(verifier.VerificationError, "hardlink-forbidden"):
                verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )

    def test_fifo_and_socket_file_leaves_are_rejected(self):
        makers = (
            ("fifo", lambda path: os.mkfifo(path, 0o600)),
            ("socket", self._bind_unix_socket),
        )
        for label, maker in makers:
            with self.subTest(kind=label), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                home = root / "home"
                home.mkdir(mode=0o700)
                opened_socket = maker(home / "auth.json")
                try:
                    with self.assertRaisesRegex(
                        verifier.VerificationError, "special-file-forbidden"
                    ):
                        verifier.scan_directory_twice(
                            home,
                            expected_uid=os.getuid(),
                            expected_gid=os.getgid(),
                            expected_mode=0o700,
                        )
                finally:
                    if opened_socket is not None:
                        opened_socket.close()

    @staticmethod
    def _bind_unix_socket(path: Path):
        opened_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        opened_socket.bind(str(path))
        return opened_socket

    def test_device_swap_after_open_is_rejected_and_file_fd_is_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            parent_fd = verifier.open_absolute_directory_nofollow(home)
            original_open = verifier.os.open
            original_fstat = verifier.os.fstat
            opened_file_fds: list[int] = []

            def capture_file_open(path, flags, *args, **kwargs):
                opened_fd = original_open(path, flags, *args, **kwargs)
                if path == "auth.json":
                    opened_file_fds.append(opened_fd)
                return opened_fd

            def report_open_file_as_device(opened_fd):
                observed = original_fstat(opened_fd)
                if opened_fd not in opened_file_fds:
                    return observed
                fields = list(observed)
                fields[0] = stat.S_IFCHR | stat.S_IMODE(observed.st_mode)
                return os.stat_result(fields)

            try:
                with mock.patch.object(verifier.os, "open", side_effect=capture_file_open), mock.patch.object(
                    verifier.os, "fstat", side_effect=report_open_file_as_device
                ):
                    with self.assertRaisesRegex(
                        verifier.VerificationError, "special-file-forbidden"
                    ):
                        verifier.scan_regular_file_at(parent_fd, "auth.json")
                self.assertEqual(len(opened_file_fds), 1)
                with self.assertRaises(OSError) as closed:
                    original_fstat(opened_file_fds[0])
                self.assertEqual(closed.exception.errno, errno.EBADF)
            finally:
                os.close(parent_fd)

    def test_stable_private_home_scan_returns_exact_closed_facts(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            result = verifier.scan_directory_twice(
                home,
                expected_uid=os.getuid(),
                expected_gid=os.getgid(),
                expected_mode=0o700,
            )

            self.assertIs(type(result), verifier.DirectoryScan)
            self.assertEqual(result.entries, ("auth.json",))
            self.assertEqual(result.allowed_files, ("auth.json",))
            self.assertEqual(result.file_count, 1)
            self.assertEqual(result.total_bytes, 26)
            self.assertEqual(
                result.digest,
                "sha256:c9d5dbe423205dbd836df6712e5f02436f71b49cee4b106461e346cbe05d8e78",
            )
            self.assertEqual(len(result.files), 1)
            self.assertEqual(result.files[0].name, "auth.json")
            self.assertEqual(result.files[0].mode, 0o600)
            self.assertEqual(result.files[0].size, 26)
            self.assertEqual(
                result.files[0].digest,
                "sha256:3b236cfd05ad283bcf5da512be0aafa6810c93efb6585af3eb02097739d506ab",
            )

    def test_private_home_cardinality_reads_only_allowed_count_plus_one(self):
        class TwoEntryIterator:
            def __init__(self):
                self.calls = 0
                self.closed = False

            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                self.closed = True

            def __iter__(self):
                return self

            def __next__(self):
                self.calls += 1
                if self.calls == 1:
                    return types.SimpleNamespace(name="auth.json")
                if self.calls == 2:
                    return types.SimpleNamespace(name="unexpected.txt")
                raise AssertionError("private enumeration consumed a third entry")

        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            directory_fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY)
            self.addCleanup(os.close, directory_fd)
            directory_stat = os.fstat(directory_fd)
            iterator = TwoEntryIterator()
            real_scan = verifier.scan_regular_file_at
            file_scan_calls = 0

            def capture_file_scan(parent_fd: int, name: str):
                nonlocal file_scan_calls
                file_scan_calls += 1
                return real_scan(parent_fd, name)

            with mock.patch.object(
                verifier.os, "scandir", return_value=iterator
            ), mock.patch.object(
                verifier, "scan_regular_file_at", side_effect=capture_file_scan
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^directory-entries-invalid$"
            ):
                verifier._scan_private_directory_once(
                    directory_fd,
                    directory_stat,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )
            self.assertEqual(iterator.calls, 2)
            self.assertTrue(iterator.closed)
            self.assertEqual(file_scan_calls, 0)

    def test_many_private_home_entries_reject_before_file_or_deployed_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            for index in range(100):
                (home / f"extra-{index:03d}").write_bytes(b"x")
            file_scan = mock.Mock(
                side_effect=AssertionError("file scan ran after cardinality failure")
            )
            deployed_scan = mock.Mock(
                side_effect=AssertionError("deployed validator ran after cardinality failure")
            )
            with mock.patch.object(
                verifier, "scan_regular_file_at", file_scan
            ), self.assertRaisesRegex(
                verifier.VerificationError, "^directory-entries-invalid$"
            ):
                verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                    deployed_validator=deployed_scan,
                )
            file_scan.assert_not_called()
            deployed_scan.assert_not_called()

    def test_valid_private_home_uses_two_bounded_enumerations(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            real_scandir = verifier.os.scandir
            enumerations = 0

            def capture_scandir(directory_fd):
                nonlocal enumerations
                enumerations += 1
                return real_scandir(directory_fd)

            deployed_shape = {
                "allowed_files": ("auth.json",),
                "file_count": 1,
                "total_bytes": 26,
                "digest": "sha256:c9d5dbe423205dbd836df6712e5f02436f71b49cee4b106461e346cbe05d8e78",
            }
            with mock.patch.object(
                verifier.os, "scandir", side_effect=capture_scandir
            ):
                result = verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                    deployed_validator=lambda _path: deployed_shape,
                )
            self.assertEqual(enumerations, 2)
            self.assertEqual(result.digest, deployed_shape["digest"])

    def test_unexpected_directory_entry_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            extra = home / "config.toml"
            extra.write_bytes(b"unexpected")
            extra.chmod(0o600)

            with self.assertRaisesRegex(
                verifier.VerificationError, "directory-entries-invalid"
            ):
                verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )

    def test_permissive_directory_and_file_modes_are_rejected(self):
        for target in ("directory", "file"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temporary:
                home = self.make_home(Path(temporary))
                if target == "directory":
                    home.chmod(0o750)
                    error = "directory-mode-mismatch"
                else:
                    (home / "auth.json").chmod(0o640)
                    error = "file-mode-mismatch"
                with self.assertRaisesRegex(verifier.VerificationError, error):
                    verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )


def valid_task5_facts() -> dict[str, object]:
    return {
        "process": {
            "uids": [997, 997, 997, 997],
            "gids": [988, 988, 988, 988],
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
            "environment": {
                "LC_ALL": "C.UTF-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": SOURCE_ROOT,
            },
        },
        "network": {
            "netns_inode": 4026533001,
            "interfaces": ["lo"],
            "ipv4_external_routes": [],
            "ipv6_external_routes": [],
        },
        "deployed_source": {
            "record_type": "stage-d-deployed-source-verification-v1",
            "path": SOURCE_ROOT,
            "runtime_commit": RUNTIME_COMMIT,
            "git_head": RUNTIME_COMMIT,
            "git_status": "clean",
            "git_remote_count": 0,
            "stage_d_source_digest": SOURCE_DIGEST,
        },
        "provider_home": {
            "record_type": "stage-d-provider-home-verification-v1",
            "path": PROVIDER_HOME,
            "uid": 997,
            "gid": 988,
            "mode": "0700",
            "allowed_files": ["auth.json"],
            "file_count": 1,
            "total_bytes": 4344,
            "digest": "sha256:42536faaa45e98e43648075486c7a7f31c4bfcc3d5c1e957613b2b7af765feeb",
            "credential_file": {
                "name": "auth.json",
                "uid": 997,
                "gid": 988,
                "mode": "0600",
                "link_count": 1,
                "size": 4344,
                "digest": f"sha256:{'4' * 64}",
            },
            "credential_file_hashed": True,
            "credential_semantics_inspected": False,
            "credential_content_emitted": False,
        },
        "termination_root": {
            "path": TERMINATION_ROOT,
            "device": 12,
            "inode": 34,
            "uid": 997,
            "gid": 988,
            "mode": "0700",
        },
        "authority": {
            "record_type": "stage-d-private-authority-probe-v1",
            "authority_root": TERMINATION_ROOT,
            "authority_id": "ghb-completion-authority-v1",
            "algorithm": "external-hmac-sha256-v1",
            "key_id": f"sha256:{'5' * 64}",
            "ledger_head": f"sha256:{'6' * 64}",
            "ready": True,
            "append_only": True,
            "client_uid": 997,
            "client_gid": 988,
            "supplementary_groups": [],
            "authority_probe_digest": "sha256:48860acab00f20bba1d5b33a15b5d7526d7f49b29ebef58629ad790005cb8344",
        },
        "replay": {
            "parent_path": REPLAY_ROOT,
            "target_name": Path(REPLAY_REGISTRY_PATH).name,
            "target": "absent",
        },
        "canary": {
            "parent_path": CANARY_PARENT,
            "target_name": Path(CANARY_ROOT).name,
            "target": "absent",
        },
    }


def canonical_digest_for_test(value: object) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def provider_home_digest_for_test(credential: dict[str, object]) -> str:
    digest = hashlib.sha256()
    for value in (credential["name"], credential["digest"], str(credential["size"])):
        digest.update(value.encode("ascii"))
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def synthetic_cli_materials(verifier_digest: str) -> dict[str, object]:
    facts = valid_task5_facts()
    home_digest = provider_home_digest_for_test(facts["provider_home"]["credential_file"])
    facts["provider_home"]["digest"] = home_digest

    record = valid_deployment_record()
    record["provider_home"]["digest"] = home_digest
    argv = record["exact_argv"]
    home_digest_index = argv.index("--codex-home-digest") + 1
    argv[home_digest_index] = home_digest
    exact_argv_digest = canonical_digest_for_test(argv)
    record["exact_argv_digest"] = exact_argv_digest
    record["binding_set"]["codex_home_digest"] = home_digest
    record["binding_set"]["exact_argv_digest"] = exact_argv_digest
    binding_set_digest = canonical_digest_for_test(record["binding_set"])
    record["binding_set_digest"] = binding_set_digest
    record_bytes = json.dumps(
        record, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    deployment_record_digest = "sha256:" + hashlib.sha256(record_bytes).hexdigest()

    binding = valid_input_binding()
    binding["verifier_digest"] = verifier_digest
    binding["deployment_record_digest"] = deployment_record_digest
    binding["binding_set_digest"] = binding_set_digest
    binding["exact_argv_digest"] = exact_argv_digest
    binding_bytes = json.dumps(
        binding, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    return {
        "facts": facts,
        "binding_bytes": binding_bytes,
        "record_bytes": record_bytes,
        "deployment_record_digest": deployment_record_digest,
        "home_digest": home_digest,
        "binding_set_digest": binding_set_digest,
        "exact_argv": tuple(argv),
        "exact_argv_digest": exact_argv_digest,
    }


@contextlib.contextmanager
def patched_synthetic_cli_constants(materials: dict[str, object]):
    with mock.patch.multiple(
        verifier,
        CODEX_HOME_DIGEST=materials["home_digest"],
        EXACT_ARGV=materials["exact_argv"],
        EXACT_ARGV_DIGEST=materials["exact_argv_digest"],
        BINDING_SET_DIGEST=materials["binding_set_digest"],
        DEPLOYMENT_RECORD_DIGEST=materials["deployment_record_digest"],
    ):
        yield


def task5_dependencies(
    *, facts: dict[str, object] | None = None, trace: list[str] | None = None
):
    selected = copy.deepcopy(valid_task5_facts() if facts is None else facts)
    calls = [] if trace is None else trace

    def observe(name: str):
        def callback():
            calls.append(name)
            return copy.deepcopy(selected[name])

        return callback

    return verifier.VerificationDependencies(
        observed_deployment_record_digest=DEPLOYMENT_RECORD_DIGEST,
        verifier_file_fact=verifier.VerifierFileFact(
            device=8,
            inode=9,
            mode=stat.S_IFREG | 0o444,
            uid=0,
            gid=0,
            link_count=1,
            size=1234,
            mtime_ns=10,
            ctime_ns=11,
            digest=f"sha256:{'3' * 64}",
            access_mode="read-only",
        ),
        verify_process=observe("process"),
        verify_network=observe("network"),
        verify_deployed_source=observe("deployed_source"),
        verify_provider_home=observe("provider_home"),
        verify_termination_root=observe("termination_root"),
        verify_authority=observe("authority"),
        verify_replay_target=observe("replay"),
        verify_canary_target=observe("canary"),
    )


def task5_binding_and_record():
    record = verifier.parse_deployment_record(valid_deployment_record())
    record = dataclasses.replace(
        record,
        provider_home_digest=valid_task5_facts()["provider_home"]["digest"],
    )
    return verifier.parse_input_binding(valid_input_binding()), record


@contextlib.contextmanager
def synthetic_task5_observations(
    *,
    facts: dict[str, object],
    verifier_fd: int,
    process_error: Exception | None = None,
):
    real_fstat = os.fstat
    verifier_stat = real_fstat(verifier_fd)
    synthetic_root_stat = types.SimpleNamespace(
        st_dev=verifier_stat.st_dev,
        st_ino=verifier_stat.st_ino,
        st_mode=stat.S_IFREG | 0o444,
        st_uid=0,
        st_gid=0,
        st_nlink=1,
        st_size=verifier_stat.st_size,
        st_mtime_ns=verifier_stat.st_mtime_ns,
        st_ctime_ns=verifier_stat.st_ctime_ns,
    )

    def synthetic_fstat(fd: int):
        if fd == verifier_fd:
            return synthetic_root_stat
        return real_fstat(fd)

    def process_observation(*_args, **_kwargs):
        if process_error is not None:
            raise process_error
        return copy.deepcopy(facts["process"])

    def with_status(name: str, **extra):
        return {**copy.deepcopy(facts[name]), "status": "pass", **extra}

    def absent_target(parent, target_name, **_kwargs):
        name = "replay" if Path(parent) == Path(REPLAY_ROOT) else "canary"
        selected = facts[name]
        if selected["target"] != "absent":
            raise verifier.VerificationError(f"{name}-target-present")
        if selected["parent_path"] != str(parent) or selected["target_name"] != target_name:
            raise verifier.VerificationError(f"{name}-target-facts-invalid")
        return {"target_name": target_name, "status": "absent"}

    with contextlib.ExitStack() as stack:
        stack.enter_context(
            mock.patch.object(verifier.os, "fstat", side_effect=synthetic_fstat)
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "verify_current_process_contract",
                side_effect=process_observation,
            )
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "read_network_namespace_facts",
                return_value=copy.deepcopy(facts["network"]),
            )
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "verify_deployed_source",
                side_effect=lambda _record: with_status("deployed_source"),
            )
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "verify_provider_home",
                side_effect=lambda _record: with_status("provider_home"),
            )
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "verify_termination_root",
                return_value=copy.deepcopy(facts["termination_root"]),
            )
        )
        stack.enter_context(
            mock.patch.object(
                verifier,
                "verify_authority",
                side_effect=lambda _record: with_status("authority", provider_calls=0),
            )
        )
        stack.enter_context(
            mock.patch.object(verifier, "verify_absent_target", side_effect=absent_target)
        )
        yield


def walk_leaf_paths(value: object, prefix: tuple[object, ...] = ()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from walk_leaf_paths(item, prefix + (key,))
    elif isinstance(value, list):
        if not value:
            yield prefix
        else:
            for index, item in enumerate(value):
                yield from walk_leaf_paths(item, prefix + (index,))
    else:
        yield prefix


def replace_leaf(value: object, path: tuple[object, ...]) -> None:
    target = value
    for component in path[:-1]:
        target = target[component]
    key = path[-1]
    original = target[key]
    if original is True:
        replacement = False
    elif original is False:
        replacement = True
    elif isinstance(original, int):
        replacement = "wrong-type"
    elif isinstance(original, str):
        replacement = "wrong"
    elif original == []:
        replacement = ["unexpected"]
    else:
        raise AssertionError((path, original))
    target[key] = replacement


class PrivateDeploymentAggregationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verifier.install_socket_audit_hook()

    def test_complete_typed_fixture_derives_one_pass_record(self):
        binding, record = task5_binding_and_record()
        result = verifier.verify_private_deployment(
            binding, record, dependencies=task5_dependencies()
        )

        self.assertEqual(result["record_type"], "stage-d-private-deployment-verification-v1")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(len(result["checks"]), 11)
        self.assertEqual(
            verifier.canonical_json_bytes(result) + b"\n",
            verifier.canonical_json_bytes(result) + b"\n",
        )

    def test_every_observed_leaf_is_typed_and_fail_closed(self):
        binding, record = task5_binding_and_record()
        baseline = valid_task5_facts()
        for fact_name, fact in baseline.items():
            for path in walk_leaf_paths(fact):
                mutated = copy.deepcopy(baseline)
                if path:
                    replace_leaf(mutated[fact_name], path)
                else:
                    mutated[fact_name].append("unexpected")
                with self.subTest(fact=fact_name, path=path), self.assertRaisesRegex(
                    verifier.VerificationError, "^[a-z0-9-]+$"
                ):
                    verifier.verify_private_deployment(
                        binding, record, dependencies=task5_dependencies(facts=mutated)
                    )

    def test_missing_unknown_and_status_pass_dependency_leaves_are_rejected(self):
        binding, record = task5_binding_and_record()
        for fact_name in valid_task5_facts():
            for mutation in ("missing", "unknown", "status"):
                facts = valid_task5_facts()
                target = facts[fact_name]
                if mutation == "missing":
                    target.pop(next(iter(target)))
                elif mutation == "unknown":
                    target["unexpected"] = True
                else:
                    target["status"] = "pass"
                with self.subTest(fact=fact_name, mutation=mutation), self.assertRaisesRegex(
                    verifier.VerificationError, "^[a-z0-9-]+$"
                ):
                    verifier.verify_private_deployment(
                        binding, record, dependencies=task5_dependencies(facts=facts)
                    )

    def test_final_status_cannot_be_supplied_by_binding_or_deployment_record(self):
        for factory, value in (
            (valid_input_binding, "pass"),
            (valid_deployment_record, "pass"),
        ):
            raw = factory()
            raw["status"] = value
            parser = (
                verifier.parse_input_binding
                if factory is valid_input_binding
                else verifier.parse_deployment_record
            )
            with self.subTest(factory=factory.__name__), self.assertRaises(
                verifier.VerificationError
            ):
                parser(raw)

    def test_gate_order_places_process_network_and_audit_before_deployed_source(self):
        binding, record = task5_binding_and_record()
        trace: list[str] = []
        with mock.patch.object(verifier, "_socket_audit_hook_installed", True):
            verifier.verify_private_deployment(
                binding, record, dependencies=task5_dependencies(trace=trace)
            )
        self.assertEqual(
            trace,
            [
                "process",
                "network",
                "deployed_source",
                "provider_home",
                "termination_root",
                "authority",
                "replay",
                "canary",
            ],
        )

    def test_source_import_gate_never_runs_after_process_or_network_failure(self):
        binding, record = task5_binding_and_record()
        for failed_gate in ("process", "network"):
            trace: list[str] = []
            dependencies = task5_dependencies(trace=trace)
            setattr(
                dependencies,
                f"verify_{failed_gate}",
                lambda: (_ for _ in ()).throw(verifier.VerificationError(f"{failed_gate}-failed")),
            )
            with self.subTest(gate=failed_gate), self.assertRaises(verifier.VerificationError):
                verifier.verify_private_deployment(binding, record, dependencies=dependencies)
            self.assertNotIn("deployed_source", trace)

    def test_socket_audit_hook_is_required_before_deployed_source_gate(self):
        binding, record = task5_binding_and_record()
        with mock.patch.object(verifier, "_socket_audit_hook_installed", False):
            with self.assertRaisesRegex(verifier.VerificationError, "socket-audit-hook-required"):
                verifier.verify_private_deployment(
                    binding, record, dependencies=task5_dependencies()
                )

    def test_provenance_is_fixed_and_comes_from_each_actual_source(self):
        binding, record = task5_binding_and_record()
        with mock.patch.object(verifier, "_socket_audit_hook_installed", True):
            result = verifier.verify_private_deployment(
                binding, record, dependencies=task5_dependencies()
            )
        self.assertEqual(
            [(item["check_id"], item["source_kind"]) for item in result["checks"]],
            [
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
            ],
        )
        for item in result["checks"]:
            self.assertEqual(set(item), {"check_id", "source_kind", "source_digest", "result"})
            self.assertRegex(item["source_digest"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(result["checks"][0]["source_digest"], DEPLOYMENT_RECORD_DIGEST)
        self.assertEqual(result["checks"][3]["source_digest"], f"sha256:{'3' * 64}")
        self.assertEqual(result["checks"][4]["source_digest"], SOURCE_DIGEST)
        self.assertEqual(
            result["checks"][5]["source_digest"],
            "sha256:42536faaa45e98e43648075486c7a7f31c4bfcc3d5c1e957613b2b7af765feeb",
        )
        self.assertEqual(
            result["checks"][7]["source_digest"],
            "sha256:48860acab00f20bba1d5b33a15b5d7526d7f49b29ebef58629ad790005cb8344",
        )

    def test_output_contains_only_narrow_local_claims(self):
        binding, record = task5_binding_and_record()
        with mock.patch.object(verifier, "_socket_audit_hook_installed", True):
            result = verifier.verify_private_deployment(
                binding, record, dependencies=task5_dependencies()
            )
        for key, expected in (
            ("provider_invocation_by_verifier", "not-invoked"),
            ("canary_invocation_by_verifier", "not-invoked"),
            ("replay_target", "absent"),
            ("canary_target", "absent"),
            ("deployment_record_canary_status", "blocked"),
        ):
            self.assertEqual(result[key], expected)
        encoded = verifier.canonical_json_bytes(result)
        for forbidden in (
            b'"provider_calls"',
            b'"canary_executed"',
            b'"canary_authorized"',
            b'"m0"',
            b'"attestation"',
            b'"phase1b"',
        ):
            self.assertNotIn(forbidden, encoded)

    def test_global_claim_mutations_are_rejected_by_the_final_claim_boundary(self):
        binding, record = task5_binding_and_record()
        real_check_result = verifier._check_result
        for forbidden_key in (
            "provider_calls",
            "canary_executed",
            "canary_authorized",
            "m0",
            "attestation",
            "phase1b",
        ):
            def inject_forbidden_claim(check_id, source_kind, source_digest, result):
                check = real_check_result(check_id, source_kind, source_digest, result)
                if check_id == "claim-boundary":
                    check["result"][forbidden_key] = False
                return check

            with self.subTest(forbidden_key=forbidden_key), mock.patch.object(
                verifier, "_check_result", side_effect=inject_forbidden_claim
            ), self.assertRaisesRegex(
                verifier.VerificationError, "claim-boundary-invalid"
            ):
                verifier.verify_private_deployment(
                    binding, record, dependencies=task5_dependencies()
                )

    def test_input_and_verifier_digest_mismatch_fail_before_private_gates(self):
        binding, record = task5_binding_and_record()
        for field in ("observed_deployment_record_digest", "verifier_file_fact"):
            dependencies = task5_dependencies()
            if field == "observed_deployment_record_digest":
                dependencies.observed_deployment_record_digest = f"sha256:{'0' * 64}"
            else:
                dependencies.verifier_file_fact = dataclasses.replace(
                    dependencies.verifier_file_fact, digest=f"sha256:{'0' * 64}"
                )
            trace: list[str] = []
            dependencies.verify_process = lambda: trace.append("process") or valid_task5_facts()["process"]
            with self.subTest(field=field), self.assertRaises(verifier.VerificationError):
                verifier.verify_private_deployment(binding, record, dependencies=dependencies)
            if field == "observed_deployment_record_digest":
                self.assertEqual(trace, [])

    def test_verifier_fact_requires_root_owned_read_only_single_link_source(self):
        binding, record = task5_binding_and_record()
        baseline = task5_dependencies()
        for changes in (
            {"uid": 997},
            {"gid": 988},
            {"mode": stat.S_IFREG | 0o644},
            {"link_count": 2},
            {"access_mode": "read-write"},
        ):
            dependencies = task5_dependencies()
            dependencies.verifier_file_fact = dataclasses.replace(
                baseline.verifier_file_fact, **changes
            )
            with self.subTest(changes=changes), self.assertRaisesRegex(
                verifier.VerificationError, "verifier-binding-mismatch"
            ):
                verifier.verify_private_deployment(
                    binding, record, dependencies=dependencies
                )


class TerminationRootVerificationTests(unittest.TestCase):
    def test_descriptor_scan_returns_only_closed_directory_facts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "termination"
            root.mkdir(mode=0o700)
            result = verifier.verify_termination_root(
                root, expected_uid=os.getuid(), expected_gid=os.getgid(), expected_mode=0o700
            )
        self.assertEqual(set(result), {"path", "device", "inode", "uid", "gid", "mode"})
        self.assertEqual(result["path"], str(root))
        self.assertEqual(result["mode"], "0700")


class VerifierCliTests(unittest.TestCase):
    def invoke_main(self, argv: list[str], *, argv0: str):
        stdout = types.SimpleNamespace(buffer=types.SimpleNamespace())
        stderr = types.SimpleNamespace(buffer=types.SimpleNamespace())
        stdout.buffer.write = mock.Mock()
        stderr.buffer.write = mock.Mock()
        real_reject_unexpected_fds = verifier._reject_unexpected_file_descriptors
        harness_source_fds = frozenset(
            (
                _HELD_MODULE_SOURCES["stage_d_private_state_runner"].fd,
                _HELD_MODULE_SOURCES["stage_d_private_state_verifier"].fd,
            )
        )

        def reject_except_harness_sources(allowed: frozenset[int]) -> None:
            real_reject_unexpected_fds(allowed | harness_source_fds)

        with mock.patch.object(sys, "argv", [argv0, *argv]), mock.patch.object(
            sys, "stdout", stdout
        ), mock.patch.object(sys, "stderr", stderr), mock.patch.object(
            verifier,
            "_reject_unexpected_file_descriptors",
            side_effect=reject_except_harness_sources,
        ):
            return_code = verifier.main(argv)
        stdout_bytes = b"".join(call.args[0] for call in stdout.buffer.write.call_args_list)
        stderr_bytes = b"".join(call.args[0] for call in stderr.buffer.write.call_args_list)
        return return_code, stdout_bytes, stderr_bytes

    def make_cli_fds(self):
        verifier_fd = os.open(VERIFIER_PATH, os.O_RDONLY | os.O_CLOEXEC)
        verifier_bytes = os.pread(verifier_fd, os.fstat(verifier_fd).st_size, 0)
        verifier_digest = "sha256:" + hashlib.sha256(verifier_bytes).hexdigest()
        materials = synthetic_cli_materials(verifier_digest)
        binding_fd_context = fd_containing(materials["binding_bytes"])
        record_fd_context = fd_containing(materials["record_bytes"])
        binding_fd = binding_fd_context.__enter__()
        record_fd = record_fd_context.__enter__()
        self.addCleanup(record_fd_context.__exit__, None, None, None)
        self.addCleanup(binding_fd_context.__exit__, None, None, None)
        self.addCleanup(os.close, verifier_fd)
        return verifier_fd, binding_fd, record_fd, materials

    def test_fd_only_cli_emits_one_canonical_success_line(self):
        verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
        with patched_synthetic_cli_constants(materials), synthetic_task5_observations(
            facts=materials["facts"],
            verifier_fd=verifier_fd,
        ):
            code, stdout, stderr = self.invoke_main(
                ["--binding-fd", str(binding_fd), "--deployment-record-fd", str(record_fd)],
                argv0=f"/proc/self/fd/{verifier_fd}",
            )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, b"")
        self.assertEqual(stdout.count(b"\n"), 1)
        self.assertEqual(stdout, verifier.canonical_json_bytes(json.loads(stdout)) + b"\n")
        output = json.loads(stdout)
        provider_check = next(
            item for item in output["checks"] if item["check_id"] == "provider-home"
        )
        self.assertEqual(provider_check["source_digest"], materials["home_digest"])
        self.assertEqual(provider_check["result"]["digest"], materials["home_digest"])

    def test_real_main_rejects_a_different_well_formed_credential_digest(self):
        verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
        facts = copy.deepcopy(materials["facts"])
        facts["provider_home"]["credential_file"]["digest"] = f"sha256:{'9' * 64}"
        with patched_synthetic_cli_constants(materials), synthetic_task5_observations(
            facts=facts, verifier_fd=verifier_fd
        ):
            code, stdout, stderr = self.invoke_main(
                ["--binding-fd", str(binding_fd), "--deployment-record-fd", str(record_fd)],
                argv0=f"/proc/self/fd/{verifier_fd}",
            )
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, b'{"error":"provider-home-facts-invalid"}\n')

    def test_cli_rejects_paths_unknown_options_and_duplicate_fds_with_closed_error(self):
        cases = (
            ["--binding-path", "/tmp/binding", "--deployment-record-fd", "4"],
            ["--binding-fd", "3", "--deployment-record-path", "/tmp/record"],
            ["--binding-fd", "3", "--deployment-record-fd", "3"],
            ["--binding-fd", "1", "--deployment-record-fd", "4"],
            ["--binding-fd", "-1", "--deployment-record-fd", "4"],
            ["--binding-fd", "abc", "--deployment-record-fd", "4"],
            ["--binding-fd", "9" * 100, "--deployment-record-fd", "4"],
        )
        for argv in cases:
            with self.subTest(argv=argv):
                code, stdout, stderr = self.invoke_main(argv, argv0="/proc/self/fd/5")
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, b"")
                self.assertRegex(stderr, rb'^\{"error":"[a-z0-9-]+"\}\n$')
                self.assertLessEqual(len(stderr), 128)

    def test_cli_rejects_path_based_or_malformed_verifier_argv0(self):
        for argv0 in (str(VERIFIER_PATH), "/proc/self/fd/../4", "/proc/self/fd/x"):
            with self.subTest(argv0=argv0):
                code, stdout, stderr = self.invoke_main([], argv0=argv0)
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, b"")
                self.assertEqual(stderr, b'{"error":"verifier-fd-required"}\n')

    def test_cli_never_reuses_standard_stream_descriptors_as_inputs(self):
        for argv0, binding_fd, deployment_fd in (
            ("/proc/self/fd/0", "3", "4"),
            ("/proc/self/fd/5", "1", "4"),
            ("/proc/self/fd/5", "3", "2"),
            ("/proc/self/fd/5", "9" * 100, "4"),
            (f"/proc/self/fd/{'9' * 100}", "3", "4"),
        ):
            with self.subTest(argv0=argv0, binding_fd=binding_fd, deployment_fd=deployment_fd), self.assertRaisesRegex(
                verifier.VerificationError, "cli-fd-invalid"
            ):
                verifier._parse_cli_fds(
                    ["--binding-fd", binding_fd, "--deployment-record-fd", deployment_fd],
                    argv0,
                )

    def test_cli_rejects_unexpected_inherited_descriptor_before_reading_inputs(self):
        verifier_fd, binding_fd, record_fd, _materials = self.make_cli_fds()
        extra_fd = os.open("/dev/null", os.O_RDONLY | os.O_CLOEXEC)
        self.addCleanup(os.close, extra_fd)
        code, stdout, stderr = self.invoke_main(
            ["--binding-fd", str(binding_fd), "--deployment-record-fd", str(record_fd)],
            argv0=f"/proc/self/fd/{verifier_fd}",
        )
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, b'{"error":"unexpected-file-descriptor"}\n')

    def test_cli_rejects_a_third_registered_held_module_source_descriptor(self):
        verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
        module_name = "stage_d_private_state_unexpected_cli_source"
        self.assertNotIn(module_name, _HELD_MODULE_SOURCES)
        with tempfile.TemporaryDirectory() as temporary:
            source_path = Path(temporary) / "unexpected-source.py"
            source_path.write_bytes(b'VALUE = "unexpected"\n')
            load_module(module_name, source_path)
            try:
                with patched_synthetic_cli_constants(
                    materials
                ), synthetic_task5_observations(
                    facts=materials["facts"],
                    verifier_fd=verifier_fd,
                ):
                    code, stdout, stderr = self.invoke_main(
                        [
                            "--binding-fd",
                            str(binding_fd),
                            "--deployment-record-fd",
                            str(record_fd),
                        ],
                        argv0=f"/proc/self/fd/{verifier_fd}",
                    )
            finally:
                _release_held_module_source(module_name)
                sys.modules.pop(module_name, None)
        self.assertNotIn(module_name, _HELD_MODULE_SOURCES)
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, b'{"error":"unexpected-file-descriptor"}\n')

    def test_cli_failure_is_one_bounded_json_line_and_never_partial_success(self):
        verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
        with patched_synthetic_cli_constants(materials), synthetic_task5_observations(
            facts=materials["facts"],
            verifier_fd=verifier_fd,
            process_error=verifier.VerificationError("synthetic-private-gate-failed"),
        ):
            code, stdout, stderr = self.invoke_main(
                ["--binding-fd", str(binding_fd), "--deployment-record-fd", str(record_fd)],
                argv0=f"/proc/self/fd/{verifier_fd}",
            )
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, b'{"error":"synthetic-private-gate-failed"}\n')

    def test_non_verification_exceptions_are_always_fixed_internal_errors(self):
        for exception in (
            RuntimeError("PRIVATE-SENTINEL"),
            KeyError("PRIVATE-SENTINEL"),
            ValueError("private-sentinel"),
        ):
            verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
            with self.subTest(exception=type(exception).__name__), patched_synthetic_cli_constants(
                materials
            ), synthetic_task5_observations(
                facts=materials["facts"],
                verifier_fd=verifier_fd,
                process_error=exception,
            ):
                code, stdout, stderr = self.invoke_main(
                    [
                        "--binding-fd",
                        str(binding_fd),
                        "--deployment-record-fd",
                        str(record_fd),
                    ],
                    argv0=f"/proc/self/fd/{verifier_fd}",
                )
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, b"")
                self.assertEqual(stderr, b'{"error":"internal-error"}\n')
                self.assertNotIn(b"PRIVATE-SENTINEL", stderr)
                self.assertNotIn(b"private-sentinel", stderr)
                self.assertNotIn(b"Traceback", stderr)
            self.doCleanups()

    def test_argv_materialization_exception_is_a_fixed_internal_error(self):
        class ExplodingArguments:
            def __len__(self):
                return 1

            def __getitem__(self, _index):
                raise RuntimeError("PRIVATE-SENTINEL")

        stdout = types.SimpleNamespace(buffer=types.SimpleNamespace(write=mock.Mock()))
        stderr = types.SimpleNamespace(buffer=types.SimpleNamespace(write=mock.Mock()))
        with mock.patch.object(sys, "stdout", stdout), mock.patch.object(
            sys, "stderr", stderr
        ):
            code = verifier.main(ExplodingArguments())
        self.assertEqual(code, 1)
        self.assertEqual(stdout.buffer.write.call_args_list, [])
        self.assertEqual(
            stderr.buffer.write.call_args_list,
            [mock.call(b'{"error":"internal-error"}\n')],
        )

    def test_every_synthetic_observation_leaf_fails_through_real_main_pipeline(self):
        baseline = synthetic_cli_materials(f"sha256:{'3' * 64}")["facts"]
        for fact_name, fact in baseline.items():
            for path in walk_leaf_paths(fact):
                facts = copy.deepcopy(baseline)
                replace_leaf(facts[fact_name], path)
                verifier_fd, binding_fd, record_fd, materials = self.make_cli_fds()
                with self.subTest(fact=fact_name, path=path), patched_synthetic_cli_constants(
                    materials
                ), synthetic_task5_observations(
                    facts=facts, verifier_fd=verifier_fd
                ):
                    code, stdout, stderr = self.invoke_main(
                        [
                            "--binding-fd",
                            str(binding_fd),
                            "--deployment-record-fd",
                            str(record_fd),
                        ],
                        argv0=f"/proc/self/fd/{verifier_fd}",
                    )
                    self.assertNotEqual(code, 0)
                    self.assertEqual(stdout, b"")
                    self.assertRegex(stderr, rb'^\{"error":"[a-z0-9-]+"\}\n$')
                    self.assertNotEqual(stderr, b'{"error":"unexpected-file-descriptor"}\n')
                self.doCleanups()

    def test_real_verifier_reader_hashes_stable_read_only_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "verifier.py"
            source = b"synthetic reviewed verifier bytes\n"
            path.write_bytes(source)
            path.chmod(0o444)
            fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            self.addCleanup(os.close, fd)
            observed = os.fstat(fd)
            root_stat = types.SimpleNamespace(
                st_dev=observed.st_dev,
                st_ino=observed.st_ino,
                st_mode=stat.S_IFREG | 0o444,
                st_uid=0,
                st_gid=0,
                st_nlink=1,
                st_size=observed.st_size,
                st_mtime_ns=observed.st_mtime_ns,
                st_ctime_ns=observed.st_ctime_ns,
            )
            with mock.patch.object(verifier.os, "fstat", return_value=root_stat):
                fact = verifier._read_verifier_file_fact(fd)
        self.assertEqual(fact.digest, "sha256:" + hashlib.sha256(source).hexdigest())
        self.assertEqual(fact.access_mode, "read-only")
        self.assertEqual(fact.size, len(source))

    def test_real_verifier_reader_rejects_each_inode_contract_leaf(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "verifier.py"
            path.write_bytes(b"synthetic reviewed verifier bytes\n")
            path.chmod(0o444)
            fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            self.addCleanup(os.close, fd)
            observed = os.fstat(fd)
            baseline = {
                "st_dev": observed.st_dev,
                "st_ino": observed.st_ino,
                "st_mode": stat.S_IFREG | 0o444,
                "st_uid": 0,
                "st_gid": 0,
                "st_nlink": 1,
                "st_size": observed.st_size,
                "st_mtime_ns": observed.st_mtime_ns,
                "st_ctime_ns": observed.st_ctime_ns,
            }
            for mutation in (
                {"st_uid": 997},
                {"st_gid": 988},
                {"st_mode": stat.S_IFDIR | 0o444},
                {"st_nlink": 2},
                {"st_mode": stat.S_IFREG | 0o644},
                {"st_mode": stat.S_IFREG | 0o544},
            ):
                bad_stat = types.SimpleNamespace(**{**baseline, **mutation})
                with self.subTest(mutation=mutation), mock.patch.object(
                    verifier.os, "fstat", return_value=bad_stat
                ), self.assertRaisesRegex(verifier.VerificationError, "verifier-fd-invalid"):
                    verifier._read_verifier_file_fact(fd)

    def test_real_verifier_reader_rejects_pre_post_stat_or_byte_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "verifier.py"
            source = b"synthetic reviewed verifier bytes\n"
            path.write_bytes(source)
            path.chmod(0o444)
            fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            self.addCleanup(os.close, fd)
            observed = os.fstat(fd)
            baseline = types.SimpleNamespace(
                st_dev=observed.st_dev,
                st_ino=observed.st_ino,
                st_mode=stat.S_IFREG | 0o444,
                st_uid=0,
                st_gid=0,
                st_nlink=1,
                st_size=observed.st_size,
                st_mtime_ns=observed.st_mtime_ns,
                st_ctime_ns=observed.st_ctime_ns,
            )
            changed = types.SimpleNamespace(**{**vars(baseline), "st_ino": observed.st_ino + 1})
            with mock.patch.object(
                verifier.os, "fstat", side_effect=[baseline, changed, changed]
            ), self.assertRaisesRegex(verifier.VerificationError, "verifier-file-changed"):
                verifier._read_verifier_file_fact(fd)
            with mock.patch.object(
                verifier.os, "fstat", return_value=baseline
            ), mock.patch.object(
                verifier.os, "pread", side_effect=[source, b"x" * len(source)]
            ), self.assertRaisesRegex(verifier.VerificationError, "verifier-file-changed"):
                verifier._read_verifier_file_fact(fd)

    def test_large_bounded_json_bytes_parse_without_pipe_capacity_deadlock(self):
        script = """
value = module._parse_json_bytes(b'{}' + b' ' * 100000)
raise SystemExit(0 if value == {} else 1)
"""
        completed = run_isolated_verifier_program(script)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_inherited_verifier_open_file_description_must_be_read_only(self):
        with tempfile.NamedTemporaryFile() as opened:
            opened.write(b"synthetic verifier bytes")
            opened.flush()
            observed = os.fstat(opened.fileno())
            fake_root_read_only_stat = types.SimpleNamespace(
                st_dev=observed.st_dev,
                st_ino=observed.st_ino,
                st_mode=stat.S_IFREG | 0o444,
                st_uid=0,
                st_gid=0,
                st_nlink=1,
                st_size=observed.st_size,
                st_mtime_ns=observed.st_mtime_ns,
                st_ctime_ns=observed.st_ctime_ns,
            )
            with mock.patch.object(
                verifier.os, "fstat", return_value=fake_root_read_only_stat
            ), self.assertRaisesRegex(
                verifier.VerificationError, "verifier-fd-not-read-only"
            ):
                verifier._read_verifier_file_fact(opened.fileno())


class IsolatedVerifierHelperSourceOnlyTests(unittest.TestCase):
    FORGED_MARKER = "F81_FORGED_TIMESTAMP_PYC_EXECUTED"

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.verifier_path = Path(self.temporary.name) / VERIFIER_PATH.name
        self.verifier_path.write_bytes(VERIFIER_PATH.read_bytes())
        source_stat = self.verifier_path.stat()
        pyc_path = Path(importlib.util.cache_from_source(str(self.verifier_path)))
        pyc_path.parent.mkdir()
        forged_code = compile(
            f'raise RuntimeError("{self.FORGED_MARKER}")\n',
            str(self.verifier_path),
            "exec",
        )
        pyc_path.write_bytes(
            importlib._bootstrap_external._code_to_timestamp_pyc(
                forged_code,
                int(source_stat.st_mtime),
                source_stat.st_size,
            )
        )

    def test_socket_creation_helper_executes_held_source_not_matching_timestamp_pyc(self):
        with mock.patch.dict(globals(), {"VERIFIER_PATH": self.verifier_path}):
            result = SocketAuditHookTests().run_isolated_socket_creation("AF_UNIX")
        self.assertNotIn(self.FORGED_MARKER, result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_other_socket_family_helper_executes_held_source_not_matching_timestamp_pyc(self):
        case = SocketAuditHookTests(
            methodName="test_other_network_socket_families_are_closed_without_a_socket_syscall"
        )
        try:
            with mock.patch.dict(globals(), {"VERIFIER_PATH": self.verifier_path}):
                case.test_other_network_socket_families_are_closed_without_a_socket_syscall()
        except AssertionError as error:
            self.assertIn(self.FORGED_MARKER, str(error))
            raise
        finally:
            case.doCleanups()

    def test_large_json_helper_executes_held_source_not_matching_timestamp_pyc(self):
        case = VerifierCliTests(
            methodName="test_large_bounded_json_bytes_parse_without_pipe_capacity_deadlock"
        )
        try:
            with mock.patch.dict(globals(), {"VERIFIER_PATH": self.verifier_path}):
                case.test_large_bounded_json_bytes_parse_without_pipe_capacity_deadlock()
        except AssertionError as error:
            self.assertIn(self.FORGED_MARKER, str(error))
            raise
        finally:
            case.doCleanups()

    def test_parent_drains_child_then_rechecks_held_source_path_and_bytes(self):
        program = """
from pathlib import Path
replacement = Path(source_path + ".replacement")
replacement.write_bytes(source_bytes)
os.replace(replacement, source_path)
sys.stdout.write("x" * 100000)
"""
        with mock.patch.dict(
            globals(), {"VERIFIER_PATH": self.verifier_path}
        ), self.assertRaisesRegex(AssertionError, "module-source-drift"):
            run_isolated_verifier_program(program)


class AuthorityAggregationDigestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verifier.install_socket_audit_hook()

    def test_authority_source_digest_is_recomputed_not_accepted_by_shape(self):
        binding, record = task5_binding_and_record()
        facts = valid_task5_facts()
        facts["authority"]["authority_probe_digest"] = f"sha256:{'8' * 64}"
        with self.assertRaisesRegex(verifier.VerificationError, "authority-facts-invalid"):
            verifier.verify_private_deployment(
                binding, record, dependencies=task5_dependencies(facts=facts)
            )


class DescriptorRelativePathContinuationTests(unittest.TestCase):
    def make_home(self, root: Path, data: bytes = b"synthetic credential bytes") -> Path:
        home = root / "home"
        home.mkdir(mode=0o700)
        credential = home / "auth.json"
        credential.write_bytes(data)
        credential.chmod(0o600)
        return home

    def test_wrong_directory_owner_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            with self.assertRaisesRegex(verifier.VerificationError, "directory-owner-mismatch"):
                verifier.scan_directory_twice(
                    home,
                    expected_uid=os.getuid() + 1,
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )

    def test_wrong_file_owner_fact_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            original_scan = verifier.scan_regular_file_at

            def report_wrong_file_owner(parent_fd: int, name: str):
                fact = original_scan(parent_fd, name)
                return dataclasses.replace(fact, uid=fact.uid + 1)

            with mock.patch.object(
                verifier,
                "scan_regular_file_at",
                side_effect=report_wrong_file_owner,
            ):
                with self.assertRaisesRegex(verifier.VerificationError, "file-owner-mismatch"):
                    verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )

    def test_absent_target_requires_a_present_private_parent(self):
        with tempfile.TemporaryDirectory() as temporary:
            missing_parent = Path(temporary) / "missing-parent"
            with self.assertRaisesRegex(verifier.VerificationError, "directory-missing"):
                verifier.verify_absent_target(
                    missing_parent,
                    "future.used",
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                )

    def test_exact_absent_target_is_reported_without_rejecting_other_generations(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "replay"
            parent.mkdir(mode=0o700)
            other = parent / "other-generation.used"
            other.write_bytes(b"existing other generation")
            other.chmod(0o600)

            self.assertEqual(
                verifier.verify_absent_target(
                    parent,
                    "future.used",
                    expected_uid=os.getuid(),
                    expected_gid=os.getgid(),
                    expected_mode=0o700,
                ),
                {"target_name": "future.used", "status": "absent"},
            )

    def test_absent_target_rejects_float_identity_expectations(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "replay"
            parent.mkdir(mode=0o700)
            for field in ("expected_uid", "expected_gid"):
                arguments = {
                    "expected_uid": os.getuid(),
                    "expected_gid": os.getgid(),
                    "expected_mode": 0o700,
                }
                arguments[field] = float(arguments[field])
                with self.subTest(field=field), self.assertRaisesRegex(
                    verifier.VerificationError, "directory-expectation-invalid"
                ):
                    verifier.verify_absent_target(parent, "future.used", **arguments)

    def test_absent_target_rejects_an_existing_exact_file_or_symlink(self):
        makers = (
            ("file", lambda path: path.write_bytes(b"present")),
            ("symlink", lambda path: path.symlink_to("other-generation.used")),
        )
        for label, maker in makers:
            with self.subTest(kind=label), tempfile.TemporaryDirectory() as temporary:
                parent = Path(temporary) / "replay"
                parent.mkdir(mode=0o700)
                maker(parent / "future.used")
                with self.assertRaisesRegex(verifier.VerificationError, "target-present"):
                    verifier.verify_absent_target(
                        parent,
                        "future.used",
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )

    def test_absent_target_rejects_non_basename_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "replay"
            parent.mkdir(mode=0o700)
            for target_name in ("", ".", "..", "nested/future.used", "future\x00.used"):
                with self.subTest(target=target_name), self.assertRaisesRegex(
                    verifier.VerificationError, "target-name-invalid"
                ):
                    verifier.verify_absent_target(
                        parent,
                        target_name,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )

    def test_parent_rename_to_directory_or_symlink_swap_fails_closed_in_a_loop(self):
        for replacement_kind in ("directory", "symlink"):
            for attempt in range(5):
                with self.subTest(kind=replacement_kind, attempt=attempt), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    home = self.make_home(root)
                    original_scandir = verifier.os.scandir
                    mutated = False

                    def perform_swap():
                        nonlocal mutated
                        if not mutated:
                            mutated = True
                            held_home = root / "held-home"
                            home.rename(held_home)
                            if replacement_kind == "directory":
                                replacement = self.make_home(root, b"replacement bytes")
                                self.assertEqual(replacement, home)
                            else:
                                home.symlink_to(held_home, target_is_directory=True)

                    def swap_after_enumeration(directory_fd):
                        return ScandirAfterEnumeration(
                            original_scandir(directory_fd), perform_swap
                        )

                    with mock.patch.object(
                        verifier.os, "scandir", side_effect=swap_after_enumeration
                    ):
                        with self.assertRaisesRegex(
                            verifier.VerificationError, "directory-binding-changed"
                        ):
                            verifier.scan_directory_twice(
                                home,
                                expected_uid=os.getuid(),
                                expected_gid=os.getgid(),
                                expected_mode=0o700,
                            )

    def test_unrelated_ancestor_sibling_churn_does_not_change_target_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ancestor = root / "ancestor"
            ancestor.mkdir(mode=0o700)
            home = self.make_home(ancestor)
            credential = home / "auth.json"
            before_home = home.stat()
            before_credential = credential.stat()
            original_scandir = verifier.os.scandir
            churned = False

            def perform_sibling_churn():
                nonlocal churned
                if not churned:
                    churned = True
                    before_ancestor = ancestor.stat()
                    sibling = ancestor / "unrelated-sibling"
                    sibling.mkdir(mode=0o700)
                    sibling.rmdir()
                    os.utime(
                        ancestor,
                        ns=(
                            before_ancestor.st_atime_ns,
                            before_ancestor.st_mtime_ns + 1_000_000_000,
                        ),
                    )
                    after_ancestor = ancestor.stat()
                    self.assertEqual(
                        (after_ancestor.st_dev, after_ancestor.st_ino),
                        (before_ancestor.st_dev, before_ancestor.st_ino),
                    )
                    self.assertNotEqual(
                        after_ancestor.st_mtime_ns,
                        before_ancestor.st_mtime_ns,
                    )

            def churn_sibling_after_target_enumeration(directory_fd):
                return ScandirAfterEnumeration(
                    original_scandir(directory_fd), perform_sibling_churn
                )

            with mock.patch.object(
                verifier.os,
                "scandir",
                side_effect=churn_sibling_after_target_enumeration,
            ):
                try:
                    result = verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )
                except verifier.VerificationError as error:
                    self.assertEqual(str(error), "directory-binding-changed")
                    self.fail("unrelated ancestor sibling churn changed target binding")

            after_home = home.stat()
            after_credential = credential.stat()
            self.assertTrue(churned)
            self.assertEqual(
                (
                    after_home.st_dev,
                    after_home.st_ino,
                    after_home.st_mtime_ns,
                    after_home.st_ctime_ns,
                ),
                (
                    before_home.st_dev,
                    before_home.st_ino,
                    before_home.st_mtime_ns,
                    before_home.st_ctime_ns,
                ),
            )
            self.assertEqual(
                (
                    after_credential.st_dev,
                    after_credential.st_ino,
                    after_credential.st_size,
                    after_credential.st_mtime_ns,
                    after_credential.st_ctime_ns,
                ),
                (
                    before_credential.st_dev,
                    before_credential.st_ino,
                    before_credential.st_size,
                    before_credential.st_mtime_ns,
                    before_credential.st_ctime_ns,
                ),
            )
            self.assertEqual(
                result.files[0].digest,
                "sha256:3b236cfd05ad283bcf5da512be0aafa6810c93efb6585af3eb02097739d506ab",
            )

    def test_inode_replacement_between_entry_scan_and_open_fails_closed_in_a_loop(self):
        for attempt in range(5):
            with self.subTest(attempt=attempt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                home = self.make_home(root)
                credential = home / "auth.json"
                original_open = verifier.os.open
                mutated = False

                def replace_before_open(path, flags, *args, **kwargs):
                    nonlocal mutated
                    if path == "auth.json" and kwargs.get("dir_fd") is not None and not mutated:
                        mutated = True
                        credential.rename(home / "old-auth.json")
                        credential.write_bytes(b"replacement credential")
                        credential.chmod(0o600)
                    return original_open(path, flags, *args, **kwargs)

                with mock.patch.object(verifier.os, "open", side_effect=replace_before_open):
                    with self.assertRaisesRegex(verifier.VerificationError, "file-inode-changed"):
                        verifier.scan_directory_twice(
                            home,
                            expected_uid=os.getuid(),
                            expected_gid=os.getgid(),
                            expected_mode=0o700,
                        )

    def test_byte_change_between_hash_read_and_final_stat_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = self.make_home(root)
            credential = home / "auth.json"
            original_read = verifier.os.read
            mutated = False

            def mutate_after_read(file_fd, maximum):
                nonlocal mutated
                chunk = original_read(file_fd, maximum)
                if chunk and not mutated:
                    mutated = True
                    before = credential.stat()
                    credential.write_bytes(b"x" * 26)
                    credential.chmod(0o600)
                    os.utime(
                        credential,
                        ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000),
                    )
                return chunk

            with mock.patch.object(verifier.os, "read", side_effect=mutate_after_read):
                with self.assertRaisesRegex(
                    verifier.VerificationError, "file-changed-while-read"
                ):
                    verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )

    def test_mixed_digest_attack_cannot_hide_by_restoring_bytes_size_and_mtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            size = 2 * 1024 * 1024
            split = size // 2
            original_bytes = b"A" * size
            alternate_bytes = b"B" * size
            home = self.make_home(root, original_bytes)
            credential = home / "auth.json"
            original_stat = credential.stat()
            original_read = verifier.os.read
            writer_fd = os.open(credential, os.O_RDWR | os.O_CLOEXEC)
            target_identity = (original_stat.st_dev, original_stat.st_ino)

            def restore_mtime() -> None:
                os.utime(
                    credential,
                    ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns),
                )

            def alternate_during_each_hash(file_fd: int, maximum: int) -> bytes:
                observed = os.fstat(file_fd)
                if (observed.st_dev, observed.st_ino) != target_identity:
                    return original_read(file_fd, maximum)
                position = os.lseek(file_fd, 0, os.SEEK_CUR)
                active_bytes = original_bytes if position < split else alternate_bytes
                self.assertEqual(os.pwrite(writer_fd, active_bytes, 0), size)
                restore_mtime()
                chunk = original_read(file_fd, maximum)
                if not chunk:
                    self.assertEqual(os.pwrite(writer_fd, original_bytes, 0), size)
                    restore_mtime()
                return chunk

            try:
                with mock.patch.object(
                    verifier.os,
                    "read",
                    side_effect=alternate_during_each_hash,
                ):
                    try:
                        accepted = verifier.scan_directory_twice(
                            home,
                            expected_uid=os.getuid(),
                            expected_gid=os.getgid(),
                            expected_mode=0o700,
                        )
                    except verifier.VerificationError as error:
                        self.assertRegex(
                            str(error),
                            "file-changed-while-read|directory-scan-changed",
                        )
                    else:
                        self.assertEqual(credential.read_bytes(), original_bytes)
                        self.assertEqual(credential.stat().st_size, size)
                        self.assertEqual(
                            credential.stat().st_mtime_ns,
                            original_stat.st_mtime_ns,
                        )
                        self.assertNotEqual(
                            accepted.files[0].digest,
                            "sha256:" + hashlib.sha256(original_bytes).hexdigest(),
                        )
                        self.fail("mixed digest was accepted after bytes/size/mtime restoration")
            finally:
                os.close(writer_fd)

    def test_stable_scan_exposes_file_and_directory_ctime_facts(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            expected_directory_ctime_ns = home.stat().st_ctime_ns
            expected_file_ctime_ns = (home / "auth.json").stat().st_ctime_ns

            result = verifier.scan_directory_twice(
                home,
                expected_uid=os.getuid(),
                expected_gid=os.getgid(),
                expected_mode=0o700,
            )

            self.assertEqual(result.ctime_ns, expected_directory_ctime_ns)
            self.assertEqual(result.files[0].ctime_ns, expected_file_ctime_ns)

    def test_deployed_shape_validator_runs_between_scans_and_mutation_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = self.make_home(root)
            credential = home / "auth.json"
            calls = 0

            def mutate_during_deployed_validation(path: Path):
                nonlocal calls
                calls += 1
                self.assertEqual(path, home)
                before = credential.stat()
                credential.write_bytes(b"z" * 26)
                credential.chmod(0o600)
                os.utime(
                    credential,
                    ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000),
                )
                return {
                    "allowed_files": ("auth.json",),
                    "file_count": 1,
                    "total_bytes": 26,
                    "digest": "sha256:b7f878d127c4f43a8846643f998343a9423144936bb53a37cc06fc2efe7dceb3",
                }

            with mock.patch.object(
                verifier,
                "_validate_deployed_provider_home_shape",
                side_effect=mutate_during_deployed_validation,
                create=True,
            ):
                with self.assertRaisesRegex(
                    verifier.VerificationError, "deployed-shape-mismatch"
                ):
                    verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )
            self.assertEqual(calls, 1)

    def test_deployed_shape_validator_result_must_match_descriptor_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = self.make_home(Path(temporary))
            mismatched_shape = {
                "allowed_files": ("auth.json",),
                "file_count": 1,
                "total_bytes": 26,
                "digest": "sha256:" + "0" * 64,
            }
            with mock.patch.object(
                verifier,
                "_validate_deployed_provider_home_shape",
                return_value=mismatched_shape,
            ):
                with self.assertRaisesRegex(
                    verifier.VerificationError, "deployed-shape-mismatch"
                ):
                    verifier.scan_directory_twice(
                        home,
                        expected_uid=os.getuid(),
                        expected_gid=os.getgid(),
                        expected_mode=0o700,
                    )


def valid_runner_success_result(verifier_digest: str) -> dict[str, object]:
    binding, record = task5_binding_and_record()
    binding = dataclasses.replace(binding, verifier_digest=verifier_digest)
    dependencies = task5_dependencies()
    dependencies.verifier_file_fact = dataclasses.replace(
        dependencies.verifier_file_fact, digest=verifier_digest
    )
    with mock.patch.object(verifier, "_socket_audit_hook_installed", True):
        return verifier.verify_private_deployment(
            binding, record, dependencies=dependencies
        )


class RootRunnerTests(unittest.TestCase):
    REVIEW_RUNNER_PATH = "docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py"
    REVIEW_VERIFIER_PATH = "docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py"

    def setUp(self):
        uid_patch = mock.patch.object(runner, "_root_uid", return_value=os.geteuid())
        gid_patch = mock.patch.object(runner, "_root_gid", return_value=os.getegid())
        uid_patch.start()
        gid_patch.start()
        self.addCleanup(uid_patch.stop)
        self.addCleanup(gid_patch.stop)

    def make_fixture(self, root: Path, *, returncode: int = 0):
        source_review_path = root / "source-review.json"
        deployment_record_path = root / "deployment-record.json"
        reviewed_source = root / "reviewed-source"
        reviewed_source.mkdir()
        runner_path = reviewed_source / "runner.py"
        verifier_path = reviewed_source / "verifier.py"
        evidence_parent = root / "evidence"
        parent_netns_path = root / "parent-netns"

        runner_bytes = RUNNER_PATH.read_bytes()
        verifier_bytes = VERIFIER_PATH.read_bytes()
        runner_path.write_bytes(runner_bytes)
        verifier_path.write_bytes(verifier_bytes)
        runner_path.chmod(0o444)
        verifier_path.chmod(0o444)
        evidence_parent.mkdir(mode=0o755)
        parent_netns_path.symlink_to("net:[4026533000]")

        deployment_record_value = valid_deployment_record()
        deployment_record_value["provider_home"]["digest"] = valid_task5_facts()[
            "provider_home"
        ]["digest"]
        deployment_record_bytes = verifier.canonical_json_bytes(deployment_record_value)
        deployment_record_path.write_bytes(deployment_record_bytes)
        deployment_record_digest = verifier.sha256_digest(deployment_record_bytes)
        source_review = {
            "record_type": "stage-d-private-deployment-source-review-v1",
            "schema_version": 1,
            "verdict": "PASS",
            "implementation_commit": "a" * 40,
            "reviewed_sources": {
                "runner": {
                    "tracked_path": self.REVIEW_RUNNER_PATH,
                    "digest": verifier.sha256_digest(runner_bytes),
                },
                "verifier": {
                    "tracked_path": self.REVIEW_VERIFIER_PATH,
                    "digest": verifier.sha256_digest(verifier_bytes),
                },
            },
            "frozen_boundary": {
                "runtime_commit": RUNTIME_COMMIT,
                "runtime_diff_status": "clean",
                "test_receipt_path": "docs/evidence/20260805-ghb-stage-d-test-receipt.json",
                "test_receipt_diff_status": "clean",
            },
            "unresolved_findings": [],
        }
        source_review_bytes = verifier.canonical_json_bytes(source_review)
        source_review_path.write_bytes(source_review_bytes)
        verifier_digest = verifier.sha256_digest(verifier_bytes)
        success_result = valid_runner_success_result(verifier_digest)
        success_result["deployment_record_digest"] = deployment_record_digest
        success_result["checks"][0]["source_digest"] = deployment_record_digest
        verifier_stat = verifier_path.stat()
        success_result["checks"][3]["source_digest"] = verifier_digest
        success_result["checks"][3]["result"] = {
            "device": verifier_stat.st_dev,
            "inode": verifier_stat.st_ino,
            "mode": f"{stat.S_IMODE(verifier_stat.st_mode):04o}",
            "uid": verifier_stat.st_uid,
            "gid": verifier_stat.st_gid,
            "link_count": verifier_stat.st_nlink,
            "size": verifier_stat.st_size,
            "mtime_ns": verifier_stat.st_mtime_ns,
            "ctime_ns": verifier_stat.st_ctime_ns,
            "digest": verifier_digest,
            "access_mode": "read-only",
        }
        provider_contract = deployment_record_value["provider_home"]
        provider_result = success_result["checks"][5]["result"]
        for field in (
            "path", "uid", "gid", "mode", "allowed_files", "file_count",
            "total_bytes", "digest",
        ):
            provider_result[field] = copy.deepcopy(provider_contract[field])
        success_result["checks"][5]["source_digest"] = provider_contract["digest"]
        success_stdout = verifier.canonical_json_bytes(success_result) + b"\n"

        observed_calls = []

        def executor(argv, **kwargs):
            snapshot = kwargs.copy()
            snapshot["_pass_fd_access_modes"] = tuple(
                fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE
                for fd in kwargs["pass_fds"]
            )
            observed_calls.append((tuple(argv), snapshot))
            if returncode == 0:
                kwargs["stdout"].write(success_stdout)
                kwargs["stdout"].flush()
            else:
                kwargs["stderr"].write(b'{"error":"verifier-rejected"}\n')
                kwargs["stderr"].flush()
            return types.SimpleNamespace(returncode=returncode)

        config = runner.RunnerConfig(
            source_review_path=source_review_path,
            deployment_record_path=deployment_record_path,
            expected_implementation_commit="a" * 40,
            runner_path=runner_path,
            verifier_path=verifier_path,
            evidence_parent=evidence_parent,
            run_id="synthetic-run-001",
            started_at_utc="2026-08-06T12:34:56Z",
            parent_netns_path=parent_netns_path,
            expected_deployment_record_digest=deployment_record_digest,
        )
        return types.SimpleNamespace(
            config=config,
            executor=executor,
            calls=observed_calls,
            source_review_bytes=source_review_bytes,
            deployment_record_bytes=deployment_record_bytes,
            deployment_record_digest=deployment_record_digest,
            runner_bytes=runner_bytes,
            verifier_bytes=verifier_bytes,
            success_stdout=success_stdout,
        )

    def test_review_record_commit_must_match_external_frozen_commit(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            review = json.loads(fixture.source_review_bytes)
            review["implementation_commit"] = "0" * 40
            mismatched = verifier.canonical_json_bytes(review)

            with self.assertRaisesRegex(
                runner.RunnerError, "^review-implementation-commit-mismatch$"
            ):
                runner._parse_review_record(
                    mismatched,
                    expected_implementation_commit="a" * 40,
                )

    def assert_success_transcript_rejected(
        self,
        fixture,
        result: dict[str, object],
        *,
        raw_sentinel: bytes | None = None,
    ) -> None:
        stdout_bytes = verifier.canonical_json_bytes(result) + b"\n"

        def executor(argv, **kwargs):
            kwargs["stdout"].write(stdout_bytes)
            kwargs["stdout"].flush()
            return types.SimpleNamespace(returncode=0)

        with self.assertRaisesRegex(
            runner.RunnerError, "verifier-transcript-invalid"
        ) as caught:
            runner.run_reviewed_verifier(fixture.config, executor=executor)
        evidence = caught.exception.evidence_path
        self.assertIsNotNone(evidence)
        self.assertEqual((evidence / "stdout.json").read_bytes(), stdout_bytes)
        execution_bytes = (evidence / "execution-record.json").read_bytes()
        execution = json.loads(execution_bytes)
        self.assertEqual(execution["verifier_transcript"]["envelope"], "invalid")
        self.assertEqual(
            execution["verifier_transcript"]["error_code"],
            "verifier-transcript-invalid",
        )
        self.assertIn(
            "verifier-transcript-invalid", execution["integrity_error_codes"]
        )
        if raw_sentinel is not None:
            self.assertIn(raw_sentinel, stdout_bytes)
            self.assertNotIn(raw_sentinel, execution_bytes)
        self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_ordinary_result_key_cannot_hide_credential_sentinel(self):
        sentinel = b"CREDENTIAL-BYTES-SENTINEL"
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            result = json.loads(fixture.success_stdout)
            result["checks"][0]["result"]["note"] = sentinel.decode("ascii")
            self.assert_success_transcript_rejected(
                fixture, result, raw_sentinel=sentinel
            )

    def test_nested_result_mappings_reject_ordinary_unknown_fields(self):
        sentinel = b"CREDENTIAL-BYTES-SENTINEL"
        mutations = (
            lambda result: result["checks"][1]["result"]["capabilities"].__setitem__(
                "note", sentinel.decode("ascii")
            ),
            lambda result: result["checks"][1]["result"]["environment"].__setitem__(
                "note", sentinel.decode("ascii")
            ),
            lambda result: result["checks"][5]["result"]["credential_file"].__setitem__(
                "note", sentinel.decode("ascii")
            ),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, mutate in enumerate(mutations):
                with self.subTest(index=index):
                    fixture_root = root / f"case-{index}"
                    fixture_root.mkdir()
                    fixture = self.make_fixture(fixture_root)
                    result = json.loads(fixture.success_stdout)
                    mutate(result)
                    self.assert_success_transcript_rejected(
                        fixture, result, raw_sentinel=sentinel
                    )

    def test_every_top_level_success_leaf_is_value_bound(self):
        zero_digest = "sha256:" + "0" * 64
        mutations = (
            ("record_type", "stage-d-private-deployment-verification-v2"),
            ("status", "fail"),
            ("runtime_commit", "0" * 40),
            ("source_digest", zero_digest),
            ("deployment_record_digest", zero_digest),
            ("binding_set_digest", zero_digest),
            ("exact_argv_digest", zero_digest),
            ("verifier_digest", zero_digest),
            ("client_uids", [1]),
            ("client_gids", [1]),
            ("supplementary_groups", [1]),
            ("no_new_privs", False),
            ("capability_sets_zero", False),
            ("network_namespace", "shared-or-routed"),
            ("credential_file_hashed", False),
            ("credential_semantics_inspected", True),
            ("credential_content_emitted", True),
            ("authority_probe_digest", zero_digest),
            ("provider_invocation_by_verifier", "invoked"),
            ("canary_invocation_by_verifier", "invoked"),
            ("replay_target", "present"),
            ("canary_target", "present"),
            ("deployment_record_canary_status", "pass"),
            ("checks", []),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, (field, replacement) in enumerate(mutations):
                with self.subTest(field=field):
                    fixture_root = root / f"case-{index:02d}"
                    fixture_root.mkdir()
                    fixture = self.make_fixture(fixture_root)
                    result = json.loads(fixture.success_stdout)
                    result[field] = replacement
                    self.assert_success_transcript_rejected(fixture, result)

    def test_each_check_result_has_a_closed_typed_value_bound_envelope(self):
        sentinel = b"CREDENTIAL-BYTES-SENTINEL"
        contracts = (
            ("runtime_commit", 1, "runtime_commit", "0" * 40),
            ("uids", "997", "cwd", "/tmp"),
            ("netns_inode", "4026533001", "interfaces", ["lo", "eth0"]),
            ("device", "8", "access_mode", "read-write"),
            ("git_remote_count", "0", "git_status", "dirty"),
            ("uid", "997", "path", "/tmp/provider-home"),
            ("device", "12", "path", "/tmp/termination-root"),
            ("ready", "true", "ready", False),
            ("parent_path", 1, "target", "present"),
            ("parent_path", 1, "target", "present"),
            ("replay_target", 1, "replay_target", "present"),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for check_index, contract in enumerate(contracts):
                type_field, wrong_type, invariant_field, wrong_invariant = contract
                for mutation in ("unknown", "missing", "wrong-type", "wrong-invariant"):
                    with self.subTest(check=check_index, mutation=mutation):
                        fixture_root = root / f"check-{check_index:02d}-{mutation}"
                        fixture_root.mkdir()
                        fixture = self.make_fixture(fixture_root)
                        result = json.loads(fixture.success_stdout)
                        check_result = result["checks"][check_index]["result"]
                        raw_sentinel = None
                        if mutation == "unknown":
                            check_result["note"] = sentinel.decode("ascii")
                            raw_sentinel = sentinel
                        elif mutation == "missing":
                            check_result.pop(next(iter(check_result)))
                        elif mutation == "wrong-type":
                            check_result[type_field] = wrong_type
                        else:
                            check_result[invariant_field] = wrong_invariant
                        self.assert_success_transcript_rejected(
                            fixture, result, raw_sentinel=raw_sentinel
                        )

    def test_runner_held_check_source_digests_are_cross_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for case_index, check_index in enumerate((0, 3, 4, 5, 7)):
                with self.subTest(check=check_index):
                    fixture_root = root / f"case-{case_index:02d}"
                    fixture_root.mkdir()
                    fixture = self.make_fixture(fixture_root)
                    result = json.loads(fixture.success_stdout)
                    result["checks"][check_index]["source_digest"] = (
                        "sha256:" + "0" * 64
                    )
                    self.assert_success_transcript_rejected(fixture, result)

    def assert_dynamic_check_source_digest_rejected(self, check_index: int) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            result = json.loads(fixture.success_stdout)
            result["checks"][check_index]["source_digest"] = "sha256:" + "0" * 64
            self.assert_success_transcript_rejected(fixture, result)

    def test_process_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(1)

    def test_network_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(2)

    def test_termination_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(6)

    def test_replay_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(8)

    def test_canary_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(9)

    def test_claim_check_source_digest_is_recomputed(self):
        self.assert_dynamic_check_source_digest_rejected(10)

    def test_provider_aggregate_is_recomputed_from_credential_fact(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            result = json.loads(fixture.success_stdout)
            result["checks"][5]["result"]["credential_file"]["digest"] = (
                "sha256:" + "9" * 64
            )
            self.assert_success_transcript_rejected(fixture, result)

    def test_authority_projection_digest_is_recomputed(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            result = json.loads(fixture.success_stdout)
            result["checks"][7]["result"]["key_id"] = "sha256:" + "9" * 64
            self.assert_success_transcript_rejected(fixture, result)

    def test_build_child_argv_is_the_exact_closed_execution_chain(self):
        actual = runner.build_child_argv(
            verifier_fd=31,
            binding_fd=32,
            deployment_record_fd=33,
        )
        self.assertEqual(
            actual,
            (
                "/usr/bin/unshare", "--net", "--",
                "/usr/bin/setpriv", "--reuid=997", "--regid=988", "--clear-groups",
                "--no-new-privs", "--inh-caps=-all", "--ambient-caps=-all",
                "--bounding-set=-all",
                "/usr/bin/env", "-i",
                "PYTHONDONTWRITEBYTECODE=1",
                f"PYTHONPATH={SOURCE_ROOT}",
                "LC_ALL=C.UTF-8",
                "/usr/bin/python3.12", "/proc/self/fd/31",
                "--binding-fd", "32",
                "--deployment-record-fd", "33",
            ),
        )
        self.assertNotIn("HOME", "\n".join(actual))
        self.assertNotIn("TOKEN", "\n".join(actual))
        required_tokens = (
            "--net", "--clear-groups", "--no-new-privs", "--inh-caps=-all",
            "--ambient-caps=-all", "--bounding-set=-all", "-i",
            "PYTHONDONTWRITEBYTECODE=1", f"PYTHONPATH={SOURCE_ROOT}",
            "LC_ALL=C.UTF-8", "/proc/self/fd/31",
        )
        for token in required_tokens:
            with self.subTest(token=token):
                self.assertEqual(actual.count(token), 1)

    def test_build_child_argv_rejects_invalid_or_aliased_descriptors(self):
        invalid = (
            (-1, 4, 5), (0, 4, 5), (1, 4, 5), (2, 4, 5),
            (3, 3, 5), (3, 4, 4), (3, 4, 3),
        )
        for verifier_fd, binding_fd, record_fd in invalid:
            with self.subTest(fds=(verifier_fd, binding_fd, record_fd)):
                with self.assertRaisesRegex(runner.RunnerError, "child-fd-invalid"):
                    runner.build_child_argv(
                        verifier_fd=verifier_fd,
                        binding_fd=binding_fd,
                        deployment_record_fd=record_fd,
                    )

    def test_build_child_argv_accepts_max_fd_and_rejects_larger_integers(self):
        maximum_fd = 2_147_483_647
        self.assertIn(
            f"/proc/self/fd/{maximum_fd}",
            runner.build_child_argv(
                verifier_fd=maximum_fd,
                binding_fd=maximum_fd - 1,
                deployment_record_fd=maximum_fd - 2,
            ),
        )
        for invalid_fd in (maximum_fd + 1, int("9" * 100)):
            with self.subTest(invalid_fd=invalid_fd):
                with self.assertRaisesRegex(runner.RunnerError, "child-fd-invalid"):
                    runner.build_child_argv(
                        verifier_fd=invalid_fd,
                        binding_fd=4,
                        deployment_record_fd=5,
                    )

    def test_create_run_directory_is_fresh_and_rejects_reuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "evidence"
            parent.mkdir(mode=0o755)
            digest = "sha256:" + "d" * 64
            created = runner.create_run_directory(
                parent, deployment_record_digest=digest, run_id="run-001"
            )
            self.assertEqual(created, parent / digest / "run-001")
            self.assertTrue(created.is_dir())
            with self.assertRaisesRegex(runner.RunnerError, "run-directory-exists"):
                runner.create_run_directory(
                    parent, deployment_record_digest=digest, run_id="run-001"
                )

    def test_create_run_directory_rejects_parent_contract_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            digest = "sha256:" + "d" * 64
            real_parent = root / "real"
            real_parent.mkdir(mode=0o755)
            symlink_parent = root / "link"
            symlink_parent.symlink_to(real_parent, target_is_directory=True)
            cases = (
                ("symlink", symlink_parent, "evidence-parent-symlink"),
                ("mode", real_parent, "evidence-parent-mode"),
            )
            for label, parent, error in cases:
                with self.subTest(label=label):
                    if label == "mode":
                        parent.chmod(0o777)
                    with self.assertRaisesRegex(runner.RunnerError, error):
                        runner.create_run_directory(
                            parent, deployment_record_digest=digest, run_id="run-001"
                        )

    def test_create_run_directory_rejects_symlink_in_parent_ancestor_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            real = root / "real"
            real.mkdir()
            evidence = real / "evidence"
            evidence.mkdir(mode=0o755)
            (root / "linked").symlink_to(real, target_is_directory=True)
            with self.assertRaisesRegex(runner.RunnerError, "evidence-parent-symlink"):
                runner.create_run_directory(
                    root / "linked/evidence",
                    deployment_record_digest="sha256:" + "d" * 64,
                    run_id="run-001",
                )

    def test_new_directories_get_exact_modes_under_restrictive_operator_umask(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "evidence"
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            digest = "sha256:" + "d" * 64
            previous_umask = os.umask(0o077)
            try:
                created = runner.create_run_directory(
                    parent,
                    deployment_record_digest=digest,
                    run_id="run-001",
                )
            finally:
                os.umask(previous_umask)
            self.assertEqual(stat.S_IMODE(created.parent.stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE(created.stat().st_mode), 0o700)

    def test_create_run_directory_rejects_symlink_or_permissive_digest_directory(self):
        digest = "sha256:" + "d" * 64
        for label in ("symlink", "mode"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                parent = root / "evidence"
                parent.mkdir(mode=0o755)
                digest_path = parent / digest
                if label == "symlink":
                    target = root / "outside"
                    target.mkdir(mode=0o755)
                    digest_path.symlink_to(target, target_is_directory=True)
                    expected_error = "digest-directory-symlink"
                else:
                    digest_path.mkdir(mode=0o755)
                    digest_path.chmod(0o777)
                    expected_error = "digest-directory-contract-invalid"
                with self.assertRaisesRegex(runner.RunnerError, expected_error):
                    runner.create_run_directory(
                        parent, deployment_record_digest=digest, run_id="run-001"
                    )

    def test_run_packages_raw_artifacts_and_uses_only_fake_executor(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            with mock.patch.object(
                runner.subprocess,
                "run",
                side_effect=AssertionError("real subprocess.run was called"),
            ):
                evidence = runner.run_reviewed_verifier(
                    fixture.config, executor=fixture.executor
                )

            self.assertEqual(len(fixture.calls), 1)
            argv, call = fixture.calls[0]
            self.assertEqual(
                argv,
                runner.build_child_argv(
                    verifier_fd=call["pass_fds"][0],
                    binding_fd=call["pass_fds"][1],
                    deployment_record_fd=call["pass_fds"][2],
                ),
            )
            self.assertTrue(call["close_fds"])
            self.assertEqual(call["env"], {})
            self.assertEqual(call["umask"], 0o077)
            self.assertEqual(call["cwd"], "/")
            self.assertEqual(call["stdin"], subprocess.DEVNULL)
            self.assertEqual(call["_pass_fd_access_modes"], (os.O_RDONLY,) * 3)
            self.assertEqual(
                set(path.name for path in evidence.iterdir()),
                {
                    "runner.py", "runner.sha256", "verifier.py", "verifier.sha256",
                    "source-review.json", "input-binding.json", "execution-record.json",
                    "stdout.json", "stderr.txt", "exit-code.txt",
                    "deployment-record.json", "SHA256SUMS",
                },
            )
            self.assertEqual((evidence / "runner.py").read_bytes(), fixture.runner_bytes)
            self.assertEqual((evidence / "verifier.py").read_bytes(), fixture.verifier_bytes)
            self.assertEqual(
                (evidence / "source-review.json").read_bytes(), fixture.source_review_bytes
            )
            self.assertEqual(
                (evidence / "deployment-record.json").read_bytes(),
                fixture.deployment_record_bytes,
            )
            self.assertEqual(
                (evidence / "stdout.json").read_bytes(),
                fixture.success_stdout,
            )
            self.assertEqual((evidence / "stderr.txt").read_bytes(), b"")
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"0\n")
            binding = json.loads((evidence / "input-binding.json").read_bytes())
            self.assertEqual(
                binding["review_record_digest"],
                verifier.sha256_digest(fixture.source_review_bytes),
            )
            self.assertEqual(binding["runner_digest"], verifier.sha256_digest(fixture.runner_bytes))
            self.assertEqual(
                binding["verifier_digest"], verifier.sha256_digest(fixture.verifier_bytes)
            )
            self.assertEqual(binding["deployment_record_digest"], fixture.deployment_record_digest)
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            for facts in execution["source_facts_before"].values():
                self.assertIn("ctime_ns", facts)
            self.assertEqual(
                execution["source_facts_before"], execution["source_facts_after"]
            )
            self.assertEqual(execution["verifier_transcript"]["envelope"], "success")
            self.assertIsNone(execution["verifier_transcript"]["error_code"])
            self.assertIsNone(execution["verifier_transcript"]["verifier_error_code"])

            checksum_lines = (evidence / "SHA256SUMS").read_text(encoding="ascii").splitlines()
            expected_names = sorted(
                path.name for path in evidence.iterdir() if path.name != "SHA256SUMS"
            )
            self.assertEqual([line.split("  ", 1)[1] for line in checksum_lines], expected_names)
            self.assertEqual(len(checksum_lines), len(set(expected_names)))
            for line in checksum_lines:
                digest_hex, name = line.split("  ", 1)
                self.assertEqual(
                    digest_hex, hashlib.sha256((evidence / name).read_bytes()).hexdigest()
                )
            for artifact in evidence.iterdir():
                self.assertEqual(stat.S_IMODE(artifact.stat().st_mode), 0o444)
                self.assertEqual(artifact.stat().st_uid, os.geteuid())
                self.assertEqual(artifact.stat().st_gid, os.getegid())
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)
            self.assertEqual(stat.S_IMODE(evidence.parent.stat().st_mode), 0o555)

    def test_short_os_writes_are_retried_without_truncating_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            real_write = os.write
            write_calls = 0

            def short_write(fd, data):
                nonlocal write_calls
                write_calls += 1
                return real_write(fd, data[: max(1, len(data) // 3)])

            with mock.patch.object(runner.os, "write", side_effect=short_write):
                evidence = runner.run_reviewed_verifier(
                    fixture.config, executor=fixture.executor
                )
            self.assertGreater(write_calls, 12)
            self.assertEqual((evidence / "runner.py").read_bytes(), fixture.runner_bytes)
            self.assertEqual(
                (evidence / "source-review.json").read_bytes(), fixture.source_review_bytes
            )

    def test_parent_digest_and_run_directories_are_each_fsynced(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            real_fsync = os.fsync
            synced_directories = set()

            def capture_fsync(fd):
                observed = os.fstat(fd)
                if stat.S_ISDIR(observed.st_mode):
                    synced_directories.add((observed.st_dev, observed.st_ino))
                return real_fsync(fd)

            with mock.patch.object(runner.os, "fsync", side_effect=capture_fsync):
                evidence = runner.run_reviewed_verifier(
                    fixture.config, executor=fixture.executor
                )
            expected = {
                (path.stat().st_dev, path.stat().st_ino)
                for path in (fixture.config.evidence_parent, evidence.parent, evidence)
            }
            self.assertTrue(expected.issubset(synced_directories))

    def test_nonzero_verifier_exit_is_preserved_without_runner_pass_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary), returncode=23)
            evidence = runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"23\n")
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["child_returncode"], 23)
            self.assertNotIn("status", execution)
            self.assertNotIn("verdict", execution)
            self.assertEqual(
                (evidence / "stderr.txt").read_bytes(),
                b'{"error":"verifier-rejected"}\n',
            )
            self.assertEqual(execution["verifier_transcript"]["envelope"], "failure")
            self.assertEqual(
                execution["verifier_transcript"]["verifier_error_code"],
                "verifier-rejected",
            )
            self.assertEqual(len(list(evidence.iterdir())), 12)
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)
            checksum_names = {
                line.split("  ", 1)[1]
                for line in (evidence / "SHA256SUMS").read_text(encoding="ascii").splitlines()
            }
            self.assertEqual(
                checksum_names,
                {path.name for path in evidence.iterdir() if path.name != "SHA256SUMS"},
            )

    def test_deadline_failure_freezes_partial_streams_with_real_killed_returncode(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            partial_stdout = b"partial verifier stdout before deadline\n"
            partial_stderr = b"partial verifier stderr before deadline\n"

            def deadline_executor(argv, **kwargs):
                kwargs["stdout"].write(partial_stdout)
                kwargs["stdout"].flush()
                kwargs["stderr"].write(partial_stderr)
                kwargs["stderr"].flush()
                return types.SimpleNamespace(
                    returncode=-signal.SIGKILL,
                    child_completion="deadline-exceeded",
                    child_process_group_termination="confirmed",
                    runner_error_code="child-deadline-exceeded",
                )

            with self.assertRaisesRegex(
                runner.RunnerError, "^child-deadline-exceeded$"
            ) as caught:
                runner.run_reviewed_verifier(
                    fixture.config, executor=deadline_executor
                )
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual((evidence / "stdout.json").read_bytes(), partial_stdout)
            self.assertEqual((evidence / "stderr.txt").read_bytes(), partial_stderr)
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"-9\n")
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["child_returncode"], -signal.SIGKILL)
            self.assertEqual(execution["executor_error_code"], "child-deadline-exceeded")
            self.assertEqual(execution["child_completion"], "deadline-exceeded")
            self.assertEqual(execution["child_deadline_seconds"], 120)
            self.assertEqual(
                execution["child_process_group_termination"], "confirmed"
            )
            self.assertEqual(
                execution["verifier_transcript"]["envelope"],
                "not-checked-executor-error",
            )
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)
            self.assertTrue((evidence / "SHA256SUMS").is_file())

    def test_deadline_transcript_is_never_relabelled_as_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def deadline_after_success_shape(argv, **kwargs):
                kwargs["stdout"].write(fixture.success_stdout)
                kwargs["stdout"].flush()
                return types.SimpleNamespace(
                    returncode=-signal.SIGKILL,
                    child_completion="deadline-exceeded",
                    child_process_group_termination="confirmed",
                    runner_error_code="child-deadline-exceeded",
                )

            with self.assertRaisesRegex(
                runner.RunnerError, "^child-deadline-exceeded$"
            ) as caught:
                runner.run_reviewed_verifier(
                    fixture.config, executor=deadline_after_success_shape
                )
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual(
                (evidence / "stdout.json").read_bytes(), fixture.success_stdout
            )
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["integrity_error_codes"], [])
            self.assertEqual(
                execution["verifier_transcript"],
                {
                    "envelope": "not-checked-executor-error",
                    "error_code": None,
                    "verifier_error_code": None,
                    "stdout_size": len(fixture.success_stdout),
                    "stdout_digest": verifier.sha256_digest(fixture.success_stdout),
                    "stderr_size": 0,
                    "stderr_digest": verifier.sha256_digest(b""),
                },
            )

    def test_default_executor_kills_entire_process_group_before_returning(self):
        supervisor = getattr(runner, "_execute_child_with_deadline", None)
        self.assertIsNotNone(supervisor, "bounded default executor is missing")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_path = root / "process-group.txt"
            stdout_path = root / "stdout.bin"
            stderr_path = root / "stderr.bin"
            program = (
                "import os, subprocess, sys, time\n"
                "from pathlib import Path\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(30)'])\n"
                f"Path({str(state_path)!r}).write_text("
                "f'{os.getpid()} {os.getsid(0)} {os.getpgrp()} {child.pid}', "
                "encoding='ascii')\n"
                "print('partial-parent-output', flush=True)\n"
                "time.sleep(30)\n"
            )
            real_popen = runner.subprocess.Popen
            process_cleanup = AnchoredProcessGroupCleanup()
            self.addCleanup(process_cleanup)

            def capture_popen(command, **kwargs):
                process = real_popen(command, **kwargs)
                process_cleanup.arm(process)
                return process

            with stdout_path.open("wb", buffering=0) as stdout_stream, stderr_path.open(
                "wb", buffering=0
            ) as stderr_stream, mock.patch.object(
                runner.subprocess, "Popen", side_effect=capture_popen
            ), mock.patch.object(
                runner, "_CHILD_TOTAL_DEADLINE_SECONDS", 0.5, create=True
            ), mock.patch.object(
                runner, "_CHILD_TERMINATION_CONFIRM_SECONDS", 2.0, create=True
            ):
                outcome = supervisor(
                    (sys.executable, "-c", program),
                    close_fds=True,
                    pass_fds=(),
                    stdin=subprocess.DEVNULL,
                    stdout=stdout_stream,
                    stderr=stderr_stream,
                    cwd=str(root),
                    env={"LC_ALL": "C"},
                    umask=0o077,
                    check=False,
                )

            parent_pid, session_id, process_group, _child_pid = (
                int(item) for item in state_path.read_text(encoding="ascii").split()
            )
            self.assertEqual((session_id, process_group), (parent_pid, parent_pid))
            self.assertEqual(outcome.returncode, -signal.SIGKILL)
            self.assertEqual(outcome.child_completion, "deadline-exceeded")
            self.assertEqual(outcome.child_process_group_termination, "confirmed")
            self.assertEqual(outcome.runner_error_code, "child-deadline-exceeded")
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)
            process_cleanup.disarm()
            self.assertIn(b"partial-parent-output", stdout_path.read_bytes())

    def test_supervisor_wait_error_terminates_group_before_freezing_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = self.make_fixture(root)
            state_path = root / "wait-error-process-group.txt"
            program = (
                "import os, time\n"
                "from pathlib import Path\n"
                f"Path({str(state_path)!r}).write_text("
                "f'{os.getpid()} {os.getpgrp()}', encoding='ascii')\n"
                "print('partial-before-wait-error', flush=True)\n"
                "time.sleep(30)\n"
            )
            real_popen = runner.subprocess.Popen
            process_cleanup = AnchoredProcessGroupCleanup()
            self.addCleanup(process_cleanup)

            class FirstWaitFails:
                def __init__(self, process):
                    self.process = process
                    self.wait_calls = 0

                def __getattr__(self, name):
                    return getattr(self.process, name)

                def wait(self, *args, **kwargs):
                    self.wait_calls += 1
                    if self.wait_calls == 1:
                        deadline = time.monotonic() + 2.0
                        while not state_path.exists():
                            if time.monotonic() >= deadline:
                                raise AssertionError("test child did not publish its PGID")
                            time.sleep(0.01)
                        raise OSError(errno.EIO, "synthetic wait failure")
                    return self.process.wait(*args, **kwargs)

            def fail_first_wait(command, **kwargs):
                process = real_popen(command, **kwargs)
                process_cleanup.arm(process)
                return FirstWaitFails(process)
            with mock.patch.object(
                runner,
                "build_child_argv",
                return_value=(sys.executable, "-c", program),
            ), mock.patch.object(
                runner.subprocess, "Popen", side_effect=fail_first_wait
            ), self.assertRaisesRegex(
                runner.RunnerError, "^child-supervision-failed$"
            ) as caught:
                runner.run_reviewed_verifier(fixture.config)

            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            _parent_pid, process_group = (
                int(item) for item in state_path.read_text(encoding="ascii").split()
            )
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)
            process_cleanup.disarm()
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["child_returncode"], -signal.SIGKILL)
            self.assertEqual(execution["child_completion"], "supervisor-error")
            self.assertEqual(
                execution["child_process_group_termination"], "confirmed"
            )
            self.assertEqual(
                execution["executor_error_code"], "child-supervision-failed"
            )
            checksum_lines = (evidence / "SHA256SUMS").read_text(
                encoding="ascii"
            ).splitlines()
            for line in checksum_lines:
                digest_hex, name = line.split("  ", 1)
                self.assertEqual(
                    digest_hex,
                    hashlib.sha256((evidence / name).read_bytes()).hexdigest(),
                )

    def test_cleanup_base_exceptions_rethrow_only_after_confirmed_termination(self):
        for error_type in (KeyboardInterrupt, SystemExit):
            with self.subTest(error_type=error_type.__name__, termination="confirmed"):
                process = mock.Mock(pid=424242)
                process.wait.side_effect = error_type("synthetic cleanup interruption")
                process.poll.return_value = -signal.SIGKILL
                with mock.patch.object(runner.os, "killpg"), mock.patch.object(
                    runner, "_wait_for_process_group_exit", return_value=True
                ), self.assertRaises(error_type):
                    runner._terminate_child_process_group(
                        process,
                        returncode=None,
                        child_completion="deadline-exceeded",
                        runner_error_code="child-deadline-exceeded",
                    )

            with self.subTest(error_type=error_type.__name__, termination="failed"):
                process = mock.Mock(pid=424242)
                process.wait.side_effect = error_type("synthetic cleanup interruption")
                process.poll.return_value = -signal.SIGKILL
                with mock.patch.object(runner.os, "killpg"), mock.patch.object(
                    runner, "_wait_for_process_group_exit", return_value=False
                ):
                    outcome = runner._terminate_child_process_group(
                        process,
                        returncode=None,
                        child_completion="deadline-exceeded",
                        runner_error_code="child-deadline-exceeded",
                    )
                self.assertEqual(
                    outcome.runner_error_code,
                    "child-process-group-termination-failed",
                )

    def test_process_group_termination_failure_never_emits_immutable_handoff(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def unconfirmed_termination(argv, **kwargs):
                kwargs["stdout"].write(b"partial output from a live descendant\n")
                kwargs["stdout"].flush()
                return types.SimpleNamespace(
                    returncode=-signal.SIGKILL,
                    child_completion="deadline-exceeded",
                    child_process_group_termination="failed",
                    runner_error_code="child-process-group-termination-failed",
                )

            with self.assertRaisesRegex(
                runner.RunnerError, "^child-process-group-termination-failed$"
            ) as caught:
                runner.run_reviewed_verifier(
                    fixture.config, executor=unconfirmed_termination
                )
            self.assertIsNone(caught.exception.outcome)
            unfinished = (
                fixture.config.evidence_parent
                / fixture.deployment_record_digest
                / fixture.config.run_id
            )
            self.assertTrue(unfinished.is_dir())
            self.assertFalse((unfinished / "SHA256SUMS").exists())
            self.assertNotEqual(stat.S_IMODE(unfinished.stat().st_mode), 0o555)

    def test_verifier_transcript_disagreements_fail_closed_with_raw_evidence(self):
        success = verifier.canonical_json_bytes(
            {
                "record_type": "stage-d-private-deployment-verification-v1",
                "status": "pass",
            }
        ) + b"\n"
        cases = (
            ("success-with-nonzero-exit", success, b"", 23),
            (
                "failure-with-zero-exit",
                b'{"error":"synthetic-verifier-rejection"}\n',
                b"",
                0,
            ),
            ("malformed-stdout", b"not-json\n", b"", 0),
            ("multiple-stdout-lines", success + success, b"", 0),
            (
                "success-with-stderr",
                success,
                b'{"error":"synthetic-stderr"}\n',
                0,
            ),
        )
        for label, stdout_bytes, stderr_bytes, returncode in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))

                def executor(argv, **kwargs):
                    kwargs["stdout"].write(stdout_bytes)
                    kwargs["stdout"].flush()
                    kwargs["stderr"].write(stderr_bytes)
                    kwargs["stderr"].flush()
                    return types.SimpleNamespace(returncode=returncode)

                with self.assertRaisesRegex(runner.RunnerError, "transcript") as caught:
                    runner.run_reviewed_verifier(fixture.config, executor=executor)
                evidence = caught.exception.evidence_path
                self.assertIsNotNone(evidence)
                self.assertEqual((evidence / "stdout.json").read_bytes(), stdout_bytes)
                self.assertEqual((evidence / "stderr.txt").read_bytes(), stderr_bytes)
                self.assertEqual(
                    (evidence / "exit-code.txt").read_bytes(),
                    f"{returncode}\n".encode("ascii"),
                )
                execution = json.loads(
                    (evidence / "execution-record.json").read_bytes()
                )
                self.assertIn(caught.exception.code, execution["integrity_error_codes"])
                self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_transcript_schema_is_closed_and_raw_credential_evidence_is_not_republished(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            valid_result = json.loads(fixture.success_stdout)
            authority_digest = valid_result["authority_probe_digest"]
            duplicate = fixture.success_stdout.replace(
                b'{"authority_probe_digest":',
                b'{"authority_probe_digest":'
                + json.dumps(authority_digest).encode("ascii")
                + b',"authority_probe_digest":',
                1,
            )
            noncanonical = json.dumps(valid_result, indent=2, sort_keys=True).encode("utf-8") + b"\n"
            extra_global = copy.deepcopy(valid_result)
            extra_global["provider_calls"] = 0
            forbidden_nested = copy.deepcopy(valid_result)
            forbidden_nested["checks"][0]["result"]["m0"] = False
            credential_extra = copy.deepcopy(valid_result)
            credential_extra["checks"][5]["result"]["credential_file"][
                "token"
            ] = "CREDENTIAL-SENTINEL"
            alternate_forbidden = []
            for forbidden_key in (
                "global_m0",
                "provider_reachable",
                "canary_passed",
                "instrument_attestation",
                "refresh_token",
                "client_secret",
                "credential_bytes",
                "Provider_Reachable",
                "REFRESH_TOKEN",
            ):
                mutated = copy.deepcopy(valid_result)
                mutated["checks"][0]["result"][forbidden_key] = False
                alternate_forbidden.append(
                    (
                        f"forbidden-{forbidden_key}",
                        verifier.canonical_json_bytes(mutated) + b"\n",
                        None,
                    )
                )
            cases = (
                ("duplicate-key", duplicate, None),
                ("noncanonical", noncanonical, None),
                (
                    "excessive-json-depth",
                    b'{"x":' + (b"[" * 2000) + (b"]" * 2000) + b"}\n",
                    None,
                ),
                ("extra-global-claim", verifier.canonical_json_bytes(extra_global) + b"\n", None),
                (
                    "forbidden-nested-claim",
                    verifier.canonical_json_bytes(forbidden_nested) + b"\n",
                    None,
                ),
                (
                    "credential-extra",
                    verifier.canonical_json_bytes(credential_extra) + b"\n",
                    b"CREDENTIAL-SENTINEL",
                ),
                *alternate_forbidden,
            )
            for index, (label, stdout_bytes, raw_sentinel) in enumerate(cases):
                with self.subTest(label=label), tempfile.TemporaryDirectory() as case_root:
                    case_fixture = self.make_fixture(Path(case_root))

                    def executor(argv, **kwargs):
                        kwargs["stdout"].write(stdout_bytes)
                        kwargs["stdout"].flush()
                        return types.SimpleNamespace(returncode=0)

                    with self.assertRaisesRegex(
                        runner.RunnerError, "verifier-transcript-invalid"
                    ) as caught:
                        runner.run_reviewed_verifier(case_fixture.config, executor=executor)
                    evidence = caught.exception.evidence_path
                    self.assertIsNotNone(evidence)
                    self.assertEqual((evidence / "stdout.json").read_bytes(), stdout_bytes)
                    execution_bytes = (evidence / "execution-record.json").read_bytes()
                    execution = json.loads(execution_bytes)
                    self.assertEqual(
                        execution["verifier_transcript"]["envelope"], "invalid"
                    )
                    self.assertEqual(
                        execution["verifier_transcript"]["error_code"],
                        "verifier-transcript-invalid",
                    )
                    if raw_sentinel is not None:
                        self.assertIn(raw_sentinel, (evidence / "stdout.json").read_bytes())
                        self.assertNotIn(raw_sentinel, execution_bytes)
                    self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_credential_bytes_in_either_child_stream_fail_closed_without_republication(self):
        sentinel = b"CREDENTIAL-BYTES-SENTINEL"
        for stream_name in ("stdout", "stderr"):
            with self.subTest(stream=stream_name), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))
                if stream_name == "stdout":
                    result = json.loads(fixture.success_stdout)
                    result["checks"][5]["result"]["credential_bytes"] = sentinel.decode("ascii")
                    stdout_bytes = verifier.canonical_json_bytes(result) + b"\n"
                    stderr_bytes = b""
                    returncode = 0
                else:
                    stdout_bytes = b""
                    stderr_bytes = verifier.canonical_json_bytes(
                        {
                            "credential_bytes": sentinel.decode("ascii"),
                            "error": "verifier-rejected",
                        }
                    ) + b"\n"
                    returncode = 23

                def executor(argv, **kwargs):
                    kwargs["stdout"].write(stdout_bytes)
                    kwargs["stdout"].flush()
                    kwargs["stderr"].write(stderr_bytes)
                    kwargs["stderr"].flush()
                    return types.SimpleNamespace(returncode=returncode)

                with self.assertRaisesRegex(
                    runner.RunnerError, "verifier-transcript-invalid"
                ) as caught:
                    runner.run_reviewed_verifier(fixture.config, executor=executor)
                evidence = caught.exception.evidence_path
                self.assertIsNotNone(evidence)
                raw_stream = evidence / ("stdout.json" if stream_name == "stdout" else "stderr.txt")
                self.assertIn(sentinel, raw_stream.read_bytes())
                execution_bytes = (evidence / "execution-record.json").read_bytes()
                self.assertNotIn(sentinel, execution_bytes)
                execution = json.loads(execution_bytes)
                self.assertEqual(
                    execution["verifier_transcript"]["error_code"],
                    "verifier-transcript-invalid",
                )
                self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_deep_success_result_fails_closed_without_unclosed_recursion_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            deep_success = fixture.success_stdout.replace(
                b'"result":{"binding_set_digest":',
                b'"result":{"a":'
                + (b"[" * 2000)
                + b"0"
                + (b"]" * 2000)
                + b',"binding_set_digest":',
                1,
            )

            def executor(argv, **kwargs):
                kwargs["stdout"].write(deep_success)
                kwargs["stdout"].flush()
                return types.SimpleNamespace(returncode=0)

            with self.assertRaisesRegex(
                runner.RunnerError, "verifier-transcript-invalid"
            ) as caught:
                runner.run_reviewed_verifier(fixture.config, executor=executor)
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual((evidence / "stdout.json").read_bytes(), deep_success)
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["verifier_transcript"]["envelope"], "invalid")
            self.assertEqual(
                execution["verifier_transcript"]["error_code"],
                "verifier-transcript-invalid",
            )
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_failure_transcript_requires_one_canonical_closed_error_envelope(self):
        invalid_failures = (
            b'{"error":"verifier-rejected","error":"verifier-rejected"}\n',
            b'{ "error": "verifier-rejected" }\n',
            b'{"error":"verifier-rejected","detail":"SECRET"}\n',
            b'{"error":"UPPER_CASE"}\n',
        )
        for index, stderr_bytes in enumerate(invalid_failures):
            with self.subTest(index=index), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))

                def executor(argv, **kwargs):
                    kwargs["stderr"].write(stderr_bytes)
                    kwargs["stderr"].flush()
                    return types.SimpleNamespace(returncode=23)

                with self.assertRaisesRegex(
                    runner.RunnerError, "verifier-transcript-invalid"
                ) as caught:
                    runner.run_reviewed_verifier(fixture.config, executor=executor)
                evidence = caught.exception.evidence_path
                self.assertIsNotNone(evidence)
                self.assertEqual((evidence / "stderr.txt").read_bytes(), stderr_bytes)

    def test_credential_flags_and_category_keys_are_value_and_path_closed(self):
        mutations = (
            ("root-hashed-false", lambda result: result.__setitem__("credential_file_hashed", False)),
            (
                "root-semantics-true",
                lambda result: result.__setitem__("credential_semantics_inspected", True),
            ),
            (
                "root-content-true",
                lambda result: result.__setitem__("credential_content_emitted", True),
            ),
            (
                "provider-hashed-false",
                lambda result: result["checks"][5]["result"].__setitem__(
                    "credential_file_hashed", False
                ),
            ),
            (
                "provider-semantics-true",
                lambda result: result["checks"][5]["result"].__setitem__(
                    "credential_semantics_inspected", True
                ),
            ),
            (
                "provider-content-true",
                lambda result: result["checks"][5]["result"].__setitem__(
                    "credential_content_emitted", True
                ),
            ),
            (
                "misplaced-provider-claim",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "provider_invocation_by_verifier", "invoked"
                ),
            ),
            (
                "misplaced-provider-claim-uppercase",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "PROVIDER_INVOCATION_BY_VERIFIER", "invoked"
                ),
            ),
            (
                "misplaced-canary-invocation-claim",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "canary_invocation_by_verifier", "invoked"
                ),
            ),
            (
                "misplaced-canary-claim",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "canary_target", "present"
                ),
            ),
            (
                "misplaced-replay-claim",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "replay_target", "present"
                ),
            ),
            (
                "misplaced-deployment-canary-status",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "deployment_record_canary_status", "pass"
                ),
            ),
            (
                "misplaced-credential-flag",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "credential_file_hashed", True
                ),
            ),
            (
                "misplaced-credential-file-uppercase",
                lambda result: result["checks"][0]["result"].__setitem__(
                    "CREDENTIAL_FILE", {"token": "CREDENTIAL-SENTINEL"}
                ),
            ),
            (
                "provider-credential-flag-uppercase",
                lambda result: result["checks"][5]["result"].__setitem__(
                    "CREDENTIAL_FILE_HASHED", True
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))
                result = json.loads(fixture.success_stdout)
                mutate(result)
                stdout_bytes = verifier.canonical_json_bytes(result) + b"\n"

                def executor(argv, **kwargs):
                    kwargs["stdout"].write(stdout_bytes)
                    kwargs["stdout"].flush()
                    return types.SimpleNamespace(returncode=0)

                with self.assertRaisesRegex(
                    runner.RunnerError, "verifier-transcript-invalid"
                ) as caught:
                    runner.run_reviewed_verifier(fixture.config, executor=executor)
                evidence = caught.exception.evidence_path
                self.assertIsNotNone(evidence)
                self.assertEqual((evidence / "stdout.json").read_bytes(), stdout_bytes)
                execution = json.loads((evidence / "execution-record.json").read_bytes())
                self.assertEqual(
                    execution["verifier_transcript"]["error_code"],
                    "verifier-transcript-invalid",
                )
                self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_forbidden_key_scan_rejects_excessive_width_before_bulk_stack_growth(self):
        tracemalloc = __import__("tracemalloc")
        wide_values = (
            ("list", {"safe": [0] * 100_001}),
            ("mapping", {"safe": {f"k{index}": 0 for index in range(100_001)}}),
        )
        for label, wide_value in wide_values:
            with self.subTest(label=label):
                tracemalloc.start()
                try:
                    self.assertTrue(runner._forbidden_transcript_key(wide_value))
                    _, peak_bytes = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                self.assertLess(peak_bytes, 1024 * 1024)

    def test_review_record_is_closed_and_must_bind_both_exact_sources(self):
        mutations = (
            ("verdict", lambda record: record.__setitem__("verdict", "INCONCLUSIVE"), "review-verdict-not-pass"),
            ("extra", lambda record: record.__setitem__("summary", "PASS"), "review-fields-invalid"),
            ("findings", lambda record: record["unresolved_findings"].append({"severity": "S2"}), "review-findings-unresolved"),
            ("runner digest", lambda record: record["reviewed_sources"]["runner"].__setitem__("digest", "sha256:" + "0" * 64), "runner-digest-mismatch"),
            ("verifier digest", lambda record: record["reviewed_sources"]["verifier"].__setitem__("digest", "sha256:" + "0" * 64), "verifier-digest-mismatch"),
            ("verifier path", lambda record: record["reviewed_sources"]["verifier"].__setitem__("tracked_path", "/tmp/verifier.py"), "review-source-path-invalid"),
            ("runtime diff", lambda record: record["frozen_boundary"].__setitem__("runtime_diff_status", "dirty"), "review-frozen-boundary-invalid"),
        )
        for label, mutate, error in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))
                record = json.loads(fixture.source_review_bytes)
                mutate(record)
                fixture.config.source_review_path.write_bytes(verifier.canonical_json_bytes(record))
                with self.assertRaisesRegex(runner.RunnerError, error):
                    runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
                self.assertEqual(fixture.calls, [])

    def test_schema_versions_reject_boolean_integer_confusion(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            review = json.loads(fixture.source_review_bytes)
            review["schema_version"] = True
            fixture.config.source_review_path.write_bytes(verifier.canonical_json_bytes(review))
            with self.assertRaisesRegex(runner.RunnerError, "review-record-type-invalid"):
                runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            deployment = json.loads(fixture.deployment_record_bytes)
            deployment["schema_version"] = True
            raw = verifier.canonical_json_bytes(deployment)
            fixture.config.deployment_record_path.write_bytes(raw)
            fixture.config = dataclasses.replace(
                fixture.config,
                expected_deployment_record_digest=verifier.sha256_digest(raw),
            )
            with self.assertRaisesRegex(runner.RunnerError, "deployment-record-contract-invalid"):
                runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])

    def test_record_digest_mismatch_and_existing_artifact_fail_before_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            fixture.config = dataclasses.replace(
                fixture.config,
                expected_deployment_record_digest="sha256:" + "0" * 64,
            )
            with self.assertRaisesRegex(runner.RunnerError, "deployment-record-digest-mismatch"):
                runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])

        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            existing = runner.create_run_directory(
                fixture.config.evidence_parent,
                deployment_record_digest=fixture.deployment_record_digest,
                run_id=fixture.config.run_id,
            )
            (existing / "runner.py").write_bytes(b"preexisting")
            parent_fd = os.open(fixture.config.evidence_parent, os.O_RDONLY | os.O_DIRECTORY)
            digest_fd = os.open(existing.parent.name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent_fd)
            run_fd = os.open(existing.name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=digest_fd)
            with mock.patch.object(
                runner,
                "_create_run_directory_held",
                return_value=(existing, parent_fd, digest_fd, run_fd),
            ):
                with self.assertRaisesRegex(runner.RunnerError, "artifact-exists"):
                    runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual((existing / "runner.py").read_bytes(), b"preexisting")
            self.assertEqual(fixture.calls, [])

    def test_reviewed_source_preflight_and_postflight_drift_fail_closed(self):
        mutations = (
            (
                "truncate",
                lambda fixture: (
                    fixture.config.verifier_path.chmod(0o644),
                    fixture.config.verifier_path.write_bytes(b"x"),
                ),
            ),
            ("chmod", lambda fixture: fixture.config.runner_path.chmod(0o600)),
            (
                "chown-metadata",
                lambda fixture: os.chown(
                    fixture.config.runner_path, os.geteuid(), os.getegid()
                ),
            ),
            (
                "link-count",
                lambda fixture: os.link(
                    fixture.config.verifier_path,
                    fixture.config.verifier_path.parent / "postflight-alias.py",
                ),
            ),
            (
                "ancestor-symlink",
                lambda fixture: (
                    fixture.config.runner_path.parent.rename(
                        fixture.config.runner_path.parent.with_name("reviewed-source-held")
                    ),
                    fixture.config.runner_path.parent.symlink_to(
                        fixture.config.runner_path.parent.with_name("reviewed-source-held"),
                        target_is_directory=True,
                    ),
                ),
            ),
            ("mtime", lambda fixture: os.utime(fixture.config.verifier_path, ns=(1, 1))),
            (
                "replacement",
                lambda fixture: (
                    (fixture.config.runner_path.parent / "replacement.py").write_bytes(fixture.runner_bytes),
                    os.replace(fixture.config.runner_path.parent / "replacement.py", fixture.config.runner_path),
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))

                def mutating_executor(argv, **kwargs):
                    mutate(fixture)
                    kwargs["stdout"].write(fixture.success_stdout)
                    kwargs["stdout"].flush()
                    return types.SimpleNamespace(returncode=0)

                with self.assertRaisesRegex(
                    runner.RunnerError, "reviewed-source-drift"
                ) as caught:
                    runner.run_reviewed_verifier(fixture.config, executor=mutating_executor)
                evidence = caught.exception.evidence_path
                self.assertIsNotNone(evidence)
                self.assertEqual(len(list(evidence.iterdir())), 12)
                self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_reviewed_runner_and_verifier_must_be_nonwritable_nonexecutable(self):
        for label, mode in (("owner-write", 0o644), ("execute", 0o555)):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary))
                fixture.config.runner_path.chmod(mode)
                with self.assertRaisesRegex(runner.RunnerError, "reviewed-source-mode"):
                    runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
                self.assertEqual(fixture.calls, [])

    def test_run_directory_is_not_reopened_through_an_absolute_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            observed_absolute_opens = []
            real_open = runner.os.open

            def capture_open(path, *args, **kwargs):
                if Path(path).is_absolute():
                    observed_absolute_opens.append(Path(path))
                return real_open(path, *args, **kwargs)

            with mock.patch.object(runner.os, "open", side_effect=capture_open):
                evidence = runner.run_reviewed_verifier(
                    fixture.config, executor=fixture.executor
                )
            self.assertNotIn(evidence.parent, observed_absolute_opens)
            self.assertNotIn(evidence, observed_absolute_opens)

    def test_executor_exception_still_freezes_a_complete_truthful_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def failing_executor(argv, **kwargs):
                kwargs["stdout"].write(b"partial raw stdout\n")
                kwargs["stdout"].flush()
                raise OSError("SECRET executable path detail")

            with self.assertRaisesRegex(
                runner.RunnerError, "executor-invocation-failed"
            ) as caught:
                runner.run_reviewed_verifier(fixture.config, executor=failing_executor)
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual(
                set(path.name for path in evidence.iterdir()),
                {
                    "runner.py", "runner.sha256", "verifier.py", "verifier.sha256",
                    "source-review.json", "input-binding.json", "execution-record.json",
                    "stdout.json", "stderr.txt", "exit-code.txt",
                    "deployment-record.json", "SHA256SUMS",
                },
            )
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertIsNone(execution["child_returncode"])
            self.assertEqual(execution["executor_error_code"], "executor-invocation-failed")
            self.assertEqual(
                execution["verifier_transcript"]["envelope"],
                "not-checked-executor-error",
            )
            self.assertIsNone(execution["verifier_transcript"]["error_code"])
            self.assertNotIn("SECRET", json.dumps(execution))
            self.assertEqual((evidence / "stdout.json").read_bytes(), b"partial raw stdout\n")
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"not-started\n")
            for artifact in evidence.iterdir():
                self.assertEqual(stat.S_IMODE(artifact.stat().st_mode), 0o444)
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

            stdout = __import__("io").StringIO()
            stderr = __import__("io").StringIO()
            failure_outcome = runner.RunnerOutcome(
                evidence_path=evidence,
                sha256sums_digest=verifier.sha256_digest(
                    (evidence / "SHA256SUMS").read_bytes()
                ),
                child_returncode=None,
                runner_error_code="executor-invocation-failed",
            )
            with mock.patch.object(
                runner,
                "_run_reviewed_verifier_outcome",
                return_value=failure_outcome,
            ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = runner.main([
                    "--source-review", str(fixture.config.source_review_path),
                    "--deployment-record", str(fixture.config.deployment_record_path),
                    "--expected-implementation-commit",
                    fixture.config.expected_implementation_commit,
                ])
            self.assertNotEqual(exit_code, 0)
            handoff = json.loads(stdout.getvalue())
            self.assertEqual(handoff["evidence_directory"], str(evidence))
            self.assertEqual(
                handoff["sha256sums_digest"],
                verifier.sha256_digest((evidence / "SHA256SUMS").read_bytes()),
            )
            self.assertEqual(json.loads(stderr.getvalue())["error_code"], "executor-invocation-failed")

    def test_oversized_child_stream_fails_closed_and_bundle_is_frozen(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def oversized_executor(argv, **kwargs):
                kwargs["stdout"].write(b"x" * 65)
                kwargs["stdout"].flush()
                return types.SimpleNamespace(returncode=0)

            with mock.patch.object(runner, "_MAX_CHILD_STREAM_BYTES", 64, create=True):
                with self.assertRaisesRegex(
                    runner.RunnerError, "child-output-too-large"
                ) as caught:
                    runner.run_reviewed_verifier(
                        fixture.config, executor=oversized_executor
                    )
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"0\n")
            stdout_size = (evidence / "stdout.json").stat().st_size
            stderr_size = (evidence / "stderr.txt").stat().st_size
            self.assertLessEqual(stdout_size, 64)
            self.assertLessEqual(stderr_size, 64)
            self.assertLessEqual(stdout_size + stderr_size, 64)
            execution = json.loads((evidence / "execution-record.json").read_bytes())
            self.assertEqual(execution["child_completion"], "output-limit-exceeded")
            self.assertEqual(
                execution["executor_error_code"], "child-output-too-large"
            )
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_default_executor_caps_output_during_execution_and_reaps_process_group(self):
        supervisor = getattr(runner, "_execute_child_with_deadline", None)
        self.assertIsNotNone(supervisor, "bounded default executor is missing")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_path = root / "output-limit-process-group.txt"
            stdout_path = root / "stdout.bin"
            stderr_path = root / "stderr.bin"
            program = (
                "import os, subprocess, sys, time\n"
                "from pathlib import Path\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(30)'])\n"
                f"Path({str(state_path)!r}).write_text("
                "f'{os.getpid()} {os.getpgrp()} {child.pid}', encoding='ascii')\n"
                "os.write(1, b'x' * (1024 * 1024))\n"
                "time.sleep(30)\n"
            )
            real_popen = runner.subprocess.Popen
            process_cleanup = AnchoredProcessGroupCleanup()
            self.addCleanup(process_cleanup)

            def capture_popen(command, **kwargs):
                process = real_popen(command, **kwargs)
                process_cleanup.arm(process)
                return process

            started = time.monotonic()
            with stdout_path.open("wb", buffering=0) as stdout_stream, stderr_path.open(
                "wb", buffering=0
            ) as stderr_stream, mock.patch.object(
                runner.subprocess, "Popen", side_effect=capture_popen
            ), mock.patch.object(
                runner, "_MAX_CHILD_STREAM_BYTES", 64, create=True
            ), mock.patch.object(
                runner, "_CHILD_TOTAL_DEADLINE_SECONDS", 0.5, create=True
            ), mock.patch.object(
                runner, "_CHILD_TERMINATION_CONFIRM_SECONDS", 2.0, create=True
            ):
                outcome = supervisor(
                    (sys.executable, "-c", program),
                    close_fds=True,
                    pass_fds=(),
                    stdin=subprocess.DEVNULL,
                    stdout=stdout_stream,
                    stderr=stderr_stream,
                    cwd=str(root),
                    env={"LC_ALL": "C"},
                    umask=0o077,
                    check=False,
                )
            elapsed = time.monotonic() - started

            parent_pid, process_group, _child_pid = (
                int(item) for item in state_path.read_text(encoding="ascii").split()
            )
            self.assertEqual((parent_pid, process_group), (parent_pid, parent_pid))
            self.assertEqual(outcome.returncode, -signal.SIGKILL)
            self.assertEqual(outcome.child_completion, "output-limit-exceeded")
            self.assertEqual(outcome.child_process_group_termination, "confirmed")
            self.assertEqual(outcome.runner_error_code, "child-output-too-large")
            self.assertLess(elapsed, 0.5)
            self.assertLessEqual(stdout_path.stat().st_size, 64)
            self.assertLessEqual(stderr_path.stat().st_size, 64)
            self.assertLessEqual(
                stdout_path.stat().st_size + stderr_path.stat().st_size, 64
            )
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)
            process_cleanup.disarm()

    def test_signal_exit_is_preserved_in_a_complete_frozen_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def signaled_executor(argv, **kwargs):
                return types.SimpleNamespace(returncode=-9)

            with self.assertRaisesRegex(
                runner.RunnerError, "verifier-transcript-invalid"
            ) as caught:
                runner.run_reviewed_verifier(
                    fixture.config, executor=signaled_executor
                )
            evidence = caught.exception.evidence_path
            self.assertIsNotNone(evidence)
            self.assertEqual((evidence / "exit-code.txt").read_bytes(), b"-9\n")
            self.assertEqual(
                json.loads((evidence / "execution-record.json").read_bytes())[
                    "child_returncode"
                ],
                -9,
            )
            self.assertEqual(len(list(evidence.iterdir())), 12)
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode), 0o555)

    def test_review_record_requires_exact_canonical_raw_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            fixture.config.source_review_path.write_bytes(fixture.source_review_bytes + b"\n")
            with self.assertRaisesRegex(runner.RunnerError, "review-record-not-canonical"):
                runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])

    def test_source_hardlink_and_wrong_owner_contract_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            os.link(fixture.config.verifier_path, fixture.config.verifier_path.parent / "alias.py")
            with self.assertRaisesRegex(runner.RunnerError, "reviewed-source-link-count"):
                runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])

    def test_production_root_identity_is_not_configurable_and_source_owner_is_checked(self):
        self.assertNotIn("expected_effective_uid", runner.RunnerConfig.__dataclass_fields__)
        self.assertNotIn("expected_effective_gid", runner.RunnerConfig.__dataclass_fields__)
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            wrong_uid = os.geteuid() + 1
            with mock.patch.object(runner, "_root_uid", return_value=wrong_uid), \
                mock.patch.object(runner.os, "geteuid", return_value=wrong_uid):
                with self.assertRaisesRegex(runner.RunnerError, "reviewed-source-owner"):
                    runner.run_reviewed_verifier(
                        fixture.config, executor=fixture.executor
                    )
            self.assertEqual(fixture.calls, [])

    def test_read_only_binding_descriptor_rejects_child_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            observed_errno = None

            def write_attempt_executor(argv, **kwargs):
                nonlocal observed_errno
                binding_fd = kwargs["pass_fds"][1]
                try:
                    os.write(binding_fd, b"tamper")
                except OSError as error:
                    observed_errno = error.errno
                kwargs["stdout"].write(fixture.success_stdout)
                kwargs["stdout"].flush()
                return types.SimpleNamespace(returncode=0)

            evidence = runner.run_reviewed_verifier(
                fixture.config, executor=write_attempt_executor
            )
            self.assertEqual(observed_errno, errno.EBADF)
            binding = (evidence / "input-binding.json").read_bytes()
            self.assertEqual(binding, verifier.canonical_json_bytes(json.loads(binding)))
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            with mock.patch.object(runner, "_root_uid", return_value=os.geteuid() + 1):
                with self.assertRaisesRegex(runner.RunnerError, "runner-identity-invalid"):
                    runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
            self.assertEqual(fixture.calls, [])

    def test_cli_unknown_flag_is_one_bounded_json_error_without_traceback_or_path(self):
        stdout = __import__("io").StringIO()
        stderr = __import__("io").StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = runner.main([
                "--source-review", "/SECRET/source-review.json",
                "--deployment-record", "/SECRET/deployment-record.json",
                "--unknown", "CREDENTIAL-SENTINEL",
            ])
        self.assertNotEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(len(stderr.getvalue().splitlines()), 1)
        error = json.loads(stderr.getvalue())
        self.assertEqual(error["record_type"], "stage-d-private-deployment-runner-error-v1")
        self.assertNotIn("traceback", stderr.getvalue().lower())
        self.assertNotIn("SECRET", stderr.getvalue())
        self.assertNotIn("CREDENTIAL-SENTINEL", stderr.getvalue())

    def test_cli_rejects_missing_duplicate_relative_and_path_alternative_inputs(self):
        cases = (
            (),
            ("--source-review", "/review.json"),
            ("--source-review", "/a", "--source-review", "/b"),
            (
                "--source-review", "relative.json",
                "--deployment-record", "/record.json",
                "--expected-implementation-commit", "a" * 40,
            ),
            ("--source-review", "/review.json", "--verifier-path", "/tmp/verifier.py"),
            (
                "--source-review", "/review.json",
                "--deployment-record", "/record.json",
                "--expected-implementation-commit", "not-a-commit",
            ),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                stdout = __import__("io").StringIO()
                stderr = __import__("io").StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    exit_code = runner.main(arguments)
                self.assertNotEqual(exit_code, 0)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(len(stderr.getvalue().splitlines()), 1)
                self.assertIn(
                    json.loads(stderr.getvalue())["error_code"],
                    {
                        "cli-arguments-invalid",
                        "cli-path-invalid",
                        "expected-implementation-commit-invalid",
                    },
                )

    def test_cli_returns_the_external_frozen_implementation_commit(self):
        self.assertEqual(
            runner._parse_cli(
                (
                    "--source-review", "/review.json",
                    "--deployment-record", "/deployment.json",
                    "--expected-implementation-commit", "a" * 40,
                )
            ),
            (Path("/review.json"), Path("/deployment.json"), "a" * 40),
        )

    def test_fake_runner_never_opens_private_runtime_paths_or_imports_runtime_modules(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            opened_paths = []
            real_open_source = runner._open_absolute_nofollow

            def capture_source_open(path, **kwargs):
                opened_paths.append(Path(path))
                return real_open_source(path, **kwargs)

            runtime_modules_before = {
                name for name in sys.modules if name.startswith("tools.ghb_phase1b")
            }
            with mock.patch.object(
                runner, "_open_absolute_nofollow", side_effect=capture_source_open
            ), mock.patch.object(
                runner.subprocess,
                "run",
                side_effect=AssertionError("real executor called"),
            ):
                runner.run_reviewed_verifier(
                    fixture.config, executor=fixture.executor
                )
            self.assertTrue(opened_paths)
            self.assertTrue(
                all(
                    not str(path).startswith(("/opt/", "/var/lib/"))
                    for path in opened_paths
                )
            )
            self.assertEqual(
                {name for name in sys.modules if name.startswith("tools.ghb_phase1b")},
                runtime_modules_before,
            )

    def test_main_prints_separate_sha256sums_digest_and_preserves_child_exit(self):
        for child_returncode in (0, 23):
            with self.subTest(child_returncode=child_returncode), tempfile.TemporaryDirectory() as temporary:
                fixture = self.make_fixture(Path(temporary), returncode=child_returncode)
                evidence = runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)
                outcome = runner.RunnerOutcome(
                    evidence_path=evidence,
                    sha256sums_digest=verifier.sha256_digest(
                        (evidence / "SHA256SUMS").read_bytes()
                    ),
                    child_returncode=child_returncode,
                    runner_error_code=None,
                )
                stdout = __import__("io").StringIO()
                stderr = __import__("io").StringIO()
                with mock.patch.object(
                    runner, "_run_reviewed_verifier_outcome", return_value=outcome
                ), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    observed_exit = runner.main([
                        "--source-review", str(fixture.config.source_review_path),
                        "--deployment-record", str(fixture.config.deployment_record_path),
                        "--expected-implementation-commit",
                        fixture.config.expected_implementation_commit,
                    ])
                self.assertEqual(observed_exit, child_returncode)
                self.assertEqual(stderr.getvalue(), "")
                self.assertEqual(len(stdout.getvalue().splitlines()), 1)
                handoff = json.loads(stdout.getvalue())
                self.assertEqual(handoff["evidence_directory"], str(evidence))
                self.assertEqual(
                    handoff["sha256sums_digest"],
                    verifier.sha256_digest((evidence / "SHA256SUMS").read_bytes()),
                )

    def test_main_success_handoff_and_exit_never_reopen_evidence_path(self):
        outcome = runner.RunnerOutcome(
            evidence_path=Path("/frozen/evidence/success"),
            sha256sums_digest="sha256:" + "a" * 64,
            child_returncode=0,
            runner_error_code=None,
        )
        stdout = __import__("io").StringIO()
        stderr = __import__("io").StringIO()
        with mock.patch.object(
            runner, "_run_reviewed_verifier_outcome", return_value=outcome
        ), mock.patch.object(
            Path, "read_bytes", side_effect=AssertionError("pathname reopened")
        ), mock.patch.object(
            Path, "read_text", side_effect=AssertionError("pathname reopened")
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = runner.main([
                "--source-review", "/review.json",
                "--deployment-record", "/deployment.json",
                "--expected-implementation-commit", "a" * 40,
            ])
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(
            json.loads(stdout.getvalue()),
            {
                "record_type": "stage-d-private-deployment-evidence-handoff-v1",
                "evidence_directory": "/frozen/evidence/success",
                "sha256sums_digest": "sha256:" + "a" * 64,
            },
        )

    def test_private_outcome_captures_checksum_and_exit_before_fds_close(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            outcome = runner._run_reviewed_verifier_outcome(
                fixture.config, executor=fixture.executor
            )
            self.assertEqual(outcome.child_returncode, 0)
            self.assertIsNone(outcome.runner_error_code)
            self.assertEqual(
                outcome.sha256sums_digest,
                verifier.sha256_digest(
                    (outcome.evidence_path / "SHA256SUMS").read_bytes()
                ),
            )

    def replace_frozen_bundle_with_forged_path(self, outcome):
        original = outcome.evidence_path
        held = original.with_name(original.name + "-held-real-bundle")
        original.parent.chmod(0o755)
        original.rename(held)
        original.mkdir(mode=0o700)
        forged_checksums = b"SECRET-FORGED-SHA256SUMS\n"
        (original / "SHA256SUMS").write_bytes(forged_checksums)
        (original / "exit-code.txt").write_text("99\n", encoding="ascii")
        return held, verifier.sha256_digest(forged_checksums)

    def test_main_success_uses_real_frozen_outcome_after_bundle_path_replacement(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))
            real_outcome = runner._run_reviewed_verifier_outcome(
                fixture.config, executor=fixture.executor
            )
            held, forged_digest = self.replace_frozen_bundle_with_forged_path(
                real_outcome
            )
            self.assertTrue((held / "SHA256SUMS").is_file())
            self.assertNotEqual(real_outcome.sha256sums_digest, forged_digest)
            calls = 0

            def return_real_outcome(config):
                nonlocal calls
                calls += 1
                return real_outcome

            stdout = __import__("io").StringIO()
            stderr = __import__("io").StringIO()
            with mock.patch.object(
                runner,
                "_run_reviewed_verifier_outcome",
                side_effect=return_real_outcome,
            ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = runner.main([
                    "--source-review", str(fixture.config.source_review_path),
                    "--deployment-record", str(fixture.config.deployment_record_path),
                    "--expected-implementation-commit",
                    fixture.config.expected_implementation_commit,
                ])
            self.assertEqual(calls, 1)
            self.assertEqual(exit_code, 0)
            self.assertEqual(stderr.getvalue(), "")
            handoff = json.loads(stdout.getvalue())
            self.assertEqual(
                handoff["sha256sums_digest"], real_outcome.sha256sums_digest
            )
            self.assertNotEqual(handoff["sha256sums_digest"], forged_digest)
            self.assertNotIn("SECRET", stdout.getvalue())

    def test_main_frozen_failure_uses_real_outcome_after_bundle_path_replacement(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = self.make_fixture(Path(temporary))

            def failing_executor(argv, **kwargs):
                kwargs["stderr"].write(b'{"error":"verifier-launch-failed"}\n')
                kwargs["stderr"].flush()
                raise OSError("SECRET real executor detail")

            real_outcome = runner._run_reviewed_verifier_outcome(
                fixture.config, executor=failing_executor
            )
            self.assertEqual(
                real_outcome.runner_error_code, "executor-invocation-failed"
            )
            self.assertIsNone(real_outcome.child_returncode)
            held, forged_digest = self.replace_frozen_bundle_with_forged_path(
                real_outcome
            )
            self.assertTrue((held / "execution-record.json").is_file())
            self.assertNotEqual(real_outcome.sha256sums_digest, forged_digest)
            calls = 0

            def return_real_outcome(config):
                nonlocal calls
                calls += 1
                return real_outcome

            stdout = __import__("io").StringIO()
            stderr = __import__("io").StringIO()
            with mock.patch.object(
                runner,
                "_run_reviewed_verifier_outcome",
                side_effect=return_real_outcome,
            ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = runner.main([
                    "--source-review", str(fixture.config.source_review_path),
                    "--deployment-record", str(fixture.config.deployment_record_path),
                    "--expected-implementation-commit",
                    fixture.config.expected_implementation_commit,
                ])
            self.assertEqual(calls, 1)
            self.assertNotEqual(exit_code, 0)
            self.assertEqual(
                json.loads(stdout.getvalue())["sha256sums_digest"],
                real_outcome.sha256sums_digest,
            )
            self.assertEqual(
                json.loads(stderr.getvalue())["error_code"],
                "executor-invocation-failed",
            )
            self.assertNotIn("SECRET", stdout.getvalue())
            self.assertNotIn("SECRET", stderr.getvalue())
            self.assertNotIn("traceback", stderr.getvalue().lower())

    def test_main_frozen_failure_handoff_never_reopens_or_leaks_traceback(self):
        outcome = runner.RunnerOutcome(
            evidence_path=Path("/frozen/evidence/failure"),
            sha256sums_digest="sha256:" + "b" * 64,
            child_returncode=None,
            runner_error_code="executor-invocation-failed",
        )
        stdout = __import__("io").StringIO()
        stderr = __import__("io").StringIO()
        with mock.patch.object(
            runner, "_run_reviewed_verifier_outcome", return_value=outcome
        ), mock.patch.object(
            Path, "read_bytes", side_effect=AssertionError("SECRET pathname reopened")
        ), mock.patch.object(
            Path, "read_text", side_effect=AssertionError("SECRET pathname reopened")
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = runner.main([
                "--source-review", "/review.json",
                "--deployment-record", "/deployment.json",
                "--expected-implementation-commit", "a" * 40,
            ])
        self.assertNotEqual(exit_code, 0)
        self.assertEqual(
            json.loads(stdout.getvalue())["sha256sums_digest"],
            "sha256:" + "b" * 64,
        )
        self.assertEqual(
            json.loads(stderr.getvalue())["error_code"],
            "executor-invocation-failed",
        )

    def test_main_closes_handoff_emission_errors_without_original_text(self):
        outcome = runner.RunnerOutcome(
            evidence_path=Path("/frozen/evidence/output-error"),
            sha256sums_digest="sha256:" + "c" * 64,
            child_returncode=None,
            runner_error_code="executor-invocation-failed",
        )
        cases = (
            (
                "frozen RunnerError branch",
                runner.RunnerError("executor-invocation-failed", outcome=outcome),
                "handoff-output-error",
            ),
            ("success branch", outcome, "runner-internal-error"),
        )
        for label, result, expected_error in cases:
            with self.subTest(label=label):
                stdout = __import__("io").StringIO()
                stderr = __import__("io").StringIO()
                patch_kwargs = (
                    {"side_effect": result}
                    if isinstance(result, BaseException)
                    else {"return_value": result}
                )
                with mock.patch.object(
                    runner, "_run_reviewed_verifier_outcome", **patch_kwargs
                ), mock.patch.object(
                    runner,
                    "_emit_handoff",
                    side_effect=OSError("SECRET output failure"),
                ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    exit_code = runner.main([
                        "--source-review", "/review.json",
                        "--deployment-record", "/deployment.json",
                        "--expected-implementation-commit", "a" * 40,
                    ])
                self.assertNotEqual(exit_code, 0)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(json.loads(stderr.getvalue())["error_code"], expected_error)
                self.assertNotIn("SECRET", stderr.getvalue())
                self.assertNotIn("traceback", stderr.getvalue().lower())
        self.assertNotIn("traceback", stderr.getvalue().lower())
        self.assertNotIn("SECRET", stderr.getvalue())

        stdout = __import__("io").StringIO()
        stderr = __import__("io").StringIO()
        with mock.patch.object(
            runner,
            "_run_reviewed_verifier_outcome",
            side_effect=runner.RunnerError(
                "executor-invocation-failed", outcome=outcome
            ),
        ), mock.patch.object(
            Path, "read_bytes", side_effect=AssertionError("SECRET pathname reopened")
        ), mock.patch.object(
            Path, "read_text", side_effect=AssertionError("SECRET pathname reopened")
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = runner.main([
                "--source-review", "/review.json",
                "--deployment-record", "/deployment.json",
                "--expected-implementation-commit", "a" * 40,
            ])
        self.assertNotEqual(exit_code, 0)
        self.assertEqual(
            json.loads(stdout.getvalue())["sha256sums_digest"],
            "sha256:" + "c" * 64,
        )
        self.assertEqual(
            json.loads(stderr.getvalue())["error_code"],
            "executor-invocation-failed",
        )


@dataclasses.dataclass(frozen=True)
class RowWitness:
    row_id: str
    probe_id: str
    expected_code: str
    exact_origin: str
    regression_test_ids: tuple[str, ...]
    verifier_or_runner: str


@contextlib.contextmanager
def root_runner_fixture():
    case = RootRunnerTests(methodName="runTest")
    case.setUp()
    try:
        with tempfile.TemporaryDirectory() as temporary:
            yield case, case.make_fixture(Path(temporary))
    finally:
        case.doCleanups()


def witness_process_identity_drift() -> None:
    status = valid_proc_status().replace(
        "Uid:\t997\t997\t997\t997", "Uid:\t998\t997\t997\t997"
    )
    verifier.verify_process_contract(status_text=status, **valid_process_kwargs())


def witness_supplementary_groups() -> None:
    verifier.verify_process_contract(
        status_text=valid_proc_status().replace("Groups:\t\n", "Groups:\t44\n"),
        **valid_process_kwargs(),
    )


def witness_capability_drift() -> None:
    status = valid_proc_status().replace(
        "CapEff:\t0000000000000000", "CapEff:\t0000000000000001"
    )
    verifier.verify_process_contract(status_text=status, **valid_process_kwargs())


def witness_process_environment_drift() -> None:
    arguments = valid_process_kwargs()
    arguments["cwd"] = Path("/tmp")
    verifier.verify_process_contract(status_text=valid_proc_status(), **arguments)


def witness_network_namespace_reuse() -> None:
    binding = valid_input_binding()
    binding["parent_netns_inode"] = 4026533001
    verifier.verify_network_namespace_contract(
        facts={
            "netns_inode": 4026533001,
            "interfaces": ["lo"],
            "ipv4_external_routes": [],
            "ipv6_external_routes": [],
        },
        expected=verifier.parse_input_binding(binding),
    )


def witness_forbidden_socket_family() -> None:
    verifier.install_socket_audit_hook()
    socket.socket(socket.AF_INET, socket.SOCK_STREAM)


def witness_reviewed_source_digest_drift() -> None:
    with root_runner_fixture() as (_case, fixture):
        review = json.loads(fixture.source_review_bytes)
        review["reviewed_sources"]["runner"]["digest"] = "sha256:" + "0" * 64
        fixture.config.source_review_path.write_bytes(
            verifier.canonical_json_bytes(review)
        )
        runner.run_reviewed_verifier(fixture.config, executor=fixture.executor)


def witness_existing_run_directory() -> None:
    with root_runner_fixture() as (_case, fixture):
        parent = fixture.config.evidence_parent
        digest = "sha256:" + "d" * 64
        runner.create_run_directory(
            parent, deployment_record_digest=digest, run_id="witness-run"
        )
        runner.create_run_directory(
            parent, deployment_record_digest=digest, run_id="witness-run"
        )


def witness_deployment_record_fields() -> None:
    record = valid_deployment_record()
    record.pop("record_type")
    verifier.parse_deployment_record(record)


def witness_source_head_drift() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        source_case = DeployedSourceVerificationTests(methodName="runTest")
        repository, observed_head = source_case.make_repository(Path(temporary))
        record = temp_deployment_record(
            source_root=repository,
            runtime_commit="0" * 40,
            source_digest=SOURCE_DIGEST,
        )
        if observed_head == record.runtime_commit:
            raise AssertionError("witness fixture did not drift source HEAD")
        verifier.verify_deployed_source(record)


def witness_provider_home_symlink() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        real = root / "real-home"
        real.mkdir(mode=0o700)
        link = root / "linked-home"
        link.symlink_to(real, target_is_directory=True)
        verifier.scan_directory_twice(
            link,
            expected_uid=os.getuid(),
            expected_gid=os.getgid(),
            expected_mode=0o700,
        )


def witness_state_root_owner_drift() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary) / "termination"
        root.mkdir(mode=0o700)
        verifier.scan_directory_twice(
            root,
            expected_uid=os.getuid() + 1,
            expected_gid=os.getgid(),
            expected_mode=0o700,
        )


def witness_authority_projection_fields() -> None:
    verifier.closed_authority_projection({})


def witness_existing_exact_target() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        parent = Path(temporary) / "replay"
        parent.mkdir(mode=0o700)
        (parent / "future.used").write_bytes(b"present")
        verifier.verify_absent_target(
            parent,
            "future.used",
            expected_uid=os.getuid(),
            expected_gid=os.getgid(),
            expected_mode=0o700,
        )


def witness_credential_transcript() -> None:
    with root_runner_fixture() as (_case, fixture):
        result = json.loads(fixture.success_stdout)
        result["checks"][5]["result"]["credential_bytes"] = "forbidden"
        stdout_bytes = verifier.canonical_json_bytes(result) + b"\n"

        def executor(argv, **kwargs):
            kwargs["stdout"].write(stdout_bytes)
            kwargs["stdout"].flush()
            return types.SimpleNamespace(returncode=0)

        runner.run_reviewed_verifier(fixture.config, executor=executor)


def witness_global_claim_boundary() -> None:
    binding, record = task5_binding_and_record()
    real_check_result = verifier._check_result

    def inject_forbidden_claim(check_id, source_kind, source_digest, result):
        check = real_check_result(check_id, source_kind, source_digest, result)
        if check_id == "claim-boundary":
            check["result"]["m0"] = False
        return check

    with mock.patch.object(
        verifier, "_check_result", side_effect=inject_forbidden_claim
    ), mock.patch.object(verifier, "_socket_audit_hook_installed", True):
        verifier.verify_private_deployment(
            binding, record, dependencies=task5_dependencies()
        )


ROW_WITNESSES = (
    RowWitness("process-identity-drift", "process-identity-drift", "uid-real-mismatch", "verifier.verify_process_contract", ADVERSARIAL_MATRIX_COVERAGE[0][1], "verifier"),
    RowWitness("supplementary-groups", "supplementary-groups", "groups-not-empty", "verifier.verify_process_contract", ADVERSARIAL_MATRIX_COVERAGE[1][1], "verifier"),
    RowWitness("capability-or-nnp-drift", "capability-or-nnp-drift", "capeff-not-zero", "verifier.verify_process_contract", ADVERSARIAL_MATRIX_COVERAGE[2][1], "verifier"),
    RowWitness("cwd-umask-environment-drift", "cwd-umask-environment-drift", "cwd-mismatch", "verifier.verify_process_contract", ADVERSARIAL_MATRIX_COVERAGE[3][1], "verifier"),
    RowWitness("network-namespace-or-route", "network-namespace-or-route", "network-namespace-not-isolated", "verifier.verify_network_namespace_contract", ADVERSARIAL_MATRIX_COVERAGE[4][1], "verifier"),
    RowWitness("forbidden-socket-family", "forbidden-socket-family", "network-family-forbidden", "verifier._socket_audit_hook", ADVERSARIAL_MATRIX_COVERAGE[5][1], "verifier"),
    RowWitness("reviewed-source-digest-drift", "reviewed-source-digest-drift", "runner-digest-mismatch", "runner._run_reviewed_verifier_outcome", ADVERSARIAL_MATRIX_COVERAGE[6][1], "runner"),
    RowWitness("existing-run-directory", "existing-run-directory", "run-directory-exists", "runner._create_run_directory_held", ADVERSARIAL_MATRIX_COVERAGE[7][1], "runner"),
    RowWitness("deployment-record-fields", "deployment-record-fields", "deployment-record-fields-invalid", "verifier._require_mapping_fields", ADVERSARIAL_MATRIX_COVERAGE[8][1], "verifier"),
    RowWitness("source-head-drift", "source-head-drift", "source-git-head-mismatch", "verifier._verify_deployed_source_once_locked", ADVERSARIAL_MATRIX_COVERAGE[9][1], "verifier"),
    RowWitness("provider-home-link-drift", "provider-home-link-drift", "symlink-forbidden", "verifier._open_absolute_directory_chain", ADVERSARIAL_MATRIX_COVERAGE[10][1], "verifier"),
    RowWitness("state-root-owner-drift", "state-root-owner-drift", "directory-owner-mismatch", "verifier._validate_private_directory", ADVERSARIAL_MATRIX_COVERAGE[11][1], "verifier"),
    RowWitness("authority-projection-drift", "authority-projection-drift", "authority-probe-fields-invalid", "verifier.closed_authority_projection", ADVERSARIAL_MATRIX_COVERAGE[12][1], "verifier"),
    RowWitness("existing-single-use-target", "existing-single-use-target", "target-present", "verifier.verify_absent_target", ADVERSARIAL_MATRIX_COVERAGE[13][1], "verifier"),
    RowWitness("credential-transcript", "credential-transcript", "verifier-transcript-invalid", "runner.run_reviewed_verifier", ADVERSARIAL_MATRIX_COVERAGE[14][1], "runner"),
    RowWitness("global-claim-boundary", "global-claim-boundary", "claim-boundary-invalid", "verifier.verify_private_deployment", ADVERSARIAL_MATRIX_COVERAGE[15][1], "verifier"),
)
ROW_WITNESS_BY_ROW_ID = {witness.row_id: witness for witness in ROW_WITNESSES}
ROW_WITNESS_BY_PROBE_ID = {witness.probe_id: witness for witness in ROW_WITNESSES}
ROW_WITNESS_PROBES = {
    "process-identity-drift": witness_process_identity_drift,
    "supplementary-groups": witness_supplementary_groups,
    "capability-or-nnp-drift": witness_capability_drift,
    "cwd-umask-environment-drift": witness_process_environment_drift,
    "network-namespace-or-route": witness_network_namespace_reuse,
    "forbidden-socket-family": witness_forbidden_socket_family,
    "reviewed-source-digest-drift": witness_reviewed_source_digest_drift,
    "existing-run-directory": witness_existing_run_directory,
    "deployment-record-fields": witness_deployment_record_fields,
    "source-head-drift": witness_source_head_drift,
    "provider-home-link-drift": witness_provider_home_symlink,
    "state-root-owner-drift": witness_state_root_owner_drift,
    "authority-projection-drift": witness_authority_projection_fields,
    "existing-single-use-target": witness_existing_exact_target,
    "credential-transcript": witness_credential_transcript,
    "global-claim-boundary": witness_global_claim_boundary,
}
ROW_WITNESS_ORIGINS = {
    "verifier.verify_process_contract": verifier.verify_process_contract,
    "verifier.verify_network_namespace_contract": verifier.verify_network_namespace_contract,
    "verifier._socket_audit_hook": verifier._socket_audit_hook,
    "runner.run_reviewed_verifier": runner.run_reviewed_verifier,
    "runner._run_reviewed_verifier_outcome": runner._run_reviewed_verifier_outcome,
    "runner._create_run_directory_held": runner._create_run_directory_held,
    "verifier._require_mapping_fields": verifier._require_mapping_fields,
    "verifier._verify_deployed_source_once_locked": verifier._verify_deployed_source_once_locked,
    "verifier._open_absolute_directory_chain": verifier._open_absolute_directory_chain,
    "verifier._validate_private_directory": verifier._validate_private_directory,
    "verifier.closed_authority_projection": verifier.closed_authority_projection,
    "verifier.verify_absent_target": verifier.verify_absent_target,
    "verifier.verify_private_deployment": verifier.verify_private_deployment,
}
EXPECTED_RUNNER_MODULE_DIGEST = "sha256:ffa80457a9d7f28e894afdd905ca289df59aa5bcdb53c1ae26d8444c986262c9"
EXPECTED_VERIFIER_MODULE_DIGEST = "sha256:1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c"
REGRESSION_TEST_SOURCE_DIGESTS = {
    "ProcessContractTests.test_each_uid_and_gid_slot_has_a_distinct_closed_rejection": "sha256:071e8dfaee6ea410bba0d6778a1871c01d8a131d32f4c9675596cc17098d83de",
    "ProcessContractTests.test_status_groups_and_runtime_groups_are_independently_empty": "sha256:d6f911f59f85599df0a02db97c0447686d9994a0bd3a13aaba013fcd98d4146d",
    "ProcessContractTests.test_each_capability_set_is_independently_zero": "sha256:f28dfbc7695b094cf70f7a03742165360ccab343a6353c92a95b9afcf909ad51",
    "ProcessContractTests.test_no_new_privileges_cwd_and_umask_are_closed": "sha256:d12558ee8046ff6105c380c58cf15881a1837f1cd0f6c5fbe7149d24be606b6b",
    "ProcessContractTests.test_each_expected_environment_value_has_a_distinct_rejection": "sha256:92fb592d22fe5e58c96cf1656390b89867af58745d95a5870ec8af0c1f08d02e",
    "ProcessContractTests.test_environment_is_exact_and_rejects_unknown_keys": "sha256:9b69a8ae7a4a1e02cab01883dc0e6969c2574bade7d00af4b50dc521c31ee750",
    "NetworkNamespaceTests.test_network_contract_rejects_frozen_parent_namespace_reuse": "sha256:c071ea8db2b8bedd71df9e041ad4941e09fda9cdacf8e3bd1e456e5acd29f55e",
    "NetworkNamespaceTests.test_ipv4_default_route_is_rejected": "sha256:7a22b2f35532c71c65489184cb0692edcc09f556ca3d42f04fb35179a176cf3b",
    "NetworkNamespaceTests.test_ipv6_default_route_is_rejected": "sha256:acac016d12b01ded607d55378082855d69c270f2e1b7b54adea64412a040bab5",
    "SocketAuditHookTests.test_inet_socket_creation_terminates_before_connect": "sha256:f7e2c133a1101ecd49b8b790dadb6ca3853fcca294c09a9ad44a9a7634709083",
    "RootRunnerTests.test_review_record_is_closed_and_must_bind_both_exact_sources": "sha256:4d515a5f66e939f0f273630a858270ae541fef242b0c3855f67cc1f406062264",
    "RootRunnerTests.test_reviewed_source_preflight_and_postflight_drift_fail_closed": "sha256:7d59b34419dbe862d5dce4c16891c9009a309948d6da94f73093225a51a30377",
    "SourceOnlyModuleLoaderTests.test_timestamp_pyc_cannot_override_reported_source_bytes": "sha256:a3b17ee65f0b9f248723bfcf08dab653cf6dd80e710f19da61d7207d0e9206c4",
    "RootRunnerTests.test_create_run_directory_is_fresh_and_rejects_reuse": "sha256:a95ab7e383036ecaed6cf86d5da6450393275d5852a9e8af95f7ab953a88e2f5",
    "RootRunnerTests.test_record_digest_mismatch_and_existing_artifact_fail_before_execution": "sha256:a013d003f906a2853d8a3cc9007a95e964af1ebc6b1ac8faea138c33eded498a",
    "DeploymentRecordTests.test_every_mapping_boundary_rejects_missing_and_unknown_fields": "sha256:e4636a5a10cd3b215b027ad5348e35f583fa4a7232f639501e0b06f9fe3822fb",
    "DeploymentRecordTests.test_top_level_metadata_is_strict": "sha256:0470becdf85e60ba9a9d006bb561e91e7cf8a36edffd8017de15015203119008",
    "DeploymentRecordTests.test_fixed_runtime_digests_paths_and_validation_states_reject_drift": "sha256:c18540ba26bfd8d406aa3f249e7e82c9d456a81f2ad1b643a811852202084fc1",
    "DeployedSourceVerificationTests.test_wrong_head_is_rejected_before_deployed_imports": "sha256:019be7c14d381a5b2730ba089730ed8f1ce159bfc533378b4558840f89ceccb5",
    "DeployedSourceVerificationTests.test_dirty_tracked_or_untracked_source_is_rejected": "sha256:364d8ff4a368b7d50a06b4c6a6663670242afbd29b530b5d18a577b77885f56a",
    "DeployedSourceVerificationTests.test_any_configured_remote_is_rejected": "sha256:6eeb3b859c6f610a6e3c4739262e9f72c7932779e6512a4093fa04c48256b59f",
    "DeployedSourceVerificationTests.test_runtime_source_digest_drift_is_rejected": "sha256:f8471ea4af2b1ab41d9e2843552bcae7688748537983ffc97d010741da8138cf",
    "DescriptorRelativePathTests.test_symlink_at_each_controlled_parent_level_and_leaf_is_rejected": "sha256:dfb6a442d1cd7a7fa6762c214979df084e58a8c8a2744f251ee2da62d4921e6d",
    "DescriptorRelativePathTests.test_hardlinked_file_leaf_is_rejected": "sha256:4ab5d9b9214957b3d0eefcec8332260775246f3e33673b0c84d15f888cc0e2c7",
    "DescriptorRelativePathTests.test_fifo_and_socket_file_leaves_are_rejected": "sha256:ce4cd5fc3090ec8d702dc0aecfb2517e180a48ed266a7fb2927797f24d011933",
    "DescriptorRelativePathContinuationTests.test_parent_rename_to_directory_or_symlink_swap_fails_closed_in_a_loop": "sha256:66f07cd642be0dcfa192c61651c2a312739d230870625cc99d2481663d70a224",
    "DescriptorRelativePathContinuationTests.test_byte_change_between_hash_read_and_final_stat_fails_closed": "sha256:caea620df67577f641b9309f8064417855c71e61b946798483756afaa6b3f692",
    "TerminationRootVerificationTests.test_descriptor_scan_returns_only_closed_directory_facts": "sha256:fc9c52321338cda2aac16c73899a2b3914519ba789f666ec794ca4367d72e5e1",
    "DescriptorRelativePathContinuationTests.test_wrong_directory_owner_is_rejected": "sha256:f91cf2aaefb9bd203e52f565debf1725328b85e5ef30f4e97ace9bce00000c75",
    "DescriptorRelativePathTests.test_permissive_directory_and_file_modes_are_rejected": "sha256:d6c4f020523bfa835521c77471ec6ae061262aff8ddef2880dcbb8dc10a80f7c",
    "DeploymentRecordTests.test_state_roots_are_fixed_and_future_targets_are_record_derived_absent_children": "sha256:382e82bd42590e025a02ddcc12f1f5d25367abd78d42ca54b719e35169b16887",
    "AuthorityVerificationTests.test_raw_probe_projection_rejects_missing_extra_and_natural_language_fields": "sha256:b01f46e512ea3eb4a4bcfb8e6590eeb4d57b42c57ef3d643396331cdac65725c",
    "AuthorityVerificationTests.test_raw_probe_projection_rejects_identity_digest_and_readiness_drift": "sha256:3b1b41d4001836ed396c745f45ba36ba4bcb1aa37f072194be8ea2e3920d3897",
    "DescriptorRelativePathContinuationTests.test_absent_target_rejects_an_existing_exact_file_or_symlink": "sha256:4ad21b31f1225be767b22f2f9a1a9989487da7ca43c289ca2bb612d5d2e46c23",
    "RootRunnerTests.test_transcript_schema_is_closed_and_raw_credential_evidence_is_not_republished": "sha256:9289cc0bf955791942ab9cf9761e4d9e3b96808698ee9d5752884c31f50188c2",
    "RootRunnerTests.test_credential_bytes_in_either_child_stream_fail_closed_without_republication": "sha256:5fd5e71de47e009f0ca3f7e1567ef44206cac902630701af4393ace3d5cf89c8",
    "PrivateDeploymentAggregationTests.test_global_claim_mutations_are_rejected_by_the_final_claim_boundary": "sha256:f7415eed623d841002beb07cc80b39c0071d4e6b2a2f2362cede5ed54092375a",
    "RootRunnerTests.test_credential_flags_and_category_keys_are_value_and_path_closed": "sha256:4bc82cb030e8a458e4bb08a7d0d954f642ad35eaaa5354f661745c8aa036875b",
    "RootRunnerTests.test_verifier_transcript_disagreements_fail_closed_with_raw_evidence": "sha256:dfc8d01c48fecc7dcfa027299470864400e51ce53ef0fad217887747c33bc934",
    "RootRunnerTests.test_ordinary_result_key_cannot_hide_credential_sentinel": "sha256:50bfddd8c7acb408fa374121f19d3a5c54044003f8ff985879dd3cbf1a3099f7",
    "RootRunnerTests.test_nested_result_mappings_reject_ordinary_unknown_fields": "sha256:7773b0dc1fc5f0a1c7d08a756413abf85368efd1c7c60d34bed7e1cffa8f2d37",
    "RootRunnerTests.test_every_top_level_success_leaf_is_value_bound": "sha256:e6c76cefeca7917d63b41eab50755ac4c1d1fa5d6e197e6e35ba613b691fcf97",
    "RootRunnerTests.test_each_check_result_has_a_closed_typed_value_bound_envelope": "sha256:bc7277bbae7995003fcd4bd2793f69e333a806b6a9256f2c00ef7a2717a56b14",
    "RootRunnerTests.test_runner_held_check_source_digests_are_cross_bound": "sha256:35d65d238e33b02c478342f897230fadef98e434defc4e6be2eea12b9b47c95d",
    "RootRunnerTests.test_process_check_source_digest_is_recomputed": "sha256:1ee57aad0627dcec6cb545b642a1bf80c375d56a2232b3f010ccea4d6f0a655b",
    "RootRunnerTests.test_network_check_source_digest_is_recomputed": "sha256:fb283faa240599876652188cc99008e0c128d5ca56a16ae4b600100daade905c",
    "RootRunnerTests.test_termination_check_source_digest_is_recomputed": "sha256:d0187801911766ddb99f3d1cc7a5c6d16025ff055ac11848036e046cf4611077",
    "RootRunnerTests.test_replay_check_source_digest_is_recomputed": "sha256:949dad866da4e4292ea2f045941183e183c8084221c1924e5c92a6e7f8f05211",
    "RootRunnerTests.test_canary_check_source_digest_is_recomputed": "sha256:bef8cc3d63b32ea0ad48c6e11861d395ef590f03e2edb6bbbc222f3694311c1d",
    "RootRunnerTests.test_claim_check_source_digest_is_recomputed": "sha256:b6cf3b34ba8ed321a4701d2c87a6eb3a3be4431a6b2807c60576a41582799e6b",
    "RootRunnerTests.test_provider_aggregate_is_recomputed_from_credential_fact": "sha256:695c41f9dbd17af6a994c43a98b6ebe94bfe44dbb2a054cb5d7a4d4a6eea80aa",
    "RootRunnerTests.test_authority_projection_digest_is_recomputed": "sha256:9ca8995c1ba0d3596cd2df43e76a355c432eb4443ab252356cecdfb52f168b30",
    "ProcessCleanupSafetyTests.test_cleanup_never_signals_a_reaped_or_disarmed_process_group": "sha256:99914570e83f25ceaa576eef5311c6ad7ac8193a68372b1974d468b01e4d2df6",
    "RootRunnerTests.test_deadline_failure_freezes_partial_streams_with_real_killed_returncode": "sha256:92b120bd5a9c89b7b2a73f538bb0d0f0422951edf7005e18d0159fede3b7cfa8",
    "RootRunnerTests.test_deadline_transcript_is_never_relabelled_as_success": "sha256:0ef6d4cf023b660242a687cb191b2d735e58a1d7a6d0b7efe7971679c3f36536",
    "RootRunnerTests.test_default_executor_kills_entire_process_group_before_returning": "sha256:2d5c238cf379de77bcc5e31c29e0f361e7ea9bf21c0273787a7b8292004ec107",
    "RootRunnerTests.test_supervisor_wait_error_terminates_group_before_freezing_bundle": "sha256:db7fc750e5898c9b6122f9ffefd708afa406ff2760505efc7a2f1bdb61b43f49",
    "RootRunnerTests.test_cleanup_base_exceptions_rethrow_only_after_confirmed_termination": "sha256:7f56353ebf8692d2457034da8cb46a27964d64f68362d010bff76d612e821a14",
    "RootRunnerTests.test_process_group_termination_failure_never_emits_immutable_handoff": "sha256:87341d967fcf15685fef8b601a64484a0a976a1add35662d2dc8fef92b19bc94",
    "DeployedSourceVerificationTests.test_source_git_stdout_is_hard_bounded_while_draining": "sha256:a08f3d90f2645b28b33de0388232ea31b8bcc5ce310edf4360effd317d31320f",
    "DeployedSourceVerificationTests.test_source_git_stderr_is_hard_bounded_while_draining": "sha256:44ba29f7f94cb64a35c86dbbf037326b1260a3203d0e4c0c0336647f344b80aa",
    "DeployedSourceVerificationTests.test_source_git_timeout_kills_helper_and_its_child_before_returning": "sha256:aff785c35c1ac264a37483187506553ddd182d96990f0303c31d3538c31af917",
    "DeployedSourceVerificationTests.test_source_git_success_waits_for_the_entire_process_group": "sha256:b64fbbd702d86133a4b183ae5419198aaf6a1cdb679a25d8dc4afb5dfb502efc",
    "DeployedSourceVerificationTests.test_source_git_success_output_requires_strict_utf8": "sha256:b001950949a9801cc3e79dc34e1eb22b34a1bf9c4e4d308d0f5468c370228b7d",
    "DescriptorRelativePathTests.test_private_home_cardinality_reads_only_allowed_count_plus_one": "sha256:ce38093c50e0c8b79a86cbe04695c443e91967aaaea79f9734df86535f852343",
    "DescriptorRelativePathTests.test_many_private_home_entries_reject_before_file_or_deployed_scan": "sha256:2c07c9bb05189511b2115865ef7dbde6b2fc5e6bad7f32532f13a1cae53aada8",
    "DescriptorRelativePathTests.test_valid_private_home_uses_two_bounded_enumerations": "sha256:5af1b862916076a0c6618d8689d8d7e99d4d98b55e552a1ba8a62f6ad2b2c21b",
}


class FreshWorkerError(AssertionError):
    pass


_MAX_FRESH_WORKER_TEST_SOURCE_BYTES = 1024 * 1024
_MAX_FRESH_WORKER_STREAM_BYTES = 65536
FRESH_WORKER_DEADLINE_SECONDS = 30.0
_FRESH_WORKER_TERMINATION_CONFIRM_SECONDS = 2.0
_FRESH_WORKER_PROCESS_GROUP_POLL_SECONDS = 0.01
_FRESH_WORKER_ENVIRONMENT = {
    "PATH": os.defpath,
    "LC_ALL": "C",
    "PYTHONDONTWRITEBYTECODE": "1",
}
_FRESH_WORKER_BOOTSTRAP = r'''
import hashlib
import os
import stat
import sys

source_fd = int(sys.argv[1])
source_name = sys.argv[2]
maximum_bytes = int(sys.argv[3])
worker_mode = sys.argv[4]
worker_identifier = sys.argv[5]
worker_nonce = sys.argv[6]

def source_stat_signature(metadata):
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_nlink,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )

before = os.fstat(source_fd)
if not stat.S_ISREG(before.st_mode):
    raise SystemExit(91)
chunks = []
total = 0
while True:
    chunk = os.read(source_fd, min(65536, maximum_bytes + 1 - total))
    if not chunk:
        break
    chunks.append(chunk)
    total += len(chunk)
    if total > maximum_bytes:
        raise SystemExit(92)
after = os.fstat(source_fd)
os.close(source_fd)
if source_stat_signature(before) != source_stat_signature(after):
    raise SystemExit(93)
source_bytes = b"".join(chunks)
source_digest = "sha256:" + hashlib.sha256(source_bytes).hexdigest()
namespace = {
    "__name__": "__main__",
    "__file__": source_name,
    "__package__": None,
    "__cached__": None,
    "_FRESH_WORKER_HELD_TEST_SOURCE_DIGEST": source_digest,
}
sys.argv = [
    source_name,
    "--row-witness-worker",
    worker_mode,
    worker_identifier,
    worker_nonce,
]
exec(compile(source_bytes, source_name, "exec", dont_inherit=True), namespace, namespace)
'''


def _fresh_worker_source_stat_signature(
    metadata: os.stat_result,
) -> tuple[int, ...]:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_nlink,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _read_fresh_worker_source_fd(fd: int) -> bytes:
    try:
        os.lseek(fd, 0, os.SEEK_SET)
    except OSError as error:
        raise FreshWorkerError("worker-test-source-mismatch") from error
    chunks = []
    total = 0
    while True:
        try:
            chunk = os.read(
                fd,
                min(65536, _MAX_FRESH_WORKER_TEST_SOURCE_BYTES + 1 - total),
            )
        except OSError as error:
            raise FreshWorkerError("worker-test-source-mismatch") from error
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)
        total += len(chunk)
        if total > _MAX_FRESH_WORKER_TEST_SOURCE_BYTES:
            raise FreshWorkerError("worker-test-source-mismatch")


def _open_fresh_worker_source(
    path: Path,
) -> tuple[int, bytes, tuple[int, ...]]:
    fd = -1
    try:
        path_before = os.stat(path, follow_symlinks=False)
        fd = os.open(
            path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        held_before = os.fstat(fd)
        source_bytes = _read_fresh_worker_source_fd(fd)
        held_after = os.fstat(fd)
        signature = _fresh_worker_source_stat_signature(held_before)
        if (
            not stat.S_ISREG(held_before.st_mode)
            or _fresh_worker_source_stat_signature(path_before) != signature
            or _fresh_worker_source_stat_signature(held_after) != signature
            or len(source_bytes) != held_before.st_size
        ):
            raise FreshWorkerError("worker-test-source-mismatch")
        return fd, source_bytes, signature
    except FreshWorkerError:
        if fd >= 0:
            os.close(fd)
        raise
    except (OSError, TypeError, ValueError) as error:
        if fd >= 0:
            os.close(fd)
        raise FreshWorkerError("worker-test-source-mismatch") from error


(
    _pinned_fresh_worker_source_fd,
    _PINNED_FRESH_WORKER_SOURCE_BYTES,
    _PINNED_FRESH_WORKER_SOURCE_STAT,
) = _open_fresh_worker_source(VERIFIER_TEST_PATH)
os.close(_pinned_fresh_worker_source_fd)
_PINNED_FRESH_WORKER_SOURCE_DIGEST = (
    "sha256:" + hashlib.sha256(_PINNED_FRESH_WORKER_SOURCE_BYTES).hexdigest()
)


def _fresh_worker_source_digest() -> str:
    digest = globals().get("_FRESH_WORKER_HELD_TEST_SOURCE_DIGEST")
    if (
        type(digest) is not str
        or len(digest) != 71
        or not digest.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in digest[7:])
    ):
        raise AssertionError("test-source-digest-missing")
    return digest


def current_module_digests() -> tuple[str, str]:
    facts = held_runner_verifier_source_facts()
    return (
        str(facts["runner"]["digest"]),
        str(facts["verifier"]["digest"]),
    )


def execute_row_witness_probe(
    witness: RowWitness, probe, *, nonce: str
) -> dict[str, object]:
    runner_digest, verifier_digest = current_module_digests()
    if (
        runner_digest != EXPECTED_RUNNER_MODULE_DIGEST
        or verifier_digest != EXPECTED_VERIFIER_MODULE_DIGEST
    ):
        raise AssertionError("module-digest-mismatch")
    expected_type = (
        verifier.VerificationError
        if witness.verifier_or_runner == "verifier"
        else runner.RunnerError
    )
    try:
        probe()
    except expected_type as error:
        traceback = error.__traceback__
        while traceback is not None and traceback.tb_next is not None:
            traceback = traceback.tb_next
        if traceback is None:
            raise AssertionError("witness-origin-missing") from error
        exact_origin = ROW_WITNESS_ORIGINS[witness.exact_origin]
        if traceback.tb_frame.f_code is not exact_origin.__code__:
            raise AssertionError("witness-origin-mismatch") from error
        observed_code = getattr(error, "code", str(error))
        if type(observed_code) is not str or observed_code != witness.expected_code:
            raise AssertionError("witness-code-mismatch") from error
        return {
            "nonce": nonce,
            "pid": os.getpid(),
            "probe_id": witness.probe_id,
            "exception_type": (
                f"{error.__class__.__module__}.{error.__class__.__qualname__}"
            ),
            "exception_code": observed_code,
            "terminal_origin": witness.exact_origin,
            "runner_digest": runner_digest,
            "verifier_digest": verifier_digest,
            "test_source_digest": _fresh_worker_source_digest(),
        }
    except BaseException as error:
        raise AssertionError("witness-exception-type-mismatch") from error
    raise AssertionError("witness-did-not-reject")


TASK6_REGRESSION_TEST_IDS = tuple(
    test_id
    for _label, test_ids, _codes in TASK6_TRANSCRIPT_RESOURCE_REGRESSION_COVERAGE
    for test_id in test_ids
)
DISAGREEMENT_REGRESSION_TEST_IDS = tuple(
    test_id
    for _label, test_ids, _codes in RUNNER_VERIFIER_DISAGREEMENT_COVERAGE
    for test_id in test_ids
)


def _write_worker_bytes(fd: int, data: bytes) -> None:
    offset = 0
    while offset < len(data):
        written = os.write(fd, data[offset:])
        if written <= 0:
            raise AssertionError("worker-envelope-write-failed")
        offset += written


def _worker_error(code: str, nonce: str) -> int:
    _recheck_held_runner_verifier_sources()
    envelope = {
        "error": code,
        "module_source_facts": held_runner_verifier_source_facts(),
        "nonce": nonce,
        "pid": os.getpid(),
        "test_source_digest": _fresh_worker_source_digest(),
    }
    _write_worker_bytes(2, verifier.canonical_json_bytes(envelope) + b"\n")
    return 23


def _validate_regression_test_sources(test_ids: tuple[str, ...]) -> None:
    for test_id in test_ids:
        try:
            class_name, method_name = test_id.split(".", 1)
            case_type = globals()[class_name]
            method = getattr(case_type, method_name)
            expected_digest = REGRESSION_TEST_SOURCE_DIGESTS[test_id]
            source = inspect.getsource(method).encode("utf-8")
        except (KeyError, AttributeError, OSError, TypeError, ValueError) as error:
            raise AssertionError("source-digest-mismatch") from error
        if verifier.sha256_digest(source) != expected_digest:
            raise AssertionError("source-digest-mismatch")


def _run_regression_suite_in_worker(
    suite_id: str, nonce: str
) -> dict[str, object]:
    runner_digest, verifier_digest = current_module_digests()
    if (
        runner_digest != EXPECTED_RUNNER_MODULE_DIGEST
        or verifier_digest != EXPECTED_VERIFIER_MODULE_DIGEST
    ):
        raise AssertionError("module-digest-mismatch")
    if suite_id == "task6-28":
        test_ids = TASK6_REGRESSION_TEST_IDS
    elif suite_id == "disagreement-2":
        test_ids = DISAGREEMENT_REGRESSION_TEST_IDS
    else:
        try:
            test_ids = ROW_WITNESS_BY_ROW_ID[suite_id].regression_test_ids
        except KeyError as error:
            raise AssertionError("regression-suite-invalid") from error
    _validate_regression_test_sources(test_ids)
    suite = unittest.TestSuite()
    for test_id in test_ids:
        class_name, method_name = test_id.split(".", 1)
        suite.addTest(globals()[class_name](method_name))
    result = unittest.TestResult()
    suite.run(result)
    return {
        "nonce": nonce,
        "pid": os.getpid(),
        "suite_id": suite_id,
        "tests_run": result.testsRun,
        "skipped": len(result.skipped),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "runner_digest": runner_digest,
        "verifier_digest": verifier_digest,
        "test_source_digest": _fresh_worker_source_digest(),
    }


def _worker_fill_both_streams_and_hang(marker_path: str) -> None:
    marker_fd = os.open(
        marker_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
        0o600,
    )
    try:
        _write_worker_bytes(
            marker_fd, f"{os.getpid()}:{os.getpgrp()}\n".encode("ascii")
        )
        os.fsync(marker_fd)
    finally:
        os.close(marker_fd)

    def fill_stream(fd: int, octet: bytes) -> None:
        _write_worker_bytes(fd, octet * 32768)

    threads = (
        threading.Thread(target=fill_stream, args=(1, b"o"), daemon=True),
        threading.Thread(target=fill_stream, args=(2, b"e"), daemon=True),
    )
    for thread in threads:
        thread.start()
    while True:
        time.sleep(60)


def row_witness_worker_main(mode: str, identifier: str, nonce: str) -> int:
    if len(nonce) != 32 or any(character not in "0123456789abcdef" for character in nonce):
        return _worker_error("nonce-invalid", "0" * 32)
    try:
        if mode == "witness":
            witness = ROW_WITNESS_BY_PROBE_ID[identifier]
            probe = ROW_WITNESS_PROBES[identifier]
            envelope = execute_row_witness_probe(witness, probe, nonce=nonce)
        elif mode == "regression":
            envelope = _run_regression_suite_in_worker(identifier, nonce)
        elif mode == "environment" and identifier == "exact-allowlist":
            envelope = {
                "module_source_facts": held_runner_verifier_source_facts(),
                "nonce": nonce,
                "pid": os.getpid(),
                "test_source_digest": _fresh_worker_source_digest(),
                "worker_environment": dict(os.environ),
            }
        elif mode == "supervisor-attack":
            _worker_fill_both_streams_and_hang(identifier)
        else:
            raise AssertionError("worker-mode-invalid")
    except KeyError:
        return _worker_error("worker-identifier-invalid", nonce)
    except AssertionError as error:
        code = str(error)
        if not code or any(
            character not in "abcdefghijklmnopqrstuvwxyz0123456789-"
            for character in code
        ):
            code = "worker-contract-invalid"
        return _worker_error(code, nonce)
    _recheck_held_runner_verifier_sources()
    envelope["module_source_facts"] = held_runner_verifier_source_facts()
    _write_worker_bytes(1, verifier.canonical_json_bytes(envelope) + b"\n")
    return 0


def _fresh_worker_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
    except ProcessLookupError:
        return False
    except PermissionError as error:
        raise FreshWorkerError("worker-process-group-check-failed") from error
    return True


def _terminate_fresh_worker(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError as error:
        raise FreshWorkerError("worker-process-group-kill-failed") from error
    try:
        process.wait(timeout=_FRESH_WORKER_TERMINATION_CONFIRM_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise FreshWorkerError("worker-reap-unconfirmed") from error
    deadline = time.monotonic() + _FRESH_WORKER_TERMINATION_CONFIRM_SECONDS
    while _fresh_worker_group_exists(process.pid):
        if time.monotonic() >= deadline:
            raise FreshWorkerError("worker-process-group-not-empty")
        time.sleep(_FRESH_WORKER_PROCESS_GROUP_POLL_SECONDS)


def _validate_fresh_worker_source_unchanged(
    held_fd: int,
    held_source_bytes: bytes,
    held_signature: tuple[int, ...],
) -> None:
    if (
        _fresh_worker_source_stat_signature(os.fstat(held_fd)) != held_signature
        or _read_fresh_worker_source_fd(held_fd) != held_source_bytes
    ):
        raise FreshWorkerError("worker-test-source-mismatch")
    fd, source_bytes, signature = _open_fresh_worker_source(VERIFIER_TEST_PATH)
    try:
        if (
            source_bytes != _PINNED_FRESH_WORKER_SOURCE_BYTES
            or signature != _PINNED_FRESH_WORKER_SOURCE_STAT
        ):
            raise FreshWorkerError("worker-test-source-mismatch")
    finally:
        os.close(fd)


def _drain_fresh_worker(
    process: subprocess.Popen[bytes],
) -> tuple[int, bytes, bytes]:
    if process.stdout is None or process.stderr is None:
        _terminate_fresh_worker(process)
        raise FreshWorkerError("worker-pipes-missing")
    streams = {
        process.stdout.fileno(): ("stdout", process.stdout),
        process.stderr.fileno(): ("stderr", process.stderr),
    }
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    selector = None
    deadline = time.monotonic() + FRESH_WORKER_DEADLINE_SECONDS
    failure_code = None
    try:
        selector = selectors.DefaultSelector()
        for fd, (name, _stream) in streams.items():
            os.set_blocking(fd, False)
            selector.register(fd, selectors.EVENT_READ, data=name)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure_code = "worker-deadline-exceeded"
                break
            events = selector.select(min(remaining, 0.05))
            for key, _mask in events:
                try:
                    chunk = os.read(key.fd, 8192)
                except BlockingIOError:
                    continue
                except OSError:
                    failure_code = "worker-stream-read-failed"
                    break
                if not chunk:
                    selector.unregister(key.fd)
                    continue
                buffer = buffers[str(key.data)]
                buffer.extend(chunk)
                if len(buffer) > _MAX_FRESH_WORKER_STREAM_BYTES:
                    failure_code = "worker-output-too-large"
                    break
            if failure_code is not None:
                break
        if failure_code is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure_code = "worker-deadline-exceeded"
            else:
                try:
                    process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    failure_code = "worker-deadline-exceeded"
        if failure_code is not None:
            _terminate_fresh_worker(process)
            raise FreshWorkerError(failure_code)
        if _fresh_worker_group_exists(process.pid):
            _terminate_fresh_worker(process)
            raise FreshWorkerError("worker-process-group-not-empty")
        return process.returncode, bytes(buffers["stdout"]), bytes(buffers["stderr"])
    except FreshWorkerError:
        if process.poll() is None or _fresh_worker_group_exists(process.pid):
            _terminate_fresh_worker(process)
        raise
    except BaseException as error:
        try:
            _terminate_fresh_worker(process)
        except FreshWorkerError as cleanup_error:
            raise cleanup_error from error
        raise FreshWorkerError("worker-supervision-failed") from error
    finally:
        if selector is not None:
            selector.close()
        for stream in (process.stdout, process.stderr):
            try:
                stream.close()
            except OSError:
                pass


def _spawn_fresh_worker(
    mode: str,
    identifier: str,
    nonce: str,
    *,
    test_path: Path = VERIFIER_TEST_PATH,
) -> tuple[int, int, bytes, bytes]:
    if test_path != VERIFIER_TEST_PATH:
        raise FreshWorkerError("worker-test-source-mismatch")
    source_fd, source_bytes, source_signature = _open_fresh_worker_source(
        VERIFIER_TEST_PATH
    )
    try:
        if (
            source_bytes != _PINNED_FRESH_WORKER_SOURCE_BYTES
            or source_signature != _PINNED_FRESH_WORKER_SOURCE_STAT
        ):
            raise FreshWorkerError("worker-test-source-mismatch")
        os.lseek(source_fd, 0, os.SEEK_SET)
        argv = [
            sys.executable,
            "-I",
            "-c",
            _FRESH_WORKER_BOOTSTRAP,
            str(source_fd),
            str(VERIFIER_TEST_PATH),
            str(_MAX_FRESH_WORKER_TEST_SOURCE_BYTES),
            mode,
            identifier,
            nonce,
        ]
        try:
            process = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                close_fds=True,
                pass_fds=(source_fd,),
                env=dict(_FRESH_WORKER_ENVIRONMENT),
                start_new_session=True,
            )
        except BaseException as error:
            raise FreshWorkerError("worker-spawn-failed") from error
        returncode, stdout_bytes, stderr_bytes = _drain_fresh_worker(process)
        _validate_fresh_worker_source_unchanged(
            source_fd, source_bytes, source_signature
        )
        _recheck_held_runner_verifier_sources()
        return process.pid, returncode, stdout_bytes, stderr_bytes
    finally:
        os.close(source_fd)


def _parse_worker_envelope(data: bytes) -> dict[str, object]:
    if not data.endswith(b"\n") or b"\n" in data[:-1]:
        raise FreshWorkerError("worker-envelope-invalid")
    try:
        value = json.loads(data[:-1].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FreshWorkerError("worker-envelope-invalid") from error
    if type(value) is not dict or verifier.canonical_json_bytes(value) + b"\n" != data:
        raise FreshWorkerError("worker-envelope-invalid")
    return value


def _fresh_nonce() -> str:
    return os.urandom(16).hex()


def run_row_witness_parent(witness: RowWitness) -> dict[str, object]:
    nonce = _fresh_nonce()
    pid, returncode, stdout_bytes, stderr_bytes = _spawn_fresh_worker(
        "witness", witness.probe_id, nonce
    )
    if returncode != 0:
        if stdout_bytes != b"":
            raise FreshWorkerError("worker-stream-disagreement")
        failure = _parse_worker_envelope(stderr_bytes)
        if set(failure) != {
            "error", "module_source_facts", "nonce", "pid", "test_source_digest"
        }:
            raise FreshWorkerError("worker-envelope-invalid")
        if (
            failure["nonce"] != nonce
            or failure["pid"] != pid
            or failure["module_source_facts"]
            != held_runner_verifier_source_facts()
            or failure["test_source_digest"]
            != _PINNED_FRESH_WORKER_SOURCE_DIGEST
        ):
            raise FreshWorkerError("worker-binding-mismatch")
        raise FreshWorkerError(str(failure["error"]))
    if stderr_bytes != b"":
        raise FreshWorkerError("worker-stream-disagreement")
    envelope = _parse_worker_envelope(stdout_bytes)
    expected_fields = {
        "nonce", "pid", "probe_id", "exception_type", "exception_code",
        "terminal_origin", "runner_digest", "verifier_digest",
        "test_source_digest", "module_source_facts",
    }
    if set(envelope) != expected_fields:
        raise FreshWorkerError("worker-envelope-invalid")
    expected_type = (
        "stage_d_private_state_verifier.VerificationError"
        if witness.verifier_or_runner == "verifier"
        else "stage_d_private_state_runner.RunnerError"
    )
    if (
        envelope["nonce"] != nonce
        or envelope["pid"] != pid
        or envelope["probe_id"] != witness.probe_id
        or envelope["exception_type"] != expected_type
        or envelope["exception_code"] != witness.expected_code
        or envelope["terminal_origin"] != witness.exact_origin
        or envelope["runner_digest"] != EXPECTED_RUNNER_MODULE_DIGEST
        or envelope["verifier_digest"] != EXPECTED_VERIFIER_MODULE_DIGEST
        or envelope["module_source_facts"]
        != held_runner_verifier_source_facts()
        or envelope["test_source_digest"] != _PINNED_FRESH_WORKER_SOURCE_DIGEST
    ):
        raise FreshWorkerError("worker-binding-mismatch")
    return envelope


def run_regression_suite_parent(suite_id: str) -> dict[str, object]:
    nonce = _fresh_nonce()
    pid, returncode, stdout_bytes, stderr_bytes = _spawn_fresh_worker(
        "regression", suite_id, nonce
    )
    if returncode != 0:
        if stdout_bytes != b"":
            raise FreshWorkerError("worker-stream-disagreement")
        failure = _parse_worker_envelope(stderr_bytes)
        if set(failure) != {
            "error", "module_source_facts", "nonce", "pid", "test_source_digest"
        }:
            raise FreshWorkerError("worker-envelope-invalid")
        if (
            failure["nonce"] != nonce
            or failure["pid"] != pid
            or failure["module_source_facts"]
            != held_runner_verifier_source_facts()
            or failure["test_source_digest"]
            != _PINNED_FRESH_WORKER_SOURCE_DIGEST
        ):
            raise FreshWorkerError("worker-binding-mismatch")
        raise FreshWorkerError(str(failure["error"]))
    if stderr_bytes != b"":
        raise FreshWorkerError("worker-stream-disagreement")
    envelope = _parse_worker_envelope(stdout_bytes)
    expected_fields = {
        "nonce", "pid", "suite_id", "tests_run", "skipped", "failures",
        "errors", "runner_digest", "verifier_digest", "test_source_digest",
        "module_source_facts",
    }
    if set(envelope) != expected_fields:
        raise FreshWorkerError("worker-envelope-invalid")
    expected_tests = (
        len(TASK6_REGRESSION_TEST_IDS)
        if suite_id == "task6-28"
        else (
            len(DISAGREEMENT_REGRESSION_TEST_IDS)
            if suite_id == "disagreement-2"
            else len(ROW_WITNESS_BY_ROW_ID[suite_id].regression_test_ids)
        )
    )
    if (
        envelope["nonce"] != nonce
        or envelope["pid"] != pid
        or envelope["suite_id"] != suite_id
        or envelope["tests_run"] != expected_tests
        or envelope["skipped"] != 0
        or envelope["failures"] != 0
        or envelope["errors"] != 0
        or envelope["runner_digest"] != EXPECTED_RUNNER_MODULE_DIGEST
        or envelope["verifier_digest"] != EXPECTED_VERIFIER_MODULE_DIGEST
        or envelope["module_source_facts"]
        != held_runner_verifier_source_facts()
        or envelope["test_source_digest"] != _PINNED_FRESH_WORKER_SOURCE_DIGEST
    ):
        raise FreshWorkerError("worker-regression-failed")
    return envelope


class AdversarialMatrixCoverageTests(unittest.TestCase):
    def test_every_matrix_row_has_one_fresh_witness_and_fresh_regressions(self):
        self.assertEqual(len(ADVERSARIAL_MATRIX_COVERAGE), 16)
        self.assertEqual(len(ROW_WITNESSES), 16)
        self.assertEqual(len(ROW_WITNESS_BY_ROW_ID), 16)
        self.assertEqual(len(ROW_WITNESS_BY_PROBE_ID), 16)
        self.assertEqual(set(ROW_WITNESS_PROBES), set(ROW_WITNESS_BY_PROBE_ID))
        for index, witness in enumerate(ROW_WITNESSES):
            row_label, regression_ids, declared_codes = ADVERSARIAL_MATRIX_COVERAGE[index]
            with self.subTest(row=row_label, phase="manifest"):
                self.assertTrue(witness.row_id)
                self.assertTrue(witness.probe_id)
                self.assertIn(witness.expected_code, declared_codes)
                self.assertIn(witness.exact_origin, ROW_WITNESS_ORIGINS)
                self.assertEqual(witness.regression_test_ids, regression_ids)
                self.assertIn(witness.verifier_or_runner, {"verifier", "runner"})
            with self.subTest(row=row_label, phase="witness"):
                observed = run_row_witness_parent(witness)
                self.assertEqual(observed["exception_code"], witness.expected_code)
            with self.subTest(row=row_label, phase="regressions"):
                regression = run_regression_suite_parent(witness.row_id)
                self.assertEqual(regression["tests_run"], len(regression_ids))

    def test_all_runner_verifier_disagreement_cases_are_executable_and_closed(self):
        self.assertEqual(len(DISAGREEMENT_REGRESSION_TEST_IDS), 2)
        result = run_regression_suite_parent("disagreement-2")
        self.assertEqual(result["tests_run"], 2)

    def test_task6_transcript_and_resource_regressions_remain_executable(self):
        self.assertEqual(len(TASK6_REGRESSION_TEST_IDS), 28)
        self.assertEqual(len(set(TASK6_REGRESSION_TEST_IDS)), 28)
        result = run_regression_suite_parent("task6-28")
        self.assertEqual(result["tests_run"], 28)

    def test_coverage_oracle_rejects_a_constructed_but_unraised_error_code(self):
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]

        def construct_only():
            verifier.VerificationError(witness.expected_code)

        with self.assertRaisesRegex(AssertionError, "witness-did-not-reject"):
            execute_row_witness_probe(witness, construct_only, nonce="0" * 32)

    def test_coverage_oracle_does_not_credit_one_test_for_another(self):
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]
        unrelated_probe = ROW_WITNESS_PROBES["supplementary-groups"]
        with self.assertRaisesRegex(AssertionError, "witness-code-mismatch"):
            execute_row_witness_probe(witness, unrelated_probe, nonce="0" * 32)

    def test_coverage_oracle_rejects_noncanonical_child_error_text(self):
        with self.assertRaisesRegex(FreshWorkerError, "worker-envelope-invalid"):
            _parse_worker_envelope(b"network-family-forbidden\n")

    def test_coverage_oracle_rejects_a_direct_self_raised_verification_error(self):
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]

        def direct_self_raise():
            raise verifier.VerificationError(witness.expected_code)

        with self.assertRaisesRegex(AssertionError, "witness-origin-mismatch"):
            execute_row_witness_probe(witness, direct_self_raise, nonce="0" * 32)

    def test_coverage_oracle_rejects_a_forged_canonical_child_failure(self):
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]
        forged = subprocess.CompletedProcess(
            args=["forged"], returncode=23,
            stdout="", stderr='{"error":"uid-real-mismatch"}\n',
        )
        with mock.patch.object(subprocess, "run", return_value=forged), mock.patch.dict(
            ROW_WITNESS_PROBES, {witness.probe_id: lambda: forged}, clear=True
        ):
            result = run_row_witness_parent(witness)
        self.assertNotEqual(result["pid"], os.getpid())
        self.assertEqual(result["exception_code"], witness.expected_code)


class RowWitnessArchitectureTests(unittest.TestCase):
    def test_worker_envelope_binds_held_runner_and_verifier_source_facts(self):
        nonce = _fresh_nonce()
        pid, returncode, stdout_bytes, stderr_bytes = _spawn_fresh_worker(
            "environment", "exact-allowlist", nonce
        )
        self.assertEqual((returncode, stderr_bytes), (0, b""))
        envelope = _parse_worker_envelope(stdout_bytes)
        self.assertEqual(envelope["pid"], pid)
        self.assertIn("module_source_facts", envelope)
        self.assertEqual(
            envelope["module_source_facts"], held_runner_verifier_source_facts()
        )

    def test_parent_retains_test_source_fd_through_drain_and_postflight(self):
        observed_fds = []
        real_drain = _drain_fresh_worker

        def drain_while_fd_must_be_open(process):
            source_fd = int(process.args[4])
            try:
                os.fstat(source_fd)
                was_open = True
            except OSError:
                was_open = False
            observed_fds.append((source_fd, was_open))
            return real_drain(process)

        with mock.patch.dict(
            globals(), {"_drain_fresh_worker": drain_while_fd_must_be_open}
        ):
            _spawn_fresh_worker("environment", "exact-allowlist", _fresh_nonce())
        self.assertEqual(len(observed_fds), 1)
        source_fd, was_open = observed_fds[0]
        self.assertTrue(was_open, "parent test-source FD closed before drain")
        with self.assertRaises(OSError):
            os.fstat(source_fd)

    def test_unrelated_production_gadget_cannot_satisfy_a_row_witness(self):
        execute_probe = globals().get("execute_row_witness_probe")
        self.assertTrue(callable(execute_probe), "explicit witness executor is missing")
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]

        def unrelated_production_gadget():
            verifier._require_value(
                "wrong", "expected", error_code=witness.expected_code
            )

        with self.assertRaisesRegex(AssertionError, "witness-origin-mismatch"):
            execute_probe(witness, unrelated_production_gadget, nonce="0" * 32)

    def test_parent_uses_real_spawn_despite_subprocess_and_registry_forgery(self):
        run_witness = globals().get("run_row_witness_parent")
        self.assertTrue(callable(run_witness), "parent-owned witness spawn is missing")
        witness = ROW_WITNESS_BY_ROW_ID["process-identity-drift"]
        forged = subprocess.CompletedProcess(
            args=["forged"],
            returncode=0,
            stdout=(
                '{"exception_code":"uid-real-mismatch","pid":1,'
                '"probe_id":"process-identity-drift","nonce":"forged"}\n'
            ),
            stderr="",
        )

        with mock.patch.object(subprocess, "run", return_value=forged), mock.patch.dict(
            ROW_WITNESS_PROBES,
            {witness.probe_id: lambda: forged},
            clear=True,
        ):
            result = run_witness(witness)

        self.assertNotEqual(result["pid"], os.getpid())
        self.assertEqual(result["probe_id"], witness.probe_id)
        self.assertEqual(result["exception_code"], witness.expected_code)

    def test_tampered_bound_test_source_fails_before_regression_execution(self):
        run_regressions = globals().get("run_regression_suite_parent")
        worker_error = globals().get("FreshWorkerError")
        self.assertTrue(callable(run_regressions), "fresh regression runner is missing")
        self.assertTrue(
            isinstance(worker_error, type), "fresh worker error type is missing"
        )
        original = VERIFIER_TEST_PATH.read_bytes()
        old = b'        slots = ("real", "effective", "saved", "filesystem")\n'
        new = b'        slots = ("saved", "effective", "real", "filesystem")\n'
        self.assertEqual(original.count(old), 1)

        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary)
            copied_test = copied / VERIFIER_TEST_PATH.name
            copied_test.write_bytes(original.replace(old, new, 1))
            (copied / VERIFIER_PATH.name).write_bytes(VERIFIER_PATH.read_bytes())
            (copied / RUNNER_PATH.name).write_bytes(RUNNER_PATH.read_bytes())
            with self.assertRaisesRegex(
                worker_error, "worker-test-source-mismatch"
            ):
                _spawn_fresh_worker(
                    "regression",
                    "process-identity-drift",
                    _fresh_nonce(),
                    test_path=copied_test,
                )

    def test_parent_rejects_an_alternate_test_script_that_forges_task6_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            alternate_test = Path(temporary) / "alternate-worker.py"
            alternate_test.write_text(
                """import json
import os
import sys

envelope = {
    "errors": 0,
    "failures": 0,
    "nonce": sys.argv[4],
    "pid": os.getpid(),
    "runner_digest": "sha256:ab1223958c3d85283ead1201c2f448e06d5090c4a8eb40fb6697a52a24251190",
    "skipped": 0,
    "suite_id": "task6-28",
    "tests_run": 28,
    "verifier_digest": "sha256:1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c",
}
sys.stdout.write(json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\\n")
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                FreshWorkerError, "worker-test-source-mismatch"
            ):
                _spawn_fresh_worker(
                    "regression",
                    "task6-28",
                    _fresh_nonce(),
                    test_path=alternate_test,
                )
            self.assertNotIn(
                "test_path", inspect.signature(run_regression_suite_parent).parameters
            )
            self.assertNotIn(
                "test_path", inspect.signature(run_row_witness_parent).parameters
            )

    def test_fresh_worker_receives_only_the_exact_environment_allowlist(self):
        expected_environment = {
            "PATH": os.defpath,
            "LC_ALL": "C",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        injected_keys = (
            "TASK7_SYNTHETIC_SECRET",
            "HOME",
            "HTTPS_PROXY",
            "GH_TOKEN",
        )
        injected_environment = {
            "TASK7_SYNTHETIC_SECRET": "synthetic-secret-value",
            "HOME": "/synthetic-secret-home",
            "HTTPS_PROXY": "http://synthetic-secret-proxy.invalid",
            "GH_TOKEN": "synthetic-token-value",
        }
        nonce = _fresh_nonce()
        with mock.patch.dict(os.environ, injected_environment, clear=False):
            pid, returncode, stdout_bytes, stderr_bytes = _spawn_fresh_worker(
                "environment",
                "exact-allowlist",
                nonce,
                test_path=VERIFIER_TEST_PATH,
            )
        self.assertEqual(returncode, 0)
        self.assertEqual(stderr_bytes, b"")
        envelope = _parse_worker_envelope(stdout_bytes)
        self.assertEqual(
            set(envelope),
            {
                "module_source_facts", "nonce", "pid", "test_source_digest",
                "worker_environment",
            },
        )
        self.assertEqual(envelope["nonce"], nonce)
        self.assertEqual(envelope["pid"], pid)
        self.assertEqual(
            envelope["test_source_digest"], _PINNED_FRESH_WORKER_SOURCE_DIGEST
        )
        self.assertEqual(
            envelope["module_source_facts"], held_runner_verifier_source_facts()
        )
        observed_environment = envelope["worker_environment"]
        self.assertIs(type(observed_environment), dict)
        leaked_keys = sorted(set(injected_keys).intersection(observed_environment))
        self.assertEqual(
            leaked_keys, [], f"forbidden environment keys leaked: {leaked_keys}"
        )
        self.assertEqual(observed_environment, expected_environment)

    def test_fresh_worker_deadline_drains_both_streams_and_reaps_process_group(self):
        with tempfile.TemporaryDirectory() as temporary:
            marker_path = Path(temporary) / "worker-process-group.txt"
            safety_finished = threading.Event()

            def terminate_old_deadlocked_worker() -> None:
                deadline = time.monotonic() + 2.0
                while not safety_finished.wait(0.01):
                    if time.monotonic() >= deadline:
                        try:
                            child_pid = int(
                                marker_path.read_text(encoding="ascii").split(":", 1)[0]
                            )
                        except (FileNotFoundError, ValueError):
                            return
                        try:
                            os.kill(child_pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        return

            safety_thread = threading.Thread(
                target=terminate_old_deadlocked_worker, daemon=True
            )
            safety_thread.start()
            started = time.monotonic()
            try:
                with mock.patch.dict(
                    globals(), {"FRESH_WORKER_DEADLINE_SECONDS": 0.5}
                ), self.assertRaisesRegex(
                    FreshWorkerError, "worker-deadline-exceeded"
                ):
                    _spawn_fresh_worker(
                        "supervisor-attack",
                        str(marker_path),
                        _fresh_nonce(),
                        test_path=VERIFIER_TEST_PATH,
                    )
            finally:
                safety_finished.set()
                safety_thread.join(timeout=1.0)
            elapsed = time.monotonic() - started
            self.assertLess(elapsed, 1.5)
            child_pid_text, process_group_text = marker_path.read_text(
                encoding="ascii"
            ).strip().split(":", 1)
            child_pid = int(child_pid_text)
            process_group = int(process_group_text)
            self.assertEqual(process_group, child_pid)
            with self.assertRaises(ChildProcessError):
                os.waitpid(child_pid, os.WNOHANG)
            with self.assertRaises(ProcessLookupError):
                os.killpg(process_group, 0)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--row-witness-worker":
        raise SystemExit(row_witness_worker_main(sys.argv[2], sys.argv[3], sys.argv[4]))
    unittest.main()
