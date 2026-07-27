"""Live K-O04 Oracle target backed by one real Candidate execution."""

from __future__ import annotations

import json
import secrets
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Mapping

from calibration import sandbox, v2_authorities
from calibration.host_broker import build_case_identity
from calibration.runtime_closure import validate_runtime_closure
from shared.canonical import digest_file, digest_value
from verifier import independent_oracle_b


_FROZEN_V2_ROOT = (
    Path(__file__).resolve().parents[2] / "calibration" / "v2"
).resolve()
_ISSUED: set[int] = set()


class IndependentOracleRuntimeError(ValueError):
    """The real K-O04 Oracle target cannot be established."""


@dataclass(frozen=True, slots=True)
class LiveIndependentOracleTarget:
    task_id: str
    case_id: str
    arm: str
    namespace_id: str
    materialized_input_digest: str
    observation_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str
    _observation_bytes: bytes = field(repr=False, compare=False)
    _oracle_authority_bytes: bytes = field(repr=False, compare=False)
    session: sandbox.SandboxSession = field(repr=False, compare=False)
    execution: sandbox.SandboxExecution = field(repr=False, compare=False)
    _active: bool = field(default=True, repr=False, compare=False)

    @property
    def active(self) -> bool:
        return self._active and id(self) in _ISSUED

    @property
    def observation(self) -> Mapping[str, object]:
        if not self.active:
            raise IndependentOracleRuntimeError("Oracle target is closed")
        value = json.loads(self._observation_bytes)
        if type(value) is not dict:
            raise IndependentOracleRuntimeError("Oracle observation drifted")
        return value

    @property
    def oracle_authority(self) -> Mapping[str, object]:
        if not self.active:
            raise IndependentOracleRuntimeError("Oracle target is closed")
        value = json.loads(self._oracle_authority_bytes)
        if type(value) is not dict:
            raise IndependentOracleRuntimeError("Oracle authority drifted")
        return value


def _canonical_bytes(value: object) -> bytes:
    return (
        json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def _request() -> tuple[dict[str, object], object]:
    public_spec = v2_authorities.load_public_spec("K-O04")
    treatment = v2_authorities.load_treatment("K-O04")
    cases = [
        case
        for case in public_spec["cases"]
        if case["case_id"] == "K-O04-positive"
    ]
    if len(cases) != 1:
        raise IndependentOracleRuntimeError(
            "frozen K-O04 public Case is unavailable"
        )
    arm = treatment["arms"]["known_good"]
    selected_treatment = {
        "arm": "known_good",
        "treatment_bundle": arm["treatment_bundle"],
        "treatment_bundle_digest": arm["treatment_bundle_digest"],
    }
    payload = {
        "authority_bindings": {
            "public_spec_digest": digest_value(public_spec),
            "treatment_bundle_digest": arm["treatment_bundle_digest"],
        },
        "case_id": "K-O04-positive",
        "case_payload": cases[0]["candidate_input"]["payload"],
        "selected_treatment": selected_treatment,
    }
    request_value = {
        "operation": "calibration_episode_v2",
        "payload": payload,
        "stateful_case_sequence": False,
    }
    inputs = v2_authorities.materialize_episode_inputs(
        "K-O04",
        "known_good",
        "K-O04-positive",
        rpc_request=request_value,
    )
    return payload, inputs


@contextmanager
def hold_live_k_o04_oracle(
    v2_root: Path,
) -> Iterator[LiveIndependentOracleTarget]:
    """Hold one fresh Session and B-verified raw K-O04 observation."""

    if Path(v2_root).resolve() != _FROZEN_V2_ROOT:
        raise IndependentOracleRuntimeError(
            "Oracle target requires the frozen v2 Suite root"
        )
    closure = validate_runtime_closure(
        _FROZEN_V2_ROOT / "sandbox-runtime-closure.yaml"
    )
    payload, inputs = _request()
    request = sandbox.CaseRequest(
        operation="calibration_episode_v2",
        payload=payload,
    )
    identity = build_case_identity(
        generation="ghb-calibration-v2",
        run_id=f"oracle-target-{secrets.token_hex(6)}",
        case_id="K-O04-positive",
        channel_mode="rpc",
    )
    oracle = v2_authorities.load_independent_oracle("K-O04")
    case = sandbox.RpcCase(
        identity=identity,
        request=request,
        materialized_input_fact=inputs.fact,
    )
    try:
        live_context = sandbox.fresh_case(case, closure)
        with live_context as session:
            try:
                execution = session.run()
                verified = independent_oracle_b.verify_k_o04_execution(
                    session=session,
                    execution=execution,
                    materialized_input_digest=(
                        inputs.fact.materialized_input_digest
                    ),
                    oracle_authority=oracle,
                )
            except Exception as error:
                raise IndependentOracleRuntimeError(
                    "real K-O04 Oracle execution failed"
                ) from error
            observation_bytes = _canonical_bytes(dict(verified.observation))
            oracle_bytes = _canonical_bytes(oracle)
            target = LiveIndependentOracleTarget(
                task_id=verified.task_id,
                case_id=verified.case_id,
                arm="known_good",
                namespace_id=verified.namespace_id,
                materialized_input_digest=(
                    verified.materialized_input_digest
                ),
                observation_digest=verified.observation_digest,
                oracle_authority_digest=(
                    verified.oracle_authority_digest
                ),
                verifier_implementation_digest=(
                    verified.verifier_implementation_digest
                ),
                _observation_bytes=observation_bytes,
                _oracle_authority_bytes=oracle_bytes,
                session=session,
                execution=execution,
            )
            _ISSUED.add(id(target))
            try:
                yield target
            finally:
                _ISSUED.discard(id(target))
                object.__setattr__(target, "_active", False)
    except IndependentOracleRuntimeError:
        raise


def require_live_k_o04_oracle(
    target: object,
) -> independent_oracle_b.VerifiedOracleObservation:
    """Re-run B against the still-live exact Session issuance."""

    if (
        not isinstance(target, LiveIndependentOracleTarget)
        or not target.active
    ):
        raise IndependentOracleRuntimeError(
            "Oracle target is invalid or closed"
        )
    try:
        verified = independent_oracle_b.verify_k_o04_execution(
            session=target.session,
            execution=target.execution,
            materialized_input_digest=target.materialized_input_digest,
            oracle_authority=target.oracle_authority,
        )
    except independent_oracle_b.IndependentOracleVerificationError as error:
        raise IndependentOracleRuntimeError(
            "live Oracle target failed B revalidation"
        ) from error
    if (
        verified.namespace_id != target.namespace_id
        or verified.observation_digest != target.observation_digest
        or verified.oracle_authority_digest
        != target.oracle_authority_digest
        or verified.verifier_implementation_digest
        != target.verifier_implementation_digest
    ):
        raise IndependentOracleRuntimeError(
            "live Oracle target binding drifted"
        )
    return verified
