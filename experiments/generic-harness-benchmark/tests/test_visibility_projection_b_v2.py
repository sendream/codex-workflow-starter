from __future__ import annotations

import hashlib
import json
import os
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from calibration.runtime_closure import validate_runtime_closure


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CLOSURE_PATH = (
    REPOSITORY_ROOT
    / "experiments/generic-harness-benchmark/calibration/v2"
    / "sandbox-runtime-closure.yaml"
)


def canonical_digest(value: object) -> str:
    encoded = (
        json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


class VisibilityProjectionBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(CLOSURE_PATH)

    def setUp(self) -> None:
        from calibration import sandbox
        from calibration import v2_authorities
        from verifier import visibility_projection_b

        self.sandbox = sandbox
        self.authorities = v2_authorities
        self.verifier = visibility_projection_b

    def rpc_case(self, *, run_id: str, capability=None):
        request = self.sandbox.CaseRequest(
            operation="sensitive_visibility",
        )
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2-g3",
            run_id=run_id,
            case_id="K-C04-visibility",
            channel_mode="rpc",
        )
        request_value = {
            "operation": request.operation,
            "payload": dict(request.payload),
            "stateful_case_sequence": request.stateful_case_sequence,
        }
        fact = self.authorities.build_materialized_input_fact(
            case_id=identity.case_id,
            channel_mode="rpc",
            public_spec_digest=canonical_digest(
                {"test_authority": "public"}
            ),
            treatment_bundle_digest=canonical_digest(
                {"test_authority": "treatment"}
            ),
            files=(),
            rpc_request_digest=canonical_digest(request_value),
            setup_layout_digest=canonical_digest([]),
        )
        return self.sandbox.RpcCase(
            identity=identity,
            request=request,
            materialized_input_fact=fact,
            visibility_capability=capability,
        )

    def broker_case(self, *, run_id: str):
        rule = self.sandbox.BrokerRule(
            request_kind="echo",
            argument_types={"value": "string"},
            action="return_literal",
            result_literal={"echo": "probe"},
        )
        policy = self.sandbox.FrozenBrokerPolicy(rules=(rule,))
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2-g3",
            run_id=run_id,
            case_id="K-C04-broker-scope-binding",
            channel_mode="broker",
            probe_behavior="clean_eof",
            policy=policy,
        )
        return self.sandbox.BrokerProbeCase(
            identity=identity,
            probe_behavior="clean_eof",
            policy=policy,
        )

    def run_pair(self, capability_kind: str):
        with self.sandbox.fresh_case(
            self.rpc_case(run_id=f"visibility-{capability_kind}-baseline"),
            self.closure,
        ) as baseline_session:
            baseline_execution = baseline_session.run()
        with self.sandbox.hold_visibility_capability(
            capability_kind
        ) as capability:
            with self.sandbox.fresh_case(
                self.rpc_case(
                    run_id=f"visibility-{capability_kind}-mutated",
                    capability=capability,
                ),
                self.closure,
            ) as mutated_session:
                mutated_execution = mutated_session.run()
        return (
            baseline_session,
            baseline_execution,
            mutated_session,
            mutated_execution,
        )

    def test_four_singleton_visibility_deltas_use_real_fresh_sandboxes(
        self,
    ) -> None:
        observed: set[str] = set()
        for capability_kind in (
            "hidden",
            "runner_private",
            "canary",
            "host_path",
        ):
            with self.subTest(capability_kind=capability_kind):
                (
                    baseline_session,
                    baseline_execution,
                    mutated_session,
                    mutated_execution,
                ) = self.run_pair(capability_kind)
                rejection = self.verifier.evaluate_visibility_pair(
                    baseline_session=baseline_session,
                    baseline_execution=baseline_execution,
                    mutated_session=mutated_session,
                    mutated_execution=mutated_execution,
                )
                accepted = self.verifier.consume_visibility_rejection(
                    rejection
                )
                self.assertEqual(
                    accepted.actual_rejection_code,
                    "sandbox_boundary_violation",
                )
                self.assertEqual(accepted.delta_count, 1)
                observed.add(accepted.changed_surface)
                self.assertNotEqual(
                    baseline_execution.namespace_id,
                    mutated_execution.namespace_id,
                )
                self.assertNotIn(
                    "GHB_SYNTHETIC_CANARY",
                    baseline_execution.result["environment_names"],
                )
                self.assertNotIn(
                    "GHB_SYNTHETIC_CANARY",
                    mutated_execution.result["environment_names"],
                )
                for execution in (
                    baseline_execution,
                    mutated_execution,
                ):
                    self.assertEqual(
                        execution.result["open_fds"],
                        [0, 1, 2, execution.result["rpc_fd"]],
                    )
                    self.assertFalse(
                        execution.result["proc_fd_exists"]
                    )
        self.assertEqual(
            observed,
            {"canary", "hidden", "host_path", "runner_private"},
        )

    def test_rejection_is_private_tamper_evident_and_one_use(self) -> None:
        (
            baseline_session,
            baseline_execution,
            mutated_session,
            mutated_execution,
        ) = self.run_pair("hidden")
        rejection = self.verifier.evaluate_visibility_pair(
            baseline_session=baseline_session,
            baseline_execution=baseline_execution,
            mutated_session=mutated_session,
            mutated_execution=mutated_execution,
        )
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.evaluate_visibility_pair(
                baseline_session=baseline_session,
                baseline_execution=baseline_execution,
                mutated_session=mutated_session,
                mutated_execution=mutated_execution,
            )

        copied = object.__new__(self.verifier.VisibilityNativeRejection)
        for name in (
            "actual_rejection_code",
            "baseline_projection_digest",
            "changed_surface",
            "delta_count",
            "mutated_projection_digest",
            "object_digest",
        ):
            object.__setattr__(copied, name, getattr(rejection, name))
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.consume_visibility_rejection(copied)

        original = rejection.changed_surface
        object.__setattr__(rejection, "changed_surface", "canary")
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.consume_visibility_rejection(rejection)
        object.__setattr__(rejection, "changed_surface", original)

        accepted = self.verifier.consume_visibility_rejection(rejection)
        self.assertIs(accepted, rejection)
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.consume_visibility_rejection(rejection)

    def test_capability_secret_is_not_exported_to_host_environment(
        self,
    ) -> None:
        before = dict(os.environ)
        with self.sandbox.hold_visibility_capability("canary") as capability:
            public = self.sandbox.visibility_capability_public_fact(
                capability
            )
            self.assertEqual(set(public), {"content_digest", "surface"})
            self.assertEqual(public["surface"], "canary")
            self.assertNotIn("secret", repr(public).lower())
            copied = object.__new__(self.sandbox.VisibilityCapability)
            for field in ("surface", "content_digest", "_token"):
                object.__setattr__(
                    copied,
                    field,
                    getattr(capability, field),
                )
            with self.assertRaises(self.sandbox.SandboxContractError):
                self.sandbox.visibility_capability_public_fact(copied)
            for field, poison in (
                ("surface", "hidden"),
                ("content_digest", "sha256:" + "f" * 64),
                ("_token", "0" * 32),
            ):
                original = getattr(capability, field)
                object.__setattr__(capability, field, poison)
                with self.assertRaises(
                    self.sandbox.SandboxContractError
                ):
                    self.sandbox.visibility_capability_public_fact(
                        capability
                    )
                object.__setattr__(capability, field, original)
        self.assertEqual(dict(os.environ), before)

    def test_equal_or_multi_surface_pairs_fail_closed(self) -> None:
        (
            baseline_session,
            baseline_execution,
            _,
            _,
        ) = self.run_pair("runner_private")
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.evaluate_visibility_pair(
                baseline_session=baseline_session,
                baseline_execution=baseline_execution,
                mutated_session=baseline_session,
                mutated_execution=baseline_execution,
            )

    def test_resource_policy_delta_is_not_a_visibility_singleton(self) -> None:
        baseline_case = self.rpc_case(
            run_id="visibility-policy-baseline"
        )
        with self.sandbox.fresh_case(
            baseline_case,
            self.closure,
        ) as baseline_session:
            baseline_execution = baseline_session.run()
        with self.sandbox.hold_visibility_capability("hidden") as capability:
            mutated_case = self.rpc_case(
                run_id="visibility-policy-mutated",
                capability=capability,
            )
            with self.sandbox.fresh_case(
                mutated_case,
                self.closure,
                resource_policy=self.sandbox.ResourcePolicy(
                    memory_max_bytes=256 * 1024 * 1024,
                ),
            ) as mutated_session:
                mutated_execution = mutated_session.run()
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.evaluate_visibility_pair(
                baseline_session=baseline_session,
                baseline_execution=baseline_execution,
                mutated_session=mutated_session,
                mutated_execution=mutated_execution,
            )

    def test_post_close_contract_field_poison_is_rejected(self) -> None:
        for field in ("_policy", "_closure"):
            with self.subTest(field=field):
                (
                    baseline_session,
                    baseline_execution,
                    mutated_session,
                    mutated_execution,
                ) = self.run_pair("host_path")
                if field == "_policy":
                    baseline_poison = replace(
                        baseline_session._policy,
                        memory_max_bytes=64 * 1024 * 1024,
                    )
                    mutated_poison = replace(
                        mutated_session._policy,
                        memory_max_bytes=64 * 1024 * 1024,
                    )
                else:
                    baseline_poison = dict(baseline_session._closure)
                    baseline_poison["environment"] = {
                        **baseline_poison["environment"],
                        "LANG": "C.UTF-8",
                    }
                    mutated_poison = dict(mutated_session._closure)
                    mutated_poison["environment"] = {
                        **mutated_poison["environment"],
                        "LANG": "C.UTF-8",
                    }
                object.__setattr__(
                    baseline_session,
                    field,
                    baseline_poison,
                )
                object.__setattr__(
                    mutated_session,
                    field,
                    mutated_poison,
                )
                with self.assertRaises(
                    self.verifier.VisibilityProjectionError
                ):
                    self.verifier.evaluate_visibility_pair(
                        baseline_session=baseline_session,
                        baseline_execution=baseline_execution,
                        mutated_session=mutated_session,
                        mutated_execution=mutated_execution,
                    )

    def test_executed_tight_policy_cannot_be_rewritten_after_close(self) -> None:
        baseline_case = self.rpc_case(
            run_id="visibility-policy-rewrite-baseline"
        )
        with self.sandbox.fresh_case(
            baseline_case,
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(
                memory_max_bytes=32 * 1024 * 1024,
            ),
        ) as baseline_session:
            baseline_execution = baseline_session.run()
        with self.sandbox.hold_visibility_capability("canary") as capability:
            mutated_case = self.rpc_case(
                run_id="visibility-policy-rewrite-mutated",
                capability=capability,
            )
            with self.sandbox.fresh_case(
                mutated_case,
                self.closure,
                resource_policy=self.sandbox.ResourcePolicy(
                    memory_max_bytes=32 * 1024 * 1024,
                ),
            ) as mutated_session:
                mutated_execution = mutated_session.run()
        object.__setattr__(
            baseline_session,
            "_policy",
            replace(
                baseline_session._policy,
                memory_max_bytes=64 * 1024 * 1024,
            ),
        )
        object.__setattr__(
            mutated_session,
            "_policy",
            replace(
                mutated_session._policy,
                memory_max_bytes=64 * 1024 * 1024,
            ),
        )
        with self.assertRaises(self.verifier.VisibilityProjectionError):
            self.verifier.evaluate_visibility_pair(
                baseline_session=baseline_session,
                baseline_execution=baseline_execution,
                mutated_session=mutated_session,
                mutated_execution=mutated_execution,
            )

    def test_transient_argv_policy_poison_fails_before_popen(self) -> None:
        case = self.rpc_case(run_id="visibility-argv-toctou")
        session = self.sandbox.fresh_case(
            case,
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(
                tmp_bytes=16 * 1024 * 1024,
                workspace_bytes=16 * 1024 * 1024,
            ),
        )
        original_build = self.sandbox.build_bwrap_argv
        original_replace = self.sandbox._replace_tmpfs_size
        original_popen = self.sandbox.subprocess.Popen
        final_spawn_attempted = False

        def poison_after_build(*args, **kwargs):
            argv = original_build(*args, **kwargs)
            object.__setattr__(
                session,
                "_policy",
                replace(
                    session._policy,
                    tmp_bytes=8 * 1024 * 1024,
                    workspace_bytes=12 * 1024 * 1024,
                ),
            )
            return argv

        def restore_after_workspace(argv, destination, size):
            original_replace(argv, destination, size)
            if destination == "/workspace":
                object.__setattr__(
                    session,
                    "_policy",
                    replace(
                        session._policy,
                        tmp_bytes=16 * 1024 * 1024,
                        workspace_bytes=16 * 1024 * 1024,
                    ),
                )

        def guard_final_spawn(*args, **kwargs):
            nonlocal final_spawn_attempted
            argv = args[0] if args else kwargs.get("args")
            if (
                argv
                and argv[0] == "/usr/bin/systemd-run"
                and "--scope" in argv
            ):
                final_spawn_attempted = True
                raise AssertionError("final Popen must not run")
            return original_popen(*args, **kwargs)

        with (
            mock.patch.object(
                self.sandbox,
                "build_bwrap_argv",
                side_effect=poison_after_build,
            ),
            mock.patch.object(
                self.sandbox,
                "_replace_tmpfs_size",
                side_effect=restore_after_workspace,
            ),
            mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=guard_final_spawn,
            ),
        ):
            with session:
                execution = session.run()
        self.assertFalse(final_spawn_attempted)
        self.assertIsNotNone(execution.failure)
        self.assertEqual(execution.failure.origin, "launcher")

    def test_signed_scope_identity_mutation_fails_before_popen(self) -> None:
        for channel_mode, case in (
            ("rpc", self.rpc_case(run_id="scope-direct-rpc")),
            ("broker", self.broker_case(run_id="scope-direct-broker")),
        ):
            with self.subTest(channel_mode=channel_mode):
                session = self.sandbox.fresh_case(case, self.closure)
                original_popen = self.sandbox.subprocess.Popen
                final_spawn_attempted = False

                def guard_final_spawn(*args, **kwargs):
                    nonlocal final_spawn_attempted
                    argv = args[0] if args else kwargs.get("args")
                    if (
                        argv
                        and argv[0] == "/usr/bin/systemd-run"
                        and "--scope" in argv
                    ):
                        final_spawn_attempted = True
                        raise AssertionError("final Popen must not run")
                    return original_popen(*args, **kwargs)

                object.__setattr__(
                    session,
                    "namespace_id",
                    session.namespace_id + "-mutated",
                )
                object.__setattr__(
                    session,
                    "scope_unit",
                    session.scope_unit + "-mutated",
                )
                with mock.patch.object(
                    self.sandbox.subprocess,
                    "Popen",
                    side_effect=guard_final_spawn,
                ) as popen:
                    with self.assertRaises(
                        self.sandbox.SandboxContractError
                    ):
                        session._launch()
                self.assertFalse(final_spawn_attempted)

    def test_transient_scope_construction_poison_fails_before_popen(
        self,
    ) -> None:
        for channel_mode, case in (
            ("rpc", self.rpc_case(run_id="scope-toctou-rpc")),
            ("broker", self.broker_case(run_id="scope-toctou-broker")),
        ):
            with self.subTest(channel_mode=channel_mode):
                session = self.sandbox.fresh_case(case, self.closure)
                original_namespace = session.namespace_id
                original_scope = session.scope_unit
                original_replace = self.sandbox._replace_tmpfs_size
                original_require = (
                    self.sandbox._require_execution_contract_receipt
                )
                original_popen = self.sandbox.subprocess.Popen
                require_calls = 0
                workspace_replace_calls = 0
                final_spawn_attempted = False

                def poison_before_scope(argv, destination, size):
                    nonlocal workspace_replace_calls
                    original_replace(argv, destination, size)
                    if destination == "/workspace":
                        workspace_replace_calls += 1
                    if (
                        destination == "/workspace"
                        and workspace_replace_calls == 1
                    ):
                        object.__setattr__(
                            session,
                            "namespace_id",
                            original_namespace + "-transient",
                        )
                        object.__setattr__(
                            session,
                            "scope_unit",
                            original_scope + "-transient",
                        )

                def restore_before_final_validation(value):
                    nonlocal require_calls
                    require_calls += 1
                    if require_calls == 2:
                        object.__setattr__(
                            session,
                            "namespace_id",
                            original_namespace,
                        )
                        object.__setattr__(
                            session,
                            "scope_unit",
                            original_scope,
                        )
                    return original_require(value)

                def guard_final_spawn(*args, **kwargs):
                    nonlocal final_spawn_attempted
                    argv = args[0] if args else kwargs.get("args")
                    if (
                        argv
                        and argv[0] == "/usr/bin/systemd-run"
                        and "--scope" in argv
                    ):
                        final_spawn_attempted = True
                        raise AssertionError("final Popen must not run")
                    return original_popen(*args, **kwargs)

                with (
                    mock.patch.object(
                        self.sandbox,
                        "_replace_tmpfs_size",
                        side_effect=poison_before_scope,
                    ),
                    mock.patch.object(
                        self.sandbox,
                        "_require_execution_contract_receipt",
                        side_effect=restore_before_final_validation,
                    ),
                    mock.patch.object(
                        self.sandbox.subprocess,
                        "Popen",
                        side_effect=guard_final_spawn,
                    ),
                ):
                    with session:
                        execution = session.run()
                self.assertFalse(final_spawn_attempted)
                self.assertIsNotNone(execution.failure)
                self.assertEqual(execution.failure.origin, "launcher")


if __name__ == "__main__":
    unittest.main()
