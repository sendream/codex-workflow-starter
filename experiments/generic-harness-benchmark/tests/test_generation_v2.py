from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
import tempfile
import threading
import unittest
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from typing import Callable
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
        **{
            field: selected[field]
            for field in REVIEW_AUTHORITY_FIELDS
        },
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

    def assert_child_substitution_is_rejected(
        self,
        generation: ModuleType,
        target: Path,
        displaced: Path,
        operation: Callable[[], object],
    ) -> None:
        real_mkdir = os.mkdir
        real_publish = getattr(
            generation,
            "_rename_directory_noreplace",
            None,
        )
        attacked = False
        error: BaseException | None = None

        def substitute_final_directory() -> None:
            nonlocal attacked
            if attacked:
                return
            target.rename(displaced)
            real_mkdir(target, 0o700)
            attacked = True

        def mkdir_then_substitute(
            path: os.PathLike[str] | str | bytes,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> None:
            if dir_fd is None:
                real_mkdir(path, mode)
            else:
                real_mkdir(path, mode, dir_fd=dir_fd)
            if Path(os.fsdecode(path)).name == target.name:
                substitute_final_directory()

        def publish_then_substitute(
            source_directory_fd: int,
            source_name: str,
            destination_directory_fd: int,
            destination_name: str,
        ) -> None:
            if real_publish is None:
                raise AssertionError("no-replace publisher is unavailable")
            real_publish(
                source_directory_fd,
                source_name,
                destination_directory_fd,
                destination_name,
            )
            if destination_name == target.name:
                substitute_final_directory()

        with (
            patch.object(
                generation.os,
                "mkdir",
                side_effect=mkdir_then_substitute,
            ),
            patch.object(
                generation,
                "_rename_directory_noreplace",
                side_effect=publish_then_substitute,
                create=True,
            ),
        ):
            try:
                operation()
            except BaseException as caught:
                error = caught

        self.assertTrue(attacked, f"{target.name} substitution did not execute")
        self.assertIsInstance(error, generation.FormalGenerationError)
        self.assertFalse((target / "suite-manifest.json").exists())
        self.assertTrue(displaced.is_dir())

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

    def test_ancestor_symlink_cannot_redirect_generation_root(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        outside = self.root / "outside"
        outside.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(outside, target_is_directory=True)
        formal_root = alias / "formal"

        with self.assertRaises(generation.FormalGenerationError):
            generation.seal_generation(formal_root, manifest)

        self.assertFalse((outside / "formal").exists())

    def test_parent_swap_cannot_redirect_generation_writer(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        outside = self.root / "outside"
        outside.mkdir()
        displaced = self.root / "formal-displaced"
        created = threading.Event()
        proceed = threading.Event()
        errors: list[BaseException] = []
        real_mkdir = os.mkdir
        real_publish = getattr(
            generation,
            "_rename_directory_noreplace",
            None,
        )

        def mkdir_with_barrier(
            path: os.PathLike[str] | str | bytes,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> None:
            if dir_fd is None:
                real_mkdir(path, mode)
            else:
                real_mkdir(path, mode, dir_fd=dir_fd)
            if Path(os.fsdecode(path)).name == manifest.generation:
                created.set()
                if not proceed.wait(5):
                    raise RuntimeError("generation parent-swap barrier timed out")

        def publish_with_barrier(
            source_directory_fd: int,
            source_name: str,
            destination_directory_fd: int,
            destination_name: str,
        ) -> None:
            if real_publish is None:
                raise AssertionError("no-replace publisher is unavailable")
            real_publish(
                source_directory_fd,
                source_name,
                destination_directory_fd,
                destination_name,
            )
            if destination_name == manifest.generation:
                created.set()
                if not proceed.wait(5):
                    raise RuntimeError(
                        "generation publish barrier timed out"
                    )

        def seal() -> None:
            try:
                generation.seal_generation(formal_root, manifest)
            except BaseException as error:
                errors.append(error)

        with (
            patch.object(
                generation.os,
                "mkdir",
                side_effect=mkdir_with_barrier,
            ),
            patch.object(
                generation,
                "_rename_directory_noreplace",
                side_effect=publish_with_barrier,
                create=True,
            ),
        ):
            worker = threading.Thread(target=seal)
            worker.start()
            self.assertTrue(created.wait(5), "generation mkdir was not reached")
            try:
                formal_root.rename(displaced)
                formal_root.symlink_to(outside, target_is_directory=True)
            finally:
                proceed.set()
            worker.join(5)

        self.assertFalse(worker.is_alive(), "generation writer did not finish")
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], generation.FormalGenerationError)
        self.assertFalse((outside / manifest.generation).exists())

    def test_generation_child_substitution_cannot_receive_manifest(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation_root = formal_root / manifest.generation
        displaced = formal_root / f"{manifest.generation}.created"

        self.assert_child_substitution_is_rejected(
            generation,
            generation_root,
            displaced,
            lambda: generation.seal_generation(formal_root, manifest),
        )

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

    def test_parent_swap_cannot_redirect_run_writer(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation.seal_generation(formal_root, manifest)
        runs_root = formal_root / manifest.generation / "runs"
        displaced = formal_root / manifest.generation / "runs-displaced"
        outside = self.root / "outside-runs"
        outside.mkdir()
        run_id = "run-parent-swap"
        created = threading.Event()
        proceed = threading.Event()
        errors: list[BaseException] = []
        real_mkdir = os.mkdir
        real_publish = getattr(
            generation,
            "_rename_directory_noreplace",
            None,
        )

        def mkdir_with_barrier(
            path: os.PathLike[str] | str | bytes,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> None:
            if dir_fd is None:
                real_mkdir(path, mode)
            else:
                real_mkdir(path, mode, dir_fd=dir_fd)
            if Path(os.fsdecode(path)).name == run_id:
                created.set()
                if not proceed.wait(5):
                    raise RuntimeError("run parent-swap barrier timed out")

        def publish_with_barrier(
            source_directory_fd: int,
            source_name: str,
            destination_directory_fd: int,
            destination_name: str,
        ) -> None:
            if real_publish is None:
                raise AssertionError("no-replace publisher is unavailable")
            real_publish(
                source_directory_fd,
                source_name,
                destination_directory_fd,
                destination_name,
            )
            if destination_name == run_id:
                created.set()
                if not proceed.wait(5):
                    raise RuntimeError("run publish barrier timed out")

        def create_run() -> None:
            try:
                generation.create_formal_run(
                    formal_root,
                    manifest.generation,
                    run_id,
                    manifest,
                )
            except BaseException as error:
                errors.append(error)

        with (
            patch.object(
                generation.os,
                "mkdir",
                side_effect=mkdir_with_barrier,
            ),
            patch.object(
                generation,
                "_rename_directory_noreplace",
                side_effect=publish_with_barrier,
                create=True,
            ),
        ):
            worker = threading.Thread(target=create_run)
            worker.start()
            self.assertTrue(created.wait(5), "run mkdir was not reached")
            try:
                runs_root.rename(displaced)
                runs_root.symlink_to(outside, target_is_directory=True)
            finally:
                proceed.set()
            worker.join(5)

        self.assertFalse(worker.is_alive(), "run writer did not finish")
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], generation.FormalGenerationError)
        self.assertFalse((outside / run_id).exists())

    def test_run_child_substitution_cannot_receive_manifest(self) -> None:
        generation = load_module("calibration.generation")
        manifest = suite_manifest(generation)
        formal_root = self.root / "formal"
        generation.seal_generation(formal_root, manifest)
        runs_root = formal_root / manifest.generation / "runs"
        run_id = "run-child-substitution"
        run_root = runs_root / run_id
        displaced = runs_root / f"{run_id}.created"

        self.assert_child_substitution_is_rejected(
            generation,
            run_root,
            displaced,
            lambda: generation.create_formal_run(
                formal_root,
                manifest.generation,
                run_id,
                manifest,
            ),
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
        self.assertEqual(target.stat().st_nlink, 1)
        self.assertEqual(
            {entry.name for entry in self.root.iterdir()},
            {target.name},
        )

    def test_preexisting_hardlink_cannot_be_claimed_as_write_once(self) -> None:
        canonical = load_module("shared.canonical")
        source = self.root / "source.json"
        target = self.root / "business-artifact.json"
        source.write_bytes(b'{"value":1}\n')
        os.link(source, target)

        with self.assertRaises(canonical.CanonicalContractError):
            canonical.write_once_json(target, {"value": 1})

        self.assertEqual(source.stat().st_nlink, 2)
        self.assertEqual(target.stat().st_ino, source.stat().st_ino)

    def test_hardlinked_authority_is_rejected_by_digest_and_loader(self) -> None:
        canonical = load_module("shared.canonical")
        source = self.root / "authority-source.json"
        alias = self.root / "authority-alias.json"
        source.write_bytes(b'{"authority":"shared"}\n')
        os.link(source, alias)

        with self.assertRaises(canonical.CanonicalContractError):
            canonical.digest_file(alias)
        with self.assertRaises(canonical.CanonicalContractError):
            canonical.load_object(alias, label="Authority")

    def test_authority_read_rejects_metadata_change_during_hash(self) -> None:
        canonical = load_module("shared.canonical")
        target = self.root / "large-authority.json"
        target.write_bytes(b"x" * (canonical._CHUNK_SIZE + 17))
        real_read = os.read
        read_count = 0

        def mutate_after_first_chunk(descriptor: int, size: int) -> bytes:
            nonlocal read_count
            chunk = real_read(descriptor, size)
            read_count += 1
            if read_count == 1:
                target.write_bytes(b"changed")
            return chunk

        with patch.object(
            canonical.os,
            "read",
            side_effect=mutate_after_first_chunk,
        ):
            with self.assertRaises(canonical.CanonicalContractError):
                canonical.digest_file(target)

    def test_authority_digest_reports_hashed_inode_identity(self) -> None:
        canonical = load_module("shared.canonical")
        target = self.root / "authority.json"
        content = b'{"authority":"stable"}\n'
        target.write_bytes(content)
        expected_identity = (target.stat().st_dev, target.stat().st_ino)
        primitive = getattr(canonical, "digest_file_with_identity", None)

        self.assertIsNotNone(primitive)
        result = primitive(target)

        self.assertEqual(
            result.digest,
            "sha256:" + hashlib.sha256(content).hexdigest(),
        )
        self.assertEqual(result.identity, expected_identity)

    def test_concurrent_same_value_publication_leaves_single_link(self) -> None:
        canonical = load_module("shared.canonical")
        target = self.root / "concurrent.json"
        errors: list[BaseException] = []
        start = threading.Barrier(3)

        def publish() -> None:
            start.wait()
            try:
                canonical.write_once_json(target, {"value": 1})
            except BaseException as error:
                errors.append(error)

        workers = [threading.Thread(target=publish) for _ in range(2)]
        for worker in workers:
            worker.start()
        start.wait()
        for worker in workers:
            worker.join(5)

        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(errors, [])
        self.assertEqual(target.read_bytes(), b'{"value":1}\n')
        self.assertEqual(target.stat().st_nlink, 1)
        self.assertEqual(
            {entry.name for entry in self.root.iterdir()},
            {target.name},
        )

    def test_formal_v2_requires_exact_authority_role_set_before_write(self) -> None:
        generation = load_module("calibration.generation")

        invalid_authorities: list[tuple[str, dict[str, str]]] = []
        for missing in AUTHORITY_FIELDS:
            selected = authority_digests()
            del selected[missing]
            invalid_authorities.append((f"missing-{missing}", selected))
        unknown = authority_digests()
        unknown["placeholder_digest"] = digest("placeholder")
        invalid_authorities.append(("unknown-placeholder", unknown))
        aliased = authority_digests()
        del aliased["instrument_policy_digest"]
        aliased["calibration_contract_digest"] = digest(
            "calibration-contract"
        )
        invalid_authorities.append(("instrument-policy-role-alias", aliased))

        for label, selected in invalid_authorities:
            with self.subTest(case=label):
                formal_root = self.root / label
                with self.assertRaises(generation.FormalGenerationError):
                    manifest = suite_manifest(
                        generation,
                        authorities=selected,
                    )
                    generation.seal_generation(formal_root, manifest)
                self.assertFalse(formal_root.exists())

    def test_one_authority_file_cannot_fill_multiple_roles(self) -> None:
        generation = load_module("calibration.generation")
        authority_root = self.root / "authority"
        authority_root.mkdir()
        authority_files: dict[str, Path] = {}
        for field in AUTHORITY_FIELDS:
            path = authority_root / f"{field}.json"
            path.write_text(f'{{"role":"{field}"}}\n', encoding="utf-8")
            authority_files[field] = path
        authority_files["predicate_registry_digest"] = authority_files[
            "instrument_policy_digest"
        ]

        with self.assertRaises(generation.FormalGenerationError):
            generation.build_suite_manifest(
                "ghb-calibration-v2",
                authority_files,
                digest("runtime-closure"),
                digest("schema-family"),
            )

    def test_authority_swap_uses_identity_from_hashed_descriptor(self) -> None:
        generation = load_module("calibration.generation")
        canonical = load_module("shared.canonical")
        authority_root = self.root / "authority-swap"
        authority_root.mkdir()
        authority_files: dict[str, Path] = {}
        for field in AUTHORITY_FIELDS:
            path = authority_root / f"{field}.json"
            path.write_text(f'{{"role":"{field}"}}\n', encoding="utf-8")
            authority_files[field] = path

        first_role, second_role = AUTHORITY_FIELDS[:2]
        first_path = authority_files[first_role]
        second_path = authority_files[second_role]
        displaced_second = authority_root / "second-original.json"
        first_identity = (first_path.stat().st_dev, first_path.stat().st_ino)
        real_digest = canonical.digest_file
        real_stable_digest = getattr(
            canonical,
            "digest_file_with_identity",
            None,
        )
        attacked = False

        def substitute_first_inode(path: Path) -> None:
            nonlocal attacked
            if attacked or path != second_path:
                return
            second_path.rename(displaced_second)
            first_path.rename(second_path)
            attacked = True

        def digest_after_substitution(path: Path) -> str:
            substitute_first_inode(path)
            return real_digest(path)

        def stable_digest_after_substitution(path: Path) -> object:
            substitute_first_inode(path)
            if real_stable_digest is None:
                raise AssertionError("stable digest primitive is unavailable")
            return real_stable_digest(path)

        with (
            patch.object(
                generation,
                "digest_file",
                side_effect=digest_after_substitution,
                create=True,
            ),
            patch.object(
                generation,
                "digest_file_with_identity",
                side_effect=stable_digest_after_substitution,
                create=True,
            ),
        ):
            with self.assertRaises(generation.FormalGenerationError):
                generation.build_suite_manifest(
                    "ghb-calibration-v2",
                    authority_files,
                    digest("runtime-closure"),
                    digest("schema-family"),
                )

        self.assertTrue(attacked, "Authority substitution did not execute")
        self.assertFalse(first_path.exists())
        self.assertEqual(
            (second_path.stat().st_dev, second_path.stat().st_ino),
            first_identity,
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
