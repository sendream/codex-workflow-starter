"""Zero-model plumbing for fresh per-Case Host execution.

The runner owns Case identity and directory allocation.  A channel executor
receives a Host-side ``CandidateCaseProjection`` plus one unlabeled candidate
result and must return Host facts.  This module does not implement RPC/Broker
semantics and therefore cannot establish M1 by itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .case_contract import (
    CandidateCaseOutput,
    CaseContractError,
    validate_host_case_facts,
)
from .projection import CandidateCaseProjection, CandidateTrialProjection


class CaseBundleError(ValueError):
    """A four-Case bundle cannot be executed under the frozen boundary."""


@dataclass(frozen=True, slots=True)
class HostCaseResult:
    """One Host-owned, validated result retained with its Host-only identity."""

    case_id: str
    case_index: int
    channel_mode: str
    facts: Mapping[str, object]


_Executor = Callable[
    [CandidateCaseProjection, CandidateCaseOutput, Path],
    Mapping[str, object],
]


def execute_case_bundle(
    projection: CandidateTrialProjection,
    candidate_cases: tuple[CandidateCaseOutput, ...],
    *,
    output_root: Path,
    executor: _Executor,
) -> tuple[HostCaseResult, ...]:
    """Execute exactly four Cases in fresh, retained Host directories.

    Case identity is obtained only from the Host projection.  Candidate
    results are paired by their fixed ordinal, and each executor call receives
    a unique directory.  A failure stops the bundle and retains already
    created directories for diagnosis; it never starts later Cases.
    """

    if not isinstance(projection, CandidateTrialProjection):
        raise CaseBundleError("one CandidateTrialProjection is required")
    if not isinstance(candidate_cases, tuple) or len(candidate_cases) != 4:
        raise CaseBundleError("a Trial must contain exactly four candidate Cases")
    if not output_root.is_dir():
        raise CaseBundleError("output_root must already be a directory")
    if not callable(executor):
        raise CaseBundleError("a channel executor is required")
    projections = projection.case_projections
    if (
        type(projections) is not tuple
        or len(projections) != 4
        or tuple(item.case_id for item in projections) != projection.case_ids
        or any(not isinstance(item, CandidateCaseProjection) for item in projections)
    ):
        raise CaseBundleError("Trial projection Case metadata is not closed")
    if tuple(item.case_index for item in candidate_cases) != (0, 1, 2, 3):
        raise CaseBundleError("candidate Case results must use fixed ordinal order")

    results: list[HostCaseResult] = []
    for index, (case, candidate) in enumerate(zip(projections, candidate_cases, strict=True)):
        if candidate.case_index != index:
            raise CaseBundleError("candidate Case ordinal drifted")
        case_root = output_root / f"case-{index:03d}"
        try:
            case_root.mkdir()
            raw_facts = executor(case, candidate, case_root)
            facts = validate_host_case_facts(raw_facts)
            if facts["case_index"] != index or facts["channel_mode"] != case.channel_mode:
                raise CaseContractError("Host facts do not bind Case ordinal/channel")
        except Exception as error:
            if isinstance(error, CaseBundleError):
                raise
            raise CaseBundleError(f"Case {case.case_id} failed closed") from error
        results.append(
            HostCaseResult(
                case_id=case.case_id,
                case_index=index,
                channel_mode=case.channel_mode,
                facts=facts,
            )
        )
    return tuple(results)


__all__ = ["CaseBundleError", "HostCaseResult", "execute_case_bundle"]
