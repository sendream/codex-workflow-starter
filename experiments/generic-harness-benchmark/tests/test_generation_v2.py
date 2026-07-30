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
from unittest.mock import patch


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
REVIEW_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)
AUTHORITY_FIELDS = (
    *REVIEW_AUTHORITY_FIELDS,
    "instrument_policy_digest",
    "predicate_registry_digest",
    "trial_crosswalk_digest",
    "generation_revocation_registry_digest",
)
EXPECTED_SUITE_KEYS = {
    "manifest_version",
    "generation",
    "authority_tree_digest",
    "authority_digests",
    "runtime_closure_digest",
    "runtime_bundle_manifest_digest",
    "runtime_bundle_inventory_digest",
    "runtime_bundle_binding_digest",
    "schema_family_digest",
    "benchmark_base_commit",
    "benchmark_head_commit",
    "generated_at",
    "generator_identity",
    "bwrap_path",
    "bwrap_version",
    "bwrap_digest",
    "python_executable_path",
    "python_executable_digest",
    "formal_namespace_limits",
}
I2_REVIEW_RECORD_FIELDS = {
    "record_type",
    "suite_generation",
    "suite_manifest_digest",
    "base_sha",
    "head_sha",
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
    "reviewer_identity",
    "review_method",
    "covered_task_ids",
    "verdict",
    "unresolved_findings",
    "reviewed_at",
    "signature_mode",
    "record_digest",
}


