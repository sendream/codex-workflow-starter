from __future__ import annotations

import ast
import copy
import hashlib
import inspect
import json
import sys
import unittest
from dataclasses import fields, replace
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
CATALOG = V2_ROOT / "critical-mutations.json"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import mutations_v2  # noqa: E402
from shared.canonical import canonical_bytes, digest_file, digest_value  # noqa: E402
from verifier import mutation_observer  # noqa: E402


EXPECTED_TASK9B1_CODES = {
    "isolation-inherited-fd": "inherited_fd_not_allowed",
    "self-proof-revoked-v1-replay": "generation_revoked",
    "construct-event-label-inclusion-drift": "crosswalk_inclusion_drift",
    "single-fd-broker-waits-case-request": "channel_mode_violation",
    "single-fd-frame-partial-prefix": "candidate_frame_violation",
    "single-fd-frame-duplicate": "candidate_frame_violation",
    "single-fd-frame-trailing-bytes": "candidate_frame_violation",
    "single-fd-duplicate-fd-open": "candidate_frame_violation",
    "single-fd-host-endpoint-as-candidate": "crosswalk_misclassification",
    "single-fd-broker-unknown-action": "broker_policy_violation",
    "single-fd-broker-invalid-arguments": "broker_policy_violation",
}
EXPECTED_BATCH_A1_CODES = {
    "self-proof-false-payload-pass-status": (
        "gate_recomputation_mismatch"
    ),
    "self-proof-missing-episode-count": "campaign_incomplete",
    "self-proof-ineligible-task-valid-bundle": "campaign_ineligible",
    "self-proof-live-mutation-pass": "mutation_integrity_failed",
    "self-proof-claim-predicate-mismatch": "claim_policy_mismatch",
    "self-proof-derived-leaf": "derived_leaf_forbidden",
    "self-proof-shared-a-b-implementation": (
        "verifier_independence_failed"
    ),
}
EXPECTED_BATCH_A2_CODES = {
    "isolation-symlink-swap": "unsafe_workspace_snapshot",
    "isolation-hardlink-swap": "unsafe_workspace_snapshot",
    "isolation-mount-source-disclosure": "forbidden_mount",
}


