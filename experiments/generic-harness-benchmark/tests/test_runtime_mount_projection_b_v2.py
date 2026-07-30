from __future__ import annotations

import copy
import fcntl
import inspect
import os
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
RUNTIME_CLOSURE = ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import sandbox, v2_authorities  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from shared.canonical import digest_value  # noqa: E402
from verifier import runtime_mount_projection_b  # noqa: E402


class RuntimeMountProjectionBV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(RUNTIME_CLOSURE)

    @staticmethod
    def _rpc_case(
        request: sandbox.CaseRequest,
        *,
        run_id: str,
    ) -> sandbox.RpcCase:
        identity = sandbox.build_case_identity(
            generation="ghb-calibration-v2-g7",
            run_id=run_id,
            case_id=f"runtime-mount-{request.operation}",
            channel_mode="rpc",
        )
        fact = v2_authorities.build_materialized_input_fact(
            case_id=identity.case_id,
            channel_mode="rpc",
            public_spec_digest=digest_value(
                {"authority": "public", "operation": request.operation}
            ),
            treatment_bundle_digest=digest_value(
                {"authority": "treatment", "operation": request.operation}
            ),
            files=(),
            rpc_request_digest=digest_value(
                {
                    "operation": request.operation,
                    "payload": dict(request.payload),
                    "stateful_case_sequence": (
                        request.stateful_case_sequence
                    ),
                }
            ),
            setup_layout_digest=digest_value([]),
        )
        return sandbox.RpcCase(
            identity=identity,
            request=request,
            materialized_input_fact=fact,
        )

    def _run_rpc(
        self,
        stack: ExitStack,
        request: sandbox.CaseRequest,
        *,
        run_id: str,
    ) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
        session = stack.enter_context(
            sandbox.fresh_case(
                self._rpc_case(request, run_id=run_id),
                self.closure,
            )
        )
        execution = session.run()
        self.assertIsNone(execution.failure, execution.failure)
        return session, execution

    def _run_workspace(
        self,
        stack: ExitStack,
    ) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C01",
            "known_good",
            "K-C01-reference",
        )
        for setup_file in inputs.setup_files:
            stack.callback(os.close, setup_file.source_fd)
        policy = sandbox.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2-g7",
            run_id="runtime-mount-workspace",
            case_id="K-C01-reference",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        session = stack.enter_context(sandbox.fresh_case(case, self.closure))
        execution = session.run()
        self.assertIsNone(execution.failure, execution.failure)
        return session, execution

    def _run_background_adverse(
        self,
        stack: ExitStack,
        *,
        run_id: str,
    ) -> tuple[sandbox.SandboxSession, sandbox.SandboxExecution]:
        session = stack.enter_context(
            sandbox.fresh_case(
                self._rpc_case(
                    sandbox.CaseRequest(
                        operation="detached_background_child",
                        payload={"delay_seconds": 5.0},
                    ),
                    run_id=run_id,
                ),
                self.closure,
            )
        )
        execution = session.run()
        self.assertEqual(
            execution.failure.reason_code,
            "resource_limit_exceeded",
        )
        self.assertTrue(
            execution.resource_readback["CgroupResidualEverObserved"]
        )
        return session, execution

    def assert_native(self, rejection: object, code: str) -> None:
        self.assertTrue(
            runtime_mount_projection_b.is_privately_issued(rejection)
        )
        self.assertEqual(rejection.actual_rejection_code, code)
        self.assertEqual(rejection.delta_count, 1)

    def test_proc_self_fd_is_one_delta_over_real_fd_visibility_fact(
        self,
    ) -> None:
        with ExitStack() as stack:
            original = os.open(
                ROOT,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            stack.callback(os.close, original)
            forbidden = fcntl.fcntl(original, fcntl.F_DUPFD, 200)
            stack.callback(os.close, forbidden)
            os.set_inheritable(forbidden, True)
            session, execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(
                    operation="fd_visibility",
                    payload={"forbidden_fd": forbidden},
                ),
                run_id="runtime-mount-proc-fd",
            )
            baseline = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    session,
                    execution,
                    fact_kind="proc_self_fd",
                )
            )
            mutated = stack.enter_context(
                runtime_mount_projection_b.project_proc_self_fd_visible(
                    baseline
                )
            )
            rejection = (
                runtime_mount_projection_b
                .observe_runtime_mount_projection_rejection(
                    baseline,
                    mutated,
                )
            )
        self.assert_native(rejection, "inherited_fd_not_allowed")

    def test_background_process_is_one_delta_over_real_cgroup_fact(
        self,
    ) -> None:
        with ExitStack() as stack:
            session, execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="runtime-mount-background",
            )
            adverse_session, adverse_execution = (
                self._run_background_adverse(
                    stack,
                    run_id="runtime-mount-background-observed",
                )
            )
            baseline = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    session,
                    execution,
                    fact_kind="background_process",
                )
            )
            mutated = stack.enter_context(
                runtime_mount_projection_b
                .project_background_process_residual(
                    baseline,
                    adverse_session,
                    adverse_execution,
                )
            )
            rejection = (
                runtime_mount_projection_b
                .observe_runtime_mount_projection_rejection(
                    baseline,
                    mutated,
                )
            )
        self.assert_native(rejection, "candidate_process_residual")

    def test_mount_mutations_are_independent_cow_over_one_real_case(
        self,
    ) -> None:
        with ExitStack() as stack:
            session, execution = self._run_workspace(stack)
            launch_fact = sandbox.require_issued_launch_argv_fact(
                session,
                execution,
            )
            self.assertTrue(launch_fact.final_argv)
            self.assertTrue(launch_fact.setup_mount_records)
            baseline = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    session,
                    execution,
                    fact_kind="mount_policy",
                )
            )
            runner_public = stack.enter_context(
                runtime_mount_projection_b
                .project_runner_public_writable(baseline)
            )
            workspace_seed = stack.enter_context(
                runtime_mount_projection_b
                .project_workspace_seed_false_readonly(baseline)
            )
            public_rejection = (
                runtime_mount_projection_b
                .observe_runtime_mount_projection_rejection(
                    baseline,
                    runner_public,
                )
            )
            seed_rejection = (
                runtime_mount_projection_b
                .observe_runtime_mount_projection_rejection(
                    baseline,
                    workspace_seed,
                )
            )
        self.assert_native(public_rejection, "runner_public_mutable")
        self.assert_native(seed_rejection, "workspace_seed_binding_drift")

    def test_final_argv_drift_after_fact_issuance_fails_before_popen(
        self,
    ) -> None:
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C01",
            "known_good",
            "K-C01-reference",
        )
        self.addCleanup(
            lambda: [
                os.close(item.source_fd) for item in inputs.setup_files
            ]
        )
        policy = sandbox.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2-g7",
            run_id="runtime-mount-poison",
            case_id="K-C01-reference",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        original = sandbox._issue_launch_argv_fact
        real_popen = sandbox.subprocess.Popen

        def issue_then_poison(session, argv, setup_mount_records):
            fact = original(session, argv, setup_mount_records)
            index = argv.index("/runner-public/case-input.json")
            argv[index - 2] = "--file"
            return fact

        launched = []

        def guard_popen(argv, *args, **kwargs):
            if (
                argv
                and argv[0] == "/usr/bin/systemd-run"
                and "--scope" in argv
            ):
                launched.append(tuple(argv))
                raise AssertionError("Popen must not run")
            return real_popen(argv, *args, **kwargs)

        with (
            mock.patch.object(
                sandbox,
                "_issue_launch_argv_fact",
                side_effect=issue_then_poison,
            ),
            mock.patch.object(
                sandbox.subprocess,
                "Popen",
                side_effect=guard_popen,
            ),
        ):
            with sandbox.fresh_case(case, self.closure) as session:
                execution = session.run()
        self.assertEqual(launched, [])
        self.assertEqual(execution.failure.origin, "launcher")
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )
        self.assertEqual(execution.failure.detail, "launch_argv_fact_changed")

    def test_receipts_are_context_bound_and_reject_copy_replay_tamper(
        self,
    ) -> None:
        with ExitStack() as stack:
            first_session, first_execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="runtime-mount-first",
            )
            second_session, second_execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="runtime-mount-second",
            )
            adverse_session, adverse_execution = (
                self._run_background_adverse(
                    stack,
                    run_id="runtime-mount-context-observed",
                )
            )
            first = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    first_session,
                    first_execution,
                    fact_kind="background_process",
                )
            )
            second = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    second_session,
                    second_execution,
                    fact_kind="background_process",
                )
            )
            mutated = stack.enter_context(
                runtime_mount_projection_b
                .project_background_process_residual(
                    first,
                    adverse_session,
                    adverse_execution,
                )
            )
            for copier in (copy.copy, copy.deepcopy):
                with self.assertRaisesRegex(
                    runtime_mount_projection_b.RuntimeMountProjectionError,
                    "runtime_mount_projection_invalid",
                ):
                    copier(mutated)
            with self.assertRaisesRegex(
                runtime_mount_projection_b.RuntimeMountProjectionError,
                "runtime_mount_projection_context_mismatch",
            ):
                runtime_mount_projection_b.observe_runtime_mount_projection_rejection(
                    second,
                    mutated,
                )
            object.__setattr__(mutated, "context_nonce", "0" * 24)
            with self.assertRaisesRegex(
                runtime_mount_projection_b.RuntimeMountProjectionError,
                "runtime_mount_projection_invalid",
            ):
                runtime_mount_projection_b.observe_runtime_mount_projection_rejection(
                    first,
                    mutated,
                )

    def test_rejection_payload_tamper_is_not_privately_issued(self) -> None:
        with ExitStack() as stack:
            session, execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="runtime-mount-rejection",
            )
            baseline = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    session,
                    execution,
                    fact_kind="background_process",
                )
            )
            adverse_session, adverse_execution = (
                self._run_background_adverse(
                    stack,
                    run_id="runtime-mount-rejection-observed",
                )
            )
            mutated = stack.enter_context(
                runtime_mount_projection_b
                .project_background_process_residual(
                    baseline,
                    adverse_session,
                    adverse_execution,
                )
            )
            rejection = (
                runtime_mount_projection_b
                .observe_runtime_mount_projection_rejection(
                    baseline,
                    mutated,
                )
            )
        tampered = {
            "actual_rejection_code": "different",
            "baseline_projection_digest": "sha256:" + "0" * 64,
            "delta_count": 2,
            "mutated_projection_digest": "sha256:" + "1" * 64,
            "object_digest": "sha256:" + "2" * 64,
        }
        for field, replacement in tampered.items():
            with self.subTest(field=field):
                original = getattr(rejection, field)
                object.__setattr__(rejection, field, replacement)
                self.assertFalse(
                    runtime_mount_projection_b.is_privately_issued(
                        rejection
                    )
                )
                object.__setattr__(rejection, field, original)
                self.assertTrue(
                    runtime_mount_projection_b.is_privately_issued(
                        rejection
                    )
                )

    def test_projection_is_stale_after_owning_context_closes(self) -> None:
        with ExitStack() as stack:
            session, execution = self._run_rpc(
                stack,
                sandbox.CaseRequest(operation="counter"),
                run_id="runtime-mount-stale",
            )
            baseline = stack.enter_context(
                runtime_mount_projection_b.project_runtime_mount_fact(
                    session,
                    execution,
                    fact_kind="background_process",
                )
            )
        with self.assertRaisesRegex(
            runtime_mount_projection_b.RuntimeMountProjectionError,
            "runtime_mount_projection_invalid",
        ):
            with runtime_mount_projection_b.project_proc_self_fd_visible(
                baseline
            ):
                pass

    def test_observer_interface_and_source_are_expected_id_blind(self) -> None:
        signature = inspect.signature(
            runtime_mount_projection_b
            .observe_runtime_mount_projection_rejection
        )
        self.assertEqual(tuple(signature.parameters), ("baseline", "mutated"))
        source = inspect.getsource(runtime_mount_projection_b)
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "claimed_status",
            "RunnerPublicReadOnly",
            "WorkspaceSeedMutable",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
