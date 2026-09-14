"""M1 regressions: real child processes and public evidence validation CLIs."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
SCRIPTS = PACK / "project/.agents/scripts"


def load_module(path: Path):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("m1_" + path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_script(name: str, *args: object, env=None, cwd=None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", env=env, cwd=cwd, timeout=30,
    )


class CaptureInterpreter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="m1 interpreter ")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.cwd = cls.root / "working directory"
        cls.cwd.mkdir()
        cls.environment = cls.cwd / "explicit venv"
        venv.EnvBuilder(with_pip=False).create(cls.environment)
        cls.python = cls.environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        cls.probe = cls.cwd / "probe child.py"
        cls.probe.write_text(
            "import json, os, sys\n"
            "print(json.dumps({'executable':sys.executable,'prefix':sys.prefix,"
            "'cwd':os.getcwd(),'args':sys.argv[1:],'marker':os.environ.get('M1_MARKER')}))\n"
            "sys.exit(int(sys.argv[1]))\n", encoding="utf-8",
        )

    def capture(self, run_id, executable, exit_code=0, env=None):
        return run_script(
            "capture-run-command.py", "--root", self.root, "--cwd", self.cwd,
            "--run-id", run_id, "--", executable, self.probe, exit_code, "argument with spaces",
            env={**os.environ, "M1_MARKER": "inherited", **(env or {})}, cwd=self.root,
        )

    def assert_child(self, run_id, result, exit_code=0):
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        manifest = json.loads((self.root / f".agent-state/runs/{run_id}/manifest.json").read_text(encoding="utf-8"))
        child = json.loads((self.root / f".agent-state/runs/{run_id}/outputs/stdout.txt").read_text(encoding="utf-8"))
        self.assertEqual(Path(child["prefix"]), self.environment)
        self.assertEqual(Path(child["executable"]), self.python)
        self.assertEqual(Path(child["cwd"]), self.cwd)
        self.assertEqual(child["args"], [str(exit_code), "argument with spaces"])
        self.assertEqual(child["marker"], "inherited")
        self.assertEqual(manifest["exit_code"], exit_code)
        self.assertEqual(manifest["status"], "pass" if exit_code == 0 else "fail")

    def test_absolute_venv_and_paths_with_spaces(self):
        self.assert_child("absolute", self.capture("absolute", self.python))

    def test_relative_venv_resolves_against_command_cwd(self):
        self.assert_child("relative", self.capture("relative", self.python.relative_to(self.cwd)))

    def test_explicit_path_environment_is_honored(self):
        environment = {"PATH": str(self.python.parent) + os.pathsep + os.environ.get("PATH", "")}
        self.assert_child("path-env", self.capture("path-env", "python", env=environment))

    def test_relative_path_entry_uses_command_cwd(self):
        environment = {"PATH": str(self.python.parent.relative_to(self.cwd))}
        self.assert_child("relative-path-env", self.capture("relative-path-env", "python", env=environment))

    def test_missing_interpreter_fails_without_fallback(self):
        result = self.capture("missing", self.cwd / "missing venv/python.exe")
        self.assertEqual(result.returncode, 127, result.stdout + result.stderr)
        manifest = json.loads((self.root / ".agent-state/runs/missing/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "fail")
        self.assertEqual(manifest["blocked_reason"], "command-not-found")

    def test_child_failure_propagates(self):
        self.assert_child("failure", self.capture("failure", self.python, 7), 7)

    def test_caller_directory_cannot_override_requested_path(self):
        environment = {**os.environ, "M1_MARKER": "inherited", "PATH": str(self.python.parent)}
        result = run_script(
            "capture-run-command.py", "--root", self.root, "--cwd", self.cwd,
            "--run-id", "caller-dir", "--", "python", self.probe, 0, "argument with spaces",
            env=environment, cwd=Path(sys.executable).parent,
        )
        self.assert_child("caller-dir", result)


class EvidenceEntryPoints(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1 evidence ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        probe = self.root / "probe.py"
        probe.write_text("print('4 passed')\n", encoding="utf-8")
        captured = run_script("capture-run-command.py", "--root", self.root, "--run-id", "proof",
                              "--", sys.executable, probe)
        self.assertEqual(captured.returncode, 0, captured.stdout + captured.stderr)
        self.relative = ".agent-state/runs/proof/manifest.json"
        self.manifest = self.root / self.relative

    def edit_manifest(self, change):
        payload = json.loads(self.manifest.read_text())
        change(payload)
        self.manifest.write_text(json.dumps(payload), encoding="utf-8")

    def claim(self, status="pass", evidence=None, section="Validation"):
        evidence = self.relative if evidence is None else evidence
        if section == "Validation":
            table = f"| command | result | artifact |\n| --- | --- | --- |\n| pytest | {status} | {evidence} |\n"
        elif section == "Acceptance Evidence":
            table = f"| acceptance_id | status | evidence |\n| --- | --- | --- |\n| A1 | {status} | pytest {evidence} |\n"
        else:
            table = f"| acceptance_id | final_status | supplemental_evidence |\n| --- | --- | --- |\n| A1 | {status} | pytest {evidence} |\n"
        (self.root / "progress.md").write_text(f"## {section}\n\n{table}", encoding="utf-8")
        return run_script("validate-claim-evidence.py", "--root", self.root, "--format", "json")

    def entry_results(self):
        return [
            run_script("validate-run-manifest.py", "--root", self.root, "--run", "proof", "--format", "json"),
            run_script("validate-run-manifest.py", "--root", self.root, "--manifest", self.relative,
                       "--strict-current", "--require-existing-artifacts", "--format", "json"),
            self.claim(),
        ]

    def assert_rejected(self, results):
        for index, result in enumerate(results):
            with self.subTest(entry=index):
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "fail")

    def test_real_capture_passes_all_public_entries(self):
        for result in self.entry_results():
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_all_claim_tables_check_actual_evidence(self):
        for section in ("Validation", "Acceptance Evidence", "Final Evidence Ledger"):
            with self.subTest(section=section):
                good = self.claim(section=section)
                self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
                bad = self.claim(evidence=".agent-state/runs/missing/manifest.json", section=section)
                self.assertNotEqual(bad.returncode, 0, bad.stdout + bad.stderr)

    def test_detailed_pass_is_counted_and_validated(self):
        result = self.claim(status="pass: 4 passed")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        check = json.loads(result.stdout)["checks"]["command_pass_evidence_manifest"]
        self.assertEqual(check["checked_rows"], 1)
        self.assertEqual(check["recognized_rows"], 1)
        self.assertEqual(check["failed_rows"], 0)
        self.assertEqual(check["skipped_rows"], 0)

    def test_detailed_pass_without_evidence_fails(self):
        self.assert_rejected([self.claim(status="pass: 4 passed", evidence="none")])

    def test_unsupported_status_cannot_pass_with_zero_checks(self):
        result = self.claim(status="4 tests passed; see terminal", evidence="none")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_empty_or_explicitly_not_run_is_not_applicable(self):
        result = self.claim(status="NOT-RUN", evidence="none")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "skipped")
        self.assertEqual(payload["checks"]["command_pass_evidence_manifest"]["status"], "not_applicable")
        (self.root / "progress.md").write_text("# Notes\nOrdinary text without evidence claims.\n", encoding="utf-8")
        result = run_script("validate-claim-evidence.py", "--root", self.root, "--format", "json")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "skipped")
        self.assertEqual(payload["checks"]["command_pass_evidence_manifest"]["status"], "not_applicable")

    def test_wrong_stdout_hash_rejected_everywhere(self):
        self.edit_manifest(lambda p: p["sha256"].update(stdout="0" * 64))
        self.assert_rejected(self.entry_results())

    def test_legacy_warning_does_not_claim_hash_was_verified(self):
        self.edit_manifest(lambda p: p["sha256"].update(stdout="0" * 64))
        result = run_script("validate-run-manifest.py", "--root", self.root, "--run", "proof",
                            "--legacy-warn", "--format", "json")
        payload = json.loads(result.stdout)
        self.assertTrue(any("does not match" in item for item in payload["warnings"]))
        self.assertEqual(payload["runs"][0]["verified_streams"], [])

    def test_wrong_stderr_hash_rejected_everywhere(self):
        self.edit_manifest(lambda p: p["sha256"].update(stderr="0" * 64))
        self.assert_rejected(self.entry_results())

    def test_missing_stdout_rejected_everywhere(self):
        (self.manifest.parent / "outputs/stdout.txt").unlink()
        self.assert_rejected(self.entry_results())

    def test_missing_hashed_output_path_rejected_everywhere(self):
        self.edit_manifest(lambda p: p.pop("stdout_path"))
        self.assert_rejected(self.entry_results())

    def test_nonzero_exit_cannot_claim_pass(self):
        self.edit_manifest(lambda p: p.update(exit_code=5))
        self.assert_rejected(self.entry_results())

    def test_actual_failed_run_cannot_support_pass_claim(self):
        self.edit_manifest(lambda p: p.update(exit_code=5, status="fail"))
        self.assert_rejected([self.claim()])

    def test_nonexistent_manifest_rejected_everywhere(self):
        self.manifest.unlink()
        self.assert_rejected(self.entry_results())

    def test_nonexistent_named_manifest_cannot_use_neighbor(self):
        result = run_script("validate-run-manifest.py", "--root", self.root, "--manifest",
                            ".agent-state/runs/proof/not-the-manifest.json", "--format", "json")
        self.assert_rejected([result])

    def test_unmapped_stream_hashes_are_not_treated_as_legacy(self):
        self.edit_manifest(lambda p: p.update(sha256={"unrelated": "0" * 64}))
        self.assert_rejected(self.entry_results())

    def test_malformed_claim_table_cannot_pass(self):
        (self.root / "progress.md").write_text(
            "## Validation\n| check | result | artifact |\n| --- | --- | --- |\n"
            "| pytest | pass: 4 passed | none |\n", encoding="utf-8")
        result = run_script("validate-claim-evidence.py", "--root", self.root, "--format", "json")
        self.assert_rejected([result])

    def test_complete_manifest_reference_is_required_even_with_valid_neighbor(self):
        for suffix in ('.bak', 'l', '/extra', '/', '#extra', '?extra', ',extra', '(extra)'):
            target = self.relative + suffix
            for wrapped in (target, '`' + target + '`', '[receipt](' + target + ')'):
                for evidence in (wrapped, self.relative + ' ' + wrapped, wrapped + ' ' + self.relative):
                    with self.subTest(evidence=evidence):
                        result = self.claim(evidence=evidence)
                        self.assert_rejected([result])
                        self.assertIn(target, ' '.join(json.loads(result.stdout)['errors']))

    def test_literal_reference_punctuation_is_not_truncated(self):
        for suffix in ('.', ',', ';', ')'):
            target = self.relative + suffix
            for evidence in ('`' + target + '`', '"' + target + '"', '<' + target + '>'):
                with self.subTest(evidence=evidence):
                    result = self.claim(evidence=evidence)
                    self.assert_rejected([result])

    def test_prefixed_manifest_targets_cannot_borrow_root_receipt(self):
        good = self.claim()
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        self.assertTrue(self.manifest.is_file())
        for prefix in ('other/', 'nested/missing/', 'missing-', '/missing/', 'missing\\'):
            target = prefix + self.relative
            self.assertFalse((self.root / target).exists())
            for wrapped in (target, '`' + target + '`', '[receipt](' + target + ')'):
                for evidence in (wrapped, self.relative + ' ' + wrapped, wrapped + ' ' + self.relative):
                    with self.subTest(evidence=evidence):
                        result = self.claim(evidence=evidence)
                        self.assert_rejected([result])
                        self.assertIn(target, ' '.join(json.loads(result.stdout)['errors']))

    def test_literal_manifest_targets_preserve_prefixes_with_spaces(self):
        for prefix in ('other directory/', 'other/ '):
            target = prefix + self.relative
            for evidence in ('`' + target + '`', '"' + target + '"', '<' + target + '>',
                             '[receipt](<' + target + '>)'):
                with self.subTest(evidence=evidence):
                    result = self.claim(evidence=self.relative + ' ' + evidence)
                    self.assert_rejected([result])
                    self.assertIn(target, ' '.join(json.loads(result.stdout)['errors']))

    def test_legal_manifest_reference_forms_remain_supported(self):
        for evidence in (self.relative, '`' + self.relative + '`', 'manifest: ' + self.relative,
                         '[receipt](' + self.relative + ')', '<' + self.relative + '>',
                         self.relative + '.', self.relative + ', ' + self.relative,
                         'manifest:' + self.relative, '(' + self.relative + ')',
                         '"' + self.relative + '"', "'" + self.relative + "'",
                         '``' + self.relative + '``', '[receipt](<' + self.relative + '>)',
                         '[receipt](' + self.relative + ' "run output")'):
            with self.subTest(evidence=evidence):
                result = self.claim(evidence=evidence)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_each_active_malformed_success_row_is_rejected(self):
        for section in ('Validation', 'Acceptance Evidence', 'Final Evidence Ledger'):
            self.claim(section=section)
            original = (self.root / 'progress.md').read_text(encoding='utf-8')
            table = original.split('\n\n', 1)[1]
            header, separator, valid = table.splitlines()
            command = 'pytest' if section == 'Validation' else 'A2'
            malformed_rows = (
                f'| {command} | PASS | pytest {self.relative} | extra |',
                f'| | PASS | pytest {self.relative} |',
                '| pytest PASS |',
            )
            for malformed in malformed_rows:
                for position in ('alone', 'before', 'after'):
                    with self.subTest(section=section, malformed=malformed, position=position):
                        rows = [malformed] if position == 'alone' else (
                            [malformed, valid] if position == 'before' else [valid, malformed])
                        text = f'## {section}\n{header}\n{separator}\n' + '\n'.join(rows) + '\n'
                        (self.root / 'progress.md').write_text(text, encoding='utf-8')
                        result = run_script('validate-claim-evidence.py', '--root', self.root, '--format', 'json')
                        self.assert_rejected([result])
                        self.assertIn('unsupported table format', ' '.join(json.loads(result.stdout)['errors']))

    def test_separate_malformed_table_cannot_hide_behind_valid_table(self):
        for section in ('Validation', 'Acceptance Evidence', 'Final Evidence Ledger'):
            self.claim(section=section)
            table = (self.root / 'progress.md').read_text(encoding='utf-8').split('\n\n', 1)[1]
            bad = '| check | result | evidence |\n|---|---|---|\n| pytest | PASS | none |\n'
            for tables in ((bad, table), (table, bad)):
                with self.subTest(section=section, tables=tables):
                    (self.root / 'progress.md').write_text(f'## {section}\n\n' + '\n'.join(tables), encoding='utf-8')
                    result = run_script('validate-claim-evidence.py', '--root', self.root, '--format', 'json')
                    self.assert_rejected([result])

    def test_empty_template_and_prose_are_not_command_success_claims(self):
        for section in ('Validation', 'Acceptance Evidence', 'Final Evidence Ledger'):
            for content in ('Ordinary prose: pytest PASS is an example, not a table.\n',
                            '| command | result | artifact |\n|---|---|---|\n| | | |\n',
                            '| command | result | artifact |\n|---|---|---|\n| not-needed | not-needed | not-needed |\n'):
                with self.subTest(section=section, content=content):
                    (self.root / 'progress.md').write_text(f'## {section}\n{content}', encoding='utf-8')
                    result = run_script('validate-claim-evidence.py', '--root', self.root, '--format', 'json')
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout)['status'], 'skipped')

    def test_all_tables_preserve_explicit_incomplete_and_fenced_boundaries(self):
        for section in ('Validation', 'Acceptance Evidence', 'Final Evidence Ledger'):
            for status in ('NOT_APPLICABLE', 'NOT_RUN', 'MANUAL', 'BLOCKED'):
                with self.subTest(section=section, status=status):
                    result = self.claim(status=status, section=section)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout)['status'], 'skipped')
            self.claim(section=section)
            original = (self.root / 'progress.md').read_text(encoding='utf-8')
            for example in ('```markdown\n| pytest PASS |\n```\n', '~~~\n| pytest PASS |\n~~~\n'):
                with self.subTest(section=section, example=example):
                    (self.root / 'progress.md').write_text(original + '\n' + example, encoding='utf-8')
                    result = run_script('validate-claim-evidence.py', '--root', self.root, '--format', 'json')
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout)['checks']['command_pass_evidence_manifest']['checked_rows'], 1)

    def test_fenced_example_is_not_an_active_claim(self):
        (self.root / "progress.md").write_text(
            "## Validation\n```markdown\n| check | result | artifact |\n| --- | --- | --- |\n"
            "| pytest | pass: 4 passed | none |\n```\n", encoding="utf-8")
        result = run_script("validate-claim-evidence.py", "--root", self.root, "--format", "json")
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "skipped")
        self.assertEqual(payload["checks"]["command_pass_evidence_manifest"]["recognized_rows"], 0)

    def test_missing_legacy_artifact_cannot_pass(self):
        self.assert_rejected([self.claim(evidence=".agents/runs/old/stdout.txt")])

    def test_legacy_artifact_reports_its_limited_scope(self):
        artifact = self.root / ".agents/runs/old/stdout.txt"
        artifact.parent.mkdir(parents=True)
        artifact.write_text("old output\n", encoding="utf-8")
        result = self.claim(evidence=".agents/runs/old/stdout.txt")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(any("unverified" in warning for warning in json.loads(result.stdout)["warnings"]))

    def test_invalid_json_rejected_everywhere(self):
        self.manifest.write_text("broken {", encoding="utf-8")
        self.assert_rejected(self.entry_results())

    def test_legacy_summary_only_stderr_remains_legal(self):
        self.edit_manifest(lambda p: (p.pop("stderr_path"), p["sha256"].pop("stderr")))
        result = self.entry_results()[0]
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_project_relative_output_paths_remain_legal(self):
        self.edit_manifest(lambda p: p.update(
            stdout_path=".agent-state/runs/proof/outputs/stdout.txt",
            stderr_path=".agent-state/runs/proof/outputs/stderr.txt"))
        for result in self.entry_results():
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class ExistingContracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1 existing ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_closeout_caller_accepts_no_applicable_claims(self):
        (self.root / "progress.md").write_text("# Notes\nNo command claims.\n", encoding="utf-8")
        closeout = load_module(SCRIPTS / "validate-task-closeout.py")
        checks, errors = {}, []
        closeout.run_fact_domain_validators_once(
            [("claim_evidence", [sys.executable, str(SCRIPTS / "validate-claim-evidence.py"),
                                 "--root", str(self.root), "--format", "json"])],
            self.root, checks, errors,
        )
        self.assertEqual(errors, [], str(checks))
        self.assertNotEqual(checks["claim_evidence"]["details"]["status"], "pass")
        self.assertEqual(checks['claim_evidence']['status'], 'skipped')


class M2CloseoutCompatibility(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='m1 m2 closeout ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        fixtures = load_module(PACK / 'project/.agents/evals/behavior/run_behavior_evals.py')
        # Reuse the existing strict fixture. Its authorization/reviewer metadata
        # is synthetic fixture data, never permission to perform those actions.
        fixtures.closeout_fixture(self.root, 'valid')
        probe = self.root / 'probe.py'
        probe.write_text(
            "from pathlib import Path\np = Path(__file__).with_name('executions.txt')\n"
            "p.write_text(str(int(p.read_text()) + 1) if p.exists() else '1')\nprint('fixture checks passed')\n",
            encoding='utf-8')
        result = run_script('capture-run-command.py', '--root', self.root, '--run-id', 'shared',
                            '--', sys.executable, probe)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.relative = '.agent-state/runs/shared/manifest.json'
        self.manifest = self.root / self.relative
        for name in ('task_plan.md', 'progress.md'):
            path = self.root / name
            text = path.read_text(encoding='utf-8')
            if name == 'task_plan.md':
                text = text.split('## Acceptance Evidence Map', 1)[0]
            for suffix in ('manifest.json', 'api.txt', 'api-boundary.txt'):
                text = text.replace('.agent-state/runs/r1/' + suffix, self.relative)
            path.write_text(text, encoding='utf-8')
        # Current strict snapshot requires all three sources with matching IDs.
        (self.root / 'findings.md').write_text(
            '# Findings\n\n## Active Task Snapshot\n- Active task id: `20260611-closeout`\n'
            '\nReused deterministic closeout fixture; no real reviewer, commit, push or deployment.\n',
            encoding='utf-8')
        self.progress = self.root / 'progress.md'
        self.original = self.progress.read_text(encoding='utf-8')

    def closeout(self):
        result = run_script('validate-task-closeout.py', '--root', self.root, '--strict-trigger',
                            '--require-existing-artifacts', '--format', 'json')
        return result, json.loads(result.stdout)

    def assert_legal_start(self):
        result, payload = self.closeout()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload['status'], 'pass')
        self.assertTrue(payload['strict_required'])
        self.assertEqual(payload['checks']['claim_evidence']['details']['checks']
                         ['command_pass_evidence_manifest']['checked_rows'], 2)
        for heading in ('## Validation', '## Run Evidence', '## Acceptance Evidence'):
            self.assertNotIn(heading, self.original)
        self.assertNotIn('## Acceptance Evidence Map', (self.root / 'task_plan.md').read_text(encoding='utf-8'))
        self.assertEqual((self.root / 'executions.txt').read_text(), '1')

    def test_single_real_receipt_and_final_ledger_pass_strict_closeout(self):
        self.assert_legal_start()

    def test_prefixed_reference_fails_at_claim_consumer(self):
        self.assert_legal_start()
        target = 'other/' + self.relative
        self.assertTrue(self.manifest.is_file())
        self.assertFalse((self.root / target).exists())
        for evidence in (target, '`' + target + '`', '[receipt](' + target + ')'):
            with self.subTest(evidence=evidence):
                # Keep both the legal A1 receipt and the entire A2 row valid.
                changed = self.original.replace('manifest: ' + self.relative,
                                                'manifest: ' + self.relative + ' ' + evidence, 1)
                self.assertNotEqual(changed, self.original)
                self.progress.write_text(changed, encoding='utf-8')
                result, payload = self.closeout()
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(payload['status'], 'fail')
                claim = payload['checks']['claim_evidence']
                self.assertNotEqual(claim['returncode'], 0, str(claim))
                self.assertEqual(claim['status'], 'fail')
                self.assertEqual(claim['details']['status'], 'fail')
                self.assertIn(target, ' '.join(claim['details']['errors']))
        self.assertEqual((self.root / 'executions.txt').read_text(), '1')

    def test_bad_references_and_malformed_success_fail_at_claim_consumer(self):
        self.assert_legal_start()
        for suffix in ('.bak', 'l', '/extra'):
            with self.subTest(suffix=suffix):
                # Leave A2 and all prerequisites valid: the valid neighbor must
                # not mask the one malformed A1 reference in its cell.
                self.progress.write_text(self.original.replace(
                    'manifest: ' + self.relative,
                    'manifest: ' + self.relative + ' ' + self.relative + suffix, 1), encoding='utf-8')
                result, payload = self.closeout()
                self.assertNotEqual(result.returncode, 0, result.stdout)
                claim = payload['checks']['claim_evidence']
                self.assertEqual(claim['status'], 'fail')
                self.assertIn(self.relative + suffix, ' '.join(claim['details']['errors']))
        self.progress.write_text(self.original.replace(
            '\n## Verification Waivers', '\n| A3 | pytest PASS |\n\n## Verification Waivers'), encoding='utf-8')
        result, payload = self.closeout()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(payload['checks']['claim_evidence']['status'], 'fail')
        self.assertIn('unsupported table format', ' '.join(payload['checks']['claim_evidence']['details']['errors']))

    def test_missing_invalid_and_unexecuted_receipts_fail_at_claim_consumer(self):
        self.assert_legal_start()
        original_manifest = self.manifest.read_bytes()
        for kind in ('missing', 'invalid-json', 'tampered-stdout', 'unexecuted',
                     'skipped', 'waived', 'not-needed'):
            with self.subTest(kind=kind):
                self.manifest.write_bytes(original_manifest)
                payload = json.loads(original_manifest)
                if kind == 'missing':
                    self.manifest.unlink()
                elif kind == 'invalid-json':
                    self.manifest.write_text('{broken', encoding='utf-8')
                elif kind == 'tampered-stdout':
                    payload['sha256']['stdout'] = '0' * 64
                    self.manifest.write_text(json.dumps(payload), encoding='utf-8')
                elif kind == 'unexecuted':
                    payload.update(status='not_applicable', exit_code=None)
                    self.manifest.write_text(json.dumps(payload), encoding='utf-8')
                else:
                    payload.update(status=kind, exit_code=0)
                    self.manifest.write_text(json.dumps(payload), encoding='utf-8')
                    valid = run_script('validate-run-manifest.py', '--root', self.root,
                                       '--manifest', self.relative, '--strict-current',
                                       '--require-existing-artifacts', '--format', 'json')
                    self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
                    self.assertEqual(json.loads(valid.stdout)['runs'][0]['verified_streams'], ['stdout', 'stderr'])
                result, report = self.closeout()
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(report['checks']['claim_evidence']['status'], 'fail')
                if kind in ('skipped', 'waived', 'not-needed'):
                    self.assertIn('explicit pass/fail terminal status',
                                  ' '.join(report['checks']['claim_evidence']['details']['errors']))
        self.assertEqual((self.root / 'executions.txt').read_text(), '1')


class LegacyManifestContracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='m1 legacy ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_legacy_manifest_fixtures_keep_their_contract(self):
        fixtures = load_module(PACK / "project/.agents/evals/behavior/run_behavior_evals.py")
        for kind in ("valid", "run-relative-path", "scan-report-artifact", "tokenizer-artifact",
                     "missing-field", "missing-run-id", "missing-sha256", "path-escape",
                     "raw-secret-artifact", "unsupported-schema", "business-report-manifest"):
            with self.subTest(kind=kind):
                root = self.root / kind
                fixtures.run_manifest_fixture(root, kind)
                result = run_script("validate-run-manifest.py", "--root", root, "--run", "r1",
                                    "--strict-current", "--require-existing-artifacts", "--format", "json")
                expected_pass = kind in {"valid", "run-relative-path", "scan-report-artifact", "tokenizer-artifact"}
                self.assertEqual(result.returncode == 0, expected_pass, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
