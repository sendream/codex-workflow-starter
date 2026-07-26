from __future__ import annotations

import hashlib
import importlib
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration.schema_validation import (  # noqa: E402
    SchemaContractError,
    validate_schema,
)


SCHEMA_ROOT = ROOT / "schemas"
SCHEMA_NAMES = (
    "gate-claim-result.schema.json",
    "instrument-calibration-attestation.schema.json",
    "task-manifest.schema.json",
    "trial-evidence.schema.json",
)
V1_SCHEMA_SHA256 = {
    "gate-claim-result.schema.json": (
        "934d0089f3c91320d382da2e42485f9456c12139c0169adf14332f31e2a61762"
    ),
    "instrument-calibration-attestation.schema.json": (
        "d7cef37235b9a30d62ddcabdf1da03851e482a7405cdb391f6d94b7682fe5dec"
    ),
    "task-manifest.schema.json": (
        "d1a0e73b9468a2c132e293050278922b63b2a6ba98280b33c58917fa4593ac7c"
    ),
    "trial-evidence.schema.json": (
        "ad752550d207342c602dfb31fc962a2848425f28548f170ab722609e5dba614e"
    ),
}
AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)


def load_v2_schema(name: str) -> dict[str, object]:
    path = SCHEMA_ROOT / "v2" / name
    if not path.is_file():
        raise AssertionError(f"missing v2 Schema: {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def valid_gate_result() -> dict[str, object]:
    digest = "sha256:" + ("a" * 64)
    return {
        "gate_id": "gate-001",
        "predicate_id": "predicate-001",
        "observational_leaf_digests": [digest],
        "authority_input_digests": [digest],
        "actual_boolean": True,
        "status": "pass",
        "reason_codes": [],
        "evaluator_a_digest": digest,
        "verifier_b_digest": digest,
        "object_digest": digest,
    }


def digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def canonical_digest(value: object) -> str:
    encoded = (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def load_module(name: str) -> ModuleType:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        raise AssertionError(f"missing production module: {name}") from error


def authority_digests() -> dict[str, str]:
    return {field: digest(field) for field in AUTHORITY_FIELDS}


def manifest_payload(
    *,
    authorities: dict[str, str] | None = None,
) -> dict[str, object]:
    selected = authorities or authority_digests()
    return {
        "generation": "ghb-calibration-v2",
        "authority_tree_digest": canonical_digest(selected),
        "authority_digests": dict(sorted(selected.items())),
        "runtime_closure_digest": digest("runtime-closure"),
        "schema_family_digest": digest("schema-family"),
    }


def suite_manifest(
    generation: ModuleType,
    *,
    authorities: dict[str, str] | None = None,
) -> object:
    payload = manifest_payload(authorities=authorities)
    return generation.SuiteManifest(
        generation=payload["generation"],
        authority_tree_digest=payload["authority_tree_digest"],
        authority_digests=payload["authority_digests"],
        runtime_closure_digest=payload["runtime_closure_digest"],
        schema_family_digest=payload["schema_family_digest"],
    )


def valid_review_record(
    *,
    reviewed_authority_head_sha: str = "a" * 40,
    record_commit_sha: str = "b" * 40,
    authorities: dict[str, str] | None = None,
    **overrides: object,
) -> dict[str, object]:
    selected = authorities or authority_digests()
    manifest = manifest_payload(authorities=selected)
    record: dict[str, object] = {
        "record_type": "calibration_i2_review",
        "suite_generation": "ghb-calibration-v2",
        "suite_manifest_digest": canonical_digest(manifest),
        "reviewed_authority_head_sha": reviewed_authority_head_sha,
        "reviewed_authority_tree_digest": manifest["authority_tree_digest"],
        "record_commit_sha": record_commit_sha,
        **selected,
        "reviewer_identity": "independent-reviewer",
        "review_method": "manual-literal-and-vector-review",
        "covered_task_ids": ["K-O04", "K-C02", "K-C03", "K-C04"],
        "verdict": "pass",
        "unresolved_findings": [],
        "reviewed_at": "2026-07-26T00:00:00Z",
        "signature_mode": "local-unsigned",
    }
    record.update(overrides)
    record["record_digest"] = canonical_digest(record)
    return record


class SchemaFamilyV2Tests(unittest.TestCase):
    def test_v1_schema_bytes_are_preserved_under_versioned_paths(self) -> None:
        for name, expected_digest in V1_SCHEMA_SHA256.items():
            with self.subTest(schema=name):
                path = SCHEMA_ROOT / "v1" / name
                self.assertTrue(path.is_file(), f"missing preserved v1 Schema: {name}")
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    expected_digest,
                )

    def test_v2_schema_family_is_explicitly_versioned(self) -> None:
        for name in SCHEMA_NAMES:
            with self.subTest(schema=name):
                schema = load_v2_schema(name)
                self.assertEqual(
                    schema["properties"]["schema_version"]["const"],  # type: ignore[index]
                    2,
                )

    def test_v2_gate_separates_observations_from_authority_inputs(self) -> None:
        schema = load_v2_schema("gate-claim-result.schema.json")
        gate_properties = schema["$defs"]["gateResult"]["properties"]  # type: ignore[index]

        self.assertIn("observational_leaf_digests", gate_properties)
        self.assertIn("authority_input_digests", gate_properties)
        self.assertEqual(
            gate_properties["actual_boolean"]["type"],  # type: ignore[index]
            ["boolean", "null"],
        )
        self.assertNotIn("expected_boolean", gate_properties)

    def test_v2_gate_rejects_producer_expected_boolean_as_unknown(self) -> None:
        schema = load_v2_schema("gate-claim-result.schema.json")
        gate_schema = {
            "$defs": schema["$defs"],
            "$ref": "#/$defs/gateResult",
        }
        injected = deepcopy(valid_gate_result())
        injected["expected_boolean"] = True

        self.assertEqual(validate_schema(valid_gate_result(), gate_schema), ())
        self.assertIn(
            "additional_property",
            {issue.code for issue in validate_schema(injected, gate_schema)},
        )


class SchemaTypeUnionTests(unittest.TestCase):
    def test_type_union_accepts_declared_types_and_rejects_others(self) -> None:
        schema = {"type": ["boolean", "null"]}

        try:
            boolean_issues = validate_schema(True, schema)
            null_issues = validate_schema(None, schema)
            string_issues = validate_schema("true", schema)
        except SchemaContractError as error:
            self.fail(f"valid type union was rejected: {error}")
        self.assertEqual(boolean_issues, ())
        self.assertEqual(null_issues, ())
        self.assertEqual({issue.code for issue in string_issues}, {"type"})

    def test_type_union_contract_rejects_duplicates_and_invalid_members(self) -> None:
        for invalid in (
            ["boolean", "boolean"],
            ["boolean", 1],
            ["boolean", "unsupported"],
            [],
        ):
            with self.subTest(type_union=invalid):
                with self.assertRaises(SchemaContractError):
                    validate_schema(True, {"type": invalid})


class FormalGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_build_manifest_binds_bytes_and_logical_names_not_root_path(self) -> None:
        generation = load_module("calibration.generation")
        first_root = self.root / "first"
        second_root = self.root / "second" / "nested"
        first_root.mkdir(parents=True)
        second_root.mkdir(parents=True)
        first_files: dict[str, Path] = {}
        second_files: dict[str, Path] = {}
        for field in AUTHORITY_FIELDS:
            first = first_root / f"{field}.json"
            second = second_root / f"{field}.json"
            content = f'{{"authority":"{field}"}}\n'
            first.write_text(content, encoding="utf-8")
            second.write_text(content, encoding="utf-8")
            first_files[field] = first
            second_files[field] = second

        first_manifest = generation.build_suite_manifest(
            "ghb-calibration-v2",
            first_files,
            digest("runtime-closure"),
            digest("schema-family"),
        )
        second_manifest = generation.build_suite_manifest(
            "ghb-calibration-v2",
            second_files,
            digest("runtime-closure"),
            digest("schema-family"),
        )

        self.assertEqual(first_manifest.to_json(), second_manifest.to_json())
        second_files[AUTHORITY_FIELDS[0]].write_text(
            '{"authority":"changed"}\n',
            encoding="utf-8",
        )
        changed = generation.build_suite_manifest(
            "ghb-calibration-v2",
            second_files,
            digest("runtime-closure"),
            digest("schema-family"),
        )
        self.assertNotEqual(
            first_manifest.authority_tree_digest,
            changed.authority_tree_digest,
        )

    def test_generation_directory_is_sealed_once_and_partial_is_not_resumed(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"

        generation_root = generation.seal_generation(formal_root, manifest)

        self.assertEqual(
            {path.name for path in generation_root.iterdir()},
            {"runs", "suite-manifest.json"},
        )
        with self.assertRaises(generation.FormalGenerationError):
            generation.seal_generation(formal_root, manifest)

        partial_root = self.root / "partial"
        poisoned = partial_root / "ghb-calibration-v2"
        poisoned.mkdir(parents=True)
        (poisoned / "interrupted.tmp").write_text("partial", encoding="utf-8")
        with self.assertRaises(generation.FormalGenerationError):
            generation.seal_generation(partial_root, manifest)
        self.assertFalse((poisoned / "suite-manifest.json").exists())

    def test_formal_run_directory_cannot_be_reused(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation.seal_generation(formal_root, manifest)

        generation.create_formal_run(
            formal_root,
            "ghb-calibration-v2",
            "run-001",
            manifest,
        )
        with self.assertRaises(generation.FormalGenerationError):
            generation.create_formal_run(
                formal_root,
                "ghb-calibration-v2",
                "run-001",
                manifest,
            )

    def test_partial_run_directory_is_never_resumed(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation.seal_generation(formal_root, manifest)
        partial = (
            formal_root
            / "ghb-calibration-v2"
            / "runs"
            / "run-partial"
        )
        partial.mkdir()
        (partial / "business-artifact.json").write_text(
            '{"partial":true}\n',
            encoding="utf-8",
        )

        with self.assertRaises(generation.FormalGenerationError):
            generation.create_formal_run(
                formal_root,
                "ghb-calibration-v2",
                "run-partial",
                manifest,
            )
        self.assertFalse((partial / "suite-manifest.json").exists())

    def test_formal_run_rejects_manifest_drift_and_path_traversal(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation.seal_generation(formal_root, manifest)
        drifted_authority = authority_digests()
        drifted_authority[AUTHORITY_FIELDS[0]] = digest("changed")
        drifted = suite_manifest(generation, authorities=drifted_authority)

        with self.assertRaises(generation.FormalGenerationError):
            generation.create_formal_run(
                formal_root,
                "ghb-calibration-v2",
                "run-drifted",
                drifted,
            )
        with self.assertRaises(generation.FormalGenerationError):
            generation.create_formal_run(
                formal_root,
                "ghb-calibration-v2",
                "../escaped",
                manifest,
            )
        self.assertFalse((formal_root / "escaped").exists())

        sealed_manifest = (
            formal_root
            / "ghb-calibration-v2"
            / "suite-manifest.json"
        )
        sealed_manifest.write_text(
            json.dumps(manifest.to_json(), indent=2) + "\n",
            encoding="utf-8",
        )
        with self.assertRaises(generation.FormalGenerationError):
            generation.create_formal_run(
                formal_root,
                "ghb-calibration-v2",
                "run-noncanonical-manifest",
                manifest,
            )

    def test_business_artifact_overwrite_fails(self) -> None:
        canonical = load_module("shared.canonical")
        target = self.root / "business-artifact.json"

        canonical.write_once_json(target, {"value": 1})

        with self.assertRaises(canonical.CanonicalContractError):
            canonical.write_once_json(target, {"value": 2})
        self.assertEqual(
            target.read_bytes(),
            b'{"value":1}\n',
        )


class I2ReviewRecordTests(unittest.TestCase):
    def test_review_record_commit_does_not_invalidate_reviewed_authority(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)

        before = valid_review_record(record_commit_sha="b" * 40)
        after = valid_review_record(record_commit_sha="c" * 40)

        self.assertTrue(
            generation.validate_i2_review_record(before, manifest).valid
        )
        self.assertTrue(
            generation.validate_i2_review_record(after, manifest).valid
        )
        self.assertEqual(
            before["reviewed_authority_tree_digest"],
            after["reviewed_authority_tree_digest"],
        )
        self.assertNotEqual(before["record_digest"], after["record_digest"])

    def test_listed_authority_digest_change_invalidates_review(self) -> None:
        generation = load_module("calibration.generation")
        reviewed = authority_digests()
        record = valid_review_record(authorities=reviewed)
        changed = dict(reviewed)
        changed["independent_oracle_digest"] = digest("changed-oracle")
        current_manifest = suite_manifest(generation, authorities=changed)

        result = generation.validate_i2_review_record(record, current_manifest)

        self.assertFalse(result.valid)
        self.assertIn(
            "authority_digest_mismatch:independent_oracle_digest",
            result.reason_codes,
        )

    def test_review_record_unknown_fields_and_digest_drift_fail_closed(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        unknown = valid_review_record()
        unknown["unexpected"] = True
        unknown["record_digest"] = canonical_digest(
            {key: value for key, value in unknown.items() if key != "record_digest"}
        )
        tampered = valid_review_record()
        tampered["record_digest"] = digest("tampered-record")

        unknown_result = generation.validate_i2_review_record(unknown, manifest)
        tampered_result = generation.validate_i2_review_record(
            tampered,
            manifest,
        )

        self.assertFalse(unknown_result.valid)
        self.assertIn("unknown_field:unexpected", unknown_result.reason_codes)
        self.assertFalse(tampered_result.valid)
        self.assertIn("record_digest_mismatch", tampered_result.reason_codes)

    def test_pass_review_cannot_hide_unresolved_findings(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        record = valid_review_record(
            unresolved_findings=["critical_oracle_conflict"],
        )

        result = generation.validate_i2_review_record(record, manifest)

        self.assertFalse(result.valid)
        self.assertIn(
            "pass_with_unresolved_findings",
            result.reason_codes,
        )


if __name__ == "__main__":
    unittest.main()
