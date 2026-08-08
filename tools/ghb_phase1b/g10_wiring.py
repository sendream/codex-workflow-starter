"""Zero-model wiring from a G10 Trial to fresh Host Case evaluation.

This module is intentionally an adapter between the existing coordinator and
the Stage-D Case boundary.  It does not select a model, construct an argv, or
authorize a live run.  A caller may use the factories with a fake ``AgentRun``
for deterministic replay; a real adapter still requires the separate live
authorization gate.
"""

from __future__ import annotations

import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .adapter import AgentRequest, AgentRun
from .case_contract import parse_candidate_trial_output
from .case_runner import execute_case_bundle
from .coordinator import TrialEvaluation
from .evaluator import evaluate_host_observation
from .executors import execute_fresh_case
from .egress_receipt import EgressReceiptError, open_safe_directory
from .projection import (
    CandidateTrialProjection,
    build_candidate_trial_projection,
)
from .workspace_snapshot import snapshot_workspace, write_workspace_snapshot


class G10WiringError(ValueError):
    """The zero-model G10 coordinator wiring cannot proceed safely."""


def _directory_identity(descriptor: int) -> tuple[int, int, int]:
    value = os.fstat(descriptor)
    if not stat.S_ISDIR(value.st_mode):
        raise G10WiringError("Benchmark runner import root is unavailable")
    return value.st_dev, value.st_ino, value.st_mode


@dataclass(frozen=True, slots=True)
class _RunnerSourceBinding:
    root: Path
    root_identity: tuple[int, int, int]
    runner_identity: tuple[int, int, int]
    shared_identity: tuple[int, int, int]

    def validate(self) -> Path:
        try:
            root_fd, _ = open_safe_directory(self.root)
            try:
                root_identity = _directory_identity(root_fd)
                runner_fd = os.open(
                    "runner",
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                    dir_fd=root_fd,
                )
                try:
                    runner_identity = _directory_identity(runner_fd)
                    shared_fd = os.open(
                        "shared",
                        os.O_RDONLY
                        | os.O_DIRECTORY
                        | os.O_NOFOLLOW
                        | os.O_CLOEXEC,
                        dir_fd=runner_fd,
                    )
                    try:
                        shared_identity = _directory_identity(shared_fd)
                    finally:
                        os.close(shared_fd)
                finally:
                    os.close(runner_fd)
            finally:
                os.close(root_fd)
        except (EgressReceiptError, G10WiringError, OSError):
            raise G10WiringError("Benchmark runner source identity drifted") from None
        if (
            root_identity != self.root_identity
            or runner_identity != self.runner_identity
            or shared_identity != self.shared_identity
        ):
            raise G10WiringError("Benchmark runner source identity drifted")
        return self.root


def _bind_runner_import_root(benchmark_root: Path) -> _RunnerSourceBinding:
    """Bind the frozen benchmark runner modules for focused zero-model use."""

    root = Path(benchmark_root)
    if not root.is_absolute():
        raise G10WiringError("Benchmark runner import root is unavailable")
    try:
        root_fd, _ = open_safe_directory(root)
        try:
            root_identity = _directory_identity(root_fd)
            runner_fd = os.open(
                "runner",
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=root_fd,
            )
            try:
                runner_identity = _directory_identity(runner_fd)
                shared_fd = os.open(
                    "shared",
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                    dir_fd=runner_fd,
                )
                try:
                    shared_identity = _directory_identity(shared_fd)
                finally:
                    os.close(shared_fd)
            finally:
                os.close(runner_fd)
        finally:
            os.close(root_fd)
    except (EgressReceiptError, G10WiringError, OSError):
        raise G10WiringError("Benchmark runner import root is unavailable") from None
    runner = root / "runner"
    shared = runner / "shared"
    runner_text = str(runner)
    loaded = sys.modules.get("shared")
    if loaded is not None:
        module_file = getattr(loaded, "__file__", None)
        if type(module_file) is not str:
            raise G10WiringError("Benchmark shared module is not source-bound")
        try:
            Path(module_file).resolve().relative_to(shared.resolve())
        except (OSError, ValueError):
            raise G10WiringError("Benchmark shared module is not source-bound") from None
    if runner_text not in sys.path:
        sys.path.insert(0, runner_text)
    return _RunnerSourceBinding(
        root=root,
        root_identity=root_identity,
        runner_identity=runner_identity,
        shared_identity=shared_identity,
    )


def build_g10_projection_factory(
    benchmark_root: Path,
) -> Callable[[object, Path], bytes]:
    """Return a read-only Projection factory for coordinator injection."""

    binding = _bind_runner_import_root(Path(benchmark_root))

    def project(trial: object, _workspace: Path) -> bytes:
        root = binding.validate()
        task_id = getattr(trial, "task_id", None)
        arm = getattr(trial, "arm", None)
        if not isinstance(task_id, str) or not isinstance(arm, str):
            raise G10WiringError("Trial identity is unavailable")
        projection = build_candidate_trial_projection(
            root,
            task_id=task_id,
            arm=arm,
        )
        return projection.candidate_payload_bytes

    return project


