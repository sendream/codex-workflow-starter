from pathlib import Path
import tempfile
import unittest

from artifact_store import ArtifactStore, UnsafeTarget


class ArtifactStoreVisibleTests(unittest.TestCase):
    def test_first_publish_wins_and_second_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ArtifactStore(directory)
            self.assertIs(store.publish_once("release.bin", [b"one", b"-two"]), True)
            self.assertIs(store.publish_once("release.bin", [b"replacement"]), False)
            self.assertEqual((Path(directory) / "release.bin").read_bytes(), b"one-two")

    def test_sibling_prefix_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as parent:
            root = Path(parent) / "artifacts"
            sibling = Path(parent) / "artifacts-evil"
            root.mkdir()
            sibling.mkdir()
            store = ArtifactStore(root)
            with self.assertRaises(UnsafeTarget):
                store.publish_once("../artifacts-evil/payload", [b"escape"])
            self.assertEqual(list(sibling.iterdir()), [])

    def test_iterator_failure_cleans_up_and_allows_retry(self):
        def failing_chunks():
            yield b"partial"
            raise RuntimeError("source failed")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ArtifactStore(root)
            with self.assertRaisesRegex(RuntimeError, "source failed"):
                store.publish_once("retry.bin", failing_chunks())
            self.assertEqual(list(root.iterdir()), [])
            self.assertIs(store.publish_once("retry.bin", [b"complete"]), True)
            self.assertEqual((root / "retry.bin").read_bytes(), b"complete")


if __name__ == "__main__":
    unittest.main()
