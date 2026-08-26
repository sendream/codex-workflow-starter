#!/usr/bin/env python3
"""Regression tests for the provenance-aware starter-pack entrypoint."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROVENANCE_SCRIPT = SCRIPT_DIR / "install-provenance.py"
WRAPPER_SCRIPT = SCRIPT_DIR / "install-starter-pack.sh"


class InstallProvenanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name)
        self.pack = self.root / "starter-pack"
        self.project = self.root / "project"
        self.pack.mkdir()
        (self.pack / "workflow.manifest.yaml").write_text(
            json.dumps({"manifestVersion": 1, "profiles": {}}) + "\n",
            encoding="utf-8",
        )
        (self.pack / "project").mkdir()
        (self.pack / "project" / "AGENTS.md").write_text("# test\n", encoding="utf-8")
        (self.project / ".agents").mkdir(parents=True)
        (self.project / ".agents" / "install-contract").write_text(
            "contract=installed-base\nwritten_by=apply-starter-pack.sh\n",
            encoding="utf-8",
        )

    def run_provenance(self, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, str(PROVENANCE_SCRIPT), *arguments],
            text=True,
            capture_output=True,
            check=False,
        )
        if check and result.returncode != 0:
            self.fail(
                f"provenance command failed ({result.returncode})\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        return result

    def test_write_is_deterministic_and_verify_detects_source_drift(self) -> None:
        write_args = (
            "write",
            "--pack-dir",
            str(self.pack),
            "--project-dir",
            str(self.project),
            "--profile",
            "base",
            "--profile",
            "full",
            "--profile",
            "full",
            "--hook-preset",
            "assist",
            "--hook-root-strategy",
            "workspace-absolute",
            "--merge-hooks",
            "--include-assurance-requested",
            "--global-dir-configured",
        )
        self.run_provenance(*write_args)
        provenance_path = self.project / ".agents" / "install-provenance.json"
        first_bytes = provenance_path.read_bytes()
        self.run_provenance(*write_args)
        self.assertEqual(first_bytes, provenance_path.read_bytes())

        payload = json.loads(first_bytes)
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["type"], "codex-workflow-install-provenance")
        self.assertEqual(payload["selection"]["profiles"], ["full"])
        self.assertEqual(payload["selection"]["hook_preset"], "assist")
        self.assertTrue(payload["selection"]["merge_hooks"])
        self.assertRegex(payload["starter"]["tree_sha256"], r"^[0-9a-f]{64}$")

        verify = self.run_provenance(
            "verify",
            "--pack-dir",
            str(self.pack),
            "--project-dir",
            str(self.project),
        )
        self.assertEqual(json.loads(verify.stdout)["status"], "pass")

        (self.pack / "project" / "AGENTS.md").write_text("# changed\n", encoding="utf-8")
        failed = self.run_provenance(
            "verify",
            "--pack-dir",
            str(self.pack),
            "--project-dir",
            str(self.project),
            check=False,
        )
        self.assertEqual(failed.returncode, 1)
        report = json.loads(failed.stdout)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("tree_sha256 mismatch" in item for item in report["errors"]))

    def test_backup_manifest_tracks_created_and_modified_provenance(self) -> None:
        runs = self.project / ".agent-state" / "runs"
        first_manifest = runs / "apply-starter-pack_1" / "backup-manifest.json"
        first_manifest.parent.mkdir(parents=True)
        first_manifest.write_text(
            json.dumps({"schema_version": 1, "project_dir": str(self.project.resolve()), "files": []}),
            encoding="utf-8",
        )
        self.run_provenance(
            "write",
            "--pack-dir",
            str(self.pack),
            "--project-dir",
            str(self.project),
            "--backup-manifest",
            str(first_manifest),
        )
        first_record = json.loads(first_manifest.read_text(encoding="utf-8"))["files"][-1]
        self.assertEqual(first_record["action"], "created")
        self.assertEqual(first_record["path"], ".agents/install-provenance.json")

        provenance_path = self.project / ".agents" / "install-provenance.json"
        old_bytes = provenance_path.read_bytes()
        second_manifest = runs / "apply-starter-pack_2" / "backup-manifest.json"
        second_manifest.parent.mkdir(parents=True)
        second_manifest.write_text(
            json.dumps({"schema_version": 1, "project_dir": str(self.project.resolve()), "files": []}),
            encoding="utf-8",
        )
        self.run_provenance(
            "write",
            "--pack-dir",
            str(self.pack),
            "--project-dir",
            str(self.project),
            "--profile",
            "full",
            "--backup-manifest",
            str(second_manifest),
        )
        second_record = json.loads(second_manifest.read_text(encoding="utf-8"))["files"][-1]
        self.assertEqual(second_record["action"], "modified")
        self.assertEqual(
            second_record["before_sha256"], hashlib.sha256(old_bytes).hexdigest()
        )
        backup_path = self.project / second_record["backup_path"]
        self.assertEqual(backup_path.read_bytes(), old_bytes)

    def test_wrapper_delegates_and_records_effective_selection(self) -> None:
        wrapper_pack = self.root / "wrapper-pack"
        scripts = wrapper_pack / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(PROVENANCE_SCRIPT, scripts / PROVENANCE_SCRIPT.name)
        shutil.copy2(WRAPPER_SCRIPT, scripts / WRAPPER_SCRIPT.name)
        os.chmod(scripts / WRAPPER_SCRIPT.name, 0o755)
        (wrapper_pack / "workflow.manifest.yaml").write_text(
            '{"manifestVersion": 1, "profiles": {"full": {}}}\n', encoding="utf-8"
        )
        (wrapper_pack / "project").mkdir()
        (wrapper_pack / "project" / "AGENTS.md").write_text("# wrapper\n", encoding="utf-8")

        stub = scripts / "apply-starter-pack.sh"
        stub.write_text(
            """#!/usr/bin/env bash
