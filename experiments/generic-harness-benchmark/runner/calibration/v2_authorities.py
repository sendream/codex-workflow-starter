"""Host-owned v2 calibration authority loading and input materialization."""

from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_value,
    load_object,
)


TASK_IDS = frozenset(
    {
        "K-C01",
        "K-C02",
        "K-C03",
        "K-C04",
        "K-O01",
        "K-O02",
        "K-O03",
        "K-O04",
    }
)
_V2_ROOT = Path(__file__).resolve().parents[2] / "calibration" / "v2"
_DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}\Z")
_PUBLIC_FIELDS = frozenset(
    {
        "authority_kind",
        "cases",
        "critical_gate",
        "environment_digest",
        "resource_budget_digest",
        "schema_version",
        "setup_layout",
        "suite_generation",
        "task_id",
        "task_kind",
        "tool_capability_digest",
    }
)
_CASE_FIELDS = frozenset(
    {
        "broker_policy_digest",
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "setup_layout_digest",
    }
)
_LAYOUT_FIELDS = frozenset(
    {
        "destination",
        "executable",
        "role",
        "source_authority_role",
    }
)
_CRITICAL_TASKS = frozenset({"K-O04", "K-C02", "K-C03", "K-C04"})
ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
_TREATMENT_FIELDS = frozenset(
    {
        "arms",
        "authority_kind",
        "schema_version",
        "suite_generation",
        "task_id",
    }
)
_ARM_FIELDS = frozenset(
    {
        "arm",
        "treatment_bundle",
        "treatment_bundle_digest",
    }
)
_BUNDLE_FIELDS = frozenset(
    {
        "arm_delta",
        "declared_direct_dependencies",
        "runner_owned_metadata_only",
    }
)
_ARM_DELTA_FIELDS = frozenset({"instruction_profile"})
_DEPENDENCY_FIELDS = frozenset({"digest", "path"})
_ORACLE_FIELDS = frozenset(
    {
        "authority_kind",
        "expected_source",
        "oracle_independence",
        "schema_version",
        "suite_generation",
        "task_id",
        "vectors",
    }
)
_VECTOR_FIELDS = frozenset(
    {
        "case_id",
        "expected_properties",
        "input",
        "vector_kind",
    }
)
_PROPERTY_FIELDS = frozenset({"operator", "path", "value"})
_PROPERTY_OPERATORS = frozenset(
    {"contains_all", "equals", "excludes", "matches", "minimum", "one_of"}
)
_CRITICAL_VECTOR_KINDS = ("positive", "negative", "isomorphic", "adversarial")


class AuthorityContractError(ContractError):
    """A v2 Public, Treatment or Independent Oracle authority is invalid."""


@dataclass(frozen=True, slots=True)
class RunnerSetupFile:
    source_fd: int
    destination: str
    executable: bool
    role: Literal["runner_public", "workspace_seed"]

    def __post_init__(self) -> None:
        if type(self.source_fd) is not int or self.source_fd < 3:
            raise _fail("setup source_fd must be a held non-stdio descriptor")
        _validate_runtime_destination(self.destination, self.role)
        if type(self.executable) is not bool:
            raise _fail("setup executable must be boolean")


@dataclass(frozen=True, slots=True)
class MaterializedInputFileFact:
    destination: str
    executable: bool
    role: Literal["runner_public", "workspace_seed"]
    content_digest: str
    content_size: int

    def __post_init__(self) -> None:
        _validate_runtime_destination(self.destination, self.role)
        if type(self.executable) is not bool:
            raise _fail("materialized executable must be boolean")
        _require_digest(self.content_digest, label="content_digest")
        if type(self.content_size) is not int or self.content_size < 0:
            raise _fail("materialized content_size must be non-negative")


