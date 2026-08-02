from __future__ import annotations

import copy
import hashlib
import unittest

from calibration.attestation_rebuild_review_v2 import (
    AttestationRebuildReviewError,
    validate_attestation_rebuild_review,
)


def _inputs() -> dict[str, object]:
    statement = "I independently rebuilt the frozen result."
    return {
        "handoff_archive_digest": "sha256:" + "1" * 64,
        "review_record_digest": "sha256:" + "2" * 64,
        "first_result_digest": "sha256:" + "3" * 64,
        "first_attestation_digest": "sha256:" + "4" * 64,
        "rebuild_result_digest": "sha256:" + "3" * 64,
        "rebuild_attestation_digest": "sha256:" + "4" * 64,
        "reviewer_identity": "second-independent-reviewer",
        "reviewer_statement": statement,
        "reviewer_statement_digest": "sha256:" + hashlib.sha256(
            statement.encode("utf-8")
        ).hexdigest(),
        "verdict": "PASS",
        "unresolved_findings": [],
    }


class AttestationRebuildReviewV2Tests(unittest.TestCase):
    def test_valid_rebuild_review_is_canonical(self) -> None:
        value = _inputs()
        result = validate_attestation_rebuild_review(value)
        self.assertTrue(result["valid"])
        self.assertEqual(result["reviewer_identity"], value["reviewer_identity"])

    def test_digest_or_identity_or_findings_drift_fails_closed(self) -> None:
        for field, replacement in (
            ("rebuild_result_digest", "sha256:" + "6" * 64),
            ("rebuild_attestation_digest", "sha256:" + "7" * 64),
            ("reviewer_identity", ""),
            ("unresolved_findings", ["unresolved"]),
            ("verdict", "INCONCLUSIVE"),
            ("reviewer_statement_digest", "sha256:" + "8" * 64),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(_inputs())
                changed[field] = replacement
                with self.assertRaises(AttestationRebuildReviewError):
                    validate_attestation_rebuild_review(changed)

    def test_unknown_and_missing_fields_fail_closed(self) -> None:
        missing = _inputs()
        missing.pop("reviewer_statement")
        with self.assertRaises(AttestationRebuildReviewError):
            validate_attestation_rebuild_review(missing)
        extra = _inputs()
        extra["extra"] = True
        with self.assertRaises(AttestationRebuildReviewError):
            validate_attestation_rebuild_review(extra)


if __name__ == "__main__":
    unittest.main()
