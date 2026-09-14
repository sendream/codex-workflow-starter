"""Real temporary installs and bounded hook children; no accounts/model/browser calls."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

PACK = Path(__file__).resolve().parents[1]
BASE = PACK / "project/.agents/scripts"
FULL = PACK / "profiles/full/project/.agents/scripts"
sys.path.insert(0, str(BASE))
from hook_event_contract import validate_hook_preset


class ShellFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="roadmap hooks ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        shim = Path(self.temp.name) / "bin"
        shim.mkdir()
        python = Path(sys.executable).as_posix()
        (shim / "python3").write_text(f'#!/bin/sh\nexec "{python}" "$@"\n', encoding="utf-8")
        (shim / "python3").chmod(0o755)
        git_dirs = [str(Path("C:/Program Files/Git") / part) for part in ("bin", "usr/bin")]
        self.env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
                    "PATH": os.pathsep.join([str(shim), *git_dirs, os.environ.get("PATH", "")])}
        self.bash = shutil.which("bash", path=self.env["PATH"])
        if not self.bash:
            self.skipTest("Bash runtime unavailable")

    def run_command(self, *args, input=None, timeout=180):
        return subprocess.run([str(arg) for arg in args], input=input, capture_output=True,
                              text=True, encoding="utf-8", env=self.env, timeout=timeout)

    def shell(self, path, *args, input=None):
        return self.run_command(self.bash, path, *args, input=input)

    def ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def minimal_hooks(self):
        scripts = self.root / ".agents/scripts"
        scripts.mkdir(parents=True)
        for folder, names in ((BASE, ("portable.sh", "state-compat.py", "state_compat.py")),
                              (FULL, ("hook-dispatch.sh", "check-workflow-dirty.sh", "run-hook-optional.py"))):
            for name in names:
                shutil.copy2(folder / name, scripts / name)
        flags = self.root / ".agent-state/flags"
        flags.mkdir(parents=True)
        self.flag = flags / "workflow-dirty.flag"
        self.flag.write_text("dirty\n", encoding="utf-8")
        self.fast = scripts / "verify-workflow-smoke-fast.sh"
        self.fast.write_text('#!/bin/sh\nprintf "ran\\n" >> "$(dirname "$0")/../../calls.txt"\n', encoding="utf-8")
        self.fast.chmod(0o755)
        self.dispatch = scripts / "hook-dispatch.sh"
        self.checker = scripts / "check-workflow-dirty.sh"
        return scripts, flags


class ProfileAndPreset(ShellFixture):
    def test_business_profiles_without_assurance_and_runtime_missing_negative(self):
        self.ok(self.shell(PACK / "scripts/apply-starter-pack.sh", "--project-dir", self.root,
                           "--profile", "document-ingestion", "--profile", "windows-browser-regression"))
        self.assertFalse((self.root / ".agents/evals").exists())
        scripts = self.root / ".agents/scripts"
        for name in ("verify-document-ingestion-smoke.sh", "verify-windows-browser-regression-smoke.sh"):
            self.ok(self.shell(scripts / name))
        (scripts / "markitdown-convert.sh").unlink()
        result = self.shell(scripts / "verify-document-ingestion-smoke.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing file: .agents/scripts/markitdown-convert.sh", result.stdout + result.stderr)
        (self.root / ".agents/install-contract").write_text("contract=unknown\n", encoding="utf-8")
        self.assertNotEqual(self.shell(scripts / "verify-windows-browser-regression-smoke.sh").returncode, 0)

    def test_source_assurance_keeps_profile_case_requirement(self):
        self.ok(self.shell(PACK / "scripts/apply-starter-pack.sh", "--project-dir", self.root,
                           "--profile", "document-ingestion", "--include-assurance"))
        smoke = self.root / ".agents/scripts/verify-document-ingestion-smoke.sh"
        self.ok(self.shell(smoke))
        (self.root / ".agents/evals/case-23-document-ingestion.md").unlink()
        result = self.shell(smoke)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("case-23-document-ingestion.md", result.stdout + result.stderr)

    def test_full_and_assist_use_installed_manifest_and_keep_user_hooks(self):
        for preset in ("full", "assist"):
            with self.subTest(preset=preset):
                root = self.root / preset
                root.mkdir()
                self.ok(self.shell(PACK / "scripts/apply-starter-pack.sh", "--project-dir", root,
                                   "--profile", "full", "--merge-hooks", "--hook-preset", preset))
                manifest = json.loads((root / ".agents/workflow.manifest.yaml").read_text(encoding="utf-8"))
                payload = json.loads((root / ".codex/hooks.json").read_text(encoding="utf-8"))
                payload["hooks"]["PreToolUse"].insert(0, {"matcher": "custom", "hooks": [{"type": "command", "command": "echo user"}]})
                self.assertEqual(validate_hook_preset(payload, manifest, root), preset)
                managed = payload["hooks"]["PreToolUse"][1]["hooks"][0]
                command = managed["command"]
                for broken in (command.replace(" sh ", " echo "), command + " ; true", command.replace("pre-bash", "post-bash")):
                    managed["command"] = broken
                    with self.assertRaises(ValueError):
                        validate_hook_preset(payload, manifest, root)
                managed["command"] = command
                if preset == "assist":
                    self.assertNotIn("Stop", payload["hooks"])
                    self.assertFalse(any(row.get("matcher") == "apply_patch" for row in payload["hooks"]["PreToolUse"]))
                payload["hooks"]["PreToolUse"] = payload["hooks"]["PreToolUse"][:1]
                with self.assertRaises(ValueError):
                    validate_hook_preset(payload, manifest, root)


class PresetCommandContract(unittest.TestCase):
    def test_rendered_commands_cover_both_presets_and_root_strategies(self):
        spec = importlib.util.spec_from_file_location("roadmap_render_hooks", PACK / "scripts/render-hooks.py")
        renderer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(renderer)
        manifest = json.loads((PACK / "workflow.manifest.yaml").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="roadmap preset ") as temp:
            root = Path(temp)
            for preset in ("full", "assist"):
                for strategy in manifest["hooks"]["rootStrategies"]:
                    with self.subTest(preset=preset, strategy=strategy):
                        hooks = renderer.render_hooks(manifest, preset, strategy, root)
                        self.assertEqual(validate_hook_preset(hooks, manifest, root), preset)
                        guard = hooks["hooks"]["PreToolUse"][0]["hooks"][0]
                        command = guard["command"]
                        for broken in (command.replace(" sh ", " echo "), command + " ; true", command.replace("pre-bash", "post-bash")):
                            guard["command"] = broken
                            with self.assertRaises(ValueError):
                                validate_hook_preset(hooks, manifest, root)
                        guard["command"] = command
                        hooks["hooks"]["PreToolUse"].clear()
                        with self.assertRaises(ValueError):
                            validate_hook_preset(hooks, manifest, root)


class OptionalHooks(ShellFixture):
    def test_missing_fast_does_not_execute_base_or_record_clean(self):
        scripts, flags = self.minimal_hooks()
        self.fast.unlink()
        (scripts / "verify-workflow-smoke.sh").write_text('#!/bin/sh\necho bad > "$(dirname "$0")/../../base-called"\n', encoding="utf-8")
        result = self.shell(self.dispatch, "stop", input="{}")
        self.ok(result)
        self.assertIn("fast runner unavailable", json.loads(result.stdout)["systemMessage"])
        self.assertFalse((self.root / "base-called").exists())
        self.assertTrue(self.flag.exists())
        self.assertFalse((flags / "workflow-assets.fingerprint").exists())

    def test_success_consumes_legacy_once_but_real_changes_remain_dirty(self):
        scripts, flags = self.minimal_hooks()
        legacy = self.root / ".agents/state/workflow-dirty.flag"
        legacy.parent.mkdir()
        legacy.write_text("legacy\n", encoding="utf-8")
        before = legacy.read_bytes()
        first = self.shell(self.dispatch, "stop", input="{}")
        self.ok(first)
        self.assertFalse(self.flag.exists(), first.stdout + first.stderr + (flags / "latest-smoke.log").read_text())
        self.assertEqual(legacy.read_bytes(), before)
        self.ok(self.shell(self.dispatch, "stop", input="{}"))
        self.assertEqual((self.root / "calls.txt").read_text(), "ran\n")
        telemetry = json.loads((flags / "hook-telemetry.last").read_text())
        self.assertEqual(telemetry["result_class"], "clean-noop")
        legacy.write_text("new legacy event\n", encoding="utf-8")
        self.assertEqual(self.shell(self.checker, "--quiet").returncode, 0)
        self.ok(self.shell(self.checker, "--record-clean"))
        with (scripts / "hook-dispatch.sh").open("a", encoding="utf-8") as handle:
            handle.write("\n# real workflow edit\n")
        self.assertEqual(self.shell(self.checker, "--quiet").returncode, 0)

    def test_failed_or_unavailable_child_never_records_clean(self):
        scripts, flags = self.minimal_hooks()
        self.fast.write_text("#!/bin/sh\nexit 9\n", encoding="utf-8")
        self.ok(self.shell(self.dispatch, "stop", input="{}"))
        self.assertTrue(self.flag.exists())
        self.assertFalse((flags / "workflow-assets.fingerprint").exists())
        (scripts / "run-hook-optional.py").unlink()
        self.ok(self.shell(self.dispatch, "stop", input="{}"))
        self.assertFalse((flags / "workflow-assets.fingerprint").exists())

    def test_optional_timeout_terminates_the_owned_child_tree(self):
        marker = self.root / "late-child"
        child = self.root / "child.py"
        child.write_text("import time\nfrom pathlib import Path\ntime.sleep(1)\nPath(__file__).with_name('late-child').write_text('leaked')\n", encoding="utf-8")
        parent = self.root / "parent.py"
        parent.write_text("import subprocess,sys,time\nfrom pathlib import Path\nsubprocess.Popen([sys.executable,str(Path(__file__).with_name('child.py'))])\ntime.sleep(10)\n", encoding="utf-8")
        start = time.monotonic()
        result = self.run_command(sys.executable, FULL / "run-hook-optional.py", "--budget-ms", "350", "--", sys.executable, parent, timeout=4)
        self.assertEqual(result.returncode, 124, result.stdout + result.stderr)
        self.assertIn("termination-requested", result.stderr)
        self.assertLess(time.monotonic() - start, 3)
        time.sleep(1.1)
        self.assertFalse(marker.exists(), "owned descendant survived timeout")
        unavailable = self.run_command(sys.executable, FULL / "run-hook-optional.py", "--budget-ms", "500", "--", self.root / "missing-child")
        self.assertEqual(unavailable.returncode, 125)


if __name__ == "__main__":
    unittest.main()