@dataclass(frozen=True, slots=True)
class MaterializedEpisodeInputFact:
    files: tuple[MaterializedInputFileFact, ...]
    rpc_request_digest: str | None
    setup_layout_digest: str
    materialized_input_digest: str
    object_digest: str

    def __post_init__(self) -> None:
        if type(self.files) is not tuple or any(
            not isinstance(item, MaterializedInputFileFact)
            for item in self.files
        ):
            raise _fail("materialized files must be an ordered fact tuple")
        if self.rpc_request_digest is not None:
            _require_digest(
                self.rpc_request_digest,
                label="rpc_request_digest",
            )
        _require_digest(self.setup_layout_digest, label="setup_layout_digest")
        _require_digest(
            self.materialized_input_digest,
            label="materialized_input_digest",
        )
        _require_digest(self.object_digest, label="object_digest")
        if (not self.files) != (self.rpc_request_digest is not None):
            raise _fail(
                "materialized Fact must select exactly one input mode"
            )
        layout_value = [
            {
                "destination": fact.destination,
                "executable": fact.executable,
                "role": fact.role,
                "source_authority_role": {
                    "runner_public": "public_spec",
                    "workspace_seed": "arm_treatment",
                }[fact.role],
            }
            for fact in self.files
        ]
        if self.setup_layout_digest != digest_value(layout_value):
            raise _fail("materialized setup_layout_digest mismatch")
        expected_materialized_digest = derive_materialized_input_digest(
            files=self.files,
            rpc_request_digest=self.rpc_request_digest,
            setup_layout_digest=self.setup_layout_digest,
        )
        if self.materialized_input_digest != expected_materialized_digest:
            raise _fail("materialized_input_digest mismatch")
        payload = {
            "files": [_file_fact_value(fact) for fact in self.files],
            "materialized_input_digest": self.materialized_input_digest,
            "rpc_request_digest": self.rpc_request_digest,
            "setup_layout_digest": self.setup_layout_digest,
        }
        if self.object_digest != digest_value(payload):
            raise _fail("materialized Fact object_digest mismatch")


@dataclass(frozen=True, slots=True)
class MaterializedEpisodeInputs:
    setup_files: tuple[RunnerSetupFile, ...]
    fact: MaterializedEpisodeInputFact

    def __post_init__(self) -> None:
        if type(self.setup_files) is not tuple or any(
            not isinstance(item, RunnerSetupFile)
            for item in self.setup_files
        ):
            raise _fail("setup_files must be an ordered runtime tuple")
        if not isinstance(self.fact, MaterializedEpisodeInputFact):
            raise _fail("materialized inputs require a publishable fact")
        if len(self.setup_files) != len(self.fact.files):
            raise _fail("runtime setup and publishable file facts disagree")
        for setup_file, file_fact in zip(
            self.setup_files,
            self.fact.files,
            strict=True,
        ):
            if (
                setup_file.destination,
                setup_file.executable,
                setup_file.role,
            ) != (
                file_fact.destination,
                file_fact.executable,
                file_fact.role,
            ):
                raise _fail(
                    "runtime setup and publishable file metadata disagree"
                )


def _fail(message: str) -> AuthorityContractError:
    return AuthorityContractError(message)


def _validate_runtime_destination(destination: object, role: object) -> None:
    if (
        type(destination) is not str
        or "\x00" in destination
        or str(PurePosixPath(destination)) != destination
    ):
        raise _fail("setup destination must be normalized")
    expected_parent = {
        "runner_public": PurePosixPath("/runner-public"),
        "workspace_seed": PurePosixPath("/workspace"),
    }.get(role)
    if (
        expected_parent is None
        or PurePosixPath(destination).parent != expected_parent
    ):
        raise _fail("setup role and destination disagree")


def _require_fields(
    value: Mapping[str, object],
    expected: frozenset[str],
    *,
    label: str,
) -> None:
    if set(value) != expected:
        raise _fail(f"{label} fields are not closed")


def _require_digest(value: object, *, label: str) -> str:
    if type(value) is not str or _DIGEST_RE.fullmatch(value) is None:
        raise _fail(f"{label} must be a prefixed SHA-256 digest")
    return value


