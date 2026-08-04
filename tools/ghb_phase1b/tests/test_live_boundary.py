from __future__ import annotations

import hashlib
import json
import unittest
from unittest import mock
from pathlib import Path

from tools.ghb_phase1b.authorization import AuthorizationError, authorization_scope_digest
from tools.ghb_phase1b.codex_bridge import BRIDGE_MODEL, BRIDGE_REASONING_EFFORT
from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.live_boundary import (
    LiveBoundaryError,
    authorize_live_run,
    validate_live_boundary,
)
from tools.ghb_phase1b.manifest import build_stage_d_manifest, canonical_runtime_artifact_digest


def _digest(letter: str) -> str:
    return "sha256:" + letter * 64


def _review_record_digest() -> str:
    body = {
        "record_type": "stage_d_prelive_review",
        "suite_generation": "ghb-calibration-v2-g10",
        "verdict": "PASS",
        "unresolved_findings": [],
        "global_m0_independent_established": True,
        "attestation_allowed": True,
        "phase1b_ready": False,
        "review_digest": _digest("b"),
        "attestation_digest": _digest("d"),
        "verified_result_digest": _digest("c"),
        "reviewer_identity": "independent-reviewer",
        "stage_d_source_digest": stage_d_source_digest(Path.cwd()),
    }
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _frozen() -> FrozenInputs:
    return FrozenInputs(
        generation="ghb-calibration-v2-g10",
        implementation_commit="0" * 40,
        handoff_archive_digest=_digest("a"),
        review_digest=_digest("b"),
        result_digest=_digest("c"),
        attestation_digest=_digest("d"),
    )


def _packet() -> dict[str, object]:
    digest = _digest("e")
    source_digest = stage_d_source_digest(Path.cwd())
    bridge = str(Path.cwd() / "tools" / "ghb_phase1b" / "codex_bridge.py")
    endpoint_artifact = {"endpoint": "approved-endpoint", "protocol": "stage-d-bridge-v1"}
    configuration_artifact = {"model": "gpt-5.6-sol", "reasoning_effort": "high", "argv_mode": "closed"}
    resource_artifact = {"screen_trial_cap": 40, "formal_trial_cap": 120, "timeout_seconds": 900}
    value = {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
        "approved_executable": "/usr/bin/python3",
        "approved_argv": [
            "/usr/bin/python3",
            bridge,
            "--codex-executable",
            "/opt/codex",
            "--codex-home",
            "/opt/codex-home",
            "--codex-binary-digest",
            digest,
            "--codex-home-digest",
            _digest("f"),
            "--model",
            "gpt-5.6-sol",
            "--reasoning-effort",
            "high",
            "--timeout-seconds",
            "600",
        ],
        "requested_model": "gpt-5.6-sol",
        "accepted_model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "endpoint": "approved-endpoint",
        "provider_observation": {
            "provider_epoch": {
                "availability": "unavailable",
                "value": None,
                "source": "openai-public-surface-does-not-expose-immutable-epoch",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57Z",
                "source": "operator-observed",
            },
        },
        "model_digest": digest,
        "endpoint_digest": canonical_runtime_artifact_digest(endpoint_artifact),
        "configuration_digest": canonical_runtime_artifact_digest(configuration_artifact),
        "resource_contract_digest": canonical_runtime_artifact_digest(resource_artifact),
        "codex_binary_digest": digest,
        "codex_home_digest": _digest("f"),
        "stage_d_source_digest": source_digest,
        "stage_d_prelive_review_digest": _review_record_digest(),
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "approval-1",
        "authorization_phase": "canary",
        "authorization_valid_from_utc": "2026-08-04T14:00:00Z",
        "authorization_expires_at_utc": "2026-08-05T14:00:00Z",
        "authorization_scope_digest": _digest("9"),
        "single_use_nonce": "nonce-stage-d-live-boundary-1",
        "predecessor_receipt_digest": None,
        "predecessor_review_digest": None,
        "user_authorized": True,
    }
    value["authorization_scope_digest"] = authorization_scope_digest(value)
    return value


def _runtime_artifacts() -> dict[str, object]:
    return {
        "endpoint": {"endpoint": "approved-endpoint", "protocol": "stage-d-bridge-v1"},
        "configuration": {"model": "gpt-5.6-sol", "reasoning_effort": "high", "argv_mode": "closed"},
        "resource": {"screen_trial_cap": 40, "formal_trial_cap": 120, "timeout_seconds": 900},
    }


def _manifest(packet: dict[str, object]) -> dict[str, object]:
    return build_stage_d_manifest(
        frozen=_frozen(),
        experiment_generation=str(packet["experiment_generation"]),
        model=str(packet["accepted_model"]),
        model_digest=str(packet["model_digest"]),
        endpoint_digest=str(packet["endpoint_digest"]),
        configuration_digest=str(packet["configuration_digest"]),
        provider_observation=packet["provider_observation"],
        resource_contract_digest=str(packet["resource_contract_digest"]),
        reasoning_effort=str(packet["reasoning_effort"]),
        codex_binary_digest=str(packet["codex_binary_digest"]),
        codex_home_digest=str(packet["codex_home_digest"]),
        stage_d_source_digest=str(packet["stage_d_source_digest"]),
        stage_d_prelive_review_digest=str(packet["stage_d_prelive_review_digest"]),
    )


