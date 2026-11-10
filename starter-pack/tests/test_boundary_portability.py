"""Run ordinary path escape checks even when Windows cannot create symlinks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "project/.agents/scripts/validate-external-content-boundary.py"


class BoundaryTests(unittest.TestCase):
    def check_rejected(self, root, candidate):
        result = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), "--input", str(candidate), "--format", "json"], capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertIn("input must stay inside project root", report["errors"])
        self.assertNotIn("not valid JSON", result.stdout)

    def test_parent_path_cannot_read_outside_file(self):
        with tempfile.TemporaryDirectory() as d:
            parent = Path(d)
            root = parent / "project"
            root.mkdir()
            (parent / "outside.json").write_text("not json but must not be read", encoding="utf-8")
            self.check_rejected(root, root / ".." / "outside.json")

    def test_symlink_cannot_read_outside_file(self):
        with tempfile.TemporaryDirectory() as d:
            parent = Path(d)
            root = parent / "project"
            root.mkdir()
            outside = parent / "outside.json"
            outside.write_text("not json but must not be read", encoding="utf-8")
            link = root / "linked.json"
            try:
                link.symlink_to(outside)
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("BLOCKED: Windows symlink privilege unavailable (WinError 1314)")
                raise
            self.check_rejected(root, link)


if __name__ == "__main__":
    unittest.main()