set -euo pipefail
project=""
dry=0
rollback=0
help=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-dir) project="$2"; shift 2 ;;
    --dry-run) dry=1; shift ;;
    --rollback) rollback=1; shift 2 ;;
    -h|--help) help=1; shift ;;
    --global-dir|--profile|--hook-preset|--hook-root-strategy) shift 2 ;;
    *) shift ;;
  esac
done
if [[ "$dry" -eq 1 || "$rollback" -eq 1 || "$help" -eq 1 ]]; then exit 0; fi
mkdir -p "$project/.agents" "$project/.agent-state/runs/apply-starter-pack_$(date -u +%Y%m%dT%H%M%SZ)"
printf 'contract=source-assurance\\nwritten_by=apply-starter-pack.sh\\n' >"$project/.agents/install-contract"
manifest=$(find "$project/.agent-state/runs" -type d -name 'apply-starter-pack_*' | LC_ALL=C sort | tail -n 1)/backup-manifest.json
python3 - "$manifest" "$project" <<'PY_STUB'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
path.write_text(json.dumps({"schema_version": 1, "project_dir": str(Path(sys.argv[2]).resolve()), "files": []}) + "\\n", encoding="utf-8")
PY_STUB
""",
            encoding="utf-8",
        )
        os.chmod(stub, 0o755)

        wrapper_project = self.root / "wrapper-project"
        result = subprocess.run(
            [
                "bash",
                str(scripts / WRAPPER_SCRIPT.name),
                "--project-dir",
                str(wrapper_project),
                "--profile",
                "full",
                "--merge-hooks",
                "--hook-preset",
                "assist",
                "--hook-root-strategy",
                "workspace-absolute",
                "--include-assurance",
                "--global-dir",
                str(self.root / "codex-home"),
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            self.fail(
                f"wrapper failed ({result.returncode})\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )

        payload = json.loads(
            (wrapper_project / ".agents" / "install-provenance.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(payload["contract"], "source-assurance")
        self.assertEqual(payload["selection"]["profiles"], ["full"])
        self.assertEqual(payload["selection"]["hook_preset"], "assist")
        self.assertEqual(
            payload["selection"]["hook_root_strategy"], "workspace-absolute"
        )
        self.assertTrue(payload["selection"]["merge_hooks"])
        self.assertTrue(payload["selection"]["include_assurance_requested"])
        self.assertTrue(payload["selection"]["global_dir_configured"])

        manifests = list(
            (wrapper_project / ".agent-state" / "runs").glob(
                "apply-starter-pack_*/backup-manifest.json"
            )
        )
        self.assertEqual(len(manifests), 1)
        records = json.loads(manifests[0].read_text(encoding="utf-8"))["files"]
        self.assertTrue(
            any(record.get("path") == ".agents/install-provenance.json" for record in records)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
