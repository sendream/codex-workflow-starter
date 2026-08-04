from __future__ import annotations

import unittest

from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.manifest import ManifestError, build_stage_d_manifest, validate_manifest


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

    def test_builds_exact_manifest_for_authorization_boundary(self) -> None:
        digest = "sha256:" + "b" * 64
        manifest = build_stage_d_manifest(
            frozen=self._frozen(),
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            model="gpt-5.6-sol",
            model_digest=digest,
            endpoint_digest=digest,
            configuration_digest=digest,
            provider_epoch="provider-epoch-1",
            resource_contract_digest=digest,
            reasoning_effort="high",
            codex_binary_digest=digest,
            codex_home_digest=digest,
            stage_d_source_digest=digest,
            stage_d_prelive_review_digest=digest,
        )
        self.assertEqual(manifest["record_type"], "phase1b-experiment-manifest")
        self.assertEqual(manifest["trial_cap"], 120)
        self.assertEqual(set(manifest), {
            "record_type", "manifest_version", "suite_generation", "experiment_generation", "review_digest",
            "attestation_digest", "verified_result_digest", "model_digest",
            "endpoint_digest", "configuration_digest", "provider_epoch",
            "resource_contract_digest", "reasoning_effort", "codex_binary_digest",
            "codex_home_digest", "stage_d_source_digest", "model",
            "stage_d_prelive_review_digest", "trial_cap",
        })

    def test_rejects_bad_cap_or_digest(self) -> None:
        digest = "sha256:" + "b" * 64
        with self.assertRaises(ManifestError):
            build_stage_d_manifest(
                frozen=self._frozen(), experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1", model="gpt-5.6-sol", model_digest="bad", endpoint_digest=digest,
                configuration_digest=digest, provider_epoch="p", resource_contract_digest=digest,
                reasoning_effort="high", codex_binary_digest=digest,
                codex_home_digest=digest, stage_d_source_digest=digest,
                stage_d_prelive_review_digest=digest,
            )
        with self.assertRaises(ManifestError):
            build_stage_d_manifest(
                frozen=self._frozen(), experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1", model="gpt-5.6-sol", model_digest=digest, endpoint_digest=digest,
                configuration_digest=digest, provider_epoch="p", resource_contract_digest=digest,
                reasoning_effort="high", codex_binary_digest=digest,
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
                provider_epoch="provider-epoch-legacy",
                resource_contract_digest=digest,
                reasoning_effort="xhigh",
                codex_binary_digest=digest,
                codex_home_digest=digest,
                stage_d_source_digest=digest,
                stage_d_prelive_review_digest=digest,
            )


if __name__ == "__main__":
    unittest.main()
