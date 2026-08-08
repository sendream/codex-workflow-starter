from __future__ import annotations

import json
import hashlib
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b.adapter import (
    AgentRun,
    AuthorizedCommandAdapter,
    CommandAdapter,
    ZeroModelFakeAdapter,
)
from tools.ghb_phase1b.coordinator import (
    CoordinatorError,
    TrialEvaluation,
    _adapter_boundary,
    _validate_screen_binding,
    _validate_transport_canary_report,
    _json_digest,
    run_formal,
    run_screen,
)
from tools.ghb_phase1b.live_boundary import LiveRunPermit
from tools.ghb_phase1b.schedule import DEFAULT_ARMS, DEFAULT_TASKS, build_screen_schedule
from tools.ghb_phase1b.transport_canary import TransportCanaryResult
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError


class FakeRun:
    return_code = 0
    timed_out = False
    stdout = b'{"stage_d_usage":{"input_tokens":1,"output_tokens":1}}\n'
    stderr = b""
    wall_ms = 1
    token_usage = 2
    failure_domain = None


def fake_adapter(result: AgentRun | None = None) -> ZeroModelFakeAdapter:
    return ZeroModelFakeAdapter(
        result
        or AgentRun(
            return_code=FakeRun.return_code,
            timed_out=FakeRun.timed_out,
            stdout=FakeRun.stdout,
            stderr=FakeRun.stderr,
            wall_ms=FakeRun.wall_ms,
            token_usage=FakeRun.token_usage,
            failure_domain=FakeRun.failure_domain,
        )
    )


def manifest() -> dict[str, object]:
    return {"suite_generation": "ghb-calibration-v2-g10", "trial_cap": 120}


def projection(_trial: object, _workspace: Path) -> bytes:
    return b'{"protocol_version":"test"}'


def evaluate(_trial: object, _request: object, result: FakeRun, _root: Path) -> TrialEvaluation:
    passed = result.failure_domain is None and result.return_code == 0
    return TrialEvaluation(
        task_outcome="pass" if passed else "fail",
        control_outcome="not_applicable",
        episode_judgment="pass" if passed else "fail",
        eligible=passed,
    )


