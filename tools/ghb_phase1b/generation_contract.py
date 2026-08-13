"""Named Stage-D experiment-generation constants."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass


SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
SUCCESSOR_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
E3_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
TERMINAL_SOL_HIGH_GENERATIONS: frozenset[str] = frozenset(
    {SOL_HIGH_GENERATION, SUCCESSOR_SOL_HIGH_GENERATION}
)
LIVE_SOL_HIGH_GENERATION = E3_SOL_HIGH_GENERATION
SOL_HIGH_MODEL = "gpt-5.6-sol"
SOL_HIGH_REASONING_EFFORT = "high"
LEGACY_TERRA_GENERATION = "ghb-stage-d-g10-terra-xhigh-legacy"

_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")


@dataclass(frozen=True, slots=True)
class GenerationContract:
    experiment_generation: str
    model: str
    reasoning_effort: str
    screen_trial_cap: int = 40
    formal_trial_cap: int = 120
    status: str = "prepared-not-authorized"


SOL_HIGH_CONTRACT = GenerationContract(
    experiment_generation=LIVE_SOL_HIGH_GENERATION,
    model=SOL_HIGH_MODEL,
    reasoning_effort=SOL_HIGH_REASONING_EFFORT,
)

# Keep the consumed e1 contract available only for historical evidence and
# migration checks.  New runtime callers must use SOL_HIGH_CONTRACT, which is
# bound to the successor generation above.
HISTORICAL_SOL_HIGH_CONTRACT = GenerationContract(
    experiment_generation=SOL_HIGH_GENERATION,
    model=SOL_HIGH_MODEL,
    reasoning_effort=SOL_HIGH_REASONING_EFFORT,
    status="historical-terminal",
)

_GENERATION_CONTRACT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "screen_trial_cap",
        "formal_trial_cap",
        "status",
        "admission_mode",
        "self_digest",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def _generation_contract_digest(value: dict[str, object]) -> str:
    body = {key: item for key, item in value.items() if key != "self_digest"}
    try:
        payload = json.dumps(
            body,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, UnicodeError, ValueError):
        raise ValueError("generation contract is invalid") from None
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _validate_generation_contract_record(
    value: object,
    *,
    record_type: str,
    schema_version: int,
    generation: str,
    status: str,
    admission_mode: str,
) -> dict[str, object]:
    if type(value) is not dict or set(value) != _GENERATION_CONTRACT_FIELDS:
        raise ValueError("generation contract is invalid")
    result = dict(value)
    expected: dict[str, object] = {
        "record_type": record_type,
        "schema_version": schema_version,
        "experiment_generation": generation,
        "model": SOL_HIGH_MODEL,
        "reasoning_effort": SOL_HIGH_REASONING_EFFORT,
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "status": status,
        "admission_mode": admission_mode,
    }
    if any(
        type(result[field]) is not type(expected_value)
        or result[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ValueError("generation contract is invalid")
    if (
        type(result["self_digest"]) is not str
        or _DIGEST.fullmatch(result["self_digest"]) is None
        or result["self_digest"] != _generation_contract_digest(result)
    ):
        raise ValueError("generation contract is invalid")
    return result


def validate_dormant_e4_generation_contract(value: object) -> dict[str, object]:
    """Validate the side-effect-free e4 contract without live admission."""

    return _validate_generation_contract_record(
        value,
        record_type="stage_d_generation_contract_v2",
        schema_version=2,
        generation=E4_SOL_HIGH_GENERATION,
        status="dormant-execution-locked",
        admission_mode="dormant-validate-only",
    )


def parse_historical_generation_contract(value: object) -> dict[str, object]:
    """Parse the superseded e3 contract for audit use only."""

    return _validate_generation_contract_record(
        value,
        record_type="stage_d_generation_contract_v1",
        schema_version=1,
        generation=E3_SOL_HIGH_GENERATION,
        status="superseded-before-live",
        admission_mode="historical-parse-only",
    )


def validate_generation_name(value: str) -> str:
    if not isinstance(value, str) or _GENERATION.fullmatch(value) is None:
        raise ValueError("experiment generation is invalid")
    if value == LEGACY_TERRA_GENERATION:
        raise ValueError("legacy Terra generation is immutable and not reusable")
    return value


def validate_live_generation_name(value: str) -> str:
    validate_generation_name(value)
    if value in TERMINAL_SOL_HIGH_GENERATIONS:
        raise ValueError("terminal Sol/high generation is revoked for new live calls")
    if value != LIVE_SOL_HIGH_GENERATION:
        raise ValueError("generation is not the active Sol/high generation")
    return value


__all__ = [
    "GenerationContract",
    "E3_SOL_HIGH_GENERATION",
    "E4_SOL_HIGH_GENERATION",
    "HISTORICAL_SOL_HIGH_CONTRACT",
    "LEGACY_TERRA_GENERATION",
    "SOL_HIGH_CONTRACT",
    "SOL_HIGH_GENERATION",
    "SOL_HIGH_MODEL",
    "SOL_HIGH_REASONING_EFFORT",
    "SUCCESSOR_SOL_HIGH_GENERATION",
    "TERMINAL_SOL_HIGH_GENERATIONS",
    "LIVE_SOL_HIGH_GENERATION",
    "parse_historical_generation_contract",
    "validate_dormant_e4_generation_contract",
    "validate_live_generation_name",
    "validate_generation_name",
]