def _review() -> dict[str, object]:
    return {
        "record_type": "stage_c_global_m0_review",
        "suite_generation": "ghb-calibration-v2-g10",
        "verdict": "PASS",
        "unresolved_findings": [],
        "global_m0_independent_established": True,
        "attestation_allowed": True,
        "phase1b_ready": False,
        "review_digest": _digest("b"),
        "attestation_digest": _digest("d"),
        "verified_result_digest": _digest("c"),
        "reviewer_identity": "independent-reviewer",
        "record_type": "stage_d_prelive_review",
        "review_record_digest": _review_record_digest(),
        "stage_d_source_digest": stage_d_source_digest(Path.cwd()),
    }


class LiveBoundaryTests(unittest.TestCase):
    def test_valid_packet_manifest_and_argv_are_bound(self) -> None:
        packet = _packet()
        result = validate_live_boundary(
            manifest=_manifest(packet),
            authorization_packet=packet,
            adapter_argv=tuple(packet["approved_argv"]),
        )
        self.assertEqual(result["authorization_id"], "approval-1")
        self.assertEqual(result["trial_cap"], 120)
        self.assertEqual(result["experiment_generation"], packet["experiment_generation"])
        self.assertEqual(result["model"], packet["accepted_model"])

    def test_experiment_generation_and_model_drift_are_rejected(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        manifest["experiment_generation"] = "ghb-stage-d-g10-other-e1"
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )
        manifest = _manifest(packet)
        manifest["model"] = "gpt-5.6-other"
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_manifest_digest_drift_is_rejected(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        manifest["model_digest"] = _digest("9")
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_adapter_argv_drift_is_rejected(self) -> None:
        packet = _packet()
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=packet,
                adapter_argv=("/usr/bin/true", "--fixed"),
            )

    def test_missing_packet_is_fail_closed(self) -> None:
        packet = _packet()
        with self.assertRaises((LiveBoundaryError, AuthorizationError)):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=None,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_runtime_artifacts_are_required_for_live_authorization(self) -> None:
        packet = _packet()
        with self.assertRaises(LiveBoundaryError):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_runtime_artifact_content_drift_is_rejected(self) -> None:
        packet = _packet()
        artifacts = _runtime_artifacts()
        artifacts["configuration"] = {
            **artifacts["configuration"],
            "argv_mode": "unbounded",
        }
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaises(LiveBoundaryError):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=_review(),
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_artifacts=artifacts,
                )

    def test_authorize_rejects_stale_prelive_review_digest(self) -> None:
        packet = _packet()
        review = _review()
        review["review_record_digest"] = _digest("9")
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaises(LiveBoundaryError):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=review,
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_artifacts=_runtime_artifacts(),
                )

    def test_authorize_rejects_bridge_entrypoint_outside_source_root(self) -> None:
        packet = _packet()
        packet["approved_argv"] = list(packet["approved_argv"])
        packet["approved_argv"][1] = "/tmp/codex_bridge.py"
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaises(LiveBoundaryError):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=_review(),
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_artifacts=_runtime_artifacts(),
                )

    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorize_live_run_requires_preflight_and_source_closure(
        self,
        tree_check: mock.Mock,
        preflight: mock.Mock,
    ) -> None:
        preflight.return_value = {"authorized": True, "decision": "authorized"}
        packet = _packet()
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            return_value=packet["codex_binary_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_home",
            return_value=packet["codex_home_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_provider_home_shape",
            return_value={"digest": packet["codex_home_digest"]},
        ):
            permit = authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_artifacts=_runtime_artifacts(),
            )
        self.assertEqual(permit.boundary["authorization_id"], "approval-1")
        self.assertRegex(
            permit.boundary["read_scope_probe_digest"],
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertRegex(permit.boundary_digest, r"^sha256:[0-9a-f]{64}$")
        tree_check.assert_called_once()
        preflight.assert_called_once()

    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorized_boundary_is_deeply_immutable(
        self,
        _tree_check: mock.Mock,
        preflight: mock.Mock,
    ) -> None:
        preflight.return_value = {"authorized": True, "decision": "authorized"}
        packet = _packet()
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            return_value=packet["codex_binary_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_home",
            return_value=packet["codex_home_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_provider_home_shape",
            return_value={"digest": packet["codex_home_digest"]},
        ):
            permit = authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_artifacts=_runtime_artifacts(),
            )
        self.assertIsInstance(permit.boundary["approved_argv"], tuple)
        with self.assertRaises(TypeError):
            permit.boundary["approved_argv"][0] = "/bin/sh"  # type: ignore[index]

    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorize_live_run_rejects_preflight_not_authorized(
        self,
        _tree_check: mock.Mock,
        preflight: mock.Mock,
    ) -> None:
        preflight.return_value = {
            "authorized": False,
            "decision": "phase1b_not_authorized",
        }
        packet = _packet()
        with self.assertRaises(LiveBoundaryError):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=("/usr/bin/false", "--fixed"),
                runtime_artifacts=_runtime_artifacts(),
            )


if __name__ == "__main__":
    unittest.main()
