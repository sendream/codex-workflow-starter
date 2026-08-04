"""One separately authorized, non-Benchmark transport canary."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .adapter import AgentRequest, AgentRun, AuthorizedCommandAdapter
from .case_contract import CaseContractError, parse_candidate_trial_output
from .failure_taxonomy import classify_process_failure, summary_digest
from .live_boundary import LiveRunPermit


_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _json_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return _digest(payload)


@dataclass(frozen=True, slots=True)
class TransportCanaryResult:
    experiment_generation: str
    authorization_id: str
    passed: bool
    model_call_count: int
    return_code: int | None
    failure_stage: str | None
    failure_code: str | None
    output_digest: str
    report_digest: str


def build_transport_canary_prompt(*, generation: str) -> bytes:
    """Build a four-case RPC envelope with no Benchmark identities."""

    if _GENERATION.fullmatch(generation) is None:
        raise ValueError("transport canary generation is invalid")
    value = {
        "protocol_version": "stage-d-task-bundle-v1",
        "cases": [
            {
                "channel_mode": "rpc",
                "case_input": {
                    "challenge": "transport_ack",
                    "nonce": f"{generation}:{index}",
                },
                "policy_document": {
                    "policy": "transport-only",
                    "response_shape": "bounded-json",
                },
            }
            for index in range(4)
        ],
    }
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _failure_from_result(result: AgentRun) -> tuple[str | None, str | None, str | None]:
    if result.timed_out:
        evidence = classify_process_failure(
            stderr=result.stderr, return_code=result.return_code, timed_out=True
        )
    elif result.return_code != 0:
        evidence = classify_process_failure(
            stderr=result.stderr, return_code=result.return_code, timed_out=False
        )
    else:
        evidence = classify_process_failure(
            stderr=b"candidate output contract invalid",
            return_code=2,
            timed_out=False,
        )
    return evidence.stage, evidence.code, summary_digest(evidence)


def _write_report(
    root: Path,
    result: TransportCanaryResult,
    *,
    prompt_digest: str,
    permit: LiveRunPermit,
) -> None:
    boundary = permit.boundary
    body = {
        "record_type": "stage-d-transport-canary-v1",
        "experiment_generation": result.experiment_generation,
        "authorization_id": result.authorization_id,
        "passed": result.passed,
        "model_call_count": result.model_call_count,
        "return_code": result.return_code,
        "failure_stage": result.failure_stage,
        "failure_code": result.failure_code,
        "output_digest": result.output_digest,
        "prompt_digest": prompt_digest,
        "model": boundary["model"],
        "reasoning_effort": boundary["reasoning_effort"],
        "manifest_digest": permit.manifest_digest,
        "boundary_digest": permit.boundary_digest,
        "report_digest": result.report_digest,
    }
    (root / "canary-report.json").write_text(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )


def run_transport_canary(
    *,
    adapter: AuthorizedCommandAdapter,
    permit: LiveRunPermit,
    root: Path,
    experiment_generation: str,
) -> TransportCanaryResult:
    """Run one authorized transport-only call outside Screen/Formal state."""

    if type(adapter) is not AuthorizedCommandAdapter or type(permit) is not LiveRunPermit:
        raise ValueError("transport canary requires the sealed AuthorizedCommandAdapter")
    if adapter.permit is not permit:
        raise ValueError("transport canary permit is not the adapter permit")
    if _GENERATION.fullmatch(experiment_generation) is None:
        raise ValueError("transport canary generation is invalid")
    permit._validate()
    boundary = permit.boundary
    if boundary.get("experiment_generation") != experiment_generation:
        raise ValueError("transport canary generation does not match permit")
    authorization_id = boundary.get("authorization_id")
    if not isinstance(authorization_id, str) or not authorization_id:
        raise ValueError("transport canary authorization identity is missing")
    root = Path(root)
    if root.exists():
        raise FileExistsError("transport canary root must be new")
    prompt = build_transport_canary_prompt(generation=experiment_generation)
    root.mkdir(parents=True)
    workspace = root / "workspace"
    workspace.mkdir()
    request = AgentRequest(
        trial_id="stage-d-transport-canary",
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=120,
        environment={},
    )
    try:
        run = adapter.run(request)
    except Exception:
        # Do not expose exception text across the canary boundary.  A thrown
        # adapter error is a failed canary, not a reason to create Screen data.
        run = AgentRun(None, False, b"", b"adapter exception", 0, None, "infra")
    passed = False
    failure_stage: str | None = None
    failure_code: str | None = None
    failure_summary: str | None = None
    if run.stdout and not run.timed_out:
        try:
            parse_candidate_trial_output(run.stdout, channel_mode="rpc")
            passed = run.return_code == 0
            if not passed:
                failure_stage, failure_code, failure_summary = _failure_from_result(run)
        except (CaseContractError, TypeError, ValueError):
            evidence = classify_process_failure(
                stderr=b"candidate output contract invalid",
                return_code=2,
                timed_out=False,
            )
            failure_stage, failure_code, failure_summary = (
                evidence.stage,
                evidence.code,
                summary_digest(evidence),
            )
    else:
        failure_stage, failure_code, failure_summary = _failure_from_result(run)
    # Keep the internal summary out of the report; it is only a typed evidence
    # digest for future ledger integration and never contains raw stderr.
    del failure_summary
    body = {
        "record_type": "stage-d-transport-canary-v1",
        "experiment_generation": experiment_generation,
        "authorization_id": authorization_id,
        "passed": passed,
        "model_call_count": 1,
        "return_code": run.return_code,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "output_digest": _digest(run.stdout),
        "prompt_digest": _digest(prompt),
        "model": boundary["model"],
        "reasoning_effort": boundary["reasoning_effort"],
        "manifest_digest": permit.manifest_digest,
        "boundary_digest": permit.boundary_digest,
    }
    report_digest = _json_digest(body)
    result = TransportCanaryResult(
        experiment_generation=experiment_generation,
        authorization_id=authorization_id,
        passed=passed,
        model_call_count=1,
        return_code=run.return_code,
        failure_stage=failure_stage,
        failure_code=failure_code,
        output_digest=_digest(run.stdout),
        report_digest=report_digest,
    )
    _write_report(root, result, prompt_digest=_digest(prompt), permit=permit)
    return result


__all__ = [
    "TransportCanaryResult",
    "build_transport_canary_prompt",
    "run_transport_canary",
]
