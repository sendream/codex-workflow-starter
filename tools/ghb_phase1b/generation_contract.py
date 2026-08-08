"""Named Stage-D experiment-generation constants."""

from __future__ import annotations

import re
from dataclasses import dataclass


SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
SUCCESSOR_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
E3_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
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
    "HISTORICAL_SOL_HIGH_CONTRACT",
    "LEGACY_TERRA_GENERATION",
    "SOL_HIGH_CONTRACT",
    "SOL_HIGH_GENERATION",
    "SOL_HIGH_MODEL",
    "SOL_HIGH_REASONING_EFFORT",
    "SUCCESSOR_SOL_HIGH_GENERATION",
    "TERMINAL_SOL_HIGH_GENERATIONS",
    "LIVE_SOL_HIGH_GENERATION",
    "validate_live_generation_name",
    "validate_generation_name",
]
