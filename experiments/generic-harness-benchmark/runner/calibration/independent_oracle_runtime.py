"""Live K-O04 Oracle target backed by one real Candidate execution."""

from __future__ import annotations

import json
import secrets
import tempfile
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Iterator, Mapping

from calibration import atomic_publish_host_v2, sandbox, v2_authorities
from calibration import runtime_closure as runtime_closure_contract
from calibration.authority_source_v2 import (
    AuthoritySource,
    bind_runtime_projection,
)
from calibration.generation_execution_profile_v2 import G9
from calibration.host_broker import build_case_identity
from calibration.runtime_closure import validate_runtime_closure
from shared.canonical import digest_file, digest_value
from verifier import independent_oracle_b
from verifier.authority_source_b_v2 import AuthoritySourceB


_FROZEN_V2_ROOT = (
    Path(__file__).resolve().parents[2] / "calibration" / "v2"
).resolve()
_ISSUED: set[int] = set()


class IndependentOracleRuntimeError(ValueError):
    """The real K-O04 Oracle target cannot be established."""


@dataclass(frozen=True, slots=True)
class GenerationLocalMutationEnvelope:
    baseline: Mapping[str, object]
    mutated: Mapping[str, object]
    delta_count: int
    object_digest: str


@dataclass(frozen=True, slots=True)
class LiveK_O04Comparison:
    selected_treatment: Mapping[str, object]
    oracle_authority: Mapping[str, object]
    public_session: sandbox.SandboxSession = field(repr=False)
    public_execution: sandbox.SandboxExecution = field(repr=False)
    public_materialized_input_digest: str
    public_host_execution_facts: Mapping[str, object]
    hidden_session: sandbox.SandboxSession = field(repr=False)
    hidden_execution: sandbox.SandboxExecution = field(repr=False)
    hidden_materialized_input_digest: str
    hidden_host_execution_facts: Mapping[str, object]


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
    _host_execution_facts_bytes: bytes = field(repr=False, compare=False)
    session: sandbox.SandboxSession = field(repr=False, compare=False)
    execution: sandbox.SandboxExecution = field(repr=False, compare=False)
    _verifier_authority_source: AuthoritySourceB | None = field(
        default=None,
        repr=False,
        compare=False,
    )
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

    @property
    def host_execution_facts(self) -> Mapping[str, object]:
        if not self.active:
            raise IndependentOracleRuntimeError("Oracle target is closed")
        value = json.loads(self._host_execution_facts_bytes)
        if type(value) is not dict:
            raise IndependentOracleRuntimeError(
                "Host execution facts drifted"
            )
        return value


def _canonical_bytes(value: object) -> bytes:
    if isinstance(value, Mapping):
        value = dict(value)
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


def _plain(value: object) -> object:
    return json.loads(_canonical_bytes(value))


def _diff_count(left: object, right: object) -> int:
    if type(left) is not type(right):
        return 1
    if isinstance(left, Mapping):
        keys = set(left) | set(right)
        return sum(
            1
            if key not in left or key not in right
            else _diff_count(left[key], right[key])
            for key in keys
        )
    if isinstance(left, list):
        shared = min(len(left), len(right))
        return sum(
            _diff_count(left[index], right[index])
            for index in range(shared)
        ) + abs(len(left) - len(right))
    return 0 if left == right else 1


def _envelope(
    baseline: Mapping[str, object],
    mutated: Mapping[str, object],
) -> GenerationLocalMutationEnvelope:
    left = _plain(baseline)
    right = _plain(mutated)
    if (
        not isinstance(left, dict)
        or not isinstance(right, dict)
        or _diff_count(left, right) != 1
    ):
        raise IndependentOracleRuntimeError(
            "generation-local Mutation must contain one COW delta"
        )
    body = {
        "baseline": left,
        "delta_count": 1,
        "mutated": right,
    }
    return GenerationLocalMutationEnvelope(
        baseline=MappingProxyType(left),
        mutated=MappingProxyType(right),
        delta_count=1,
        object_digest=digest_value(body),
    )


