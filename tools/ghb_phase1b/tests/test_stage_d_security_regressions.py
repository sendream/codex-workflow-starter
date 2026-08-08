from __future__ import annotations

import hashlib
import json
import unittest
import tempfile
import os
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b.authorization import (
    AuthorizationError,
    authorization_scope_digest,
    validate_authorization_packet,
)
from tools.ghb_phase1b.manifest import (
    ManifestError,
    canonical_runtime_artifact_digest,
    validate_runtime_artifacts,
)
from tools.ghb_phase1b.generation_contract import SUCCESSOR_SOL_HIGH_GENERATION
from tools.ghb_phase1b.generation_termination import (
    validate_generation_termination_record,
)
from tools.ghb_phase1b.live_boundary import LiveRunPermit, consume_live_permit, _PERMIT_SEAL, _canonical_digest
from tools.ghb_phase1b.transport_canary import (
    validate_historical_canary_evidence,
    validate_persisted_transport_canary_report,
)
from tools.ghb_phase1b.tests.test_authorization_packet import _packet
from tools.ghb_phase1b.tests.test_live_boundary import _runtime_artifacts


class StageDSecurityRegressionTests(unittest.TestCase):
    @staticmethod
    def _json_digest(value: object) -> str:
        payload = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(payload).hexdigest()

    def test_expired_canary_authorization_is_rejected(self) -> None:
        value = _packet()
        value["authorization_valid_from_utc"] = "2020-01-01T00:00:00Z"
        value["authorization_expires_at_utc"] = "2020-01-02T00:00:00Z"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_future_canary_authorization_is_rejected(self) -> None:
        value = _packet()
        value["authorization_valid_from_utc"] = "2099-01-01T00:00:00Z"
        value["authorization_expires_at_utc"] = "2099-01-02T00:00:00Z"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_endpoint_url_or_token_shape_is_rejected(self) -> None:
        value = _packet()
        value["endpoint"] = "https://api.example.test/v1?api_key=secret"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_available_epoch_cannot_use_unavailable_sentinel(self) -> None:
        value = _packet()
        value["provider_observation"]["provider_epoch"] = {
            "availability": "available",
            "value": "unavailable",
            "source": "operator-observed",
        }
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_authorization_requires_outer_executable_digest(self) -> None:
        value = _packet()
        value.pop("outer_executable_digest")
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_runtime_artifact_protocol_is_authoritative(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        artifacts["endpoint"]["protocol"] = "wrong-protocol"
        value["endpoint_digest"] = canonical_runtime_artifact_digest(artifacts["endpoint"])
        value["configuration_digest"] = canonical_runtime_artifact_digest(artifacts["configuration"])
        value["resource_contract_digest"] = canonical_runtime_artifact_digest(artifacts["resource"])
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_runtime_artifact_rejects_secret_fields(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        artifacts["configuration"]["client_secret"] = "must-not-be-accepted"
        value["endpoint_digest"] = canonical_runtime_artifact_digest(artifacts["endpoint"])
        value["configuration_digest"] = canonical_runtime_artifact_digest(artifacts["configuration"])
        value["resource_contract_digest"] = canonical_runtime_artifact_digest(artifacts["resource"])
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_runtime_artifact_rejects_network_policy_widening(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        policy = dict(artifacts["configuration"]["network_policy"])
        policy["allowed_domains"] = ["api.openai.com", "example.com"]
        artifacts["configuration"]["network_policy"] = policy
        value["configuration_digest"] = canonical_runtime_artifact_digest(
            artifacts["configuration"]
        )
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_e2_cannot_be_reopened_with_moved_replay_root_or_fresh_evidence(self) -> None:
        value = _packet()
        value["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        value["single_use_nonce"] = "fresh-e3-shaped-nonce-for-revoked-e2"
        value["replay_registry_path"] = "/tmp/moved-e2-replay-root/fresh.used"
        value["authority_deployment_evidence_digest"] = "sha256:" + "7" * 64
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_e2_receipt_and_attestation_digests_cannot_be_e3_predecessors(self) -> None:
        termination = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-generation-termination.json"
            ).read_text(encoding="utf-8")
        )
        value = _packet()
        value["predecessor_receipt_digest"] = termination["source_report_digest"]
        value["predecessor_review_digest"] = termination["record_digest"]
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_historical_e2_report_parses_but_live_authorization_denies_e2(self) -> None:
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        termination = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-generation-termination.json"
            ).read_text(encoding="utf-8")
        )
        source_record = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-source-record.json"
            ).read_text(encoding="utf-8")
        )
        report["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        source_record["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        report["source_report_digest"] = self._json_digest(source_record)
        pretermination = dict(report)
        pretermination.pop("report_digest")
        pretermination["generation_termination_digest"] = None
        termination.update(
            {
                "experiment_generation": SUCCESSOR_SOL_HIGH_GENERATION,
                "source_report_digest": report["source_report_digest"],
                "failure_event_digest": self._json_digest(pretermination),
            }
        )
        termination_body = dict(termination)
        termination_body.pop("record_digest")
        termination["record_digest"] = self._json_digest(termination_body)
        report["generation_termination_digest"] = termination["record_digest"]
        report_body = dict(report)
        report_body.pop("report_digest")
        report["report_digest"] = self._json_digest(report_body)

        validate_persisted_transport_canary_report(
            report,
            expected_source_digest=report["stage_d_source_digest"],
            expected_verification_source_digest=report["verification_source_digest"],
            expected_source_record_digest=report["source_report_digest"],
        )
        validate_generation_termination_record(termination)
        validate_historical_canary_evidence(
            report,
            termination,
            expected_verification_source_digest=report["verification_source_digest"],
            expected_source_record_digest=report["source_report_digest"],
        )

        live_packet = _packet()
        live_packet["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        live_packet["single_use_nonce"] = "new-nonce-does-not-reopen-historical-e2"
        live_packet["replay_registry_path"] = "/tmp/new-e2-root/replay.used"
        live_packet["authorization_scope_digest"] = authorization_scope_digest(live_packet)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(live_packet)

    def test_live_nonce_replay_is_rejected_after_in_process_state_is_lost(self) -> None:
        import tools.ghb_phase1b.live_boundary as live_boundary
        import tools.ghb_phase1b.generation_termination as generation_termination

        with tempfile.TemporaryDirectory() as raw:
            with mock.patch.object(generation_termination, "authority_root", return_value=Path(raw)):
                boundary = MappingProxyType({
                "implementation_commit": "0" * 40,
                "stage_d_source_digest": "sha256:" + "a" * 64,
                "experiment_generation": "ghb-stage-d-g10-test-security-e1",
                "authorization_phase": "canary",
                "authorization_id": "security-regression",
                "authorization_valid_from_utc": "2020-01-01T00:00:00Z",
                "authorization_expires_at_utc": "2099-01-01T00:00:00Z",
                "single_use_nonce": "nonce-persistent-regression-1234",
                "replay_registry_path": str(Path(raw) / "nonce.used"),
                "runtime_commit": "0" * 40,
            })
                permit = LiveRunPermit(
                    boundary=boundary,
                    boundary_digest=_canonical_digest(dict(boundary)),
                    manifest_digest="sha256:" + "b" * 64,
                    source_commit="0" * 40,
                    stage_d_source_digest="sha256:" + "a" * 64,
                    preflight_digest="sha256:" + "c" * 64,
                    _seal=_PERMIT_SEAL,
                )
                live_boundary._CONSUMED_NONCES.clear()
                consume_live_permit(permit, phase="canary")
                live_boundary._CONSUMED_NONCES.clear()
                with self.assertRaises(Exception):
                    consume_live_permit(permit, phase="canary")

    def test_live_permit_expiry_is_rechecked_at_consumption(self) -> None:
        from tools.ghb_phase1b.live_boundary import LiveBoundaryError

        with tempfile.TemporaryDirectory() as raw:
            boundary = MappingProxyType({
                "implementation_commit": "0" * 40,
                "stage_d_source_digest": "sha256:" + "a" * 64,
                "experiment_generation": "ghb-stage-d-g10-test-security-e1",
                "authorization_phase": "canary",
                "authorization_id": "security-regression",
                "authorization_valid_from_utc": "2020-01-01T00:00:00Z",
                "authorization_expires_at_utc": "2020-01-02T00:00:00Z",
                "single_use_nonce": "nonce-expiry-regression-1234",
                "replay_registry_path": str(Path(raw) / "nonce.used"),
                "runtime_commit": "0" * 40,
            })
            permit = LiveRunPermit(
                boundary=boundary,
                boundary_digest=_canonical_digest(dict(boundary)),
                manifest_digest="sha256:" + "b" * 64,
                source_commit="0" * 40,
                stage_d_source_digest="sha256:" + "a" * 64,
                preflight_digest="sha256:" + "c" * 64,
                _seal=_PERMIT_SEAL,
            )
            with self.assertRaises(LiveBoundaryError):
                consume_live_permit(permit, phase="canary")


if __name__ == "__main__":
    unittest.main()
