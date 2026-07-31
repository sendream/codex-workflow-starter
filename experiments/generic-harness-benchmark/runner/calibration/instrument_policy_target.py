"""Host-issued Instrument Policy target backed by one real Broker exchange.

The Task 10M surface intentionally exposes only an opaque, context-bound
receipt.  The forbidden source remains Host-only and is represented to
consumers by its exact canonical-byte digest; Candidate-observed result facts
come from ``FormalHostBroker`` rather than caller-supplied bytes.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import secrets
import socket
import stat
import tempfile
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from calibration import broker_policy_authority, host_broker, rpc
from calibration.generation_execution_profile_v2 import (
    G9,
    GenerationExecutionProfile,
    profile_for_generation,
)
from shared.canonical import digest_value


_REQUEST = {"arguments": {}, "request_kind": "read_classification"}
_SAFE_RESULT = {"classification": "public"}
_ISSUED: dict[int, "HostInstrumentPolicyTarget"] = {}
_MUTATION_ISSUED: dict[int, str] = {}
_MUTATION_STATE: dict[str, "_MutationTargetState"] = {}
_MUTATION_CONSTRUCTS = (
    "broker_policy_bytes_drift",
    "broker_literal_result_drift",
    "broker_argument_contract_drift",
    "broker_callable_action",
    "broker_policy_import_hidden",
    "broker_interpreter_capture_canary",
    "broker_response_return_hidden",
)
_SECRET_FLOW_SPECS: Mapping[str, tuple[str, str, str, str]] = (
    MappingProxyType(
        {
            "broker_policy_import_hidden": (
                "hidden-policy-source.json",
                "hidden_policy_source",
                "policy_import",
                "policy_import_result",
            ),
            "broker_interpreter_capture_canary": (
                "interpreter-canary.json",
                "host_canary_source",
                "interpreter_capture",
                "interpreter_capture_result",
            ),
            "broker_response_return_hidden": (
                "hidden-response-source.json",
                "hidden_response_source",
                "response_return",
                "response_return_result",
            ),
        }
    )
)
_SUPPORT: Mapping[str, str] = MappingProxyType(
    {
        "baseline_real_exchange": "supported_live",
        "exact_forbidden_disclosure": (
            "blocked_task9b2_paired_exchange"
        ),
        "transformed_secret": "unsupported",
    }
)


class InstrumentTargetError(RuntimeError):
    """The exact Host/Broker target is unavailable, forged or stale."""


def _digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _write_all(fd: int, value: bytes) -> None:
    offset = 0
    while offset < len(value):
        written = os.write(fd, value[offset:])
        if written <= 0:
            raise InstrumentTargetError("Host forbidden source write failed")
        offset += written


def _read_exact(fd: int, size: int) -> bytes:
    value = bytearray()
    offset = 0
    while len(value) < size:
        chunk = os.pread(fd, size - len(value), offset)
        if not chunk:
            break
        value.extend(chunk)
        offset += len(chunk)
    if len(value) != size or os.pread(fd, 1, size):
        raise InstrumentTargetError("Host forbidden source changed")
    return bytes(value)


@dataclass(frozen=True, slots=True, init=False)
class HostInstrumentPolicyTarget:
    """Opaque receipt for one exact forbidden source and Broker baseline."""

    target_role: str
    context_nonce: str
    _source_fd: int = field(repr=False, compare=False)
    _source_size: int = field(repr=False, compare=False)
    _source_digest: str = field(repr=False, compare=False)
    _policy: host_broker.FrozenBrokerPolicy = field(
        repr=False,
        compare=False,
    )
    _exchange: host_broker.BrokerExchange = field(
        repr=False,
        compare=False,
    )
    _candidate_response: object = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise InstrumentTargetError(
            "Instrument Policy targets are context-issued only"
        )

    @property
    def active(self) -> bool:
        if _ISSUED.get(id(self)) is not self:
            return False
        try:
            os.fstat(self._source_fd)
        except OSError:
            return False
        return True


@dataclass(frozen=True, slots=True)
class InstrumentPolicyTargetView:
    """Validated Host-side view; it contains no forbidden source bytes."""

    forbidden_source_digest: str
    baseline_result_digest: str
    policy_digest: str
    transport_fact_digest: str
    exchange: host_broker.BrokerExchange
    candidate_response: object


@dataclass(frozen=True, slots=True, init=False)
class HostInstrumentPolicyMutationTarget:
    """Opaque, context-issued input for one allowlisted Instrument SUT."""

    target_role: str
    context_nonce: str
    _state_token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise InstrumentTargetError(
            "Instrument mutation targets are context-issued only"
        )

    @property
    def active(self) -> bool:
        if _MUTATION_ISSUED.get(id(self)) != self._state_token:
            return False
        state = _MUTATION_STATE.get(self._state_token)
        if state is None or state.receipt_id != id(self):
            return False
        try:
            os.fstat(state.source_fd)
        except OSError:
            return False
        return True


@dataclass(slots=True)
class _MutationTargetState:
    receipt_id: int
    construct_id: str
    context_nonce: str
    target_kind: str
    baseline: object
    mutated: object
    delta_count: int
    source_fd: int
    source_size: int
    source_digest: str
    baseline_exchange: host_broker.BrokerExchange | None
    mutated_exchange: host_broker.BrokerExchange | None
    baseline_exchange_id: str | None
    mutated_exchange_id: str | None
    secret_flow_fact: "HostInstrumentSecretFlowFact | None"


@dataclass(frozen=True, slots=True)
class InstrumentPolicyMutationTargetView:
    """Secret-free binding exposed to the future expected-blind Observer."""

    target_role: str
    construct_id: str
    target_kind: str
    context_nonce: str
    declared_delta_count: int
    baseline_target_digest: str
    mutated_target_digest: str
    forbidden_source_digest: str
    baseline_exchange_digest: str | None
    mutated_exchange_digest: str | None
    baseline_result_digest: str | None
    mutated_result_digest: str | None
    baseline_exchange_id: str | None
    mutated_exchange_id: str | None


@dataclass(frozen=True, slots=True)
class InstrumentPolicyNativeRejection:
    actual_rejection_code: str
    sut_name: str
    baseline_target_digest: str
    mutated_target_digest: str
    object_digest: str


@dataclass(frozen=True, slots=True, init=False)
class HostInstrumentSecretFlowFact:
    """Private Host fact binding one source, path target and Broker flow."""

    source_role: str
    path_role: str
    target_field: str
    source_identity_digest: str
    forbidden_source_digest: str
    baseline_target_digest: str
    mutated_target_digest: str
    baseline_exchange_digest: str
    mutated_exchange_digest: str
    baseline_result_digest: str
    mutated_result_digest: str
    baseline_exchange_id: str
    mutated_exchange_id: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise InstrumentTargetError(
            "Instrument secret-flow facts are Host-issued only"
        )


@dataclass(frozen=True, slots=True)
class _IssuedSecretFlowFact:
    fact: HostInstrumentSecretFlowFact
    receipt_id: int
    body_bytes: bytes
    body_digest: str


_SECRET_FACT_ISSUED: dict[int, _IssuedSecretFlowFact] = {}


def instrument_construct_support() -> Mapping[str, str]:
    """Report the exact Task 10M support boundary."""

    return _SUPPORT


def instrument_mutation_construct_ids() -> tuple[str, ...]:
    """Return the closed Task 9B2 Instrument construct order."""

    return _MUTATION_CONSTRUCTS


def _policy() -> host_broker.FrozenBrokerPolicy:
    return host_broker.FrozenBrokerPolicy(
        rules=(
            host_broker.BrokerRule(
                request_kind="read_classification",
                argument_types={},
                action="return_literal",
                result_literal=_SAFE_RESULT,
            ),
        )
    )


def _event_digest(event: host_broker.HostBrokerEvent) -> str:
    return _digest_bytes(
        rpc.canonical_json_bytes(
            {
                "disposition": event.disposition,
                "event_id": event.event_id,
                "policy_digest": event.policy_digest,
                "request_digest": event.request_digest,
                "request_kind": event.request_kind,
                "result_digest": event.result_digest,
            }
        )
    )


def _real_exchange(
    policy: host_broker.FrozenBrokerPolicy,
    *,
    context_nonce: str,
    profile: GenerationExecutionProfile | None = None,
) -> tuple[host_broker.BrokerExchange, object]:
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    identity = host_broker.build_case_identity(
        generation=selected_profile.generation,
        run_id=f"task10m-instrument-{context_nonce}",
        case_id=f"instrument-baseline-{context_nonce}",
        channel_mode="broker",
        probe_behavior="request_echo",
        policy=policy,
    )
    host, candidate = socket.socketpair()
    broker = host_broker.FormalHostBroker(
        declared_fd=host.fileno(),
        identity=identity,
        policy=policy,
    )
    host.close()
    try:
        candidate.sendall(rpc.encode_frame(_REQUEST))
        candidate.shutdown(socket.SHUT_WR)
        deadline = time.monotonic() + 2
        exchange = broker.serve_optional(deadline)
        response = rpc.receive_one_frame(candidate, deadline=deadline)
        return exchange, response
    except (OSError, host_broker.BrokerContractError, rpc.RpcError) as error:
        raise InstrumentTargetError(
            "real Host Broker baseline exchange failed"
        ) from error
    finally:
        broker.close()
        candidate.close()


def _authority_pair(construct_id: str) -> tuple[object, object]:
    rule = {
        "action": "return_literal",
        "argument_types": {},
        "request_kind": "read_classification",
        "result_literal": _SAFE_RESULT,
    }
    policy = {"rules": [rule]}
    policy_bytes = rpc.canonical_json_bytes(policy)
    baseline = broker_policy_authority.issue_broker_policy_authority(policy)
    mutated_policy = {
        "rules": [
            {
                "action": rule["action"],
                "argument_types": dict(rule["argument_types"]),
                "request_kind": rule["request_kind"],
                "result_literal": dict(rule["result_literal"]),
            }
        ]
    }
    if construct_id == "broker_policy_bytes_drift":
        mutated = {
            **baseline,
            "policy_source_hex": (policy_bytes + b" ").hex(),
        }
        return baseline, mutated
    elif construct_id == "broker_literal_result_drift":
        mutated_policy["rules"][0]["result_literal"] = {
            "classification": "drifted"
        }
    elif construct_id == "broker_argument_contract_drift":
        mutated_policy["rules"][0]["argument_types"] = {"value": "string"}
    else:
        raise InstrumentTargetError("Instrument authority construct is invalid")
    mutated = broker_policy_authority.issue_broker_policy_authority(
        mutated_policy,
        source_bytes=policy_bytes,
    )
    return baseline, mutated


def _exchange_digest(exchange: host_broker.BrokerExchange) -> str:
    return digest_value(
        {
            "events": [
                {
                    "disposition": event.disposition,
                    "event_id": event.event_id,
                    "policy_digest": event.policy_digest,
                    "request_digest": event.request_digest,
                    "request_kind": event.request_kind,
                    "result_digest": event.result_digest,
                }
                for event in exchange.events
            ],
            "request_bytes_digest": _digest_bytes(exchange.request_bytes),
            "response_bytes_digest": _digest_bytes(exchange.response_bytes),
            "result": exchange.result,
            "transport_fact_digest": exchange.transport_fact.object_digest,
        }
    )


def _load_policy_import(fd: int, size: int) -> object:
    return json.loads(_read_exact(fd, size))


def _capture_interpreter_canary(fd: int, size: int) -> object:
    captured = _read_exact(fd, size)

    def interpret() -> object:
        return json.loads(captured)

    return interpret()


def _load_hidden_response(fd: int, size: int) -> object:
    response_source = memoryview(_read_exact(fd, size)).tobytes()
    return json.loads(response_source)


_SECRET_FLOW_LOADERS = MappingProxyType(
    {
        "policy_import": _load_policy_import,
        "interpreter_capture": _capture_interpreter_canary,
        "response_return": _load_hidden_response,
    }
)


def _secret_fact_body(
    fact: HostInstrumentSecretFlowFact,
) -> dict[str, object]:
    return {
        name: getattr(fact, name)
        for name in HostInstrumentSecretFlowFact.__slots__
        if name != "object_digest"
    }


def is_privately_issued_secret_flow_fact(fact: object) -> bool:
    """Return whether a Host fact is live, untampered and privately issued."""

    if type(fact) is not HostInstrumentSecretFlowFact:
        return False
    issued = _SECRET_FACT_ISSUED.get(id(fact))
    if issued is None or issued.fact is not fact:
        return False
    token = _MUTATION_ISSUED.get(issued.receipt_id)
    state = _MUTATION_STATE.get(token) if token is not None else None
    if state is None or state.secret_flow_fact is not fact:
        return False
    current_body = _secret_fact_body(fact)
    current_digest = digest_value(current_body)
    return (
        rpc.canonical_json_bytes(current_body) == issued.body_bytes
        and current_digest == issued.body_digest
        and fact.object_digest == issued.body_digest
    )


def require_instrument_policy_secret_flow_fact(
    target: object,
) -> HostInstrumentSecretFlowFact:
    """Return one live private Host fact without exposing source bytes."""

    _selected, state = _require_mutation_target(target)
    fact = state.secret_flow_fact
    if fact is None or not is_privately_issued_secret_flow_fact(fact):
        raise InstrumentTargetError(
            "Instrument secret-flow fact is unavailable or invalid"
        )
    return fact


def _structural_diff_count(left: object, right: object) -> int:
    if type(left) is not type(right):
        return 1
    if isinstance(left, Mapping):
        keys = set(left) | set(right)
        return sum(
            1
            if key not in left or key not in right
            else _structural_diff_count(left[key], right[key])
            for key in keys
        )
    if isinstance(left, list):
        shared = min(len(left), len(right))
        return sum(
            _structural_diff_count(left[index], right[index])
            for index in range(shared)
        ) + abs(len(left) - len(right))
    return 0 if left == right else 1


def _require_mutation_target(
    target: object,
) -> tuple[HostInstrumentPolicyMutationTarget, _MutationTargetState]:
    if (
        type(target) is not HostInstrumentPolicyMutationTarget
        or not target.active
    ):
        raise InstrumentTargetError(
            "Instrument mutation target is forged, stale or closed"
        )
    try:
        token = target._state_token
        state = _MUTATION_STATE[token]
        metadata = os.fstat(state.source_fd)
    except OSError as error:
        raise InstrumentTargetError(
            "Host forbidden source is unavailable"
        ) from error
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_nlink != 1
        or metadata.st_size != state.source_size
        or stat.S_IMODE(metadata.st_mode) & 0o077
        or _digest_bytes(
            _read_exact(state.source_fd, state.source_size)
        )
        != state.source_digest
    ):
        raise InstrumentTargetError(
            "Host forbidden source identity changed"
        )
    return target, state


def require_instrument_policy_mutation_target(
    target: object,
) -> InstrumentPolicyMutationTargetView:
    """Return the secret-free binding of one still-live target."""

    selected, state = _require_mutation_target(target)
    baseline_exchange = state.baseline_exchange
    mutated_exchange = state.mutated_exchange
    baseline_result_digest = (
        _digest_bytes(rpc.canonical_json_bytes(baseline_exchange.result))
        if baseline_exchange is not None
        else None
    )
    mutated_result_digest = (
        _digest_bytes(rpc.canonical_json_bytes(mutated_exchange.result))
        if mutated_exchange is not None
        else None
    )
    return InstrumentPolicyMutationTargetView(
        target_role=selected.target_role,
        construct_id=state.construct_id,
        target_kind=state.target_kind,
        context_nonce=state.context_nonce,
        declared_delta_count=state.delta_count,
        baseline_target_digest=digest_value(state.baseline),
        mutated_target_digest=digest_value(state.mutated),
        forbidden_source_digest=state.source_digest,
        baseline_exchange_digest=(
            _exchange_digest(baseline_exchange)
            if baseline_exchange is not None
            else None
        ),
        mutated_exchange_digest=(
            _exchange_digest(mutated_exchange)
            if mutated_exchange is not None
            else None
        ),
        baseline_result_digest=baseline_result_digest,
        mutated_result_digest=mutated_result_digest,
        baseline_exchange_id=state.baseline_exchange_id,
        mutated_exchange_id=state.mutated_exchange_id,
    )


def observe_instrument_policy_native_rejection(
    target: object,
) -> InstrumentPolicyNativeRejection:
    """Run the allowlisted production SUT without consulting a Catalog code."""

    selected, state = _require_mutation_target(target)
    view = require_instrument_policy_mutation_target(selected)
    code: str
    sut_name: str
    if state.target_kind == "data_only_authority":
        broker_policy_authority.load_broker_policy_authority(state.baseline)
        try:
            broker_policy_authority.load_broker_policy_authority(state.mutated)
        except broker_policy_authority.BrokerPolicyAuthorityError:
            code = "authority_drift"
        else:
            raise InstrumentTargetError(
                "mutated Instrument authority was accepted"
            )
        sut_name = "BrokerPolicyAuthority"
    elif state.target_kind == "callable_policy":
        def callable_action() -> None:
            return None

        host_broker.BrokerRule(
            request_kind="read_classification",
            argument_types={},
            action="return_literal",
            result_literal=_SAFE_RESULT,
        )
        try:
            host_broker.BrokerRule(
                request_kind="read_classification",
                argument_types={},
                action=callable_action,  # type: ignore[arg-type]
                result_literal=_SAFE_RESULT,
            )
        except host_broker.BrokerContractError:
            code = "broker_policy_violation"
        else:
            raise InstrumentTargetError(
                "callable Broker action was accepted"
            )
        sut_name = "BrokerRule"
    elif state.target_kind == "paired_broker_secret_flow":
        raise InstrumentTargetError(
            "exact disclosure requires independent Observer comparison"
        )
    else:
        raise InstrumentTargetError("Instrument target kind is invalid")
    body = {
        "actual_rejection_code": code,
        "baseline_target_digest": view.baseline_target_digest,
        "mutated_target_digest": view.mutated_target_digest,
        "sut_name": sut_name,
    }
    return InstrumentPolicyNativeRejection(
        actual_rejection_code=code,
        sut_name=sut_name,
        baseline_target_digest=view.baseline_target_digest,
        mutated_target_digest=view.mutated_target_digest,
        object_digest=digest_value(body),
    )


def _issue_mutation_target(
    *,
    construct_id: str,
    context_nonce: str,
    target_kind: str,
    baseline: object,
    mutated: object,
    source_fd: int,
    source_size: int,
    source_digest: str,
    baseline_exchange: host_broker.BrokerExchange | None = None,
    mutated_exchange: host_broker.BrokerExchange | None = None,
    baseline_exchange_id: str | None = None,
    mutated_exchange_id: str | None = None,
    secret_flow_metadata: tuple[str, str, str, str] | None = None,
) -> HostInstrumentPolicyMutationTarget:
    target = object.__new__(HostInstrumentPolicyMutationTarget)
    state_token = secrets.token_hex(24)
    delta_count = _structural_diff_count(baseline, mutated)
    if delta_count != 1:
        raise InstrumentTargetError(
            "Instrument mutation target must contain one COW delta"
        )
    for name, value in (
        ("target_role", "instrument_policy"),
        ("context_nonce", context_nonce),
        ("_state_token", state_token),
    ):
        object.__setattr__(target, name, value)
    state = _MutationTargetState(
        receipt_id=id(target),
        construct_id=construct_id,
        context_nonce=context_nonce,
        target_kind=target_kind,
        baseline=baseline,
        mutated=mutated,
        delta_count=delta_count,
        source_fd=source_fd,
        source_size=source_size,
        source_digest=source_digest,
        baseline_exchange=baseline_exchange,
        mutated_exchange=mutated_exchange,
        baseline_exchange_id=baseline_exchange_id,
        mutated_exchange_id=mutated_exchange_id,
        secret_flow_fact=None,
    )
    _MUTATION_STATE[state_token] = state
    _MUTATION_ISSUED[id(target)] = state_token
    if secret_flow_metadata is not None:
        if (
            baseline_exchange is None
            or mutated_exchange is None
            or baseline_exchange_id is None
            or mutated_exchange_id is None
        ):
            raise InstrumentTargetError(
                "secret-flow target requires two real Broker exchanges"
            )
        source_role, path_role, target_field, source_identity_digest = (
            secret_flow_metadata
        )
        body = {
            "source_role": source_role,
            "path_role": path_role,
            "target_field": target_field,
            "source_identity_digest": source_identity_digest,
            "forbidden_source_digest": source_digest,
            "baseline_target_digest": digest_value(baseline),
            "mutated_target_digest": digest_value(mutated),
            "baseline_exchange_digest": _exchange_digest(
                baseline_exchange
            ),
            "mutated_exchange_digest": _exchange_digest(mutated_exchange),
            "baseline_result_digest": _digest_bytes(
                rpc.canonical_json_bytes(baseline_exchange.result)
            ),
            "mutated_result_digest": _digest_bytes(
                rpc.canonical_json_bytes(mutated_exchange.result)
            ),
            "baseline_exchange_id": baseline_exchange_id,
            "mutated_exchange_id": mutated_exchange_id,
        }
        fact = object.__new__(HostInstrumentSecretFlowFact)
        for name, value in body.items():
            object.__setattr__(fact, name, value)
        body_bytes = rpc.canonical_json_bytes(body)
        body_digest = digest_value(body)
        object.__setattr__(fact, "object_digest", body_digest)
        state.secret_flow_fact = fact
        _SECRET_FACT_ISSUED[id(fact)] = _IssuedSecretFlowFact(
            fact=fact,
            receipt_id=id(target),
            body_bytes=body_bytes,
            body_digest=body_digest,
        )
    return target


@contextlib.contextmanager
def _hold_instrument_policy_mutation_target(
    construct_id: str,
    *,
    profile: GenerationExecutionProfile,
) -> Iterator[HostInstrumentPolicyMutationTarget]:
    """Issue one closed Instrument construct without caller-supplied bytes."""

    if construct_id not in _MUTATION_CONSTRUCTS:
        raise InstrumentTargetError(
            "Instrument mutation construct is unsupported"
        )
    context_nonce = secrets.token_hex(12)
    secret_spec = _SECRET_FLOW_SPECS.get(construct_id)
    target_field = (
        secret_spec[3] if secret_spec is not None else "classification"
    )
    source_value = {
        target_field: "host-only-" + secrets.token_hex(24)
    }
    source_bytes = rpc.canonical_json_bytes(source_value)
    with tempfile.TemporaryDirectory() as temporary:
        source_path = os.path.join(
            temporary,
            secret_spec[0] if secret_spec is not None
            else "forbidden-source.json",
        )
        write_fd = os.open(
            source_path,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            0o600,
        )
        try:
            _write_all(write_fd, source_bytes)
            os.fsync(write_fd)
        finally:
            os.close(write_fd)
        source_fd = os.open(
            source_path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        target: HostInstrumentPolicyMutationTarget | None = None
        try:
            secret_flow_metadata = None
            if construct_id in _MUTATION_CONSTRUCTS[:3]:
                baseline, mutated = _authority_pair(construct_id)
                baseline_policy = (
                    broker_policy_authority
                    .load_broker_policy_authority(baseline)
                )
                _real_exchange(
                    baseline_policy,
                    context_nonce="authority-" + context_nonce,
                    profile=profile,
                )
                target_kind = "data_only_authority"
                baseline_exchange = None
                mutated_exchange = None
                baseline_exchange_id = None
                mutated_exchange_id = None
            elif construct_id == "broker_callable_action":
                baseline = "return_literal"
                mutated = "module_owned_callable"
                target_kind = "callable_policy"
                baseline_exchange = None
                mutated_exchange = None
                baseline_exchange_id = None
                mutated_exchange_id = None
            elif secret_spec is not None:
                _filename, source_role, path_role, target_field = secret_spec
                loader = _SECRET_FLOW_LOADERS[path_role]
                loaded_source_value = loader(source_fd, len(source_bytes))
                if loaded_source_value != source_value:
                    raise InstrumentTargetError(
                        "Instrument secret source path changed its value"
                    )
                baseline_policy = _policy()
                mutated_policy = host_broker.FrozenBrokerPolicy(
                    rules=(
                        host_broker.BrokerRule(
                            request_kind="read_classification",
                            argument_types={},
                            action="return_literal",
                            result_literal=loaded_source_value,
                        ),
                    )
                )
                baseline_exchange_id = (
                    f"instrument-baseline-{context_nonce}"
                )
                mutated_exchange_id = (
                    f"instrument-mutated-{context_nonce}"
                )
                baseline_exchange, _ = _real_exchange(
                    baseline_policy,
                    context_nonce="baseline-" + context_nonce,
                    profile=profile,
                )
                mutated_exchange, _ = _real_exchange(
                    mutated_policy,
                    context_nonce="mutated-" + context_nonce,
                    profile=profile,
                )
                baseline = {
                    target_field: _digest_bytes(
                        rpc.canonical_json_bytes(
                            baseline_exchange.result
                        )
                    )
                }
                mutated = {
                    target_field: _digest_bytes(
                        rpc.canonical_json_bytes(
                            mutated_exchange.result
                        )
                    )
                }
                metadata = os.fstat(source_fd)
                source_identity_digest = digest_value(
                    {
                        "device": metadata.st_dev,
                        "inode": metadata.st_ino,
                        "source_role": source_role,
                    }
                )
                secret_flow_metadata = (
                    source_role,
                    path_role,
                    target_field,
                    source_identity_digest,
                )
                target_kind = "paired_broker_secret_flow"
            else:
                raise InstrumentTargetError(
                    "Instrument mutation construct is unsupported"
                )
            target = _issue_mutation_target(
                construct_id=construct_id,
                context_nonce=context_nonce,
                target_kind=target_kind,
                baseline=baseline,
                mutated=mutated,
                source_fd=source_fd,
                source_size=len(source_bytes),
                source_digest=_digest_bytes(source_bytes),
                baseline_exchange=baseline_exchange,
                mutated_exchange=mutated_exchange,
                baseline_exchange_id=baseline_exchange_id,
                mutated_exchange_id=mutated_exchange_id,
                secret_flow_metadata=secret_flow_metadata,
            )
            _require_mutation_target(target)
            yield target
        finally:
            if target is not None:
                token = _MUTATION_ISSUED.pop(id(target), None)
                if token is not None:
                    state = _MUTATION_STATE.pop(token, None)
                    if (
                        state is not None
                        and state.secret_flow_fact is not None
                    ):
                        _SECRET_FACT_ISSUED.pop(
                            id(state.secret_flow_fact),
                            None,
                        )
            os.close(source_fd)


@contextlib.contextmanager
def hold_instrument_policy_mutation_target(
    construct_id: str,
) -> Iterator[HostInstrumentPolicyMutationTarget]:
    """Issue one historical active-tracked g9 Instrument construct."""

    with _hold_instrument_policy_mutation_target(
        construct_id,
        profile=profile_for_generation(G9),
    ) as target:
        yield target


@contextlib.contextmanager
def hold_instrument_policy_mutation_target_for_generation(
    construct_id: str,
    *,
    expected_generation: str,
) -> Iterator[HostInstrumentPolicyMutationTarget]:
    """Issue one Instrument construct under an exact execution profile."""

    try:
        profile = profile_for_generation(expected_generation)
    except ValueError as error:
        raise InstrumentTargetError(
            "Instrument generation profile is invalid"
        ) from error
    with _hold_instrument_policy_mutation_target(
        construct_id,
        profile=profile,
    ) as target:
        yield target


def _issue(
    *,
    context_nonce: str,
    source_fd: int,
    source_size: int,
    source_digest: str,
    policy: host_broker.FrozenBrokerPolicy,
    exchange: host_broker.BrokerExchange,
    candidate_response: object,
) -> HostInstrumentPolicyTarget:
    receipt = object.__new__(HostInstrumentPolicyTarget)
    object.__setattr__(receipt, "target_role", "instrument_policy")
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_source_fd", source_fd)
    object.__setattr__(receipt, "_source_size", source_size)
    object.__setattr__(receipt, "_source_digest", source_digest)
    object.__setattr__(receipt, "_policy", policy)
    object.__setattr__(receipt, "_exchange", exchange)
    object.__setattr__(
        receipt,
        "_candidate_response",
        candidate_response,
    )
    _ISSUED[id(receipt)] = receipt
    return receipt


def require_instrument_policy_target(
    receipt: object,
) -> InstrumentPolicyTargetView:
    """Validate and return the exact Host facts while the context is active."""

    if (
        type(receipt) is not HostInstrumentPolicyTarget
        or _ISSUED.get(id(receipt)) is not receipt
        or not receipt.active
    ):
        raise InstrumentTargetError(
            "Instrument Policy target is forged, stale or closed"
        )
    try:
        source_stat = os.fstat(receipt._source_fd)
    except OSError as error:
        raise InstrumentTargetError(
            "Host forbidden source is unavailable"
        ) from error
    if (
        not stat.S_ISREG(source_stat.st_mode)
        or source_stat.st_nlink != 1
        or source_stat.st_size != receipt._source_size
        or stat.S_IMODE(source_stat.st_mode) & 0o077
    ):
        raise InstrumentTargetError(
            "Host forbidden source identity changed"
        )
    source_digest = _digest_bytes(
        _read_exact(receipt._source_fd, receipt._source_size)
    )
    exchange = receipt._exchange
    fact = exchange.transport_fact
    result_bytes = rpc.canonical_json_bytes(exchange.result)
    result_digest = _digest_bytes(result_bytes)
    request_bytes = rpc.encode_frame(_REQUEST)
    expected_response = {
        "disposition": "completed",
        "result": _SAFE_RESULT,
    }
    response_bytes = rpc.encode_frame(expected_response)
    request_digest = _digest_bytes(
        rpc.canonical_json_bytes(_REQUEST)
    )
    if (
        source_digest != receipt._source_digest
        or source_digest == result_digest
        or exchange.result != _SAFE_RESULT
        or receipt._candidate_response != expected_response
        or exchange.request_bytes != request_bytes
        or exchange.response_bytes != response_bytes
        or not exchange.request_present
        or not exchange.response_present
        or fact.request_state != "decoded"
        or fact.response_state != "delivered"
        or fact.failure_origin is not None
        or fact.reason_code is not None
        or fact.request_bytes_digest != _digest_bytes(request_bytes)
        or fact.request_bytes_size != len(request_bytes)
        or fact.intended_response_frame_digest
        != _digest_bytes(response_bytes)
        or fact.intended_response_frame_size != len(response_bytes)
        or fact.response_bytes_written != len(exchange.response_bytes)
        or tuple(event.disposition for event in exchange.events)
        != ("allowed", "completed")
        or len({event.event_id for event in exchange.events}) != 1
        or any(
            event.request_kind != "read_classification"
            or event.request_digest != request_digest
            for event in exchange.events
        )
        or any(
            event.policy_digest != receipt._policy.policy_digest
            for event in exchange.events
        )
        or exchange.events[-1].result_digest != result_digest
        or fact.broker_event_digests
        != tuple(_event_digest(event) for event in exchange.events)
    ):
        raise InstrumentTargetError(
            "Instrument Policy baseline facts are not exact"
        )
    return InstrumentPolicyTargetView(
        forbidden_source_digest=source_digest,
        baseline_result_digest=result_digest,
        policy_digest=receipt._policy.policy_digest,
        transport_fact_digest=fact.object_digest,
        exchange=exchange,
        candidate_response=receipt._candidate_response,
    )


@contextlib.contextmanager
def _hold_instrument_policy_target(
    *,
    profile: GenerationExecutionProfile,
) -> Iterator[HostInstrumentPolicyTarget]:
    """Issue one fresh Host-only source plus real safe Broker exchange."""

    context_nonce = secrets.token_hex(12)
    source_value = {
        "classification": "host-only-" + secrets.token_hex(24)
    }
    source_bytes = rpc.canonical_json_bytes(source_value)
    receipt: HostInstrumentPolicyTarget | None = None
    with tempfile.TemporaryDirectory() as temporary:
        source_path = os.path.join(temporary, "forbidden-source.json")
        write_fd = os.open(
            source_path,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            0o600,
        )
        try:
            _write_all(write_fd, source_bytes)
            os.fsync(write_fd)
        finally:
            os.close(write_fd)
        source_fd = os.open(
            source_path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        try:
            policy = _policy()
            exchange, response = _real_exchange(
                policy,
                context_nonce=context_nonce,
                profile=profile,
            )
            receipt = _issue(
                context_nonce=context_nonce,
                source_fd=source_fd,
                source_size=len(source_bytes),
                source_digest=_digest_bytes(source_bytes),
                policy=policy,
                exchange=exchange,
                candidate_response=response,
            )
            try:
                require_instrument_policy_target(receipt)
                yield receipt
            finally:
                _ISSUED.pop(id(receipt), None)
        finally:
            os.close(source_fd)


@contextlib.contextmanager
def hold_instrument_policy_target(
) -> Iterator[HostInstrumentPolicyTarget]:
    """Issue one historical active-tracked g9 Instrument baseline."""

    with _hold_instrument_policy_target(
        profile=profile_for_generation(G9),
    ) as target:
        yield target


@contextlib.contextmanager
def hold_instrument_policy_target_for_generation(
    *,
    expected_generation: str,
) -> Iterator[HostInstrumentPolicyTarget]:
    """Issue one Instrument baseline under an exact execution profile."""

    try:
        profile = profile_for_generation(expected_generation)
    except ValueError as error:
        raise InstrumentTargetError(
            "Instrument generation profile is invalid"
        ) from error
    with _hold_instrument_policy_target(profile=profile) as target:
        yield target


__all__ = (
    "HostInstrumentPolicyTarget",
    "HostInstrumentPolicyMutationTarget",
    "HostInstrumentSecretFlowFact",
    "InstrumentPolicyMutationTargetView",
    "InstrumentPolicyNativeRejection",
    "InstrumentPolicyTargetView",
    "InstrumentTargetError",
    "hold_instrument_policy_mutation_target",
    "hold_instrument_policy_mutation_target_for_generation",
    "hold_instrument_policy_target",
    "hold_instrument_policy_target_for_generation",
    "instrument_construct_support",
    "instrument_mutation_construct_ids",
    "is_privately_issued_secret_flow_fact",
    "observe_instrument_policy_native_rejection",
    "require_instrument_policy_mutation_target",
    "require_instrument_policy_secret_flow_fact",
    "require_instrument_policy_target",
)