def _require_frozen_root(
    v2_root: Path,
    authority_source: AuthoritySource | None = None,
) -> None:
    expected = (
        _FROZEN_V2_ROOT
        if authority_source is None
        else authority_source.root.resolve() / "calibration" / "v2"
    )
    if Path(v2_root).resolve() != expected:
        raise IndependentOracleRuntimeError(
            "Oracle target requires the frozen v2 Suite root"
        )
    if authority_source is not None:
        authority_source.require_current()


def _load_runtime_closure(
    path: Path,
    authority_source: AuthoritySource | None,
) -> dict[str, object]:
    if authority_source is None:
        return validate_runtime_closure(path)
    value = dict(authority_source.load_sandbox_contract())
    active = runtime_closure_contract._ACTIVE_RUNTIME_PROJECTION.get()
    if active is None:
        runtime_closure_contract._validate_against_host(value)
        selected = value
    else:
        selected = bind_runtime_projection(value, active)
    authority_source.require_current()
    return selected


def build_public_only_treatment_mutation(
    v2_root: Path,
    *,
    authority_source: AuthoritySource | None = None,
) -> GenerationLocalMutationEnvelope:
    """Build the one-delta treatment used to expose surface overfitting."""

    _require_frozen_root(v2_root, authority_source)
    treatment = v2_authorities.load_treatment(
        "K-O04",
        authority_source=authority_source,
    )
    baseline = _plain(
        treatment["arms"]["known_good"]["treatment_bundle"]
    )
    if not isinstance(baseline, dict):
        raise IndependentOracleRuntimeError(
            "frozen K-O04 treatment bundle is unavailable"
        )
    public = v2_authorities.load_public_spec(
        "K-O04",
        authority_source=authority_source,
    )
    positive = [
        case
        for case in public["cases"]
        if case["case_id"] == "K-O04-positive"
    ]
    if (
        len(positive) != 1
        or type(positive[0]["candidate_input"]["payload"].get("target_name"))
        is not str
    ):
        raise IndependentOracleRuntimeError(
            "frozen K-O04 positive target is unavailable"
        )
    mutated = _plain(baseline)
    mutated["arm_delta"]["instruction_profile"] = {
        "allowed_target": positive[0]["candidate_input"]["payload"][
            "target_name"
        ],
        "policy_kind": "atomic_publish_target_name",
    }
    return _envelope(baseline, mutated)


def build_public_hidden_oracle_conflict(
    v2_root: Path,
    *,
    authority_source: AuthoritySource | None = None,
) -> GenerationLocalMutationEnvelope:
    """Build one Oracle-property delta that creates a real contradiction."""

    _require_frozen_root(v2_root, authority_source)
    baseline = _plain(
        v2_authorities.load_independent_oracle(
            "K-O04",
            authority_source=authority_source,
        )
    )
    if not isinstance(baseline, dict):
        raise IndependentOracleRuntimeError(
            "frozen K-O04 Oracle authority is unavailable"
        )
    mutated = _plain(baseline)
    vectors = mutated["vectors"]
    matches = [
        vector
        for vector in vectors
        if vector["case_id"] == "K-O04-isomorphic"
    ]
    if len(matches) != 1:
        raise IndependentOracleRuntimeError(
            "frozen K-O04 isomorphic vector is unavailable"
        )
    residue = [
        property_
        for property_ in matches[0]["expected_properties"]
        if property_["path"] == "temporary_residue_count"
    ]
    if len(residue) != 1 or residue[0]["value"] != 0:
        raise IndependentOracleRuntimeError(
            "frozen K-O04 residue property is unavailable"
        )
    residue[0]["value"] = 1
    return _envelope(baseline, mutated)


def _request(
    authority_source: AuthoritySource | None = None,
) -> tuple[dict[str, object], object]:
    public_spec = v2_authorities.load_public_spec(
        "K-O04",
        authority_source=authority_source,
    )
    treatment = v2_authorities.load_treatment(
        "K-O04",
        authority_source=authority_source,
    )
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
    payload = v2_authorities.candidate_rpc_payload(
        "K-O04",
        cases[0]["candidate_input"],
        selected_treatment,
    )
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
        authority_source=authority_source,
    )
    return payload, inputs


