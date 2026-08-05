from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import authority_deployment_cli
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
