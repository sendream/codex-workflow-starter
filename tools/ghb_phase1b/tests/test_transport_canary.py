from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b.adapter import AgentRun, AuthorizedCommandAdapter, CommandAdapter
from tools.ghb_phase1b.coordinator import _json_digest
from tools.ghb_phase1b.live_boundary import LiveRunPermit
from tools.ghb_phase1b.transport_canary import (
    build_transport_canary_prompt,
    run_transport_canary,
)


GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"


def _candidate() -> bytes:
    return json.dumps(
        {
            "protocol_version": "stage-d-candidate-output-v1",
            "cases": [
                {"result": {"ack": "transport-only"}}
                for _ in range(4)
            ],
        },
        separators=(",", ":"),
    ).encode("utf-8")


def _permit(generation: str = GENERATION) -> LiveRunPermit:
    permit = object.__new__(LiveRunPermit)
    boundary = MappingProxyType(
        {
            "approved_argv": ("/usr/bin/true",),
            "authorization_id": "canary-approval",
            "experiment_generation": generation,
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "implementation_commit": "0" * 40,
            "stage_d_source_digest": "sha256:" + "c" * 64,
        }
    )
    object.__setattr__(permit, "boundary", boundary)
    object.__setattr__(permit, "boundary_digest", _json_digest(dict(boundary)))
    object.__setattr__(permit, "manifest_digest", "sha256:" + "b" * 64)
    object.__setattr__(permit, "source_commit", "0" * 40)
    object.__setattr__(permit, "stage_d_source_digest", "sha256:" + "c" * 64)
    object.__setattr__(permit, "preflight_digest", "sha256:" + "d" * 64)
    return permit


def _adapter(permit: LiveRunPermit) -> AuthorizedCommandAdapter:
    return AuthorizedCommandAdapter(
        CommandAdapter(
            ("/usr/bin/true",),
            allowed_environment=frozenset(),
            max_stdout_bytes=64 * 1024,
            max_stderr_bytes=64 * 1024,
            sandboxed=True,
        ),
        permit,
    )


class TransportCanaryTests(unittest.TestCase):
    def test_prompt_is_four_case_rpc_without_benchmark_labels(self) -> None:
        value = json.loads(build_transport_canary_prompt(generation=GENERATION))
        self.assertEqual(value["protocol_version"], "stage-d-task-bundle-v1")
        self.assertEqual(len(value["cases"]), 4)
        self.assertTrue(all(case["channel_mode"] == "rpc" for case in value["cases"]))
        payload = json.dumps(value, sort_keys=True)
        self.assertNotIn("known_good", payload)
        self.assertNotIn("known_bad", payload)
        self.assertNotIn("arm", payload)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_success_writes_only_dedicated_canary_report(self, run: mock.Mock) -> None:
        run.return_value = AgentRun(0, False, _candidate(), b"", 3, None, None)
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root, experiment_generation=GENERATION
            )
            self.assertTrue(result.passed)
            self.assertEqual(result.model_call_count, 1)
            self.assertTrue((root / "canary-report.json").is_file())
            self.assertFalse((root / "screen").exists())
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["record_type"], "stage-d-transport-canary-v1")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_malformed_output_is_a_redacted_candidate_failure(self, run: mock.Mock) -> None:
        run.return_value = AgentRun(2, False, b"not-json", b"secret=hidden", 3, None, "candidate")
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary", experiment_generation=GENERATION
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_stage, "candidate_output")
        self.assertNotEqual(result.failure_code, None)

    def test_stale_generation_or_wrong_permit_fails_before_root_creation(self) -> None:
        permit = _permit()
        adapter = _adapter(permit)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=adapter, permit=permit, root=root,
                    experiment_generation="ghb-stage-d-g10-other-e1",
                )
            self.assertFalse(root.exists())
            other = _permit()
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=adapter, permit=other, root=root, experiment_generation=GENERATION
                )
            self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
