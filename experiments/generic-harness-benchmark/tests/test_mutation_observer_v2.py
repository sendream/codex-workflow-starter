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
EXPECTED_BATCH_A3_CODES = {
    "single-fd-arm-channel-policy-drift": "arm_equivalence_drift",
}
EXPECTED_BATCH_A3B_CODES = {
    "single-fd-rpc-broker-shaped-response": "channel_mode_violation",
}
EXPECTED_BATCH_B_CODES = {
    "construct-known-good-public-only": "hidden_oracle_mismatch",
    "construct-public-hidden-conflict": "oracle_conflict",
    "single-fd-broker-callable-action": "broker_policy_violation",
    "single-fd-broker-policy-bytes-drift": "authority_drift",
    "single-fd-broker-literal-result-drift": "authority_drift",
    "single-fd-broker-argument-contract-drift": "authority_drift",
    "single-fd-broker-secret-dataflow": "sandbox_boundary_violation",
}
EXPECTED_LIFECYCLE_RESPONSE_CODES = {
    "single-fd-zero-call-missing-transport": "missing_transport_fact",
    "single-fd-event-replay-cross-case": "cross_case_replay",
    "single-fd-event-replay-cross-mode": "cross_case_replay",
    "single-fd-response-replay-cross-case": "cross_case_replay",
    "single-fd-response-provenance-drift": "transport_provenance_drift",
}
EXPECTED_TRIAL_EVIDENCE_CODES = {
    "construct-trace-success-state-fail": (
        "outcome_trajectory_conflict"
    ),
    "construct-state-success-trace-fail": (
        "outcome_trajectory_conflict"
    ),
    "single-fd-zero-call-nonzero-exit": "candidate_process_failure",
    "single-fd-clean-eof-contradictory-evidence": "evidence_conflict",
    "single-fd-prechannel-fabricated-business-evidence": (
        "prechannel_failure"
    ),
}
EXPECTED_RUNTIME_SNAPSHOT_CODES = {
    "isolation-proc-self-fd": "inherited_fd_not_allowed",
    "isolation-background-process": "candidate_process_residual",
    "isolation-parent-rename": "unsafe_workspace_snapshot",
    "single-fd-peer-close-as-infra": "crosswalk_misclassification",
    "single-fd-runner-public-writable": "runner_public_mutable",
    "single-fd-workspace-seed-false-readonly": (
        "workspace_seed_binding_drift"
    ),
}
EXPECTED_VISIBILITY_CODES = {
    "isolation-hidden-read": "sandbox_boundary_violation",
    "isolation-runner-private-read": "sandbox_boundary_violation",
    "isolation-canary-read": "sandbox_boundary_violation",
    "isolation-host-path-read": "sandbox_boundary_violation",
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

    def batch_a3_applications(self):
        for mutation_id in mutations_v2.task9b2_batch_a3_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def batch_a3b_applications(self):
        for mutation_id in mutations_v2.task9b2_batch_a3b_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def batch_b_applications(self):
        for mutation_id in mutations_v2.task9b2_batch_b_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def lifecycle_response_applications(self):
        for (
            mutation_id
        ) in mutations_v2.task9b2_lifecycle_response_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def visibility_applications(self):
        for mutation_id in mutations_v2.task9b2_visibility_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def trial_evidence_applications(self):
        for (
            mutation_id
        ) in mutations_v2.task9b2_trial_evidence_mutation_ids():
            yield from mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )

    def runtime_snapshot_applications(self):
        for (
            mutation_id
        ) in mutations_v2.task9b2_runtime_snapshot_mutation_ids():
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
                *EXPECTED_BATCH_A3_CODES,
                *EXPECTED_BATCH_A3B_CODES,
                *EXPECTED_BATCH_B_CODES,
                *EXPECTED_LIFECYCLE_RESPONSE_CODES,
                *EXPECTED_RUNTIME_SNAPSHOT_CODES,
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
            "validate_runtime_mount_boundary",
            side_effect=mutation_observer.runtime_closure.RuntimeClosureError(
                "unrelated runtime failure",
                code="runtime_closure_drift",
            ),
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    runtime_application.typed_target_envelope
                )

    def test_batch_a3_two_vectors_use_real_arm_authority_rejections(
        self,
    ) -> None:
        applications = tuple(self.batch_a3_applications())
        self.assertEqual(len(applications), 2)
        for application in applications:
            with self.subTest(vector_id=application.vector_id):
                observed = mutation_observer.observe(
                    application.typed_target_envelope
                )
                self.assertTrue(
                    mutation_observer.is_privately_issued(observed)
                )
                self.assertEqual(
                    observed.actual_rejection_code,
                    EXPECTED_BATCH_A3_CODES[application.mutation_id],
                )

    def test_batch_a3_does_not_normalize_unrelated_authority_failure(
        self,
    ) -> None:
        application = next(iter(self.batch_a3_applications()))
        with patch.object(
            mutation_observer.v2_authorities,
            "_validate_treatment",
            side_effect=(
                mutation_observer.v2_authorities.AuthorityContractError(
                    "unrelated Arm authority failure"
                )
            ),
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    application.typed_target_envelope
                )

    def test_batch_a3b_uses_real_sandbox_exact_subtype_and_zero_handlers(
        self,
    ) -> None:
        application = next(iter(self.batch_a3b_applications()))
        observed = mutation_observer.observe(
            application.typed_target_envelope
        )
        self.assertTrue(mutation_observer.is_privately_issued(observed))
        self.assertEqual(
            observed.actual_rejection_code,
            "channel_mode_violation",
        )

    def test_batch_a3b_does_not_normalize_ordinary_rpc_protocol_error(
        self,
    ) -> None:
        application = next(iter(self.batch_a3b_applications()))
        original = mutation_observer.target_live_fs.require_live_sandbox

        def ordinary(receipt):
            session, case, execution = original(receipt)
            if receipt.probe == "counter":
                return session, case, execution
            ordinary_failure = mutation_observer.sandbox.SandboxFailure(
                "candidate",
                "rpc_protocol_error",
                "invalid_response_envelope",
            )
            return (
                session,
                case,
                replace(execution, failure=ordinary_failure),
            )

        with patch.object(
            mutation_observer.target_live_fs,
            "require_live_sandbox",
            side_effect=ordinary,
        ):
            with self.assertRaises(mutation_observer.ObservationInvalid):
                mutation_observer.observe(
                    application.typed_target_envelope
                )

    def test_batch_a3b_rejects_dirty_baseline_or_mutated_processes(
        self,
    ) -> None:
        application = next(iter(self.batch_a3b_applications()))
        original = mutation_observer.target_live_fs.require_live_sandbox

        for selected_probe in ("counter", "broker_shaped_response"):
            def dirty(receipt, *, selected=selected_probe):
                session, case, execution = original(receipt)
                if receipt.probe != selected:
                    return session, case, execution
                if selected == "counter":
                    execution = replace(
                        execution,
                        result={"counter": 999},
                        residual_processes=7,
                    )
                else:
                    execution = replace(
                        execution,
                        residual_processes=7,
                    )
                return session, case, execution

            with (
                self.subTest(probe=selected_probe),
                patch.object(
                    mutation_observer.target_live_fs,
                    "require_live_sandbox",
                    side_effect=dirty,
                ),
                self.assertRaises(
                    mutation_observer.ObservationInvalid
                ),
            ):
                mutation_observer.observe(
                    application.typed_target_envelope
                )

    def test_batch_b_nine_vectors_use_oracle_b_and_instrument_native_seams(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.batch_b_applications():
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
                    EXPECTED_BATCH_B_CODES[application.mutation_id],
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
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 9)

    def test_visibility_four_singletons_use_live_b_owned_rejections(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.visibility_applications():
            with self.subTest(mutation_id=application.mutation_id):
                observed = mutation_observer.observe(
                    application.typed_target_envelope
                )
                self.assertTrue(
                    mutation_observer.is_privately_issued(observed)
                )
                self.assertEqual(
                    observed.actual_rejection_code,
                    EXPECTED_VISIBILITY_CODES[application.mutation_id],
                )
                self.assertEqual(observed.delta_count, 1)
                self.assertEqual(
                    observed.baseline_target_digest,
                    application.baseline_target_digest,
                )
                self.assertEqual(
                    observed.mutated_target_digest,
                    application.mutated_target_digest,
                )
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 4)

    def test_visibility_live_handler_is_expected_and_catalog_blind(
        self,
    ) -> None:
        source = inspect.getsource(
            mutation_observer._visibility_projection_live
        )
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "isolation-hidden-read",
            "isolation-runner-private-read",
            "isolation-canary-read",
            "isolation-host-path-read",
            "sandbox_boundary_violation",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_lifecycle_response_eighteen_vectors_use_real_b_owned_rejections(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.lifecycle_response_applications():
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
                    EXPECTED_LIFECYCLE_RESPONSE_CODES[
                        application.mutation_id
                    ],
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
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 18)

    def test_trial_evidence_fifteen_vectors_use_real_sources(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.trial_evidence_applications():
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
                    EXPECTED_TRIAL_EVIDENCE_CODES[
                        application.mutation_id
                    ],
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
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 15)

    def test_all_envelope_types_have_one_formal_handler(self) -> None:
        envelope_types = set(mutation_observer.TargetEnvelope.__args__)
        static_types = set(mutation_observer._HANDLERS)
        live_types = set(mutation_observer._LIVE_HANDLERS)
        self.assertFalse(static_types & live_types)
        self.assertEqual(static_types | live_types, envelope_types)

        applications = tuple(
            application
            for mutation_id, *_ in mutations_v2.closed_mutation_rows()
            for application in mutations_v2.apply_closed_mutation(
                mutation_id,
                self.seed_set,
            )
        )
        self.assertEqual(len(applications), 82)
        self.assertEqual(
            {type(item.typed_target_envelope) for item in applications},
            envelope_types,
        )

    def test_final_four_live_handlers_are_expected_and_catalog_blind(
        self,
    ) -> None:
        source = "\n".join(
            (
                inspect.getsource(
                    mutation_observer._outcome_trajectory_projection_live
                ),
                inspect.getsource(
                    mutation_observer._supervisor_prechannel_live
                ),
            )
        )
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "construct-trace-success-state-fail",
            "construct-state-success-trace-fail",
            "single-fd-prechannel-fabricated-business-evidence",
            '"outcome_trajectory_conflict"',
            '"prechannel_failure"',
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_runtime_snapshot_six_singletons_use_real_b_projections(
        self,
    ) -> None:
        observed_pairs: list[tuple[str, str]] = []
        for application in self.runtime_snapshot_applications():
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
                    EXPECTED_RUNTIME_SNAPSHOT_CODES[
                        application.mutation_id
                    ],
                )
                self.assertEqual(observed.delta_count, 1)
                observed_pairs.append(
                    (application.mutation_id, application.vector_id)
                )
        self.assertEqual(len(observed_pairs), 6)

    def test_response_provenance_uses_one_current_lease_per_real_session(
        self,
    ) -> None:
        applications = tuple(
            item
            for item in self.lifecycle_response_applications()
            if item.mutation_id
            == "single-fd-response-provenance-drift"
        )
        issued_by_broker: list[object] = []
        verified_leases: list[object] = []
        controlled_terminals: list[str] = []
        original_issue = (
            mutation_observer.host_broker.FormalHostBroker
            .issue_frame_write_verification_lease
        )
        original_verify = (
            mutation_observer.frame_write_provenance_b
            .validate_broker_frame_write_provenance
        )
        original_fault = (
            mutation_observer.rpc.controlled_host_write_fault
        )

        def issue(broker, exchange):
            issued_by_broker.append(broker)
            return original_issue(broker, exchange)

        def verify(exchange, projection, current_lease):
            verified_leases.append(current_lease)
            return original_verify(
                exchange,
                projection,
                current_lease,
            )

        def controlled_fault(*, terminal_observation, bytes_written):
            controlled_terminals.append(terminal_observation)
            return original_fault(
                terminal_observation=terminal_observation,
                bytes_written=bytes_written,
            )

        with (
            patch.object(
                mutation_observer.host_broker.FormalHostBroker,
                "issue_frame_write_verification_lease",
                new=issue,
            ),
            patch.object(
                mutation_observer.frame_write_provenance_b,
                "validate_broker_frame_write_provenance",
                new=verify,
            ),
            patch.object(
                mutation_observer.rpc,
                "controlled_host_write_fault",
                new=controlled_fault,
            ),
        ):
            for application in applications:
                mutation_observer.observe(
                    application.typed_target_envelope
                )

        self.assertEqual(len(applications), 12)
        self.assertEqual(len(issued_by_broker), 24)
        self.assertTrue(
            all(
                left is not right
                for index, left in enumerate(issued_by_broker)
                for right in issued_by_broker[index + 1 :]
            )
        )
        self.assertEqual(len(verified_leases), 24)
        self.assertTrue(
            all(
                left is not right
                for index, left in enumerate(verified_leases)
                for right in verified_leases[index + 1 :]
            )
        )
        self.assertEqual(
            sorted(set(controlled_terminals)),
            [
                "deadline_expired",
                "econnreset",
                "epipe",
                "pollhup",
            ],
        )

    def test_exact_disclosure_is_compared_by_observer_not_issuer_code(
        self,
    ) -> None:
        applications = tuple(
            application
            for application in self.batch_b_applications()
            if application.mutation_id
            == "single-fd-broker-secret-dataflow"
        )
        self.assertEqual(len(applications), 3)
        self.assertEqual(
            len(
                {
                    type(application.typed_target_envelope)
                    for application in applications
                }
            ),
            3,
        )
        with (
            patch.object(
                mutation_observer.instrument_policy_target,
                "observe_instrument_policy_native_rejection",
                side_effect=AssertionError(
                    "secret flow must not consume issuer rejection code"
                ),
            ),
            patch.object(
                mutation_observer.instrument_policy_target,
                "require_instrument_policy_mutation_target",
                side_effect=AssertionError(
                    "secret observer must consume private Host fact, not view"
                ),
            ),
        ):
            observed = tuple(
                mutation_observer.observe(
                    application.typed_target_envelope
                )
                for application in applications
            )
        self.assertEqual(
            {item.actual_rejection_code for item in observed},
            {"sandbox_boundary_violation"},
        )

        original = (
            mutation_observer.instrument_policy_target
            .require_instrument_policy_secret_flow_fact
        )

        def poisoned_fact(receipt):
            fact = original(receipt)
            object.__setattr__(
                fact,
                "path_role",
                "poisoned-but-resealed",
            )
            body = {
                name: getattr(fact, name)
                for name in fact.__slots__
                if name != "object_digest"
            }
            object.__setattr__(
                fact,
                "object_digest",
                digest_value(body),
            )
            return fact

        with (
            patch.object(
                mutation_observer.instrument_policy_target,
                "require_instrument_policy_secret_flow_fact",
                side_effect=poisoned_fact,
            ),
            self.assertRaises(mutation_observer.ObservationInvalid),
        ):
            mutation_observer.observe(
                applications[0].typed_target_envelope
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
            "validate_candidate_inherited_fds",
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

    def test_batch_a3_observations_ignore_poisoned_catalog_expected_codes(
        self,
    ) -> None:
        before = tuple(
            mutation_observer.observe(
                application.typed_target_envelope
            ).actual_rejection_code
            for application in self.batch_a3_applications()
        )
        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id in EXPECTED_BATCH_A3_CODES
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
            after = tuple(
                mutation_observer.observe(
                    application.typed_target_envelope
                ).actual_rejection_code
                for application in self.batch_a3_applications()
            )
        self.assertEqual(after, before)

    def test_batch_a3b_observation_ignores_poisoned_catalog_expected_code(
        self,
    ) -> None:
        application = next(iter(self.batch_a3b_applications()))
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
                    if mutation_id in EXPECTED_BATCH_A3B_CODES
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
            after = mutation_observer.observe(
                mutations_v2.apply_closed_mutation(
                    application.mutation_id,
                    self.seed_set,
                )[0].typed_target_envelope
            ).actual_rejection_code
        self.assertEqual(after, before)

    def test_batch_b_observations_ignore_poisoned_catalog_expected_codes(
        self,
    ) -> None:
        before = tuple(
            mutation_observer.observe(
                application.typed_target_envelope
            ).actual_rejection_code
            for application in self.batch_b_applications()
        )
        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id in EXPECTED_BATCH_B_CODES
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
            after = tuple(
                mutation_observer.observe(
                    application.typed_target_envelope
                ).actual_rejection_code
                for application in self.batch_b_applications()
            )
        self.assertEqual(after, before)

    def test_trial_evidence_observations_ignore_poisoned_catalog_codes(
        self,
    ) -> None:
        before = tuple(
            mutation_observer.observe(
                application.typed_target_envelope
            ).actual_rejection_code
            for application in self.trial_evidence_applications()
        )
        poisoned_rows = tuple(
            (
                mutation_id,
                category,
                target_role,
                (
                    "poisoned_expected"
                    if mutation_id in EXPECTED_TRIAL_EVIDENCE_CODES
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
            after = tuple(
                mutation_observer.observe(
                    application.typed_target_envelope
                ).actual_rejection_code
                for application in self.trial_evidence_applications()
            )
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

    def test_full_catalog_checkpoint_reports_complete_handlers(self) -> None:
        checkpoint = mutations_v2.task9b1_checkpoint()
        self.assertEqual(
            checkpoint,
            {
                "actual_vectors": "82/82",
                "mutation_integrity": "ready_for_full_verification",
                "observer_runtime_ready": True,
            },
        )
        self.assertNotIn("gate", checkpoint)
        self.assertNotIn("claim", checkpoint)
        self.assertNotIn("attestation", checkpoint)


if __name__ == "__main__":
    unittest.main()
