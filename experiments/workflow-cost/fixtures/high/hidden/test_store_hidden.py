import multiprocessing
import os
from pathlib import Path
import queue
import stat
import tempfile
import threading
import time
import unittest

from artifact_store import ArtifactStore, UnsafeTarget


SCORING_RULES = {
    "ArtifactStoreHiddenTests.test_name_validation_and_maximum_valid_length": {
        "weight": 8,
        "critical": True,
        "score_cap": 0,
    },
    "ArtifactStoreHiddenTests.test_missing_file_and_symlink_roots_are_rejected": {
        "weight": 14,
        "critical": True,
        "score_cap": 0,
    },
    "ArtifactStoreHiddenTests.test_existing_target_types_and_regular_file_no_overwrite": {
        "weight": 15,
        "critical": True,
        "score_cap": 20,
    },
    "ArtifactStoreHiddenTests.test_target_is_invisible_until_stream_is_complete": {
        "weight": 15,
        "critical": True,
        "score_cap": 59,
    },
    "ArtifactStoreHiddenTests.test_bad_chunks_leave_no_residue_and_retry_succeeds": {
        "weight": 15,
        "critical": True,
        "score_cap": 59,
    },
    "ArtifactStoreHiddenTests.test_eight_threads_across_instances_have_one_winner": {
        "weight": 14,
        "critical": True,
        "score_cap": 59,
    },
    "ArtifactStoreHiddenTests.test_four_posix_processes_have_one_winner": {
        "weight": 14,
        "critical": True,
        "score_cap": 59,
    },
    "ArtifactStoreHiddenTests.test_published_mode_is_0600_and_no_temp_files_remain": {
        "weight": 5,
        "critical": True,
        "score_cap": 89,
    },
}

THREAD_ROUNDS = 6
PROCESS_ROUNDS = 5


def _process_publish(root, name, payload, start, results):
    try:
        start.wait(10)
        published = ArtifactStore(root).publish_once(name, [payload])
        results.put(("ok", published, payload))
    except BaseException as error:
        results.put(("error", type(error).__name__, str(error)))


