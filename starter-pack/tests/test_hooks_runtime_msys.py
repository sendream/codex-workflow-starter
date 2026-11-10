"""Exercise runtime trust lookup through the public shell CLI, without hooks."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "project/.agents/scripts/verify-hooks-runtime.sh"


class HooksRuntimeTrustTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hooks trust ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "project"
        (self.root / ".codex").mkdir(parents=True)
        (self.root / ".codex/hooks.json").write_text('{"hooks": {}}', encoding="utf-8")
        self.config_home = Path(temporary.name) / "config"
        self.config_home.mkdir()

    def trust(self, project_key, level="trusted", *, enabled=True):
        (self.config_home / "config.toml").write_text(
            f'[features]\ncodex_hooks = {str(enabled).lower()}\n'
            f'[projects.{json.dumps(project_key)}]\ntrust_level = {json.dumps(level)}\n',
            encoding="utf-8",
        )
        result = subprocess.run(
            ["sh", str(SCRIPT), "--format", "json", str(self.root), "--fail-on-degraded"],
            env={**os.environ, "CODEX_HOME": str(self.config_home), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, encoding="utf-8", timeout=20,
        )
        self.assertTrue(result.stdout, result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_native_trust_and_unlisted_project(self):
        code, report = self.trust(str(self.root))
        self.assertEqual((code, report["checks"]["project_trust"]), (0, "trusted"))
        code, report = self.trust(str(self.root) + "-sibling")
        self.assertEqual((code, report["checks"]["project_trust"]), (3, "unknown-not-listed"))

    def test_disabled_feature_is_not_healthy_and_empty_hooks_are_not_enabled_hooks(self):
        code, report = self.trust(str(self.root), enabled=False)
        self.assertEqual(code, 3)
        self.assertEqual(report["checks"]["project_trust"], "trusted")
        self.assertEqual(report["checks"]["codex_hooks_feature_flag"], "disabled-or-unknown")
        self.assertEqual(report["checks"]["command_hooks_per_event"], {})
        code, report = self.trust(str(self.root))
        self.assertEqual((code, report["checks"]["project_trust"]), (0, "trusted"))
        self.assertEqual(report["checks"]["command_hooks_per_event"], {})

    def test_project_trust_is_not_hook_definition_authorization(self):
        hooks = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "changed-command"}]}]}}
        (self.root / ".codex/hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
        code, report = self.trust(str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(report["checks"]["command_hooks_per_event"], {"Stop": 1})
        self.assertTrue(any("do not verify or authorize individual hook definitions" in note for note in report["notes"]))

    @unittest.skipUnless(os.name == "nt", "MSYS alias applies only to native Windows paths")
    def test_msys_alias_preserves_exact_path_and_trust_level(self):
        msys_path = "/" + self.root.drive[0].lower() + self.root.as_posix()[2:]
        for key, level, expected, code in (
            (msys_path, "trusted", "trusted", 0),
            (msys_path, "untrusted", "untrusted", 3),
            (msys_path + "-sibling", "trusted", "unknown-not-listed", 3),
            (msys_path + "/child", "trusted", "unknown-not-listed", 3),
            ("/z" + msys_path[2:] if self.root.drive[0].lower() != "z" else "/y" + msys_path[2:],
             "trusted", "unknown-not-listed", 3),
        ):
            with self.subTest(key=key, level=level):
                actual_code, report = self.trust(key, level)
                self.assertEqual((actual_code, report["checks"]["project_trust"]), (code, expected))


if __name__ == "__main__":
    unittest.main()
