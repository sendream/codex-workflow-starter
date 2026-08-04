from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    AuthorityDeploymentContract,
    build_authority_probe_result,
    evaluate_rejection_matrix,
    merge_operator_observation,
    run_authority_deployment_probe,
)


def _contract_mapping() -> dict[str, object]:
    return {
        "record_type": "stage-d-authority-deployment-contract-v1",
        "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": "/run/ghb-stage-d/completion-authority.sock",
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": "/etc/ghb-stage-d/completion-authority.key-id",
        "peer_uid_path": "/etc/ghb-stage-d/completion-authority.uid",
        "peer_gid_path": "/etc/ghb-stage-d/completion-authority.gid",
        "socket_gid_path": "/etc/ghb-stage-d/completion-authority.socket-gid",
        "service_uid": 2000,
        "service_gid": 2000,
        "peer_uid": 1000,
        "peer_gid": 1000,
        "socket_access_gid": 1000,
        "socket_mode": "0660",
        "key_id": "sha256:" + "a" * 64,
        "ledger_record_type": "ghb-authority-ledger-event-v1",
        "digest": "",
    }


class AuthorityDeploymentContractTests(unittest.TestCase):
    def test_contract_round_trips_canonical_digest(self) -> None:
        value = _contract_mapping()
        contract = AuthorityDeploymentContract.from_mapping(value)
        self.assertEqual(contract.digest(), contract.as_mapping()["digest"])
        self.assertEqual(
            json.loads(contract.canonical_bytes().decode("utf-8")), contract.as_mapping()
        )

    def test_contract_rejects_secret_or_arbitrary_endpoint_fields(self) -> None:
        value = _contract_mapping()
        value["api_key"] = "secret"
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)

    def test_contract_rejects_same_service_and_peer_identity(self) -> None:
        value = _contract_mapping()
        value["peer_uid"] = value["service_uid"]
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)

    def test_contract_rejects_non_0660_socket_mode(self) -> None:
        value = _contract_mapping()
        value["socket_mode"] = "0600"
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)


class AuthorityDeploymentEvidenceTests(unittest.TestCase):
    def test_incomplete_rejection_matrix_is_blocked(self) -> None:
        matrix = evaluate_rejection_matrix({"wrong_service_uid": "pass"})
        self.assertEqual(matrix["status"], "blocked")
        self.assertIn("wrong_key_pin", matrix["missing"])

    def test_complete_rejection_matrix_can_pass(self) -> None:
        required = {
            "wrong_service_uid",
            "wrong_socket_access_gid",
            "wrong_peer_uid",
            "wrong_peer_gid",
            "wrong_key_pin",
            "writable_pin",
            "socket_mode_not_0660",
            "replaceable_parent",
            "ledger_chain_drift",
            "restart_replay",
        }
        matrix = evaluate_rejection_matrix({name: "pass" for name in required})
        self.assertEqual(matrix["status"], "pass")
        self.assertEqual(matrix["missing"], [])

    def test_probe_missing_socket_is_blocked_without_provider_fields(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "contract.json"
            path.write_bytes(contract.canonical_bytes())
            result = run_authority_deployment_probe(contract)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["credentials_read"])
        self.assertEqual(result["redaction_status"], "pass")
        self.assertNotIn("secret", json.dumps(result))

    def test_probe_result_requires_external_process_and_all_steps(self) -> None:
        result = build_authority_probe_result(
            contract_digest="sha256:" + "b" * 64,
            observed_external_process=True,
            steps={
                "probe": "pass",
                "prepare_commit_verify": "pass",
                "prepare_abort": "pass",
                "restart_replay": "pass",
            },
            rejection_matrix={
                name: "pass"
                for name in (
                    "wrong_service_uid",
                    "wrong_socket_access_gid",
                    "wrong_peer_uid",
                    "wrong_peer_gid",
                    "wrong_key_pin",
                    "writable_pin",
                    "socket_mode_not_0660",
                    "replaceable_parent",
                    "ledger_chain_drift",
                    "restart_replay",
                )
            },
        )
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["credentials_read"])

    def test_operator_observation_can_close_only_restart_and_rejection_evidence(self) -> None:
        base = build_authority_probe_result(
            contract_digest="sha256:" + "b" * 64,
            observed_external_process=True,
            steps={
                "probe": "pass",
                "prepare_commit_verify": "pass",
                "prepare_abort": "pass",
                "restart_replay": "not_observed",
            },
            rejection_matrix={},
        )
        observation = {
            "restart_replay": "pass",
            "rejection_matrix": {
                name: "pass"
                for name in (
                    "wrong_service_uid",
                    "wrong_socket_access_gid",
                    "wrong_peer_uid",
                    "wrong_peer_gid",
                    "wrong_key_pin",
                    "writable_pin",
                    "socket_mode_not_0660",
                    "replaceable_parent",
                    "ledger_chain_drift",
                    "restart_replay",
                )
            },
        }
        closed = merge_operator_observation(base, observation)
        self.assertEqual(closed["status"], "pass")
        self.assertTrue(closed["operator_observation_digest"].startswith("sha256:"))


if __name__ == "__main__":
    unittest.main()