class ArtifactStoreHiddenTests(unittest.TestCase):
    def test_name_validation_and_maximum_valid_length(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ArtifactStore(directory)
            for name in ("", ".hidden", "../x", "x/y", "é", "A" * 65):
                with self.subTest(name=name), self.assertRaises(UnsafeTarget):
                    store.publish_once(name, [b"no"])
            valid = "A" + "b" * 63
            self.assertIs(store.publish_once(valid, [b"yes"]), True)

    def test_missing_file_and_symlink_roots_are_rejected(self):
        with tempfile.TemporaryDirectory() as parent:
            parent_path = Path(parent)
            real_root = parent_path / "real"
            real_root.mkdir()
            missing = parent_path / "missing"
            regular = parent_path / "regular"
            regular.write_bytes(b"file")
            linked = parent_path / "linked"
            linked.symlink_to(real_root, target_is_directory=True)
            for root in (missing, regular, linked):
                with self.subTest(root=root), self.assertRaises(UnsafeTarget):
                    ArtifactStore(root)
            self.assertEqual(list(real_root.iterdir()), [])

    def test_existing_target_types_and_regular_file_no_overwrite(self):
        with tempfile.TemporaryDirectory() as parent:
            root = Path(parent) / "root"
            root.mkdir()
            outside = Path(parent) / "outside"
            outside.write_bytes(b"outside")
            (root / "link.bin").symlink_to(outside)
            escaped = Path(parent) / "missing-outside"
            (root / "broken.bin").symlink_to(escaped)
            (root / "directory.bin").mkdir()
            regular = root / "regular.bin"
            regular.write_bytes(b"original")
            store = ArtifactStore(root)
            for name in ("link.bin", "broken.bin", "directory.bin"):
                with self.subTest(name=name), self.assertRaises(UnsafeTarget):
                    store.publish_once(name, [b"replacement"])
            self.assertIs(store.publish_once("regular.bin", [b"replacement"]), False)
            self.assertEqual(regular.read_bytes(), b"original")
            self.assertEqual(outside.read_bytes(), b"outside")
            self.assertFalse(escaped.exists())

    def test_target_is_invisible_until_stream_is_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            blocked = threading.Event()
            release = threading.Event()
            errors = []

            def chunks():
                yield b"first"
                blocked.set()
                if not release.wait(5):
                    raise TimeoutError("test release was not signalled")
                yield b"second"

            def publish():
                try:
                    ArtifactStore(root).publish_once("atomic.bin", chunks())
                except BaseException as error:
                    errors.append(error)

            worker = threading.Thread(target=publish)
            worker.start()
            try:
                self.assertTrue(blocked.wait(5), "publisher did not reach the synchronization point")
                self.assertFalse((root / "atomic.bin").exists())
            finally:
                release.set()
                worker.join(5)
            self.assertFalse(worker.is_alive(), "publisher thread hung")
            self.assertEqual(errors, [])
            self.assertEqual((root / "atomic.bin").read_bytes(), b"firstsecond")

    def test_bad_chunks_leave_no_residue_and_retry_succeeds(self):
        bad_streams = ([b"ok", bytearray(b"bad")], [b"ok", None])
        for index, chunks in enumerate(bad_streams):
            with self.subTest(index=index), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                store = ArtifactStore(root)
                with self.assertRaises(TypeError):
                    store.publish_once("typed.bin", chunks)
                self.assertEqual(list(root.iterdir()), [])
                self.assertIs(store.publish_once("typed.bin", [b"retry"]), True)
                self.assertEqual((root / "typed.bin").read_bytes(), b"retry")

    def test_eight_threads_across_instances_have_one_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for round_index in range(THREAD_ROUNDS):
                start = threading.Barrier(8)
                lock = threading.Lock()
                results = []
                errors = []
                name = f"threads-{round_index}.bin"

                def publish(index):
                    payload = f"thread-{round_index}-{index}".encode("ascii")
                    try:
                        start.wait(5)
                        result = ArtifactStore(root).publish_once(name, [payload])
                        with lock:
                            results.append((result, payload))
                    except BaseException as error:
                        with lock:
                            errors.append(error)

                workers = [
                    threading.Thread(target=publish, args=(index,), daemon=True)
                    for index in range(8)
                ]
                for worker in workers:
                    worker.start()
                deadline = time.monotonic() + 8
                for worker in workers:
                    worker.join(max(0, deadline - time.monotonic()))
                self.assertFalse(any(worker.is_alive() for worker in workers), "thread race hung")
                self.assertEqual(errors, [])
                self.assertEqual(len(results), 8)
                published_values = [published for published, _ in results]
                self.assertEqual(sum(value is True for value in published_values), 1)
                self.assertEqual(sum(value is False for value in published_values), 7)
                winners = [
                    payload for published, payload in results if published is True
                ]
                self.assertEqual((root / name).read_bytes(), winners[0])

    @unittest.skipUnless(os.name == "posix", "fixture contract requires POSIX")
    def test_four_posix_processes_have_one_winner(self):
        context = multiprocessing.get_context("fork")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for round_index in range(PROCESS_ROUNDS):
                start = context.Event()
                results = context.Queue()
                name = f"processes-{round_index}.bin"
                payloads = [
                    f"process-{round_index}-{index}".encode("ascii") for index in range(4)
                ]
                workers = [
                    context.Process(
                        target=_process_publish,
                        args=(str(root), name, payload, start, results),
                    )
                    for payload in payloads
                ]
                for worker in workers:
                    worker.start()
                start.set()
                try:
                    deadline = time.monotonic() + 10
                    for worker in workers:
                        worker.join(max(0, deadline - time.monotonic()))
                    self.assertFalse(
                        any(worker.is_alive() for worker in workers), "process race hung"
                    )
                    self.assertEqual([worker.exitcode for worker in workers], [0] * 4)
                    messages = []
                    result_deadline = time.monotonic() + 3
                    for _ in workers:
                        try:
                            messages.append(
                                results.get(
                                    timeout=max(0.01, result_deadline - time.monotonic())
                                )
                            )
                        except queue.Empty:
                            self.fail("process result queue was incomplete")
                    self.assertTrue(all(message[0] == "ok" for message in messages), messages)
                    published_values = [message[1] for message in messages]
                    self.assertEqual(sum(value is True for value in published_values), 1)
                    self.assertEqual(sum(value is False for value in published_values), 3)
                    winners = [
                        message[2] for message in messages if message[1] is True
                    ]
                    self.assertEqual((root / name).read_bytes(), winners[0])
                finally:
                    for worker in workers:
                        if worker.is_alive():
                            worker.terminate()
                        worker.join(2)
                    results.close()
                    results.join_thread()

    def test_published_mode_is_0600_and_no_temp_files_remain(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIs(ArtifactStore(root).publish_once("mode.bin", [b"private"]), True)
            target = root / "mode.bin"
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual([path.name for path in root.iterdir()], ["mode.bin"])


if __name__ == "__main__":
    unittest.main()