def authorized_adapter() -> tuple[AuthorizedCommandAdapter, LiveRunPermit]:
    permit = object.__new__(LiveRunPermit)
    registry_dir = Path(tempfile.gettempdir()) / "ghb-test-nonce-registry"
    registry_dir.mkdir(mode=0o700, exist_ok=True)
    registry_dir.chmod(0o700)
    boundary = {
        "approved_argv": ("/usr/bin/true",),
        "authorization_id": "approval",
        "authorization_phase": "screen",
        "authorization_valid_from_utc": (datetime.now(timezone.utc) - timedelta(minutes=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "authorization_expires_at_utc": (datetime.now(timezone.utc) + timedelta(hours=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "single_use_nonce": "nonce-coordinator-" + uuid.uuid4().hex,
        "replay_registry_path": str(registry_dir / ("coord-" + uuid.uuid4().hex + ".used")),
        "implementation_commit": "0" * 40,
        "runtime_commit": "0" * 40,
        "stage_d_source_digest": "sha256:" + "c" * 64,
    }
    immutable = MappingProxyType(boundary)
    object.__setattr__(permit, "boundary", immutable)
    object.__setattr__(permit, "boundary_digest", _json_digest(dict(immutable)))
    object.__setattr__(permit, "manifest_digest", "sha256:" + "b" * 64)
    object.__setattr__(permit, "source_commit", "0" * 40)
    object.__setattr__(permit, "stage_d_source_digest", "sha256:" + "c" * 64)
    object.__setattr__(permit, "preflight_digest", "sha256:" + "d" * 64)
    delegate = CommandAdapter(
        ("/usr/bin/true",),
        allowed_environment=frozenset(),
        max_stdout_bytes=32,
        max_stderr_bytes=32,
        sandboxed=True,
    )
    return AuthorizedCommandAdapter(delegate, permit), permit


class CoordinatorTests(unittest.TestCase):
    @mock.patch("tools.ghb_phase1b.coordinator.assert_benchmark_tree_unchanged")
    @mock.patch("tools.ghb_phase1b.coordinator.stage_d_source_digest")
    def test_authorized_boundary_rechecks_stage_d_source_digest(
        self, stage_digest: mock.Mock, _tree_check: mock.Mock
    ) -> None:
        adapter, permit = authorized_adapter()
        stage_digest.return_value = permit.stage_d_source_digest
        self.assertIsNotNone(_adapter_boundary(adapter, permit, source_root=Path.cwd()))
        stage_digest.return_value = "sha256:" + "e" * 64
        with self.assertRaises(CoordinatorError):
            _adapter_boundary(adapter, permit, source_root=Path.cwd())

    def test_placeholder_projection_is_rejected_before_any_call(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            with self.assertRaises(CoordinatorError):
                run_screen(manifest=manifest(), adapter=adapter, output_root=root)
            self.assertEqual(adapter.calls, [])
            self.assertFalse((root / "screen").exists())

    def test_authorized_screen_requires_transport_canary_report(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter, permit = authorized_adapter()
            with mock.patch(
                "tools.ghb_phase1b.coordinator._validate_transport_canary_report"
            ) as canary_spy, self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                run_screen(
                    manifest=manifest(),
                    adapter=adapter,
                    output_root=root,
                    live_permit=permit,
                    source_root=Path.cwd(),
                    projection_factory=projection,
                    evaluation_factory=evaluate,
                )
            canary_spy.assert_not_called()
            self.assertFalse((root / "screen").exists())

    def test_forged_passed_canary_mapping_is_rejected(self) -> None:
        adapter, permit = authorized_adapter()
        with self.assertRaises(CoordinatorError):
            _validate_transport_canary_report(
                {"passed": True, "model_call_count": 1},
                manifest=manifest(),
                permit=permit,
            )

    def test_screen_canary_can_be_loaded_from_persisted_receipt_path(self) -> None:
        manifest_value = {
            "suite_generation": "ghb-calibration-v2-g10",
            "experiment_generation": "ghb-stage-d-g10-persisted-receipt-e1",
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
        }
        _adapter, permit = authorized_adapter()
        report = TransportCanaryResult(
            experiment_generation=str(manifest_value["experiment_generation"]),
            authorization_id="canary-approval",
            model="gpt-5.6-sol",
            reasoning_effort="high",
            manifest_digest=_json_digest(manifest_value),
            boundary_digest="sha256:" + "d" * 64,
            prompt_digest="sha256:" + "1" * 64,
            passed=True,
            attempt_count=1,
            model_call_count=1,
            return_code=0,
            failure_stage=None,
            failure_code=None,
            output_digest="sha256:" + "2" * 64,
            report_digest="sha256:" + "3" * 64,
            failure_summary_digest=None,
            authorization_phase="canary",
            single_use_nonce="",
        )
        boundary = dict(permit.boundary)
        boundary.update(
            {
                "experiment_generation": manifest_value["experiment_generation"],
                "model": manifest_value["model"],
                "reasoning_effort": manifest_value["reasoning_effort"],
                "predecessor_receipt_digest": report.report_digest,
            }
        )
        object.__setattr__(permit, "boundary", MappingProxyType(boundary))
        object.__setattr__(permit, "manifest_digest", report.manifest_digest)
        object.__setattr__(permit, "boundary_digest", _json_digest(boundary))
        with mock.patch(
            "tools.ghb_phase1b.coordinator.load_transport_canary_receipt",
            return_value=report,
        ), mock.patch(
            "tools.ghb_phase1b.coordinator.is_issued_transport_canary_receipt",
            return_value=True,
        ), mock.patch("tools.ghb_phase1b.coordinator.consume_transport_canary_receipt"):
            _validate_transport_canary_report(
                Path("/tmp/persisted-canary-receipt.json"),
                manifest=manifest_value,
                permit=permit,
            )

    def test_screen_canary_receipt_boundary_is_not_screen_permit_boundary(self) -> None:
        manifest_value = {
            "suite_generation": "ghb-calibration-v2-g10",
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
        }
        _adapter, permit = authorized_adapter()
        boundary = dict(permit.boundary)
        boundary.update(
            {
                "authorization_phase": "screen",
                "experiment_generation": manifest_value["experiment_generation"],
                "model": manifest_value["model"],
                "reasoning_effort": manifest_value["reasoning_effort"],
            }
        )
        canary_boundary_digest = "sha256:" + "d" * 64
        report = TransportCanaryResult(
            experiment_generation=str(manifest_value["experiment_generation"]),
            authorization_id="canary-approval",
            model="gpt-5.6-sol",
            reasoning_effort="high",
            manifest_digest=_json_digest(manifest_value),
            boundary_digest=canary_boundary_digest,
            prompt_digest="sha256:" + "1" * 64,
            passed=True,
            attempt_count=1,
            model_call_count=1,
            return_code=0,
            failure_stage=None,
            failure_code=None,
            output_digest="sha256:" + "2" * 64,
            report_digest="sha256:" + "3" * 64,
            failure_summary_digest=None,
            authorization_phase="canary",
            single_use_nonce="nonce-stage-d-canary-1234",
        )
        boundary["predecessor_receipt_digest"] = report.report_digest
        object.__setattr__(permit, "boundary", MappingProxyType(boundary))
        object.__setattr__(permit, "manifest_digest", report.manifest_digest)
        object.__setattr__(permit, "boundary_digest", _json_digest(boundary))
        with mock.patch(
            "tools.ghb_phase1b.coordinator.is_issued_transport_canary_receipt",
            return_value=True,
        ), mock.patch("tools.ghb_phase1b.coordinator.consume_transport_canary_receipt"):
            _validate_transport_canary_report(
                report,
                manifest=manifest_value,
                permit=permit,
            )

    def test_missing_evaluator_is_rejected_before_any_call(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            with self.assertRaises(CoordinatorError):
                run_screen(
                    manifest=manifest(),
                    adapter=adapter,
                    output_root=root,
                    projection_factory=projection,
                )
            self.assertEqual(adapter.calls, [])
            self.assertFalse((root / "screen").exists())

    def test_live_boundary_is_rechecked_before_each_trial(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            with mock.patch(
                "tools.ghb_phase1b.coordinator._adapter_boundary",
                side_effect=[None, None, None, CoordinatorError("source drift")],
            ) as boundary:
                with self.assertRaises(CoordinatorError):
                    run_screen(
                        manifest=manifest(),
                        adapter=adapter,
                        output_root=root,
                        projection_factory=projection,
                        evaluation_factory=evaluate,
                    )
            self.assertEqual(len(adapter.calls), 1)
            self.assertEqual(boundary.call_count, 4)

    def test_real_command_adapter_requires_live_permit_before_any_output(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = CommandAdapter(
                ("/usr/bin/true",),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            with self.assertRaises(CoordinatorError):
                run_screen(
                    manifest=manifest(),
                    adapter=adapter,
                    output_root=root,
                    projection_factory=projection,
                    evaluation_factory=evaluate,
                )
            self.assertFalse((root / "screen").exists())

    def test_delegating_live_adapter_requires_explicit_fake_seam_or_permit(self) -> None:
        class Wrapper:
            def __init__(self) -> None:
                self.delegate = CommandAdapter(
                    ("/usr/bin/true",),
                    allowed_environment=frozenset(),
                    max_stdout_bytes=32,
                    max_stderr_bytes=32,
                )

            def run(self, request: object) -> object:
                return self.delegate.run(request)  # pragma: no cover - must not run

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            with self.assertRaises(CoordinatorError):
                run_screen(
                    manifest=manifest(),
                    adapter=Wrapper(),
                    output_root=root,
                    projection_factory=projection,
                    evaluation_factory=evaluate,
                )
            self.assertFalse((root / "screen").exists())

    def test_formal_is_disabled_before_screen_validation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            with self.assertRaisesRegex(
                CoordinatorError, "^formal-disabled-this-round$"
            ):
                run_formal(
                    manifest=manifest(),
                    adapter=adapter,
                    output_root=root,
                    projection_factory=projection,
                    evaluation_factory=evaluate,
                )
            self.assertEqual(adapter.calls, [])

    def test_screen_writes_40_records_and_formal_remains_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            screen = run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            self.assertTrue(screen["screen_passed"])
            self.assertEqual(screen["trial_count"], 40)
            self.assertEqual(len(adapter.calls), 40)
            with self.assertRaisesRegex(
                CoordinatorError, "^formal-disabled-this-round$"
            ):
                run_formal(
                    manifest=manifest(),
                    adapter=adapter,
                    output_root=root,
                    projection_factory=projection,
                    evaluation_factory=evaluate,
                )
            self.assertEqual(len(adapter.calls), 40)
            self.assertTrue((root / "screen" / "ledger.jsonl").is_file())
            self.assertFalse((root / "formal").exists())
            first_record = json.loads(
                (root / "screen" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
            self.assertEqual(
                first_record["candidate_input_digest"],
                "sha256:1d2ebf2991d43fc11bf614c2d3b9dc27e40c823e49e9e29bb770de4d2f6dc218",
            )

    def test_formal_rejects_manifest_drift_from_screen_report(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            changed = manifest()
            changed["model_digest"] = "sha256:" + "a" * 64
            with self.assertRaises(CoordinatorError):
                _validate_screen_binding(
                    output_root=root,
                    manifest=changed,
                    expected_schedule=build_screen_schedule(
                        generation=str(changed["suite_generation"]),
                        tasks=DEFAULT_TASKS,
                        arms=DEFAULT_ARMS,
                    ),
                    binding=None,
                )
            self.assertEqual(len(adapter.calls), 40)

    def test_formal_rejects_tampered_screen_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            ledger = root / "screen" / "ledger.jsonl"
            lines = ledger.read_text(encoding="utf-8").splitlines()
            ledger.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
            with self.assertRaises(CoordinatorError):
                _validate_screen_binding(
                    output_root=root,
                    manifest=manifest(),
                    expected_schedule=build_screen_schedule(
                        generation="ghb-calibration-v2-g10",
                        tasks=DEFAULT_TASKS,
                        arms=DEFAULT_ARMS,
                    ),
                    binding=None,
                )
            self.assertEqual(len(adapter.calls), 40)

    def test_formal_recomputes_screen_pass_from_ledger_records(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter()
            run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            ledger = root / "screen" / "ledger.jsonl"
            records = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
            records[0]["outcome"] = "fail"
            ledger.write_text(
                "".join(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n" for record in records),
                encoding="utf-8",
            )
            report = json.loads((root / "screen" / "report.json").read_text(encoding="utf-8"))
            report["records_digest"] = "sha256:" + hashlib.sha256(ledger.read_bytes()).hexdigest()
            (root / "screen" / "report.json").write_text(
                json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(CoordinatorError):
                _validate_screen_binding(
                    output_root=root,
                    manifest=manifest(),
                    expected_schedule=build_screen_schedule(
                        generation="ghb-calibration-v2-g10",
                        tasks=DEFAULT_TASKS,
                        arms=DEFAULT_ARMS,
                    ),
                    binding=None,
                )
            self.assertEqual(len(adapter.calls), 40)

    def test_screen_failure_is_retained_and_blocks_formal(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = fake_adapter(
                AgentRun(
                    return_code=1,
                    timed_out=False,
                    stdout=FakeRun.stdout,
                    stderr=FakeRun.stderr,
                    wall_ms=FakeRun.wall_ms,
                    token_usage=None,
                    failure_domain="candidate",
                )
            )
            screen = run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            self.assertFalse(screen["screen_passed"])
            self.assertTrue((root / "screen" / "report.json").is_file())
            with self.assertRaises(CoordinatorError):
                _validate_screen_binding(
                    output_root=root,
                    manifest=manifest(),
                    expected_schedule=build_screen_schedule(
                        generation="ghb-calibration-v2-g10",
                        tasks=DEFAULT_TASKS,
                        arms=DEFAULT_ARMS,
                    ),
                    binding=None,
                )
            self.assertEqual(len(adapter.calls), 40)

    def test_ledger_retains_typed_failure_without_raw_stderr(self) -> None:
        raw = b"model gpt-5.6-sol is not available; secret=hidden"
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            adapter = fake_adapter(
                AgentRun(
                    return_code=2,
                    timed_out=False,
                    stdout=b"",
                    stderr=raw,
                    wall_ms=1,
                    token_usage=None,
                    failure_domain="candidate",
                    failure_stage="model_route",
                    failure_code="model_unavailable",
                    failure_summary_digest="sha256:" + "a" * 64,
                    failure_retryable=False,
                )
            )
            run_screen(
                manifest=manifest(),
                adapter=adapter,
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate,
            )
            first = json.loads(
                (root / "screen" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
        self.assertEqual(first["failure_stage"], "model_route")
        self.assertEqual(first["failure_code"], "model_unavailable")
        self.assertFalse(first["failure_retryable"])
        self.assertNotIn("secret=hidden", json.dumps(first))

    def test_trial_ledger_retains_host_workspace_snapshot_metadata(self) -> None:
        def evaluate_with_snapshot(
            _trial: object,
            _request: object,
            _result: FakeRun,
            _root: Path,
        ) -> TrialEvaluation:
            return TrialEvaluation(
                task_outcome="pass",
                control_outcome="not_applicable",
                episode_judgment="pass",
                eligible=True,
                workspace_snapshot={
                    "snapshot_digest": "sha256:" + "d" * 64,
                    "disposition": "complete",
                    "entry_count": 0,
                    "total_bytes": 0,
                },
            )

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            run_screen(
                manifest=manifest(),
                adapter=fake_adapter(),
                output_root=root,
                projection_factory=projection,
                evaluation_factory=evaluate_with_snapshot,
            )
            record = json.loads(
                (root / "screen" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
        self.assertEqual(record["workspace_snapshot_digest"], "sha256:" + "d" * 64)
        self.assertEqual(record["workspace_snapshot_disposition"], "complete")


if __name__ == "__main__":
    unittest.main()