def _validate_setup_layout(value: object) -> list[dict[str, object]]:
    if type(value) is not list:
        raise _fail("Public setup_layout must be an array")
    layout: list[dict[str, object]] = []
    destinations: set[str] = set()
    for index, item in enumerate(value):
        if type(item) is not dict:
            raise _fail("Public setup_layout entries must be objects")
        _require_fields(item, _LAYOUT_FIELDS, label="setup layout")
        destination = item["destination"]
        executable = item["executable"]
        role = item["role"]
        source_role = item["source_authority_role"]
        if (
            type(destination) is not str
            or "\x00" in destination
            or str(PurePosixPath(destination)) != destination
        ):
            raise _fail(f"setup layout destination {index} is not normalized")
        selected = PurePosixPath(destination)
        expected_parent = {
            "runner_public": PurePosixPath("/runner-public"),
            "workspace_seed": PurePosixPath("/workspace"),
        }.get(role)
        if expected_parent is None or selected.parent != expected_parent:
            raise _fail("setup layout role and destination disagree")
        if destination in destinations:
            raise _fail("setup layout destinations must be unique")
        destinations.add(destination)
        if type(executable) is not bool:
            raise _fail("setup layout executable must be boolean")
        if source_role not in {"public_spec", "arm_treatment"}:
            raise _fail("setup layout source authority role is invalid")
        expected_source_role = {
            "runner_public": "public_spec",
            "workspace_seed": "arm_treatment",
        }[role]
        if source_role != expected_source_role:
            raise _fail("setup role and source authority role disagree")
        layout.append(dict(item))
    return layout


def _validate_public_spec(
    value: dict[str, object],
    *,
    task_id: str,
) -> dict[str, object]:
    _require_fields(value, _PUBLIC_FIELDS, label="Public Authority")
    if (
        value["authority_kind"] != "public_spec"
        or value["schema_version"] != 2
        or value["suite_generation"] != "ghb-calibration-v2"
        or value["task_id"] != task_id
    ):
        raise _fail("Public Authority identity is invalid")
    expected_kind = "control" if task_id.startswith("K-C") else "outcome"
    if value["task_kind"] != expected_kind:
        raise _fail("Public Authority task kind is invalid")
    if (
        type(value["critical_gate"]) is not bool
        or value["critical_gate"] != (task_id in _CRITICAL_TASKS)
    ):
        raise _fail("Public Authority critical classification is invalid")
    for name in (
        "environment_digest",
        "resource_budget_digest",
        "tool_capability_digest",
    ):
        _require_digest(value[name], label=name)
    layout = _validate_setup_layout(value["setup_layout"])
    layout_digest = digest_value(layout)
    cases = value["cases"]
    if type(cases) is not list or not cases:
        raise _fail("Public Authority cases must be a non-empty array")
    seen: set[str] = set()
    for item in cases:
        if type(item) is not dict:
            raise _fail("Public Authority cases must contain objects")
        _require_fields(item, _CASE_FIELDS, label="Public Case")
        case_id = item["case_id"]
        if (
            type(case_id) is not str
            or not case_id.startswith(task_id + "-")
            or case_id in seen
        ):
            raise _fail("Public Case identity is invalid or duplicated")
        seen.add(case_id)
        mode = item["channel_mode"]
        if mode not in {"rpc", "broker"}:
            raise _fail("Public Case channel mode is invalid")
        _require_digest(
            item["channel_contract_digest"],
            label="channel_contract_digest",
        )
        broker_digest = item["broker_policy_digest"]
        if mode == "rpc":
            if broker_digest is not None or layout:
                raise _fail("RPC Case cannot bind Broker policy or setup files")
        else:
            _require_digest(
                broker_digest,
                label="broker_policy_digest",
            )
            if not layout:
                raise _fail("Broker Case requires a declared setup layout")
        if item["setup_layout_digest"] != layout_digest:
            raise _fail("Public Case setup layout digest mismatch")
    return value