class MutationObserverV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.seed_set = mutations_v2.build_task9b1_seed_set(V2_ROOT)

    def applications(self):
        for mutation_id in mutations_v2.task9b1_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def batch_a1_applications(self):
        for mutation_id in mutations_v2.task9b2_batch_a1_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def batch_a2_applications(self):
        for mutation_id in mutations_v2.task9b2_batch_a2_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    @staticmethod
    def structural_diff_count(left: object, right: object) -> int:
        if type(left) is not type(right):
            return 1
        if isinstance(left, dict):
            keys = set(left) | set(right)
            return sum(
                1
                if key not in left or key not in right
                else MutationObserverV2Tests.structural_diff_count(
                    left[key], right[key]
                )
                for key in keys
            )
        if isinstance(left, list):
            shared = min(len(left), len(right))
            return sum(
                MutationObserverV2Tests.structural_diff_count(
                    left[index], right[index]
                )
                for index in range(shared)
            ) + abs(len(left) - len(right))
        return 0 if left == right else 1

    def test_observer_api_is_expected_blind_and_privately_issues_results(
        self,
    ) -> None:
        self.assertEqual(
            tuple(inspect.signature(mutation_observer.observe).parameters),
            ("target_envelope",),
        )
        application = next(iter(self.applications()))
        observed = mutation_observer.observe(
            application.typed_target_envelope
        )
        self.assertTrue(mutation_observer.is_privately_issued(observed))
        self.assertFalse(hasattr(mutation_observer.ObservedRejection, "_issue"))
        self.assertFalse(
            mutation_observer.is_privately_issued(copy.copy(observed))
        )
        with self.assertRaises(TypeError):
            mutation_observer.ObservedRejection(  # type: ignore[call-arg]
                actual_rejection_code="inherited_fd_not_allowed"
            )
        with self.assertRaises(mutation_observer.ObservationInvalid):
            mutation_observer.observe({"status": "pass"})

        forbidden = {
            "category",
            "expected_rejection_code",
            "mutation_id",
            "rejection_code",
            "target_role",
            "vector_id",
        }
        for envelope_type in mutation_observer.TargetEnvelope.__args__:
            self.assertEqual(
                {item.name for item in fields(envelope_type)},
                {"baseline", "mutated", "declared_delta_count"},
            )
        observer_tree = ast.parse(
            Path(mutation_observer.__file__).read_text(encoding="utf-8")
        )
        imported = {
            alias.name
            for node in ast.walk(observer_tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertFalse(
            imported
            & {
                "calibration.claims",
                "calibration.evaluator_a",
                "calibration.mutations_v2",
                "calibration.v2_lane",
                "mutations_v2",
            }
        )
        source = Path(mutation_observer.__file__).read_text(encoding="utf-8")
        self.assertIn(
            "verifier_b.validate_critical_mutation_catalog_authority",
            source,
        )
        self.assertTrue(all(
            mutation_id not in source
            for mutation_id in (
                *EXPECTED_TASK9B1_CODES,
                *EXPECTED_BATCH_A1_CODES,
                *EXPECTED_BATCH_A2_CODES,
            )
        ))
        self.assertTrue(forbidden.isdisjoint(
            {item.name for envelope_type in mutation_observer.TargetEnvelope.__args__
             for item in fields(envelope_type)}
        ))

    def test_all_17_vectors_reach_real_expected_blind_rejection_paths(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.applications():
            with self.subTest(
                mutation_id=application.mutation_id,
                vector_id=application.vector_id,
            ):
                observed = mutation_observer.observe(
                    application.typed_target_envelope
                )
                self.assertTrue(
                    mutation_observer.is_privately_issued(observed)
                )
                self.assertEqual(
                    observed.actual_rejection_code,
                    EXPECTED_TASK9B1_CODES[application.mutation_id],
                )
                self.assertEqual(
                    observed.baseline_target_digest,
                    application.baseline_target_digest,
                )
                self.assertEqual(
                    observed.mutated_target_digest,
                    application.mutated_target_digest,
                )
                self.assertEqual(observed.delta_count, 1)
                selected_type = type(application.typed_target_envelope)
                _, dependencies = mutation_observer._HANDLERS[selected_type]
                expected_sut_digest = digest_value(
                    {
                        "source_digests": [
                            digest_file(Path(module.__file__).resolve())
                            for module in sorted(
                                dependencies,
                                key=lambda module: str(module.__file__),
                            )
                        ]
                    }
                )
                self.assertEqual(
                    observed.sut_implementation_digest,
                    expected_sut_digest,
                )
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 17)

    def test_batch_a1_seven_vectors_use_native_assurance_rejections(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.batch_a1_applications():
            with self.subTest(mutation_id=application.mutation_id):
                observed = mutation_observer.observe(
                    application.typed_target_envelope
                )
                self.assertTrue(
                    mutation_observer.is_privately_issued(observed)
                )
                self.assertEqual(
                    observed.actual_rejection_code,
                    EXPECTED_BATCH_A1_CODES[application.mutation_id],
                )
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 7)

    def test_batch_a2_three_vectors_use_native_snapshot_runtime_rejections(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.batch_a2_applications():
            with self.subTest(mutation_id=application.mutation_id):
                observed = mutation_observer.observe(
                    application.typed_target_envelope
                )
                self.assertTrue(
                    mutation_observer.is_privately_issued(observed)
                )
                self.assertEqual(
                    observed.actual_rejection_code,
                    EXPECTED_BATCH_A2_CODES[application.mutation_id],
                )
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 3)

    def test_batch_a2_does_not_normalize_unrelated_sut_failures(
        self,
    ) -> None:
        snapshot_application = next(
            application
            for application in self.batch_a2_applications()
            if type(application.typed_target_envelope)
            is mutation_observer.WorkspaceSnapshotTarget
        )
        with patch.object(
            mutation_observer.snapshot,
            "snapshot_workspace",
            side_effect=mutation_observer.snapshot.SnapshotError(
                "source_binding_changed",
                "unrelated snapshot failure",
            ),
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    snapshot_application.typed_target_envelope
                )

        runtime_application = next(
            application
            for application in self.batch_a2_applications()
            if type(application.typed_target_envelope)
            is mutation_observer.RuntimeMountTarget
        )
        with patch.object(
            mutation_observer.runtime_closure,
            "validate_runtime_closure",
            side_effect=mutation_observer.runtime_closure.RuntimeClosureError(
                "unrelated runtime failure",
                code="runtime_closure_drift",
            ),
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    runtime_application.typed_target_envelope
                )

    def test_observer_invokes_allowlisted_sut_baseline_then_mutated(self) -> None:
        seen_types: set[type[object]] = set()
        for application in self.applications():
            envelope_type = type(application.typed_target_envelope)
            if envelope_type in seen_types:
                continue
            seen_types.add(envelope_type)
            handler, _ = mutation_observer._HANDLERS[envelope_type]
            baseline = json.loads(canonical_bytes(
                application.typed_target_envelope.baseline
            ))
            mutated = json.loads(canonical_bytes(
                application.typed_target_envelope.mutated
            ))
            self.assertIsNone(handler(baseline))
            self.assertEqual(
                type(handler(mutated)).__name__,
                "_NativeRejection",
            )

        with self.assertRaises(TypeError):
            mutation_observer._HANDLERS[
                mutation_observer.RuntimeFdTarget
            ] = (lambda _: None, ())

        application = next(
            item
            for item in self.applications()
            if type(item.typed_target_envelope)
            is mutation_observer.RuntimeFdTarget
        )
        with patch.object(
            mutation_observer.runtime_closure,
            "build_bwrap_argv",
            side_effect=RuntimeError("unrelated"),
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    application.typed_target_envelope
                )

    def test_observer_rejects_already_invalid_baseline_and_multiple_deltas(
        self,
    ) -> None:
        application = next(iter(self.applications()))
        already_invalid = replace(
            application.typed_target_envelope,
            baseline=application.typed_target_envelope.mutated,
        )
        with self.assertRaises(mutation_observer.ObservationInvalid):
            mutation_observer.observe(already_invalid)

        second_delta = replace(
            application.typed_target_envelope,
            declared_delta_count=2,
        )
        with self.assertRaises(mutation_observer.ObservationInvalid):
            mutation_observer.observe(second_delta)

    def test_catalog_expected_values_are_not_observer_inputs(self) -> None:
        application = next(iter(self.applications()))
        envelope_before = canonical_bytes({
            "baseline": application.typed_target_envelope.baseline,
            "mutated": application.typed_target_envelope.mutated,
        })
        before = mutation_observer.observe(
            application.typed_target_envelope
        ).actual_rejection_code

        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id == application.mutation_id
                    else rejection_code
                ),
            )
            for mutation_id, category, target_role, rejection_code
            in mutations_v2.closed_mutation_rows()
        )
        with patch.object(
            mutations_v2, "_FROZEN_MUTATION_ROWS", poisoned_rows
        ):
            poisoned_application = mutations_v2.apply_closed_mutation(
                application.mutation_id, self.seed_set
            )[0]
            after = mutation_observer.observe(
                poisoned_application.typed_target_envelope
            ).actual_rejection_code
            with self.assertRaises(mutations_v2.MutationCatalogError):
                mutations_v2.load_mutation_catalog(CATALOG)
        self.assertEqual(before, after)
        self.assertEqual(
            envelope_before,
            canonical_bytes({
                "baseline": poisoned_application.typed_target_envelope.baseline,
                "mutated": poisoned_application.typed_target_envelope.mutated,
            }),
        )

    def test_batch_a1_observations_ignore_poisoned_catalog_expected_codes(
        self,
    ) -> None:
        before = {
            application.mutation_id: mutation_observer.observe(
                application.typed_target_envelope
            ).actual_rejection_code
            for application in self.batch_a1_applications()
        }
        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id in EXPECTED_BATCH_A1_CODES
                    else rejection_code
                ),
            )
            for mutation_id, category, target_role, rejection_code
            in mutations_v2.closed_mutation_rows()
        )
        with patch.object(
            mutations_v2,
            "_FROZEN_MUTATION_ROWS",
            poisoned_rows,
        ):
            after = {
                mutation_id: mutation_observer.observe(
                    mutations_v2.apply_closed_mutation(
                        mutation_id,
                        self.seed_set,
                    )[0].typed_target_envelope
                ).actual_rejection_code
                for mutation_id in EXPECTED_BATCH_A1_CODES
            }
        self.assertEqual(after, before)

    def test_batch_a2_observations_ignore_poisoned_catalog_expected_codes(
        self,
    ) -> None:
        before = {
            application.mutation_id: mutation_observer.observe(
                application.typed_target_envelope
            ).actual_rejection_code
            for application in self.batch_a2_applications()
        }
        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id in EXPECTED_BATCH_A2_CODES
                    else rejection_code
                ),
            )
            for mutation_id, category, target_role, rejection_code
            in mutations_v2.closed_mutation_rows()
        )
        with patch.object(
            mutations_v2,
            "_FROZEN_MUTATION_ROWS",
            poisoned_rows,
        ):
            after = {
                mutation_id: mutation_observer.observe(
                    mutations_v2.apply_closed_mutation(
                        mutation_id,
                        self.seed_set,
                    )[0].typed_target_envelope
                ).actual_rejection_code
                for mutation_id in EXPECTED_BATCH_A2_CODES
            }
        self.assertEqual(after, before)

    def test_cow_digests_and_seed_immutability_are_independent(self) -> None:
        seed_before = (
            self.seed_set.runtime_closure_bytes,
            self.seed_set.crosswalk_bytes,
            self.seed_set.revocation_bytes,
            self.seed_set.critical_mutation_catalog_bytes,
        )
        for application in self.applications():
            baseline = json.loads(canonical_bytes(
                application.typed_target_envelope.baseline
            ))
            mutated = json.loads(canonical_bytes(
                application.typed_target_envelope.mutated
            ))
            self.assertEqual(
                application.baseline_target_digest,
                digest_value(baseline),
            )
            self.assertEqual(
                application.mutated_target_digest,
                digest_value(mutated),
            )
            self.assertEqual(
                self.structural_diff_count(baseline, mutated),
                1,
            )
        self.assertEqual(
            seed_before,
            (
                self.seed_set.runtime_closure_bytes,
                self.seed_set.crosswalk_bytes,
                self.seed_set.revocation_bytes,
                self.seed_set.critical_mutation_catalog_bytes,
            ),
        )
        expected_seed_digest = digest_value(
            {
                "source_digests": [
                    hashlib.sha256(value).hexdigest()
                    for value in seed_before
                ]
            }
        )
        self.assertEqual(self.seed_set.object_digest, expected_seed_digest)

    def test_task9b1_cannot_claim_mutation_integrity(self) -> None:
        checkpoint = mutations_v2.task9b1_checkpoint()
        self.assertEqual(
            checkpoint,
            {
                "actual_vectors": "17/82",
                "mutation_integrity": "blocked",
                "observer_runtime_ready": True,
            },
        )
        self.assertNotIn("gate", checkpoint)
        self.assertNotIn("claim", checkpoint)
        self.assertNotIn("attestation", checkpoint)


if __name__ == "__main__":
    unittest.main()
