from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "runner"
TESTS = Path(__file__).resolve().parent
import sys

sys.path.insert(0, str(RUNNER))
sys.path.insert(0, str(TESTS))

from calibration import generation  # noqa: E402
from calibration.stage_c_handoff_v2 import (  # noqa: E402
    ARCHIVE_NAME,
    HeldStageCHandoff,
    StageCHandoffError,
    StageCHandoffInputs,
    build_stage_c_handoff,
    open_stage_c_handoff,
)
from shared.canonical import canonical_bytes, digest_value  # noqa: E402
from test_stage_c_handoff_v2 import (  # noqa: E402
    GENERATION,
    HandoffFixture,
    LONG_FORMAL_BASENAME,
    _git,
    _write,
)
from verifier import verifier_b  # noqa: E402
from verifier.stage_c_handoff_b_v2 import (  # noqa: E402
    HeldStageCHandoffB,
    StageCHandoffBError,
    open_stage_c_handoff as open_stage_c_handoff_b,
)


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
REVIEWED_HANDOFF_FIELDS = (
    "reviewed_source_bundle_digest",
    "reviewed_generation_index_digest",
    "reviewed_verified_closure_digest",
    "reviewed_pre_i2_result_digest",
    "reviewed_phase1a_report_digest",
    "reviewed_evidence_manifest_digest",
    "reviewed_handoff_manifest_digest",
    "reviewed_handoff_archive_digest",
)


def _digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def _suite(generation_id: str) -> generation.SuiteManifest:
    authorities = {
        field: _digest(f"{generation_id}:{field}")
        for field in AUTHORITY_FIELDS
    }
    limits = (
        {
            "max_root_entries": 1536,
            "max_single_artifact_bytes": 4194304,
            "max_total_bytes": 536870912,
        }
        if generation_id == GENERATION
        else {
            "max_root_entries": 1024,
            "max_single_artifact_bytes": 4194304,
            "max_total_bytes": 268435456,
        }
    )
    return generation.SuiteManifest.from_json(
        {
            "authority_digests": dict(sorted(authorities.items())),
            "authority_tree_digest": digest_value(
                dict(sorted(authorities.items()))
            ),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "bwrap_digest": _digest("bwrap"),
            "bwrap_path": "/usr/bin/bwrap",
            "bwrap_version": "bubblewrap fixture",
            "formal_namespace_limits": limits,
            "generated_at": "2026-07-31T00:00:00Z",
            "generation": generation_id,
            "generator_identity": "stage-c-fixture",
            "manifest_version": 2,
            "python_executable_digest": _digest("python"),
            "python_executable_path": "/usr/bin/python3",
            "runtime_bundle_binding_digest": _digest("runtime-binding"),
            "runtime_bundle_inventory_digest": _digest("runtime-inventory"),
            "runtime_bundle_manifest_digest": _digest("runtime-manifest"),
            "runtime_closure_digest": _digest("runtime-closure"),
            "schema_family_digest": _digest("schema-family"),
        }
    )


def _review_record(
    suite: generation.SuiteManifest,
    bindings: dict[str, str] | None = None,
) -> dict[str, object]:
    record: dict[str, object] = {
        "arm_treatment_digest": suite.authority_digests[
            "arm_treatment_digest"
        ],
        "base_sha": suite.benchmark_base_commit,
        "covered_task_ids": ["K-O04", "K-C02", "K-C03", "K-C04"],
        "critical_mutation_catalog_digest": suite.authority_digests[
            "critical_mutation_catalog_digest"
        ],
        "evaluator_a_digest": suite.authority_digests[
            "evaluator_a_digest"
        ],
        "head_sha": suite.benchmark_head_commit,
        "independent_oracle_digest": suite.authority_digests[
            "independent_oracle_digest"
        ],
        "record_type": "calibration_i2_review",
        "review_method": "isolated-exact-handoff-review",
        "reviewed_at": "2026-07-31T01:00:00Z",
        "reviewer_identity": "stage-c-independent-reviewer",
        "sandbox_contract_digest": suite.authority_digests[
            "sandbox_contract_digest"
        ],
        "signature_mode": "local-unsigned",
        "suite_generation": suite.generation,
        "suite_manifest_digest": suite.digest,
        "task_public_spec_digest": suite.authority_digests[
            "task_public_spec_digest"
        ],
        "unresolved_findings": [],
        "verdict": "pass",
        "verifier_b_digest": suite.authority_digests[
            "verifier_b_digest"
        ],
    }
    if bindings is not None:
        record.update(bindings)
    record["record_digest"] = digest_value(record)
    return record


def _replace_record_field(
    record: dict[str, object],
    field: str,
    value: object,
) -> dict[str, object]:
    changed = dict(record)
    changed[field] = value
    changed.pop("record_digest")
    changed["record_digest"] = digest_value(changed)
    return changed