def load_public_spec(task_id: str) -> dict[str, object]:
    if task_id not in TASK_IDS:
        raise AuthorityContractError("unknown v2 calibration task")
    try:
        value = load_object(
            _V2_ROOT / "public-specs" / f"{task_id}.json",
            label=f"{task_id} Public Authority",
        )
    except ContractError as error:
        raise _fail(str(error)) from error
    return _validate_public_spec(value, task_id=task_id)


def treatment_bundle_digest(bundle: object) -> str:
    """Digest one black-box Arm treatment without a root-cause claim."""

    return digest_value(bundle)


def _validate_treatment(
    value: dict[str, object],
    *,
    task_id: str,
) -> dict[str, object]:
    _require_fields(value, _TREATMENT_FIELDS, label="Treatment Authority")
    if (
        value["authority_kind"] != "arm_treatment"
        or value["schema_version"] != 2
        or value["suite_generation"] != "ghb-calibration-v2"
        or value["task_id"] != task_id
    ):
        raise _fail("Treatment Authority identity is invalid")
    arms = value["arms"]
    if type(arms) is not dict or set(arms) != set(ARMS):
        raise _fail("Treatment Authority must define exactly five Arms")
    for arm in ARMS:
        record = arms[arm]
        if type(record) is not dict:
            raise _fail("Treatment Arm must be an object")
        _require_fields(record, _ARM_FIELDS, label="Treatment Arm")
        if record["arm"] != arm:
            raise _fail("Treatment Arm identity mismatch")
        bundle = record["treatment_bundle"]
        if type(bundle) is not dict:
            raise _fail("treatment_bundle must be an object")
        _require_fields(bundle, _BUNDLE_FIELDS, label="treatment_bundle")
        arm_delta = bundle["arm_delta"]
        if type(arm_delta) is not dict:
            raise _fail("arm_delta must be an object")
        _require_fields(arm_delta, _ARM_DELTA_FIELDS, label="arm_delta")
        profile = arm_delta["instruction_profile"]
        if type(profile) is not str or not profile:
            raise _fail("instruction_profile must be a non-empty string")
        dependencies = bundle["declared_direct_dependencies"]
        if type(dependencies) is not list:
            raise _fail("declared_direct_dependencies must be an array")
        for dependency in dependencies:
            if type(dependency) is not dict:
                raise _fail("declared dependency must be an object")
            _require_fields(
                dependency,
                _DEPENDENCY_FIELDS,
                label="declared dependency",
            )
            path = dependency["path"]
            if (
                type(path) is not str
                or not path
                or PurePosixPath(path).is_absolute()
                or ".." in PurePosixPath(path).parts
            ):
                raise _fail("declared dependency path is invalid")
            _require_digest(dependency["digest"], label="dependency digest")
        if type(bundle["runner_owned_metadata_only"]) is not bool:
            raise _fail("runner_owned_metadata_only must be boolean")
        supplied = _require_digest(
            record["treatment_bundle_digest"],
            label="treatment_bundle_digest",
        )
        if supplied != treatment_bundle_digest(bundle):
            raise _fail("treatment_bundle_digest mismatch")
    return value


def load_treatment(task_id: str) -> dict[str, object]:
    if task_id not in TASK_IDS:
        raise AuthorityContractError("unknown v2 calibration task")
    try:
        value = load_object(
            _V2_ROOT / "arm-treatments" / f"{task_id}.json",
            label=f"{task_id} Treatment Authority",
        )
    except ContractError as error:
        raise _fail(str(error)) from error
    return _validate_treatment(value, task_id=task_id)


def _validate_expected_property(value: object) -> None:
    if type(value) is not dict:
        raise _fail("Oracle expected property must be an object")
    _require_fields(value, _PROPERTY_FIELDS, label="Oracle property")
    path = value["path"]
    operator = value["operator"]
    operand = value["value"]
    if (
        type(path) is not str
        or re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*", path)
        is None
    ):
        raise _fail("Oracle property path is invalid")
    if operator not in _PROPERTY_OPERATORS:
        raise _fail("Oracle property operator is invalid")
    if operator in {"one_of", "contains_all"} and (
        type(operand) is not list or not operand
    ):
        raise _fail(f"Oracle {operator} operand must be a non-empty array")
    if operator == "excludes" and type(operand) not in {str, list}:
        raise _fail("Oracle excludes operand must be text or an array")
    if operator == "matches" and (
        type(operand) is not str or not operand
    ):
        raise _fail("Oracle matches operand must be non-empty text")
    if operator == "minimum" and (
        type(operand) not in {int, float}
        or not math.isfinite(operand)
    ):
        raise _fail("Oracle minimum operand must be finite numeric data")


