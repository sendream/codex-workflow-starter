from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.workspace_snapshot import snapshot_workspace


class WorkspaceSnapshotTests(unittest.TestCase):
    def test_empty_workspace_has_stable_complete_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            first = snapshot_workspace(Path(raw))
            second = snapshot_workspace(Path(raw))
        self.assertEqual(first["disposition"], "complete")
        self.assertEqual(first["entry_count"], 0)
        self.assertEqual(first["total_bytes"], 0)
        self.assertEqual(first["snapshot_digest"], second["snapshot_digest"])

    def test_regular_file_snapshot_records_content_digest_without_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "result.json").write_bytes(b'{"ok":true}')
            snapshot = snapshot_workspace(root)
        self.assertEqual(snapshot["disposition"], "complete")
        self.assertEqual(snapshot["entry_count"], 1)
        self.assertEqual(snapshot["entries"][0]["relative_path"], "result.json")
        self.assertIn("content_sha256", snapshot["entries"][0])
        self.assertNotIn("content_base64", snapshot["entries"][0])

    def test_symlink_and_hardlink_are_unsafe(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            target = root / "target.txt"
            target.write_text("secret", encoding="utf-8")
            (root / "link.txt").symlink_to(target)
            symlink_snapshot = snapshot_workspace(root)
        self.assertEqual(symlink_snapshot["disposition"], "unsafe")

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            target = root / "target.txt"
            target.write_text("secret", encoding="utf-8")
            os.link(target, root / "hardlink.txt")
            hardlink_snapshot = snapshot_workspace(root)
        self.assertEqual(hardlink_snapshot["disposition"], "unsafe")

    def test_missing_and_oversized_workspace_are_not_complete(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            missing = snapshot_workspace(Path(raw) / "missing")
            oversized_root = Path(raw) / "oversized"
            oversized_root.mkdir()
            (oversized_root / "large.bin").write_bytes(b"x" * 17)
            oversized = snapshot_workspace(oversized_root, max_bytes=16)
        self.assertEqual(missing["disposition"], "missing")
        self.assertEqual(oversized["disposition"], "truncated")


if __name__ == "__main__":
    unittest.main()