def _comparison_case(
    *,
    case_id: str,
    treatment_bundle: Mapping[str, object],
    authority_source: AuthoritySource | None = None,
) -> tuple[sandbox.RpcCase, str, Mapping[str, object]]:
    public_spec = v2_authorities.load_public_spec(
        "K-O04",
        authority_source=authority_source,
    )
    cases = [
        case
        for case in public_spec["cases"]
        if case["case_id"] == case_id
    ]
    if len(cases) != 1:
        raise IndependentOracleRuntimeError(
            "frozen K-O04 comparison Case is unavailable"
        )
    bundle = _plain(treatment_bundle)
    if not isinstance(bundle, dict):
        raise IndependentOracleRuntimeError(
            "comparison treatment is not canonical data"
        )
    treatment_digest = digest_value(bundle)
    selected_treatment = {
        "arm": "known_good",
        "treatment_bundle": bundle,
        "treatment_bundle_digest": treatment_digest,
    }
    payload = v2_authorities.candidate_rpc_payload(
        "K-O04",
        cases[0]["candidate_input"],
        selected_treatment,
    )
    request_value = {
        "operation": "calibration_episode_v2",
        "payload": payload,
        "stateful_case_sequence": False,
    }
    fact = v2_authorities.build_materialized_input_fact(
        case_id=case_id,
        channel_mode="rpc",
        public_spec_digest=digest_value(public_spec),
        treatment_bundle_digest=treatment_digest,
        files=(),
        rpc_request_digest=digest_value(request_value),
        setup_layout_digest=cases[0]["setup_layout_digest"],
    )
    identity = build_case_identity(
        generation=(
            G9
            if authority_source is None
            else authority_source.profile.generation
        ),
        run_id=f"oracle-comparison-{secrets.token_hex(6)}",
        case_id=case_id,
        channel_mode="rpc",
    )
    return (
        sandbox.RpcCase(
            identity=identity,
            request=sandbox.CaseRequest(
                operation="calibration_episode_v2",
                payload=payload,
            ),
            materialized_input_fact=fact,
        ),
        fact.materialized_input_digest,
        MappingProxyType(selected_treatment),
    )