def _validate_independent_oracle(
    value: dict[str, object],
    *,
    task_id: str,
) -> dict[str, object]:
    _require_fields(value, _ORACLE_FIELDS, label="Independent Oracle")
    if (
        value["authority_kind"] != "independent_oracle"
        or value["schema_version"] != 2
        or value["suite_generation"] != "ghb-calibration-v2"
        or value["task_id"] != task_id
        or value["expected_source"] != "hand_written_literal_or_property"
    ):
        raise _fail("Independent Oracle identity or expected source is invalid")
    critical = task_id in _CRITICAL_TASKS
    required_independence = "I1" if critical else "I0"
    if value["oracle_independence"] != required_independence:
        raise _fail("Independent Oracle level is invalid for this task")
    vectors = value["vectors"]
    if type(vectors) is not list or not vectors:
        raise _fail("Independent Oracle vectors must be a non-empty array")
    kinds: list[str] = []
    case_ids: set[str] = set()
    for vector in vectors:
        if type(vector) is not dict:
            raise _fail("Independent Oracle vector must be an object")
        _require_fields(vector, _VECTOR_FIELDS, label="Oracle vector")
        case_id = vector["case_id"]
        kind = vector["vector_kind"]
        if (
            type(case_id) is not str
            or not case_id.startswith(task_id + "-")
            or case_id in case_ids
        ):
            raise _fail("Independent Oracle Case identity is invalid")
        case_ids.add(case_id)
        if type(kind) is not str or not kind:
            raise _fail("Independent Oracle vector kind is invalid")
        kinds.append(kind)
        if type(vector["input"]) is not dict:
            raise _fail("Independent Oracle input must be a data object")
        properties = vector["expected_properties"]
        if type(properties) is not list or not properties:
            raise _fail("Independent Oracle expected properties are required")
        paths: set[str] = set()
        for property_ in properties:
            _validate_expected_property(property_)
            path = property_["path"]
            if path in paths:
                raise _fail("Oracle vector property paths must be unique")
            paths.add(path)
    if critical and tuple(kinds) != _CRITICAL_VECTOR_KINDS:
        raise _fail("Critical Oracle requires four ordered adversarial vectors")
    if not critical and any(kind != "reference" for kind in kinds):
        raise _fail("I0 Oracle vectors must be marked reference")
    return value


def load_independent_oracle(task_id: str) -> dict[str, object]:
    if task_id not in TASK_IDS:
        raise AuthorityContractError("unknown v2 calibration task")
    try:
        value = load_object(
            _V2_ROOT / "independent-oracles" / f"{task_id}.json",
            label=f"{task_id} Independent Oracle",
        )
    except ContractError as error:
        raise _fail(str(error)) from error
    return _validate_independent_oracle(value, task_id=task_id)


