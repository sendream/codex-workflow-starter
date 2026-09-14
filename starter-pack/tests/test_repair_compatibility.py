"""Managed compatibility retirement uses the real installer in small fixtures."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
import unittest

from test_repair_hooks_install import PACK, BASE, ShellFixture

NAMES = ("project-context", "requirements-to-plan", "planning-with-files", "ship-check")


class CompatibilityInstall(ShellFixture):
    def setUp(self):
        super().setUp()
        self.pack = Path(self.temp.name) / "pack"
        shutil.copytree(PACK / "scripts", self.pack / "scripts")
        for rel in ("AGENTS.md", ".agents/scripts/portable.sh"):
            target = self.pack / "project" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PACK / "project" / rel, target)
        shutil.copytree(PACK / "project/.agents/skills", self.pack / "project/.agents/skills")
        self.apply = self.pack / "scripts/apply-starter-pack.sh"

    def install(self, *extra):
        return self.shell(self.apply, "--project-dir", self.root, *extra)

    def seed_legacy(self, name, *, recorded=True):
        target = self.root / f".agents/skills/{name}/SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.pack / f"project/.agents/skills/{name}/SKILL.md", target)
        if recorded:
            record = self.root / f".agent-state/runs/legacy-{name}/backup-manifest.json"
            record.parent.mkdir(parents=True)
            record.write_text(json.dumps({
                "schema_version": 1, "tool": "apply-starter-pack.sh", "dry_run": False,
                "project_dir": str(self.root.resolve()), "files": [{
                    "path": target.relative_to(self.root).as_posix(), "target": str(target.resolve()),
                    "action": "created", "after_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                }],
            }), encoding="utf-8")
        return target

    def removal_manifest(self):
        for path in self.root.glob(".agent-state/runs/*/backup-manifest.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            if any(row.get("action") == "removed" for row in data.get("files", [])):
                return path
        self.fail("no reversible managed-removal record")

    def test_new_install_omits_discovery_pointers_but_preserves_source(self):
        self.ok(self.install())
        for name in NAMES:
            self.assertFalse((self.root / f".agents/skills/{name}").exists())
            self.assertTrue((self.pack / f"project/.agents/skills/{name}/SKILL.md").is_file())
        self.assertIn("compatibility_skills=not-distributed", (self.root / ".agents/install-contract").read_text())
        self.ok(self.run_command(sys.executable, BASE / "validate-local-skills.py", "--root", self.root, "--strict-quality"))
        self.assertNotEqual(self.run_command(sys.executable, BASE / "validate-local-skills.py", "--root", self.root, "--strict-quality", "--require-compatibility-skills").returncode, 0)

    def test_only_unchanged_managed_pointer_retires_and_rollback_restores_it(self):
        managed = self.seed_legacy("project-context")
        original = managed.read_bytes()
        modified = self.seed_legacy("requirements-to-plan")
        modified.write_bytes(b"user skill edit\n")
        unknown = self.seed_legacy("planning-with-files", recorded=False)
        extra = self.seed_legacy("ship-check")
        (extra.parent / "user.txt").write_text("keep me", encoding="utf-8")
        before = {p: p.read_bytes() for p in (modified, unknown, extra, extra.parent / "user.txt")}
        self.ok(self.install("--overwrite"))
        self.assertFalse(managed.exists())
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        manifest = self.removal_manifest()
        self.ok(self.shell(self.apply, "--rollback", manifest))
        self.assertEqual(managed.read_bytes(), original)
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_rollback_preserves_user_recreation_after_managed_removal(self):
        managed = self.seed_legacy("project-context")
        self.ok(self.install())
        manifest = self.removal_manifest()
        managed.parent.mkdir(parents=True)
        managed.write_bytes(b"user replacement after migration\n")
        result = self.shell(self.apply, "--rollback", manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("recreated after managed removal", result.stderr)
        self.assertEqual(managed.read_bytes(), b"user replacement after migration\n")

    def test_latest_record_controls_provenance_and_dry_run_is_read_only(self):
        target = self.seed_legacy("project-context")
        record = self.root / ".agent-state/runs/legacy-project-context/backup-manifest.json"
        later = self.root / ".agent-state/runs/newer-record/backup-manifest.json"
        later.parent.mkdir()
        payload = json.loads(record.read_text())
        payload["files"][0]["after_sha256"] = "0" * 64
        later.write_text(json.dumps(payload), encoding="utf-8")
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.ok(self.install("--dry-run"))
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.ok(self.install())
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes(), before[target.relative_to(self.root)])


if __name__ == "__main__":
    unittest.main()
