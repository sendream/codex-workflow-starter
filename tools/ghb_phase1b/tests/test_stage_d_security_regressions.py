from __future__ import annotations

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
from tools.ghb_phase1b.live_boundary import LiveRunPermit, consume_live_permit, _PERMIT_SEAL, _canonical_digest
from tools.ghb_phase1b.tests.test_authorization_packet import _packet
from tools.ghb_phase1b.tests.test_live_boundary import _runtime_artifacts


class StageDSecurityRegressionTests(unittest.TestCase):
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