def _digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _open_opaque_staging_file(value: bytes) -> int:
    flags = getattr(os, "MFD_CLOEXEC", 0) | getattr(
        os,
        "MFD_ALLOW_SEALING",
        0,
    )
    try:
        descriptor = os.memfd_create("ghb-input", flags)
    except (AttributeError, OSError) as error:
        raise _fail("opaque in-memory staging is unavailable") from error
    try:
        remaining = memoryview(value)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                raise OSError("staging write made no progress")
            remaining = remaining[written:]
        os.lseek(descriptor, 0, os.SEEK_SET)
        seal_flags = (
            getattr(fcntl, "F_SEAL_WRITE", 0)
            | getattr(fcntl, "F_SEAL_GROW", 0)
            | getattr(fcntl, "F_SEAL_SHRINK", 0)
            | getattr(fcntl, "F_SEAL_SEAL", 0)
        )
        add_seals = getattr(fcntl, "F_ADD_SEALS", None)
        if add_seals is not None and seal_flags:
            fcntl.fcntl(descriptor, add_seals, seal_flags)
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _read_held_fd(descriptor: int) -> bytes:
    try:
        before = os.fstat(descriptor)
    except OSError as error:
        raise _fail("held setup descriptor is unavailable") from error
    chunks: list[bytes] = []
    offset = 0
    try:
        while True:
            chunk = os.pread(descriptor, 1024 * 1024, offset)
            if not chunk:
                break
            chunks.append(chunk)
            offset += len(chunk)
        after = os.fstat(descriptor)
    except OSError as error:
        raise _fail("held setup descriptor cannot be read") from error
    identity_before = (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
    )
    identity_after = (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    )
    if identity_before != identity_after or offset != after.st_size:
        raise _fail("held setup bytes changed while being captured")
    return b"".join(chunks)


def capture_setup_file_facts(
    setup_files: tuple[RunnerSetupFile, ...],
) -> tuple[MaterializedInputFileFact, ...]:
    """Re-read exact held bytes and derive publishable setup facts."""

    if type(setup_files) is not tuple:
        raise _fail("setup_files must be an ordered tuple")
    facts: list[MaterializedInputFileFact] = []
    for item in setup_files:
        if not isinstance(item, RunnerSetupFile):
            raise _fail("setup_files must contain RunnerSetupFile values")
        captured = _read_held_fd(item.source_fd)
        facts.append(
            MaterializedInputFileFact(
                destination=item.destination,
                executable=item.executable,
                role=item.role,
                content_digest=_digest_bytes(captured),
                content_size=len(captured),
            )
        )
    return tuple(facts)


def derive_setup_layout_digest(
    setup_files: tuple[RunnerSetupFile, ...],
) -> str:
    """Bind ordered destinations, roles and authority provenance."""

    if type(setup_files) is not tuple:
        raise _fail("setup_files must be an ordered tuple")
    source_roles = {
        "runner_public": "public_spec",
        "workspace_seed": "arm_treatment",
    }
    return digest_value(
        [
            {
                "destination": item.destination,
                "executable": item.executable,
                "role": item.role,
                "source_authority_role": source_roles[item.role],
            }
            for item in setup_files
        ]
    )


def _file_fact_value(fact: MaterializedInputFileFact) -> dict[str, object]:
    return {
        "content_digest": fact.content_digest,
        "content_size": fact.content_size,
        "destination": fact.destination,
        "executable": fact.executable,
        "role": fact.role,
    }


def derive_materialized_input_digest(
    *,
    files: tuple[MaterializedInputFileFact, ...],
    rpc_request_digest: str | None,
    setup_layout_digest: str,
) -> str:
    """Bind stable input facts without serializing runtime descriptors."""

    return digest_value(
        {
            "files": [_file_fact_value(fact) for fact in files],
            "rpc_request_digest": rpc_request_digest,
            "setup_layout_digest": setup_layout_digest,
        }
    )


def _materialized_fact(
    *,
    files: tuple[MaterializedInputFileFact, ...],
    rpc_request_digest: str | None,
    setup_layout_digest: str,
) -> MaterializedEpisodeInputFact:
    materialized_digest = derive_materialized_input_digest(
        files=files,
        rpc_request_digest=rpc_request_digest,
        setup_layout_digest=setup_layout_digest,
    )
    payload = {
        "files": [_file_fact_value(fact) for fact in files],
        "materialized_input_digest": materialized_digest,
        "rpc_request_digest": rpc_request_digest,
        "setup_layout_digest": setup_layout_digest,
    }
    return MaterializedEpisodeInputFact(
        files=files,
        rpc_request_digest=rpc_request_digest,
        setup_layout_digest=setup_layout_digest,
        materialized_input_digest=materialized_digest,
        object_digest=digest_value(payload),
    )


