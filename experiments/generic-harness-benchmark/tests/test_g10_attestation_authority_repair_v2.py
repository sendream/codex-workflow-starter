from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration.schema_validation import validate_schema  # noqa: E402
from verifier import verifier_b  # noqa: E402


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"


def digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def generation_index_name(generation: str) -> str:
    return (
        "generation--"
        + hashlib.sha256(generation.encode("utf-8")).hexdigest()
        + "--index.json"
    )


def valid_attestation(generation: str = G10) -> dict[str, str]:
    return {
        "generation": generation,
        "suite_manifest_digest": digest("suite"),
        "generation_index_name": generation_index_name(generation),
        "generation_index_digest": digest("index"),
        "verified_closure_digest": digest("closure"),
        "verified_generation_result_digest": digest("result"),
    }


class G10AttestationAuthorityRepairTests(unittest.TestCase):
    def test_schema_accepts_the_actual_g10_generation_index_name(self) -> None:
        schema = json.loads(
            (
                ROOT
                / "schemas"
                / "v2"
                / "instrument-calibration-attestation.schema.json"
            ).read_bytes()
        )
        self.assertEqual(validate_schema(valid_attestation(), schema), ())

    def test_verifier_accepts_g10_and_rejects_a_stale_index_name(self) -> None:
        payload = valid_attestation()
        verifier_b.validate_attestation(
            payload,
            expected_result_digest=payload["verified_generation_result_digest"],
        )

        stale = dict(payload)
        stale["generation_index_name"] = generation_index_name(G9)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.validate_attestation(stale)


if __name__ == "__main__":
    unittest.main()
