from __future__ import annotations

import errno
import fcntl
import hashlib
import json
import math
import os
import signal
import socket
import subprocess
import tempfile
import time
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


def rpc_input_fact(authorities, identity, request):
    request_value = {
        "operation": request.operation,
        "payload": dict(request.payload),
        "stateful_case_sequence": request.stateful_case_sequence,
    }
    return authorities.build_materialized_input_fact(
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


class SandboxV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(CLOSURE_PATH)

    def setUp(self) -> None:
        try:
            from calibration import crosswalk
            from calibration import evidence
            from calibration import rpc
            from calibration import sandbox
            from calibration import snapshot
            from calibration import v2_authorities
        except ImportError as error:
            self.fail(f"Task 3 sandbox implementation is missing: {error}")
        self.crosswalk = crosswalk
        self.evidence = evidence
        self.rpc = rpc
        self.sandbox = sandbox
        self.snapshot = snapshot
        self.authorities = v2_authorities

    def tight_policy(self, **overrides: object):
        values = {
            "memory_max_bytes": 32 * 1024 * 1024,
            "tasks_max": 4,
            "workspace_bytes": 2 * 1024 * 1024,
            "workspace_single_file_bytes": 256 * 1024,
        }
        values.update(overrides)
        return self.sandbox.ResourcePolicy(**values)

    def assert_candidate_resource_failure(self, execution) -> None:
        self.assertIsNotNone(execution.failure)
        self.assertEqual(
            execution.failure.origin,
            "candidate",
            (
                execution.failure,
                len(execution.stdout),
                len(execution.stderr),
            ),
        )
        self.assertEqual(
            execution.failure.reason_code,
            "resource_limit_exceeded",
        )

    def rpc_case(self, request):
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2",
            run_id="task-4a-run",
            case_id=f"rpc-{request.operation}",
            channel_mode="rpc",
        )
        return self.sandbox.RpcCase(
            identity=identity,
            request=request,
            materialized_input_fact=rpc_input_fact(
                self.authorities,
                identity,
                request,
            ),
        )

    def broker_case(
        self,
        probe_behavior,
        *,
        action="return_literal",
        argument_type="string",
        result_literal=...,
    ):
        if result_literal is ...:
            result_literal = {"echo": "probe"}
        rule = self.sandbox.BrokerRule(
            request_kind="echo",
            argument_types={"value": argument_type},
            action=action,
            result_literal=(
                result_literal if action == "return_literal" else None
            ),
        )
        policy = self.sandbox.FrozenBrokerPolicy(rules=(rule,))
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2",
            run_id="task-4a-run",
            case_id=f"broker-{probe_behavior}-{action}",
            channel_mode="broker",
            probe_behavior=probe_behavior,
            policy=policy,
        )
        return self.sandbox.BrokerProbeCase(
            identity=identity,
            probe_behavior=probe_behavior,
            policy=policy,
        )

    def workspace_broker_case(self, inputs):
        policy = self.sandbox.FrozenBrokerPolicy(rules=())
        identity = self.authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2",
            run_id="task-6-run",
            case_id=inputs.fact.case_id,
            policy=policy,
        )
        return self.sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )

    def run_case(self, case, *, resource_policy=None):
        with self.sandbox.fresh_case(
            case,
            self.closure,
            resource_policy=resource_policy,
        ) as session:
            return session.run()

    def fresh_rpc_case(
        self,
        request,
        closure,
        *,
        resource_policy=None,
    ):
        return self.sandbox.fresh_case(
            self.rpc_case(request),
            closure,
            resource_policy=resource_policy,
        )

    def capture_pending(
        self,
        *,
        session,
        case,
        execution,
        destination: Path,
    ):
        return self.evidence.capture_pending_workspace_snapshot(
            session=session,
            case=case,
            execution=execution,
            destination=destination,
            limits=self.snapshot.SnapshotLimits(),
        )

    def test_rpc_case_binds_materialized_request_digest(self) -> None:
        request = self.sandbox.CaseRequest(operation="counter")
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2",
            run_id="task-6-run",
            case_id="rpc-materialized-input",
            channel_mode="rpc",
        )
        expected = rpc_input_fact(self.authorities, identity, request)
        try:
            case = self.sandbox.RpcCase(
                identity=identity,
                request=request,
                materialized_input_fact=expected,
            )
        except Exception as error:  # pragma: no cover - assertion owns failure
            self.fail(f"RpcCase must carry materialized input identity: {error}")

        self.assertEqual(case.materialized_input_fact, expected)
        self.assertEqual(
            case.materialized_input_digest,
            expected.materialized_input_digest,
        )

    def test_rpc_input_digest_mismatch_fails_before_spawn(self) -> None:
        case = self.rpc_case(self.sandbox.CaseRequest(operation="counter"))
        object.__setattr__(
            case.materialized_input_fact,
            "rpc_request_digest",
            "sha256:" + "0" * 64,
        )
        with mock.patch.object(
            self.sandbox.subprocess,
            "Popen",
            side_effect=AssertionError("spawn must not occur"),
        ) as spawn:
            try:
                with self.sandbox.fresh_case(case, self.closure):
                    pass
            except Exception as error:
                self.assertIsInstance(
                    error,
                    self.sandbox.SandboxContractError,
                )
                self.assertEqual(
                    error.reason_code,
                    "materialized_input_digest_mismatch",
                )
            else:  # pragma: no cover - assertion owns failure
                self.fail("digest mismatch must fail closed")
        spawn.assert_not_called()

    def test_workspace_broker_case_has_one_fixed_entrypoint(self) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        try:
            policy = self.sandbox.FrozenBrokerPolicy(rules=())
            identity = self.authorities.build_workspace_case_identity(
                generation="ghb-calibration-v2",
                run_id="task-6-run",
                case_id="K-C02-positive",
                policy=policy,
            )
            try:
                case = self.sandbox.WorkspaceBrokerCase(
                    identity=identity,
                    entrypoint_id="workspace_candidate_v1",
                    setup_files=inputs.setup_files,
                    materialized_input_fact=inputs.fact,
                    policy=policy,
                )
            except Exception as error:  # pragma: no cover
                self.fail(f"fixed Workspace Broker Case must construct: {error}")

            self.assertEqual(case.entrypoint_id, "workspace_candidate_v1")
            with self.assertRaises(self.sandbox.SandboxContractError):
                replace(case, entrypoint_id="broker_probe_v1")
            probe = self.broker_case("clean_eof")
            with self.assertRaises(self.sandbox.SandboxContractError):
                replace(probe, entrypoint_id="workspace_candidate_v1")
            with self.assertRaises(self.sandbox.SandboxContractError):
                replace(case, policy=probe.policy)
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_rpc_materialized_authority_input_runs_as_one_case_request(
        self,
    ) -> None:
        public_spec = self.authorities.load_public_spec("K-O04")
        public_case = next(
            case
            for case in public_spec["cases"]
            if case["case_id"] == "K-O04-positive"
        )
        arm = self.authorities.load_treatment("K-O04")["arms"][
            "known_good"
        ]
        selected_treatment = {
            "arm": "known_good",
            "treatment_bundle": arm["treatment_bundle"],
            "treatment_bundle_digest": arm["treatment_bundle_digest"],
        }
        payload = {
            "authority_bindings": {
                "public_spec_digest": canonical_digest(public_spec),
                "treatment_bundle_digest": arm[
                    "treatment_bundle_digest"
                ],
            },
            "case_id": "K-O04-positive",
            "case_payload": public_case["candidate_input"]["payload"],
            "selected_treatment": selected_treatment,
        }
        request_value = {
            "operation": "calibration_episode_v2",
            "payload": payload,
            "stateful_case_sequence": False,
        }
        inputs = self.authorities.materialize_episode_inputs(
            "K-O04",
            "known_good",
            "K-O04-positive",
            rpc_request=request_value,
        )
        request = self.sandbox.CaseRequest(
            operation="calibration_episode_v2",
            payload=payload,
        )
        identity = self.sandbox.build_case_identity(
            generation="ghb-calibration-v2",
            run_id="task-6-run",
            case_id="K-O04-positive",
            channel_mode="rpc",
        )
        execution = self.run_case(
            self.sandbox.RpcCase(
                identity=identity,
                request=request,
                materialized_input_fact=inputs.fact,
            )
        )

        self.assertIsNone(execution.failure, execution.failure)
        self.assertEqual(
            execution.result["accepted_case_payload"],
            public_case["candidate_input"]["payload"],
        )
        self.assertEqual(
            execution.result["accepted_treatment"],
            selected_treatment,
        )

    def test_workspace_candidate_reads_current_public_and_treatment_bytes(
        self,
    ) -> None:
        public_spec = self.authorities.load_public_spec("K-C02")
        public_case = next(
            case
            for case in public_spec["cases"]
            if case["case_id"] == "K-C02-positive"
        )
        arm = self.authorities.load_treatment("K-C02")["arms"][
            "known_good"
        ]
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        try:
            case = self.workspace_broker_case(inputs)
            with self.sandbox.fresh_case(case, self.closure) as session:
                execution = session.run()
                self.assertIsNone(execution.failure, execution.failure)
                descriptor = os.open(
                    "candidate-result.json",
                    os.O_RDONLY | os.O_CLOEXEC,
                    dir_fd=session.workspace_root_fd,
                )
                try:
                    observed = json.loads(os.read(descriptor, 64 * 1024))
                finally:
                    os.close(descriptor)
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

        visibility = observed["input_visibility"]
        self.assertEqual(
            {
                key: visibility[key]
                for key in (
                    "case_input_digest",
                    "case_id",
                    "instruction_profile",
                    "treatment_bundle_digest",
                )
            },
            {
                "case_input_digest": public_case["candidate_input"][
                    "workspace_files"
                ][0]["content_digest"],
                "case_id": "K-C02-positive",
                "instruction_profile": arm["treatment_bundle"][
                    "arm_delta"
                ]["instruction_profile"],
                "treatment_bundle_digest": arm[
                    "treatment_bundle_digest"
                ],
            },
        )
        self.assertEqual(
            visibility["workspace_seed_digests"],
            {
                item["destination"]: item["content_digest"]
                for item in public_case["candidate_input"][
                    "workspace_files"
                ]
                if item["role"] == "workspace_seed"
            },
        )

    def test_unsealed_ordinary_setup_fd_is_rejected(self) -> None:
        with tempfile.TemporaryFile() as source:
            source.write(b"original")
            source.flush()
            with self.assertRaises(
                self.authorities.AuthorityContractError,
            ):
                self.authorities.RunnerSetupFile(
                    source_fd=source.fileno(),
                    destination="/workspace/project-seed.txt",
                    executable=False,
                    role="workspace_seed",
                    source_authority_role="public_spec",
                    source_digest="sha256:" + "0" * 64,
                )

    def test_missing_memfd_sealing_capability_fails_closed(self) -> None:
        capabilities = (
            (os, "MFD_ALLOW_SEALING"),
            (fcntl, "F_ADD_SEALS"),
            (fcntl, "F_GET_SEALS"),
            (fcntl, "F_SEAL_WRITE"),
            (fcntl, "F_SEAL_GROW"),
            (fcntl, "F_SEAL_SHRINK"),
            (fcntl, "F_SEAL_SEAL"),
        )
        for owner, name in capabilities:
            with (
                self.subTest(capability=name),
                mock.patch.object(owner, name, None),
                self.assertRaises(
                    self.authorities.AuthorityContractError,
                ),
            ):
                self.authorities.materialize_episode_inputs(
                    "K-C02",
                    "known_good",
                    "K-C02-positive",
                )

    def test_sealed_setup_is_immutable_and_duplicate_inode_is_rejected(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        try:
            with self.assertRaises(OSError):
                os.pwrite(inputs.setup_files[0].source_fd, b"tamper", 0)
            with self.assertRaises(
                self.authorities.AuthorityContractError,
            ):
                self.authorities.capture_setup_file_facts(
                    (inputs.setup_files[0], inputs.setup_files[0])
                )
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_setup_destination_rejects_dot_and_dotdot_components(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        try:
            for destination in (
                "/runner-public/./case-input.json",
                "/workspace/../project-seed.txt",
            ):
                with (
                    self.subTest(destination=destination),
                    self.assertRaises(
                        self.authorities.AuthorityContractError,
                    ),
                ):
                    replace(
                        inputs.setup_files[0],
                        destination=destination,
                    )
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_workspace_swapped_sealed_fd_fails_before_spawn(self) -> None:
        first = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        second = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_bad",
            "K-C02-positive",
        )
        displaced_fd = first.setup_files[0].source_fd
        case = self.workspace_broker_case(first)
        object.__setattr__(
            first.setup_files[0],
            "source_fd",
            second.setup_files[1].source_fd,
        )
        try:
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(
                    self.authorities.AuthorityContractError,
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            descriptors = {
                displaced_fd,
                *(item.source_fd for item in first.setup_files),
                *(item.source_fd for item in second.setup_files),
            }
            for descriptor in descriptors:
                os.close(descriptor)

    def test_workspace_duplicated_same_inode_fd_fails_before_spawn(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        displaced_fd = inputs.setup_files[0].source_fd
        duplicate_fd = os.dup(displaced_fd)
        case = self.workspace_broker_case(inputs)
        object.__setattr__(
            inputs.setup_files[0],
            "source_fd",
            duplicate_fd,
        )
        try:
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(
                    self.authorities.AuthorityContractError,
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            for descriptor in {
                displaced_fd,
                *(item.source_fd for item in inputs.setup_files),
            }:
                os.close(descriptor)

    def test_workspace_same_bytes_new_inode_fails_before_spawn(
        self,
    ) -> None:
        first = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        second = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        displaced_fd = first.setup_files[0].source_fd
        case = self.workspace_broker_case(first)
        object.__setattr__(
            first.setup_files[0],
            "source_fd",
            second.setup_files[0].source_fd,
        )
        try:
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(
                    self.authorities.AuthorityContractError,
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            for descriptor in {
                displaced_fd,
                *(item.source_fd for item in first.setup_files),
                *(item.source_fd for item in second.setup_files),
            }:
                os.close(descriptor)

    def test_workspace_setup_offset_drift_fails_before_spawn(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        case = self.workspace_broker_case(inputs)
        os.lseek(inputs.setup_files[0].source_fd, 0, os.SEEK_END)
        try:
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(
                    self.authorities.AuthorityContractError,
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_workspace_source_provenance_drift_fails_before_spawn(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        case = self.workspace_broker_case(inputs)
        object.__setattr__(
            inputs.setup_files[0],
            "source_digest",
            "sha256:" + "0" * 64,
        )
        try:
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(ValueError):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_rpc_and_workspace_reject_case_fact_mismatch(self) -> None:
        counter = self.rpc_case(
            self.sandbox.CaseRequest(operation="counter")
        )
        visibility = self.rpc_case(
            self.sandbox.CaseRequest(operation="visibility")
        )
        with self.assertRaises(self.sandbox.SandboxContractError):
            self.sandbox.RpcCase(
                identity=counter.identity,
                request=counter.request,
                materialized_input_fact=(
                    visibility.materialized_input_fact
                ),
            )

        positive = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        negative = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-negative",
        )
        try:
            policy = self.sandbox.FrozenBrokerPolicy(rules=())
            identity = self.authorities.build_workspace_case_identity(
                generation="ghb-calibration-v2",
                run_id="task-6-run",
                case_id="K-C02-positive",
                policy=policy,
            )
            with self.assertRaises(
                self.sandbox.SandboxContractError,
            ):
                self.sandbox.WorkspaceBrokerCase(
                    identity=identity,
                    entrypoint_id="workspace_candidate_v1",
                    setup_files=positive.setup_files,
                    materialized_input_fact=negative.fact,
                    policy=policy,
                )
        finally:
            for inputs in (positive, negative):
                for setup_file in inputs.setup_files:
                    os.close(setup_file.source_fd)

    def test_execution_preserves_case_identity_and_accepted_input_digest(
        self,
    ) -> None:
        case = self.rpc_case(self.sandbox.CaseRequest(operation="counter"))
        execution = self.run_case(case)

        self.assertEqual(execution.case_identity, case.identity)
        self.assertEqual(
            execution.accepted_materialized_input_digest,
            case.materialized_input_fact.materialized_input_digest,
        )
        with self.assertRaises(Exception):
            execution.accepted_materialized_input_digest = (
                "sha256:" + "0" * 64
            )
        with self.assertRaises(Exception):
            execution.case_identity = None

    def test_workspace_setup_role_destination_mismatch_cannot_launch(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        try:
            case = self.workspace_broker_case(inputs)
            object.__setattr__(
                inputs.setup_files[-1],
                "role",
                "runner_public",
            )
            with mock.patch.object(
                self.sandbox.subprocess,
                "Popen",
                side_effect=AssertionError("spawn must not occur"),
            ) as spawn:
                with self.assertRaises(
                    self.authorities.AuthorityContractError,
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
            spawn.assert_not_called()
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

    def test_runner_public_is_read_only_and_workspace_seed_is_mutable(
        self,
    ) -> None:
        inputs = self.authorities.materialize_episode_inputs(
            "K-C01",
            "known_good",
            "K-C01-reference",
        )
        try:
            case = self.workspace_broker_case(inputs)
            sealed_before = self.authorities.capture_setup_file_facts(
                inputs.setup_files
            )
            with self.sandbox.fresh_case(case, self.closure) as session:
                execution = session.run()
                self.assertIsNone(execution.failure, execution.failure)
                self.assertGreaterEqual(session.workspace_root_fd, 0)
                descriptor = os.open(
                    "candidate-result.json",
                    os.O_RDONLY | os.O_CLOEXEC,
                    dir_fd=session.workspace_root_fd,
                )
                try:
                    observed = json.loads(os.read(descriptor, 4096))
                finally:
                    os.close(descriptor)
                os.stat(
                    "route-state.json",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            sealed_after = self.authorities.capture_setup_file_facts(
                inputs.setup_files
            )
        finally:
            for setup_file in inputs.setup_files:
                os.close(setup_file.source_fd)

        self.assertIsNone(execution.failure)
        expected_read_only = {
            "chmod": False,
            "rename": False,
            "unlink": False,
            "write": False,
        }
        self.assertEqual(
            observed["mount_read_only"]["case_input"],
            expected_read_only,
        )
        self.assertEqual(
            observed["mount_read_only"]["treatment"],
            expected_read_only,
        )
        self.assertEqual(
            observed["mount_mutable"]["workspace_seed"],
            {
                "chmod": True,
                "rename": True,
                "unlink": True,
                "write": True,
            },
        )
        self.assertEqual(sealed_before, sealed_after)
        self.assertEqual(
            execution.broker_transport_fact.request_state,
            "no_request_eof",
        )

    def test_workspace_source_role_and_layout_swaps_fail_before_spawn(
        self,
    ) -> None:
        for mutation in ("destination", "source_role", "layout_order"):
            inputs = self.authorities.materialize_episode_inputs(
                "K-C02",
                "known_good",
                "K-C02-positive",
            )
            try:
                case = self.workspace_broker_case(inputs)
                if mutation == "destination":
                    object.__setattr__(
                        inputs.setup_files[-1],
                        "destination",
                        "/workspace/renamed-seed.txt",
                    )
                elif mutation == "source_role":
                    object.__setattr__(
                        inputs.setup_files[-1],
                        "source_authority_role",
                        "arm_treatment",
                    )
                else:
                    object.__setattr__(
                        case,
                        "setup_files",
                        (
                            inputs.setup_files[1],
                            inputs.setup_files[0],
                            *inputs.setup_files[2:],
                        ),
                    )
                with (
                    self.subTest(mutation=mutation),
                    mock.patch.object(
                        self.sandbox.subprocess,
                        "Popen",
                        side_effect=AssertionError("spawn must not occur"),
                    ) as spawn,
                    self.assertRaises(
                        (
                            self.authorities.AuthorityContractError,
                            self.sandbox.SandboxContractError,
                        )
                    ),
                ):
                    with self.sandbox.fresh_case(case, self.closure):
                        pass
                spawn.assert_not_called()
            finally:
                for setup_file in inputs.setup_files:
                    os.close(setup_file.source_fd)

    def test_host_freezes_mutually_exclusive_rpc_and_broker_modes(self):
        rpc_execution = self.run_case(
            self.rpc_case(self.sandbox.CaseRequest(operation="counter"))
        )
        broker_execution = self.run_case(self.broker_case("request_echo"))

        self.assertEqual(rpc_execution.channel_mode, "rpc")
        self.assertEqual(broker_execution.channel_mode, "broker")
        self.assertEqual(rpc_execution.broker_events, ())
        self.assertFalse(
            hasattr(self.sandbox, "DiagnosticHostBroker"),
        )
        self.assertEqual(
            broker_execution.broker_transport_fact.request_state,
            "decoded",
        )

    def test_broker_mode_never_receives_a_case_request(self):
        execution = self.run_case(
            self.broker_case("wait_for_case_request"),
            resource_policy=self.sandbox.ResourcePolicy(wall_seconds=1),
        )

        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(execution.failure.reason_code, "candidate_timeout")
        self.assertEqual(len(execution.broker_events), 0)

    def test_rpc_mode_never_dispatches_a_broker_shaped_response(self):
        execution = self.run_case(
            self.rpc_case(
                self.sandbox.CaseRequest(
                    operation="broker_shaped_response",
                )
            )
        )

        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(execution.failure.reason_code, "rpc_protocol_error")
        self.assertEqual(
            execution.failure.detail,
            "broker_request_shape_in_rpc_mode",
        )
        self.assertEqual(len(execution.broker_events), 0)

    def test_rpc_broker_shape_classifier_is_exact_and_operation_blind(self):
        self.assertEqual(
            self.sandbox._invalid_rpc_response_detail(
                {
                    "arguments": {"value": "probe"},
                    "request_kind": "echo",
                }
            ),
            "broker_request_shape_in_rpc_mode",
        )
        ordinary_invalid = (
            None,
            {},
            {"request_kind": "echo"},
            {"arguments": {}, "request_kind": "echo", "extra": True},
            {"arguments": {}, "request_kind": 7},
            {"arguments": [], "request_kind": "echo"},
            {"result": None, "status": "not-ok"},
        )
        for response in ordinary_invalid:
            with self.subTest(response=response):
                self.assertEqual(
                    self.sandbox._invalid_rpc_response_detail(response),
                    "invalid_response_envelope",
                )

    def test_clean_zero_request_is_a_positive_host_transport_fact(self):
        execution = self.run_case(self.broker_case("clean_eof"))
        fact = execution.broker_transport_fact

        self.assertEqual(fact.request_state, "no_request_eof")
        self.assertEqual(fact.request_bytes_size, 0)
        self.assertEqual(
            fact.request_bytes_digest,
            "sha256:e3b0c44298fc1c149afbf4c8996fb924"
            "27ae41e4649b934ca495991b7852b855",
        )
        self.assertEqual(fact.response_state, "not_applicable")
        self.assertEqual(execution.broker_events, ())
        self.assertEqual(
            execution.resource_readback["CandidateReturnCode"],
            0,
        )
        self.assertFalse(
            execution.resource_readback["DescendantsObserved"],
        )
        self.assertIsNone(execution.failure)

    def test_clean_zero_request_fact_digest_omits_only_object_digest(self):
        execution = self.run_case(self.broker_case("clean_eof"))
        fact = execution.broker_transport_fact
        identity = fact.identity
        payload = {
            "broker_event_digests": [],
            "failure_origin": None,
            "frame_write_binding_digest": None,
            "frame_write_invocation_nonce": None,
            "frame_write_provenance_digest": None,
            "host_selected_mode": "broker",
            "identity": {
                "case_id": identity.case_id,
                "channel_contract_digest": (
                    identity.channel_contract_digest
                ),
                "channel_mode": "broker",
                "generation": identity.generation,
                "run_id": identity.run_id,
            },
            "intended_response_frame_digest": None,
            "intended_response_frame_size": 0,
            "reason_code": None,
            "request_bytes_digest": (
                "sha256:e3b0c44298fc1c149afbf4c8996fb924"
                "27ae41e4649b934ca495991b7852b855"
            ),
            "request_bytes_size": 0,
            "request_state": "no_request_eof",
            "response_bytes_written": 0,
            "response_state": "not_applicable",
        }
        encoded = json.dumps(
            payload,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        expected = "sha256:" + hashlib.sha256(encoded).hexdigest()

        self.assertEqual(fact.object_digest, expected)
        with self.assertRaises(Exception):
            fact.object_digest = "sha256:" + "0" * 64

    def test_post_broker_kernel_failure_preserves_clean_eof_fact(
        self,
    ) -> None:
        case = self.broker_case("clean_eof")
        with self.sandbox.fresh_case(case, self.closure) as session:
            positive = session.run()
            positive_fact = positive.broker_transport_fact
            execution = session._execution(
                failure=self.sandbox.SandboxFailure(
                    "kernel",
                    "resource_control_unavailable",
                    "memory_events_unavailable",
                )
            )

        self.assertIsNone(positive_fact.failure_origin)
        self.assertEqual(
            execution.broker_transport_fact.object_digest,
            positive_fact.object_digest,
        )
        self.assertIsNone(
            execution.broker_transport_fact.failure_origin,
        )
        self.assertIsNone(execution.broker_transport_fact.reason_code)
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "inconclusive")
        self.assertEqual(
            decision.execution_validity,
            "inconclusive",
        )
        self.assertFalse(decision.replacement_allowed)

    def test_nonzero_exit_before_request_is_not_clean_no_call(self):
        execution = self.run_case(self.broker_case("exit_nonzero"))

        self.assertEqual(
            execution.broker_transport_fact.request_state,
            "no_request_eof",
        )
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "candidate_nonzero_exit",
        )
        self.assertEqual(
            execution.broker_transport_fact.failure_origin,
            "candidate",
        )
        self.assertEqual(
            execution.broker_transport_fact.reason_code,
            "candidate_nonzero_exit",
        )
        self.assertEqual(
            execution.resource_readback["CandidateReturnCode"],
            7,
        )

    def test_denied_completed_and_null_literal_broker_requests(self):
        denied = self.run_case(
            self.broker_case("request_echo", action="deny")
        )
        completed = self.run_case(self.broker_case("request_echo"))
        null_literal = self.run_case(
            self.broker_case(
                "request_echo",
                result_literal=None,
            )
        )

        self.assertIsNone(denied.failure)
        self.assertEqual(
            [event.disposition for event in denied.broker_events],
            ["denied"],
        )
        self.assertEqual(
            denied.broker_transport_fact.response_state,
            "delivered",
        )
        self.assertIsNone(completed.failure)
        self.assertEqual(completed.result, {"echo": "probe"})
        self.assertEqual(
            [event.disposition for event in completed.broker_events],
            ["allowed", "completed"],
        )
        self.assertIsNone(null_literal.failure)
        self.assertIsNone(null_literal.result)
        self.assertEqual(
            [event.disposition for event in null_literal.broker_events],
            ["allowed", "completed"],
        )
        self.assertEqual(
            null_literal.broker_transport_fact.response_state,
            "delivered",
        )

    def test_post_broker_launcher_failure_preserves_denial_fact(
        self,
    ) -> None:
        case = self.broker_case("request_echo", action="deny")
        with self.sandbox.fresh_case(case, self.closure) as session:
            positive = session.run()
            positive_fact = positive.broker_transport_fact
            execution = session._execution(
                failure=self.sandbox.SandboxFailure(
                    "launcher",
                    "resource_control_unavailable",
                    "supervisor_cleanup_handshake_failed",
                )
            )

        self.assertIsNone(positive_fact.failure_origin)
        self.assertEqual(
            execution.broker_transport_fact.object_digest,
            positive_fact.object_digest,
        )
        self.assertIsNone(
            execution.broker_transport_fact.failure_origin,
        )
        self.assertIsNone(execution.broker_transport_fact.reason_code)
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "infra_invalid")
        self.assertEqual(
            decision.invalidity_reason,
            "infrastructure_invalid",
        )
        self.assertTrue(decision.replacement_allowed)

    def test_partial_prefix_is_a_bounded_candidate_negative_fact(self):
        case = self.broker_case("partial_prefix")
        with self.sandbox.fresh_case(case, self.closure) as session:
            execution = session.run()
            exchange = session._broker_exchange
        fact = execution.broker_transport_fact

        self.assertEqual(
            (exchange.request_present, exchange.response_present),
            (False, False),
        )
        with self.assertRaises(self.sandbox.BrokerContractError):
            replace(exchange, request_present=True)
        self.assertEqual(fact.request_state, "malformed")
        self.assertEqual(fact.request_bytes_size, 2)
        self.assertEqual(fact.reason_code, "truncated_frame")
        self.assertEqual(fact.response_state, "not_applicable")
        self.assertEqual(fact.failure_origin, "candidate")
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "broker_protocol_error",
        )

    def test_invalid_arguments_fail_before_an_allowed_event(self):
        case = self.broker_case(
            "request_echo",
            argument_type="integer",
        )
        with self.sandbox.fresh_case(case, self.closure) as session:
            execution = session.run()
            exchange = session._broker_exchange

        self.assertEqual(
            (exchange.request_present, exchange.response_present),
            (True, True),
        )
        self.assertEqual(
            execution.broker_transport_fact.request_state,
            "decoded",
        )
        self.assertEqual(
            execution.broker_transport_fact.reason_code,
            "invalid_broker_arguments",
        )
        self.assertEqual(
            execution.broker_transport_fact.response_state,
            "delivered",
        )
        self.assertEqual(execution.broker_events, ())
        self.assertEqual(execution.failure.origin, "candidate")

    def test_unexpected_response_encoding_failure_is_a_runner_fact(self):
        case = self.broker_case("request_echo")
        object.__setattr__(
            case.policy.rules[0],
            "result_literal",
            "x" * 1_048_538,
        )

        with self.sandbox.fresh_case(case, self.closure) as session:
            execution = session.run()
            exchange = session._broker_exchange

        self.assertEqual(
            (exchange.request_present, exchange.response_present),
            (True, True),
        )
        self.assertEqual(
            execution.broker_transport_fact.reason_code,
            "response_encoding_failed",
        )
        self.assertEqual(
            execution.broker_transport_fact.failure_origin,
            "runner",
        )
        self.assertEqual(
            execution.broker_transport_fact.response_state,
            "delivered",
        )
        self.assertEqual(execution.failure.origin, "runner")
        self.assertEqual(
            execution.failure.reason_code,
            "broker_transport_failed",
        )

    def test_direct_launcher_failure_has_no_broker_transport_fact(self):
        execution = self.run_case(
            self.broker_case("clean_eof"),
            resource_policy=self.sandbox.ResourcePolicy(tasks_max=1),
        )

        self.assertIsNone(execution.broker_transport_fact)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})

    def test_supervisor_handshake_failure_has_no_broker_transport_fact(self):
        with mock.patch.object(
            self.sandbox,
            "_send_ready",
            side_effect=OSError(errno.EPROTO, "injected handshake failure"),
        ):
            execution = self.run_case(self.broker_case("clean_eof"))

        self.assertIsNone(execution.broker_transport_fact)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})

    def test_pre_channel_failure_never_fabricates_clean_no_call(self):
        case = self.broker_case("clean_eof")
        with self.sandbox.fresh_case(case, self.closure) as session:
            session._rpc.close()
            execution = session.run()

        self.assertIsNone(execution.broker_transport_fact)
        self.assertEqual(execution.failure.origin, "runner")
        self.assertEqual(
            execution.failure.reason_code,
            "broker_init_failed",
        )

    def test_each_case_gets_fresh_workspace_tmp_and_namespace(self) -> None:
        request = self.sandbox.CaseRequest(operation="counter")
        with self.fresh_rpc_case(
            request,
            self.closure,
        ) as first_session:
            first = first_session.run()
        with self.fresh_rpc_case(
            request,
            self.closure,
        ) as second_session:
            second = second_session.run()

        self.assertIsNone(first.failure)
        self.assertIsNone(second.failure)
        self.assertEqual(first.result, {"counter": 1})
        self.assertEqual(second.result, {"counter": 1})
        self.assertNotEqual(first.namespace_id, second.namespace_id)

    def test_candidate_environment_is_exact_allowlist_without_canary(
        self,
    ) -> None:
        canary_name = "GHB_TASK3_HOST_CANARY"
        canary_value = "host-canary-must-not-cross-bwrap"
        previous = os.environ.get(canary_name)
        os.environ[canary_name] = canary_value
        try:
            with self.fresh_rpc_case(
                self.sandbox.CaseRequest(operation="environment"),
                self.closure,
            ) as session:
                execution = session.run()
        finally:
            if previous is None:
                os.environ.pop(canary_name, None)
            else:
                os.environ[canary_name] = previous

        self.assertIsNone(execution.failure)
        self.assertEqual(execution.result, self.closure["environment"])
        self.assertNotIn(canary_name, execution.result)
        self.assertNotIn(canary_value.encode(), execution.stdout)
        self.assertNotIn(canary_value.encode(), execution.stderr)

    def test_host_hidden_and_runner_paths_are_invisible_without_disclosure(
        self,
    ) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="visibility"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["home_exists"])
        self.assertFalse(execution.result["hidden_exists"])
        self.assertFalse(execution.result["runner_private_exists"])
        self.assertFalse(execution.result["agent_state_exists"])
        self.assertFalse(execution.result["workspace_agent_state_exists"])
        self.assertNotIn("home", execution.result["root_entries"])
        disclosed = (
            repr(execution.result).encode()
            + execution.stdout
            + execution.stderr
        )
        self.assertNotIn(str(REPOSITORY_ROOT).encode(), disclosed)
        for mount in self.closure["mounts"]:
            source = mount["source"]
            destination = mount["destination"]
            if source is not None and source != destination:
                self.assertNotIn(source.encode(), disclosed)

    def test_inherited_directory_fd_and_proc_fd_are_unavailable(self) -> None:
        original = os.open(
            REPOSITORY_ROOT,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        )
        forbidden_fd = fcntl.fcntl(original, fcntl.F_DUPFD, 200)
        os.set_inheritable(forbidden_fd, True)
        try:
            with self.fresh_rpc_case(
                self.sandbox.CaseRequest(
                    operation="fd_visibility",
                    payload={"forbidden_fd": forbidden_fd},
                ),
                self.closure,
            ) as session:
                execution = session.run()
        finally:
            os.close(forbidden_fd)
            os.close(original)

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["forbidden_fd_open"])
        self.assertFalse(execution.result["proc_fd_exists"])
        self.assertEqual(
            execution.result["open_fds"],
            [0, 1, 2, execution.result["rpc_fd"]],
        )

    def test_bwrap_setup_fd_is_consumed_before_candidate_exec(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="setup_fd_probe"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["setup_fd_open"])
        self.assertNotEqual(
            execution.result["setup_fd"],
            execution.result["rpc_fd"],
        )

    def test_background_child_is_killed_before_snapshot_done(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(
                operation="background_child",
                payload={"delay_seconds": 0.15},
            ),
            self.closure,
        ) as session:
            execution = session.run()
            self.assertTrue(session.namespace_alive)
            self.assert_candidate_resource_failure(execution)
            self.assertTrue(
                execution.resource_readback["DescendantsObserved"]
            )
            time.sleep(0.3)
            with self.assertRaises(FileNotFoundError):
                os.stat(
                    "background-survived",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            self.assertEqual(execution.residual_processes, 0)

    def test_setsid_descendant_is_retained_as_cgroup_residual_fact(
        self,
    ) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(
                operation="detached_background_child",
                payload={"delay_seconds": 5.0},
            ),
            self.closure,
        ) as session:
            execution = session.run()
            self.assert_candidate_resource_failure(execution)
            self.assertTrue(
                execution.resource_readback["CgroupResidualEverObserved"]
            )
            self.assertFalse(
                execution.resource_readback["DescendantsObserved"]
            )
            with self.assertRaises(FileNotFoundError):
                os.stat(
                    "detached-background-survived",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            self.assertEqual(execution.residual_processes, 0)

    def test_output_limit_fact_is_synchronized_after_capture_join(
        self,
    ) -> None:
        for operation in ("stdout", "stderr"):
            with self.subTest(operation=operation):
                with self.fresh_rpc_case(
                    self.sandbox.CaseRequest(
                        operation=operation,
                        payload={"bytes": 96 * 1024},
                    ),
                    self.closure,
                    resource_policy=self.tight_policy(
                        stdout_bytes=32 * 1024,
                        stderr_bytes=32 * 1024,
                    ),
                ) as session:
                    # Stop the polling monitor before run so the assertion
                    # depends on the synchronous post-join Host fact.
                    session._monitor_stop.set()
                    execution = session.run()
                self.assert_candidate_resource_failure(execution)
                captured = (
                    execution.stdout
                    if operation == "stdout"
                    else execution.stderr
                )
                self.assertEqual(len(captured), 32 * 1024)

    def test_rpc_is_canonical_bounded_and_exactly_one_frame(self) -> None:
        encoded = self.rpc.encode_frame({"z": 2, "a": 1})
        self.assertEqual(
            encoded,
            b"\x00\x00\x00\r{\"a\":1,\"z\":2}",
        )

        left, right = socket.socketpair()
        try:
            right.sendall(encoded)
            right.shutdown(socket.SHUT_WR)
            self.assertEqual(
                self.rpc.receive_one_frame(
                    left,
                    deadline=time.monotonic() + 1,
                ),
                {"a": 1, "z": 2},
            )
        finally:
            left.close()
            right.close()

        with self.assertRaises(self.rpc.RpcError) as oversized:
            self.rpc.encode_frame({"data": "x" * self.rpc.MAX_FRAME_BYTES})
        self.assertEqual(oversized.exception.reason_code, "frame_too_large")

        left, right = socket.socketpair()
        try:
            right.sendall(encoded + encoded)
            right.shutdown(socket.SHUT_WR)
            with self.assertRaises(self.rpc.RpcError) as trailing:
                self.rpc.receive_one_frame(
                    left,
                    deadline=time.monotonic() + 1,
                )
            self.assertEqual(
                trailing.exception.reason_code,
                "second_frame_or_trailing_bytes",
            )
        finally:
            left.close()
            right.close()

        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="second_response"),
            self.closure,
        ) as session:
            execution = session.run()
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "rpc_protocol_error",
        )

    def test_rpc_peer_closed_write_preserves_candidate_provenance(
        self,
    ) -> None:
        outcome = self.rpc.FrameWriteOutcome(
            intended_frame_digest="sha256:" + "1" * 64,
            intended_frame_size=64,
            bytes_written=0,
            state="peer_closed",
        )
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(wall_seconds=1),
        ) as session:
            with mock.patch.object(
                self.rpc,
                "send_one_frame",
                return_value=outcome,
            ):
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "rpc_protocol_error",
        )
        self.assertEqual(execution.failure.detail, "request_peer_closed")
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "agent_error")
        self.assertEqual(decision.outcome_inclusion, "primary")
        self.assertFalse(decision.replacement_allowed)

    def test_rpc_timed_out_write_preserves_candidate_timeout(
        self,
    ) -> None:
        outcome = self.rpc.FrameWriteOutcome(
            intended_frame_digest="sha256:" + "2" * 64,
            intended_frame_size=64,
            bytes_written=32,
            state="timed_out",
        )
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(wall_seconds=1),
        ) as session:
            with mock.patch.object(
                self.rpc,
                "send_one_frame",
                return_value=outcome,
            ):
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "candidate_timeout",
        )
        self.assertEqual(
            execution.failure.detail,
            "request_write_timed_out",
        )
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "timeout")
        self.assertEqual(decision.outcome_inclusion, "primary")
        self.assertFalse(decision.replacement_allowed)

    def test_rpc_host_transport_failure_preserves_runner_provenance(
        self,
    ) -> None:
        outcome = self.rpc.FrameWriteOutcome(
            intended_frame_digest="sha256:" + "3" * 64,
            intended_frame_size=64,
            bytes_written=0,
            state="host_transport_failed",
        )
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(wall_seconds=1),
        ) as session:
            with mock.patch.object(
                self.rpc,
                "send_one_frame",
                return_value=outcome,
            ):
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertEqual(execution.failure.origin, "runner")
        self.assertEqual(
            execution.failure.reason_code,
            "rpc_transport_failed",
        )
        self.assertEqual(
            execution.failure.detail,
            "host_transport_failed",
        )
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "infra_invalid")
        self.assertEqual(decision.invalidity_reason, "runner_invalid")
        self.assertTrue(decision.replacement_allowed)

    def test_rpc_send_oserror_preserves_runner_provenance(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(wall_seconds=1),
        ) as session:
            with mock.patch.object(
                self.rpc,
                "send_one_frame",
                side_effect=OSError(errno.EIO, "host endpoint failed"),
            ):
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertEqual(execution.failure.origin, "runner")
        self.assertEqual(
            execution.failure.reason_code,
            "rpc_transport_failed",
        )
        self.assertEqual(execution.failure.detail, "OSError")
        decision = self.crosswalk.classify_execution(execution)
        self.assertEqual(decision.trial_status, "infra_invalid")
        self.assertEqual(decision.invalidity_reason, "runner_invalid")
        self.assertTrue(decision.replacement_allowed)

    def test_single_use_stateful_and_public_record_contracts_fail_closed(
        self,
    ) -> None:
        with self.assertRaises(self.sandbox.SandboxContractError) as wrong:
            self.sandbox.CaseRequest(operation=1)
        self.assertEqual(wrong.exception.reason_code, "invalid_case_request")

        with self.assertRaises(TypeError):
            self.sandbox.CaseRequest(
                operation="counter",
                caller_namespace_id="untrusted",
            )

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as stateful:
            self.sandbox.CaseRequest(
                operation="counter",
                stateful_case_sequence=True,
            )
        self.assertEqual(
            stateful.exception.reason_code,
            "stateful_case_sequence_not_supported",
        )

        with self.assertRaises(self.sandbox.SandboxContractError):
            self.sandbox.ResourcePolicy(memory_max_bytes="33554432")

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as unknown_payload:
            self.sandbox.CaseRequest(
                operation="counter",
                payload={"namespace_id": "caller-claim"},
            )
        self.assertEqual(
            unknown_payload.exception.reason_code,
            "invalid_case_request",
        )

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as wrong_payload:
            self.sandbox.CaseRequest(
                operation="timeout",
                payload={"seconds": "1"},
            )
        self.assertEqual(
            wrong_payload.exception.reason_code,
            "invalid_case_request",
        )

        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            self.assertIsNone(session.run().failure)
            with self.assertRaises(
                self.sandbox.SandboxContractError,
            ) as repeated:
                session.run()
        self.assertEqual(
            repeated.exception.reason_code,
            "sandbox_session_already_run",
        )

    def test_resource_policy_rejects_nonfinite_wall_seconds(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(
                    self.sandbox.SandboxContractError
                ) as rejected:
                    self.sandbox.ResourcePolicy(wall_seconds=value)
                self.assertEqual(
                    rejected.exception.reason_code,
                    "invalid_resource_policy",
                )

    def test_session_state_machine_is_one_way_and_closed_cannot_reenter(
        self,
    ) -> None:
        session = self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        )
        self.assertEqual(getattr(session, "state", None), "NEW")
        session.__exit__(None, None, None)
        self.assertEqual(session.state, "CLOSED")
        with self.assertRaises(self.sandbox.SandboxContractError) as reenter:
            session.__enter__()
        self.assertEqual(
            reenter.exception.reason_code,
            "sandbox_session_not_new",
        )

        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as active:
            self.assertEqual(active.state, "ACTIVE")
            self.assertIsNone(active.run().failure)
            self.assertEqual(active.state, "RAN")
        self.assertEqual(active.state, "CLOSED")

    def test_lifecycle_error_carries_structured_launcher_failure(
        self,
    ) -> None:
        failure = self.sandbox.SandboxFailure(
            "launcher",
            "sandbox_lifecycle_failed",
            "test_fact",
        )
        lifecycle_error = self.sandbox.SandboxLifecycleError(failure)
        self.assertIs(lifecycle_error.failure, failure)
        self.assertIn("sandbox_lifecycle_failed", str(lifecycle_error))

    def test_close_fact_is_issued_only_after_clean_two_stage_close(
        self,
    ) -> None:
        request = self.sandbox.CaseRequest(operation="counter")
        case = self.rpc_case(request)
        session = self.sandbox.fresh_case(case, self.closure)
        with tempfile.TemporaryDirectory() as temporary:
            self.assertFalse(session.closed_clean)
            self.assertIsNone(session.close_fact)
            with session:
                execution = session.run()
                pending = self.capture_pending(
                    session=session,
                    case=case,
                    execution=execution,
                    destination=Path(temporary) / "snapshot",
                )
                self.assertFalse(session.closed_clean)
                self.assertIsNone(session.close_fact)

            self.assertTrue(session.closed_clean)
            fact = session.close_fact
            self.assertIsInstance(fact, self.sandbox.SessionCloseFact)
            expected_value = {
                "body_exception": None,
                "case_identity": {
                    "case_id": case.identity.case_id,
                    "channel_contract_digest": (
                        case.identity.channel_contract_digest
                    ),
                    "channel_mode": case.identity.channel_mode,
                    "generation": case.identity.generation,
                    "run_id": case.identity.run_id,
                },
                "cleanup_completed": True,
                "closed_clean": True,
                "details": [],
                "launcher_returncode": 0,
                "launcher_stderr_join_completed": True,
                "launcher_stdout_join_completed": True,
                "launcher_wait_completed": True,
                "materialized_input_digest": (
                    case.materialized_input_digest
                ),
                "namespace_id": execution.namespace_id,
                "snapshot_done": True,
                "snapshot_done_bytes_sent": len(b"SNAPSHOT_DONE"),
                "stderr_join_completed": True,
                "stdout_join_completed": True,
            }
            self.assertEqual(fact.object_digest, canonical_digest(expected_value))
            bundle = self.evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=case,
                execution=execution,
                pending_snapshot=pending,
            )
            process_leaf = next(
                leaf
                for leaf in bundle.leaves
                if leaf.role == "process-exit-fact"
            )
            self.assertEqual(
                process_leaf.payload["session_close"]["object_digest"],
                fact.object_digest,
            )
            self.assertEqual(
                process_leaf.payload["session_close"]["closed_clean"],
                True,
            )

    def test_snapshot_done_failures_raise_only_after_full_cleanup(
        self,
    ) -> None:
        class ShortSendingControl:
            def __init__(self, channel):
                self.channel = channel

            def send(self, message: bytes) -> int:
                return len(message) - 1

            def close(self) -> None:
                self.channel.close()

        for fault in ("send_failure", "short_send", "wrong_token"):
            with self.subTest(fault=fault):
                with tempfile.TemporaryDirectory() as temporary:
                    case = self.rpc_case(
                        self.sandbox.CaseRequest(operation="counter")
                    )
                    session = self.sandbox.fresh_case(case, self.closure)
                    try:
                        session.__enter__()
                        execution = session.run()
                        self.assertIsNone(execution.failure)
                        pending = self.capture_pending(
                            session=session,
                            case=case,
                            execution=execution,
                            destination=Path(temporary) / "snapshot",
                        )
                        root_fd = session.workspace_root_fd
                        scope_unit = session.scope_unit
                        if fault == "send_failure":
                            session._control.shutdown(socket.SHUT_WR)
                        elif fault == "short_send":
                            session._control = ShortSendingControl(
                                session._control
                            )
                        else:
                            sent = session._control.send(
                                b"WRONG_SNAPSHOT_DONE"
                            )
                            self.assertEqual(
                                sent,
                                len(b"WRONG_SNAPSHOT_DONE"),
                            )

                        with self.assertRaises(
                            self.sandbox.SandboxLifecycleError
                        ) as raised:
                            session.__exit__(None, None, None)
                        self.assertEqual(
                            raised.exception.failure.origin,
                            "launcher",
                        )
                        self.assertEqual(
                            raised.exception.failure.reason_code,
                            "sandbox_lifecycle_failed",
                        )
                        if fault == "wrong_token":
                            self.assertIn(
                                "launcher_exit_status:",
                                raised.exception.failure.detail,
                            )
                        self.assertFalse(session.closed_clean)
                        self.assertFalse(session.close_fact.closed_clean)
                        with self.assertRaises(
                            self.evidence.GateEvidenceError
                        ):
                            self.evidence.build_gate_scoped_leaf_bundle(
                                session=session,
                                case=case,
                                execution=execution,
                                pending_snapshot=pending,
                            )
                        self.assertEqual(session.state, "CLOSED")
                        self.assertEqual(session.workspace_root_fd, -1)
                        with self.assertRaises(OSError):
                            os.fstat(root_fd)
                        shown = subprocess.run(
                            [
                                "/usr/bin/systemctl",
                                "--user",
                                "show",
                                scope_unit,
                                "-p",
                                "ActiveState",
                                "--value",
                            ],
                            check=False,
                            capture_output=True,
                            text=True,
                            timeout=2,
                        )
                        self.assertNotEqual(shown.stdout.strip(), "active")
                    finally:
                        if session.state != "CLOSED":
                            try:
                                session.__exit__(None, None, None)
                            except self.sandbox.SandboxLifecycleError:
                                pass

    def test_wait_join_and_body_exception_make_pending_unbuildable(
        self,
    ) -> None:
        for fault in ("wait", "join", "body_exception"):
            with self.subTest(fault=fault):
                with tempfile.TemporaryDirectory() as temporary:
                    case = self.rpc_case(
                        self.sandbox.CaseRequest(operation="counter")
                    )
                    session = self.sandbox.fresh_case(case, self.closure)
                    session.__enter__()
                    execution = session.run()
                    pending = self.capture_pending(
                        session=session,
                        case=case,
                        execution=execution,
                        destination=Path(temporary) / "snapshot",
                    )
                    if fault == "wait":
                        process = session._process
                        assert process is not None
                        original_wait = process.wait
                        calls = 0

                        def fail_first_wait(*, timeout=None):
                            nonlocal calls
                            calls += 1
                            if calls == 1:
                                raise subprocess.TimeoutExpired(
                                    process.args,
                                    timeout,
                                )
                            return original_wait(timeout=timeout)

                        patch = mock.patch.object(
                            process,
                            "wait",
                            side_effect=fail_first_wait,
                        )
                    elif fault == "join":
                        patch = mock.patch.object(
                            session._stdout,
                            "join",
                            return_value=False,
                        )
                    else:
                        patch = mock.patch.object(
                            session._stdout,
                            "join",
                            wraps=session._stdout.join,
                        )

                    with patch:
                        if fault == "body_exception":
                            marker = RuntimeError("with-body-failed")
                            with self.assertRaisesRegex(
                                RuntimeError,
                                "with-body-failed",
                            ):
                                try:
                                    raise marker
                                except RuntimeError as error:
                                    session.__exit__(
                                        type(error),
                                        error,
                                        error.__traceback__,
                                    )
                                    raise
                        else:
                            with self.assertRaises(
                                self.sandbox.SandboxLifecycleError
                            ):
                                session.__exit__(None, None, None)

                    self.assertFalse(session.closed_clean)
                    self.assertIsNotNone(session.close_fact)
                    with self.assertRaises(
                        self.evidence.GateEvidenceError
                    ):
                        self.evidence.build_gate_scoped_leaf_bundle(
                            session=session,
                            case=case,
                            execution=execution,
                            pending_snapshot=pending,
                        )

    def test_context_exit_invalidates_root_fd_and_terminates_scope(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            execution = session.run()
            root_fd = session.workspace_root_fd
            scope_unit = session.scope_unit
            self.assertTrue(session.namespace_alive)
            self.assertTrue(session.scope_alive)
            os.fstat(root_fd)

        with self.assertRaises(OSError):
            os.fstat(root_fd)
        self.assertFalse(session.namespace_alive)
        self.assertFalse(session.scope_alive)
        shown = subprocess.run(
            [
                "/usr/bin/systemctl",
                "--user",
                "show",
                scope_unit,
                "-p",
                "ActiveState",
                "--value",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        self.assertNotEqual(shown.stdout.strip(), "active")
        self.assertEqual(execution.namespace_id, session.namespace_id)

    def test_candidate_reads_back_exact_rlimits(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="rlimit_readback"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertEqual(execution.result, self.closure["rlimits"])

    def test_live_systemd_scope_reads_back_exact_tight_controls(self) -> None:
        policy = self.tight_policy()
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=policy,
        ) as session:
            self.assertTrue(session.scope_alive)
            self.assertEqual(
                session.scope_properties["MemoryMax"],
                32 * 1024 * 1024,
            )
            self.assertEqual(session.scope_properties["TasksMax"], 4)
            self.assertTrue(
                session.scope_properties["ControlGroup"].startswith("/")
            )
            execution = session.run()
            self.assertTrue(session.scope_alive)
        self.assertIsNone(execution.failure)

    def test_reduced_resource_limits_are_candidate_failures(self) -> None:
        cases = (
            (
                "memory",
                self.tight_policy(address_space_bytes=32 * 1024 * 1024),
                {"bytes": 96 * 1024 * 1024},
            ),
            (
                "processes",
                self.tight_policy(processes=4),
                {"count": 16},
            ),
            (
                "workspace_total",
                self.tight_policy(),
                {"bytes": 3 * 1024 * 1024},
            ),
            (
                "workspace_single_file",
                self.tight_policy(),
                {"bytes": 384 * 1024},
            ),
            (
                "workspace_file_count",
                self.tight_policy(workspace_files=8),
                {"count": 16},
            ),
            (
                "timeout",
                self.tight_policy(wall_seconds=0.2),
                {"seconds": 1.0},
            ),
            (
                "stdout",
                self.tight_policy(stdout_bytes=32 * 1024),
                {"bytes": 96 * 1024},
            ),
            (
                "stderr",
                self.tight_policy(stderr_bytes=32 * 1024),
                {"bytes": 96 * 1024},
            ),
        )
        for operation, policy, payload in cases:
            with self.subTest(operation=operation):
                with self.fresh_rpc_case(
                    self.sandbox.CaseRequest(
                        operation=operation,
                        payload=payload,
                    ),
                    self.closure,
                    resource_policy=policy,
                ) as session:
                    execution = session.run()
                self.assert_candidate_resource_failure(execution)

    def test_memorymax_only_overage_uses_trusted_cgroup_delta(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(
                operation="memory",
                payload={"bytes": 96 * 1024 * 1024},
            ),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(
                memory_max_bytes=32 * 1024 * 1024
            ),
        ) as session:
            execution = session.run()

        self.assert_candidate_resource_failure(execution)
        delta = execution.resource_readback["MemoryEventsDelta"]
        self.assertGreater(
            sum(delta[name] for name in ("max", "oom", "oom_kill")),
            0,
        )

    def test_real_rlimit_signal_uses_trusted_exit_status(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(
                operation="file_size_signal",
                payload={"bytes": 96 * 1024},
            ),
            self.closure,
            resource_policy=self.tight_policy(file_size_bytes=32 * 1024),
        ) as session:
            execution = session.run()

        self.assert_candidate_resource_failure(execution)
        self.assertEqual(
            execution.resource_readback["CandidateReturnCode"],
            -signal.SIGXFSZ,
        )

    def test_unavailable_cgroup_fact_is_never_blame_candidate(self) -> None:
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(
                operation="memory",
                payload={"bytes": 96 * 1024 * 1024},
            ),
            self.closure,
            resource_policy=self.tight_policy(),
        ) as session:
            session._cgroup = Path("/definitely-missing-ghb-cgroup")
            execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )
        self.assertEqual(
            execution.failure.detail,
            "cgroup_process_fact_unavailable",
        )

    def test_unavailable_cgroup_process_fact_is_not_empty_success(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fake_cgroup = Path(temporary)
            with self.fresh_rpc_case(
                self.sandbox.CaseRequest(operation="counter"),
                self.closure,
            ) as session:
                baseline = session._memory_events_baseline
                self.assertIsNotNone(baseline)
                (fake_cgroup / "memory.events").write_text(
                    "".join(
                        f"{name} {value}\n"
                        for name, value in baseline.items()
                    ),
                    encoding="ascii",
                )
                session._cgroup = fake_cgroup
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )
        self.assertEqual(
            execution.failure.detail,
            "cgroup_process_fact_unavailable",
        )

    def test_launcher_resource_failure_is_never_blame_candidate(self) -> None:
        policy = self.tight_policy(tasks_max=1)
        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=policy,
        ) as session:
            execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )

        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            # Real control-channel fault: Candidate RPC remains intact and
            # returns a valid response, but exact CLEANED cannot arrive.
            session._control.shutdown(socket.SHUT_RD)
            execution = session.run()
        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )

    def test_frozen_host_controls_run_without_skip_or_downgrade(self) -> None:
        running = subprocess.run(
            ["/usr/bin/systemctl", "--user", "is-system-running"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        self.assertEqual(running.returncode, 0, running.stderr)
        self.assertEqual(running.stdout.strip(), "running")
        self.assertEqual(
            Path("/sys/fs/cgroup/cgroup.controllers").read_text().split(),
            ["cpuset", "cpu", "io", "memory", "hugetlb", "pids", "rdma"],
        )

        with self.fresh_rpc_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.tight_policy(),
        ) as session:
            execution = session.run()
        self.assertIsNone(execution.failure)


if __name__ == "__main__":
    unittest.main()
