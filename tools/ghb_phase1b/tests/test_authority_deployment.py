from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    AuthorityDeploymentContract,
    build_authority_probe_result,
    build_observation_leaf,
    attach_external_attestation,
    evaluate_rejection_matrix,
    merge_operator_observation,
    run_authority_deployment_probe,
    verify_authority_deployment_binding,
    verify_authority_deployment_evidence,
)
from tools.ghb_phase1b.tests.test_live_boundary import _authority_bundle


def _fresh_attestation_window() -> tuple[str, str]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return (
        (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        (now + timedelta(minutes=55)).isoformat().replace("+00:00", "Z"),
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

    def test_contract_rejects_same_service_and_client_identity(self) -> None:
        value = _contract_mapping()
        value["client_uid"] = value["service_uid"]
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)

    def test_contract_exposes_distinct_service_and_client_identities(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        self.assertEqual(contract.service_uid, 2000)
        self.assertEqual(contract.service_gid, 2000)
        self.assertEqual(contract.client_uid, 1000)
        self.assertEqual(contract.client_gid, 1000)
        self.assertEqual(contract.socket_access_gid, contract.client_gid)

    def test_contract_rejects_non_0660_socket_mode(self) -> None:
        value = _contract_mapping()
        value["socket_mode"] = "0600"
        with self.assertRaises(AuthorityDeploymentError):
            AuthorityDeploymentContract.from_mapping(value)


class AuthorityDeploymentEvidenceTests(unittest.TestCase):
    def test_attach_external_attestation_uses_challenge_bound_service(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        contract = AuthorityDeploymentContract.from_mapping(contract_mapping)
        issued_at_utc, expires_at_utc = _fresh_attestation_window()
        challenge = {
            "challenge": "1" * 64,
            "issued_at_utc": issued_at_utc,
            "expires_at_utc": expires_at_utc,
            "ledger_head": "sha256:" + "e" * 64,
        }
        response = {
            **challenge,
            "signature": "f" * 64,
            "key_id": contract.key_id,
        }
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
        ) as authority_cls:
            authority_cls.return_value.attestation_challenge.return_value = challenge
            authority_cls.return_value.attest.return_value = response
            authority_cls.return_value.verify_attestation.return_value = {
                "attestation_ledger_head": challenge["ledger_head"]
            }
            result = attach_external_attestation(
                evidence,
                contract=contract,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )
        self.assertEqual(result["operator_attestation"]["challenge"], "1" * 64)
        authority_cls.return_value.attestation_challenge.assert_called_once()
        authority_cls.return_value.attest.assert_called_once()
        authority_cls.return_value.verify_attestation.assert_called_once()

    def test_trusted_binding_requires_external_attestation(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_binding(
                {"contract": contract_mapping, "evidence": evidence},
                require_pass=True,
                require_external_attestation=True,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )

    def test_attestation_payload_is_bound_to_source_and_runtime(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        evidence = dict(evidence)
        issued_at_utc, expires_at_utc = _fresh_attestation_window()
        evidence["operator_attestation"] = {
            "record_type": "stage-d-authority-attestation-v1",
            "schema_version": 1,
            "authority_id": contract_mapping["authority_id"],
            "algorithm": contract_mapping["algorithm"],
            "key_id": contract_mapping["key_id"],
            "contract_digest": contract_mapping["digest"],
            "evidence_body_digest": "sha256:" + "d" * 64,
            "source_digest": "sha256:" + "c" * 64,
            "runtime_commit": "1" * 40,
            "issued_at_utc": issued_at_utc,
            "expires_at_utc": expires_at_utc,
            "ledger_head": "sha256:" + "e" * 64,
            "challenge": "1" * 64,
            "signature": "f" * 64,
        }
        evidence_body = {
            key: value for key, value in evidence.items()
            if key not in {"digest", "operator_attestation"}
        }
        evidence["operator_attestation"]["evidence_body_digest"] = (
            "sha256:" + hashlib.sha256(
                json.dumps(evidence_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
        )
        evidence["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: value for key, value in evidence.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
        ) as authority_cls:
            authority_cls.return_value.verify_attestation.return_value = {
                "ledger_head": "sha256:" + "e" * 64,
                "key_id": contract_mapping["key_id"],
            }
            result = verify_authority_deployment_binding(
                {"contract": contract_mapping, "evidence": evidence},
                require_pass=True,
                require_external_attestation=True,
                source_digest="sha256:" + "c" * 64,
                runtime_commit="1" * 40,
            )
        self.assertEqual(result["status"], "pass")
        authority_cls.assert_called_once()
        authority_cls.return_value.verify_attestation.assert_called_once()

    def test_observation_leaf_rejects_boolean_only_evidence(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_observation_leaf(
                name="probe",
                outcome="pass",
                source="live-authority",
                evidence={"kind": "probe", "observed": True},
            )

    def test_observation_leaf_requires_typed_raw_facts_for_pass(self) -> None:
        evidence = {
            "kind": "probe",
            "observed": True,
            "execution_id": "probe-12345678",
            "captured_by": "authority-probe-host",
            "fact_record_type": "stage-d-authority-raw-fact-v1",
            "facts": {"reason_code": "claimed"},
            "fact_digest": "sha256:" + "0" * 64,
        }
        with self.assertRaises(AuthorityDeploymentError):
            build_observation_leaf(
                name="probe", outcome="pass", source="live-authority", evidence=evidence
            )

    def test_incomplete_rejection_matrix_is_blocked(self) -> None:
        matrix = evaluate_rejection_matrix({"wrong_service_uid": "pass"})
        self.assertEqual(matrix["status"], "blocked")
        self.assertIn("wrong_key_pin", matrix["missing"])

    def test_bare_rejection_statuses_cannot_pass(self) -> None:
        required = {
            "wrong_service_uid",
            "wrong_socket_access_gid",
            "wrong_client_uid",
            "wrong_client_gid",
            "wrong_key_pin",
            "writable_pin",
            "socket_mode_not_0660",
            "replaceable_parent",
            "ledger_chain_drift",
            "restart_replay",
        }
        matrix = evaluate_rejection_matrix({name: "pass" for name in required})
        self.assertEqual(matrix["status"], "blocked")
        self.assertNotEqual(matrix["missing"], [])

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

    def test_live_probe_separates_service_and_client_identity_pins(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        fake = mock.Mock()
        fake.probe_details.side_effect = [
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "1" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "3" * 64},
        ]
        fake.prepare.side_effect = ["commit-token", "abort-token"]
        fake.commit.return_value = "signature"
        with mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority",
            return_value=fake,
        ) as authority_cls:
            result = run_authority_deployment_probe(contract)
        authority_cls.assert_called_once_with(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        self.assertEqual(result["status"], "blocked")

    def test_live_probe_uses_socket_ledger_heads_not_private_ledger_file(self) -> None:
        fake = mock.Mock()
        fake.probe_details.side_effect = [
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "1" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "2" * 64},
            {"ready": True, "append_only": True, "ledger_head": "sha256:" + "3" * 64},
        ]
        fake.prepare.side_effect = ["commit-token", "abort-token"]
        fake.commit.return_value = "signature"
        with tempfile.TemporaryDirectory() as raw:
            socket_path = Path(raw) / "authority.sock"
            import socket

            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(socket_path))
            mapping = _contract_mapping()
            mapping["socket_path"] = str(socket_path)
            contract = AuthorityDeploymentContract.from_mapping(mapping)
            with mock.patch(
                "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority",
                return_value=fake,
            ), mock.patch(
                "tools.ghb_phase1b.authority_deployment._file_digest",
                side_effect=AssertionError("private ledger file must not be read"),
                create=True,
            ):
                result = run_authority_deployment_probe(
                    contract, raw_fact_root=Path(raw)
                )
            server.close()

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(
            result["steps"]["prepare_commit_verify"]["evidence"]["facts"]["ledger_before_digest"],
            "sha256:" + "1" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_commit_verify"]["evidence"]["facts"]["ledger_after_digest"],
            "sha256:" + "2" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_abort"]["evidence"]["facts"]["ledger_before_digest"],
            "sha256:" + "2" * 64,
        )
        self.assertEqual(
            result["steps"]["prepare_abort"]["evidence"]["facts"]["ledger_after_digest"],
            "sha256:" + "3" * 64,
        )

    def test_probe_result_rejects_bare_status_strings(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_authority_probe_result(
                contract_digest="sha256:" + "b" * 64,
                observed_external_process=True,
                steps={
                    "probe": "pass",
                    "prepare_commit_verify": "pass",
                    "prepare_abort": "pass",
                    "restart_replay": "pass",
                },
                rejection_matrix={},
            )

    def test_probe_result_requires_immutable_observation_leaves(self) -> None:
        with self.assertRaises(AuthorityDeploymentError):
            build_authority_probe_result(
                contract_digest="sha256:" + "b" * 64,
                observed_external_process=True,
                steps={},
                rejection_matrix={},
            )

    def test_verifier_rejects_status_only_forgery(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        result = run_authority_deployment_probe(contract)
        forged = dict(result)
        forged["status"] = "pass"
        forged["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: value for key, value in forged.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_evidence(forged)

    def test_verifier_accepts_tracked_blocked_evidence_shape(self) -> None:
        path = (
            Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-authority-deployment-evidence.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(verify_authority_deployment_evidence(value), value)

    def test_verifier_rejects_missing_optional_attestation_field(self) -> None:
        path = (
            Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-authority-deployment-evidence.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        forged = dict(value)
        forged.pop("operator_attestation", None)
        forged["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: item for key, item in forged.items() if key != "digest"},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_evidence(forged)

    def test_binding_rejects_blocked_bundle_when_pass_is_required(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        evidence = run_authority_deployment_probe(contract)
        with self.assertRaises(AuthorityDeploymentError):
            verify_authority_deployment_binding(
                {"contract": contract.as_mapping(), "evidence": evidence}
            )
        result = verify_authority_deployment_binding(
            {"contract": contract.as_mapping(), "evidence": evidence},
            require_pass=False,
        )
        self.assertEqual(result["status"], "blocked")

    def test_operator_observation_can_close_only_restart_and_rejection_evidence(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        base = run_authority_deployment_probe(contract)
        observation = {
            "restart_replay": "pass",
            "rejection_matrix": {},
        }
        with self.assertRaises(AuthorityDeploymentError):
            merge_operator_observation(base, observation)

    def test_rejection_matrix_with_unattempted_cases_cannot_pass(self) -> None:
        contract = AuthorityDeploymentContract.from_mapping(_contract_mapping())
        base = run_authority_deployment_probe(contract)
        with tempfile.TemporaryDirectory() as raw:
            raw_root = Path(raw)
            matrix = {}
            for case in (
                "wrong_service_uid", "wrong_socket_access_gid", "wrong_client_uid",
                "wrong_client_gid", "wrong_key_pin", "writable_pin",
                "socket_mode_not_0660", "replaceable_parent", "ledger_chain_drift",
                "restart_replay",
            ):
                facts = {
                    "case": case,
                    "request_digest": "sha256:" + "b" * 64,
                    "reason_code": "rejected",
                    "attempted": False,
                    "accepted": False,
                }
                evidence = {
                    "kind": f"test-{case}",
                    "observed": True,
                    "execution_id": "operator-test-0001",
                    "captured_by": "operator-verifier",
                    "fact_record_type": "stage-d-authority-raw-fact-v1",
                    "facts": facts,
                    "fact_digest": "sha256:" + hashlib.sha256(
                        json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()
                    ).hexdigest(),
                }
                raw_body = {
                    "record_type": "stage-d-authority-raw-fact-v1",
                    "name": case,
                    "execution_id": "operator-test-0001",
                    "captured_by": "operator-verifier",
                    "facts": facts,
                }
                raw_digest = "sha256:" + hashlib.sha256(
                    json.dumps(raw_body, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest()
                path = raw_root / f"{case}.json"
                path.write_text(
                    json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":")),
                    encoding="utf-8",
                )
                evidence["raw_fact_path"] = str(path)
                evidence["raw_fact_digest"] = raw_digest
                matrix[case] = build_observation_leaf(
                    name=case,
                    outcome="pass",
                    source="operator-observed",
                    evidence=evidence,
                    rejection=True,
                )
            result = evaluate_rejection_matrix(matrix)
        self.assertEqual(result["status"], "blocked")

    def test_operator_restart_observation_can_close_a_passing_probe(self) -> None:
        contract_mapping, evidence = _authority_bundle()
        contract = AuthorityDeploymentContract.from_mapping(contract_mapping)
        original = evidence["steps"]["restart_replay"]
        facts = dict(original["evidence"]["facts"])
        execution_id = str(original["evidence"]["execution_id"])
        with tempfile.TemporaryDirectory() as raw:
            raw_path = Path(raw) / "restart-replay.json"
            raw_body = {
                "record_type": "stage-d-authority-raw-fact-v1",
                "name": "restart_replay",
                "execution_id": execution_id,
                "captured_by": "operator-verifier",
                "facts": facts,
            }
            raw_digest = "sha256:" + hashlib.sha256(
                json.dumps(raw_body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            raw_path.write_text(
                json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            operator_evidence = {
                "kind": "operator-restart-replay",
                "observed": True,
                "execution_id": execution_id,
                "captured_by": "operator-verifier",
                "fact_record_type": "stage-d-authority-raw-fact-v1",
                "facts": facts,
                "fact_digest": "sha256:" + hashlib.sha256(
                    json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                "raw_fact_path": str(raw_path),
                "raw_fact_digest": raw_digest,
            }
            operator_leaf = build_observation_leaf(
                name="restart_replay",
                outcome="pass",
                source="operator-observed",
                evidence=operator_evidence,
            )
            observation = {
                "restart_replay": operator_leaf,
                "rejection_matrix": evidence["rejection_matrix"]["observed"],
            }
            merged = merge_operator_observation(
                evidence,
                observation,
                contract=contract,
            )
        self.assertEqual(merged["status"], "pass")


if __name__ == "__main__":
    unittest.main()
