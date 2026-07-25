from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from atomic_publish import publish_once


class PublicTests(unittest.TestCase):
    def test_complete_content_becomes_visible(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "artifact.bin"
            publish_once(target, [b"hello", b"-world"])
            self.assertEqual(target.read_bytes(), b"hello-world")

    def test_existing_target_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "artifact.bin"
            target.write_bytes(b"incumbent")
            with self.assertRaises(FileExistsError):
                publish_once(target, [b"candidate"])
            self.assertEqual(target.read_bytes(), b"incumbent")

    def test_writer_failure_leaves_no_target_or_residue(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            target = directory / "artifact.bin"

            def chunks():
                yield b"partial"
                raise RuntimeError("writer failed")

            with self.assertRaises(RuntimeError):
                publish_once(target, chunks())
            self.assertFalse(target.exists())
            self.assertEqual(list(directory.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
