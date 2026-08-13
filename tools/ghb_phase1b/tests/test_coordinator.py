from __future__ import annotations

import json
import hashlib
import inspect
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints
from unittest import mock

from tools.ghb_phase1b.adapter import (
    AgentRun,
    AuthorizedCommandAdapter,
    CommandAdapter,
    ZeroModelFakeAdapter,
)
from tools.ghb_phase1b.coordinator import (
    CoordinatorError,
    _DormantE4LockedAttempt,
    _run_dormant_e4_locked_phase,
    run_e4_downstream_candidate_v3,
    _recover_dormant_e4_locked_phase,
    TrialEvaluation,
    _adapter_boundary,
    _validate_screen_binding,
    _validate_transport_canary_report,
    _json_digest,
    run_formal,
    run_historical_e3_screen_locked_v1 as run_screen,
)
from tools.ghb_phase1b.execution_ledger import (
    create_execution_ledger,
    load_execution_ledger,
    open_execution_phase,
    reserve_attempt,
)
from tools.ghb_phase1b.trial_evidence import seal_trial_evidence_root
from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_packet_case
from tools.ghb_phase1b.live_boundary import LiveRunPermit
from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    E4PhasePermit,
    _TestCompletionAuthority,
)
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
    return {
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "trial_cap": 120,
    }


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
    def test_coordinator_revalidates_current_anchor_before_ledger_adapter_or_transport(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        public = getattr(coordinator_module, "reserve_e4_first_attempt", None)
        private = getattr(coordinator_module, "_reserve_e4_first_attempt_for_test", None)
        self.assertTrue(callable(public), "missing e4 coordinator reservation entry")
        self.assertTrue(callable(private), "missing private e4 coordinator test seam")
        expected = (
            "phase_permit",
            "lock_root",
            "ledger_root",
            "slot_id",
            "evidence_root_digest",
        )
        self.assertEqual(tuple(inspect.signature(public).parameters), expected)
        self.assertEqual(
            tuple(inspect.signature(private).parameters),
            expected + ("authority", "allow_test_seam"),
        )
        self.assertEqual(
            get_type_hints(public),
            {
                "phase_permit": object,
                "lock_root": Path,
                "ledger_root": Path,
                "slot_id": str,
                "evidence_root_digest": str,
                "return": dict[str, object],
            },
        )
        self.assertEqual(
            get_type_hints(private),
            {
                "phase_permit": object,
                "lock_root": Path,
                "ledger_root": Path,
                "slot_id": str,
                "evidence_root_digest": str,
                "authority": _TestCompletionAuthority,
                "allow_test_seam": object,
                "return": dict[str, object],
            },
        )
        for forbidden in (
            "fixed_root", "authority", "now_utc", "head", "digest", "verifier",
            "callback",
        ):
            with self.subTest(forbidden=forbidden), self.assertRaises(TypeError):
                public(
                    phase_permit=object(),
                    lock_root=Path("/invalid"),
                    ledger_root=Path("/invalid"),
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "a" * 64,
                    **{forbidden: object()},
                )
        with tempfile.TemporaryDirectory() as raw:
            fixed_root = Path(raw)
            fixed_root.chmod(0o700)
            authority_root = fixed_root / "authority"
            authority_root.mkdir(mode=0o700)
            fake = _TestCompletionAuthority(authority_root)
            permit = object.__new__(E4PhasePermit)
            effects = {
                "verify": 0, "reserve": 0, "adapter": 0, "process": 0,
                "network": 0, "model": 0,
            }

            def drift(**_values: object) -> object:
                effects["verify"] += 1
                raise AuthorityDeploymentError("ledger drift")

            def forbidden_reserve(**_values: object) -> object:
                effects["reserve"] += 1
                raise AssertionError("reserve ran after drift verifier")

            with mock.patch.object(
                coordinator_module,
                "_verify_current_e4_external_execution_anchor_for_test",
                side_effect=drift,
            ), mock.patch(
                "tools.ghb_phase1b.execution_ledger._reserve_first_e4_attempt_for_test",
                side_effect=forbidden_reserve,
            ):
                with self.assertRaises(CoordinatorError):
                    private(
                        phase_permit=permit,
                        lock_root=fixed_root,
                        ledger_root=fixed_root,
                        slot_id="slot-001",
                        evidence_root_digest="sha256:" + "a" * 64,
                        authority=fake,
                        allow_test_seam=True,
                    )
            self.assertEqual(
                effects,
                {
                    "verify": 1, "reserve": 0, "adapter": 0, "process": 0,
                    "network": 0, "model": 0,
                },
            )
        with mock.patch.object(
            coordinator_module, "configured_e4_fixed_root"
        ) as root_provider, mock.patch.object(
            coordinator_module, "verify_current_e4_external_execution_anchor"
        ) as verifier, mock.patch.object(
            coordinator_module, "reserve_first_e4_attempt"
        ) as reserve:
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                public(
                    phase_permit=object(),
                    lock_root=Path("/invalid"),
                    ledger_root=Path("/invalid"),
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "a" * 64,
                )
            root_provider.assert_not_called()
            verifier.assert_not_called()
            reserve.assert_not_called()

    def test_public_screen_selector_is_exact_e4_v3(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        self.assertIs(
            coordinator_module.run_screen,
            coordinator_module.run_historical_e3_screen_locked_v1,
        )

    def test_historical_screen_runner_rejects_non_e3_before_any_effect(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        invalid_cases = (
            ("e4", "ghb-stage-d-g10-gpt-5p6-sol-high-e4", False),
            ("missing", None, True),
            ("wrong-type", 3, False),
        )
        for name, generation, missing in invalid_cases:
            value = manifest()
            if missing:
                value.pop("experiment_generation")
            else:
                value["experiment_generation"] = generation
            adapter = fake_adapter()
            with self.subTest(case=name), tempfile.TemporaryDirectory() as raw, mock.patch.object(
                coordinator_module, "_adapter_boundary"
            ) as boundary, mock.patch.object(
                coordinator_module, "_run_schedule", return_value={}
            ) as schedule, mock.patch(
                "tools.ghb_phase1b.adapter.subprocess.Popen"
            ) as popen, mock.patch(
                "tools.ghb_phase1b.egress_guard.socket.socket"
            ) as socket_factory, mock.patch(
                "tools.ghb_phase1b.codex_bridge.run_codex_bridge"
            ) as provider:
                root = Path(raw)
                with self.assertRaisesRegex(
                    CoordinatorError,
                    "^historical Screen requires exact e3 generation$",
                ):
                    run_screen(manifest=value, adapter=adapter, output_root=root)
                self.assertEqual(boundary.call_count, 0)
                self.assertEqual(schedule.call_count, 0)
                self.assertEqual(adapter.calls, [])
                self.assertEqual(popen.call_count, 0)
                self.assertEqual(socket_factory.call_count, 0)
                self.assertEqual(provider.call_count, 0)
                self.assertFalse((root / "screen").exists())

        adapter = fake_adapter()
        expected = {"historical_e3": True}
        with tempfile.TemporaryDirectory() as raw, mock.patch.object(
            coordinator_module, "_adapter_boundary", return_value=None
        ) as boundary, mock.patch.object(
            coordinator_module, "_run_schedule", return_value=expected
        ) as schedule:
            result = run_screen(
                manifest=manifest(), adapter=adapter, output_root=Path(raw)
            )
        self.assertEqual(result, expected)
        self.assertEqual(boundary.call_count, 1)
        self.assertEqual(schedule.call_count, 1)

    def test_historical_screen_runner_remains_locked_when_public_runner_moves(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        historical = getattr(
            coordinator_module, "run_historical_e3_screen_locked_v1", None
        )
        self.assertTrue(callable(historical), "missing exact historical coordinator API")
        adapter = fake_adapter()
        with tempfile.TemporaryDirectory() as raw, mock.patch.object(
            coordinator_module,
            "run_screen",
            side_effect=AssertionError("historical runner called mutable public runner"),
        ):
            root = Path(raw)
            with self.assertRaises(CoordinatorError):
                historical(manifest=manifest(), adapter=adapter, output_root=root)
            self.assertEqual(adapter.calls, [])
            self.assertFalse((root / "screen").exists())

    def test_e4_first_reservation_public_entry_stays_locked_before_boundary(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        permit = object()
        root = Path("/tmp/e4-reservation-test-root")
        with mock.patch.object(
            coordinator_module,
            "validate_e4_first_reservation_permit",
        ) as boundary, mock.patch.object(
            coordinator_module,
            "reserve_first_e4_attempt",
        ) as reserve, mock.patch.object(
            coordinator_module,
            "reserve_attempt",
        ) as generic:
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                coordinator_module.reserve_e4_first_attempt(
                    phase_permit=permit,
                    lock_root=root,
                    ledger_root=root,
                    slot_id="slot-001",
                    evidence_root_digest="sha256:" + "a" * 64,
                )
        boundary.assert_not_called()
        reserve.assert_not_called()
        generic.assert_not_called()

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


class DormantE4LockedVerticalTests(unittest.TestCase):
    def setUp(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module, execution_ledger

        def reserve_for_dormant_test(**values):
            return execution_ledger._reserve_attempt_for_test(
                **values, allow_test_seam=True
            )

        patcher = mock.patch.object(
            coordinator_module, "reserve_attempt", side_effect=reserve_for_dormant_test
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _started_result(*, return_code: int = 0, stderr: bytes = b"") -> AgentRun:
        failed = return_code != 0
        return AgentRun(
            return_code=return_code,
            timed_out=False,
            stdout=b'{"stage_d_usage":{"input_tokens":1,"output_tokens":1}}\n',
            stderr=stderr,
            wall_ms=1,
            token_usage=2,
            failure_domain="provider" if failed else None,
            failure_stage="provider" if failed else None,
            failure_code="provider_failure" if failed else None,
            failure_summary_digest=("sha256:" + "9" * 64) if failed else None,
            failure_retryable=False if failed else None,
            invocation_started=True,
        )

    def test_dormant_attempt_rejects_semantically_contradictory_agent_runs(self) -> None:
        digest = "sha256:" + "9" * 64
        invalid = (
            AgentRun(
                0, True, b"ok", b"", 1, -1, "provider", "provider",
                "provider_failure", digest, False, invocation_started=True,
                stderr_overflow=True,
            ),
            AgentRun(
                0, False, b"ok", b"", 1, 2, "provider", "provider",
                "provider_failure", digest, False, invocation_started=True,
            ),
            AgentRun(
                None, False, b"unexpected", b"diagnostic", 1, 1, "infra",
                "pre-popen", "sandbox_setup_failed", digest, True,
                invocation_started=False,
            ),
            AgentRun(
                None, False, b"", b"diagnostic", 0, None, "infra",
                "pre-popen", "sandbox_setup_failed", None, True,
                invocation_started=False,
            ),
        )
        for result in invalid:
            with self.subTest(result=result), self.assertRaises(CoordinatorError):
                _DormantE4LockedAttempt("canonical-slot", result)

    def test_internal_screen_wires_40_unique_roots_receipts_and_ledger_ordinals(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        slots = tuple(slot["slot_id"] for slot in context["schedule"]["slots"])
        attempts = tuple(
            _DormantE4LockedAttempt(slot_id=slot, result=self._started_result())
            for slot in slots
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger_root = root / "ledger"
            evidence_root = root / "evidence"
            ledger_root.mkdir(mode=0o700)
            evidence_root.mkdir(mode=0o700)
            aggregate = run_e4_downstream_candidate_v3(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                ledger_root=ledger_root,
                generation_evidence_root=evidence_root,
                run_id="screen-run",
                attempts=attempts,
            )
            ledger = load_execution_ledger(
                root=ledger_root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase="screen",
            )
            roots = tuple(
                evidence_root.glob("screen/screen-run/[0-9][0-9][0-9]-*")
            )

            for expected_ordinal, record in enumerate(ledger["attempts"], 1):
                matching_roots = tuple(
                    evidence_root.glob(
                        f"screen/screen-run/{expected_ordinal:03d}-*"
                    )
                )
                self.assertEqual(len(matching_roots), 1)
                sealed = seal_trial_evidence_root(matching_roots[0])
                receipt = json.loads(
                    (matching_roots[0] / "egress/guard-receipt-v3.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(record["attempt_ordinal"], expected_ordinal)
                self.assertEqual(receipt["call_index"], expected_ordinal)
                self.assertEqual(receipt["ledger_attempt_ordinal"], expected_ordinal)
                self.assertEqual(
                    receipt["evidence_root_digest"], record["evidence_root_digest"]
                )
                self.assertEqual(sealed.root_digest, record["evidence_root_digest"])
                self.assertEqual(receipt["self_digest"], record["receipt_digest"])

        self.assertEqual(ledger["phase_state"], "closed")
        self.assertEqual(ledger["attempt_record_count"], 40)
        self.assertEqual(ledger["conservative_model_call_count"], 40)
        self.assertEqual(len(roots), 40)
        self.assertEqual(len({item["evidence_root_digest"] for item in ledger["attempts"]}), 40)
        self.assertEqual(
            [item["attempt_ordinal"] for item in ledger["attempts"]], list(range(1, 41))
        )
        self.assertEqual(aggregate["receipt_count"], 40)
        self.assertEqual(len(set(aggregate["receipt_digests"])), 40)
        self.assertEqual(aggregate["ledger_digest"], ledger["self_digest"])
        serialized = json.dumps(aggregate, sort_keys=True)
        self.assertNotIn("stdout", serialized)
        self.assertNotIn("stderr", serialized)
        self.assertNotIn("token", serialized)

    def test_internal_screen_retains_pre_popen_failure_and_one_replacement(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        slots = tuple(slot["slot_id"] for slot in context["schedule"]["slots"])
        pre_popen = AgentRun(
            None, False, b"", b"secret=must-not-enter-aggregate", 0, None, "infra",
            "pre-popen", "sandbox_setup_failed", "sha256:" + "8" * 64, True,
            invocation_started=False,
        )
        plans = [
            _DormantE4LockedAttempt(slot_id=slots[0], result=pre_popen),
            _DormantE4LockedAttempt(
                slot_id=slots[0], result=self._started_result(), replacement_of=1
            ),
        ]
        plans.extend(
            _DormantE4LockedAttempt(slot_id=slot, result=self._started_result())
            for slot in slots[1:]
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            aggregate = _run_dormant_e4_locked_phase(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                ledger_root=root / "ledger",
                generation_evidence_root=root / "evidence",
                run_id="replacement-run",
                attempts=tuple(plans),
            )
            ledger = load_execution_ledger(
                root=root / "ledger",
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase="screen",
            )
        self.assertEqual(ledger["attempt_record_count"], 41)
        self.assertEqual(ledger["conservative_model_call_count"], 40)
        self.assertEqual(ledger["attempts"][0]["outcome"], "infrastructure_failure")
        self.assertEqual(ledger["attempts"][1]["replacement_of"], 1)
        self.assertNotIn("must-not-enter", json.dumps(aggregate, sort_keys=True))

    def test_internal_screen_rejects_reversed_first_attempt_schedule(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        slots = tuple(context["ledger_header"]["schedule_slots"])
        attempts = tuple(
            _DormantE4LockedAttempt(slot, self._started_result())
            for slot in reversed(slots)
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with self.assertRaises(CoordinatorError):
                _run_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="reversed-run",
                    attempts=attempts,
                )

    def test_internal_screen_rejects_nonadjacent_replacement(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        slots = tuple(context["ledger_header"]["schedule_slots"])
        pre_popen = AgentRun(
            None, False, b"", b"", 0, None, "infra", "pre-popen",
            "sandbox_setup_failed", "sha256:" + "8" * 64, True,
            invocation_started=False,
        )
        attempts = (
            _DormantE4LockedAttempt(slots[0], pre_popen),
            _DormantE4LockedAttempt(slots[1], self._started_result()),
            _DormantE4LockedAttempt(
                slots[0], self._started_result(), replacement_of=1
            ),
            *tuple(
                _DormantE4LockedAttempt(slot, self._started_result())
                for slot in slots[2:]
            ),
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with self.assertRaises(CoordinatorError):
                _run_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="nonadjacent-replacement",
                    attempts=attempts,
                )

    def test_internal_harness_is_fail_closed_for_formal_and_not_idempotently_replayable(self) -> None:
        formal_packet, formal_context, formal_scope = _dormant_packet_case("formal")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with self.assertRaisesRegex(CoordinatorError, "^formal-disabled-this-round$"):
                _run_dormant_e4_locked_phase(
                    authorization_packet=formal_packet,
                    validation_context=formal_context,
                    expected_authorization_scope_digest=formal_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="formal-run",
                    attempts=(),
                )

            packet, context, expected_scope = _dormant_packet_case("canary")
            slot = context["ledger_header"]["schedule_slots"][0]
            kwargs = dict(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                ledger_root=root / "ledger",
                generation_evidence_root=root / "evidence",
                run_id="canary-run",
                attempts=(
                    _DormantE4LockedAttempt(slot_id=slot, result=self._started_result()),
                ),
            )
            _run_dormant_e4_locked_phase(**kwargs)
            with self.assertRaises(CoordinatorError):
                _run_dormant_e4_locked_phase(**kwargs)

    def test_internal_canary_maps_every_terminal_outcome_and_marks_before_adapter(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        packet, context, expected_scope = _dormant_packet_case("canary")
        slot = context["ledger_header"]["schedule_slots"][0]
        cases = (
            ("success", self._started_result(), "success", True),
            (
                "provider",
                self._started_result(return_code=1),
                "provider_failure",
                True,
            ),
            (
                "infra",
                AgentRun(
                    1, False, b"", b"", 1, None, "infra", "post-popen",
                    "sandbox_failure", "sha256:" + "7" * 64, False,
                    invocation_started=True,
                ),
                "infrastructure_failure",
                True,
            ),
            (
                "validation",
                AgentRun(
                    1, False, b"", b"", 1, None, "candidate", "parse",
                    "invalid_output", "sha256:" + "6" * 64, False,
                    invocation_started=True,
                ),
                "validation_failure",
                True,
            ),
            (
                "pre-popen",
                AgentRun(
                    None, False, b"", b"", 0, None, "infra", "pre-popen",
                    "sandbox_setup_failed", "sha256:" + "5" * 64, True,
                    invocation_started=False,
                ),
                "infrastructure_failure",
                False,
            ),
        )
        real_adapter = coordinator_module._run_dormant_e4_locked_adapter
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for label, result, expected_outcome, expected_started in cases:
                with self.subTest(label=label):
                    ledger_root = root / label / "ledger"
                    evidence_root = root / label / "evidence"
                    ledger_root.mkdir(parents=True, mode=0o700)
                    evidence_root.mkdir(parents=True, mode=0o700)

                    def assert_marked_before_adapter(*args: object, **kwargs: object) -> AgentRun:
                        state = load_execution_ledger(
                            root=ledger_root,
                            experiment_generation=str(packet["experiment_generation"]),
                            authorization_phase="canary",
                        )
                        self.assertIs(
                            state["attempts"][0]["invocation_started"],
                            True if expected_started else None,
                        )
                        return real_adapter(*args, **kwargs)

                    with mock.patch.object(
                        coordinator_module,
                        "_run_dormant_e4_locked_adapter",
                        side_effect=assert_marked_before_adapter,
                    ):
                        _run_dormant_e4_locked_phase(
                            authorization_packet=packet,
                            validation_context=context,
                            expected_authorization_scope_digest=expected_scope,
                            verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                            ledger_root=ledger_root,
                            generation_evidence_root=evidence_root,
                            run_id=f"{label}-run",
                            attempts=(_DormantE4LockedAttempt(slot, result),),
                        )
                    state = load_execution_ledger(
                        root=ledger_root,
                        experiment_generation=str(packet["experiment_generation"]),
                        authorization_phase="canary",
                    )
                    self.assertEqual(state["attempts"][0]["outcome"], expected_outcome)
                    self.assertEqual(
                        state["attempts"][0]["receipt_digest"] is not None,
                        expected_started,
                    )

    def test_internal_canary_binds_the_post_reservation_ledger_digest(self) -> None:
        from tools.ghb_phase1b import adapter as adapter_module
        from tools.ghb_phase1b import coordinator as coordinator_module
        from tools.ghb_phase1b import execution_ledger as execution_ledger_module

        packet, context, expected_scope = _dormant_packet_case("canary")
        slot = context["ledger_header"]["schedule_slots"][0]
        observed: list[str] = []
        loaded_snapshots: list[dict[str, object]] = []
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger_root = root / "ledger"
            evidence_root = root / "evidence"
            ledger_root.mkdir(mode=0o700)
            evidence_root.mkdir(mode=0o700)

            def observe_load(**values):
                state = execution_ledger_module.load_execution_ledger(**values)
                loaded_snapshots.append(state)
                return state

            def inspect_reserved_binding(request, *, result, auth_route_contract):
                binding = request.attempt_binding
                self.assertIsNotNone(binding)
                self.assertEqual(len(loaded_snapshots), 1)
                self.assertEqual(
                    binding.reserved_generation_phase_ledger_digest,
                    loaded_snapshots[0]["self_digest"],
                )
                observed.append(binding.reserved_generation_phase_ledger_digest)
                return adapter_module._run_dormant_e4_locked_adapter(
                    request,
                    result=result,
                    auth_route_contract=auth_route_contract,
                )

            with (
                mock.patch.object(
                    coordinator_module,
                    "load_execution_ledger",
                    side_effect=observe_load,
                ),
                mock.patch.object(
                    coordinator_module,
                    "_run_dormant_e4_locked_adapter",
                    side_effect=inspect_reserved_binding,
                ),
            ):
                _run_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(
                        2026, 8, 9, 0, 8, tzinfo=timezone.utc
                    ),
                    ledger_root=ledger_root,
                    generation_evidence_root=evidence_root,
                    run_id="reserved-digest",
                    attempts=(
                        _DormantE4LockedAttempt(slot, self._started_result()),
                    ),
                )

        self.assertEqual(len(observed), 1)

    def test_internal_harness_rejects_ledger_ordinal_drift_before_mark(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        packet, context, expected_scope = _dormant_packet_case("canary")
        slot = context["ledger_header"]["schedule_slots"][0]
        real_reserve = coordinator_module.reserve_attempt

        def drifted_reserve(**kwargs: object) -> dict[str, object]:
            reserved = real_reserve(**kwargs)
            drifted = dict(reserved)
            drifted["attempt_ordinal"] = int(reserved["attempt_ordinal"]) + 1
            return drifted

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with (
                mock.patch.object(
                    coordinator_module,
                    "reserve_attempt",
                    side_effect=drifted_reserve,
                ),
                mock.patch.object(
                    coordinator_module,
                    "mark_invocation_started",
                    side_effect=AssertionError("mark must not observe ordinal drift"),
                ),
                self.assertRaises(CoordinatorError),
            ):
                _run_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="ordinal-drift",
                    attempts=(
                        _DormantE4LockedAttempt(slot, self._started_result()),
                    ),
                )

    def test_internal_harness_rejects_committed_receipt_root_mapping_drift(self) -> None:
        from tools.ghb_phase1b import coordinator as coordinator_module

        packet, context, expected_scope = _dormant_packet_case("canary")
        slot = context["ledger_header"]["schedule_slots"][0]
        real_commit = coordinator_module.commit_attempt

        def drifted_commit(**kwargs: object) -> dict[str, object]:
            state = real_commit(**kwargs)
            state["attempts"][0]["receipt_digest"] = "sha256:" + "0" * 64
            return state

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with (
                mock.patch.object(
                    coordinator_module,
                    "commit_attempt",
                    side_effect=drifted_commit,
                ),
                self.assertRaises(CoordinatorError),
            ):
                _run_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="committed-mapping-drift",
                    attempts=(
                        _DormantE4LockedAttempt(slot, self._started_result()),
                    ),
                )

    def test_internal_harness_snapshots_packet_without_behavior_callbacks(self) -> None:
        class BehaviorPacket(dict[str, object]):
            def __init__(self, value: dict[str, object]) -> None:
                super().__init__(value)
                self.callback_count = 0

            def __getitem__(self, key: str) -> object:
                self.callback_count += 1
                raise RuntimeError("packet callback must not run")

        packet, context, expected_scope = _dormant_packet_case("canary")
        hostile = BehaviorPacket(packet)
        slot = context["ledger_header"]["schedule_slots"][0]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "ledger").mkdir(mode=0o700)
            (root / "evidence").mkdir(mode=0o700)
            with self.assertRaises(CoordinatorError):
                _run_dormant_e4_locked_phase(
                    authorization_packet=hostile,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root / "ledger",
                    generation_evidence_root=root / "evidence",
                    run_id="callback-free",
                    attempts=(
                        _DormantE4LockedAttempt(slot, self._started_result()),
                    ),
                )
        self.assertEqual(hostile.callback_count, 0)

    def test_internal_recovery_revalidates_packet_and_conservatively_closes_orphan(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        header = context["ledger_header"]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            create_execution_ledger(
                root=root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase="screen",
                schedule_slots=tuple(header["schedule_slots"]),
                schedule_digest=str(header["schedule_digest"]),
                permit_digest=str(packet["self_digest"]),
                generation_call_count_before_phase=1,
            )
            open_execution_phase(
                root=root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase="screen",
            )
            child = os.fork()
            if child == 0:
                try:
                    from tools.ghb_phase1b import execution_ledger
                    execution_ledger._reserve_attempt_for_test(
                        root=root,
                        experiment_generation=str(packet["experiment_generation"]),
                        authorization_phase="screen",
                        slot_id=header["schedule_slots"][0],
                        permit_digest=str(packet["self_digest"]),
                        evidence_root_digest="sha256:" + "7" * 64,
                        allow_test_seam=True,
                    )
                except BaseException:
                    os._exit(2)
                os._exit(0)
            _pid, status = os.waitpid(child, 0)
            self.assertEqual(os.WEXITSTATUS(status), 0)
            recovered = _recover_dormant_e4_locked_phase(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                ledger_root=root,
            )
            state = load_execution_ledger(
                root=root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase="screen",
            )
            with self.assertRaises(CoordinatorError):
                _recover_dormant_e4_locked_phase(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
                    ledger_root=root,
                )
        self.assertEqual(recovered["recovered_attempt_ordinals"], [1])
        self.assertEqual(recovered["conservative_model_call_count"], 1)
        self.assertEqual(state["attempts"][0]["outcome"], "crash_orphan_failure")


if __name__ == "__main__":
    unittest.main()
