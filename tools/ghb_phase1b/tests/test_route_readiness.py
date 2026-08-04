from __future__ import annotations

import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.route_readiness import (
    check_route_readiness,
    write_readiness_report,
)
from tools.ghb_phase1b.sandbox_runtime import sandbox_available


def _argv(model: str = "gpt-5.6-sol", effort: str = "high") -> list[str]:
    return [
        "/usr/bin/python3",
        "/repo/tools/ghb_phase1b/codex_bridge.py",
        "--codex-executable",
        "/opt/codex",
        "--codex-home",
        "/opt/codex-home",
        "--codex-binary-digest",
        "sha256:" + "a" * 64,
        "--codex-home-digest",
        "sha256:" + "b" * 64,
        "--model",
        model,
        "--reasoning-effort",
        effort,
        "--timeout-seconds",
        "600",
    ]


class RouteReadinessTests(unittest.TestCase):
    def _runtime(self) -> tuple[Path, Path, Path]:
        root = Path(tempfile.mkdtemp(prefix="ghb-route-readiness-test-"))
        executable = root / "codex"
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        home = root / "codex-home"
        home.mkdir()
        workspace = root / "workspace"
        workspace.mkdir()
        return executable, home, workspace

    @unittest.skipUnless(sandbox_available(), "bubblewrap is required")
    def test_valid_sol_high_route_passes_without_model_call(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            approved_argv=_argv(),
            workspace=workspace,
        )
        self.assertTrue(result.passed)
        self.assertEqual(result.failure_code, None)
        self.assertEqual(result.model_call_count, 0)
        self.assertTrue(result.checks["sandbox_contract"])
        self.assertTrue(result.checks["configuration"])
        self.assertTrue(result.checks["node_runtime"])

    def test_missing_runtime_or_invalid_route_fails_closed(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=workspace / "missing",
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            approved_argv=_argv(),
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "executable_missing")
        self.assertEqual(result.model_call_count, 0)
        invalid = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="latest",
            reasoning_effort="xhigh",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            approved_argv=_argv(model="latest", effort="xhigh"),
            workspace=workspace,
        )
        self.assertFalse(invalid.passed)
        self.assertEqual(invalid.failure_code, "route_invalid")
        legacy = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-terra",
            reasoning_effort="xhigh",
            experiment_generation="ghb-stage-d-g10-terra-xhigh-legacy",
            approved_argv=_argv(model="gpt-5.6-terra", effort="xhigh"),
            workspace=workspace,
        )
        self.assertFalse(legacy.passed)
        self.assertEqual(legacy.failure_code, "generation_invalid")

    def test_argv_route_drift_and_sandbox_unavailability_are_reported(self) -> None:
        executable, home, workspace = self._runtime()
        drift = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            approved_argv=_argv(model="gpt-5.6-sol", effort="xhigh"),
            workspace=workspace,
        )
        self.assertFalse(drift.passed)
        self.assertEqual(drift.failure_code, "argv_route_mismatch")

    def test_digest_failure_has_a_closed_failure_code(self) -> None:
        executable, home, workspace = self._runtime()
        with mock.patch(
            "tools.ghb_phase1b.route_readiness.digest_codex_binary",
            side_effect=OSError("unavailable"),
        ):
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
                approved_argv=_argv(),
                workspace=workspace,
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "binary_digest_unavailable")

    def test_report_is_canonical_and_dedicated(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            approved_argv=_argv(),
            workspace=workspace,
        )
        report_path = write_readiness_report(workspace / "readiness", result)
        value = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(value["record_type"], "stage-d-route-readiness-v1")
        self.assertEqual(value["model_call_count"], 0)
        self.assertFalse((workspace / "screen").exists())


if __name__ == "__main__":
    unittest.main()
