from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import (
    authority_deployment_cli,
)
from tools.ghb_phase1b.authority_deployment import AuthorityDeploymentContract


def _contract() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-contract-v1",
        "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": "/run/ghb-stage-d/completion-authority.sock",
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": "/etc/ghb-stage-d/completion-authority.key-id",
        "service_uid_path": "/etc/ghb-stage-d/completion-authority.service.uid",
        "service_gid_path": "/etc/ghb-stage-d/completion-authority.service.gid",
        "client_uid_path": "/etc/ghb-stage-d/completion-authority.client.uid",
        "client_gid_path": "/etc/ghb-stage-d/completion-authority.client.gid",
        "socket_gid_path": "/etc/ghb-stage-d/completion-authority.socket-gid",
        "service_uid": 2000,
        "service_gid": 2000,
        "client_uid": 1000,
        "client_gid": 1000,
        "socket_access_gid": 1000,
        "socket_mode": "0660",
        "key_id": "sha256:" + "a" * 64,
        "ledger_record_type": "ghb-authority-ledger-event-v1",
        "digest": "",
    }
    return AuthorityDeploymentContract.from_mapping(body).as_mapping()


class AuthorityDeploymentCliTests(unittest.TestCase):
    def test_e4_initial_release_cli_is_the_only_noninjectable_release_surface(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            fixed_root = root / "fixed-root"
            output = root / "result.json"
            fixed_root.mkdir(mode=0o700)
            release_result = {
                "record_type": "stage_d_e4_initial_release_result_v1",
                "publication_status": "committed",
            }
            with mock.patch.object(
                authority_deployment_cli,
                "publish_e4_initial_release",
                return_value=release_result,
                create=True,
            ) as release:
                self.assertEqual(
                    authority_deployment_cli.main([
                        "e4-initial-release", "--fixed-root", str(fixed_root),
                        "--output", str(output),
                    ]),
                    0,
                )
            release.assert_called_once_with(fixed_root=fixed_root)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), release_result)
            for forbidden in ("--packet", "--authority", "--head", "--digest", "--test-only"):
                with self.subTest(forbidden=forbidden), redirect_stderr(
                    io.StringIO()
                ), self.assertRaises(SystemExit) as raised:
                    authority_deployment_cli.main(["e4-initial-release", forbidden, "x"])
                self.assertNotEqual(raised.exception.code, 0)

    def test_protocol_api_digest_command_and_bootstrap_are_retired(self) -> None:
        repository_root = Path(__file__).resolve().parents[3]
        command = repository_root / "tools/ghb_phase1b/authority_deployment_cli.py"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(
            SystemExit
        ) as raised:
            authority_deployment_cli.main(["protocol-api-digest"])
        self.assertNotEqual(raised.exception.code, 0)
        self.assertEqual(stdout.getvalue(), "")

        completed = subprocess.run(
            ["python3", str(command), "protocol-api-digest"],
            cwd=repository_root,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertFalse((repository_root / "tools/__init__.py").exists())
        self.assertFalse((repository_root / "tools/ghb_phase1b/protocol-api-digest").exists())

    def test_all_three_execution_anchor_operator_subcommands_are_explicit(self) -> None:
        for command in (
            "execution-anchor-current", "execution-anchor-prepare", "execution-anchor-commit"
        ):
            with self.subTest(command=command), self.assertRaises(SystemExit) as raised:
                authority_deployment_cli.main([command, "--help"])
            self.assertEqual(raised.exception.code, 0)

    def test_execution_anchor_subcommands_use_fixed_production_operations(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            binding_path = root / "binding.json"
            output_path = root / "output.json"
            binding_path.write_text(json.dumps({"closed": True}), encoding="utf-8")
            with mock.patch.object(
                authority_deployment_cli, "verify_current_external_execution_anchor",
                return_value={"publication_status": "committed"},
            ) as current:
                result = authority_deployment_cli.main(
                    ["execution-anchor-current", "--lock-root", str(root),
                     "--ledger-root", str(root), "--binding", str(binding_path),
                     "--output", str(output_path)]
                )
            self.assertEqual(result, 0)
            current.assert_called_once_with(
                lock_root=root, ledger_root=root, expected_binding={"closed": True}
            )

    def test_cli_passes_bounded_raw_fact_root_to_probe(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            contract_path = root_path / "contract.json"
            output_path = root_path / "evidence.json"
            raw_fact_root = root_path / "raw-facts"
            contract_path.write_text(
                json.dumps(_contract(), sort_keys=True), encoding="utf-8"
            )
            with mock.patch.object(
                authority_deployment_cli,
                "run_authority_deployment_probe",
                return_value={"status": "blocked"},
            ) as probe:
                result = authority_deployment_cli.main(
                    [
                        "--contract", str(contract_path),
                        "--output", str(output_path),
                        "--raw-fact-root", str(raw_fact_root),
                    ]
                )
            self.assertEqual(result, 0)
            probe.assert_called_once_with(
                mock.ANY,
                raw_fact_root=raw_fact_root,
            )
            self.assertEqual(json.loads(output_path.read_text()), {"status": "blocked"})


if __name__ == "__main__":
    unittest.main()
