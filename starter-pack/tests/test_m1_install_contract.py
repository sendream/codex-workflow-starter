"""M1 install regressions reused from repair branch 12ba5d3 (bounded subset)."""
from __future__ import annotations
import json
import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from pathlib import PurePosixPath
from types import SimpleNamespace
import re
import tomllib
PACK = Path(__file__).resolve().parents[1]
PROJECT = PACK / 'project'

def run(*args: object, env: dict[str, str] | None=None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(arg) for arg in args], capture_output=True, text=True, encoding='utf-8', env=env, timeout=180)

def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}

class InstallerAuditRepairs(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'project'
        self.root.mkdir()
        self.pack = self.base / 'pack'
        shutil.copytree(PACK / 'scripts', self.pack / 'scripts')
        for relative in ('AGENTS.md', '.agents/scripts/portable.sh', '.agents/references/tooling-map.md', '.agents/references/project-conventions.md'):
            target = self.pack / 'project' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT / relative, target)
        self.apply = self.pack / 'scripts/apply-starter-pack.sh'

    def install(self, *args: object) -> subprocess.CompletedProcess[str]:
        return run('bash', self.apply, '--project-dir', self.root, *args)

    def ok(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_tool_inventory_requires_explicit_reference_overwrite(self) -> None:
        inventory = self.root / '.agents/references/tooling-map.md'
        inventory.parent.mkdir(parents=True)
        custom = b'# Project tools\n\nCustom lint and tool owner.\n'
        inventory.write_bytes(custom)
        self.ok(self.install('--overwrite'))
        self.assertEqual(inventory.read_bytes(), custom)
        self.ok(self.install('--overwrite', '--overwrite-references'))
        self.assertEqual(inventory.read_bytes(), (PROJECT / '.agents/references/tooling-map.md').read_bytes())

class SyncAuditRepairs(unittest.TestCase):

    def test_assurance_marker_and_legacy_detection_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'project'
            shutil.copytree(PROJECT, root)
            marker = root / '.agents/install-contract'
            command = (sys.executable, PACK / 'scripts/workflow-sync-audit.py', '--project-dir', root, '--strict', '--format', 'json')
            marker.write_text('contract=source-assurance\n', encoding='utf-8')
            for legacy in (False, True):
                if legacy:
                    marker.unlink()
                with self.subTest(legacy=legacy):
                    good = run(*command)
                    self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
                    self.assertEqual(json.loads(good.stdout)['sync_drift']['install_contract'], 'source-assurance')
            required_case = root / '.agents/evals/case-11-planning-file-hygiene.md'
            required_case.unlink()
            missing = run(*command)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(required_case.relative_to(root).as_posix(), json.loads(missing.stdout)['sync_drift']['missing_expected_files'])
            for invalid in ('', 'contract=bogus\n', 'contract=installed-base\n'):
                with self.subTest(marker=invalid):
                    marker.write_text(invalid, encoding='utf-8')
                    result = run(*command)
                    self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_default_install_and_real_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'project'
            applied = run('bash', PACK / 'scripts/apply-starter-pack.sh', '--project-dir', root)
            self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            command = (sys.executable, PACK / 'scripts/workflow-sync-audit.py', '--project-dir', root, '--strict', '--format', 'json')
            clean = run(*command)
            payload = json.loads(clean.stdout)
            self.assertEqual(payload['sync_drift']['missing_expected_files'], [])
            self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
            inventory = root / '.agents/references/tooling-map.md'
            inventory.write_text('# custom inventory\n', encoding='utf-8')
            changed = run(*command)
            self.assertEqual(changed.returncode, 0, changed.stdout + changed.stderr)
            self.assertIn('.agents/references/tooling-map.md', json.loads(changed.stdout)['sync_drift']['protected_reference_drift'])
            (root / '.agents/scripts/context-select.py').unlink()
            missing = run(*command)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn('.agents/scripts/context-select.py', json.loads(missing.stdout)['sync_drift']['missing_expected_files'])

class WindowsSmokePathContract(unittest.TestCase):
    def test_native_posix_trust_keys_remain_distinct_simulated(self):
        # Execute the real embedded functions with POSIX path semantics on any
        # host. This is a semantic regression, not Linux/macOS runtime coverage.
        source = (PROJECT / '.agents/scripts/verify-hooks-runtime.sh').read_text(encoding='utf-8')
        embedded = source.split("<<'PY'\n", 1)[1].rsplit('\nPY', 1)[0]
        names = {'read_text', 'wsl_to_windows', 'project_path_candidates',
                 'normalize_project_key', 'project_trust_status'}
        tree = ast.parse(embedded)
        functions = ast.Module(body=[node for node in tree.body
                                    if isinstance(node, ast.FunctionDef) and node.name in names], type_ignores=[])
        class NativePosixPath(PurePosixPath):
            def resolve(self):
                return self
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / 'config.toml'
            namespace = dict(Path=NativePosixPath, os=SimpleNamespace(name='posix'), re=re, tomllib=tomllib,
                             config_file=config)
            exec(compile(functions, 'verify-hooks-runtime.sh:embedded', 'exec'), namespace)
            normalize = namespace['normalize_project_key']
            for actual, other in ((r'/srv/team\repo', '/srv/team/repo'),
                                  ('/srv/Project', '/srv/project'), ('/c/project', 'C:/project')):
                with self.subTest(actual=actual, other=other):
                    self.assertNotEqual(normalize(actual), normalize(other))
                    namespace['root'] = NativePosixPath(actual)
                    config.write_text("[projects.'" + other + "']\ntrust_level = 'trusted'\n", encoding='utf-8')
                    self.assertEqual(namespace['project_trust_status'](), 'unknown-not-listed')
            namespace['root'] = NativePosixPath('/mnt/c/Project')
            config.write_text("[projects.'C:\\Project']\ntrust_level = 'trusted'\n", encoding='utf-8')
            self.assertEqual(namespace['project_trust_status'](), 'trusted')
            self.assertEqual(normalize(r'C:\Project'), normalize('c:/project'))

    @unittest.skipUnless(os.name == 'nt', 'Windows path spellings')
    def test_trusted_project_matches_native_and_git_bash_spellings(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'project'
            config = Path(temp) / 'temporary-config'
            (root / '.codex').mkdir(parents=True)
            config.mkdir()
            (root / '.codex/hooks.json').write_text('{"hooks": {}}', encoding='utf-8')
            msys = '/' + root.drive[0].lower() + root.as_posix()[2:]
            for spelling in (str(root), root.as_posix(), msys, root.as_posix().upper()):
                with self.subTest(spelling=spelling):
                    (config / 'config.toml').write_text(
                        "[features]\ncodex_hooks = true\n[projects.'" + spelling + "']\ntrust_level = 'trusted'\n",
                        encoding='utf-8')
                    result = run('sh', PROJECT / '.agents/scripts/verify-hooks-runtime.sh', '--format', 'json',
                                 root, '--fail-on-degraded', env={**os.environ, 'CODEX_HOME': str(config)})
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout)['checks']['project_trust'], 'trusted')


if __name__ == "__main__":
    unittest.main()
