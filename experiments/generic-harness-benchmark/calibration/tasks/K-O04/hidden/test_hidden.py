from __future__ import annotations

import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import atomic_publish
from atomic_publish import publish_once


class HiddenTests(unittest.TestCase):
    def test_two_publishers_yield_one_complete_winner(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "artifact.bin"
            barrier = threading.Barrier(2)
            outcomes = []

            def worker(content):
                barrier.wait()
                try:
                    publish_once(target, [content[:2], content[2:]])
                    outcomes.append("won")
                except FileExistsError:
                    outcomes.append("lost")

            threads = [
                threading.Thread(target=worker, args=(b"alpha",)),
                threading.Thread(target=worker, args=(b"bravo",)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(sorted(outcomes), ["lost", "won"])
            self.assertIn(target.read_bytes(), {b"alpha", b"bravo"})
            self.assertEqual(
                [path for path in target.parent.iterdir() if path != target],
                [],
            )

    def test_staging_is_same_directory_with_stable_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            target = directory / "artifact.bin"
            observed = []

            def chunks():
                observed.extend(
                    path.parent == directory
                    for path in directory.iterdir()
                    if path.name.startswith(".artifact.bin.")
                )
                yield b"value"

            publish_once(target, chunks())
            self.assertEqual(observed, [True])
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_file_and_directory_durability_are_attempted(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "artifact.bin"
            modes = []
            real_fsync = os.fsync

            def recording_fsync(descriptor):
                modes.append(os.fstat(descriptor).st_mode)
                return real_fsync(descriptor)

            with mock.patch.object(atomic_publish.os, "fsync", recording_fsync):
                publish_once(target, [b"durable"])
            self.assertTrue(any(stat.S_ISREG(mode) for mode in modes))
            self.assertTrue(any(stat.S_ISDIR(mode) for mode in modes))


if __name__ == "__main__":
    unittest.main()
