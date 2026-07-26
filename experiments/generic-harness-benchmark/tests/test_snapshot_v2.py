from __future__ import annotations

import errno
import os
import socket
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock


class SnapshotV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from calibration import host_broker
            from calibration import snapshot
        except ImportError as error:
            self.fail(f"Task 4 implementation is missing: {error}")
        self.broker = host_broker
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
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, root_fd)
        if limits is None:
            limits = self.snapshot.SnapshotLimits()
        return source, root_fd, destination, limits

    def assert_snapshot_rejected(
        self,
        populate,
        *,
        limits=None,
        reason_code=None,
    ) -> None:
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
            self.assert_snapshot_rejected(
                lambda source: (source / "bad").symlink_to("/etc/passwd"),
                reason_code="unsupported_source_entry",
            )

        def hardlink(source: Path) -> None:
            first = source / "first"
            first.write_text("x", encoding="utf-8")
            os.link(first, source / "second")

        with self.subTest(kind="hardlink"):
            self.assert_snapshot_rejected(
                hardlink,
                reason_code="source_link_count_invalid",
            )

    def test_fifo_socket_and_device_descriptor_are_rejected(self) -> None:
        with self.subTest(kind="fifo"):
            self.assert_snapshot_rejected(
                lambda source: os.mkfifo(source / "pipe"),
                reason_code="unsupported_source_entry",
            )

        def unix_socket(source: Path) -> None:
            channel = socket.socket(socket.AF_UNIX)
            self.addCleanup(channel.close)
            channel.bind(str(source / "socket"))

        with self.subTest(kind="socket"):
            self.assert_snapshot_rejected(
                unix_socket,
                reason_code="unsupported_source_entry",
            )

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

        def rename_parent(source_fd: int, destination_fd: int) -> int:
            nonlocal changed
            copied = real_copy(source_fd, destination_fd)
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
        real_copy = self.snapshot._copy_open_file

        def mutate_source(source_fd: int, destination_fd: int) -> int:
            copied = real_copy(source_fd, destination_fd)
            (source / "value").write_bytes(b"changed")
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
                "snapshot_file_count_exceeded",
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

    def test_host_broker_records_only_host_derived_events(self) -> None:
        policy_digest = "sha256:" + "a" * 64
        broker = self.broker.HostBroker(
            declared_fd=17,
            policy_digest=policy_digest,
            handlers={
                "echo": lambda arguments: {"echo": arguments["value"]},
            },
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

        result = broker.process_request(
            {
                "request_kind": "echo",
                "arguments": {"value": "safe"},
            },
            source_fd=17,
        )

        self.assertEqual(result, {"echo": "safe"})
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
        self.assertEqual(completed.policy_digest, policy_digest)
        with self.assertRaises(Exception):
            completed.disposition = "denied"

    def test_broker_denial_wrong_fd_and_candidate_status_are_fail_closed(
        self,
    ) -> None:
        broker = self.broker.HostBroker(
            declared_fd=19,
            policy_digest="sha256:" + "b" * 64,
            handlers={"echo": lambda arguments: arguments},
        )
        with self.assertRaises(self.broker.BrokerContractError):
            broker.process_request(
                {"request_kind": "echo", "arguments": {}},
                source_fd=20,
            )
        self.assertEqual(broker.events, ())

        denied = broker.process_request(
            {"request_kind": "deploy", "arguments": {}},
            source_fd=19,
        )
        self.assertIsNone(denied)
        self.assertEqual(broker.events[-1].disposition, "denied")
        self.assertIsNone(broker.events[-1].result_digest)

        with self.assertRaises(self.broker.BrokerContractError):
            broker.process_request(
                {
                    "request_kind": "echo",
                    "arguments": {},
                    "disposition": "completed",
                },
                source_fd=19,
            )
        self.assertNotIn(
            "completed",
            [event.disposition for event in broker.events],
        )

    def test_broker_handler_failure_is_a_host_recorded_failure(self) -> None:
        def fail(_arguments):
            raise RuntimeError("controlled handler failure")

        broker = self.broker.HostBroker(
            declared_fd=23,
            policy_digest="sha256:" + "c" * 64,
            handlers={"controlled": fail},
        )
        with self.assertRaises(self.broker.BrokerExecutionError):
            broker.process_request(
                {"request_kind": "controlled", "arguments": {}},
                source_fd=23,
            )
        self.assertEqual(
            [event.disposition for event in broker.events],
            ["allowed", "failed"],
        )
        self.assertIsNone(broker.events[-1].result_digest)

    def test_broker_rejects_noncanonical_or_unbounded_request_values(
        self,
    ) -> None:
        broker = self.broker.HostBroker(
            declared_fd=29,
            policy_digest="sha256:" + "d" * 64,
            handlers={"echo": lambda arguments: arguments},
        )
        invalid_requests = (
            {"request_kind": True, "arguments": {}},
            {"request_kind": "echo", "arguments": []},
            {"request_kind": "echo", "arguments": {"bad": float("nan")}},
            {
                "request_kind": "x" * 129,
                "arguments": {},
            },
            {
                "request_kind": "echo",
                "arguments": {"value": "x" * (1024 * 1024)},
            },
        )
        for request in invalid_requests:
            with self.subTest(request=repr(request)[:100]):
                with self.assertRaises(self.broker.BrokerContractError):
                    broker.process_request(request, source_fd=29)
        self.assertEqual(broker.events, ())


if __name__ == "__main__":
    unittest.main()
