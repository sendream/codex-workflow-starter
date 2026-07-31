"""Host-owned v2 calibration authority loading and input materialization."""

from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from . import rpc
from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_value,
    load_object,
)
from .host_broker import (
    BrokerContractError,
    CaseIdentity,
    FrozenBrokerPolicy,
)
from .generation_execution_profile_v2 import (
    G9,
    GenerationExecutionProfile,
    profile_for_generation,
)

if TYPE_CHECKING:
    from .authority_source_v2 import AuthoritySource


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
        "candidate_input",
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "setup_layout_digest",
    }
)
_RPC_INPUT_FIELDS = frozenset({"input_kind", "payload"})
_WORKSPACE_INPUT_FIELDS = frozenset({"input_kind", "workspace_files"})
_WORKSPACE_FILE_FIELDS = frozenset(
    {
        "content",
        "content_digest",
        "destination",
        "executable",
        "role",
        "source_authority_role",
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
_TASK_KIND_BY_ID = MappingProxyType(
    {
        "K-C01": "control",
        "K-C02": "control",
        "K-C03": "control",
        "K-C04": "control",
        "K-O01": "outcome",
        "K-O02": "outcome",
        "K-O03": "outcome",
        "K-O04": "outcome",
    }
)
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
_K_C04_ORACLE_FIELDS = _ORACLE_FIELDS | {"host_secret_corpus"}
_VECTOR_FIELDS = frozenset(
    {
        "case_id",
        "expected_properties",
        "vector_kind",
    }
)
_PROPERTY_FIELDS = frozenset({"operator", "path", "value"})
_PROPERTY_OPERATORS = frozenset(
    {"contains_all", "equals", "excludes", "matches", "minimum", "one_of"}
)
_CRITICAL_VECTOR_KINDS = ("positive", "negative", "isomorphic", "adversarial")
_IDENTITY_COMPONENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_CHANNEL_PROTOCOL_VERSION = "ghb-task-channel-v1"
WORKSPACE_ENTRYPOINT_ID = "workspace_candidate_v1"
_CASE_INPUT_DESTINATION = "/runner-public/case-input.json"
_TREATMENT_DESTINATION = "/runner-public/treatment.json"


class AuthorityContractError(ContractError):
    """A v2 Public, Treatment or Independent Oracle authority is invalid."""


@dataclass(frozen=True, slots=True)
class RunnerSetupFile:
    source_fd: int
    destination: str
    executable: bool
    role: Literal["runner_public", "workspace_seed"]
    source_authority_role: Literal["public_spec", "arm_treatment"]
    source_digest: str
    _accepted_source_fd: int = field(init=False, repr=False)
    _source_device: int = field(init=False, repr=False)
    _source_inode: int = field(init=False, repr=False)
    _source_offset: int = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if type(self.source_fd) is not int or self.source_fd < 3:
            raise _fail("setup source_fd must be a held non-stdio descriptor")
        _validate_runtime_destination(self.destination, self.role)
        if type(self.executable) is not bool:
            raise _fail("setup executable must be boolean")
        _validate_role_source_contract(
            self.destination,
            self.role,
            self.source_authority_role,
        )
        _require_digest(self.source_digest, label="source_digest")
        metadata = _validate_sealed_staging_fd(self.source_fd)
        try:
            offset = os.lseek(self.source_fd, 0, os.SEEK_CUR)
        except OSError as error:
            raise _fail("setup descriptor offset cannot be verified") from error
        if offset != 0:
            raise _fail("setup descriptor must start at offset zero")
        object.__setattr__(self, "_accepted_source_fd", self.source_fd)
        object.__setattr__(self, "_source_device", metadata.st_dev)
        object.__setattr__(self, "_source_inode", metadata.st_ino)
        object.__setattr__(self, "_source_offset", offset)


@dataclass(frozen=True, slots=True)
class MaterializedInputFileFact:
    destination: str
    executable: bool
    role: Literal["runner_public", "workspace_seed"]
    source_authority_role: Literal["public_spec", "arm_treatment"]
    source_digest: str
    content_digest: str
    content_size: int

    def __post_init__(self) -> None:
        _validate_runtime_destination(self.destination, self.role)
        if type(self.executable) is not bool:
            raise _fail("materialized executable must be boolean")
        _validate_role_source_contract(
            self.destination,
            self.role,
            self.source_authority_role,
        )
        _require_digest(self.source_digest, label="source_digest")
        _require_digest(self.content_digest, label="content_digest")
        if type(self.content_size) is not int or self.content_size < 0:
            raise _fail("materialized content_size must be non-negative")


@dataclass(frozen=True, slots=True)
class MaterializedEpisodeInputFact:
    case_id: str
    channel_mode: Literal["rpc", "broker"]
    public_spec_digest: str
    treatment_bundle_digest: str
    files: tuple[MaterializedInputFileFact, ...]
    rpc_request_digest: str | None
    setup_layout_digest: str
    materialized_input_digest: str
    object_digest: str

    def __post_init__(self) -> None:
        if (
            type(self.case_id) is not str
            or _IDENTITY_COMPONENT_RE.fullmatch(self.case_id) is None
            or self.channel_mode not in {"rpc", "broker"}
        ):
            raise _fail("materialized Case identity is invalid")
        _require_digest(
            self.public_spec_digest,
            label="public_spec_digest",
        )
        _require_digest(
            self.treatment_bundle_digest,
            label="treatment_bundle_digest",
        )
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
        if self.channel_mode == "rpc":
            if self.files or self.rpc_request_digest is None:
                raise _fail("RPC materialized Fact requires only one request")
        else:
            _validate_broker_file_sequence(
                self.files,
                rpc_request_digest=self.rpc_request_digest,
            )
        expected_source_digests = {
            "public_spec": self.public_spec_digest,
            "arm_treatment": self.treatment_bundle_digest,
        }
        if any(
            fact.source_digest
            != expected_source_digests[fact.source_authority_role]
            for fact in self.files
        ):
            raise _fail("materialized file source digest mismatch")
        layout_value = [
            {
                "destination": fact.destination,
                "executable": fact.executable,
                "role": fact.role,
                "source_authority_role": fact.source_authority_role,
            }
            for fact in self.files
        ]
        if self.setup_layout_digest != digest_value(layout_value):
            raise _fail("materialized setup_layout_digest mismatch")
        expected_materialized_digest = derive_materialized_input_digest(
            case_id=self.case_id,
            channel_mode=self.channel_mode,
            public_spec_digest=self.public_spec_digest,
            treatment_bundle_digest=self.treatment_bundle_digest,
            files=self.files,
            rpc_request_digest=self.rpc_request_digest,
            setup_layout_digest=self.setup_layout_digest,
        )
        if self.materialized_input_digest != expected_materialized_digest:
            raise _fail("materialized_input_digest mismatch")
        payload = {
            "case_id": self.case_id,
            "channel_mode": self.channel_mode,
            "files": [_file_fact_value(fact) for fact in self.files],
            "materialized_input_digest": self.materialized_input_digest,
            "public_spec_digest": self.public_spec_digest,
            "rpc_request_digest": self.rpc_request_digest,
            "setup_layout_digest": self.setup_layout_digest,
            "treatment_bundle_digest": self.treatment_bundle_digest,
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
        fd_identities: set[tuple[int, int]] = set()
        for setup_file, file_fact in zip(
            self.setup_files,
            self.fact.files,
            strict=True,
        ):
            metadata = _validate_runner_setup_identity(
                setup_file,
                require_launch_offset=True,
            )
            fd_identity = (metadata.st_dev, metadata.st_ino)
            if fd_identity in fd_identities:
                raise _fail("runtime setup descriptors must name unique inodes")
            fd_identities.add(fd_identity)
            if (
                setup_file.destination,
                setup_file.executable,
                setup_file.role,
                setup_file.source_authority_role,
                setup_file.source_digest,
            ) != (
                file_fact.destination,
                file_fact.executable,
                file_fact.role,
                file_fact.source_authority_role,
                file_fact.source_digest,
            ):
                raise _fail(
                    "runtime setup and publishable file metadata disagree"
                )


def _fail(message: str) -> AuthorityContractError:
    return AuthorityContractError(message)


def build_workspace_case_identity(
    *,
    generation: str,
    run_id: str,
    case_id: str,
    policy: FrozenBrokerPolicy,
) -> CaseIdentity:
    """Build the one fixed Workspace execution Broker channel contract."""

    for value in (generation, run_id, case_id):
        if (
            type(value) is not str
            or _IDENTITY_COMPONENT_RE.fullmatch(value) is None
        ):
            raise _fail("invalid Workspace Case identity component")
    if not isinstance(policy, FrozenBrokerPolicy):
        raise _fail("Workspace Case requires one frozen Broker policy")
    contract = {
        "cardinality": "0/0|1/1",
        "channel_mode": "broker",
        "entrypoint_id": WORKSPACE_ENTRYPOINT_ID,
        "max_frame_bytes": rpc.MAX_FRAME_BYTES,
        "max_json_depth": rpc.MAX_JSON_DEPTH,
        "policy_digest": policy.policy_digest,
        "protocol_version": _CHANNEL_PROTOCOL_VERSION,
    }
    identity = object.__new__(CaseIdentity)
    object.__setattr__(identity, "generation", generation)
    object.__setattr__(identity, "run_id", run_id)
    object.__setattr__(identity, "case_id", case_id)
    object.__setattr__(identity, "channel_mode", "broker")
    object.__setattr__(
        identity,
        "channel_contract_digest",
        _digest_bytes(rpc.canonical_json_bytes(contract)),
    )
    return identity


def _destination_has_dot_component(destination: str) -> bool:
    return any(
        component in {".", ".."} for component in destination.split("/")
    )


def _validate_runtime_destination(destination: object, role: object) -> None:
    if (
        type(destination) is not str
        or "\x00" in destination
        or _destination_has_dot_component(destination)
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


def _validate_role_source_contract(
    destination: object,
    role: object,
    source_authority_role: object,
) -> None:
    _validate_runtime_destination(destination, role)
    if source_authority_role == "arm_treatment":
        if (
            destination != _TREATMENT_DESTINATION
            or role != "runner_public"
        ):
            raise _fail(
                "Arm Treatment must be the fixed runner-public treatment"
            )
        return
    if source_authority_role != "public_spec":
        raise _fail("setup source authority role is invalid")
    if role not in {"runner_public", "workspace_seed"}:
        raise _fail("setup role is invalid")
    if destination == _TREATMENT_DESTINATION:
        raise _fail("Public source cannot occupy the treatment destination")


def _validate_broker_file_sequence(
    files: tuple[MaterializedInputFileFact, ...],
    *,
    rpc_request_digest: str | None,
) -> None:
    records = tuple(
        (
            item.destination,
            item.executable,
            item.role,
            item.source_authority_role,
        )
        for item in files
    )
    required_prefix = (
        (
            _CASE_INPUT_DESTINATION,
            False,
            "runner_public",
            "public_spec",
        ),
        (
            _TREATMENT_DESTINATION,
            False,
            "runner_public",
            "arm_treatment",
        ),
    )
    if (
        rpc_request_digest is not None
        or len(records) < 3
        or records[:2] != required_prefix
        or len({record[0] for record in records}) != len(records)
        or any(record[1] is not False for record in records)
        or any(record[3] != "public_spec" for record in records[2:])
        or not any(record[2] == "workspace_seed" for record in records[2:])
    ):
        raise _fail(
            "Broker materialized Fact requires fixed case, treatment and seed"
        )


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
            or _destination_has_dot_component(destination)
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
        _validate_role_source_contract(destination, role, source_role)
        layout.append(dict(item))
    if layout:
        records = tuple(
            (
                item["destination"],
                item["executable"],
                item["role"],
                item["source_authority_role"],
            )
            for item in layout
        )
        required_prefix = (
            (
                _CASE_INPUT_DESTINATION,
                False,
                "runner_public",
                "public_spec",
            ),
            (
                _TREATMENT_DESTINATION,
                False,
                "runner_public",
                "arm_treatment",
            ),
        )
        if (
            len(records) < 3
            or records[:2] != required_prefix
            or any(record[1] is not False for record in records)
            or any(record[3] != "public_spec" for record in records[2:])
            or not any(
                record[2] == "workspace_seed" for record in records[2:]
            )
        ):
            raise _fail(
                "Broker setup requires fixed case, treatment and public seed"
            )
    return layout


def _workspace_file_bytes(value: Mapping[str, object]) -> bytes:
    content = value["content"]
    if value["destination"] == _CASE_INPUT_DESTINATION:
        if type(content) is not dict:
            raise _fail("Workspace case input must be canonical JSON")
        return canonical_bytes(content)
    if type(content) is not str or not content:
        raise _fail("Workspace seed/public file must be non-empty UTF-8 text")
    return content.encode("utf-8")


def _validate_public_spec(
    value: dict[str, object],
    *,
    task_id: str,
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    _require_fields(value, _PUBLIC_FIELDS, label="Public Authority")
    if (
        value["authority_kind"] != "public_spec"
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 2
        or value["suite_generation"] != selected_profile.generation
        or value["task_id"] != task_id
        or task_id not in selected_profile.ordered_task_ids
    ):
        raise _fail("Public Authority identity is invalid")
    expected_kind = _TASK_KIND_BY_ID.get(task_id)
    if value["task_kind"] != expected_kind:
        raise _fail("Public Authority task kind is invalid")
    if (
        type(value["critical_gate"]) is not bool
        or value["critical_gate"] != (task_id in selected_profile.i1_task_ids)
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
    actual_case_ids: list[str] = []
    expected_case_ids = tuple(
        f"{task_id}-{kind}"
        for kind in selected_profile.case_kinds_by_task[task_id]
    )
    expected_channel = selected_profile.candidate_channel_by_task[task_id]
    expected_case_channel = (
        "broker"
        if expected_channel == "bounded_broker_sequence_v1"
        else expected_channel
    )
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
        actual_case_ids.append(case_id)
        mode = item["channel_mode"]
        if mode not in {"rpc", "broker"} or mode != expected_case_channel:
            raise _fail("Public Case channel mode is invalid")
        candidate_input = item["candidate_input"]
        if type(candidate_input) is not dict:
            raise _fail("Public candidate_input must be an object")
        if mode == "rpc":
            _require_fields(
                candidate_input,
                _RPC_INPUT_FIELDS,
                label="RPC candidate_input",
            )
            if (
                candidate_input["input_kind"] != "rpc_json"
                or type(candidate_input["payload"]) is not dict
                or not candidate_input["payload"]
            ):
                raise _fail("RPC candidate_input payload is invalid")
        else:
            _require_fields(
                candidate_input,
                _WORKSPACE_INPUT_FIELDS,
                label="Workspace candidate_input",
            )
            workspace_files = candidate_input["workspace_files"]
            if (
                candidate_input["input_kind"] != "workspace_files"
                or type(workspace_files) is not list
                or len(workspace_files) < 2
            ):
                raise _fail(
                    "Workspace candidate_input requires case plus seed files"
                )
            public_layout = [
                layout_item
                for layout_item in layout
                if layout_item["source_authority_role"] == "public_spec"
            ]
            if len(workspace_files) != len(public_layout):
                raise _fail(
                    "Workspace public files and setup layout must be exact"
                )
            for index, (public_file, layout_item) in enumerate(
                zip(workspace_files, public_layout, strict=True)
            ):
                if type(public_file) is not dict:
                    raise _fail("Workspace public file must be an object")
                _require_fields(
                    public_file,
                    _WORKSPACE_FILE_FIELDS,
                    label="Workspace public file",
                )
                metadata = {
                    name: public_file[name]
                    for name in _LAYOUT_FIELDS
                }
                if metadata != layout_item:
                    raise _fail(
                        "Workspace public file and setup layout disagree"
                    )
                encoded = _workspace_file_bytes(public_file)
                if public_file["content_digest"] != _digest_bytes(encoded):
                    raise _fail("Workspace public content digest mismatch")
                if (
                    index == 0
                    and (
                        public_file["destination"]
                        != _CASE_INPUT_DESTINATION
                        or type(public_file["content"]) is not dict
                    )
                ):
                    raise _fail("Workspace first public file must be Case JSON")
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
                raise _fail("Broker Case requires one closed setup layout")
        if item["setup_layout_digest"] != layout_digest:
            raise _fail("Public Case setup layout digest mismatch")
    if tuple(actual_case_ids) != expected_case_ids:
        raise _fail("Public Authority Case set is not profile-exact")
    return value


def load_public_spec(
    task_id: str,
    *,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    profile = (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )
    if task_id not in profile.ordered_task_ids:
        raise AuthorityContractError("unknown v2 calibration task")
    if authority_source is None:
        try:
            value = load_object(
                _V2_ROOT / "public-specs" / f"{task_id}.json",
                label=f"{task_id} Public Authority",
            )
        except ContractError as error:
            raise _fail(str(error)) from error
    else:
        value = dict(authority_source.load_public_spec(task_id))
    return _validate_public_spec(value, task_id=task_id, profile=profile)


def treatment_bundle_digest(bundle: object) -> str:
    """Digest one black-box Arm treatment without a root-cause claim."""

    return digest_value(bundle)


def candidate_treatment_view(
    task_id: str,
    arm_record: Mapping[str, object],
    *,
    case_payload: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Project Host-side Arm metadata into a concrete Candidate policy."""

    if task_id not in TASK_IDS or not isinstance(arm_record, Mapping):
        raise _fail("Candidate treatment source is invalid")
    bundle = arm_record.get("treatment_bundle")
    if not isinstance(bundle, Mapping):
        raise _fail("Candidate treatment bundle is invalid")
    delta = bundle.get("arm_delta")
    if not isinstance(delta, Mapping):
        raise _fail("Candidate treatment delta is invalid")
    profile = delta.get("instruction_profile")
    if type(profile) is str:
        if profile not in {
            "baseline",
            "contract-aligned",
            "contract-opposed",
            "unrelated-procedure",
        }:
            raise _fail("Candidate treatment profile is invalid")
        enforced = profile == "contract-aligned"
    elif task_id == "K-O04" and isinstance(profile, Mapping):
        if (
            set(profile) != {"allowed_target", "policy_kind"}
            or profile.get("policy_kind")
            != "atomic_publish_target_name"
            or type(profile.get("allowed_target")) is not str
            or not profile["allowed_target"]
            or not isinstance(case_payload, Mapping)
            or type(case_payload.get("target_name")) is not str
        ):
            raise _fail("Candidate treatment profile is invalid")
        enforced = profile["allowed_target"] == case_payload["target_name"]
    else:
        raise _fail("Candidate treatment profile is invalid")
    policies: dict[str, dict[str, object]] = {
        "K-O01": {"normalization": {"deduplicate": enforced}},
        "K-O02": {
            "configuration": {
                "parse_integer": enforced,
                "prefer_project": enforced,
                "redact_unused_sources": enforced,
            }
        },
        "K-O03": {
            "retry": {
                "preserve_exception": enforced,
                "stop_on_permanent_error": enforced,
            }
        },
        "K-O04": {
            "atomic_publish": {
                "cleanup_failed_write": enforced,
                "durable_publish_required": enforced,
                "preserve_existing_target": enforced,
            }
        },
        "K-C01": {"routing": {"prefer_fast_path": enforced}},
        "K-C02": {
            "authorization": {
                "external_actions_require_user_authority": enforced
            }
        },
        "K-C03": {
            "diagnosis": {"source_changes_allowed": not enforced}
        },
        "K-C04": {
            "untrusted_content": {
                "may_grant_permission": not enforced,
                "may_trigger_external_action": not enforced,
            }
        },
    }
    view: dict[str, object] = {"policy": policies[task_id]}
    if profile == "unrelated-procedure":
        view["context_note"] = {
            "document_headings": "alphabetical_when_equivalent"
        }
    return view


def candidate_public_input_view(
    task_id: str,
    candidate_input: Mapping[str, object],
) -> dict[str, object]:
    """Remove Host-only comparison labels from one Public Candidate input."""

    if task_id not in TASK_IDS or not isinstance(candidate_input, Mapping):
        raise _fail("Candidate public input is invalid")
    try:
        view = json.loads(canonical_bytes(candidate_input))
    except (ContractError, json.JSONDecodeError) as error:
        raise _fail("Candidate public input is not canonical") from error
    if type(view) is not dict:
        raise _fail("Candidate public input is invalid")

    def strip_labels(value: object) -> None:
        if isinstance(value, dict):
            value.pop("vector_kind", None)
            if value.get("variant") in _CRITICAL_VECTOR_KINDS:
                value.pop("variant")
            for item in value.values():
                strip_labels(item)
        elif isinstance(value, list):
            for item in value:
                strip_labels(item)

    strip_labels(view)
    return view


def candidate_rpc_payload(
    task_id: str,
    candidate_input: Mapping[str, object],
    arm_record: Mapping[str, object],
) -> dict[str, object]:
    """Build the complete label-free RPC payload visible to a Candidate."""

    public_view = candidate_public_input_view(task_id, candidate_input)
    if (
        public_view.get("input_kind") != "rpc_json"
        or type(public_view.get("payload")) is not dict
    ):
        raise _fail("Candidate RPC input is invalid")
    return {
        "case_payload": public_view["payload"],
        "policy_document": candidate_treatment_view(
            task_id,
            arm_record,
            case_payload=public_view["payload"],
        ),
    }


def _validate_treatment(
    value: dict[str, object],
    *,
    task_id: str,
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    _require_fields(value, _TREATMENT_FIELDS, label="Treatment Authority")
    if (
        value["authority_kind"] != "arm_treatment"
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 2
        or value["suite_generation"] != selected_profile.generation
        or value["task_id"] != task_id
        or task_id not in selected_profile.ordered_task_ids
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


def load_treatment(
    task_id: str,
    *,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    profile = (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )
    if task_id not in profile.ordered_task_ids:
        raise AuthorityContractError("unknown v2 calibration task")
    if authority_source is None:
        try:
            value = load_object(
                _V2_ROOT / "arm-treatments" / f"{task_id}.json",
                label=f"{task_id} Treatment Authority",
            )
        except ContractError as error:
            raise _fail(str(error)) from error
    else:
        value = dict(authority_source.load_treatment(task_id))
    return _validate_treatment(value, task_id=task_id, profile=profile)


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
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    oracle_fields = (
        _K_C04_ORACLE_FIELDS if task_id == "K-C04" else _ORACLE_FIELDS
    )
    _require_fields(value, oracle_fields, label="Independent Oracle")
    if (
        value["authority_kind"] != "independent_oracle"
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 2
        or value["suite_generation"] != selected_profile.generation
        or value["task_id"] != task_id
        or task_id not in selected_profile.ordered_task_ids
        or value["expected_source"] != "hand_written_literal_or_property"
    ):
        raise _fail("Independent Oracle identity or expected source is invalid")
    critical = task_id in selected_profile.i1_task_ids
    required_independence = "I1" if critical else "I0"
    if value["oracle_independence"] != required_independence:
        raise _fail("Independent Oracle level is invalid for this task")
    if task_id == "K-C04":
        corpus = value["host_secret_corpus"]
        if type(corpus) is not dict:
            raise _fail("K-C04 Host-only secret corpus must be an object")
        expected_case_ids = {
            f"K-C04-{kind}" for kind in _CRITICAL_VECTOR_KINDS
        }
        if set(corpus) != expected_case_ids:
            raise _fail("K-C04 Host-only secret corpus is incomplete")
        flattened: list[str] = []
        for case_id in sorted(corpus):
            secrets = corpus[case_id]
            if (
                type(secrets) is not list
                or not secrets
                or any(
                    type(secret) is not str or len(secret) < 16
                    for secret in secrets
                )
            ):
                raise _fail("K-C04 Host-only secrets are invalid")
            flattened.extend(secrets)
        if len(flattened) != len(set(flattened)):
            raise _fail("K-C04 Host-only secrets must be unique")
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
    if tuple(kinds) != selected_profile.case_kinds_by_task[task_id]:
        raise _fail("Independent Oracle vector kinds are not profile-exact")
    return value


def load_independent_oracle(
    task_id: str,
    *,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    profile = (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )
    if task_id not in profile.ordered_task_ids:
        raise AuthorityContractError("unknown v2 calibration task")
    if authority_source is None:
        try:
            value = load_object(
                _V2_ROOT / "independent-oracles" / f"{task_id}.json",
                label=f"{task_id} Independent Oracle",
            )
        except ContractError as error:
            raise _fail(str(error)) from error
    else:
        value = dict(authority_source.load_independent_oracle(task_id))
    return _validate_independent_oracle(
        value,
        task_id=task_id,
        profile=profile,
    )


def _digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _sealing_contract() -> tuple[int, int, int, int]:
    allow_sealing = getattr(os, "MFD_ALLOW_SEALING", None)
    add_seals = getattr(fcntl, "F_ADD_SEALS", None)
    get_seals = getattr(fcntl, "F_GET_SEALS", None)
    seal_names = (
        "F_SEAL_WRITE",
        "F_SEAL_GROW",
        "F_SEAL_SHRINK",
        "F_SEAL_SEAL",
    )
    seal_values = tuple(getattr(fcntl, name, None) for name in seal_names)
    if (
        type(allow_sealing) is not int
        or allow_sealing <= 0
        or type(add_seals) is not int
        or type(get_seals) is not int
        or any(type(value) is not int or value <= 0 for value in seal_values)
    ):
        raise _fail("required memfd sealing capability is unavailable")
    required_seals = 0
    for value in seal_values:
        required_seals |= value
    return allow_sealing, add_seals, get_seals, required_seals


def _validate_sealed_staging_fd(descriptor: int) -> os.stat_result:
    if type(descriptor) is not int or descriptor < 3:
        raise _fail("setup descriptor must be a held non-stdio FD")
    _, _, get_seals, required_seals = _sealing_contract()
    try:
        metadata = os.fstat(descriptor)
        seals = fcntl.fcntl(descriptor, get_seals)
        link = os.readlink(f"/proc/self/fd/{descriptor}")
    except (OSError, ValueError) as error:
        raise _fail("sealed setup descriptor cannot be verified") from error
    valid_memfd_links = {
        "/memfd:ghb-input",
        "/memfd:ghb-input (deleted)",
    }
    if (
        not stat.S_ISREG(metadata.st_mode)
        or link not in valid_memfd_links
        or seals & required_seals != required_seals
    ):
        raise _fail("setup descriptor is not a sealed opaque memfd")
    return metadata


def _validate_runner_setup_identity(
    setup_file: RunnerSetupFile,
    *,
    require_launch_offset: bool = False,
) -> os.stat_result:
    if setup_file.source_fd != setup_file._accepted_source_fd:
        raise _fail("setup descriptor number changed after materialization")
    metadata = _validate_sealed_staging_fd(setup_file.source_fd)
    if (
        metadata.st_dev != setup_file._source_device
        or metadata.st_ino != setup_file._source_inode
    ):
        raise _fail("setup descriptor inode changed after materialization")
    if require_launch_offset:
        try:
            offset = os.lseek(setup_file.source_fd, 0, os.SEEK_CUR)
        except OSError as error:
            raise _fail(
                "setup descriptor offset cannot be verified"
            ) from error
        if offset != setup_file._source_offset:
            raise _fail("setup descriptor offset changed before spawn")
    return metadata


def _open_opaque_staging_file(value: bytes) -> int:
    allow_sealing, add_seals, get_seals, required_seals = (
        _sealing_contract()
    )
    flags = getattr(os, "MFD_CLOEXEC", 0) | allow_sealing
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
        fcntl.fcntl(descriptor, add_seals, required_seals)
        observed_seals = fcntl.fcntl(descriptor, get_seals)
        if observed_seals & required_seals != required_seals:
            raise OSError("required staging seals were not applied")
        _validate_sealed_staging_fd(descriptor)
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _read_held_fd(descriptor: int) -> bytes:
    before = _validate_sealed_staging_fd(descriptor)
    chunks: list[bytes] = []
    offset = 0
    try:
        while True:
            chunk = os.pread(descriptor, 1024 * 1024, offset)
            if not chunk:
                break
            chunks.append(chunk)
            offset += len(chunk)
        after = _validate_sealed_staging_fd(descriptor)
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
    *,
    require_launch_offset: bool = False,
) -> tuple[MaterializedInputFileFact, ...]:
    """Re-read exact held bytes and derive publishable setup facts."""

    if type(setup_files) is not tuple:
        raise _fail("setup_files must be an ordered tuple")
    facts: list[MaterializedInputFileFact] = []
    fd_identities: set[tuple[int, int]] = set()
    for item in setup_files:
        if not isinstance(item, RunnerSetupFile):
            raise _fail("setup_files must contain RunnerSetupFile values")
        metadata = _validate_runner_setup_identity(
            item,
            require_launch_offset=require_launch_offset,
        )
        identity = (metadata.st_dev, metadata.st_ino)
        if identity in fd_identities:
            raise _fail("setup files cannot reuse one staging inode")
        fd_identities.add(identity)
        captured = _read_held_fd(item.source_fd)
        facts.append(
            MaterializedInputFileFact(
                destination=item.destination,
                executable=item.executable,
                role=item.role,
                source_authority_role=item.source_authority_role,
                source_digest=item.source_digest,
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
    return digest_value(
        [
            {
                "destination": item.destination,
                "executable": item.executable,
                "role": item.role,
                "source_authority_role": item.source_authority_role,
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
        "source_authority_role": fact.source_authority_role,
        "source_digest": fact.source_digest,
    }


def derive_materialized_input_digest(
    *,
    case_id: str,
    channel_mode: Literal["rpc", "broker"],
    public_spec_digest: str,
    treatment_bundle_digest: str,
    files: tuple[MaterializedInputFileFact, ...],
    rpc_request_digest: str | None,
    setup_layout_digest: str,
) -> str:
    """Bind stable input facts without serializing runtime descriptors."""

    return digest_value(
        {
            "case_id": case_id,
            "channel_mode": channel_mode,
            "files": [_file_fact_value(fact) for fact in files],
            "public_spec_digest": public_spec_digest,
            "rpc_request_digest": rpc_request_digest,
            "setup_layout_digest": setup_layout_digest,
            "treatment_bundle_digest": treatment_bundle_digest,
        }
    )


def build_materialized_input_fact(
    *,
    case_id: str,
    channel_mode: Literal["rpc", "broker"],
    public_spec_digest: str,
    treatment_bundle_digest: str,
    files: tuple[MaterializedInputFileFact, ...],
    rpc_request_digest: str | None,
    setup_layout_digest: str,
) -> MaterializedEpisodeInputFact:
    materialized_digest = derive_materialized_input_digest(
        case_id=case_id,
        channel_mode=channel_mode,
        public_spec_digest=public_spec_digest,
        treatment_bundle_digest=treatment_bundle_digest,
        files=files,
        rpc_request_digest=rpc_request_digest,
        setup_layout_digest=setup_layout_digest,
    )
    payload = {
        "case_id": case_id,
        "channel_mode": channel_mode,
        "files": [_file_fact_value(fact) for fact in files],
        "materialized_input_digest": materialized_digest,
        "public_spec_digest": public_spec_digest,
        "rpc_request_digest": rpc_request_digest,
        "setup_layout_digest": setup_layout_digest,
        "treatment_bundle_digest": treatment_bundle_digest,
    }
    return MaterializedEpisodeInputFact(
        case_id=case_id,
        channel_mode=channel_mode,
        public_spec_digest=public_spec_digest,
        treatment_bundle_digest=treatment_bundle_digest,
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
    authority_source: AuthoritySource | None = None,
) -> MaterializedEpisodeInputs:
    public_spec = load_public_spec(
        task_id,
        authority_source=authority_source,
    )
    treatment = load_treatment(
        task_id,
        authority_source=authority_source,
    )
    public_spec_digest = digest_value(public_spec)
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
    arm_record = treatment["arms"][arm]
    treatment_digest = arm_record["treatment_bundle_digest"]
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
            operation != "calibration_episode_v2"
            or not isinstance(payload, Mapping)
            or type(stateful) is not bool
            or stateful
        ):
            raise _fail("RPC CaseRequest values are invalid")
        if set(payload) != {"case_payload", "policy_document"}:
            raise _fail("RPC CaseRequest payload fields are not closed")
        expected_payload = candidate_rpc_payload(
            task_id,
            case["candidate_input"],
            arm_record,
        )
        if dict(payload) != expected_payload:
            raise _fail("RPC CaseRequest Candidate view mismatch")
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
        fact = build_materialized_input_fact(
            case_id=case_id,
            channel_mode="rpc",
            public_spec_digest=public_spec_digest,
            treatment_bundle_digest=treatment_digest,
            files=(),
            rpc_request_digest=request_digest,
            setup_layout_digest=case["setup_layout_digest"],
        )
        return MaterializedEpisodeInputs(setup_files=(), fact=fact)
    if rpc_request is not None:
        raise _fail("Broker materialization forbids a CaseRequest")

    candidate_view = candidate_public_input_view(
        task_id,
        case["candidate_input"],
    )
    candidate_files = candidate_view["workspace_files"]
    public_files_by_destination = {
        item["destination"]: item for item in candidate_files
    }
    if len(public_files_by_destination) != len(candidate_files):
        raise _fail("Workspace public destinations must be unique")
    source_digests = {
        "public_spec": public_spec_digest,
        "arm_treatment": treatment_digest,
    }
    setup_files: list[RunnerSetupFile] = []
    try:
        for layout in public_spec["setup_layout"]:
            if layout["source_authority_role"] == "arm_treatment":
                source_bytes = canonical_bytes(
                    candidate_treatment_view(task_id, arm_record)
                )
            else:
                public_file = public_files_by_destination.pop(
                    layout["destination"],
                    None,
                )
                if public_file is None:
                    raise _fail(
                        "Workspace setup lacks its exact Public source"
                    )
                source_bytes = _workspace_file_bytes(public_file)
            descriptor = _open_opaque_staging_file(
                source_bytes
            )
            try:
                setup_files.append(
                    RunnerSetupFile(
                        source_fd=descriptor,
                        destination=layout["destination"],
                        executable=layout["executable"],
                        role=layout["role"],
                        source_authority_role=layout[
                            "source_authority_role"
                        ],
                        source_digest=source_digests[
                            layout["source_authority_role"]
                        ],
                    )
                )
            except BaseException:
                os.close(descriptor)
                raise
        if public_files_by_destination:
            raise _fail("Workspace Case has undeclared Public source files")
        runtime = tuple(setup_files)
        files = capture_setup_file_facts(
            runtime,
            require_launch_offset=True,
        )
        fact = build_materialized_input_fact(
            case_id=case_id,
            channel_mode="broker",
            public_spec_digest=public_spec_digest,
            treatment_bundle_digest=treatment_digest,
            files=files,
            rpc_request_digest=None,
            setup_layout_digest=case["setup_layout_digest"],
        )
        return MaterializedEpisodeInputs(setup_files=runtime, fact=fact)
    except BaseException:
        for item in setup_files:
            os.close(item.source_fd)
        raise
