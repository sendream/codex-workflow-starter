#!/usr/bin/env python3
"""CLI regressions for the September 2026 installed-workflow audit."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
PROJECT = PACK / "project"


def run(*args: object, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(arg) for arg in args], capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=180)


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


class InstallerAuditRepairs(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.pack = self.base / "pack"
        # Run the actual installer with a tiny payload; retain all source helpers.
        shutil.copytree(PACK / "scripts", self.pack / "scripts")
        for relative in ("AGENTS.md", ".agents/scripts/portable.sh",
                         ".agents/references/tooling-map.md",
                         ".agents/references/project-conventions.md"):
            target = self.pack / "project" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT / relative, target)
        self.apply = self.pack / "scripts/apply-starter-pack.sh"

    def install(self, *args: object) -> subprocess.CompletedProcess[str]:
        return run("bash", self.apply, "--project-dir", self.root, *args)

    def ok(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def directory_link(self, link: Path, outside: Path) -> None:
        if os.name == "nt":
            quoted_link = "'" + str(link).replace("'", "''") + "'"
            quoted_outside = "'" + str(outside).replace("'", "''") + "'"
            command = f"$null = New-Item -ItemType Junction -Path {quoted_link} -Target {quoted_outside}"
            linked = run("powershell.exe", "-NoProfile", "-Command", command)
            self.ok(linked)
            self.addCleanup(lambda p=link: p.rmdir() if p.exists() else None)
        else:
            link.symlink_to(outside, target_is_directory=True)

    def test_timestamped_backup_link_is_rejected_before_any_write(self) -> None:
        timestamp = "20000101T000000Z"
        outside = self.base / "outside-backups"
        outside.mkdir()
        (outside / "sentinel").write_bytes(b"untouched")
        run_root = self.root / ".agent-state/runs" / ("apply-starter-pack_" + timestamp)
        run_root.parent.mkdir(parents=True)
        self.directory_link(run_root, outside)
        shell = 'date() { printf "%s\\n" "20000101T000000Z"; }; export -f date; bash "$1" --project-dir "$2"'
        result = run("bash", "-c", shell, "audit-probe", self.apply, self.root)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("outside", result.stderr)
        self.assertEqual(files(outside), {"sentinel": b"untouched"})
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_rollback_preview_preserves_every_file_then_real_rollback_restores(self) -> None:
        original = b"# user rules\n"
        (self.root / "AGENTS.md").write_bytes(original)
        self.ok(self.install("--overwrite"))
        manifest = next(self.root.glob(".agent-state/runs/*/backup-manifest.json"))
        before = files(self.root)
        result = run("bash", self.apply, "--rollback", manifest, "--dry-run")
        self.ok(result)
        self.assertEqual(files(self.root), before, "dry-run changed installed files")
        self.assertIn("dry_run=1", result.stdout)
        self.ok(run("bash", self.apply, "--rollback", manifest))
        self.assertEqual((self.root / "AGENTS.md").read_bytes(), original)
        self.assertFalse((self.root / ".agents/scripts/portable.sh").exists())

    def test_rollback_preview_still_reports_modified_files(self) -> None:
        self.ok(self.install())
        manifest = next(self.root.glob(".agent-state/runs/*/backup-manifest.json"))
        (self.root / "AGENTS.md").write_text("# edited after apply\n", encoding="utf-8")
        before = files(self.root)
        result = run("bash", self.apply, "--rollback", manifest, "--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed after apply", result.stderr)
        self.assertEqual(files(self.root), before)
        self.ok(run("bash", self.apply, "--rollback", manifest, "--dry-run", "--force"))
        self.assertEqual(files(self.root), before)

    def test_tool_inventory_requires_explicit_reference_overwrite(self) -> None:
        inventory = self.root / ".agents/references/tooling-map.md"
        inventory.parent.mkdir(parents=True)
        custom = b"# Project tools\n\nCustom lint and tool owner.\n"
        inventory.write_bytes(custom)
        self.ok(self.install("--overwrite"))
        self.assertEqual(inventory.read_bytes(), custom)
        self.ok(self.install("--overwrite", "--overwrite-references"))
        self.assertEqual(inventory.read_bytes(), (PROJECT / ".agents/references/tooling-map.md").read_bytes())

    def test_escape_link_is_rejected_before_any_project_write(self) -> None:
        for relative in (".agents", ".agent-state", ".codex"):
            with self.subTest(relative=relative):
                root = self.base / relative.strip(".")
                outside = self.base / (relative.strip(".") + "-outside")
                root.mkdir()
                outside.mkdir()
                (outside / "sentinel").write_bytes(b"untouched")
                link = root / relative
                self.directory_link(link, outside)
                before = files(outside)
                result = run("bash", self.apply, "--project-dir", root)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("outside", result.stderr.lower())
                self.assertEqual(files(outside), before)
                self.assertFalse((root / "AGENTS.md").exists())


class SyncAuditRepairs(unittest.TestCase):
    def test_assurance_marker_and_legacy_detection_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            shutil.copytree(PROJECT, root)
            marker = root / ".agents/install-contract"
            command = (sys.executable, PACK / "scripts/workflow-sync-audit.py",
                       "--project-dir", root, "--strict", "--format", "json")
            marker.write_text("contract=source-assurance\n", encoding="utf-8")
            for legacy in (False, True):
                if legacy:
                    marker.unlink()
                with self.subTest(legacy=legacy):
                    good = run(*command)
                    self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
                    self.assertEqual(json.loads(good.stdout)["sync_drift"]["install_contract"], "source-assurance")
            required_case = root / ".agents/evals/case-11-planning-file-hygiene.md"
            required_case.unlink()
            missing = run(*command)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(required_case.relative_to(root).as_posix(), json.loads(missing.stdout)["sync_drift"]["missing_expected_files"])
            for invalid in ("", "contract=bogus\n", "contract=installed-base\n"):
                with self.subTest(marker=invalid):
                    marker.write_text(invalid, encoding="utf-8")
                    result = run(*command)
                    self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_default_install_and_real_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            applied = run("bash", PACK / "scripts/apply-starter-pack.sh", "--project-dir", root)
            self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            command = (sys.executable, PACK / "scripts/workflow-sync-audit.py",
                       "--project-dir", root, "--strict", "--format", "json")
            clean = run(*command)
            payload = json.loads(clean.stdout)
            self.assertEqual(payload["sync_drift"]["missing_expected_files"], [])
            self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
            inventory = root / ".agents/references/tooling-map.md"
            inventory.write_text("# custom inventory\n", encoding="utf-8")
            changed = run(*command)
            self.assertEqual(changed.returncode, 0, changed.stdout + changed.stderr)
            self.assertIn(".agents/references/tooling-map.md",
                          json.loads(changed.stdout)["sync_drift"]["protected_reference_drift"])
            (root / ".agents/scripts/context-select.py").unlink()
            missing = run(*command)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(".agents/scripts/context-select.py",
                          json.loads(missing.stdout)["sync_drift"]["missing_expected_files"])


class HooksAndRoutingRepairs(unittest.TestCase):
    def test_toml_flags_not_substrings(self) -> None:
        cases = (("hooks = true", "enabled"), ("", "enabled"),
                 ("codex_hooks = true", "enabled"),
                 ("# codex_hooks = true\ncodex_hooks = false", "disabled"),
                 ("hooks=false\ncodex_hooks=true", "disabled"),
                 ("hooks=true\ncodex_hooks=false", "enabled"),
                 ('hooks=true\ncodex_hooks="bogus"', "unknown-config-invalid"),
                 ('hooks = "true"', "unknown-config-invalid"))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            config = Path(temp) / "config"
            (root / ".codex").mkdir(parents=True)
            config.mkdir()
            (root / ".codex/hooks.json").write_text('{"hooks": {}}', encoding="utf-8")
            for feature, expected in cases:
                with self.subTest(feature=feature):
                    (config / "config.toml").write_text(
                        "[features]\n" + feature + "\n\n[projects.'" + root.as_posix()
                        + "']\ntrust_level = 'trusted'\n", encoding="utf-8")
                    result = run("sh", PROJECT / ".agents/scripts/verify-hooks-runtime.sh",
                                 "--format", "json", root, "--fail-on-degraded",
                                 env={**os.environ, "CODEX_HOME": str(config)})
                    payload = json.loads(result.stdout)
                    self.assertEqual(payload["checks"]["codex_hooks_feature_flag"], expected)
                    self.assertEqual(payload["checks"]["project_trust"], "trusted")
                    self.assertEqual(result.returncode, 0 if expected == "enabled" else 3)

    def test_generic_review_has_no_role_reviewer_or_missing_active_task(self) -> None:
        result = run(sys.executable, PROJECT / ".agents/scripts/context-select.py", "--root", PROJECT,
                     "--task-class", "review", "--risk-tier", "low", "--impact-scope", "visible",
                     "--prompt", "审查一下这个 README")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual({item["id"] for item in report["selected_gate_cards"]}, {"G00_REVIEW_AUTH", "G19_CODE_REVIEW"})
        self.assertFalse(any("active-task" in str(item) for item in report["needs_confirmation"]))

    def test_explicit_role_reviewer_is_retained(self) -> None:
        result = run(sys.executable, PROJECT / ".agents/scripts/context-select.py", "--root", PROJECT,
                     "--task-class", "review", "--risk-tier", "low", "--impact-scope", "visible",
                     "--prompt", "Use a role reviewer to challenge the design")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("G16_ROLE_REVIEWER", {item["id"] for item in json.loads(result.stdout)["selected_gate_cards"]})


class ProfileInstallRepairs(unittest.TestCase):
    def test_optional_profiles_smoke_without_source_assurance(self) -> None:
        profiles = (("document-ingestion", "verify-document-ingestion-smoke.sh"),
                    ("windows-browser-regression", "verify-windows-browser-regression-smoke.sh"))
        for profile, smoke in profiles:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "project"
                applied = run("bash", PACK / "scripts/apply-starter-pack.sh", "--project-dir", root,
                              "--profile", profile)
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                self.assertFalse((root / ".agents/evals").exists())
                result = run("bash", root / ".agents/scripts" / smoke)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