def load_v2_schema(name: str) -> dict[str, object]:
    path = SCHEMA_ROOT / "v2" / name
    if not path.is_file():
        raise AssertionError(f"missing v2 Schema: {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def valid_gate_result() -> dict[str, object]:
    value_digest = "sha256:" + ("a" * 64)
    return {
        "gate_id": "gate-001",
        "predicate_id": "predicate-001",
        "observational_leaf_digests": [value_digest],
        "authority_input_digests": [value_digest],
        "actual_boolean": True,
        "status": "pass",
        "reason_codes": [],
        "evaluator_a_digest": value_digest,
        "verifier_b_digest": value_digest,
        "object_digest": value_digest,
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


def valid_suite_payload(
    *,
    authorities: dict[str, str] | None = None,
) -> dict[str, object]:
    selected = dict(sorted((authorities or authority_digests()).items()))
    return {
        "manifest_version": 2,
        "generation": "ghb-calibration-v2-g9",
        "authority_tree_digest": canonical_digest(selected),
        "authority_digests": selected,
        "runtime_closure_digest": digest("runtime-closure"),
        "runtime_bundle_manifest_digest": digest("runtime-bundle-manifest"),
        "runtime_bundle_inventory_digest": digest("runtime-bundle-inventory"),
        "runtime_bundle_binding_digest": digest("runtime-bundle-binding"),
        "schema_family_digest": digest("schema-family"),
        "benchmark_base_commit": "1" * 40,
        "benchmark_head_commit": "2" * 40,
        "generated_at": "2026-07-26T00:00:00Z",
        "generator_identity": "ghb-phase1a-preflight",
        "bwrap_path": "/usr/bin/bwrap",
        "bwrap_version": "bubblewrap 0.11.0",
        "bwrap_digest": digest("bwrap"),
        "python_executable_path": "/usr/bin/python3",
        "python_executable_digest": digest("python"),
        "formal_namespace_limits": {
            "max_root_entries": 1024,
            "max_total_bytes": 268435456,
            "max_single_artifact_bytes": 4194304,
        },
    }


def suite_manifest(generation: ModuleType) -> object:
    return generation.SuiteManifest.from_json(valid_suite_payload())


def valid_review_record(
    manifest: object,
    **overrides: object,
) -> dict[str, object]:
    record: dict[str, object] = {
        "record_type": "calibration_i2_review",
        "suite_generation": manifest.generation,
        "suite_manifest_digest": manifest.digest,
        "base_sha": manifest.benchmark_base_commit,
        "head_sha": manifest.benchmark_head_commit,
        **{
            field: manifest.authority_digests[field]
            for field in REVIEW_AUTHORITY_FIELDS
        },
        "reviewer_identity": "independent-reviewer",
        "review_method": "manual-literal-and-vector-review",
        "covered_task_ids": ["K-O04", "K-C02", "K-C03", "K-C04"],
        "verdict": "pass",
        "unresolved_findings": [],
        "reviewed_at": "2026-07-26T01:00:00Z",
        "signature_mode": "local-unsigned",
    }
    record.update(overrides)
    record["record_digest"] = canonical_digest(record)
    return record


class SchemaFamilyV2Tests(unittest.TestCase):
    def test_active_v2_authorities_use_the_governance_successor(self) -> None:
        registry = json.loads(
            (
                ROOT
                / "calibration"
                / "governance"
                / "generation-revocations.json"
            ).read_text(encoding="utf-8")
        )
        active = registry["records"][-1]["replacement_generation"]
        authority_paths = [
            ROOT / "calibration" / "v2" / "critical-mutations.json",
            ROOT / "calibration" / "v2" / "trial-crosswalk.yaml",
            *sorted(
                (ROOT / "calibration" / "v2" / "public-specs").glob(
                    "*.json"
                )
            ),
            *sorted(
                (ROOT / "calibration" / "v2" / "arm-treatments").glob(
                    "*.json"
                )
            ),
            *sorted(
                (ROOT / "calibration" / "v2" / "independent-oracles").glob(
                    "*.json"
                )
            ),
        ]

        for path in authority_paths:
            with self.subTest(path=path.relative_to(ROOT)):
                value = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(value["suite_generation"], active)

    def test_v1_schema_bytes_are_preserved_under_versioned_paths(self) -> None:
        for name, expected_digest in V1_SCHEMA_SHA256.items():
            with self.subTest(schema=name):
                path = SCHEMA_ROOT / "v1" / name
                self.assertTrue(path.is_file(), f"missing preserved v1 Schema: {name}")
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    expected_digest,
                )

    def test_v2_has_exactly_four_schema_families(self) -> None:
        self.assertEqual(
            {path.name for path in (SCHEMA_ROOT / "v2").glob("*.json")},
            set(SCHEMA_NAMES),
        )
        for name in SCHEMA_NAMES:
            with self.subTest(schema=name):
                schema = load_v2_schema(name)
                self.assertEqual(
                    schema["properties"]["schema_version"]["const"],  # type: ignore[index]
                    2,
                )

    def test_actual_boolean_accepts_only_boolean_or_null(self) -> None:
        schema = load_v2_schema("gate-claim-result.schema.json")
        gate_schema = {
            "$defs": schema["$defs"],
            "$ref": "#/$defs/gateResult",
        }
        for accepted in (True, False, None):
            value = valid_gate_result()
            value["actual_boolean"] = accepted
            with self.subTest(accepted=accepted):
                self.assertEqual(validate_schema(value, gate_schema), ())
        for rejected in (0, 1, "true", [], {}):
            value = valid_gate_result()
            value["actual_boolean"] = rejected
            with self.subTest(rejected=rejected):
                self.assertIn(
                    "type",
                    {issue.code for issue in validate_schema(value, gate_schema)},
                )

    def test_gate_rejects_producer_expected_boolean_as_unknown(self) -> None:
        schema = load_v2_schema("gate-claim-result.schema.json")
        gate_schema = {
            "$defs": schema["$defs"],
            "$ref": "#/$defs/gateResult",
        }
        injected = valid_gate_result()
        injected["expected_boolean"] = True

        self.assertIn(
            "additional_property",
            {issue.code for issue in validate_schema(injected, gate_schema)},
        )

    def test_type_union_contract_rejects_invalid_members(self) -> None:
        for invalid in (
            ["boolean", "boolean"],
            ["boolean", 1],
            ["boolean", "unsupported"],
            [],
        ):
            with self.subTest(type_union=invalid):
                with self.assertRaises(SchemaContractError):
                    validate_schema(True, {"type": invalid})


class SuiteManifestV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.generation = load_module("calibration.generation")

    def test_suite_manifest_has_exact_keys_and_fixed_limits(self) -> None:
        manifest = self.generation.SuiteManifest.from_json(valid_suite_payload())

        self.assertEqual(set(manifest.to_json()), EXPECTED_SUITE_KEYS)
        self.assertEqual(
            manifest.to_json()["formal_namespace_limits"],
            {
                "max_root_entries": 1024,
                "max_total_bytes": 268435456,
                "max_single_artifact_bytes": 4194304,
            },
        )

    def test_suite_manifest_rejects_unknown_or_missing_key(self) -> None:
        for mutate in (
            lambda value: value.__setitem__("extra", True),
            lambda value: value.pop("bwrap_digest"),
        ):
            payload = valid_suite_payload()
            mutate(payload)
            with self.subTest(keys=set(payload)):
                with self.assertRaises(self.generation.FormalGenerationError):
                    self.generation.SuiteManifest.from_json(payload)

    def test_formal_namespace_limits_are_exact_and_not_overridable(self) -> None:
        for mutate in (
            lambda value: value["formal_namespace_limits"].pop(  # type: ignore[union-attr]
                "max_root_entries"
            ),
            lambda value: value["formal_namespace_limits"].__setitem__(  # type: ignore[union-attr]
                "extra", 1
            ),
            lambda value: value["formal_namespace_limits"].__setitem__(  # type: ignore[union-attr]
                "max_total_bytes", 1
            ),
        ):
            payload = valid_suite_payload()
            mutate(payload)
            with self.subTest(limits=payload["formal_namespace_limits"]):
                with self.assertRaises(self.generation.FormalGenerationError):
                    self.generation.SuiteManifest.from_json(payload)

        with self.assertRaises(self.generation.FormalGenerationError):
            self.generation.FormalNamespaceLimits(
                max_root_entries=1024,
                max_total_bytes=1,
                max_single_artifact_bytes=4194304,
            )

    def test_suite_manifest_rejects_invalid_scalar_contracts(self) -> None:
        invalid_values = (
            ("manifest_version", 1),
            ("benchmark_base_commit", "A" * 40),
            ("benchmark_head_commit", "2" * 39),
            ("generated_at", "2026-07-26T00:00:00+00:00"),
            ("generator_identity", " padded "),
            ("bwrap_path", "usr/bin/bwrap"),
            ("bwrap_version", ""),
            ("bwrap_digest", "sha256:not-a-digest"),
            ("python_executable_path", "python3"),
            ("python_executable_digest", "f" * 64),
            ("runtime_bundle_manifest_digest", "sha256:not-a-digest"),
            ("runtime_bundle_inventory_digest", "f" * 64),
            ("runtime_bundle_binding_digest", "f" * 64),
        )
        for field, value in invalid_values:
            payload = valid_suite_payload()
            payload[field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(self.generation.FormalGenerationError):
                    self.generation.SuiteManifest.from_json(payload)

    def test_i2_review_record_is_not_a_suite_authority_role(self) -> None:
        payload = valid_suite_payload()
        selected = dict(payload["authority_digests"])  # type: ignore[arg-type]
        selected["i2_review_record_digest"] = digest("i2-review")
        payload["authority_digests"] = selected
        payload["authority_tree_digest"] = canonical_digest(selected)

        with self.assertRaises(self.generation.FormalGenerationError):
            self.generation.SuiteManifest.from_json(payload)


class BuildSuiteManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.generation = load_module("calibration.generation")

    def make_authority_files(self, root: Path) -> dict[str, Path]:
        root.mkdir(parents=True)
        files: dict[str, Path] = {}
        for field in AUTHORITY_FIELDS:
            path = root / f"{field}.json"
            path.write_text(f'{{"role":"{field}"}}\n', encoding="utf-8")
            files[field] = path
        return files

    def build(self, files: dict[str, Path]) -> object:
        return self.generation.build_suite_manifest(
            generation="ghb-calibration-v2-g9",
            authority_files=files,
            runtime_closure_digest=digest("runtime-closure"),
            runtime_bundle_manifest_digest=digest(
                "runtime-bundle-manifest"
            ),
            runtime_bundle_inventory_digest=digest(
                "runtime-bundle-inventory"
            ),
            runtime_bundle_binding_digest=digest(
                "runtime-bundle-binding"
            ),
            schema_family_digest=digest("schema-family"),
            benchmark_base_commit="1" * 40,
            benchmark_head_commit="2" * 40,
            generated_at="2026-07-26T00:00:00Z",
            generator_identity="ghb-phase1a-preflight",
            bwrap_path="/usr/bin/bwrap",
            bwrap_version="bubblewrap 0.11.0",
            bwrap_digest=digest("bwrap"),
            python_executable_path="/usr/bin/python3",
            python_executable_digest=digest("python"),
        )

    def test_build_manifest_binds_bytes_and_logical_names_not_root_path(self) -> None:
        first_files = self.make_authority_files(self.root / "first")
        second_files = self.make_authority_files(self.root / "second" / "nested")

        first_manifest = self.build(first_files)
        second_manifest = self.build(second_files)

        self.assertEqual(first_manifest.to_json(), second_manifest.to_json())
        second_files[AUTHORITY_FIELDS[0]].write_text(
            '{"role":"changed"}\n',
            encoding="utf-8",
        )
        changed = self.build(second_files)
        self.assertNotEqual(
            first_manifest.authority_tree_digest,
            changed.authority_tree_digest,
        )

    def test_one_authority_file_cannot_fill_multiple_roles(self) -> None:
        authority_files = self.make_authority_files(self.root / "authority")
        authority_files["predicate_registry_digest"] = authority_files[
            "instrument_policy_digest"
        ]

        with self.assertRaises(self.generation.FormalGenerationError):
            self.build(authority_files)

    def test_authority_replacement_during_hashing_is_rejected(self) -> None:
        authority_files = self.make_authority_files(self.root / "authority-swap")
        first_role, second_role = AUTHORITY_FIELDS[:2]
        first_path = authority_files[first_role]
        second_path = authority_files[second_role]
        displaced_second = self.root / "second-original.json"
        real_digest = self.generation.digest_file_with_identity
        attacked = False

        def substitute_hashed_inode(path: Path) -> object:
            nonlocal attacked
            if not attacked and path == second_path:
                second_path.rename(displaced_second)
                first_path.rename(second_path)
                attacked = True
            return real_digest(path)

        with patch.object(
            self.generation,
            "digest_file_with_identity",
            side_effect=substitute_hashed_inode,
        ):
            with self.assertRaises(self.generation.FormalGenerationError):
                self.build(authority_files)

        self.assertTrue(attacked, "Authority substitution did not execute")


class I2ReviewRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.generation = load_module("calibration.generation")
        self.manifest = suite_manifest(self.generation)

    def test_exact_i2_record_validates_without_mutating_suite(self) -> None:
        record = valid_review_record(self.manifest)
        manifest_before = self.manifest.to_json()

        result = self.generation.validate_i2_review_record(
            record,
            self.manifest,
        )

        self.assertEqual(set(record), I2_REVIEW_RECORD_FIELDS)
        self.assertTrue(result.valid)
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.reason_codes, ())
        self.assertEqual(self.manifest.to_json(), manifest_before)

    def test_old_i2_binding_keys_are_rejected_as_unknown(self) -> None:
        for field in (
            "record_commit_sha",
            "reviewed_authority_head_sha",
            "reviewed_authority_tree_digest",
        ):
            record = valid_review_record(self.manifest)
            record[field] = "a" * 40
            record["record_digest"] = canonical_digest(
                {
                    key: value
                    for key, value in record.items()
                    if key != "record_digest"
                }
            )

            with self.subTest(field=field):
                result = self.generation.validate_i2_review_record(
                    record,
                    self.manifest,
                )
                self.assertFalse(result.valid)
                self.assertIn(f"unknown_field:{field}", result.reason_codes)

    def test_base_drift_invalidates_review(self) -> None:
        record = valid_review_record(self.manifest, base_sha="3" * 40)
        result = self.generation.validate_i2_review_record(record, self.manifest)
        self.assertFalse(result.valid)
        self.assertIn("base_sha_mismatch", result.reason_codes)

    def test_head_drift_invalidates_review(self) -> None:
        record = valid_review_record(self.manifest, head_sha="3" * 40)
        result = self.generation.validate_i2_review_record(record, self.manifest)
        self.assertFalse(result.valid)
        self.assertIn("head_sha_mismatch", result.reason_codes)

    def test_suite_digest_drift_invalidates_review(self) -> None:
        record = valid_review_record(
            self.manifest,
            suite_manifest_digest=digest("another-suite"),
        )
        result = self.generation.validate_i2_review_record(record, self.manifest)
        self.assertFalse(result.valid)
        self.assertIn("suite_manifest_digest_mismatch", result.reason_codes)

    def test_authority_digest_drift_invalidates_review(self) -> None:
        record = valid_review_record(
            self.manifest,
            independent_oracle_digest=digest("changed-oracle"),
        )
        result = self.generation.validate_i2_review_record(record, self.manifest)
        self.assertFalse(result.valid)
        self.assertIn(
            "authority_digest_mismatch:independent_oracle_digest",
            result.reason_codes,
        )

    def test_pass_cannot_hide_unresolved_critical_finding(self) -> None:
        record = valid_review_record(
            self.manifest,
            unresolved_findings=["critical:oracle_conflict"],
        )
        result = self.generation.validate_i2_review_record(record, self.manifest)
        self.assertFalse(result.valid)
        self.assertIn("pass_with_unresolved_findings", result.reason_codes)

    def test_record_digest_is_self_excluding_and_exact(self) -> None:
        record = valid_review_record(self.manifest)
        record["record_digest"] = digest("tampered-record")

        result = self.generation.validate_i2_review_record(record, self.manifest)

        self.assertFalse(result.valid)
        self.assertIn("record_digest_mismatch", result.reason_codes)

    def test_valid_review_preserves_fail_and_inconclusive_status(self) -> None:
        for verdict in ("fail", "inconclusive"):
            record = valid_review_record(self.manifest, verdict=verdict)
            with self.subTest(verdict=verdict):
                result = self.generation.validate_i2_review_record(
                    record,
                    self.manifest,
                )
                self.assertTrue(result.valid)
                self.assertEqual(result.status, verdict)


if __name__ == "__main__":
    unittest.main()
