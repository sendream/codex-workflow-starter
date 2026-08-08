from __future__ import annotations

import unittest

from tools.ghb_phase1b.provider_evidence import (
    ProviderEvidenceError,
    validate_operator_risk_provider_boundary,
    validate_retained_nonsecret_acquisition_artifact_digest,
)


class OperatorRiskProviderBoundaryTests(unittest.TestCase):
    def test_accepts_only_the_bounded_unavailable_status_claim_and_method(self) -> None:
        result = validate_operator_risk_provider_boundary(
            provider_evidence_status="backend-and-epoch-unavailable",
            claim=(
                "short-lived-same-route-risk-accepted-not-provider-freshness-"
                "or-backend-identity"
            ),
            collection_method=(
                "same-frozen-route-nonsecret-host-operator-facts-v1"
            ),
        )

        self.assertEqual(
            result,
            {
                "provider_evidence_status": "backend-and-epoch-unavailable",
                "claim": (
                    "short-lived-same-route-risk-accepted-not-provider-"
                    "freshness-or-backend-identity"
                ),
                "collection_method": (
                    "same-frozen-route-nonsecret-host-operator-facts-v1"
                ),
            },
        )

    def test_rejects_provider_freshness_backend_identity_and_open_methods(self) -> None:
        valid = {
            "provider_evidence_status": "backend-and-epoch-unavailable",
            "claim": (
                "short-lived-same-route-risk-accepted-not-provider-freshness-"
                "or-backend-identity"
            ),
            "collection_method": (
                "same-frozen-route-nonsecret-host-operator-facts-v1"
            ),
        }
        mutations = (
            ("provider_evidence_status", "provider-fresh"),
            ("provider_evidence_status", "backend-identified"),
            ("claim", "provider-freshness-confirmed"),
            ("claim", "backend-identity-confirmed"),
            ("collection_method", "operator-defined-method"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field, wrong_value=wrong_value):
                candidate = dict(valid)
                candidate[field] = wrong_value
                with self.assertRaises(ProviderEvidenceError):
                    validate_operator_risk_provider_boundary(**candidate)

    def test_raw_acquisition_boundary_accepts_a_digest_not_raw_or_secret_text(self) -> None:
        digest = "sha256:" + "a" * 64

        self.assertEqual(
            validate_retained_nonsecret_acquisition_artifact_digest(digest),
            digest,
        )
        for unsafe in (
            b'{"access_token":"secret"}',
            "access_token=secret",
            "sha256:" + "A" * 64,
            "sha256:" + "a" * 63,
        ):
            with self.subTest(unsafe=unsafe):
                with self.assertRaises(ProviderEvidenceError):
                    validate_retained_nonsecret_acquisition_artifact_digest(unsafe)


if __name__ == "__main__":
    unittest.main()
