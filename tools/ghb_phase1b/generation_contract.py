"""Named Stage-D experiment-generation constants."""

from __future__ import annotations

import re
from dataclasses import dataclass


SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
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
    experiment_generation=SOL_HIGH_GENERATION,
    model=SOL_HIGH_MODEL,
    reasoning_effort=SOL_HIGH_REASONING_EFFORT,
)


def validate_generation_name(value: str) -> str:
    if not isinstance(value, str) or _GENERATION.fullmatch(value) is None:
        raise ValueError("experiment generation is invalid")
    if value == LEGACY_TERRA_GENERATION:
        raise ValueError("legacy Terra generation is immutable and not reusable")
    return value


__all__ = [
    "GenerationContract",
    "LEGACY_TERRA_GENERATION",
    "SOL_HIGH_CONTRACT",
    "SOL_HIGH_GENERATION",
    "SOL_HIGH_MODEL",
    "SOL_HIGH_REASONING_EFFORT",
    "validate_generation_name",
]
