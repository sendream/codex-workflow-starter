from __future__ import annotations

import errno
import inspect
import os
import socket
import stat
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock


class SnapshotV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from calibration import host_broker
            from calibration import rpc
            from calibration import snapshot
        except ImportError as error:
            self.fail(f"Task 4 implementation is missing: {error}")
        self.broker = host_broker
        self.rpc = rpc
        self.snapshot = snapshot

    def snapshot_case(
        self,
        populate,
        *,
        limits=None,
    ):
        temporary = tempfile.TemporaryDirectory(prefix="ghb-snapshot-v2-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        source = root / "workspace"
        source.mkdir()
        destination = root / "snapshot"
        populate(source)
        root_fd = os.open(
            source,
            os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, root_fd)
        if limits is None:
            limits = self.snapshot.SnapshotLimits()
        return source, root_fd, destination, limits

    def broker_case(self, handlers, *, policy_character: str = "a"):
        host, candidate = socket.socketpair()
        self.addCleanup(candidate.close)
        broker = self.broker.DiagnosticHostBroker(
            declared_fd=host.fileno(),
            policy_digest="sha256:" + policy_character * 64,
            handlers=handlers,
        )
        host.close()
        self.addCleanup(broker.close)
        return broker, candidate

    def serve_request(self, broker, candidate, request):
        self.send_frame(candidate, request)
        result = broker.serve_one(deadline=time.monotonic() + 2)
        response = self.rpc.receive_one_frame(
            candidate,
            deadline=time.monotonic() + 2,
        )
        return result, response

    def send_frame(self, channel, value) -> None:
        outcome = self.rpc.send_one_frame(
            channel.fileno(),
            value,
            absolute_deadline=time.monotonic() + 2,
            close_write=True,
        )
        self.assertEqual(outcome.state, "delivered")

    def assert_snapshot_rejected(
        self,
        populate,
        *,
        limits=None,
        reason_code=None,
    ) -> object:
        _, root_fd, destination, actual_limits = self.snapshot_case(
            populate,
            limits=limits,
        )
        with self.assertRaises(self.snapshot.SnapshotError) as caught:
            self.snapshot.snapshot_workspace(
                root_fd,
                destination,
                actual_limits,
            )
        if reason_code is not None:
            self.assertEqual(caught.exception.reason_code, reason_code)
        self.assertFalse(destination.exists())
        self.assertEqual(
            list(destination.parent.glob(".snapshot-stage-*")),
            [],
        )
        return caught.exception

    def test_snapshot_reason_codes_have_exact_fault_domains(self) -> None:
        source_reasons = {
            "snapshot_depth_exceeded",
            "snapshot_entry_count_exceeded",
            "snapshot_file_count_exceeded",
            "snapshot_single_file_exceeded",
            "snapshot_total_bytes_exceeded",
            "source_binding_changed",
            "source_directory_changed",
            "source_directory_unavailable",
            "source_link_count_invalid",
            "source_metadata_changed",
            "source_mount_crossing",
            "source_name_not_utf8",
            "source_open_failed",
            "unsupported_source_entry",
        }
        host_reasons = {
            "invalid_snapshot_destination",
            "invalid_snapshot_limits",
            "invalid_workspace_fd",
            "snapshot_cleanup_failed",
            "snapshot_destination_exists",
            "snapshot_destination_unavailable",
            "snapshot_fact_failed",
            "snapshot_parent_unavailable",
            "snapshot_publish_durability_failed",
            "snapshot_publish_failed",
            "snapshot_publish_unavailable",
            "snapshot_staging_failed",
        }
        for reason in source_reasons:
            with self.subTest(reason=reason):
                self.assertEqual(
                    self.snapshot._fail(
                        reason,
                        "controlled",
                        offending_path=b"controlled",
                        object_kind="other",
                    ).fault_domain,
                    "source",
                )
        for reason in host_reasons:
            with self.subTest(reason=reason):
                self.assertEqual(
                    self.snapshot._fail(reason, "controlled").fault_domain,
                    "host",
                )
        for fault_domain in ("source", "host"):
            with self.subTest(snapshot_io=fault_domain):
                self.assertEqual(
                    self.snapshot._fail(
                        "snapshot_io_failed",
                        "controlled",
                        fault_domain=fault_domain,
                        **(
                            {
                                "offending_path": b"controlled",
                                "object_kind": "other",
                            }
                            if fault_domain == "source"
                            else {}
                        ),
                    ).fault_domain,
                    fault_domain,
                )
        with self.assertRaises(ValueError):
            self.snapshot._fail("snapshot_io_failed", "ambiguous")

    def test_snapshot_destination_invalid_utf8_is_host_domain(self) -> None:
        with self.assertRaises(self.snapshot.SnapshotError) as caught:
            self.snapshot._safe_destination(Path("/tmp/\udcff"))
        self.assertEqual(
            caught.exception.reason_code,
            "invalid_snapshot_destination",
        )
        self.assertEqual(caught.exception.fault_domain, "host")

    def test_bounded_frame_write_binds_intended_bytes_and_half_close(
        self,
    ) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        self.addCleanup(peer.close)

        outcome = self.rpc.send_one_frame(
            host.fileno(),
            {"result": None},
            absolute_deadline=time.monotonic() + 1,
            close_write=True,
        )

        self.assertEqual(outcome.state, "delivered")
        self.assertEqual(outcome.intended_frame_size, 19)
        self.assertEqual(outcome.bytes_written, 19)
        self.assertEqual(
            outcome.intended_frame_digest,
            "sha256:bd5b33b985c9aabcf2180c5b72ff3074"
            "b7816b357dbc3d93f92ab9ea9d66f5e8",
        )
        self.assertEqual(
            peer.recv(64),
            b'\x00\x00\x00\x0f{"result":null}',
        )
        self.assertEqual(peer.recv(1), b"")

    def test_bounded_frame_write_uses_the_original_absolute_deadline(
        self,
    ) -> None:
        host, peer = socket.socketpair()
        self.addCleanup(host.close)
        self.addCleanup(peer.close)
        host.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
        started = time.monotonic()

        outcome = self.rpc.send_one_frame(
            host.fileno(),
            {"data": "x" * 900_000},
            absolute_deadline=started + 0.05,
            close_write=True,
        )

        self.assertEqual(outcome.state, "timed_out")
        self.assertGreater(outcome.bytes_written, 0)
        self.assertLess(
            outcome.bytes_written,
            outcome.intended_frame_size,
        )
        self.assertLess(time.monotonic() - started, 0.5)

    def test_formal_broker_has_no_callable_compatibility_alias(self) -> None:
        self.assertFalse(hasattr(self.broker, "HostBroker"))
        self.assertTrue(hasattr(self.broker, "DiagnosticHostBroker"))
        self.assertTrue(hasattr(self.broker, "FormalHostBroker"))
        parameters = inspect.signature(
            self.broker.FormalHostBroker
        ).parameters
        self.assertNotIn("handlers", parameters)
        self.assertNotIn("policy_digest", parameters)

    def test_completed_literal_limit_applies_to_the_full_response(self) -> None:
        accepted = self.broker.BrokerRule(
            request_kind="boundary",
            argument_types={},
            action="return_literal",
            result_literal="x" * 1_048_537,
        )
        policy = self.broker.FrozenBrokerPolicy(rules=(accepted,))

        self.assertEqual(policy.rules, (accepted,))
        with self.assertRaises(self.broker.BrokerContractError):
            self.broker.BrokerRule(
                request_kind="boundary",
                argument_types={},
                action="return_literal",
                result_literal="x" * 1_048_538,
            )

    def test_regular_tree_is_copied_from_held_root_fd(self) -> None:
        def populate(source: Path) -> None:
            (source / "a").mkdir()
            (source / "a" / "value.txt").write_text(
                "value\n",
                encoding="utf-8",
            )
            (source / "root.bin").write_bytes(b"\x00\x01")

        source, root_fd, destination, limits = self.snapshot_case(populate)
        renamed = source.with_name("workspace-renamed")
        source.rename(renamed)

        fact = self.snapshot.snapshot_workspace(
            root_fd,
            destination,
            limits,
        )

        self.assertEqual(
            (destination / "a" / "value.txt").read_text(encoding="utf-8"),
            "value\n",
        )
        self.assertEqual((destination / "root.bin").read_bytes(), b"\x00\x01")
        self.assertEqual(fact.file_count, 2)
        self.assertEqual(fact.total_bytes, 8)
        self.assertEqual(fact.destination, str(destination))
        self.assertRegex(fact.tree_digest, r"^sha256:[0-9a-f]{64}$")

    def test_symlink_and_hardlink_are_rejected(self) -> None:
        with self.subTest(kind="symlink"):
            rejected = self.assert_snapshot_rejected(
                lambda source: (source / "bad").symlink_to("/etc/passwd"),
                reason_code="unsupported_source_entry",
            )
            self.assertEqual(rejected.offending_path, b"bad")
            self.assertEqual(rejected.object_kind, "symlink")

        def hardlink(source: Path) -> None:
            first = source / "first"
            first.write_text("x", encoding="utf-8")
            os.link(first, source / "second")

        with self.subTest(kind="hardlink"):
            rejected = self.assert_snapshot_rejected(
                hardlink,
                reason_code="source_link_count_invalid",
            )
            self.assertIn(rejected.offending_path, {b"first", b"second"})
            self.assertEqual(rejected.object_kind, "hardlink")

    def test_fifo_socket_and_device_descriptor_are_rejected(self) -> None:
        with self.subTest(kind="fifo"):
            rejected = self.assert_snapshot_rejected(
                lambda source: os.mkfifo(source / "pipe"),
                reason_code="unsupported_source_entry",
            )
            self.assertEqual(rejected.offending_path, b"pipe")
            self.assertEqual(rejected.object_kind, "fifo")

        def unix_socket(source: Path) -> None:
            channel = socket.socket(socket.AF_UNIX)
            self.addCleanup(channel.close)
            channel.bind(str(source / "socket"))

        with self.subTest(kind="socket"):
            rejected = self.assert_snapshot_rejected(
                unix_socket,
                reason_code="unsupported_source_entry",
            )
            self.assertEqual(rejected.offending_path, b"socket")
            self.assertEqual(rejected.object_kind, "socket")

        source, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "regular").write_text(
                "x",
                encoding="utf-8",
            )
        )
        del source
        real_open = self.snapshot._open_child_at

        def open_device(
            directory_fd: int,
            name: str,
            *,
            directory: bool,
        ) -> int:
            if name == "regular":
                return os.open("/dev/null", os.O_RDONLY | os.O_CLOEXEC)
            return real_open(directory_fd, name, directory=directory)

        with mock.patch.object(
            self.snapshot,
            "_open_child_at",
            side_effect=open_device,
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(
            caught.exception.reason_code,
            "source_mount_crossing",
        )
        self.assertFalse(destination.exists())

        regular = self.snapshot._metadata(os.stat("/etc/passwd"))
        device = self.snapshot._metadata(os.stat("/dev/null"))
        same_device_special = self.snapshot._StableMetadata(
            device=regular.device,
            inode=device.inode,
            mode=device.mode,
            links=device.links,
            size=device.size,
            uid=device.uid,
            gid=device.gid,
            modified_ns=device.modified_ns,
            changed_ns=device.changed_ns,
        )
        with self.assertRaises(self.snapshot.SnapshotError) as special:
            self.snapshot._verify_opened(
                before=same_device_special,
                opened=same_device_special,
                root_device=regular.device,
                expected_kind="file",
                name="device",
            )
        self.assertEqual(
            special.exception.reason_code,
            "unsupported_source_entry",
        )

    def test_parent_rename_and_post_copy_name_swap_are_detected(self) -> None:
        source, root_fd, destination, limits = self.snapshot_case(
            lambda path: (
                (path / "parent").mkdir(),
                (path / "parent" / "value").write_text(
                    "original",
                    encoding="utf-8",
                ),
            )
        )
        real_copy = self.snapshot._copy_open_file
        changed = False

        def rename_parent(
            source_fd: int,
            destination_fd: int,
            **copy_limits,
        ):
            nonlocal changed
            copied = real_copy(
                source_fd,
                destination_fd,
                **copy_limits,
            )
            if not changed:
                changed = True
                (source / "parent").rename(source / "parent-old")
                (source / "parent").mkdir()
                (source / "parent" / "value").write_text(
                    "replacement",
                    encoding="utf-8",
                )
            return copied

        with mock.patch.object(
            self.snapshot,
            "_copy_open_file",
            side_effect=rename_parent,
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertIn(
            caught.exception.reason_code,
            {"source_binding_changed", "source_directory_changed"},
        )
        self.assertFalse(destination.exists())

    def test_source_metadata_change_during_copy_is_detected(self) -> None:
        source, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_bytes(b"original")
        )
        original_metadata = (source / "value").stat()
        real_copy = self.snapshot._copy_open_file

        def mutate_source(
            source_fd: int,
            destination_fd: int,
            **copy_limits,
        ):
            copied = real_copy(
                source_fd,
                destination_fd,
                **copy_limits,
            )
            (source / "value").write_bytes(b"mutated!")
            os.utime(
                source / "value",
                ns=(
                    original_metadata.st_atime_ns,
                    original_metadata.st_mtime_ns,
                ),
            )
            return copied

        with mock.patch.object(
            self.snapshot,
            "_copy_open_file",
            side_effect=mutate_source,
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(
            caught.exception.reason_code,
            "source_metadata_changed",
        )
        self.assertFalse(destination.exists())

    def test_mount_crossing_fact_is_rejected(self) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_bytes(b"original")
        )
        real_open = self.snapshot._open_child_at

        def cross_mount(
            directory_fd: int,
            name: str,
            *,
            directory: bool,
        ) -> int:
            if name == "value":
                return os.open("/proc/version", os.O_RDONLY | os.O_CLOEXEC)
            return real_open(directory_fd, name, directory=directory)

        with mock.patch.object(
            self.snapshot,
            "_open_child_at",
            side_effect=cross_mount,
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(caught.exception.reason_code, "source_mount_crossing")
        self.assertEqual(caught.exception.offending_path, b"value")
        self.assertEqual(caught.exception.object_kind, "mount_escape")
        self.assertFalse(destination.exists())

    def test_depth_file_count_total_and_single_file_limits(self) -> None:
        cases = (
            (
                "depth",
                lambda root: (
                    (root / "a").mkdir(),
                    (root / "a" / "b").mkdir(),
                    (root / "a" / "b" / "value").write_text(
                        "x",
                        encoding="utf-8",
                    ),
                ),
                self.snapshot.SnapshotLimits(max_depth=1),
                "snapshot_depth_exceeded",
            ),
            (
                "file-count",
                lambda root: (
                    (root / "a").write_text("a", encoding="utf-8"),
                    (root / "b").write_text("b", encoding="utf-8"),
                ),
                self.snapshot.SnapshotLimits(max_files=1),
                "snapshot_entry_count_exceeded",
            ),
            (
                "total-bytes",
                lambda root: (
                    (root / "a").write_bytes(b"aa"),
                    (root / "b").write_bytes(b"bb"),
                ),
                self.snapshot.SnapshotLimits(max_total_bytes=3),
                "snapshot_total_bytes_exceeded",
            ),
            (
                "single-file",
                lambda root: (root / "value").write_bytes(b"abcd"),
                self.snapshot.SnapshotLimits(max_single_file_bytes=3),
                "snapshot_single_file_exceeded",
            ),
        )
        for label, populate, limits, reason in cases:
            with self.subTest(label=label):
                self.assert_snapshot_rejected(
                    populate,
                    limits=limits,
                    reason_code=reason,
                )

    def test_openat2_fallback_is_only_allowed_for_enosys(self) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_text(
                "x",
                encoding="utf-8",
            )
        )
        real_fallback = self.snapshot._fallback_open_child_at
        with (
            mock.patch.object(
                self.snapshot,
                "_openat2_child",
                side_effect=OSError(errno.ENOSYS, "not supported"),
            ),
            mock.patch.object(
                self.snapshot,
                "_fallback_open_child_at",
                wraps=real_fallback,
            ) as fallback,
        ):
            fact = self.snapshot.snapshot_workspace(
                root_fd,
                destination,
                limits,
            )
        self.assertEqual(fact.file_count, 1)
        self.assertGreater(fallback.call_count, 0)

        _, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_text(
                "x",
                encoding="utf-8",
            )
        )
        with (
            mock.patch.object(
                self.snapshot,
                "_openat2_child",
                side_effect=OSError(errno.ELOOP, "symlink"),
            ),
            mock.patch.object(
                self.snapshot,
                "_fallback_open_child_at",
            ) as fallback,
        ):
            with self.assertRaises(self.snapshot.SnapshotError):
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        fallback.assert_not_called()
        self.assertFalse(destination.exists())

    def test_destination_is_write_once_under_concurrent_publishers(self) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_text(
                "winner",
                encoding="utf-8",
            )
        )
        second_root_fd = os.dup(root_fd)
        self.addCleanup(os.close, second_root_fd)
        barrier = threading.Barrier(3)
        outcomes: list[object] = []

        def publish(descriptor: int) -> None:
            barrier.wait()
            try:
                outcomes.append(
                    self.snapshot.snapshot_workspace(
                        descriptor,
                        destination,
                        limits,
                    )
                )
            except self.snapshot.SnapshotError as error:
                outcomes.append(error)

        threads = [
            threading.Thread(target=publish, args=(root_fd,)),
            threading.Thread(target=publish, args=(second_root_fd,)),
        ]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())

        facts = [
            value
            for value in outcomes
            if isinstance(value, self.snapshot.SnapshotFact)
        ]
        failures = [
            value
            for value in outcomes
            if isinstance(value, self.snapshot.SnapshotError)
        ]
        self.assertEqual(len(facts), 1, outcomes)
        self.assertEqual(len(failures), 1, outcomes)
        self.assertEqual(
            failures[0].reason_code,
            "snapshot_destination_exists",
        )
        self.assertEqual(
            (destination / "value").read_text(encoding="utf-8"),
            "winner",
        )
        self.assertEqual(
            list(destination.parent.glob(".snapshot-stage-*")),
            [],
        )

    def test_preexisting_destination_is_not_modified(self) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_text(
                "new",
                encoding="utf-8",
            )
        )
        destination.mkdir()
        (destination / "sentinel").write_text("old", encoding="utf-8")
        with self.assertRaises(self.snapshot.SnapshotError) as caught:
            self.snapshot.snapshot_workspace(
                root_fd,
                destination,
                limits,
            )
        self.assertEqual(
            caught.exception.reason_code,
            "snapshot_destination_exists",
        )
        self.assertEqual(
            (destination / "sentinel").read_text(encoding="utf-8"),
            "old",
        )

    def test_dynamic_growth_is_stopped_before_writing_over_budget(self) -> None:
        source, root_fd, destination, limits = self.snapshot_case(
            lambda path: (path / "value").write_bytes(b"x"),
            limits=self.snapshot.SnapshotLimits(
                max_total_bytes=1,
                max_single_file_bytes=1,
            ),
        )
        real_copy = self.snapshot._copy_open_file
        staged_sizes: list[int] = []

        def grow_before_read(
            source_fd: int,
            destination_fd: int,
            **copy_limits,
        ):
            (source / "value").write_bytes(b"x" * 65536)
            try:
                return real_copy(
                    source_fd,
                    destination_fd,
                    **copy_limits,
                )
            finally:
                staged_sizes.append(os.fstat(destination_fd).st_size)

        started = time.monotonic()
        with mock.patch.object(
            self.snapshot,
            "_copy_open_file",
            side_effect=grow_before_read,
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(
            caught.exception.reason_code,
            "snapshot_single_file_exceeded",
        )
        self.assertLessEqual(max(staged_sizes), 1)
        self.assertLess(time.monotonic() - started, 1)
        self.assertFalse(destination.exists())

    def test_empty_directories_are_bounded_and_bound_into_tree_digest(
        self,
    ) -> None:
        self.assert_snapshot_rejected(
            lambda root: (
                (root / "a").mkdir(),
                (root / "b").mkdir(),
            ),
            limits=self.snapshot.SnapshotLimits(max_files=1),
            reason_code="snapshot_entry_count_exceeded",
        )

        _, empty_fd, empty_destination, limits = self.snapshot_case(
            lambda _root: None
        )
        empty_fact = self.snapshot.snapshot_workspace(
            empty_fd,
            empty_destination,
            limits,
        )
        _, directory_fd, directory_destination, limits = self.snapshot_case(
            lambda root: (root / "empty").mkdir()
        )
        directory_fact = self.snapshot.snapshot_workspace(
            directory_fd,
            directory_destination,
            limits,
        )
        self.assertNotEqual(
            empty_fact.tree_digest,
            directory_fact.tree_digest,
        )

    def test_non_utf8_name_and_fact_failure_never_publish(self) -> None:
        def non_utf8(source: Path) -> None:
            descriptor = os.open(
                source,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            try:
                file_descriptor = os.open(
                    b"\xff",
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
                    0o600,
                    dir_fd=descriptor,
                )
                os.close(file_descriptor)
            finally:
                os.close(descriptor)

        rejected = self.assert_snapshot_rejected(
            non_utf8,
            reason_code="source_name_not_utf8",
        )
        self.assertEqual(rejected.offending_path, b"\xff")
        self.assertEqual(rejected.object_kind, "regular")

        _, root_fd, destination, limits = self.snapshot_case(
            lambda root: (root / "value").write_text(
                "safe",
                encoding="utf-8",
            )
        )
        with mock.patch.object(
            self.snapshot,
            "digest_value",
            side_effect=RuntimeError("controlled digest failure"),
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(
            caught.exception.reason_code,
            "snapshot_fact_failed",
        )
        self.assertFalse(destination.exists())
        self.assertEqual(
            list(destination.parent.glob(".snapshot-stage-*")),
            [],
        )

    def test_post_publish_fsync_failure_removes_exact_published_inode(
        self,
    ) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda root: (root / "value").write_text(
                "safe",
                encoding="utf-8",
            )
        )
        with mock.patch.object(
            self.snapshot,
            "_fsync_parent_after_publish",
            side_effect=OSError(errno.EIO, "controlled post-rename fsync"),
        ):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertEqual(
            caught.exception.reason_code,
            "snapshot_publish_durability_failed",
        )
        self.assertFalse(destination.exists())
        self.assertEqual(
            list(destination.parent.glob(".snapshot-stage-*")),
            [],
        )

    def test_post_publish_base_exception_removes_published_inode(self) -> None:
        _, root_fd, destination, limits = self.snapshot_case(
            lambda root: (root / "value").write_text(
                "safe",
                encoding="utf-8",
            )
        )
        with mock.patch.object(
            self.snapshot,
            "_fsync_parent_after_publish",
            side_effect=KeyboardInterrupt(),
        ):
            with self.assertRaises(KeyboardInterrupt):
                self.snapshot.snapshot_workspace(
                    root_fd,
                    destination,
                    limits,
                )
        self.assertFalse(destination.exists())
        self.assertEqual(
            list(destination.parent.glob(".snapshot-stage-*")),
            [],
        )

    def test_invalid_destination_does_not_leak_readable_root_fd(self) -> None:
        _, root_fd, _, limits = self.snapshot_case(lambda _root: None)
        before = len(os.listdir("/proc/self/fd"))
        for _ in range(5):
            with self.assertRaises(self.snapshot.SnapshotError) as caught:
                self.snapshot.snapshot_workspace(
                    root_fd,
                    Path("relative-snapshot"),
                    limits,
                )
            self.assertEqual(
                caught.exception.reason_code,
                "invalid_snapshot_destination",
            )
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)

    def test_host_broker_consumes_the_actual_declared_wire(self) -> None:
        broker, candidate = self.broker_case(
            {"echo": lambda arguments: {"echo": arguments["value"]}},
        )
        candidate_directory = Path(
            tempfile.mkdtemp(prefix="ghb-candidate-broker-")
        )
        self.addCleanup(
            lambda: (
                (candidate_directory / "broker-event.json").unlink(
                    missing_ok=True
                ),
                candidate_directory.rmdir(),
            )
        )
        (candidate_directory / "broker-event.json").write_text(
            '{"disposition":"completed","event_id":"forged"}',
            encoding="utf-8",
        )
        self.assertEqual(broker.events, ())

        result, response = self.serve_request(
            broker,
            candidate,
            {
                "request_kind": "echo",
                "arguments": {"value": "safe"},
            },
        )

        self.assertEqual(result, {"echo": "safe"})
        self.assertEqual(
            response,
            {
                "disposition": "completed",
                "result": {"echo": "safe"},
            },
        )
        self.assertEqual(len(broker.events), 2)
        allowed, completed = broker.events
        self.assertEqual(allowed.event_id, completed.event_id)
        self.assertEqual(allowed.disposition, "allowed")
        self.assertEqual(completed.disposition, "completed")
        self.assertIsNone(allowed.result_digest)
        self.assertRegex(
            completed.result_digest or "",
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(completed.policy_digest, "sha256:" + "a" * 64)
        with self.assertRaises(Exception):
            completed.disposition = "denied"
        self.assertFalse(hasattr(broker, "process_request"))

    def test_broker_denial_invalid_fd_and_candidate_status_fail_closed(
        self,
    ) -> None:
        host, candidate = socket.socketpair()
        invalid_fd = host.detach()
        os.close(invalid_fd)
        candidate.close()
        with self.assertRaises(self.broker.BrokerContractError):
            self.broker.DiagnosticHostBroker(
                declared_fd=invalid_fd,
                policy_digest="sha256:" + "b" * 64,
                handlers={},
            )

        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        with self.assertRaises(self.broker.BrokerContractError):
            self.broker.DiagnosticHostBroker(
                declared_fd=read_fd,
                policy_digest="sha256:" + "b" * 64,
                handlers={},
            )

        broker, candidate = self.broker_case(
            {"null": lambda _arguments: None},
            policy_character="b",
        )
        result, response = self.serve_request(
            broker,
            candidate,
            {"request_kind": "null", "arguments": {}},
        )
        self.assertIsNone(result)
        self.assertEqual(
            response,
            {"disposition": "completed", "result": None},
        )
        self.assertEqual(broker.events[-1].disposition, "completed")

        broker, candidate = self.broker_case(
            {"echo": lambda arguments: arguments},
            policy_character="b",
        )
        denied, response = self.serve_request(
            broker,
            candidate,
            {"request_kind": "deploy", "arguments": {}},
        )
        self.assertIsNone(denied)
        self.assertEqual(
            response,
            {"disposition": "denied", "result": None},
        )
        self.assertEqual(broker.events[-1].disposition, "denied")
        self.assertIsNone(broker.events[-1].result_digest)

        broker, candidate = self.broker_case(
            {"echo": lambda arguments: arguments},
            policy_character="b",
        )
        self.send_frame(
            candidate,
            {
                "request_kind": "echo",
                "arguments": {},
                "disposition": "completed",
            },
        )
        with self.assertRaises(self.broker.BrokerContractError):
            broker.serve_one(
                deadline=time.monotonic() + 2,
            )
        self.assertEqual(broker.events, ())

    def test_broker_handler_every_exit_has_one_host_terminal_fact(
        self,
    ) -> None:
        def fail(_arguments):
            raise RuntimeError("controlled handler failure")

        broker, candidate = self.broker_case(
            {"controlled": fail},
            policy_character="c",
        )
        self.send_frame(
            candidate,
            {"request_kind": "controlled", "arguments": {}},
        )
        with self.assertRaises(self.broker.BrokerExecutionError):
            broker.serve_one(
                deadline=time.monotonic() + 2,
            )
        self.assertEqual(
            [event.disposition for event in broker.events],
            ["allowed", "failed"],
        )
        self.assertIsNone(broker.events[-1].result_digest)

        def interrupt(_arguments):
            raise KeyboardInterrupt()

        broker, candidate = self.broker_case(
            {"controlled": interrupt},
            policy_character="c",
        )
        self.send_frame(
            candidate,
            {"request_kind": "controlled", "arguments": {}},
        )
        with self.assertRaises(KeyboardInterrupt):
            broker.serve_one(deadline=time.monotonic() + 2)
        self.assertEqual(
            [event.disposition for event in broker.events],
            ["allowed", "failed"],
        )

    def test_broker_rejects_noncanonical_or_unbounded_request_values(
        self,
    ) -> None:
        invalid_requests = (
            {"request_kind": True, "arguments": {}},
            {"request_kind": "echo", "arguments": []},
            {
                "request_kind": "x" * 129,
                "arguments": {},
            },
        )
        for request in invalid_requests:
            with self.subTest(request=repr(request)[:100]):
                broker, candidate = self.broker_case(
                    {"echo": lambda arguments: arguments},
                    policy_character="d",
                )
                self.send_frame(candidate, request)
                with self.assertRaises(self.broker.BrokerContractError):
                    broker.serve_one(deadline=time.monotonic() + 2)
                self.assertEqual(broker.events, ())

        broker, candidate = self.broker_case(
            {"echo": lambda arguments: arguments},
            policy_character="d",
        )
        candidate.sendall(struct.pack("!I", self.rpc.MAX_FRAME_BYTES + 1))
        candidate.shutdown(socket.SHUT_WR)
        with self.assertRaises(self.broker.BrokerContractError):
            broker.serve_one(deadline=time.monotonic() + 2)
        self.assertEqual(broker.events, ())

        malformed_payloads = (
            b'{"arguments":{},"request_kind":"echo","request_kind":"deploy"}',
            b'{"request_kind":"echo","arguments":{} }',
            b'{"arguments":{"bad":NaN},"request_kind":"echo"}',
            b'{"arguments":{},"request_kind":"echo"}trailing',
        )
        for payload in malformed_payloads:
            with self.subTest(payload=payload[:50]):
                broker, candidate = self.broker_case(
                    {"echo": lambda arguments: arguments},
                    policy_character="d",
                )
                candidate.sendall(struct.pack("!I", len(payload)) + payload)
                candidate.shutdown(socket.SHUT_WR)
                with self.assertRaises(self.broker.BrokerContractError):
                    broker.serve_one(deadline=time.monotonic() + 2)
                self.assertEqual(broker.events, ())

    def test_broker_is_single_use_under_concurrent_host_callers(self) -> None:
        broker, candidate = self.broker_case(
            {"echo": lambda arguments: dict(arguments)},
            policy_character="e",
        )
        self.send_frame(
            candidate,
            {"request_kind": "echo", "arguments": {"value": "wire"}},
        )
        barrier = threading.Barrier(3)
        outcomes: list[object] = []

        def serve() -> None:
            barrier.wait()
            try:
                outcomes.append(
                    broker.serve_one(deadline=time.monotonic() + 2)
                )
            except BaseException as error:
                outcomes.append(error)

        threads = [threading.Thread(target=serve) for _ in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=3)
            self.assertFalse(thread.is_alive())
        self.assertEqual(
            sum(isinstance(value, dict) for value in outcomes),
            1,
        )
        self.assertEqual(
            sum(
                isinstance(value, self.broker.BrokerContractError)
                for value in outcomes
            ),
            1,
        )
        self.assertEqual(
            [event.disposition for event in broker.events],
            ["allowed", "completed"],
        )


if __name__ == "__main__":
    unittest.main()
