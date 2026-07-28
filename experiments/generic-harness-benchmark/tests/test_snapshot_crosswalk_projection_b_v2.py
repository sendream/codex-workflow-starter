from __future__ import annotations

import copy
import inspect
import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
RUNTIME_CLOSURE = ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
CROSSWALK = ROOT / "calibration/v2/trial-crosswalk.yaml"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import sandbox, snapshot, v2_authorities  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from shared.canonical import digest_value  # noqa: E402
from verifier import snapshot_crosswalk_projection_b  # noqa: E402


class SnapshotCrosswalkProjectionBV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(RUNTIME_CLOSURE)

    @staticmethod
    def _peer_close_case() -> sandbox.RpcCase:
        request = sandbox.CaseRequest(
            operation="peer_close_before_request",
        )
        identity = sandbox.build_case_identity(
            generation="ghb-calibration-v2-g4",
            run_id="snapshot-crosswalk-peer-close",
            case_id="snapshot-crosswalk-peer-close",
            channel_mode="rpc",
        )
        fact = v2_authorities.build_materialized_input_fact(
            case_id=identity.case_id,
            channel_mode="rpc",
            public_spec_digest=digest_value(
                {"authority": "public", "probe": "peer-close"}
            ),
            treatment_bundle_digest=digest_value(
                {"authority": "treatment", "probe": "peer-close"}
            ),
            files=(),
            rpc_request_digest=digest_value(
                {
                    "operation": request.operation,
                    "payload": {},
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

    def assert_native(self, rejection: object, code: str) -> None:
        self.assertTrue(
            snapshot_crosswalk_projection_b.is_privately_issued(rejection)
        )
        self.assertEqual(rejection.actual_rejection_code, code)
        self.assertEqual(rejection.delta_count, 1)

    def test_parent_rename_is_real_held_fd_snapshot_rejection(self) -> None:
        with tempfile.TemporaryDirectory(
            prefix="ghb-parent-rename-b-"
        ) as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            parent = workspace / "parent"
            parent.mkdir()
            (parent / "value.bin").write_bytes(b"x" * (16 * 1024 * 1024))
            root_fd = os.open(
                workspace,
                os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            self.addCleanup(os.close, root_fd)

            rejection = (
                snapshot_crosswalk_projection_b
                .evaluate_parent_rename_snapshot(
                    root_fd=root_fd,
                    source_parent=parent,
                    baseline_destination=root / "baseline",
                    mutated_destination=root / "mutated",
                    limits=snapshot.SnapshotLimits(
                        max_single_file_bytes=32 * 1024 * 1024,
                        max_total_bytes=32 * 1024 * 1024,
                    ),
                )
            )

            self.assertTrue((root / "baseline").is_dir())
            self.assertFalse((root / "mutated").exists())
            self.assertTrue((workspace / "parent-old").is_dir())
            self.assertTrue((workspace / "parent").is_dir())
        self.assert_native(rejection, "unsafe_workspace_snapshot")

    def test_peer_close_changes_only_stored_decision_and_b_recomputes(
        self,
    ) -> None:
        with ExitStack() as stack:
            session = stack.enter_context(
                sandbox.fresh_case(
                    self._peer_close_case(),
                    self.closure,
                )
            )
            execution = session.run()
            self.assertEqual(execution.failure.origin, "candidate")
            self.assertEqual(
                execution.failure.reason_code,
                "rpc_protocol_error",
            )
            self.assertEqual(
                execution.failure.detail,
                "request_peer_closed",
            )
            baseline = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    session,
                    execution,
                    crosswalk_path=CROSSWALK,
                )
            )
            mutated = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_stored_decision_as_infra(baseline)
            )
            rejection = (
                snapshot_crosswalk_projection_b
                .observe_crosswalk_misclassification(
                    baseline,
                    mutated,
                )
            )
        self.assert_native(rejection, "crosswalk_misclassification")

    def test_b_rejects_authority_that_relabels_candidate_as_infra(
        self,
    ) -> None:
        payload = json.loads(CROSSWALK.read_text(encoding="utf-8"))
        candidate = next(
            row
            for row in payload["provenance_rows"]
            if row["row_id"] == "candidate-rpc-protocol"
        )
        runner = next(
            row
            for row in payload["provenance_rows"]
            if row["row_id"] == "runner-rpc-transport"
        )
        candidate["decision"] = runner["decision"]
        with tempfile.TemporaryDirectory(
            prefix="ghb-crosswalk-b-authority-"
        ) as temporary:
            drifted = Path(temporary) / "trial-crosswalk.yaml"
            drifted.write_text(
                json.dumps(payload, sort_keys=True),
                encoding="utf-8",
            )
            with ExitStack() as stack:
                session = stack.enter_context(
                    sandbox.fresh_case(
                        self._peer_close_case(),
                        self.closure,
                    )
                )
                execution = session.run()
                with self.assertRaisesRegex(
                    snapshot_crosswalk_projection_b
                    .SnapshotCrosswalkProjectionError,
                    "snapshot_crosswalk_projection_invalid",
                ):
                    with (
                        snapshot_crosswalk_projection_b
                        .project_peer_closed_crosswalk(
                            session,
                            execution,
                            crosswalk_path=drifted,
                        )
                    ):
                        pass

    def test_projection_rejects_copy_context_replay_tamper_and_stale(
        self,
    ) -> None:
        with ExitStack() as stack:
            session = stack.enter_context(
                sandbox.fresh_case(
                    self._peer_close_case(),
                    self.closure,
                )
            )
            execution = session.run()
            baseline = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    session,
                    execution,
                    crosswalk_path=CROSSWALK,
                )
            )
            mutated = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_stored_decision_as_infra(baseline)
            )
            for copier in (copy.copy, copy.deepcopy):
                with self.assertRaisesRegex(
                    snapshot_crosswalk_projection_b
                    .SnapshotCrosswalkProjectionError,
                    "snapshot_crosswalk_projection_invalid",
                ):
                    copier(mutated)
            object.__setattr__(mutated, "context_nonce", "0" * 24)
            with self.assertRaisesRegex(
                snapshot_crosswalk_projection_b
                .SnapshotCrosswalkProjectionError,
                "snapshot_crosswalk_projection_invalid",
            ):
                (
                    snapshot_crosswalk_projection_b
                    .observe_crosswalk_misclassification(
                        baseline,
                        mutated,
                    )
                )
        with self.assertRaisesRegex(
            snapshot_crosswalk_projection_b.SnapshotCrosswalkProjectionError,
            "snapshot_crosswalk_projection_invalid",
        ):
            with snapshot_crosswalk_projection_b.project_stored_decision_as_infra(
                baseline
            ):
                pass

    def test_projection_rejects_cross_session_replay(self) -> None:
        with ExitStack() as stack:
            first_session = stack.enter_context(
                sandbox.fresh_case(
                    self._peer_close_case(),
                    self.closure,
                )
            )
            second_session = stack.enter_context(
                sandbox.fresh_case(
                    self._peer_close_case(),
                    self.closure,
                )
            )
            first = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    first_session,
                    first_session.run(),
                    crosswalk_path=CROSSWALK,
                )
            )
            second = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    second_session,
                    second_session.run(),
                    crosswalk_path=CROSSWALK,
                )
            )
            mutated = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_stored_decision_as_infra(first)
            )
            with self.assertRaisesRegex(
                snapshot_crosswalk_projection_b
                .SnapshotCrosswalkProjectionError,
                "snapshot_crosswalk_projection_invalid",
            ):
                (
                    snapshot_crosswalk_projection_b
                    .observe_crosswalk_misclassification(
                        second,
                        mutated,
                    )
                )

    def test_rejection_tamper_is_not_privately_issued(self) -> None:
        with ExitStack() as stack:
            session = stack.enter_context(
                sandbox.fresh_case(
                    self._peer_close_case(),
                    self.closure,
                )
            )
            execution = session.run()
            baseline = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_peer_closed_crosswalk(
                    session,
                    execution,
                    crosswalk_path=CROSSWALK,
                )
            )
            mutated = stack.enter_context(
                snapshot_crosswalk_projection_b
                .project_stored_decision_as_infra(baseline)
            )
            rejection = (
                snapshot_crosswalk_projection_b
                .observe_crosswalk_misclassification(
                    baseline,
                    mutated,
                )
            )
        replacements = {
            "actual_rejection_code": "different",
            "baseline_projection_digest": "sha256:" + "0" * 64,
            "delta_count": 2,
            "mutated_projection_digest": "sha256:" + "1" * 64,
            "object_digest": "sha256:" + "2" * 64,
        }
        for field, replacement in replacements.items():
            with self.subTest(field=field):
                original = getattr(rejection, field)
                object.__setattr__(rejection, field, replacement)
                self.assertFalse(
                    snapshot_crosswalk_projection_b.is_privately_issued(
                        rejection
                    )
                )
                object.__setattr__(rejection, field, original)
                self.assertTrue(
                    snapshot_crosswalk_projection_b.is_privately_issued(
                        rejection
                    )
                )

    def test_observer_interfaces_and_source_are_expected_id_blind(
        self,
    ) -> None:
        self.assertEqual(
            tuple(
                inspect.signature(
                    snapshot_crosswalk_projection_b
                    .observe_crosswalk_misclassification
                ).parameters
            ),
            ("baseline", "mutated"),
        )
        source = inspect.getsource(snapshot_crosswalk_projection_b)
        for forbidden in (
            "mutation_id",
            "vector_id",
            "expected_rejection_code",
            "claimed_status",
        ):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
