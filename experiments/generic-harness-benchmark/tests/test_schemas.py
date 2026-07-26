from __future__ import annotations

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from calibration.schema_validation import (  # noqa: E402
    SchemaContractError,
    validate_schema,
)
from helpers import (  # noqa: E402
    valid_attestation,
    valid_gate_claim_result,
    valid_task_manifest,
    valid_trial_evidence,
)


SCHEMA_ROOT = ROOT / "schemas" / "v1"
CASES = (
    (valid_task_manifest, "task-manifest.schema.json"),
    (valid_trial_evidence, "trial-evidence.schema.json"),
    (valid_gate_claim_result, "gate-claim-result.schema.json"),
    (valid_attestation, "instrument-calibration-attestation.schema.json"),
)


def load_schema(name: str) -> dict[str, object]:
    return json.loads((SCHEMA_ROOT / name).read_text(encoding="utf-8"))


class CalibrationSchemaTests(unittest.TestCase):
    def test_all_four_valid_payloads_pass(self) -> None:
        for builder, schema_name in CASES:
            with self.subTest(schema=schema_name):
                self.assertEqual(validate_schema(builder(), load_schema(schema_name)), ())

    def test_unknown_field_fails_at_each_owner_boundary(self) -> None:
        cases = [
            (valid_task_manifest(), "task-manifest.schema.json", (), "unexpected"),
            (valid_trial_evidence(), "trial-evidence.schema.json", ("episode",), "attestation_eligibility"),
            (valid_gate_claim_result(), "gate-claim-result.schema.json", ("gate",), "episode_judgment"),
            (valid_attestation(), "instrument-calibration-attestation.schema.json", (), "qualified"),
        ]
        for payload, schema_name, path, field in cases:
            target = payload
            for segment in path:
                target = target[segment]  # type: ignore[index,assignment]
            target[field] = "forbidden"  # type: ignore[index]
            with self.subTest(schema=schema_name, field=field):
                issues = validate_schema(payload, load_schema(schema_name))
                self.assertIn("additional_property", {issue.code for issue in issues})

    def test_claim_and_bundle_fields_cannot_move_to_episode(self) -> None:
        for field in (
            "attribution_eligibility",
            "evidence_eligibility",
            "attestation_eligibility",
            "bundle_validity",
        ):
            payload = valid_trial_evidence()
            payload["episode"][field] = "eligible"  # type: ignore[index]
            with self.subTest(field=field):
                self.assertTrue(validate_schema(payload, load_schema("trial-evidence.schema.json")))

    def test_task_manifest_requires_exactly_five_arms(self) -> None:
        schema = load_schema("task-manifest.schema.json")
        missing = valid_task_manifest()
        del missing["arms"]["placebo"]  # type: ignore[index]
        self.assertIn("required", {issue.code for issue in validate_schema(missing, schema)})

        extra = valid_task_manifest()
        extra["arms"]["sixth"] = deepcopy(extra["arms"]["incumbent"])  # type: ignore[index]
        self.assertIn("additional_property", {issue.code for issue in validate_schema(extra, schema)})

    def test_calibration_profile_requires_arm_and_reserved_profiles_are_rejected(self) -> None:
        schema = load_schema("trial-evidence.schema.json")
        missing = valid_trial_evidence()
        del missing["episode"]["calibration_arm"]  # type: ignore[index]
        self.assertIn("required", {issue.code for issue in validate_schema(missing, schema)})

        reserved = valid_trial_evidence()
        reserved["episode"]["evidence_profile"] = "core"  # type: ignore[index]
        self.assertIn("const", {issue.code for issue in validate_schema(reserved, schema)})

    def test_digest_pattern_and_json_types_fail_closed(self) -> None:
        schema = load_schema("task-manifest.schema.json")
        bad_digest = valid_task_manifest()
        bad_digest["public_fixture"]["digest"] = "sha256:XYZ"  # type: ignore[index]
        self.assertIn("pattern", {issue.code for issue in validate_schema(bad_digest, schema)})

        boolean_integer = valid_trial_evidence()
        boolean_integer["coverage"]["dropped_event_count"] = True  # type: ignore[index]
        self.assertIn("type", {issue.code for issue in validate_schema(boolean_integer, load_schema("trial-evidence.schema.json"))})

    def test_schema_contract_rejects_unsupported_keywords_and_refs(self) -> None:
        with self.assertRaisesRegex(SchemaContractError, "unsupported schema keyword"):
            validate_schema({}, {"type": "object", "format": "custom"})
        with self.assertRaisesRegex(SchemaContractError, "local"):
            validate_schema({}, {"$ref": "https://example.invalid/schema"})
        with self.assertRaisesRegex(SchemaContractError, "regular expression"):
            validate_schema("x", {"type": "string", "pattern": "["})
        with self.assertRaisesRegex(SchemaContractError, "additionalProperties"):
            validate_schema({}, {"type": "object", "additionalProperties": {}})

    def test_one_of_requires_exactly_one_matching_branch(self) -> None:
        schema = {"oneOf": [{"type": "integer"}, {"minimum": 0}]}
        issues = validate_schema(1, schema)
        self.assertEqual({issue.code for issue in issues}, {"one_of"})


if __name__ == "__main__":
    unittest.main()
