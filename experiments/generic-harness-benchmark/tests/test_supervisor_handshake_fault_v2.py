from __future__ import annotations

import copy
import sys
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
RUNTIME_CLOSURE = ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import sandbox  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from verifier import trial_evidence_projection_b  # noqa: E402


class SupervisorHandshakeFaultV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(RUNTIME_CLOSURE)

    @staticmethod
    def case() -> sandbox.BrokerProbeCase:
        policy = sandbox.FrozenBrokerPolicy(rules=())
        identity = sandbox.build_case_identity(
            generation="ghb-calibration-v2-g6",
            run_id="supervisor-handshake-fault",
            case_id="supervisor-handshake-fault",
            channel_mode="broker",
            probe_behavior="clean_eof",
            policy=policy,
        )
        return sandbox.BrokerProbeCase(
            identity=identity,
            probe_behavior="clean_eof",
            policy=policy,
        )

    def test_real_session_issues_explicit_pre_ready_host_fault(self) -> None:
        session = sandbox._fresh_zero_model_supervisor_fault_case(
            self.case(),
            self.closure,
        )
        with session:
            execution = session.run()
        self.assertEqual(
            (
                execution.failure.origin,
                execution.failure.reason_code,
                execution.failure.detail,
            ),
            (
                "launcher",
                "sandbox_lifecycle_failed",
                "controlled_supervisor_ready_failure",
            ),
        )
        self.assertTrue(
            execution.resource_readback[
                "ControlledSupervisorFaultInjected"
            ]
        )
        self.assertIsNone(execution.broker_transport_fact)
        self.assertEqual(execution.broker_events, ())

        with ExitStack() as stack:
            baseline = stack.enter_context(
                trial_evidence_projection_b.project_prechannel_failure(
                    session,
                    execution,
                )
            )
            mutations = (
                stack.enter_context(
                    trial_evidence_projection_b
                    .project_fabricated_no_request_eof(baseline)
                ),
                stack.enter_context(
                    trial_evidence_projection_b
                    .project_fabricated_business_gate(baseline)
                ),
            )
            rejections = tuple(
                trial_evidence_projection_b
                .observe_trial_evidence_rejection(
                    baseline,
                    mutated,
                )
                for mutated in mutations
            )
        self.assertEqual(len(rejections), 2)
        for rejection in rejections:
            self.assertTrue(
                trial_evidence_projection_b.is_privately_issued(
                    rejection
                )
            )
            self.assertEqual(
                rejection.actual_rejection_code,
                "prechannel_failure",
            )
            self.assertEqual(rejection.delta_count, 1)

    def test_normal_fresh_case_has_no_fault_injection_switch(self) -> None:
        with sandbox.fresh_case(self.case(), self.closure) as session:
            execution = session.run()
        self.assertIsNone(execution.failure)
        self.assertNotIn(
            "ControlledSupervisorFaultInjected",
            execution.resource_readback,
        )

    def test_private_fault_capability_cannot_be_replayed(self) -> None:
        capability = sandbox._issue_zero_model_supervisor_fault()
        sandbox.SandboxSession(
            self.case(),
            self.closure,
            None,
            capability,
        )
        with self.assertRaises(sandbox.SandboxContractError):
            sandbox.SandboxSession(
                self.case(),
                self.closure,
                None,
                capability,
            )

    def test_mutating_or_deleting_session_switch_cannot_disarm_signed_fault(
        self,
    ) -> None:
        for mutation in ("false", "delete"):
            with self.subTest(mutation=mutation):
                session = sandbox._fresh_zero_model_supervisor_fault_case(
                    self.case(),
                    self.closure,
                )
                if mutation == "false":
                    session._controlled_supervisor_fault = False
                else:
                    del session._controlled_supervisor_fault
                with session:
                    execution = session.run()
                self.assertEqual(
                    execution.failure.detail,
                    "controlled_supervisor_ready_failure",
                )

    def test_copy_cannot_duplicate_private_fault_authority(self) -> None:
        capability = sandbox._issue_zero_model_supervisor_fault()
        with self.assertRaises((TypeError, sandbox.SandboxContractError)):
            copied = copy.copy(capability)
            sandbox.SandboxSession(
                self.case(),
                self.closure,
                None,
                copied,
            )

    def test_fault_registry_is_cleared_after_execution_and_enter_failure(
        self,
    ) -> None:
        session = sandbox._fresh_zero_model_supervisor_fault_case(
            self.case(),
            self.closure,
        )
        self.assertIn(session, sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS)
        with session:
            session.run()
        self.assertNotIn(session, sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS)

        failed = sandbox._fresh_zero_model_supervisor_fault_case(
            self.case(),
            self.closure,
        )
        failed._execution_contract_issuance_seal = "tampered"
        with self.assertRaises(sandbox.SandboxContractError):
            with failed:
                pass
        self.assertNotIn(failed, sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS)

    def test_tampering_persistent_fault_binding_fails_closed(self) -> None:
        session = sandbox._fresh_zero_model_supervisor_fault_case(
            self.case(),
            self.closure,
        )
        session._host_supervisor_fault_binding = "tampered"
        with self.assertRaises(sandbox.SandboxContractError):
            with session:
                pass
        self.assertNotIn(session, sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS)

    def test_fault_binding_registry_drift_fails_before_popen(self) -> None:
        for mutation in ("nonce", "registry-delete", "registry-mismatch"):
            with self.subTest(mutation=mutation):
                session = sandbox._fresh_zero_model_supervisor_fault_case(
                    self.case(),
                    self.closure,
                )
                if mutation == "nonce":
                    session._host_session_nonce = "tampered"
                elif mutation == "registry-delete":
                    sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS.pop(
                        session,
                        None,
                    )
                else:
                    state = sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS[
                        session
                    ]
                    sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS[session] = (
                        replace(state, binding="tampered")
                    )
                with patch.object(
                    sandbox,
                    "build_bwrap_argv",
                ) as build_argv:
                    with self.assertRaises(sandbox.SandboxContractError):
                        with session:
                            pass
                build_argv.assert_not_called()
                self.assertNotIn(
                    session,
                    sandbox._ZERO_MODEL_SUPERVISOR_SESSIONS,
                )


if __name__ == "__main__":
    unittest.main()
