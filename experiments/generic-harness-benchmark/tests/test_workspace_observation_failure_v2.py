from __future__ import annotations

import os
import copy
import base64
import errno
import hashlib
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


RUNNER_ROOT = Path(__file__).resolve().parents[1] / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration import workspace_observation_v2  # noqa: E402
from verifier import workspace_observation_b_v2  # noqa: E402
from shared.canonical import digest_value  # noqa: E402
from shared.canonical import canonical_bytes  # noqa: E402


class WorkspaceObservationV2Tests(unittest.TestCase):
    @staticmethod
    def _observation_with_state(
        state: str,
        path: bytes,
        *,
        object_kind: str = "regular",
        byte_count: int = 0,
        entry_count: int = 1,
    ) -> dict[str, object]:
        entries = [
            {
                "relative_path_bytes_base64": base64.b64encode(
                    path
                ).decode("ascii"),
                "object_kind": object_kind,
                "mode": 0o600,
                "uid": 0,
                "gid": 0,
                "nlink": 1,
                **(
                    {"byte_count": byte_count}
                    if object_kind == "regular"
                    else {}
                ),
            }
        ]
        if object_kind == "hardlink":
            entries[0]["nlink"] = 2
        if entry_count == 129:
            entries = []
            for index in range(129):
                selected = f"f-{index:03d}".encode("ascii")
                entries.append(
                    {
                        "relative_path_bytes_base64": base64.b64encode(
                            selected
                        ).decode("ascii"),
                        "object_kind": "regular",
                        "mode": 0o600,
                        "uid": 0,
                        "gid": 0,
                        "nlink": 1,
                        "byte_count": 0,
                    }
                )
            path = b"f-128"
        content = min(786_433, sum(int(item.get("byte_count", 0)) for item in entries))
        domain = {
            "snapshot_disposition": state,
            "entry_count": len(entries),
            "regular_content_byte_count": content,
            "entries": entries,
        }
        return {
            **domain,
            "workspace_observation_sha256": "sha256:"
            + hashlib.sha256(canonical_bytes(domain)).hexdigest(),
            "failure_reason_code": "workspace_" + state,
            "first_offending_path_sha256": "sha256:"
            + hashlib.sha256(path).hexdigest(),
            "first_offending_object_kind": object_kind,
            "maximum_path_bytes": max(
                len(
                    base64.b64decode(
                        item["relative_path_bytes_base64"], validate=True
                    )
                )
                for item in entries
            ),
            "maximum_depth": max(
                len(
                    base64.b64decode(
                        item["relative_path_bytes_base64"], validate=True
                    ).split(b"/")
                )
                for item in entries
            ),
        }

    def test_failure_fact_is_independently_bound_and_self_digesting(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "unsafe").symlink_to("missing")
            observation = self._observe(root)
        identity = {
            "case_id": "K-O01-adversarial",
            "channel_contract_digest": digest_value({"channel": "rpc"}),
            "channel_mode": "rpc",
            "generation": "ghb-calibration-v2-g10",
            "run_id": "task60-workspace-failure",
        }
        fact = workspace_observation_v2.build_workspace_failure_fact(
            identity=identity,
            process_fact_digest=digest_value({"process": "fact"}),
            observation=observation,
        )
        self.assertEqual(
            workspace_observation_b_v2.validate_workspace_failure_fact(fact),
            fact,
        )
        drifted = copy.deepcopy(fact)
        drifted["failure_reason_code"] = "workspace_unstable"
        with self.assertRaises(
            workspace_observation_b_v2.WorkspaceObservationVerificationError
        ):
            workspace_observation_b_v2.validate_workspace_failure_fact(
                drifted
            )

    def _observe(self, root: Path) -> dict[str, object]:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            value = workspace_observation_v2.observe_workspace(fd)
        finally:
            os.close(fd)
        self.assertEqual(
            workspace_observation_v2.validate_workspace_observation(value),
            value,
        )
        self.assertEqual(
            workspace_observation_b_v2.validate_workspace_observation(value),
            value,
        )
        return value

    def test_complete_observation_counts_directories_and_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "empty").mkdir()
            (root / "nested").mkdir()
            (root / "nested" / "value.txt").write_bytes(b"abc")
            value = self._observe(root)
            self.assertEqual(value["snapshot_disposition"], "complete")
            self.assertEqual(value["entry_count"], 3)
            self.assertEqual(value["regular_content_byte_count"], 3)
            self.assertEqual(
                [row["object_kind"] for row in value["entries"]],
                ["directory", "directory", "regular"],
            )

            raced = (
                workspace_observation_v2.source_snapshot_failure_observation(
                    value,
                    offending_path="nested/value.txt",
                    object_kind="regular",
                )
            )
            self.assertEqual(raced["snapshot_disposition"], "unstable")
            self.assertEqual(
                raced["failure_reason_code"],
                "workspace_unstable",
            )
            self.assertNotEqual(
                raced["workspace_observation_sha256"],
                value["workspace_observation_sha256"],
            )

    def test_observer_host_io_and_resource_faults_are_infrastructure_errors(
        self,
    ) -> None:
        fault_numbers = (
            errno.EIO,
            errno.ENOMEM,
            errno.EMFILE,
            errno.ENFILE,
            errno.ENOSPC,
            12345,
        )
        stages = {
            "root-open": ("open", 1, None),
            "opened-root-fstat": ("fstat", 2, None),
            "walk-parent-fstat": ("fstat", 3, None),
            "listdir": ("listdir", 1, None),
            "entry-stat": ("stat", 1, "file"),
            "child-open": ("open", 2, "directory"),
            "child-fstat": ("fstat", 4, "directory"),
            "entry-recheck-stat": ("stat", 2, "directory"),
            "directory-recheck-fstat": ("fstat", 4, None),
            "root-recheck-fstat": ("fstat", 5, None),
        }
        for stage, (method_name, failing_call, setup) in stages.items():
            for fault_number in fault_numbers:
                with (
                    self.subTest(stage=stage, errno=fault_number),
                    tempfile.TemporaryDirectory() as temporary,
                ):
                    root = Path(temporary)
                    if setup == "file":
                        (root / "entry").write_bytes(b"")
                    elif setup == "directory":
                        (root / "entry").mkdir()
                    descriptor = os.open(
                        root,
                        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                    )
                    real_method = getattr(
                        workspace_observation_v2.os,
                        method_name,
                    )
                    call_count = 0

                    def inject(*args, **kwargs):
                        nonlocal call_count
                        call_count += 1
                        if call_count == failing_call:
                            raise OSError(
                                fault_number,
                                "injected Host observer fault",
                            )
                        return real_method(*args, **kwargs)

                    try:
                        with mock.patch.object(
                            workspace_observation_v2.os,
                            method_name,
                            side_effect=inject,
                        ):
                            with self.assertRaises(
                                workspace_observation_v2
                                .WorkspaceObservationError
                            ) as raised:
                                workspace_observation_v2.observe_workspace(
                                    descriptor
                                )
                    finally:
                        os.close(descriptor)
                    self.assertIsInstance(raised.exception.__cause__, OSError)

    def test_observer_registered_permission_fault_remains_source_unstable(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            descriptor = os.open(
                root,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            try:
                with mock.patch.object(
                    workspace_observation_v2.os,
                    "listdir",
                    side_effect=PermissionError(
                        errno.EACCES,
                        "injected Candidate-controlled permission failure",
                    ),
                ):
                    observation = workspace_observation_v2.observe_workspace(
                        descriptor
                    )
            finally:
                os.close(descriptor)
        self.assertEqual(observation["snapshot_disposition"], "unstable")
        self.assertEqual(
            observation["failure_reason_code"],
            "workspace_unstable",
        )

    def test_nested_journal_is_globally_byte_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "a").mkdir()
            (root / "a" / "z").write_bytes(b"nested")
            (root / "a-foo").write_bytes(b"sibling")
            value = self._observe(root)
        raw_paths = [
            base64.b64decode(
                entry["relative_path_bytes_base64"], validate=True
            )
            for entry in value["entries"]
        ]
        self.assertEqual(raw_paths, sorted(raw_paths))
        self.assertEqual(value["snapshot_disposition"], "complete")

    def test_unsafe_object_kinds_are_never_dereferenced(self) -> None:
        constructors = {
            "symlink": lambda root: os.symlink("missing-secret", root / "entry"),
            "fifo": lambda root: os.mkfifo(root / "entry"),
            "socket": self._make_socket,
            "hardlink": self._make_hardlink,
        }
        for expected, constructor in constructors.items():
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                cleanup = constructor(root)
                try:
                    value = self._observe(root)
                finally:
                    if callable(cleanup):
                        cleanup()
                self.assertEqual(value["snapshot_disposition"], "unsafe_object")
                self.assertEqual(value["failure_reason_code"], "workspace_unsafe_object")
                self.assertEqual(value["first_offending_object_kind"], expected)
                self.assertNotIn("content_sha256", str(value))

    @staticmethod
    def _make_socket(root: Path):
        channel = socket.socket(socket.AF_UNIX)
        channel.bind(str(root / "entry"))
        return channel.close

    @staticmethod
    def _make_hardlink(root: Path):
        source = root / "source"
        source.write_bytes(b"do-not-read")
        os.link(source, root / "entry")
        return None

    def test_invalid_utf8_name_and_exact_bounds_select_closed_failures(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                child = os.open(
                    b"bad-\xff",
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
                    0o600,
                    dir_fd=fd,
                )
                os.write(child, b"abc")
                os.close(child)
            finally:
                os.close(fd)
            value = self._observe(root)
            self.assertEqual(value["snapshot_disposition"], "invalid_utf8_path")
            self.assertEqual(value["first_offending_object_kind"], "regular")
            self.assertEqual(value["regular_content_byte_count"], 3)

        for kind in ("entry", "content", "path", "depth"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                if kind == "entry":
                    for index in range(129):
                        (root / f"f-{index:03d}").write_bytes(b"")
                elif kind == "content":
                    (root / "large").write_bytes(b"x" * 786_433)
                elif kind == "path":
                    # Linux NAME_MAX is 255.  A 255-byte component under a
                    # one-byte parent makes the relative path exceed 255.
                    parent = root / "p"
                    parent.mkdir()
                    (parent / ("x" * 255)).write_bytes(b"")
                else:
                    parent = root
                    for _ in range(33):
                        parent = parent / "d"
                        parent.mkdir()
                value = self._observe(root)
                expected = {
                    "entry": "entry_limit_exceeded",
                    "content": "content_limit_exceeded",
                    "path": "path_limit_exceeded",
                    "depth": "depth_limit_exceeded",
                }[kind]
                self.assertEqual(value["snapshot_disposition"], expected)

    def test_a_b_reject_impossible_failure_journal_aggregates(self) -> None:
        impossible = self._observation_with_state(
            "path_limit_exceeded",
            b"a",
        )
        impossible["maximum_path_bytes"] = 0
        for validator in (
            workspace_observation_v2.validate_workspace_observation,
            workspace_observation_b_v2.validate_workspace_observation,
        ):
            with self.subTest(validator=validator.__module__):
                with self.assertRaises(ValueError):
                    validator(impossible)

    def test_a_b_reject_semantically_impossible_object_states(self) -> None:
        complete_with_symlink = self._observation_with_state(
            "unsafe_object",
            b"link",
            object_kind="symlink",
        )
        complete_with_symlink.update(
            {
                "snapshot_disposition": "complete",
                "failure_reason_code": None,
                "first_offending_path_sha256": None,
                "first_offending_object_kind": None,
            }
        )
        complete_domain = {
            "snapshot_disposition": "complete",
            "entry_count": complete_with_symlink["entry_count"],
            "regular_content_byte_count": complete_with_symlink[
                "regular_content_byte_count"
            ],
            "entries": complete_with_symlink["entries"],
        }
        complete_with_symlink["workspace_observation_sha256"] = (
            "sha256:" + hashlib.sha256(canonical_bytes(complete_domain)).hexdigest()
        )
        unsafe_regular = self._observation_with_state(
            "unsafe_object",
            b"regular",
            object_kind="regular",
        )
        unstable_bad_digest = self._observation_with_state(
            "unstable",
            b"raced",
        )
        unstable_bad_digest["first_offending_path_sha256"] = (
            "sha256:" + "z" * 64
        )
        complete_invalid_utf8 = copy.deepcopy(complete_with_symlink)
        invalid_entry = complete_invalid_utf8["entries"][0]
        invalid_entry["object_kind"] = "regular"
        invalid_entry["byte_count"] = 0
        invalid_entry["relative_path_bytes_base64"] = base64.b64encode(
            b"\xff"
        ).decode("ascii")
        invalid_domain = {
            "snapshot_disposition": "complete",
            "entry_count": 1,
            "regular_content_byte_count": 0,
            "entries": complete_invalid_utf8["entries"],
        }
        complete_invalid_utf8.update(
            {
                "entry_count": 1,
                "regular_content_byte_count": 0,
                "maximum_depth": 1,
                "maximum_path_bytes": 1,
                "workspace_observation_sha256": "sha256:"
                + hashlib.sha256(canonical_bytes(invalid_domain)).hexdigest(),
            }
        )
        unsafe_before_path = self._observation_with_state(
            "path_limit_exceeded",
            b"b" * 256,
        )
        unsafe_before_path["entries"].insert(
            0,
            {
                "relative_path_bytes_base64": base64.b64encode(b"a").decode(
                    "ascii"
                ),
                "object_kind": "symlink",
                "mode": 0o777,
                "uid": 0,
                "gid": 0,
                "nlink": 1,
            },
        )
        unsafe_before_path["entry_count"] = 2
        unsafe_domain = {
            "snapshot_disposition": "path_limit_exceeded",
            "entry_count": 2,
            "regular_content_byte_count": 0,
            "entries": unsafe_before_path["entries"],
        }
        unsafe_before_path["workspace_observation_sha256"] = (
            "sha256:" + hashlib.sha256(canonical_bytes(unsafe_domain)).hexdigest()
        )
        for name, impossible in (
            ("complete_with_symlink", complete_with_symlink),
            ("complete_invalid_utf8", complete_invalid_utf8),
            ("unsafe_regular", unsafe_regular),
            ("unsafe_before_path", unsafe_before_path),
            ("empty_path", self._observation_with_state("unstable", b"")),
            ("unstable_bad_digest", unstable_bad_digest),
        ):
            for validator in (
                workspace_observation_v2.validate_workspace_observation,
                workspace_observation_b_v2.validate_workspace_observation,
            ):
                with self.subTest(name=name, validator=validator.__module__):
                    with self.assertRaises(ValueError):
                        validator(impossible)

    def test_snapshot_source_reason_matrix_preserves_exact_mapping(self) -> None:
        complete = self._observation_with_state(
            "path_limit_exceeded",
            b"x" * 256,
        )
        # The pre-Snapshot observation supplied to the converter is complete;
        # the independently repeated observation carries the source condition.
        complete = {
            **complete,
            "snapshot_disposition": "complete",
            "failure_reason_code": None,
            "first_offending_path_sha256": None,
            "first_offending_object_kind": None,
            "maximum_path_bytes": 0,
            "maximum_depth": 0,
            "entries": [],
            "entry_count": 0,
        }
        complete_domain = {
            "snapshot_disposition": "complete",
            "entry_count": 0,
            "regular_content_byte_count": 0,
            "entries": [],
        }
        complete["regular_content_byte_count"] = 0
        complete["workspace_observation_sha256"] = "sha256:" + hashlib.sha256(
            canonical_bytes(complete_domain)
        ).hexdigest()
        with tempfile.TemporaryDirectory() as temporary:
            depth_root = Path(temporary)
            parent = depth_root
            for _ in range(33):
                parent = parent / "d"
                parent.mkdir()
            depth_observation = self._observe(depth_root)
        repeated_by_reason = {
            "source_name_not_utf8": self._observation_with_state(
                "invalid_utf8_path", b"\xff"
            ),
            "source_link_count_invalid": self._observation_with_state(
                "unsafe_object", b"hard", object_kind="hardlink"
            ),
            "source_mount_crossing": self._observation_with_state(
                "unsafe_object", b"mount", object_kind="mount_escape"
            ),
            "unsupported_source_entry": self._observation_with_state(
                "unsafe_object", b"pipe", object_kind="fifo"
            ),
            "snapshot_depth_exceeded": depth_observation,
            "snapshot_entry_count_exceeded": self._observation_with_state(
                "entry_limit_exceeded", b"unused", entry_count=129
            ),
            "snapshot_file_count_exceeded": self._observation_with_state(
                "entry_limit_exceeded", b"unused", entry_count=129
            ),
            "snapshot_single_file_exceeded": self._observation_with_state(
                "content_limit_exceeded",
                b"large",
                byte_count=786_433,
            ),
            "snapshot_total_bytes_exceeded": self._observation_with_state(
                "content_limit_exceeded",
                b"large",
                byte_count=786_433,
            ),
        }
        for reason, repeated in repeated_by_reason.items():
            with self.subTest(reason=reason):
                converted = (
                    workspace_observation_v2
                    .source_snapshot_failure_observation(
                        complete,
                        reason_code=reason,
                        repeated_observation=repeated,
                        offending_path="ignored",
                        object_kind="other",
                    )
                )
                self.assertEqual(
                    converted["snapshot_disposition"],
                    repeated["snapshot_disposition"],
                )

    def test_candidate_result_capture_union(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                missing = workspace_observation_v2.capture_candidate_result(fd)
                self.assertEqual(missing.record, {
                    "availability": "missing",
                    "source": "broker_workspace_file",
                })
                self.assertIsNone(missing.content)
                (root / "candidate-result.json").write_bytes(b"{}")
                available = workspace_observation_v2.capture_candidate_result(fd)
                self.assertEqual(available.record["availability"], "available")
                self.assertEqual(available.content, b"{}")
                os.unlink(root / "candidate-result.json")
                os.mkdir(root / "candidate-result.json")
                unsafe = workspace_observation_v2.capture_candidate_result(fd)
                self.assertEqual(unsafe.record["availability"], "unsafe")
                self.assertEqual(unsafe.record["object_kind"], "directory")
                self.assertIsNone(unsafe.content)
            finally:
                os.close(fd)


if __name__ == "__main__":
    unittest.main()
