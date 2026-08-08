from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tools.ghb_phase1b.adapter import AgentRequest, AgentRun
from tools.ghb_phase1b.g10_wiring import (
    build_g10_evaluation_factory,
    build_g10_projection_factory,
)
from tools.ghb_phase1b.projection import build_candidate_trial_projection
from tools.ghb_phase1b.schedule import build_screen_schedule


REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_ROOT = REPO_ROOT / "experiments" / "generic-harness-benchmark"
RUNNER_ROOT = BENCHMARK_ROOT / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))


def _o01_response() -> bytes:
    projection = build_candidate_trial_projection(
        BENCHMARK_ROOT,
        task_id="K-O01",
        arm="incumbent",
    )
    cases = []
    for case in projection.case_projections:
        payload = case.candidate_payload["case_input"]["payload"]
        values = payload["values"]
        normalized = sorted({value.strip().casefold() for value in values if value.strip()})
        cases.append({"result": {"observation": {"result": normalized}}})
    return json.dumps(
        {"protocol_version": "stage-d-candidate-output-v1", "cases": cases},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()


def _o01_trial():
    return next(
        item
        for item in build_screen_schedule(
            generation="ghb-calibration-v2-g10",
            tasks=(
                "K-O01",
                "K-O02",
                "K-O03",
                "K-O04",
                "K-C01",
                "K-C02",
                "K-C03",
                "K-C04",
            ),
            arms=("incumbent", "known_good", "known_bad", "no_op", "placebo"),
        )
        if item.task_id == "K-O01" and item.arm == "incumbent"
    )


class G10WiringTests(unittest.TestCase):
    def test_public_factories_reject_symlinked_source_roots_before_resolution(self) -> None:
        builders = (
            build_g10_projection_factory,
            build_g10_evaluation_factory,
        )
        with tempfile.TemporaryDirectory() as raw:
            raw_root = Path(raw)
            direct = raw_root / "benchmark-link"
            direct.symlink_to(BENCHMARK_ROOT, target_is_directory=True)
            ancestor = raw_root / "ancestor"
            ancestor.symlink_to(BENCHMARK_ROOT.parent, target_is_directory=True)
            inherited = ancestor / BENCHMARK_ROOT.name
            for builder in builders:
                for source in (direct, inherited):
                    with self.subTest(builder=builder.__name__, source=source), self.assertRaisesRegex(
                        ValueError, "^Benchmark runner import root is unavailable$"
                    ):
                        builder(source)

    def test_projection_factory_rejects_source_identity_replacement_before_projection(self) -> None:
        original_path = list(sys.path)
        saved_shared = {
            name: module
            for name, module in tuple(sys.modules.items())
            if name == "shared" or name.startswith("shared.")
        }
        try:
            for name in saved_shared:
                sys.modules.pop(name, None)
            with tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "benchmark"
                (root / "runner" / "shared").mkdir(parents=True)
                factory = build_g10_projection_factory(root)
                displaced = root.with_name("benchmark-old")
                os.rename(root, displaced)
                (root / "runner" / "shared").mkdir(parents=True)
                with mock.patch(
                    "tools.ghb_phase1b.g10_wiring.build_candidate_trial_projection"
                ) as projection, self.assertRaisesRegex(
                    ValueError, "^Benchmark runner source identity drifted$"
                ):
                    factory(SimpleNamespace(task_id="K-O01", arm="incumbent"), Path(raw))
                projection.assert_not_called()
        finally:
            sys.path[:] = original_path
            for name in tuple(sys.modules):
                if name == "shared" or name.startswith("shared."):
                    sys.modules.pop(name, None)
            sys.modules.update(saved_shared)

    def test_projection_factory_binds_the_frozen_runner_import_root(self) -> None:
        trial = _o01_trial()
        original_path = list(sys.path)
        saved_shared = {
            name: module
            for name, module in tuple(sys.modules.items())
            if name == "shared" or name.startswith("shared.")
        }
        try:
            sys.path[:] = [item for item in sys.path if item != str(RUNNER_ROOT)]
            for name in saved_shared:
                sys.modules.pop(name, None)
            payload = build_g10_projection_factory(BENCHMARK_ROOT)(
                trial, Path(tempfile.mkdtemp())
            )
            self.assertIn(b"stage-d-task-bundle-v1", payload)
        finally:
            sys.path[:] = original_path
            for name in tuple(sys.modules):
                if name == "shared" or name.startswith("shared."):
                    sys.modules.pop(name, None)
            sys.modules.update(saved_shared)

    def test_projection_factory_rebuilds_label_free_trial_bundle(self) -> None:
        trial = _o01_trial()
        factory = build_g10_projection_factory(BENCHMARK_ROOT)
        payload = factory(trial, Path(tempfile.mkdtemp()))
        self.assertIn(b"stage-d-task-bundle-v1", payload)
        self.assertNotIn(b"K-O01-positive", payload)
        self.assertNotIn(b"incumbent", payload)

    def test_projection_factory_never_projects_runtime_credentials_or_route_labels(self) -> None:
        trial = _o01_trial()
        payload = build_g10_projection_factory(BENCHMARK_ROOT)(
            trial, Path(tempfile.mkdtemp())
        )
        for forbidden in (
            b"credential_material",
            b"access_token",
            b"refresh_token",
            b"OPENAI_API_KEY",
            b"auth_metadata_digest",
            b"auth_route_contract_digest",
            b"/backend-api",
            b"chatgpt.com",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, payload)

    def test_evaluation_factory_runs_host_bundle_and_ignores_candidate_status(self) -> None:
        trial = _o01_trial()
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="incumbent",
        )
        with tempfile.TemporaryDirectory() as workspace_raw:
            request = AgentRequest(
                trial_id=trial.trial_id,
                workspace=Path(workspace_raw),
                prompt=projection.candidate_payload_bytes,
                timeout_seconds=1,
                environment={},
            )
            result = AgentRun(
                return_code=0,
                timed_out=False,
                stdout=_o01_response(),
                stderr=b"",
                wall_ms=1,
                token_usage=None,
                failure_domain=None,
            )
            with tempfile.TemporaryDirectory() as raw:
                evaluation = build_g10_evaluation_factory(BENCHMARK_ROOT)(
                    trial,
                    request,
                    result,
                    Path(raw),
                )
        self.assertEqual(evaluation.episode_judgment, "pass")
        self.assertTrue(evaluation.eligible)

    def test_evaluation_factory_malformed_candidate_is_inconclusive(self) -> None:
        trial = _o01_trial()
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="incumbent",
        )
        request = AgentRequest(
            trial_id=trial.trial_id,
            workspace=Path("/tmp/ghb-stage-d-test"),
            prompt=projection.candidate_payload_bytes,
            timeout_seconds=1,
            environment={},
        )
        result = AgentRun(0, False, b"not-json", b"", 1, None, None)
        with tempfile.TemporaryDirectory() as raw:
            evaluation = build_g10_evaluation_factory(BENCHMARK_ROOT)(
                trial,
                request,
                result,
                Path(raw),
            )
        self.assertEqual(evaluation.episode_judgment, "inconclusive")
        self.assertFalse(evaluation.eligible)

    def test_evaluation_factory_does_not_pass_infrastructure_failure(self) -> None:
        trial = _o01_trial()
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="incumbent",
        )
        request = AgentRequest(
            trial_id=trial.trial_id,
            workspace=Path("/tmp/ghb-stage-d-test"),
            prompt=projection.candidate_payload_bytes,
            timeout_seconds=1,
            environment={},
        )
        result = AgentRun(
            return_code=0,
            timed_out=False,
            stdout=_o01_response(),
            stderr=b"host broker failed after response capture",
            wall_ms=1,
            token_usage=None,
            failure_domain="infra",
        )
        with tempfile.TemporaryDirectory() as raw:
            evaluation = build_g10_evaluation_factory(BENCHMARK_ROOT)(
                trial,
                request,
                result,
                Path(raw),
            )
        self.assertEqual(evaluation.episode_judgment, "inconclusive")
        self.assertFalse(evaluation.eligible)

    def test_evaluation_factory_captures_host_workspace_snapshot(self) -> None:
        trial = _o01_trial()
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="incumbent",
        )
        with tempfile.TemporaryDirectory() as workspace_raw:
            workspace = Path(workspace_raw)
            (workspace / "agent-output.tmp").write_bytes(b"bounded")
            request = AgentRequest(
                trial_id=trial.trial_id,
                workspace=workspace,
                prompt=projection.candidate_payload_bytes,
                timeout_seconds=1,
                environment={},
            )
            result = AgentRun(
                return_code=0,
                timed_out=False,
                stdout=_o01_response(),
                stderr=b"",
                wall_ms=1,
                token_usage=None,
                failure_domain=None,
            )
            with tempfile.TemporaryDirectory() as raw:
                evaluation = build_g10_evaluation_factory(BENCHMARK_ROOT)(
                    trial,
                    request,
                    result,
                    Path(raw),
                )
                self.assertEqual(evaluation.workspace_snapshot["disposition"], "complete")
                self.assertEqual(evaluation.workspace_snapshot["entry_count"], 1)
                self.assertTrue((Path(raw) / "workspace-snapshot.json").is_file())


if __name__ == "__main__":
    unittest.main()
