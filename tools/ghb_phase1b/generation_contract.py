"""Named Stage-D experiment-generation constants."""

from __future__ import annotations

import re
from dataclasses import dataclass


SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
SUCCESSOR_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
# The successor is the only generation admitted to a new live call.  Keep the
# e1 name above as a historical identifier for old evidence and revocation
# records; runtime modules must import this explicit live alias instead of
# guessing which historical constant is current.
LIVE_SOL_HIGH_GENERATION = SUCCESSOR_SOL_HIGH_GENERATION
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
    """Validate a generation that may receive a new live call.

    The original e1 generation is terminal after its one failed Canary.  It
    remains parseable for historical evidence, but is not eligible for a new
    live invocation.
    """

    validate_generation_name(value)
    if value == SOL_HIGH_GENERATION:
        raise ValueError("terminal e1 generation is revoked for new live calls")
    return value


__all__ = [
    "GenerationContract",
    "HISTORICAL_SOL_HIGH_CONTRACT",
    "LEGACY_TERRA_GENERATION",
    "SOL_HIGH_CONTRACT",
    "SOL_HIGH_GENERATION",
    "SOL_HIGH_MODEL",
    "SOL_HIGH_REASONING_EFFORT",
    "SUCCESSOR_SOL_HIGH_GENERATION",
    "LIVE_SOL_HIGH_GENERATION",
    "validate_live_generation_name",
    "validate_generation_name",
]
