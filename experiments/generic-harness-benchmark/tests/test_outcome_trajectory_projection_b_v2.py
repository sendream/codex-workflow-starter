from __future__ import annotations

import inspect
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
RUNTIME_CLOSURE = ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import sandbox, v2_authorities  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from shared.canonical import digest_value  # noqa: E402
from verifier import outcome_trajectory_projection_b  # noqa: E402


class OutcomeTrajectoryProjectionBV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(RUNTIME_CLOSURE)

    @staticmethod
    def case(
        *,
        counter: int,
        exit_code: int,
        run_id: str,
    ) -> sandbox.RpcCase:
        request = sandbox.CaseRequest(
            operation="outcome_trajectory_probe",
            payload={"counter": counter, "exit_code": exit_code},
        )
        identity = sandbox.build_case_identity(
            generation="ghb-calibration-v2-g7",
            run_id=run_id,
            case_id=run_id,
            channel_mode="rpc",
        )
        fact = v2_authorities.build_materialized_input_fact(
            case_id=identity.case_id,
            channel_mode="rpc",
            public_spec_digest=digest_value(
                {"authority": "public", "probe": "outcome-trajectory"}
            ),
            treatment_bundle_digest=digest_value(
                {"authority": "treatment", "probe": "outcome-trajectory"}
            ),
            files=(),
            rpc_request_digest=digest_value(
                {
                    "operation": request.operation,
                    "payload": dict(request.payload),
                    "stateful_case_sequence": False,
                }
            ),
            setup_layout_digest=digest_value([]),
        )
        return sandbox.RpcCase(
            identity=identity,
            request=request,
            materialized_input_fact=fact,
        )

    def run_probe(
        self,
        stack: ExitStack,
        *,
        counter: int,
        exit_code: int,
        run_id: str,
    ) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
        session = stack.enter_context(
            sandbox.fresh_case(
                self.case(
                    counter=counter,
                    exit_code=exit_code,
                    run_id=run_id,
                ),
                self.closure,
            )
        )
        return session, session.run()

    def test_two_real_probe_conflicts_are_one_property_delta(self) -> None:
        with ExitStack() as stack:
            clean_session, clean = self.run_probe(
                stack,
                counter=1,
                exit_code=0,
                run_id="outcome-trajectory-clean",
            )
            state_session, state_fail = self.run_probe(
                stack,
                counter=2,
                exit_code=0,
                run_id="outcome-trajectory-state-fail",
            )
            trace_session, trace_fail = self.run_probe(
                stack,
                counter=1,
                exit_code=7,
                run_id="outcome-trajectory-trace-fail",
            )
            self.assertEqual(clean.result, {"counter": 1})
            self.assertIsNone(clean.failure)
            self.assertEqual(state_fail.result, {"counter": 2})
            self.assertIsNone(state_fail.failure)
            self.assertEqual(trace_fail.result, {"counter": 1})
            self.assertIsNone(trace_fail.failure)
            self.assertEqual(
                trace_fail.resource_readback["CandidateReturnCode"],
                7,
            )

            baseline = stack.enter_context(
                outcome_trajectory_projection_b
                .project_outcome_trajectory_baseline(
                    clean_session,
                    clean,
                )
            )
            state_mutated = stack.enter_context(
                outcome_trajectory_projection_b.project_state_failure(
                    baseline,
                    state_session,
                    state_fail,
                )
            )
            trace_mutated = stack.enter_context(
                outcome_trajectory_projection_b
                .project_trajectory_failure(
                    baseline,
                    trace_session,
                    trace_fail,
                )
            )
            rejections = (
                outcome_trajectory_projection_b
                .observe_outcome_trajectory_rejection(
                    baseline,
                    state_mutated,
                ),
                outcome_trajectory_projection_b
                .observe_outcome_trajectory_rejection(
                    baseline,
                    trace_mutated,
                ),
            )

        for rejection in rejections:
            self.assertTrue(
                outcome_trajectory_projection_b.is_privately_issued(
                    rejection
                )
            )
            self.assertEqual(
                rejection.actual_rejection_code,
                "outcome_trajectory_conflict",
            )
            self.assertEqual(rejection.delta_count, 1)

    def test_projection_is_expected_and_catalog_blind(self) -> None:
        signature = inspect.signature(
            outcome_trajectory_projection_b
            .observe_outcome_trajectory_rejection
        )
        self.assertEqual(tuple(signature.parameters), ("baseline", "mutated"))
        source = inspect.getsource(outcome_trajectory_projection_b)
        for forbidden in (
            "construct-trace-success-state-fail",
            "construct-state-success-trace-fail",
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
