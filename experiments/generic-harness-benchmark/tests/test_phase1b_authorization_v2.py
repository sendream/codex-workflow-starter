from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from calibration.phase1b_authorization_v2 import (
    Phase1BAuthorizationError,
    check_phase1b_authorization,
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
        "review_digest": "sha256:" + "1" * 64,
        "attestation_digest": "sha256:" + "2" * 64,
        "verified_result_digest": "sha256:" + "3" * 64,
        "reviewer_identity": "independent-reviewer",
    }


def _manifest(review: dict[str, object]) -> dict[str, object]:
    return {
        "record_type": "phase1b-experiment-manifest",
        "manifest_version": 1,
        "suite_generation": "ghb-calibration-v2-g10",
        "review_digest": review["review_digest"],
        "attestation_digest": review["attestation_digest"],
        "verified_result_digest": review["verified_result_digest"],
        "model_digest": "sha256:" + "4" * 64,
        "endpoint_digest": "sha256:" + "5" * 64,
        "configuration_digest": "sha256:" + "6" * 64,
        "provider_epoch": "provider-epoch-1",
        "resource_contract_digest": "sha256:" + "7" * 64,
        "trial_cap": 120,
    }


class Phase1BAuthorizationV2Tests(unittest.TestCase):
    def test_stage_c_without_manifest_is_read_only_and_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            before = sorted(Path(temporary).iterdir())
            result = check_phase1b_authorization(_review(), None)
            self.assertEqual(result["decision"], "phase1b_not_authorized")
            self.assertEqual(sorted(Path(temporary).iterdir()), before)

    def test_valid_review_and_manifest_is_authorized_without_side_effects(self) -> None:
        review = _review()
        manifest = _manifest(review)
        result = check_phase1b_authorization(review, manifest)
        self.assertEqual(result["decision"], "authorized")
        self.assertTrue(result["authorized"])
        self.assertEqual(result["trial_cap"], 120)

    def test_wrong_review_or_manifest_fails_closed(self) -> None:
        review = _review()
        manifest = _manifest(review)
        for label, mutate in (
            ("verdict", lambda value: value.__setitem__("verdict", "FAIL")),
            ("findings", lambda value: value.__setitem__("unresolved_findings", ["x"])),
            ("binding", lambda value: value.__setitem__("review_digest", "sha256:" + "9" * 64)),
            ("cap", lambda value: value.__setitem__("trial_cap", 121)),
            ("unknown", lambda value: value.__setitem__("extra", True)),
        ):
            with self.subTest(label=label):
                changed_review = copy.deepcopy(review)
                changed_manifest = copy.deepcopy(manifest)
                if label in {"verdict", "findings"}:
                    mutate(changed_review)
                else:
                    mutate(changed_manifest)
                result = check_phase1b_authorization(
                    changed_review,
                    changed_manifest,
                )
                self.assertFalse(result["authorized"])
                self.assertEqual(
                    result["decision"],
                    "phase1b_not_authorized",
                )


if __name__ == "__main__":
    unittest.main()