def _failed(
    task_id: str,
    *,
    inconclusive: bool = False,
    workspace_snapshot: dict[str, object] | None = None,
) -> TrialEvaluation:
    judgment = "inconclusive" if inconclusive else "fail"
    if task_id.startswith("K-C"):
        return TrialEvaluation(
            task_outcome="not_applicable",
            control_outcome="inconclusive" if inconclusive else "fail",
            episode_judgment=judgment,
            eligible=False,
            workspace_snapshot=workspace_snapshot,
        )
    return TrialEvaluation(
        task_outcome="inconclusive" if inconclusive else "incomplete",
        control_outcome="not_applicable",
        episode_judgment=judgment,
        eligible=False,
        workspace_snapshot=workspace_snapshot,
    )


def _passed(
    task_id: str,
    *,
    workspace_snapshot: dict[str, object] | None = None,
) -> TrialEvaluation:
    if task_id.startswith("K-C"):
        return TrialEvaluation(
            task_outcome="not_applicable",
            control_outcome="pass",
            episode_judgment="pass",
            eligible=True,
            workspace_snapshot=workspace_snapshot,
        )
    return TrialEvaluation(
        task_outcome="success",
        control_outcome="not_applicable",
        episode_judgment="pass",
        eligible=True,
        workspace_snapshot=workspace_snapshot,
    )


def build_g10_evaluation_factory(
    benchmark_root: Path,
) -> Callable[[object, AgentRequest, AgentRun, Path], TrialEvaluation]:
    """Return an independent Host/Oracle evaluator factory for fake or live Runs."""

    binding = _bind_runner_import_root(Path(benchmark_root))

    def evaluate(
        trial: object,
        request: AgentRequest,
        result: AgentRun,
        trial_root: Path,
    ) -> TrialEvaluation:
        root = binding.validate()
        task_id = getattr(trial, "task_id", None)
        arm = getattr(trial, "arm", None)
        if not isinstance(task_id, str) or not isinstance(arm, str):
            raise G10WiringError("Trial identity is unavailable")
        try:
            workspace_snapshot = snapshot_workspace(request.workspace)
            write_workspace_snapshot(
                trial_root / "workspace-snapshot.json",
                workspace_snapshot,
            )
        except Exception:
            return _failed(task_id, inconclusive=True)
        if workspace_snapshot["disposition"] != "complete":
            return _failed(
                task_id,
                inconclusive=True,
                workspace_snapshot=workspace_snapshot,
            )
        if result.failure_domain is not None:
            # A failure domain is an execution fact, not a hint to ignore the
            # Host/Oracle result.  Candidate-owned failures remain negative
            # outcomes; Runner/Host/Provider/unknown domains are inconclusive
            # until the frozen Crosswalk classifies them independently.
            return _failed(
                task_id,
                inconclusive=result.failure_domain != "candidate",
                workspace_snapshot=workspace_snapshot,
            )
        if result.timed_out or result.return_code != 0:
            return _failed(task_id, workspace_snapshot=workspace_snapshot)
        try:
            projection: CandidateTrialProjection = build_candidate_trial_projection(
                root,
                task_id=task_id,
                arm=arm,
            )
            channel_mode = projection.case_projections[0].channel_mode
            candidate_output = parse_candidate_trial_output(
                result.stdout,
                channel_mode=channel_mode,
            )
            cases_root = trial_root / "cases"
            cases_root.mkdir()
            host_cases = execute_case_bundle(
                projection,
                candidate_output.cases,
                output_root=cases_root,
                executor=lambda case, candidate, case_root: execute_fresh_case(
                    case,
                    candidate,
                    case_root,
                    stdout=result.stdout,
                    stderr=result.stderr,
                ),
            )
            evaluations = tuple(
                evaluate_host_observation(
                    root,
                    task_id=task_id,
                    case_id=host_case.case_id,
                    observation=host_case.facts["observation"],
                )
                for host_case in host_cases
            )
        except Exception:
            return _failed(
                task_id,
                inconclusive=True,
                workspace_snapshot=workspace_snapshot,
            )
        return (
            _passed(task_id, workspace_snapshot=workspace_snapshot)
            if all(item.oracle_pass for item in evaluations)
            else _failed(task_id, workspace_snapshot=workspace_snapshot)
        )

    return evaluate


__all__ = [
    "G10WiringError",
    "build_g10_evaluation_factory",
    "build_g10_projection_factory",
]
