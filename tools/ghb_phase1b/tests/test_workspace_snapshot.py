from __future__ import annotations

import os
import tempfile
import unittest
from collections.abc import Iterator, Mapping
from pathlib import Path

from tools.ghb_phase1b.workspace_snapshot import snapshot_workspace
from tools.ghb_phase1b.network_policy import NetworkPolicyError, network_policy_record
from tools.ghb_phase1b.egress_guard import EgressGuardError, egress_guard_record


class _CallbackMapping(Mapping[str, object]):
    called = False

    def __iter__(self) -> Iterator[str]:
        self.called = True
        return iter(("record_type",))

    def __len__(self) -> int:
        self.called = True
        return 1

    def __getitem__(self, key: str) -> object:
        self.called = True
        raise RuntimeError("sensitive-callback-text")


class WorkspaceSnapshotTests(unittest.TestCase):
    def test_network_policy_snapshots_only_a_validated_builtin_route(self) -> None:
        hostile = _CallbackMapping()
        with self.assertRaises(NetworkPolicyError) as caught:
            network_policy_record(auth_route_contract=hostile)
        self.assertNotIn("sensitive-callback-text", str(caught.exception))
        self.assertFalse(hostile.called)

        hostile = _CallbackMapping()
        with self.assertRaises(EgressGuardError) as caught_guard:
            egress_guard_record(auth_route_contract=hostile)
        self.assertNotIn("sensitive-callback-text", str(caught_guard.exception))
        self.assertFalse(hostile.called)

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