def _clone_unissued_handoff(source: object, target_type: type) -> object:
    clone = object.__new__(target_type)
    source_dict = getattr(source, "__dict__", None)
    if isinstance(source_dict, dict):
        for name, value in source_dict.items():
            object.__setattr__(clone, name, value)
        return clone
    for selected_type in type(source).__mro__:
        slots = getattr(selected_type, "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name == "__weakref__" or not hasattr(source, name):
                continue
            object.__setattr__(clone, name, getattr(source, name))
    return clone


class GlobalM0ReviewBindingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.fixture = HandoffFixture(self.root / "root-a")
        self.archive = self.fixture.archive()
        self.suite = _suite(GENERATION)

    def test_g10_record_requires_all_eight_exact_handoff_digests(self) -> None:
        with open_stage_c_handoff(self.archive) as handoff:
            record = _review_record(
                self.suite,
                dict(handoff.review_digests),
            )
            validated = generation.validate_i2_review_record(
                record,
                self.suite,
                handoff=handoff,
            )
            binding = generation.validate_global_m0_review_binding(
                record,
                handoff,
            )

            self.assertTrue(validated.valid)
            self.assertTrue(binding.valid)
            self.assertEqual(
                set(record),
                {
                    "record_type",
                    "suite_generation",
                    "suite_manifest_digest",
                    "base_sha",
                    "head_sha",
                    *REVIEW_AUTHORITY_FIELDS,
                    "reviewer_identity",
                    "review_method",
                    "covered_task_ids",
                    "verdict",
                    "unresolved_findings",
                    "reviewed_at",
                    "signature_mode",
                    *REVIEWED_HANDOFF_FIELDS,
                    "record_digest",
                },
            )

            for field in REVIEWED_HANDOFF_FIELDS:
                missing = dict(record)
                missing.pop(field)
                missing.pop("record_digest")
                missing["record_digest"] = digest_value(missing)
                with self.subTest(field=field):
                    result = generation.validate_i2_review_record(
                        missing,
                        self.suite,
                        handoff=handoff,
                    )
                    self.assertFalse(result.valid)
                    self.assertIn(
                        f"missing_field:{field}",
                        result.reason_codes,
                    )

    def test_generation_and_verifier_b_reject_each_reviewed_digest_drift(
        self,
    ) -> None:
        with (
            open_stage_c_handoff(self.archive) as handoff_a,
            open_stage_c_handoff_b(self.archive) as handoff_b,
        ):
            record = _review_record(
                self.suite,
                dict(handoff_a.review_digests),
            )
            self.assertTrue(
                verifier_b.validate_global_m0_review_binding(
                    record,
                    handoff_b,
                ).valid
            )
            for field in REVIEWED_HANDOFF_FIELDS:
                changed = _replace_record_field(
                    record,
                    field,
                    _digest(f"changed:{field}"),
                )
                with self.subTest(field=field, validator="A"):
                    result_a = generation.validate_global_m0_review_binding(
                        changed,
                        handoff_a,
                    )
                    self.assertFalse(result_a.valid)
                    self.assertIn(
                        f"{field}_mismatch",
                        result_a.reason_codes,
                    )
                with self.subTest(field=field, validator="B"):
                    result_b = verifier_b.validate_global_m0_review_binding(
                        changed,
                        handoff_b,
                    )
                    self.assertFalse(result_b.valid)
                    self.assertIn(
                        f"{field}_mismatch",
                        result_b.reason_codes,
                    )

    def test_a_and_b_binding_interfaces_require_exact_record_bytes(
        self,
    ) -> None:
        with (
            open_stage_c_handoff(self.archive) as handoff_a,
            open_stage_c_handoff_b(self.archive) as handoff_b,
        ):
            record = _review_record(
                self.suite,
                dict(handoff_a.review_digests),
            )
            malformed = (
                dict(handoff_a.review_digests),
                {**record, "unexpected": "field"},
                {**record, "record_digest": _digest("stale-record")},
            )
            for ordinal, changed in enumerate(malformed):
                with self.subTest(ordinal=ordinal):
                    result_a = generation.validate_global_m0_review_binding(
                        changed,
                        handoff_a,
                    )
                    result_b = verifier_b.validate_global_m0_review_binding(
                        changed,
                        handoff_b,
                    )
                    self.assertFalse(result_a.valid)
                    self.assertFalse(result_b.valid)

    def test_only_intact_factory_issued_handoffs_can_bind_reviews(
        self,
    ) -> None:
        with (
            open_stage_c_handoff(self.archive) as handoff_a,
            open_stage_c_handoff_b(self.archive) as handoff_b,
        ):
            direct_cases = (
                (
                    HeldStageCHandoff,
                    StageCHandoffError,
                    {
                        "archive_digest": handoff_a.archive_digest,
                        "manifest": json.loads(handoff_a._manifest_raw),
                        "manifest_raw": handoff_a._manifest_raw,
                        "objects": handoff_a._objects,
                        "rows": handoff_a._rows,
                    },
                ),
                (
                    HeldStageCHandoffB,
                    StageCHandoffBError,
                    {
                        "archive_digest": handoff_b.archive_digest,
                        "manifest": json.loads(handoff_b._manifest_raw),
                        "manifest_raw": handoff_b._manifest_raw,
                        "objects": handoff_b._objects,
                    },
                ),
            )
            for held_type, error_type, arguments in direct_cases:
                temporary = tempfile.TemporaryDirectory()
                arguments["temporary"] = temporary
                with self.subTest(case="direct", held=held_type.__name__):
                    try:
                        with self.assertRaises(error_type):
                            held_type(**arguments)
                    finally:
                        temporary.cleanup()

            class ForgedA(HeldStageCHandoff):
                pass

            class ForgedB(HeldStageCHandoffB):
                pass

            forged_a = _clone_unissued_handoff(handoff_a, ForgedA)
            forged_b = _clone_unissued_handoff(handoff_b, ForgedB)
            record = _review_record(
                self.suite,
                dict(handoff_a.review_digests),
            )
            self.assertFalse(
                generation.validate_global_m0_review_binding(
                    record,
                    forged_a,
                ).valid
            )
            self.assertFalse(
                verifier_b.validate_global_m0_review_binding(
                    record,
                    forged_b,
                ).valid
            )

            for handoff, validator in (
                (handoff_a, generation.validate_global_m0_review_binding),
                (handoff_b, verifier_b.validate_global_m0_review_binding),
            ):
                replacement = {
                    **dict(handoff.review_digests),
                    "reviewed_source_bundle_digest": _digest(
                        "forged-source"
                    ),
                }
                field = (
                    "_review_digests"
                    if isinstance(
                        getattr(type(handoff), "review_digests", None),
                        property,
                    )
                    else "review_digests"
                )
                object.__setattr__(handoff, field, replacement)
                changed_record = _review_record(self.suite, replacement)
                with self.subTest(
                    case="snapshot-replacement",
                    held=type(handoff).__name__,
                ):
                    self.assertFalse(
                        validator(changed_record, handoff).valid
                    )
                    with self.assertRaises((TypeError, ValueError)):
                        replace(handoff)

    def test_close_revokes_issuance_even_if_closed_flag_is_rewritten(
        self,
    ) -> None:
        for opener, validator in (
            (
                open_stage_c_handoff,
                generation.validate_global_m0_review_binding,
            ),
            (
                open_stage_c_handoff_b,
                verifier_b.validate_global_m0_review_binding,
            ),
        ):
            handoff = opener(self.archive)
            record = _review_record(
                self.suite,
                dict(handoff.review_digests),
            )
            handoff.close()
            field = (
                "_closed"
                if isinstance(
                    getattr(type(handoff), "closed", None),
                    property,
                )
                else "closed"
            )
            object.__setattr__(handoff, field, False)
            with self.subTest(opener=opener.__module__):
                self.assertFalse(validator(record, handoff).valid)

    def _variant(self, kind: str) -> tuple[HandoffFixture, Path]:
        fixture = HandoffFixture(self.root / f"variant-{kind}")
        if kind == "source_bundle":
            _git(
                "tag",
                "review-extra",
                fixture.base_commit,
                cwd=fixture.source_repo,
            )
            fixture.source_bundle.unlink()
            _git(
                "bundle",
                "create",
                str(fixture.source_bundle),
                "refs/heads/main",
                "refs/tags/review-extra",
                cwd=fixture.source_repo,
            )
            fixture.source_bundle.chmod(0o644)
            value = dict(fixture.source_manifest_value)
            value["required_refs"] = [
                {
                    "commit": fixture.head_commit,
                    "name": "refs/heads/main",
                },
                {
                    "commit": fixture.base_commit,
                    "name": "refs/tags/review-extra",
                },
            ]
            fixture.source_manifest_value = value
            _write(
                fixture.source_manifest,
                canonical_bytes(value),
                0o644,
            )
        elif kind == "generation_index":
            index = next(fixture.state_root.glob("generation--*--index.json"))
            _write(
                index,
                canonical_bytes(
                    {
                        "generation": GENERATION,
                        "record_type": "generation_index",
                        "variant": "root-b",
                    }
                ),
            )
        elif kind == "verified_closure":
            fixture.verified_closure_digest = _digest("changed-closure")
            fixture.inputs = replace(
                fixture.inputs,
                verified_closure_digest=fixture.verified_closure_digest,
            )
        elif kind == "pre_i2_result":
            value = json.loads(fixture.pre_i2_result.read_bytes())
            value["variant"] = "root-b"
            _write(fixture.pre_i2_result, canonical_bytes(value), 0o644)
        elif kind == "phase1a_report":
            report = fixture.report_root / "phase1a-hardening-report.json"
            value = json.loads(report.read_bytes())
            value["variant"] = "root-b"
            _write(report, canonical_bytes(value), 0o644)
        elif kind == "evidence_manifest":
            path = (
                fixture.evidence_root
                / "authoritative"
                / "evidence-manifest.json"
            )
            value = json.loads(path.read_bytes())
            value["artifacts"] = [
                {
                    "artifact_digest": _digest("variant-evidence"),
                    "artifact_path": "variant.log",
                }
            ]
            body = {
                key: item
                for key, item in value.items()
                if key != "manifest_content_digest"
            }
            value["manifest_content_digest"] = digest_value(body)
            _write(path, canonical_bytes(value))
        elif kind == "run_artifact":
            artifact = fixture.state_root / LONG_FORMAL_BASENAME
            value = json.loads(artifact.read_bytes())
            value["variant"] = "root-b"
            _write(artifact, canonical_bytes(value))
        elif kind == "handoff_manifest":
            fixture.review_instructions.chmod(0o444)
        else:
            raise AssertionError(f"unknown variant: {kind}")
        return fixture, fixture.archive()

    def test_record_bound_to_root_a_rejects_root_b_with_same_suite(self) -> None:
        with open_stage_c_handoff(self.archive) as handoff_a:
            record = _review_record(
                self.suite,
                dict(handoff_a.review_digests),
            )

        expectations = {
            "source_bundle": "reviewed_source_bundle_digest_mismatch",
            "generation_index": (
                "reviewed_generation_index_digest_mismatch"
            ),
            "verified_closure": (
                "reviewed_verified_closure_digest_mismatch"
            ),
            "pre_i2_result": "reviewed_pre_i2_result_digest_mismatch",
            "phase1a_report": (
                "reviewed_phase1a_report_digest_mismatch"
            ),
            "evidence_manifest": (
                "reviewed_evidence_manifest_digest_mismatch"
            ),
            "handoff_manifest": (
                "reviewed_handoff_manifest_digest_mismatch"
            ),
            "run_artifact": (
                "reviewed_handoff_manifest_digest_mismatch"
            ),
        }
        for kind, expected_reason in expectations.items():
            fixture, archive = self._variant(kind)
            with (
                self.subTest(kind=kind),
                open_stage_c_handoff(archive) as handoff_a,
                open_stage_c_handoff_b(archive) as handoff_b,
            ):
                result_a = generation.validate_global_m0_review_binding(
                    record,
                    handoff_a,
                )
                result_b = verifier_b.validate_global_m0_review_binding(
                    record,
                    handoff_b,
                )
                self.assertFalse(result_a.valid)
                self.assertFalse(result_b.valid)
                self.assertIn(expected_reason, result_a.reason_codes)
                self.assertIn(expected_reason, result_b.reason_codes)
                self.assertIn(
                    "reviewed_handoff_archive_digest_mismatch",
                    result_a.reason_codes,
                )
                self.assertIn(
                    "reviewed_handoff_archive_digest_mismatch",
                    result_b.reason_codes,
                )
            del fixture

    def test_validation_rejects_unpacked_or_released_handoff(self) -> None:
        handoff = open_stage_c_handoff(self.archive)
        record = _review_record(self.suite, dict(handoff.review_digests))
        handoff.close()

        released = generation.validate_global_m0_review_binding(
            record,
            handoff,
        )
        unpacked = generation.validate_global_m0_review_binding(
            record,
            self.root,
        )
        self.assertFalse(released.valid)
        self.assertIn("handoff_released", released.reason_codes)
        self.assertFalse(unpacked.valid)
        self.assertIn("handoff_not_held", unpacked.reason_codes)

    def test_g9_record_shape_and_bounded_validation_remain_unchanged(self) -> None:
        suite = _suite("ghb-calibration-v2-g9")
        record = _review_record(suite)

        result = generation.validate_i2_review_record(record, suite)

        self.assertTrue(result.valid)
        self.assertEqual(result.status, "pass")
        injected = _replace_record_field(
            record,
            "reviewed_handoff_archive_digest",
            _digest("archive"),
        )
        rejected = generation.validate_i2_review_record(injected, suite)
        self.assertFalse(rejected.valid)
        self.assertIn(
            "unknown_field:reviewed_handoff_archive_digest",
            rejected.reason_codes,
        )


if __name__ == "__main__":
    unittest.main()
