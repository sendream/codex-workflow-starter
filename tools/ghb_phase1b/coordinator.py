"""Zero-model-testable Stage D Screen/Formal coordinator."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Protocol

from .adapter import AgentRequest, AgentRun
from .evidence import append_record, write_report
from .schedule import DEFAULT_ARMS, DEFAULT_TASKS, TrialSpec, build_formal_schedule, build_screen_schedule


class CoordinatorError(ValueError):
    """Stage D execution cannot continue under the frozen contract."""


@dataclass(frozen=True, slots=True)
class TrialEvaluation:
    """Host/Oracle-derived outcome; never inferred from process exit alone."""

    task_outcome: str
    control_outcome: str
    episode_judgment: str
    eligible: bool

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


class _Adapter(Protocol):
    def run(self, request: AgentRequest) -> AgentRun: ...


_ProjectionFactory = Callable[[TrialSpec, Path], bytes]
_EvaluationFactory = Callable[[TrialSpec, AgentRequest, AgentRun, Path], TrialEvaluation]


def _validate_manifest(manifest: Mapping[str, object]) -> None:
    if manifest.get("suite_generation") != "ghb-calibration-v2-g10":
        raise CoordinatorError("coordinator requires g10")
    if manifest.get("trial_cap") != 120:
        raise CoordinatorError("coordinator requires trial_cap=120")


def _request(
    trial: TrialSpec,
    workspace: Path,
    projection_factory: _ProjectionFactory | None,
) -> AgentRequest:
    if projection_factory is None:
        raise CoordinatorError(
            "a label-free Trial Projection is required; placeholder input is disabled"
        )
    prompt = projection_factory(trial, workspace)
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
    projection_factory: _ProjectionFactory | None,
    evaluation_factory: _EvaluationFactory | None,
) -> dict[str, object]:
    if evaluation_factory is None:
        raise CoordinatorError(
            "an independent Host/Oracle evaluation is required; exit-code inference is disabled"
        )
    trial_root.mkdir(parents=True, exist_ok=False)
    workspace = trial_root / "workspace"
    workspace.mkdir()
    request = _request(trial, workspace, projection_factory)
    result = adapter.run(request)
    evaluation = evaluation_factory(trial, request, result, trial_root)
    if not isinstance(evaluation, TrialEvaluation):
        raise CoordinatorError("evaluation_factory must return TrialEvaluation")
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
        "task_outcome": evaluation.task_outcome,
        "control_outcome": evaluation.control_outcome,
        "episode_judgment": evaluation.episode_judgment,
        "eligible": evaluation.eligible,
        "outcome": evaluation.episode_judgment,
    }


def _digest(value: bytes) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(value).hexdigest()


def _run_schedule(
    *,
    schedule: tuple[TrialSpec, ...],
    adapter: _Adapter,
    output_root: Path,
    channel: str,
    projection_factory: _ProjectionFactory | None,
    evaluation_factory: _EvaluationFactory | None,
) -> dict[str, object]:
    channel_root = output_root / channel
    channel_root.mkdir(parents=True, exist_ok=False)
    ledger = channel_root / "ledger.jsonl"
    records: list[dict[str, object]] = []
    with ledger.open("x", encoding="utf-8") as stream:
        for index, trial in enumerate(schedule):
            record = _run_trial(
                trial,
                adapter,
                channel_root / f"trial-{index:03d}",
                projection_factory,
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
        "records_digest": _digest(ledger.read_bytes()),
    }
    write_report(channel_root / "report.json", report)
    return report


def run_screen(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
) -> Mapping[str, object]:
    _validate_manifest(manifest)
    return _run_schedule(
        schedule=build_screen_schedule(generation=str(manifest["suite_generation"]), tasks=DEFAULT_TASKS, arms=DEFAULT_ARMS),
        adapter=adapter,
        output_root=output_root,
        channel="screen",
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
    )


def run_formal(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
) -> Mapping[str, object]:
    _validate_manifest(manifest)
    screen_report_path = output_root / "screen" / "report.json"
    if not screen_report_path.is_file():
        raise CoordinatorError("Formal requires a completed Screen")
    screen = json.loads(screen_report_path.read_text(encoding="utf-8"))
    if screen.get("screen_passed") is not True:
        raise CoordinatorError("Formal is blocked by a failed Screen")
    return _run_schedule(
        schedule=build_formal_schedule(generation=str(manifest["suite_generation"]), tasks=DEFAULT_TASKS, arms=DEFAULT_ARMS),
        adapter=adapter,
        output_root=output_root,
        channel="formal",
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
    )


__all__ = ["CoordinatorError", "TrialEvaluation", "run_formal", "run_screen"]
