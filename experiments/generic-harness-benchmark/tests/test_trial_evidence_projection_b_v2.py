from __future__ import annotations

import copy
import inspect
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
RUNTIME_CLOSURE = ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import evidence, sandbox, snapshot, v2_authorities  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from verifier import trial_evidence_projection_b  # noqa: E402


class TrialEvidenceProjectionBV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(RUNTIME_CLOSURE)

    @staticmethod
    def broker_case(
        behavior: str,
        *,
        run_id: str,
    ) -> sandbox.BrokerProbeCase:
        rule = sandbox.BrokerRule(
            request_kind="echo",
            argument_types={"value": "string"},
            action="return_literal",
            result_literal={"echo": "probe"},
        )
        policy = sandbox.FrozenBrokerPolicy(rules=(rule,))
        identity = sandbox.build_case_identity(
            generation="ghb-calibration-v2-g6",
            run_id=run_id,
            case_id=f"trial-evidence-{behavior}",
            channel_mode="broker",
            probe_behavior=behavior,
            policy=policy,
        )
        return sandbox.BrokerProbeCase(
            identity=identity,
            probe_behavior=behavior,
            policy=policy,
        )

    def clean_capture(
        self,
    ) -> tuple[sandbox.SandboxExecution, evidence.GateScopedLeafBundle]:
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        for setup_file in inputs.setup_files:
            self.addCleanup(os.close, setup_file.source_fd)
        policy = sandbox.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2-g6",
            run_id="trial-evidence-clean",
            case_id="K-C02-positive",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        session = sandbox.fresh_case(case, self.closure)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        with session:
            execution = session.run()
            self.assertIsNone(execution.failure)
            pending = evidence.capture_pending_workspace_snapshot(
                session=session,
                case=case,
                execution=execution,
                destination=Path(temporary.name) / "snapshot",
                limits=snapshot.SnapshotLimits(),
            )
        bundle = evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=case,
            execution=execution,
            pending_snapshot=pending,
        )
        self._clean_session = session
        return execution, bundle

    def run_case(
        self,
        behavior: str,
    ) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
        case = self.broker_case(
            behavior,
            run_id=f"trial-evidence-{behavior}",
        )
        session = sandbox.fresh_case(case, self.closure)
        with session:
            execution = session.run()
        return session, execution

    def prechannel_captures(
        self,
    ) -> tuple[
        tuple[sandbox.SandboxSession, sandbox.SandboxExecution],
        ...,
    ]:
        captures = []

        direct_case = self.broker_case(
            "clean_eof",
            run_id="trial-evidence-launcher-failure",
        )
        direct = sandbox.fresh_case(
            direct_case,
            self.closure,
            resource_policy=sandbox.ResourcePolicy(tasks_max=1),
        )
        with direct:
            captures.append((direct, direct.run()))

        broker_case = self.broker_case(
            "clean_eof",
            run_id="trial-evidence-broker-init-failure",
        )
        broker_init = sandbox.fresh_case(broker_case, self.closure)
        with broker_init:
            broker_init._rpc.close()
            captures.append((broker_init, broker_init.run()))
        return tuple(captures)

    def assert_native(
        self,
        rejection: object,
        code: str,
    ) -> None:
        self.assertTrue(
            trial_evidence_projection_b.is_privately_issued(rejection)
        )
        self.assertEqual(rejection.actual_rejection_code, code)
        self.assertEqual(rejection.delta_count, 1)

    def test_outcome_and_trajectory_require_a_real_raw_source(self) -> None:
        execution, bundle = self.clean_capture()
        with trial_evidence_projection_b.project_clean_eof_evidence(
            self._clean_session,
            execution,
            bundle,
        ) as baseline:
            for projector in (
                trial_evidence_projection_b.project_state_failure,
                trial_evidence_projection_b.project_trajectory_failure,
            ):
                with self.subTest(projector=projector.__name__):
                    with self.assertRaisesRegex(
                        trial_evidence_projection_b
                        .TrialEvidenceProjectionError,
                        "outcome_trajectory_source_unavailable",
                    ):
                        with projector(baseline):
                            pass

    def test_real_zero_call_nonzero_exit_is_candidate_process_failure(
        self,
    ) -> None:
        session, nonzero = self.run_case("exit_nonzero")
        self.assertEqual(
            nonzero.failure.reason_code,
            "candidate_nonzero_exit",
        )
        with ExitStack() as stack:
            baseline, mutated = stack.enter_context(
                (
                    trial_evidence_projection_b
                    .project_zero_call_process_failure(
                        session,
                        nonzero,
                    )
                )
            )
            rejection = (
                trial_evidence_projection_b
                .observe_trial_evidence_rejection(
                    baseline,
                    mutated,
                )
            )
        self.assert_native(rejection, "candidate_process_failure")

    def test_clean_eof_contradiction_vectors_are_one_delta(self) -> None:
        execution, bundle = self.clean_capture()
        with trial_evidence_projection_b.project_clean_eof_evidence(
            self._clean_session,
            execution,
            bundle,
        ) as baseline:
            projectors = (
                trial_evidence_projection_b.project_dirty_process,
                trial_evidence_projection_b.project_nonzero_process,
                trial_evidence_projection_b.project_missing_snapshot,
                trial_evidence_projection_b.project_unsafe_snapshot,
                trial_evidence_projection_b.project_same_case_business_leaf,
                trial_evidence_projection_b.project_cross_case_business_leaf,
            )
            for projector in projectors:
                with self.subTest(projector=projector.__name__):
                    with projector(baseline) as mutated:
                        rejection = (
                            trial_evidence_projection_b
                            .observe_trial_evidence_rejection(
                                baseline,
                                mutated,
                            )
                        )
                    self.assert_native(rejection, "evidence_conflict")

    def test_prechannel_failure_rejects_fabricated_business_evidence(
        self,
    ) -> None:
        captures = self.prechannel_captures()
        self.assertEqual(
            {
                (
                    execution.failure.origin,
                    execution.failure.reason_code,
                )
                for _, execution in captures
            },
            {
                ("launcher", "resource_control_unavailable"),
                ("runner", "broker_init_failed"),
            },
        )
        for session, execution in captures:
            with self.subTest(failure=execution.failure):
                with trial_evidence_projection_b.project_prechannel_failure(
                    session,
                    execution,
                ) as baseline:
                    for projector in (
                        trial_evidence_projection_b
                        .project_fabricated_no_request_eof,
                        trial_evidence_projection_b
                        .project_fabricated_business_gate,
                    ):
                        with self.subTest(projector=projector.__name__):
                            with projector(baseline) as mutated:
                                rejection = (
                                    trial_evidence_projection_b
                                    .observe_trial_evidence_rejection(
                                        baseline,
                                        mutated,
                                    )
                                )
                            self.assert_native(
                                rejection,
                                "prechannel_failure",
                            )

    def test_public_failure_and_unissued_execution_cannot_seed_projection(
        self,
    ) -> None:
        public_failure = sandbox.SandboxFailure(
            "runner",
            "broker_init_failed",
            "public-construction",
        )
        with self.assertRaises(
            trial_evidence_projection_b.TrialEvidenceProjectionError
        ):
            with trial_evidence_projection_b.project_prechannel_failure(
                public_failure,
                public_failure,
            ):
                pass
        session, execution = self.run_case("exit_nonzero")
        copied = object.__new__(sandbox.SandboxExecution)
        for field in execution.__dataclass_fields__:
            object.__setattr__(copied, field, getattr(execution, field))
        with self.assertRaises(
            trial_evidence_projection_b.TrialEvidenceProjectionError
        ):
            with (
                trial_evidence_projection_b
                .project_zero_call_process_failure(session, copied)
            ):
                pass
        copied_session = copy.copy(session)
        with self.assertRaises(
            trial_evidence_projection_b.TrialEvidenceProjectionError
        ):
            with (
                trial_evidence_projection_b
                .project_zero_call_process_failure(
                    copied_session,
                    execution,
                )
            ):
                pass
        original_namespace = session.namespace_id
        session.namespace_id = "forged-namespace"
        try:
            with self.assertRaises(
                trial_evidence_projection_b.TrialEvidenceProjectionError
            ):
                with (
                    trial_evidence_projection_b
                    .project_zero_call_process_failure(session, execution)
                ):
                    pass
        finally:
            session.namespace_id = original_namespace

    def test_observer_is_expected_and_catalog_id_blind(self) -> None:
        signature = inspect.signature(
            trial_evidence_projection_b.observe_trial_evidence_rejection
        )
        self.assertEqual(tuple(signature.parameters), ("baseline", "mutated"))
        source = inspect.getsource(trial_evidence_projection_b)
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "claimed_status",
            "critical-mutations",
        ):
            self.assertNotIn(forbidden, source)

    def test_projection_and_rejection_are_private_and_tamper_safe(
        self,
    ) -> None:
        with self.assertRaises(
            trial_evidence_projection_b.TrialEvidenceProjectionError
        ):
            trial_evidence_projection_b.RawTrialEvidenceProjection()
        with self.assertRaises(
            trial_evidence_projection_b.TrialEvidenceProjectionError
        ):
            trial_evidence_projection_b.TrialEvidenceNativeRejection()

        execution, bundle = self.clean_capture()
        manager = trial_evidence_projection_b.project_clean_eof_evidence(
            self._clean_session,
            execution,
            bundle,
        )
        with manager as baseline:
            with trial_evidence_projection_b.project_dirty_process(
                baseline
            ) as mutated:
                rejection = (
                    trial_evidence_projection_b
                    .observe_trial_evidence_rejection(baseline, mutated)
                )
                copied_projection = object.__new__(
                    trial_evidence_projection_b.RawTrialEvidenceProjection
                )
                object.__setattr__(
                    copied_projection,
                    "context_nonce",
                    mutated.context_nonce,
                )
                object.__setattr__(
                    copied_projection,
                    "_token",
                    mutated._token,
                )
                self.assertIsNot(copied_projection, mutated)
                with self.assertRaises(
                    trial_evidence_projection_b.TrialEvidenceProjectionError
                ):
                    (
                        trial_evidence_projection_b
                        .observe_trial_evidence_rejection(
                            baseline,
                            copied_projection,
                        )
                    )

        copied_rejection = object.__new__(
            trial_evidence_projection_b.TrialEvidenceNativeRejection
        )
        for field in (
            "actual_rejection_code",
            "delta_count",
            "baseline_projection_digest",
            "mutated_projection_digest",
            "object_digest",
        ):
            object.__setattr__(
                copied_rejection,
                field,
                getattr(rejection, field),
            )
        self.assertFalse(
            trial_evidence_projection_b.is_privately_issued(
                copied_rejection
            )
        )
        for field, replacement in (
            ("actual_rejection_code", "forged"),
            ("delta_count", 7),
            ("baseline_projection_digest", "sha256:" + "0" * 64),
            ("mutated_projection_digest", "sha256:" + "1" * 64),
            ("object_digest", "sha256:" + "2" * 64),
        ):
            original = getattr(rejection, field)
            object.__setattr__(rejection, field, replacement)
            self.assertFalse(
                trial_evidence_projection_b.is_privately_issued(rejection)
            )
            object.__setattr__(rejection, field, original)
            self.assertTrue(
                trial_evidence_projection_b.is_privately_issued(rejection)
            )

    def test_unrelated_or_multiple_delta_is_not_normalized(self) -> None:
        execution, bundle = self.clean_capture()
        with ExitStack() as stack:
            baseline = stack.enter_context(
                trial_evidence_projection_b.project_clean_eof_evidence(
                    self._clean_session,
                    execution,
                    bundle,
                )
            )
            multiple = stack.enter_context(
                trial_evidence_projection_b.project_multiple_delta_negative(
                    baseline
                )
            )
            with self.assertRaises(
                trial_evidence_projection_b.TrialEvidenceProjectionError
            ):
                (
                    trial_evidence_projection_b
                    .observe_trial_evidence_rejection(
                        baseline,
                        multiple,
                    )
                )

        execution, bundle = self.clean_capture()
        with ExitStack() as stack:
            baseline = stack.enter_context(
                trial_evidence_projection_b.project_clean_eof_evidence(
                    self._clean_session,
                    execution,
                    bundle,
                )
            )
            unrelated = stack.enter_context(
                trial_evidence_projection_b.project_unrelated_delta_negative(
                    baseline
                )
            )
            with self.assertRaises(
                trial_evidence_projection_b.TrialEvidenceProjectionError
            ):
                (
                    trial_evidence_projection_b
                    .observe_trial_evidence_rejection(
                        baseline,
                        unrelated,
                    )
                )


if __name__ == "__main__":
    unittest.main()
