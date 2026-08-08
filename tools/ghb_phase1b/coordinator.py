"""Zero-model-testable Stage D Screen/Formal coordinator."""

from __future__ import annotations

import json
import hashlib
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Protocol

from .adapter import (
    AgentRequest,
    AgentRun,
    AuthorizedCommandAdapter,
    CommandAdapter,
    ZeroModelFakeAdapter,
)
from .evidence import append_record, write_report
from .live_boundary import LiveRunPermit, authorize_live_run
from .frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    stage_d_source_digest,
)
from .schedule import DEFAULT_ARMS, DEFAULT_TASKS, TrialSpec, build_formal_schedule, build_screen_schedule
from .transport_canary import (
    TransportCanaryResult,
    consume_transport_canary_receipt,
    is_issued_transport_canary_receipt,
    load_transport_canary_receipt,
)
from .manifest import ManifestError, validate_manifest
from .external_execution_lock import assert_generation_execution_allowed


class CoordinatorError(ValueError):
    """Stage D execution cannot continue under the frozen contract."""


@dataclass(frozen=True, slots=True)
class TrialEvaluation:
    """Host/Oracle-derived outcome; never inferred from process exit alone."""

    task_outcome: str
    control_outcome: str
    episode_judgment: str
    eligible: bool
    workspace_snapshot: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if any(
            not isinstance(value, str) or not value
            for value in (
                self.task_outcome,
                self.control_outcome,
                self.episode_judgment,
            )
        ):
            raise CoordinatorError("TrialEvaluation statuses must be non-empty text")
        if self.episode_judgment not in {"pass", "fail", "inconclusive"}:
            raise CoordinatorError("TrialEvaluation episode_judgment is invalid")
        if type(self.eligible) is not bool:
            raise CoordinatorError("TrialEvaluation eligible must be boolean")
        if self.workspace_snapshot is None:
            return
        if not isinstance(self.workspace_snapshot, Mapping):
            raise CoordinatorError("workspace_snapshot must be a mapping")
        required = {
            "snapshot_digest",
            "disposition",
            "entry_count",
            "total_bytes",
        }
        if not required.issubset(self.workspace_snapshot):
            raise CoordinatorError("workspace_snapshot metadata is incomplete")
        digest = self.workspace_snapshot["snapshot_digest"]
        if (
            not isinstance(digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None
        ):
            raise CoordinatorError("workspace_snapshot digest is invalid")
        if self.workspace_snapshot["disposition"] not in {
            "complete",
            "missing",
            "unsafe",
            "truncated",
        }:
            raise CoordinatorError("workspace_snapshot disposition is invalid")
        for key in ("entry_count", "total_bytes"):
            value = self.workspace_snapshot[key]
            if type(value) is not int or value < 0:
                raise CoordinatorError(f"workspace_snapshot {key} is invalid")


class _Adapter(Protocol):
    def run(self, request: AgentRequest) -> AgentRun: ...


_ProjectionFactory = Callable[[TrialSpec, Path], bytes]
_EvaluationFactory = Callable[[TrialSpec, AgentRequest, AgentRun, Path], TrialEvaluation]


def _validate_manifest(manifest: Mapping[str, object]) -> None:
    if manifest.get("suite_generation") != "ghb-calibration-v2-g10":
        raise CoordinatorError("coordinator requires g10")
    if manifest.get("trial_cap") != 120:
        raise CoordinatorError("coordinator requires trial_cap=120")


def _validate_transport_canary_report(
    report: object,
    *,
    manifest: Mapping[str, object],
    permit: LiveRunPermit,
) -> None:
    """Require one passed, route- and permit-bound canary before live Screen."""

    if isinstance(report, (str, Path)):
        try:
            report = load_transport_canary_receipt(Path(report))
        except (OSError, TypeError, ValueError) as error:
            raise CoordinatorError("persisted transport canary receipt is invalid") from error
    if type(report) is not TransportCanaryResult or not is_issued_transport_canary_receipt(report):
        raise CoordinatorError("live Screen requires a runner-issued transport canary receipt")
    assert isinstance(report, TransportCanaryResult)
    if (
        report.authorization_phase != "canary"
        or report.passed is not True
        or report.model_call_count != 1
        or report.return_code != 0
        or report.failure_stage is not None
        or report.failure_code is not None
        or report.failure_summary_digest is not None
    ):
        raise CoordinatorError("transport canary did not pass")
    if report.experiment_generation != manifest.get("experiment_generation"):
        raise CoordinatorError("transport canary generation drifted")
    if report.experiment_generation != permit.boundary.get("experiment_generation"):
        raise CoordinatorError("transport canary permit generation drifted")
    if report.report_digest != permit.boundary.get("predecessor_receipt_digest"):
        raise CoordinatorError("transport canary receipt is not bound to this Screen authorization")
    if report.model != manifest.get("model") or report.model != permit.boundary.get("model"):
        raise CoordinatorError("transport canary model route drifted")
    if report.reasoning_effort != manifest.get("reasoning_effort") or report.reasoning_effort != permit.boundary.get("reasoning_effort"):
        raise CoordinatorError("transport canary reasoning route drifted")
    if report.manifest_digest != permit.manifest_digest or report.manifest_digest != _json_digest(dict(manifest)):
        raise CoordinatorError("transport canary manifest binding drifted")
    # Canary and Screen are deliberately different phase-scoped permits.  The
    # Screen packet binds the exact Canary receipt digest; it must not require
    # the Canary's boundary digest to equal the new Screen permit boundary.
    if not isinstance(report.boundary_digest, str):
        raise CoordinatorError("transport canary boundary binding is missing")
    for field in ("output_digest", "report_digest", "manifest_digest", "boundary_digest"):
        value = getattr(report, field)
        if not isinstance(value, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
            raise CoordinatorError(f"transport canary {field} is invalid")
    consume_transport_canary_receipt(report)


def _request(
    trial: TrialSpec,
    workspace: Path,
    prompt: bytes,
) -> AgentRequest:
    if not isinstance(prompt, bytes) or not prompt:
        raise CoordinatorError("Trial Projection must return non-empty bytes")
    return AgentRequest(
        trial_id=trial.trial_id,
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=900,
        environment={},
    )


def _run_trial(
    trial: TrialSpec,
    adapter: _Adapter,
    trial_root: Path,
    prompt: bytes,
    evaluation_factory: _EvaluationFactory | None,
) -> dict[str, object]:
    if evaluation_factory is None:
        raise CoordinatorError(
            "an independent Host/Oracle evaluation is required; exit-code inference is disabled"
        )
    trial_root.mkdir(parents=True, exist_ok=False)
    workspace = trial_root / "workspace"
    workspace.mkdir()
    request = _request(trial, workspace, prompt)
    result = adapter.run(request)
    evaluation = evaluation_factory(trial, request, result, trial_root)
    if not isinstance(evaluation, TrialEvaluation):
        raise CoordinatorError("evaluation_factory must return TrialEvaluation")
    snapshot = evaluation.workspace_snapshot
    return {
        "trial_id": trial.trial_id,
        "task_id": trial.task_id,
        "arm": trial.arm,
        "repeat": trial.repeat,
        "channel": trial.channel,
        "is_formal": trial.is_formal,
        "schedule_digest": trial.schedule_digest,
        "candidate_input_digest": _digest(request.prompt),
        "return_code": result.return_code,
        "timed_out": result.timed_out,
        "stdout_digest": _digest(result.stdout),
        "stderr_digest": _digest(result.stderr),
        "wall_ms": result.wall_ms,
        "token_usage": result.token_usage,
        "token_status": "measured" if result.token_usage is not None else "unavailable",
        "failure_domain": result.failure_domain,
        "failure_stage": getattr(result, "failure_stage", None),
        "failure_code": getattr(result, "failure_code", None),
        "failure_summary_digest": getattr(result, "failure_summary_digest", None),
        "failure_retryable": getattr(result, "failure_retryable", None),
        "workspace_snapshot_digest": (
            snapshot["snapshot_digest"] if snapshot is not None else None
        ),
        "workspace_snapshot_disposition": (
            snapshot["disposition"] if snapshot is not None else "unavailable"
        ),
        "workspace_snapshot_entry_count": (
            snapshot["entry_count"] if snapshot is not None else None
        ),
        "workspace_snapshot_total_bytes": (
            snapshot["total_bytes"] if snapshot is not None else None
        ),
        "task_outcome": evaluation.task_outcome,
        "control_outcome": evaluation.control_outcome,
        "episode_judgment": evaluation.episode_judgment,
        "eligible": evaluation.eligible,
        "outcome": evaluation.episode_judgment,
    }


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _json_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return _digest(payload)


def _prepare_prompts(
    schedule: tuple[TrialSpec, ...],
    projection_factory: _ProjectionFactory | None,
) -> dict[str, bytes]:
    if projection_factory is None:
        raise CoordinatorError(
            "a label-free Trial Projection is required; placeholder input is disabled"
        )
    prompts: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory(prefix="ghb-stage-d-projection-") as raw:
        staging = Path(raw)
        for trial in schedule:
            prompt = projection_factory(trial, staging)
            if not isinstance(prompt, bytes) or not prompt:
                raise CoordinatorError("Trial Projection must return non-empty bytes")
            if trial.trial_id in prompts:
                raise CoordinatorError("duplicate Trial Projection identity")
            prompts[trial.trial_id] = bytes(prompt)
    if len(prompts) != len(schedule):
        raise CoordinatorError("Trial Projection schedule is incomplete")
    return prompts


def _adapter_boundary(
    adapter: _Adapter,
    live_permit: LiveRunPermit | None,
    manifest: Mapping[str, object] | None = None,
    source_root: Path | None = None,
) -> Mapping[str, object] | None:
    if type(adapter) is CommandAdapter:
        raise CoordinatorError(
            "real CommandAdapter requires run_authorized_screen/formal"
        )
    if type(adapter) is AuthorizedCommandAdapter:
        if type(live_permit) is not LiveRunPermit or adapter.permit is not live_permit:
            raise CoordinatorError("authorized adapter permit is missing or stale")
        try:
            live_permit._validate()
        except Exception as error:
            raise CoordinatorError("live permit integrity drifted") from error
        if source_root is None:
            raise CoordinatorError("authorized adapter requires Stage-D source root")
        if manifest is not None:
            try:
                validate_manifest(manifest)
            except (ManifestError, TypeError, AttributeError) as error:
                raise CoordinatorError("authorized adapter requires a complete active manifest") from error
        try:
            assert_benchmark_tree_unchanged(source_root, live_permit.source_commit)
            current_stage_digest = stage_d_source_digest(source_root)
        except (FrozenInputError, OSError) as error:
            raise CoordinatorError(str(error)) from error
        if current_stage_digest != live_permit.stage_d_source_digest:
            raise CoordinatorError("Stage-D source closure drifted after authorization")
        if manifest is not None and live_permit.manifest_digest != _json_digest(dict(manifest)):
            raise CoordinatorError("live permit is bound to another manifest")
        return {
            "boundary_digest": live_permit.boundary_digest,
            "authorization_id": live_permit.boundary["authorization_id"],
            "source_commit": live_permit.source_commit,
            "stage_d_source_digest": live_permit.stage_d_source_digest,
        }
    if live_permit is not None:
        raise CoordinatorError("live permit must use AuthorizedCommandAdapter")
    if type(adapter) is not ZeroModelFakeAdapter:
        raise CoordinatorError(
            "unbound adapter must be an explicit ZeroModelFakeAdapter"
        )
    return None


def _validate_screen_binding(
    *,
    output_root: Path,
    manifest: Mapping[str, object],
    expected_schedule: tuple[TrialSpec, ...],
    binding: Mapping[str, object] | None,
) -> None:
    report_path = output_root / "screen" / "report.json"
    ledger_path = output_root / "screen" / "ledger.jsonl"
    try:
        screen = json.loads(report_path.read_text(encoding="utf-8"))
        lines = ledger_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CoordinatorError("Formal cannot read an immutable Screen bundle") from error
    expected_digest = expected_schedule[0].schedule_digest
    if screen.get("screen_passed") is not True:
        raise CoordinatorError("Formal is blocked by a failed Screen")
    if screen.get("suite_generation") != manifest.get("suite_generation"):
        raise CoordinatorError("Screen generation drifted")
    if screen.get("manifest_digest") != _json_digest(dict(manifest)):
        raise CoordinatorError("Screen manifest binding drifted")
    if screen.get("schedule_digest") != expected_digest:
        raise CoordinatorError("Screen schedule binding drifted")
    if screen.get("trial_count") != len(expected_schedule) or len(lines) != len(expected_schedule):
        raise CoordinatorError("Screen ledger is incomplete")
    if screen.get("records_digest") != _digest(ledger_path.read_bytes()):
        raise CoordinatorError("Screen ledger digest drifted")
    report_digest = screen.get("report_digest")
    if not isinstance(report_digest, str) or report_digest != _json_digest(
        {key: value for key, value in screen.items() if key != "report_digest"}
    ):
        raise CoordinatorError("Screen report digest drifted")
    expected_ids = {trial.trial_id for trial in expected_schedule}
    seen_ids: set[str] = set()
    record_values: list[Mapping[str, object]] = []
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise CoordinatorError("Screen ledger contains invalid JSON") from error
        if not isinstance(record, Mapping):
            raise CoordinatorError("Screen ledger record is not an object")
        trial_id = record.get("trial_id")
        if not isinstance(trial_id, str) or trial_id not in expected_ids or trial_id in seen_ids:
            raise CoordinatorError("Screen ledger Trial identity is invalid")
        if record.get("schedule_digest") != expected_digest:
            raise CoordinatorError("Screen ledger schedule binding drifted")
        seen_ids.add(trial_id)
        record_values.append(record)
    if seen_ids != expected_ids:
        raise CoordinatorError("Screen ledger Trial set is incomplete")
    if screen.get("passed_count") != sum(
        record.get("outcome") == "pass" for record in record_values
    ):
        raise CoordinatorError("Screen report passed_count drifted")
    if screen.get("screen_passed") is not all(
        record.get("outcome") == "pass" for record in record_values
    ):
        raise CoordinatorError("Screen report status is not derived from its ledger")
    expected_boundary = binding.get("boundary_digest") if binding else None
    if binding and binding.get("authorization_phase") == "formal":
        if screen.get("report_digest") != binding.get("predecessor_receipt_digest"):
            raise CoordinatorError("Formal authorization is not bound to this Screen report")
    elif screen.get("boundary_digest") != expected_boundary:
        raise CoordinatorError("Screen live-boundary binding drifted")
    expected_authorization = binding.get("authorization_id") if binding else None
    if binding and binding.get("authorization_phase") != "formal" and screen.get("authorization_id") != expected_authorization:
        raise CoordinatorError("Screen authorization binding drifted")
    expected_source = binding.get("source_commit") if binding else None
    if screen.get("source_commit") != expected_source:
        raise CoordinatorError("Screen source binding drifted")
    expected_stage_source = binding.get("stage_d_source_digest") if binding else None
    if screen.get("stage_d_source_digest") != expected_stage_source:
        raise CoordinatorError("Screen Stage-D source binding drifted")


def _run_schedule(
    *,
    schedule: tuple[TrialSpec, ...],
    adapter: _Adapter,
    output_root: Path,
    channel: str,
    projection_factory: _ProjectionFactory | None,
    evaluation_factory: _EvaluationFactory | None,
    manifest: Mapping[str, object],
    live_permit: LiveRunPermit | None,
    source_root: Path | None,
) -> dict[str, object]:
    if evaluation_factory is None:
        raise CoordinatorError(
            "an independent Host/Oracle evaluation is required; exit-code inference is disabled"
        )
    binding = _adapter_boundary(adapter, live_permit, manifest, source_root)
    prompts = _prepare_prompts(schedule, projection_factory)
    channel_root = output_root / channel
    channel_root.mkdir(parents=True, exist_ok=False)
    ledger = channel_root / "ledger.jsonl"
    records: list[dict[str, object]] = []
    with ledger.open("x", encoding="utf-8") as stream:
        for index, trial in enumerate(schedule):
            # Re-check the live source closure immediately before every model
            # invocation.  A permit is not a blanket exemption for a later
            # worktree mutation between trials.
            binding = _adapter_boundary(adapter, live_permit, manifest, source_root)
            record = _run_trial(
                trial,
                adapter,
                channel_root / f"trial-{index:03d}",
                prompts[trial.trial_id],
                evaluation_factory,
            )
            append_record(stream, record)
            records.append(record)
    passed = all(record["outcome"] == "pass" for record in records)
    report = {
        "suite_generation": "ghb-calibration-v2-g10",
        "channel": channel,
        "trial_count": len(records),
        "passed_count": sum(record["outcome"] == "pass" for record in records),
        "screen_passed": passed if channel == "screen" else None,
        "formal_passed": passed if channel == "formal" else None,
        "manifest_digest": _json_digest(dict(manifest)),
        "boundary_digest": binding["boundary_digest"] if binding else None,
        "authorization_id": binding["authorization_id"] if binding else None,
        "source_commit": binding["source_commit"] if binding else None,
        "stage_d_source_digest": (
            binding["stage_d_source_digest"] if binding else None
        ),
        "schedule_digest": schedule[0].schedule_digest if schedule else None,
        "records_digest": _digest(ledger.read_bytes()),
    }
    report["report_digest"] = _json_digest(report)
    write_report(channel_root / "report.json", report)
    return report


def run_screen(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
    live_permit: LiveRunPermit | None = None,
    source_root: Path | None = None,
    transport_canary_report: object = None,
) -> Mapping[str, object]:
    if type(adapter) is AuthorizedCommandAdapter:
        generation = (
            live_permit.boundary.get("experiment_generation")
            if type(live_permit) is LiveRunPermit
            else None
        )
        assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    _validate_manifest(manifest)
    if type(adapter) is AuthorizedCommandAdapter:
        if type(live_permit) is not LiveRunPermit:
            raise CoordinatorError("authorized Screen requires a sealed permit")
        _validate_transport_canary_report(
            transport_canary_report, manifest=manifest, permit=live_permit
        )
        adapter._begin_live_execution(phase="screen", source_root=source_root or Path.cwd())
    _adapter_boundary(adapter, live_permit, manifest, source_root)
    return _run_schedule(
        schedule=build_screen_schedule(generation=str(manifest["suite_generation"]), tasks=DEFAULT_TASKS, arms=DEFAULT_ARMS),
        adapter=adapter,
        output_root=output_root,
        channel="screen",
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        manifest=manifest,
        live_permit=live_permit,
        source_root=source_root,
    )


def run_formal(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
    live_permit: LiveRunPermit | None = None,
    source_root: Path | None = None,
    screen_review_digest: str | None = None,
) -> Mapping[str, object]:
    if type(adapter) is AuthorizedCommandAdapter:
        generation = (
            live_permit.boundary.get("experiment_generation")
            if type(live_permit) is LiveRunPermit
            else None
        )
        assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    _validate_manifest(manifest)
    screen_report_path = output_root / "screen" / "report.json"
    if not screen_report_path.is_file():
        raise CoordinatorError("Formal requires a completed Screen")
    _adapter_boundary(adapter, live_permit, manifest, source_root)
    screen_schedule = build_screen_schedule(
        generation=str(manifest["suite_generation"]),
        tasks=DEFAULT_TASKS,
        arms=DEFAULT_ARMS,
    )
    binding = (
        {
            "boundary_digest": live_permit.boundary_digest,
            "authorization_id": live_permit.boundary["authorization_id"],
            "authorization_phase": live_permit.boundary.get("authorization_phase"),
            "predecessor_receipt_digest": live_permit.boundary.get("predecessor_receipt_digest"),
            "source_commit": live_permit.source_commit,
            "stage_d_source_digest": live_permit.stage_d_source_digest,
        }
        if live_permit is not None
        else None
    )
    _validate_screen_binding(
        output_root=output_root,
        manifest=manifest,
        expected_schedule=screen_schedule,
        binding=binding,
    )
    if type(adapter) is AuthorizedCommandAdapter:
        if type(live_permit) is not LiveRunPermit:
            raise CoordinatorError("authorized Formal requires a sealed permit")
        if live_permit.boundary.get("predecessor_review_digest") != screen_review_digest:
            raise CoordinatorError("Formal requires an independent Screen review digest")
        adapter._begin_live_execution(phase="formal", source_root=source_root or Path.cwd())
    return _run_schedule(
        schedule=build_formal_schedule(generation=str(manifest["suite_generation"]), tasks=DEFAULT_TASKS, arms=DEFAULT_ARMS),
        adapter=adapter,
        output_root=output_root,
        channel="formal",
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        manifest=manifest,
        live_permit=live_permit,
        source_root=source_root,
    )


def run_authorized_screen(
    *,
    manifest: Mapping[str, object],
    review: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: tuple[str, ...],
    output_root: Path,
    projection_factory: _ProjectionFactory,
    evaluation_factory: _EvaluationFactory,
    transport_canary_report: object = None,
    allowed_environment: frozenset[str] = frozenset(),
    max_stdout_bytes: int = 1_048_576,
    max_stderr_bytes: int = 1_048_576,
    runtime_commit: str | None = None,
    runtime_artifacts: Mapping[str, object] | None = None,
) -> Mapping[str, object]:
    generation = (
        authorization_packet.get("experiment_generation")
        if isinstance(authorization_packet, Mapping)
        else None
    )
    assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    if allowed_environment:
        raise CoordinatorError(
            "live Stage-D environment allowlist is fixed empty and cannot be expanded"
        )
    permit = authorize_live_run(
        manifest=manifest,
        authorization_packet=authorization_packet,
        review=review,
        frozen=frozen,
        source_root=source_root,
        adapter_argv=adapter_argv,
        runtime_commit=runtime_commit,
        runtime_artifacts=runtime_artifacts,
    )
    adapter = AuthorizedCommandAdapter(
        CommandAdapter(
            adapter_argv,
            allowed_environment=allowed_environment,
            max_stdout_bytes=max_stdout_bytes,
            max_stderr_bytes=max_stderr_bytes,
            sandboxed=True,
        ),
        permit,
    )
    return run_screen(
        manifest=manifest,
        adapter=adapter,
        output_root=output_root,
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        live_permit=permit,
        source_root=source_root,
        transport_canary_report=transport_canary_report,
    )


def run_authorized_formal(
    *,
    manifest: Mapping[str, object],
    review: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: tuple[str, ...],
    output_root: Path,
    projection_factory: _ProjectionFactory,
    evaluation_factory: _EvaluationFactory,
    allowed_environment: frozenset[str] = frozenset(),
    max_stdout_bytes: int = 1_048_576,
    max_stderr_bytes: int = 1_048_576,
    runtime_commit: str | None = None,
    runtime_artifacts: Mapping[str, object] | None = None,
    screen_review_digest: str | None = None,
) -> Mapping[str, object]:
    generation = (
        authorization_packet.get("experiment_generation")
        if isinstance(authorization_packet, Mapping)
        else None
    )
    assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    if allowed_environment:
        raise CoordinatorError(
            "live Stage-D environment allowlist is fixed empty and cannot be expanded"
        )
    permit = authorize_live_run(
        manifest=manifest,
        authorization_packet=authorization_packet,
        review=review,
        frozen=frozen,
        source_root=source_root,
        adapter_argv=adapter_argv,
        runtime_commit=runtime_commit,
        runtime_artifacts=runtime_artifacts,
    )
    adapter = AuthorizedCommandAdapter(
        CommandAdapter(
            adapter_argv,
            allowed_environment=allowed_environment,
            max_stdout_bytes=max_stdout_bytes,
            max_stderr_bytes=max_stderr_bytes,
            sandboxed=True,
        ),
        permit,
    )
    return run_formal(
        manifest=manifest,
        adapter=adapter,
        output_root=output_root,
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        live_permit=permit,
        source_root=source_root,
        screen_review_digest=screen_review_digest,
    )


__all__ = [
    "CoordinatorError",
    "TrialEvaluation",
    "run_authorized_formal",
    "run_authorized_screen",
    "run_formal",
    "run_screen",
]