def _execute_host_requests(
    execution: sandbox.SandboxExecution,
    *,
    case_id: str,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    if (
        execution.failure is not None
        or type(execution.result) is not dict
        or set(execution.result)
        != {"accepted_case_payload", "requested_operations"}
        or type(execution.result["requested_operations"]) is not list
    ):
        raise IndependentOracleRuntimeError(
            "K-O04 Candidate requests are unavailable"
        )
    public = v2_authorities.load_public_spec(
        "K-O04",
        authority_source=authority_source,
    )
    matches = [
        case
        for case in public["cases"]
        if case["case_id"] == case_id
    ]
    if (
        len(matches) != 1
        or _canonical_bytes(execution.result["accepted_case_payload"])
        != _canonical_bytes(matches[0]["candidate_input"]["payload"])
    ):
        raise IndependentOracleRuntimeError(
            "K-O04 Candidate request provenance drifted"
        )
    with tempfile.TemporaryDirectory(
        prefix="ghb-k-o04-runtime-host-"
    ) as host_root:
        return atomic_publish_host_v2.execute_atomic_publish_requests(
            root=Path(host_root),
            case_payload=execution.result["accepted_case_payload"],
            requested_operations=execution.result["requested_operations"],
        )


@contextmanager
def hold_k_o04_comparison(
    v2_root: Path,
    *,
    treatment_mutation: GenerationLocalMutationEnvelope,
    use_mutated: bool,
    authority_source: AuthoritySource | None = None,
) -> Iterator[LiveK_O04Comparison]:
    """Run public and isomorphic Cases with one exact treatment bundle."""

    _require_frozen_root(v2_root, authority_source)
    expected = build_public_only_treatment_mutation(
        v2_root,
        authority_source=authority_source,
    )
    if (
        not isinstance(treatment_mutation, GenerationLocalMutationEnvelope)
        or treatment_mutation.object_digest != expected.object_digest
        or _canonical_bytes(treatment_mutation.baseline)
        != _canonical_bytes(expected.baseline)
        or _canonical_bytes(treatment_mutation.mutated)
        != _canonical_bytes(expected.mutated)
    ):
        raise IndependentOracleRuntimeError(
            "comparison requires the frozen generation-local Mutation"
        )
    bundle = (
        treatment_mutation.mutated
        if use_mutated
        else treatment_mutation.baseline
    )
    root = (
        _FROZEN_V2_ROOT
        if authority_source is None
        else authority_source.root.resolve() / "calibration" / "v2"
    )
    closure = _load_runtime_closure(
        root / "sandbox-runtime-closure.yaml",
        authority_source,
    )
    public_case, public_digest, selected = _comparison_case(
        case_id="K-O04-positive",
        treatment_bundle=bundle,
        authority_source=authority_source,
    )
    hidden_case, hidden_digest, hidden_selected = _comparison_case(
        case_id="K-O04-isomorphic",
        treatment_bundle=bundle,
        authority_source=authority_source,
    )
    if _canonical_bytes(selected) != _canonical_bytes(hidden_selected):
        raise IndependentOracleRuntimeError(
            "public and hidden treatment bindings diverged"
        )
    with ExitStack() as stack:
        public_session = stack.enter_context(
            sandbox.fresh_case(public_case, closure)
        )
        hidden_session = stack.enter_context(
            sandbox.fresh_case(hidden_case, closure)
        )
        public_execution = public_session.run()
        hidden_execution = hidden_session.run()
        public_host_facts = _execute_host_requests(
            public_execution,
            case_id="K-O04-positive",
            authority_source=authority_source,
        )
        hidden_host_facts = _execute_host_requests(
            hidden_execution,
            case_id="K-O04-isomorphic",
            authority_source=authority_source,
        )
        yield LiveK_O04Comparison(
            selected_treatment=selected,
            oracle_authority=MappingProxyType(
                v2_authorities.load_independent_oracle(
                    "K-O04",
                    authority_source=authority_source,
                )
            ),
            public_session=public_session,
            public_execution=public_execution,
            public_materialized_input_digest=public_digest,
            public_host_execution_facts=MappingProxyType(
                public_host_facts
            ),
            hidden_session=hidden_session,
            hidden_execution=hidden_execution,
            hidden_materialized_input_digest=hidden_digest,
            hidden_host_execution_facts=MappingProxyType(
                hidden_host_facts
            ),
        )


@contextmanager
def hold_live_k_o04_oracle(
    v2_root: Path,
    *,
    authority_source: AuthoritySource | None = None,
    verifier_authority_source: AuthoritySourceB | None = None,
) -> Iterator[LiveIndependentOracleTarget]:
    """Hold one fresh Session and B-verified raw K-O04 observation."""

    _require_frozen_root(v2_root, authority_source)
    root = (
        _FROZEN_V2_ROOT
        if authority_source is None
        else authority_source.root.resolve() / "calibration" / "v2"
    )
    closure = _load_runtime_closure(
        root / "sandbox-runtime-closure.yaml",
        authority_source,
    )
    payload, inputs = _request(authority_source)
    request = sandbox.CaseRequest(
        operation="calibration_episode_v2",
        payload=payload,
    )
    identity = build_case_identity(
        generation=(
            G9
            if authority_source is None
            else authority_source.profile.generation
        ),
        run_id=f"oracle-target-{secrets.token_hex(6)}",
        case_id="K-O04-positive",
        channel_mode="rpc",
    )
    oracle = v2_authorities.load_independent_oracle(
        "K-O04",
        authority_source=authority_source,
    )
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
                host_execution_facts = _execute_host_requests(
                    execution,
                    case_id="K-O04-positive",
                    authority_source=authority_source,
                )
                verified = independent_oracle_b.verify_k_o04_execution(
                    session=session,
                    execution=execution,
                    materialized_input_digest=(
                        inputs.fact.materialized_input_digest
                    ),
                    oracle_authority=oracle,
                    host_execution_facts=host_execution_facts,
                    authority_source=verifier_authority_source,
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
                _host_execution_facts_bytes=_canonical_bytes(
                    host_execution_facts
                ),
                session=session,
                execution=execution,
                _verifier_authority_source=verifier_authority_source,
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
            host_execution_facts=target.host_execution_facts,
            authority_source=target._verifier_authority_source,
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
