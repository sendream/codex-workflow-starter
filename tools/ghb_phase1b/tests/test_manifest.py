from __future__ import annotations

import unittest

from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.manifest import ManifestError, build_stage_d_manifest, validate_manifest
from tools.ghb_phase1b.generation_contract import SUCCESSOR_SOL_HIGH_GENERATION


class ManifestTests(unittest.TestCase):
    def _frozen(self) -> FrozenInputs:
        digest = "sha256:" + "a" * 64
        return FrozenInputs(
            generation="ghb-calibration-v2-g10",
            implementation_commit="0" * 40,
            handoff_archive_digest=digest,
            review_digest=digest,
            result_digest=digest,
            attestation_digest=digest,
        )

    def _provider_observation(self, digest: str) -> dict[str, object]:
        return {
            "provider_epoch": {
                "availability": "available",
                "value": "provider-epoch-1",
                "source": "operator-observed-provider-response",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57Z",
                "source": "operator-observed",
            },
        }

    def test_builds_exact_manifest_for_authorization_boundary(self) -> None:
        digest = "sha256:" + "b" * 64
        manifest = build_stage_d_manifest(
            frozen=self._frozen(),
            experiment_generation=SUCCESSOR_SOL_HIGH_GENERATION,
            model="gpt-5.6-sol",
            model_digest=digest,
            endpoint_digest=digest,
            configuration_digest=digest,
            provider_observation=self._provider_observation(digest),
            resource_contract_digest=digest,
            reasoning_effort="high",
            outer_executable_digest=digest,
            codex_binary_digest=digest,
            codex_home_digest=digest,
            stage_d_source_digest=digest,
            stage_d_prelive_review_digest=digest,
        )
        self.assertEqual(manifest["record_type"], "phase1b-experiment-manifest")
        self.assertEqual(manifest["trial_cap"], 120)
        self.assertEqual(set(manifest), {
            "record_type", "manifest_version", "suite_generation", "experiment_generation", "review_digest",
            "attestation_digest", "verified_result_digest", "model_digest", "model_digest_kind",
            "endpoint_digest", "configuration_digest", "provider_observation",
            "resource_contract_digest", "reasoning_effort", "outer_executable_digest", "codex_binary_digest",
            "codex_home_digest", "stage_d_source_digest", "model",
            "stage_d_prelive_review_digest", "authority_deployment_contract_digest",
            "authority_deployment_evidence_digest", "trial_cap",
        })

    def test_rejects_bad_cap_or_digest(self) -> None:
        digest = "sha256:" + "b" * 64
        with self.assertRaises(ManifestError):
            build_stage_d_manifest(
                frozen=self._frozen(), experiment_generation=SUCCESSOR_SOL_HIGH_GENERATION, model="gpt-5.6-sol", model_digest="bad", endpoint_digest=digest,
                configuration_digest=digest, provider_observation=self._provider_observation(digest), resource_contract_digest=digest,
                reasoning_effort="high", outer_executable_digest=digest, codex_binary_digest=digest,
                codex_home_digest=digest, stage_d_source_digest=digest,
                stage_d_prelive_review_digest=digest,
            )
        with self.assertRaises(ManifestError):
            build_stage_d_manifest(
                frozen=self._frozen(), experiment_generation=SUCCESSOR_SOL_HIGH_GENERATION, model="gpt-5.6-sol", model_digest=digest, endpoint_digest=digest,
                configuration_digest=digest, provider_observation=self._provider_observation(digest), resource_contract_digest=digest,
                reasoning_effort="high", outer_executable_digest=digest, codex_binary_digest=digest,
                codex_home_digest=digest, stage_d_source_digest=digest,
                stage_d_prelive_review_digest=digest, trial_cap=121,
            )

    def test_legacy_generation_is_rejected_at_manifest_boundary(self) -> None:
        digest = "sha256:" + "b" * 64
        with self.assertRaises(ManifestError):
            build_stage_d_manifest(
                frozen=self._frozen(),
                experiment_generation="ghb-stage-d-g10-terra-xhigh-legacy",
                model="gpt-5.6-terra",
                model_digest=digest,
                endpoint_digest=digest,
                configuration_digest=digest,
                provider_observation=self._provider_observation(digest),
                resource_contract_digest=digest,
                reasoning_effort="xhigh",
                outer_executable_digest=digest,
                codex_binary_digest=digest,
                codex_home_digest=digest,
                stage_d_source_digest=digest,
                stage_d_prelive_review_digest=digest,
            )

    def test_manifest_can_bind_unavailable_provider_epoch_observation(self) -> None:
        digest = "sha256:" + "b" * 64
        provider_observation = {
            "provider_epoch": {
                "availability": "unavailable",
                "value": None,
                "source": "openai-public-surface-does-not-expose-immutable-epoch",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57.138116Z",
                "source": "operator-observed",
            },
        }
        manifest = build_stage_d_manifest(
            frozen=self._frozen(),
            experiment_generation=SUCCESSOR_SOL_HIGH_GENERATION,
            model="gpt-5.6-sol",
            model_digest=digest,
            endpoint_digest=digest,
            configuration_digest=digest,
            provider_observation=provider_observation,
            resource_contract_digest=digest,
            reasoning_effort="high",
            outer_executable_digest=digest,
            codex_binary_digest=digest,
            codex_home_digest=digest,
            stage_d_source_digest=digest,
            stage_d_prelive_review_digest=digest,
        )
        self.assertEqual(
            manifest["provider_observation"]["provider_epoch"]["availability"],
            "unavailable",
        )

    def test_manifest_records_route_contract_kind_for_canary_only_binding(self) -> None:
        digest = "sha256:" + "b" * 64
        manifest = build_stage_d_manifest(
            frozen=self._frozen(),
            experiment_generation=SUCCESSOR_SOL_HIGH_GENERATION,
            model="gpt-5.6-sol",
            model_digest=digest,
            model_digest_kind="route-contract",
            endpoint_digest=digest,
            configuration_digest=digest,
            provider_observation=self._provider_observation(digest),
            resource_contract_digest=digest,
            reasoning_effort="high",
            outer_executable_digest=digest,
            codex_binary_digest=digest,
            codex_home_digest=digest,
            stage_d_source_digest=digest,
            stage_d_prelive_review_digest=digest,
        )
        self.assertEqual(manifest["model_digest_kind"], "route-contract")
        validate_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