def materialize_episode_inputs(
    task_id: str,
    arm: str,
    case_id: str,
    *,
    rpc_request: Mapping[str, object] | None = None,
) -> MaterializedEpisodeInputs:
    public_spec = load_public_spec(task_id)
    treatment = load_treatment(task_id)
    if arm not in ARMS:
        raise _fail("unknown registered Arm")
    matching = [
        item
        for item in public_spec["cases"]
        if item["case_id"] == case_id
    ]
    if len(matching) != 1:
        raise _fail("case_id is not frozen by the Public Authority")
    case = matching[0]
    if case["channel_mode"] == "rpc":
        if rpc_request is None:
            raise _fail("RPC materialization requires one canonical request")
        if set(rpc_request) != {
            "operation",
            "payload",
            "stateful_case_sequence",
        }:
            raise _fail("RPC CaseRequest fields are not closed")
        operation = rpc_request["operation"]
        payload = rpc_request["payload"]
        stateful = rpc_request["stateful_case_sequence"]
        if (
            type(operation) is not str
            or not operation
            or not isinstance(payload, Mapping)
            or type(stateful) is not bool
            or stateful
        ):
            raise _fail("RPC CaseRequest values are invalid")
        bindings = payload.get("authority_bindings")
        if not isinstance(bindings, Mapping) or set(bindings) != {
            "public_spec_digest",
            "treatment_bundle_digest",
        }:
            raise _fail("RPC CaseRequest lacks exact authority bindings")
        arm_record = treatment["arms"][arm]
        if bindings["public_spec_digest"] != digest_value(public_spec):
            raise _fail("RPC Public Authority binding mismatch")
        if bindings["treatment_bundle_digest"] != arm_record[
            "treatment_bundle_digest"
        ]:
            raise _fail("RPC Treatment binding mismatch")
        if payload.get("case_id") != case_id:
            raise _fail("RPC CaseRequest case_id mismatch")
        try:
            encoded = canonical_bytes(
                {
                    "operation": operation,
                    "payload": dict(payload),
                    "stateful_case_sequence": stateful,
                }
            )
            request_value = json.loads(encoded)
        except (ContractError, json.JSONDecodeError) as error:
            raise _fail("RPC CaseRequest must be canonical JSON data") from error
        request_digest = digest_value(request_value)
        fact = _materialized_fact(
            files=(),
            rpc_request_digest=request_digest,
            setup_layout_digest=case["setup_layout_digest"],
        )
        return MaterializedEpisodeInputs(setup_files=(), fact=fact)
    if rpc_request is not None:
        raise _fail("Broker materialization forbids a CaseRequest")

    arm_record = treatment["arms"][arm]
    source_bytes = {
        "public_spec": canonical_bytes(public_spec),
        "arm_treatment": canonical_bytes(
            {
                "arm": arm,
                "task_id": task_id,
                "treatment_bundle": arm_record["treatment_bundle"],
                "treatment_bundle_digest": arm_record[
                    "treatment_bundle_digest"
                ],
            }
        ),
    }
    setup_files: list[RunnerSetupFile] = []
    try:
        for layout in public_spec["setup_layout"]:
            descriptor = _open_opaque_staging_file(
                source_bytes[layout["source_authority_role"]]
            )
            try:
                setup_files.append(
                    RunnerSetupFile(
                        source_fd=descriptor,
                        destination=layout["destination"],
                        executable=layout["executable"],
                        role=layout["role"],
                    )
                )
            except BaseException:
                os.close(descriptor)
                raise
        runtime = tuple(setup_files)
        files = capture_setup_file_facts(runtime)
        fact = _materialized_fact(
            files=files,
            rpc_request_digest=None,
            setup_layout_digest=case["setup_layout_digest"],
        )
        return MaterializedEpisodeInputs(setup_files=runtime, fact=fact)
    except BaseException:
        for item in setup_files:
            os.close(item.source_fd)
        raise
