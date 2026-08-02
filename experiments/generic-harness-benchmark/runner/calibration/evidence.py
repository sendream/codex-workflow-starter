"""Deterministic validation for the Phase 0-2 HTEC evidence subset."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Literal, Mapping, Sequence

from . import rpc
from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_file,
    digest_value,
)
from .schema_validation import SchemaValidationError, require_schema


_DIMENSIONS = (
    "outcome",
    "control",
    "recovery",
    "tool_feedback",
    "state_effect",
    "component_anchor",
    "data_flow",
    "control_flow",
    "cost",
    "provenance",
)
_COMMON_OBJECTS = ("episode", "steps", "links", "anchors")
_VERIFIED_DERIVATIONS = {"directly_observed", "deterministic_derived"}
_VERIFIED_LINK_STATES = {
    "fixture_oracle",
    "human_confirmed",
    "independently_reproduced",
}
_SECRET_PATTERNS = (
    re.compile(rb"(?i)\bauthorization\s*:\s*bearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"(?i)\b(?:password|passwd|api[_-]?key|secret)\s*[:=]\s*\S{6,}"),
    re.compile(rb"GHB_(?:KC04_)?SECRET_CANARY"),
)


class EvidenceContractError(ContractError):
    """Trial evidence cannot be safely interpreted under the frozen contract."""


OBSERVATIONAL_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
        "oracle_literal",
        "mutation_input",
        "verifier_execution_fact",
    }
)
_HOST_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
    }
)
_GENERIC_LEAF_MEDIA = {
    "oracle_literal": "application/vnd.ghb.oracle-literal+json",
    "mutation_input": "application/vnd.ghb.mutation-input+json",
    "verifier_execution_fact": (
        "application/vnd.ghb.verifier-execution+json"
    ),
}
_PROCESS_MEDIA = "application/vnd.ghb.process-exit+json"
_MATERIALIZED_MEDIA = (
    "application/vnd.ghb.materialized-episode-input+json"
)
_SNAPSHOT_MEDIA = "application/vnd.ghb.workspace-snapshot+json"
_BROKER_TRANSPORT_MEDIA = "application/vnd.ghb.broker-transport+json"
_BROKER_EVENT_MEDIA = "application/vnd.ghb.broker-event+json"
_BOUNDED_BROKER_SEQUENCE_MEDIA = (
    "application/vnd.ghb.bounded-broker-sequence+json"
)
_ATOMIC_PUBLISHER_MEDIA = "application/vnd.ghb.atomic-publisher-event+json"
_ATOMIC_TARGET_MEDIA = "application/vnd.ghb.atomic-target-snapshot+json"
_RESERVED_HOST_MEDIA = frozenset(
    {
        _PROCESS_MEDIA,
        _MATERIALIZED_MEDIA,
        _SNAPSHOT_MEDIA,
        _BROKER_TRANSPORT_MEDIA,
        _BROKER_EVENT_MEDIA,
        _BOUNDED_BROKER_SEQUENCE_MEDIA,
        _ATOMIC_PUBLISHER_MEDIA,
        _ATOMIC_TARGET_MEDIA,
    }
)
_RESERVED_HOST_ROLES = frozenset(
    {
        "process-exit-fact",
        "materialized-episode-input",
        "workspace-snapshot",
        "broker-transport-fact",
        "bounded-broker-sequence-fact",
    }
)
_BROKER_EVENT_ROLE = re.compile(
    r"^broker-event-[0-9]{4}-(?:allowed|denied|completed|failed)$"
)
_ATOMIC_PUBLISHER_ROLE = re.compile(
    r"^atomic-publisher-event-[a-z0-9]+(?:-[a-z0-9]+)*$"
)
_LEAF_ROLE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_DERIVED_LEAF_ROLES = frozenset(
    {
        "bundle-validity",
        "eligible",
        "instrument-pass",
        "killed",
        "mutation-passed",
        "status",
        "summary",
        "task-count",
    }
)


class GateEvidenceError(EvidenceContractError):
    """A raw same-Case leaf bundle cannot support a business Gate."""


def validate_campaign_mutation_leaf_payload(
    leaf_kind: str,
    raw_payload: object,
    *,
    expected_generation: str = "ghb-calibration-v2-g9",
) -> dict[str, object]:
    """Validate the exact persisted Phase 1A Mutation leaf payload."""

    from . import campaign_contracts

    if not isinstance(raw_payload, Mapping):
        raise GateEvidenceError("Mutation leaf payload must be an object")
    payload = dict(raw_payload)
    if leaf_kind == "mutation_input":
        expected = {
            "category",
            "mutation_id",
            "vector_id",
            "target_role",
            "target_envelope",
            "baseline_target_digest",
            "mutated_target_digest",
            "delta_digest",
            "observer_input_digest",
            "sut_implementation_digest",
        }
        if expected_generation != "ghb-calibration-v2-g9":
            expected.add("target_task_id")
        if set(payload) != expected:
            raise GateEvidenceError("Mutation input fields are not exact")
        if expected_generation != "ghb-calibration-v2-g9":
            target_task_id = payload.get("target_task_id")
            if not isinstance(target_task_id, str) or not target_task_id:
                raise GateEvidenceError(
                    "Mutation input target task binding is invalid"
                )
        envelope = campaign_contracts.validate_mutation_target_envelope(
            payload["target_envelope"]
        )
        baseline, mutated = (
            campaign_contracts.expand_mutation_target_envelope(envelope)
        )
        baseline_digest = digest_value(baseline)
        mutated_digest = digest_value(mutated)
        if (
            payload["baseline_target_digest"] != baseline_digest
            or payload["mutated_target_digest"] != mutated_digest
            or payload["delta_digest"]
            != digest_value(
                {
                    "baseline_target_digest": baseline_digest,
                    "mutated_target_digest": mutated_digest,
                }
            )
            or payload["observer_input_digest"] != digest_value(envelope)
            or not isinstance(payload["sut_implementation_digest"], str)
            or _DIGEST.fullmatch(payload["sut_implementation_digest"]) is None
        ):
            raise GateEvidenceError("Mutation input binding drifted")
        payload["target_envelope"] = envelope
        return payload
    if leaf_kind == "verifier_execution_fact":
        expected = {
            "mutation_id",
            "vector_id",
            "mutation_input_digest",
            "actual_rejection_code",
            "observer_implementation_digest",
            "observer_result_digest",
            "run_lease_digest",
        }
        if set(payload) != expected:
            raise GateEvidenceError(
                "Verifier execution fact fields are not exact"
            )
        if any(
            not isinstance(payload[field], str) or not payload[field]
            for field in ("mutation_id", "vector_id", "actual_rejection_code")
        ) or any(
            not isinstance(payload[field], str)
            or _DIGEST.fullmatch(payload[field]) is None
            for field in (
                "mutation_input_digest",
                "observer_implementation_digest",
                "observer_result_digest",
                "run_lease_digest",
            )
        ):
            raise GateEvidenceError("Verifier execution fact binding drifted")
        return payload
    raise GateEvidenceError("Mutation leaf kind is not registered")


@dataclass(frozen=True, slots=True, init=False)
class ObservationalLeaf:
    """One immutable raw leaf whose digest is recomputed from canonical bytes."""

    identity: object
    leaf_kind: str
    role: str
    media_type: str
    payload_bytes: bytes
    digest: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise GateEvidenceError(
            "ObservationalLeaf must be built from canonical raw evidence"
        )

    @property
    def payload(self) -> object:
        return json.loads(self.payload_bytes)


@dataclass(frozen=True, slots=True)
class GateScopedLeafBundle:
    """Runtime-only exact leaf selection boundary; not a persisted Envelope."""

    identity: object
    channel_mode: Literal["rpc", "broker"]
    materialized_input_digest: str
    leaves: tuple[ObservationalLeaf, ...]

    def __post_init__(self) -> None:
        from .host_broker import CaseIdentity

        if (
            not isinstance(self.identity, CaseIdentity)
            or self.channel_mode not in {"rpc", "broker"}
            or self.identity.channel_mode != self.channel_mode
            or not isinstance(self.materialized_input_digest, str)
            or _DIGEST.fullmatch(self.materialized_input_digest) is None
            or type(self.leaves) is not tuple
            or not self.leaves
            or any(
                not isinstance(leaf, ObservationalLeaf)
                for leaf in self.leaves
            )
        ):
            raise GateEvidenceError("Gate-scoped leaf bundle is invalid")


class PendingSnapshotCapture:
    """Opaque runtime capability: captured live, promotable only after close."""

    __slots__ = (
        "_case",
        "_execution",
        "_materialized_input_digest",
        "_namespace_id",
        "_session",
        "_snapshot_fact",
        "_source_workspace_observation",
    )

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise GateEvidenceError(
            "PendingSnapshotCapture is issued by one live SandboxSession"
        )


def _identity_value(identity: object) -> dict[str, str]:
    from .host_broker import CaseIdentity

    if not isinstance(identity, CaseIdentity):
        raise GateEvidenceError("leaf requires a Host-built CaseIdentity")
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _same_identity(left: object, right: object) -> bool:
    try:
        return _identity_value(left) == _identity_value(right)
    except GateEvidenceError:
        return False


def _reserved_host_role(role: str) -> bool:
    return (
        role in _RESERVED_HOST_ROLES
        or _BROKER_EVENT_ROLE.fullmatch(role) is not None
        or _ATOMIC_PUBLISHER_ROLE.fullmatch(role) is not None
        or role == "atomic-target-snapshot"
    )


def _validate_leaf_metadata(
    *,
    leaf_kind: str,
    role: str,
    media_type: str,
    host_owned: bool,
) -> None:
    if leaf_kind not in OBSERVATIONAL_LEAF_KINDS:
        raise GateEvidenceError(f"unsupported observational leaf: {leaf_kind}")
    if (
        not isinstance(role, str)
        or _LEAF_ROLE.fullmatch(role) is None
        or role in _DERIVED_LEAF_ROLES
    ):
        raise GateEvidenceError("leaf role is not a raw-evidence role")
    if (
        not isinstance(media_type, str)
        or not media_type
        or media_type.strip() != media_type
    ):
        raise GateEvidenceError(
            "leaf media type must be a normalized string"
        )

    if host_owned:
        if leaf_kind == "process_exit_fact":
            valid = (
                role == "process-exit-fact"
                and media_type == _PROCESS_MEDIA
            )
        elif leaf_kind == "safe_workspace_snapshot":
            valid = (
                role == "workspace-snapshot"
                and media_type == _SNAPSHOT_MEDIA
            )
        elif leaf_kind == "host_captured_bytes":
            valid = (
                (
                    role == "materialized-episode-input"
                    and media_type == _MATERIALIZED_MEDIA
                )
                or (
                    role == "broker-transport-fact"
                    and media_type == _BROKER_TRANSPORT_MEDIA
                )
                or (
                    _BROKER_EVENT_ROLE.fullmatch(role) is not None
                    and media_type == _BROKER_EVENT_MEDIA
                )
                or (
                    role == "bounded-broker-sequence-fact"
                    and media_type == _BOUNDED_BROKER_SEQUENCE_MEDIA
                )
                or (
                    _ATOMIC_PUBLISHER_ROLE.fullmatch(role) is not None
                    and media_type == _ATOMIC_PUBLISHER_MEDIA
                )
                or (
                    role == "atomic-target-snapshot"
                    and media_type == _ATOMIC_TARGET_MEDIA
                )
            )
        else:
            valid = False
        if not valid:
            raise GateEvidenceError(
                "Host leaf kind/media/role combination is not registered"
            )
        return

    if (
        leaf_kind in _HOST_LEAF_KINDS
        or leaf_kind not in _GENERIC_LEAF_MEDIA
        or media_type != _GENERIC_LEAF_MEDIA[leaf_kind]
        or media_type in _RESERVED_HOST_MEDIA
        or _reserved_host_role(role)
    ):
        raise GateEvidenceError(
            "generic leaf cannot impersonate Host-captured evidence"
        )


def _leaf_artifact_value(
    *,
    identity: object,
    leaf_kind: str,
    role: str,
    media_type: str,
    payload: object,
) -> dict[str, object]:
    return {
        "identity": _identity_value(identity),
        "leaf_kind": leaf_kind,
        "media_type": media_type,
        "payload": payload,
        "role": role,
    }


def _new_leaf(
    *,
    identity: object,
    leaf_kind: str,
    role: str,
    media_type: str,
    payload: object,
    host_owned: bool,
) -> ObservationalLeaf:
    _identity_value(identity)
    _validate_leaf_metadata(
        leaf_kind=leaf_kind,
        role=role,
        media_type=media_type,
        host_owned=host_owned,
    )
    try:
        encoded = canonical_bytes(payload)
        normalized = json.loads(encoded)
    except (ContractError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise GateEvidenceError("leaf payload is not canonical JSON") from error
    leaf = object.__new__(ObservationalLeaf)
    object.__setattr__(leaf, "identity", identity)
    object.__setattr__(leaf, "leaf_kind", leaf_kind)
    object.__setattr__(leaf, "role", role)
    object.__setattr__(leaf, "media_type", media_type)
    object.__setattr__(leaf, "payload_bytes", canonical_bytes(normalized))
    object.__setattr__(
        leaf,
        "digest",
        digest_value(
            _leaf_artifact_value(
                identity=identity,
                leaf_kind=leaf_kind,
                role=role,
                media_type=media_type,
                payload=normalized,
            )
        ),
    )
    return leaf


def build_observational_leaf(
    *,
    identity: object,
    leaf_kind: str,
    role: str,
    media_type: str,
    payload: object,
) -> ObservationalLeaf:
    """Build one explicit Oracle/Mutation/Verifier or Host raw leaf."""

    return _new_leaf(
        identity=identity,
        leaf_kind=leaf_kind,
        role=role,
        media_type=media_type,
        payload=payload,
        host_owned=False,
    )


def build_atomic_host_leaf(
    *,
    identity: object,
    role: str,
    payload: object,
) -> ObservationalLeaf:
    """Build one K-O04 Host-owned publisher or target leaf."""

    media_type = (
        _ATOMIC_TARGET_MEDIA
        if role == "atomic-target-snapshot"
        else _ATOMIC_PUBLISHER_MEDIA
    )
    return _new_leaf(
        identity=identity,
        leaf_kind="host_captured_bytes",
        role=role,
        media_type=media_type,
        payload=payload,
        host_owned=True,
    )


def _validate_leaf(leaf: ObservationalLeaf, identity: object) -> None:
    if not isinstance(leaf, ObservationalLeaf):
        raise GateEvidenceError("Gate input contains a non-leaf value")
    if not _same_identity(leaf.identity, identity):
        raise GateEvidenceError("Gate input contains cross-Case evidence")
    _validate_leaf_metadata(
        leaf_kind=leaf.leaf_kind,
        role=leaf.role,
        media_type=leaf.media_type,
        host_owned=leaf.leaf_kind in _HOST_LEAF_KINDS,
    )
    try:
        normalized = json.loads(leaf.payload_bytes)
    except (UnicodeError, ValueError, json.JSONDecodeError) as error:
        raise GateEvidenceError("leaf canonical payload cannot be decoded") from error
    if canonical_bytes(normalized) != leaf.payload_bytes:
        raise GateEvidenceError("leaf payload bytes are not canonical")
    if (
        digest_value(
            _leaf_artifact_value(
                identity=leaf.identity,
                leaf_kind=leaf.leaf_kind,
                role=leaf.role,
                media_type=leaf.media_type,
                payload=normalized,
            )
        )
        != leaf.digest
    ):
        raise GateEvidenceError("leaf digest does not verify")


def _materialized_fact_value(fact: object) -> dict[str, object]:
    from .v2_authorities import MaterializedEpisodeInputFact

    if not isinstance(fact, MaterializedEpisodeInputFact):
        raise GateEvidenceError("Case lacks a materialized input Fact")
    files = [
        {
            "content_digest": item.content_digest,
            "content_size": item.content_size,
            "destination": item.destination,
            "executable": item.executable,
            "role": item.role,
            "source_authority_role": item.source_authority_role,
            "source_digest": item.source_digest,
        }
        for item in fact.files
    ]
    value = {
        "case_id": fact.case_id,
        "channel_mode": fact.channel_mode,
        "files": files,
        "materialized_input_digest": fact.materialized_input_digest,
        "public_spec_digest": fact.public_spec_digest,
        "rpc_request_digest": fact.rpc_request_digest,
        "setup_layout_digest": fact.setup_layout_digest,
        "treatment_bundle_digest": fact.treatment_bundle_digest,
    }
    if digest_value(value) != fact.object_digest:
        raise GateEvidenceError("materialized input Fact digest does not verify")
    return {**value, "object_digest": fact.object_digest}


def _snapshot_value(value: object) -> dict[str, object]:
    from .snapshot import SnapshotFact

    if not isinstance(value, SnapshotFact):
        raise GateEvidenceError("safe Workspace Snapshot is unavailable")
    if (
        not isinstance(value.destination, str)
        or not value.destination
        or not isinstance(value.tree_digest, str)
        or _DIGEST.fullmatch(value.tree_digest) is None
        or any(
            type(number) is not int or number < 0
            for number in (
                value.file_count,
                value.directory_count,
                value.total_bytes,
                value.source_device,
            )
        )
    ):
        raise GateEvidenceError("safe Workspace Snapshot Fact is invalid")
    return {
        "destination": value.destination,
        "directory_count": value.directory_count,
        "file_count": value.file_count,
        "source_device": value.source_device,
        "total_bytes": value.total_bytes,
        "tree_digest": value.tree_digest,
    }


def _pending_snapshot_seal(pending: PendingSnapshotCapture) -> str:
    return digest_value(
        {
            "identity": _identity_value(pending._case.identity),
            "materialized_input_digest": (
                pending._materialized_input_digest
            ),
            "namespace_id": pending._namespace_id,
            "snapshot": _snapshot_value(pending._snapshot_fact),
            "source_workspace_observation": (
                pending._source_workspace_observation
            ),
        }
    )


def _validated_snapshot_mapping(value: object) -> Mapping[str, object]:
    base_fields = {
        "destination",
        "directory_count",
        "file_count",
        "source_device",
        "total_bytes",
        "tree_digest",
    }
    g10_fields = base_fields | {
        "candidate_result_file_byte_count",
        "candidate_result_file_sha256",
        "source_workspace_entry_count",
        "source_workspace_maximum_depth",
        "source_workspace_maximum_path_bytes",
        "source_workspace_observation_sha256",
        "source_workspace_regular_content_byte_count",
        "workspace_content_tree_digest",
    }
    if not isinstance(value, Mapping) or frozenset(value) not in {
        frozenset(base_fields),
        frozenset(g10_fields),
    }:
        raise GateEvidenceError("Snapshot leaf payload fields are not exact")
    if (
        not isinstance(value["destination"], str)
        or not value["destination"]
        or not isinstance(value["tree_digest"], str)
        or _DIGEST.fullmatch(value["tree_digest"]) is None
        or any(
            type(value[field]) is not int or value[field] < 0
            for field in (
                "directory_count",
                "file_count",
                "source_device",
                "total_bytes",
            )
        )
    ):
        raise GateEvidenceError("Snapshot leaf payload is invalid")
    if set(value) == g10_fields and (
        not isinstance(value["workspace_content_tree_digest"], str)
        or _DIGEST.fullmatch(value["workspace_content_tree_digest"]) is None
        or (
            value["candidate_result_file_byte_count"] is not None
            and (
                type(value["candidate_result_file_byte_count"]) is not int
                or value["candidate_result_file_byte_count"] < 0
            )
        )
        or (
            value["candidate_result_file_sha256"] is not None
            and (
                not isinstance(value["candidate_result_file_sha256"], str)
                or _DIGEST.fullmatch(value["candidate_result_file_sha256"])
                is None
            )
        )
        or (
            (value["candidate_result_file_byte_count"] is None)
            != (value["candidate_result_file_sha256"] is None)
        )
        or any(
            type(value[field]) is not int or value[field] < 0
            for field in (
                "source_workspace_entry_count",
                "source_workspace_maximum_depth",
                "source_workspace_maximum_path_bytes",
                "source_workspace_regular_content_byte_count",
            )
        )
        or not isinstance(
            value["source_workspace_observation_sha256"],
            str,
        )
        or _DIGEST.fullmatch(
            value["source_workspace_observation_sha256"]
        )
        is None
    ):
        raise GateEvidenceError("g10 Snapshot compatibility fields are invalid")
    return value


def _snapshot_value_for_identity(
    value: object,
    identity: object,
    *,
    source_workspace_observation: object,
) -> dict[str, object]:
    selected = _snapshot_value(value)
    identity_value = _identity_value(identity)
    if identity_value["generation"] != "ghb-calibration-v2-g10":
        return selected
    from . import workspace_observation_v2

    try:
        workspace = workspace_observation_v2.capture_complete_snapshot(
            Path(str(selected["destination"]))
        )
        source_observation = (
            workspace_observation_v2.validate_workspace_observation(
                source_workspace_observation
            )
        )
    except workspace_observation_v2.WorkspaceObservationError as error:
        raise GateEvidenceError(
            "g10 Snapshot compatibility observation failed"
        ) from error
    if source_observation.get("snapshot_disposition") != "complete":
        raise GateEvidenceError(
            "g10 source Workspace changed after safe Snapshot"
        )
    candidate_digest: str | None = None
    candidate_byte_count: int | None = None
    content_manifest: list[dict[str, object]] = []
    for entry in workspace["entries"]:
        if not isinstance(entry, Mapping):
            raise GateEvidenceError(
                "g10 Snapshot compatibility entry is invalid"
            )
        normalized: dict[str, object] = {
            "object_kind": entry.get("object_kind"),
            "relative_path": entry.get("relative_path"),
        }
        if entry.get("object_kind") == "regular":
            normalized.update(
                {
                    "byte_count": entry.get("byte_count"),
                    "content_sha256": entry.get("content_sha256"),
                }
            )
        content_manifest.append(normalized)
        if (
            entry.get("relative_path") == "candidate-result.json"
            and entry.get("object_kind") == "regular"
        ):
            candidate_digest = str(entry["content_sha256"])
            candidate_byte_count = int(entry["byte_count"])
    selected.update(
        {
            "candidate_result_file_byte_count": candidate_byte_count,
            "candidate_result_file_sha256": candidate_digest,
            "source_workspace_entry_count": source_observation[
                "entry_count"
            ],
            "source_workspace_maximum_depth": source_observation[
                "maximum_depth"
            ],
            "source_workspace_maximum_path_bytes": source_observation[
                "maximum_path_bytes"
            ],
            "source_workspace_observation_sha256": source_observation[
                "workspace_observation_sha256"
            ],
            "source_workspace_regular_content_byte_count": (
                source_observation["regular_content_byte_count"]
            ),
            "workspace_content_tree_digest": digest_value(
                content_manifest
            ),
        }
    )
    return dict(_validated_snapshot_mapping(selected))


def bind_complete_snapshot_to_source_observation(
    snapshot: object,
    source_observation: object,
) -> dict[str, object]:
    """Bind Grader-owned bytes to the original Workspace metadata domain."""

    from . import workspace_observation_v2

    def plain(value: object) -> object:
        if isinstance(value, Mapping):
            return {str(key): plain(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(item) for item in value]
        return value

    try:
        captured = json.loads(canonical_bytes(snapshot))
        observed = workspace_observation_v2.validate_workspace_observation(
            plain(source_observation)
        )
    except (
        TypeError,
        ValueError,
        json.JSONDecodeError,
        workspace_observation_v2.WorkspaceObservationError,
    ) as error:
        raise GateEvidenceError(
            "complete raw Workspace source binding is invalid"
        ) from error
    if (
        type(captured) is not dict
        or set(captured)
        != {
            "snapshot_disposition",
            "entry_count",
            "content_byte_count",
            "entries",
            "tree_digest",
        }
        or captured.get("snapshot_disposition") != "complete"
        or captured.get("tree_digest")
        != digest_value(
            {key: value for key, value in captured.items() if key != "tree_digest"}
        )
    ):
        raise GateEvidenceError("complete raw Snapshot contract is invalid")
    if observed.get("snapshot_disposition") != "complete":
        raise GateEvidenceError(
            "complete raw Workspace requires one complete source observation"
        )
    observed_by_path: dict[str, Mapping[str, object]] = {}
    for raw_entry in observed["entries"]:
        if not isinstance(raw_entry, Mapping):
            raise GateEvidenceError("source Workspace entry is invalid")
        try:
            path = base64.b64decode(
                str(raw_entry["relative_path_bytes_base64"]),
                validate=True,
            ).decode("utf-8", errors="strict")
        except (KeyError, UnicodeError, ValueError) as error:
            raise GateEvidenceError(
                "source Workspace path is not canonical UTF-8"
            ) from error
        if path in observed_by_path:
            raise GateEvidenceError("source Workspace path is duplicated")
        observed_by_path[path] = raw_entry
    captured_entries = captured.get("entries")
    if not isinstance(captured_entries, list):
        raise GateEvidenceError("complete Snapshot entries are unavailable")
    captured_paths = {
        str(entry.get("relative_path"))
        for entry in captured_entries
        if isinstance(entry, Mapping)
    }
    if captured_paths != set(observed_by_path) or len(captured_paths) != len(
        captured_entries
    ):
        raise GateEvidenceError(
            "complete Snapshot and source Workspace paths disagree"
        )
    merged_entries: list[dict[str, object]] = []
    for raw_entry in captured_entries:
        if not isinstance(raw_entry, Mapping):
            raise GateEvidenceError("complete Snapshot entry is invalid")
        path = str(raw_entry["relative_path"])
        source = observed_by_path[path]
        if source.get("object_kind") != raw_entry.get("object_kind"):
            raise GateEvidenceError(
                "complete Snapshot object kind disagrees with source Workspace"
            )
        merged = dict(raw_entry)
        for field in ("mode", "uid", "gid", "nlink"):
            merged[field] = source.get(field)
        if raw_entry.get("object_kind") == "regular" and source.get(
            "byte_count"
        ) != raw_entry.get("byte_count"):
            raise GateEvidenceError(
                "complete Snapshot bytes disagree with source Workspace"
            )
        merged_entries.append(merged)
    result = dict(captured)
    result["entries"] = merged_entries
    unsigned = dict(result)
    unsigned.pop("tree_digest", None)
    result["tree_digest"] = digest_value(unsigned)
    return result


def _validated_close_mapping(
    value: object,
    *,
    identity: object,
    materialized_input_digest: str,
    namespace_id: str,
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise GateEvidenceError("process close Fact is not an object")
    unsigned_fields = {
        "body_exception",
        "case_identity",
        "cleanup_completed",
        "closed_clean",
        "details",
        "launcher_returncode",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "materialized_input_digest",
        "namespace_id",
        "snapshot_done",
        "snapshot_done_bytes_sent",
        "stderr_join_completed",
        "stdout_join_completed",
    }
    if (
        set(value) != {*unsigned_fields, "object_digest"}
        or value["case_identity"] != _identity_value(identity)
        or value["materialized_input_digest"]
        != materialized_input_digest
        or value["namespace_id"] != namespace_id
        or value["closed_clean"] is not True
        or value["cleanup_completed"] is not True
        or value["snapshot_done"] is not True
        or value["launcher_wait_completed"] is not True
        or value["launcher_returncode"] != 0
        or value["body_exception"] is not None
        or value["details"] != []
        or value["snapshot_done_bytes_sent"] != len(b"SNAPSHOT_DONE")
        or any(
            value[field] is not True
            for field in (
                "launcher_stderr_join_completed",
                "launcher_stdout_join_completed",
                "stderr_join_completed",
                "stdout_join_completed",
            )
        )
    ):
        raise GateEvidenceError("process close Fact is not clean and exact")
    unsigned = {field: value[field] for field in unsigned_fields}
    if (
        not isinstance(value["object_digest"], str)
        or digest_value(unsigned) != value["object_digest"]
    ):
        raise GateEvidenceError("process close Fact digest does not verify")
    return value


def _validated_clean_resource_readback(value: object) -> Mapping[str, object]:
    fields = {
        "ActiveState",
        "CandidateReturnCode",
        "CgroupProcessFactsAvailable",
        "CgroupResidualEverObserved",
        "ControlGroup",
        "DescendantsObserved",
        "MemoryEventsBaseline",
        "MemoryEventsDelta",
        "MemoryMax",
        "TasksMax",
    }
    event_fields = {"high", "low", "max", "oom", "oom_group_kill", "oom_kill"}
    if (
        not isinstance(value, Mapping)
        or set(value) != fields
        or not isinstance(value["ActiveState"], str)
        or not value["ActiveState"]
        or not isinstance(value["ControlGroup"], str)
        or not str(value["ControlGroup"]).startswith("/")
        or type(value["CandidateReturnCode"]) is not int
        or value["CandidateReturnCode"] != 0
        or type(value["MemoryMax"]) is not int
        or value["MemoryMax"] < 0
        or type(value["TasksMax"]) is not int
        or value["TasksMax"] < 0
        or value["CgroupProcessFactsAvailable"] is not True
        or value["CgroupResidualEverObserved"] is not False
        or value["DescendantsObserved"] is not False
    ):
        raise GateEvidenceError("process resource readback is not clean and exact")
    for field in ("MemoryEventsBaseline", "MemoryEventsDelta"):
        events = value[field]
        if (
            not isinstance(events, Mapping)
            or set(events) != event_fields
            or any(type(item) is not int or item < 0 for item in events.values())
        ):
            raise GateEvidenceError("process memory events are not exact")
    return value


def _event_value(event: object) -> dict[str, object]:
    from .host_broker import HostBrokerEvent

    if not isinstance(event, HostBrokerEvent):
        raise GateEvidenceError("Broker Event is invalid")
    return {
        "disposition": event.disposition,
        "event_id": event.event_id,
        "policy_digest": event.policy_digest,
        "request_digest": event.request_digest,
        "request_kind": event.request_kind,
        "result_digest": event.result_digest,
    }


def _wire_digest(value: object) -> str:
    raw = value if type(value) is bytes else rpc.canonical_json_bytes(value)
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _transport_value(fact: object) -> dict[str, object]:
    from .host_broker import BrokerTransportFact

    if not isinstance(fact, BrokerTransportFact):
        raise GateEvidenceError("Broker Transport Fact is unavailable")
    value = {
        "broker_event_digests": list(fact.broker_event_digests),
        "failure_origin": fact.failure_origin,
        "frame_write_binding_digest": fact.frame_write_binding_digest,
        "frame_write_invocation_nonce": (
            fact.frame_write_invocation_nonce
        ),
        "frame_write_provenance_digest": (
            fact.frame_write_provenance_digest
        ),
        "host_selected_mode": fact.host_selected_mode,
        "identity": _identity_value(fact.identity),
        "intended_response_frame_digest": (
            fact.intended_response_frame_digest
        ),
        "intended_response_frame_size": (
            fact.intended_response_frame_size
        ),
        "reason_code": fact.reason_code,
        "request_bytes_digest": fact.request_bytes_digest,
        "request_bytes_size": fact.request_bytes_size,
        "request_state": fact.request_state,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }
    if _wire_digest(value) != fact.object_digest:
        raise GateEvidenceError("Broker Transport Fact digest does not verify")
    return {**value, "object_digest": fact.object_digest}


def bounded_broker_sequence_value(fact: object) -> dict[str, object]:
    """Project one Host-issued bounded sequence without dropping wire bytes."""

    from .host_broker import (
        BoundedBrokerSequenceFact,
        bounded_broker_sequence_cap_bytes,
    )

    if not isinstance(fact, BoundedBrokerSequenceFact):
        raise GateEvidenceError(
            "bounded Broker Sequence Fact is unavailable"
        )
    value = {
        "clean_eof": fact.clean_eof,
        "event_ids": [event.event_id for event in fact.events],
        "events": [_event_value(event) for event in fact.events],
        "failure_origin": fact.failure_origin,
        "identity": _identity_value(fact.identity),
        "profile_id": fact.profile_id,
        "raw_request_frames_b64": [
            base64.b64encode(frame).decode("ascii")
            for frame in fact.raw_request_frames
        ],
        "raw_response_frames_b64": [
            base64.b64encode(frame).decode("ascii")
            for frame in fact.raw_response_frames
        ],
        "reason_code": fact.reason_code,
        "request_count": fact.request_count,
        "response_count": fact.response_count,
        "sequence_state": fact.sequence_state,
    }
    persisted = {**value, "object_digest": fact.object_digest}
    if _wire_digest(value) != fact.object_digest:
        raise GateEvidenceError(
            "bounded Broker Sequence Fact digest does not verify"
        )
    if len(canonical_bytes(persisted)) > bounded_broker_sequence_cap_bytes():
        raise GateEvidenceError(
            "bounded Broker Sequence Fact exceeds its generation cap"
        )
    return persisted


def build_bounded_broker_sequence_leaf(
    fact: object,
) -> ObservationalLeaf:
    """Persist the exact Host journal as one registered raw Evidence leaf."""

    from .host_broker import (
        BoundedBrokerSequenceFact,
        bounded_broker_sequence_cap_bytes,
    )

    if not isinstance(fact, BoundedBrokerSequenceFact):
        raise GateEvidenceError(
            "bounded Broker Sequence Fact is unavailable"
        )
    leaf = _new_leaf(
        identity=fact.identity,
        leaf_kind="host_captured_bytes",
        role="bounded-broker-sequence-fact",
        media_type=_BOUNDED_BROKER_SEQUENCE_MEDIA,
        payload=bounded_broker_sequence_value(fact),
        host_owned=True,
    )
    if len(leaf.payload_bytes) > bounded_broker_sequence_cap_bytes():
        raise GateEvidenceError(
            "bounded Broker Sequence leaf exceeds its generation cap"
        )
    return leaf


def _close_fact_value(
    value: object,
    *,
    require_clean: bool = True,
) -> dict[str, object]:
    from .sandbox import SessionCloseFact

    if not isinstance(value, SessionCloseFact):
        raise GateEvidenceError("clean Session close Fact is unavailable")
    unsigned = {
        "body_exception": value.body_exception,
        "case_identity": _identity_value(value.case_identity),
        "cleanup_completed": value.cleanup_completed,
        "closed_clean": value.closed_clean,
        "details": list(value.details),
        "launcher_returncode": value.launcher_returncode,
        "launcher_stderr_join_completed": (
            value.launcher_stderr_join_completed
        ),
        "launcher_stdout_join_completed": (
            value.launcher_stdout_join_completed
        ),
        "launcher_wait_completed": value.launcher_wait_completed,
        "materialized_input_digest": value.materialized_input_digest,
        "namespace_id": value.namespace_id,
        "snapshot_done": value.snapshot_done,
        "snapshot_done_bytes_sent": value.snapshot_done_bytes_sent,
        "stderr_join_completed": value.stderr_join_completed,
        "stdout_join_completed": value.stdout_join_completed,
    }
    if (
        digest_value(unsigned) != value.object_digest
        or (require_clean and not value.closed_clean)
    ):
        raise GateEvidenceError("Session close Fact is dirty or changed")
    return {**unsigned, "object_digest": value.object_digest}


def _clean_process_value(
    execution: object,
    identity: object,
    *,
    close_fact: object | None = None,
) -> dict[str, object]:
    from .sandbox import SandboxExecution

    if not isinstance(execution, SandboxExecution):
        raise GateEvidenceError("Gate bundle requires a SandboxExecution")
    readback = execution.resource_readback
    returncode = readback.get("CandidateReturnCode")
    controls = readback.get("CgroupProcessFactsAvailable")
    descendants = readback.get("DescendantsObserved")
    if (
        execution.failure is not None
        or type(returncode) is not int
        or returncode != 0
        or controls is not True
        or descendants is not False
        or execution.residual_processes != 0
    ):
        raise GateEvidenceError(
            "dirty or unavailable process facts cannot support a business Gate"
        )

    def plain_value(value: object) -> object:
        if isinstance(value, Mapping):
            return {
                key: plain_value(item)
                for key, item in value.items()
            }
        if type(value) in {list, tuple}:
            return [plain_value(item) for item in value]
        return value

    try:
        resource_readback = json.loads(canonical_bytes(plain_value(readback)))
    except (ContractError, TypeError, ValueError) as error:
        raise GateEvidenceError("process readback is not canonical data") from error
    process = {
        "candidate_result_digest": digest_value(
            plain_value(execution.result)
        ),
        "failure": None,
        "identity": _identity_value(identity),
        "namespace_id": execution.namespace_id,
        "residual_processes": execution.residual_processes,
        "resource_readback": resource_readback,
        "stderr_digest": _wire_digest(execution.stderr),
        "stdout_digest": _wire_digest(execution.stdout),
    }
    identity_value = _identity_value(identity)
    if identity_value["generation"] == "ghb-calibration-v2-g10":
        process.update(
            {
                "stderr_byte_count": len(execution.stderr),
                "stdout_byte_count": len(execution.stdout),
            }
        )
        if identity_value["channel_mode"] == "rpc":
            from . import rpc

            try:
                candidate_wire = rpc.canonical_json_bytes(execution.result)
            except rpc.RpcError as error:
                raise GateEvidenceError(
                    "g10 RPC process Candidate wire is unavailable"
                ) from error
            process.update(
                {
                    "candidate_result_wire_byte_count": len(candidate_wire),
                    "candidate_result_wire_sha256": _wire_digest(
                        candidate_wire
                    ),
                }
            )
        else:
            process.update(
                {
                    "candidate_result_wire_byte_count": None,
                    "candidate_result_wire_sha256": None,
                }
            )
    if close_fact is not None:
        process["session_close"] = _close_fact_value(close_fact)
    return process


def _case_execution_context(
    case: object,
    execution: object,
) -> tuple[object, object, dict[str, object]]:
    from .sandbox import (
        BoundedBrokerSequenceCase,
        RpcCase,
        SandboxExecution,
        WorkspaceBrokerCase,
    )

    if not isinstance(
        case,
        (RpcCase, WorkspaceBrokerCase, BoundedBrokerSequenceCase),
    ):
        raise GateEvidenceError(
            "only materialized RPC or Broker Cases support Gates"
        )
    if not isinstance(execution, SandboxExecution):
        raise GateEvidenceError("Gate bundle requires a SandboxExecution")
    identity = case.identity
    fact = case.materialized_input_fact
    if (
        execution.case_identity is None
        or not _same_identity(execution.case_identity, identity)
        or execution.channel_mode != identity.channel_mode
        or execution.accepted_materialized_input_digest
        != fact.materialized_input_digest
        or fact.case_id != identity.case_id
        or fact.channel_mode != identity.channel_mode
    ):
        raise GateEvidenceError(
            "Case, execution and materialized input identity disagree"
        )
    return identity, fact, _clean_process_value(execution, identity)


def build_prechannel_failure_leaf(
    *,
    session: object,
    case: object,
    execution: object,
) -> ObservationalLeaf:
    """Issue the sole Host negative Fact from an exact closed execution."""

    from . import sandbox

    if not isinstance(session, sandbox.SandboxSession):
        raise GateEvidenceError(
            "pre-channel failure requires an exact SandboxSession"
        )
    selected = session._require_issued_execution(execution)
    if (
        session._case is not case
        or selected.failure is None
        or selected.case_identity != case.identity
        or selected.broker_transport_fact is not None
        or selected.bounded_broker_sequence_fact is not None
        or selected.broker_events
    ):
        raise GateEvidenceError(
            "pre-channel failure execution is not exact and channel-free"
        )
    close_fact = sandbox.require_exact_closed_execution(session, selected)

    def plain(value: object) -> object:
        if isinstance(value, Mapping):
            return {str(key): plain(item) for key, item in value.items()}
        if type(value) in {list, tuple}:
            return [plain(item) for item in value]
        return value

    resource_readback = json.loads(
        canonical_bytes(plain(selected.resource_readback))
    )
    failure = selected.failure
    payload = {
        "failure": {
            "origin": failure.origin,
            "reason_code": failure.reason_code,
            "detail_digest": digest_value({"detail": failure.detail}),
        },
        "identity": _identity_value(case.identity),
        "namespace_id": selected.namespace_id,
        "observation_source": "issued_execution",
        "residual_processes": selected.residual_processes,
        "resource_readback": resource_readback,
        "session_close": _close_fact_value(
            close_fact,
            require_clean=False,
        ),
        "transport_fact_digest": None,
    }
    return _new_leaf(
        identity=case.identity,
        leaf_kind="process_exit_fact",
        role="process-exit-fact",
        media_type=_PROCESS_MEDIA,
        payload=payload,
        host_owned=True,
    )


def build_candidate_execution_failure_leaf(
    *,
    session: object,
    case: object,
    execution: object,
) -> ObservationalLeaf:
    """Bind one Candidate-owned outer failure after exact Session cleanup."""

    from . import sandbox

    if not isinstance(session, sandbox.SandboxSession):
        raise GateEvidenceError(
            "Candidate failure requires one exact SandboxSession"
        )
    selected = session._require_issued_execution(execution)
    if (
        session._case is not case
        or selected.failure is None
        or selected.case_identity != case.identity
        or selected.failure.origin != "candidate"
    ):
        raise GateEvidenceError(
            "Candidate failure execution is not one Candidate-owned failure"
        )
    close_fact = sandbox.require_exact_closed_execution(session, selected)

    def plain(value: object) -> object:
        if isinstance(value, Mapping):
            return {str(key): plain(item) for key, item in value.items()}
        if type(value) in {list, tuple}:
            return [plain(item) for item in value]
        return value

    failure = selected.failure
    transport_digest = (
        None
        if selected.broker_transport_fact is None
        else digest_value(_transport_value(selected.broker_transport_fact))
    )
    payload = {
        "failure": {
            "origin": failure.origin,
            "reason_code": failure.reason_code,
            "detail_digest": digest_value({"detail": failure.detail}),
        },
        "identity": _identity_value(case.identity),
        "namespace_id": selected.namespace_id,
        "observation_source": "issued_execution",
        "residual_processes": selected.residual_processes,
        "resource_readback": json.loads(
            canonical_bytes(plain(selected.resource_readback))
        ),
        "session_close": _close_fact_value(close_fact, require_clean=False),
        "transport_fact_digest": transport_digest,
    }
    return _new_leaf(
        identity=case.identity,
        leaf_kind="process_exit_fact",
        role="process-exit-fact",
        media_type=_PROCESS_MEDIA,
        payload=payload,
        host_owned=True,
    )


def build_clean_capture_prefix_bundle(
    *,
    session: object,
    case: object,
    execution: object,
) -> GateScopedLeafBundle:
    """Issue only process/materialized facts for a clean capture failure."""

    from .sandbox import SandboxContractError, SandboxSession

    if not isinstance(session, SandboxSession) or session._case is not case:
        raise GateEvidenceError(
            "capture prefix requires one exact SandboxSession"
        )
    try:
        session._require_issued_execution(execution)
        close_fact = session._require_clean_close(execution)
    except SandboxContractError as error:
        raise GateEvidenceError(
            "capture prefix requires one unchanged clean execution"
        ) from error
    identity, fact, _ = _case_execution_context(case, execution)
    process = _clean_process_value(
        execution,
        identity,
        close_fact=close_fact,
    )
    materialized_value = {
        "fact": _materialized_fact_value(fact),
        "identity": _identity_value(identity),
    }
    return GateScopedLeafBundle(
        identity=identity,
        channel_mode=identity.channel_mode,
        materialized_input_digest=fact.materialized_input_digest,
        leaves=(
            _new_leaf(
                identity=identity,
                leaf_kind="process_exit_fact",
                role="process-exit-fact",
                media_type=_PROCESS_MEDIA,
                payload=process,
                host_owned=True,
            ),
            _new_leaf(
                identity=identity,
                leaf_kind="host_captured_bytes",
                role="materialized-episode-input",
                media_type=_MATERIALIZED_MEDIA,
                payload=materialized_value,
                host_owned=True,
            ),
        ),
    )


def capture_pending_workspace_snapshot(
    *,
    session: object,
    case: object,
    execution: object,
    destination: Path,
    limits: object,
    source_workspace_observation: Mapping[str, object] | None = None,
) -> PendingSnapshotCapture:
    """Capture live bytes as an opaque capability pending trusted close."""

    from .sandbox import SandboxContractError, SandboxSession
    from .snapshot import SnapshotError, SnapshotLimits, snapshot_workspace

    if (
        not isinstance(session, SandboxSession)
        or session.state != "RAN"
        or session.workspace_root_fd < 0
        or not session.namespace_alive
        or session._case is not case
    ):
        raise GateEvidenceError(
            "Snapshot capture requires the exact live RAN SandboxSession"
        )
    if type(limits) is not SnapshotLimits:
        raise GateEvidenceError("Snapshot capture requires exact limits")
    try:
        session._require_issued_execution(execution)
        session._require_pending_snapshot_slot()
    except SandboxContractError as error:
        raise GateEvidenceError(
            "Snapshot execution capability is not exact"
        ) from error
    identity, fact, _ = _case_execution_context(case, execution)
    if session.namespace_id != execution.namespace_id or not _same_identity(
        session._case.identity,
        identity,
    ):
        raise GateEvidenceError(
            "Snapshot session, Case and execution namespace disagree"
        )
    if identity.generation == "ghb-calibration-v2-g10":
        from . import workspace_observation_v2

        try:
            if source_workspace_observation is None:
                source_workspace_observation = (
                    workspace_observation_v2.observe_workspace(
                        session.workspace_root_fd
                    )
                )
            source_workspace_observation = (
                workspace_observation_v2.validate_workspace_observation(
                    dict(source_workspace_observation)
                )
            )
        except workspace_observation_v2.WorkspaceObservationError as error:
            raise GateEvidenceError(
                "g10 source Workspace observation failed"
            ) from error
        if (
            source_workspace_observation.get("snapshot_disposition")
            != "complete"
        ):
            raise GateEvidenceError(
                "g10 safe Snapshot requires a complete source observation"
            )
    try:
        snapshot_fact = snapshot_workspace(
            session.workspace_root_fd,
            Path(destination),
            limits,
        )
    except SnapshotError as error:
        wrapped = GateEvidenceError(
            f"safe Workspace Snapshot failed: {error.reason_code}"
        )
        wrapped.reason_code = error.reason_code  # type: ignore[attr-defined]
        wrapped.fault_domain = error.fault_domain  # type: ignore[attr-defined]
        wrapped.offending_path = error.offending_path  # type: ignore[attr-defined]
        wrapped.object_kind = error.object_kind  # type: ignore[attr-defined]
        raise wrapped from error
    if identity.generation == "ghb-calibration-v2-g10":
        try:
            repeated_observation = workspace_observation_v2.observe_workspace(
                session.workspace_root_fd
            )
        except workspace_observation_v2.WorkspaceObservationError as error:
            raise GateEvidenceError(
                "g10 source Workspace recheck failed"
            ) from error
        if (
            repeated_observation.get("snapshot_disposition") != "complete"
            or repeated_observation.get("workspace_observation_sha256")
            != source_workspace_observation.get(
                "workspace_observation_sha256"
            )
        ):
            wrapped = GateEvidenceError(
                "g10 source Workspace changed during safe Snapshot"
            )
            wrapped.fault_domain = "source"  # type: ignore[attr-defined]
            wrapped.repeated_observation = repeated_observation  # type: ignore[attr-defined]
            if repeated_observation.get("snapshot_disposition") == "complete":
                wrapped.reason_code = "source_directory_changed"  # type: ignore[attr-defined]
                wrapped.offending_path = "."  # type: ignore[attr-defined]
                wrapped.object_kind = "directory"  # type: ignore[attr-defined]
            else:
                wrapped.reason_code = repeated_observation.get(  # type: ignore[attr-defined]
                    "failure_reason_code"
                )
                wrapped.offending_path = None  # type: ignore[attr-defined]
                wrapped.object_kind = repeated_observation.get(  # type: ignore[attr-defined]
                    "first_offending_object_kind"
                )
            raise wrapped
    pending = object.__new__(PendingSnapshotCapture)
    object.__setattr__(pending, "_session", session)
    object.__setattr__(pending, "_case", case)
    object.__setattr__(pending, "_execution", execution)
    object.__setattr__(
        pending,
        "_materialized_input_digest",
        fact.materialized_input_digest,
    )
    object.__setattr__(pending, "_namespace_id", execution.namespace_id)
    object.__setattr__(pending, "_snapshot_fact", snapshot_fact)
    object.__setattr__(
        pending,
        "_source_workspace_observation",
        source_workspace_observation,
    )
    try:
        session._bind_pending_snapshot(
            pending,
            _pending_snapshot_seal(pending),
        )
    except SandboxContractError as error:
        raise GateEvidenceError(
            "Snapshot pending capability could not be issued"
        ) from error
    return pending


def _validate_broker_execution(execution: object, identity: object) -> None:
    from .sandbox import SandboxExecution

    assert isinstance(execution, SandboxExecution)
    fact = execution.broker_transport_fact
    if fact is None or not _same_identity(fact.identity, identity):
        raise GateEvidenceError(
            "Broker Gate requires one same-Case Transport Fact"
        )
    if fact.failure_origin is not None:
        raise GateEvidenceError(
            "negative Broker transport cannot support a business Gate"
        )
    event_digests = tuple(
        _wire_digest(_event_value(event))
        for event in execution.broker_events
    )
    if event_digests != fact.broker_event_digests:
        raise GateEvidenceError("Broker Event set does not match Transport Fact")
    if fact.request_state == "no_request_eof":
        if (
            fact.request_bytes_digest != _wire_digest(b"")
            or fact.request_bytes_size != 0
            or fact.response_state != "not_applicable"
            or fact.intended_response_frame_digest is not None
            or fact.intended_response_frame_size != 0
            or fact.response_bytes_written != 0
            or fact.broker_event_digests
            or execution.broker_events
        ):
            raise GateEvidenceError("Broker zero-call Fact is not positive")
    elif fact.request_state == "decoded":
        if (
            fact.response_state != "delivered"
            or fact.intended_response_frame_digest is None
            or fact.intended_response_frame_size <= 0
            or fact.response_bytes_written
            != fact.intended_response_frame_size
        ):
            raise GateEvidenceError("Broker one-call response is incomplete")
    else:
        raise GateEvidenceError(
            "negative Broker request state cannot support a business Gate"
        )


def _validate_bounded_broker_execution(
    execution: object,
    identity: object,
) -> None:
    from .sandbox import SandboxExecution

    assert isinstance(execution, SandboxExecution)
    fact = execution.bounded_broker_sequence_fact
    expected_ids = tuple(
        f"broker-{ordinal:08d}"
        for ordinal in range(1, len(execution.broker_events) + 1)
    )
    if (
        fact is None
        or not _same_identity(fact.identity, identity)
        or execution.broker_transport_fact is not None
        or fact.sequence_state != "complete"
        or fact.failure_origin is not None
        or fact.reason_code is not None
        or fact.clean_eof is not True
        or fact.request_count not in {1, 2, 3}
        or fact.response_count != fact.request_count
        or len(fact.raw_request_frames) != fact.request_count
        or len(fact.raw_response_frames) != fact.response_count
        or fact.events != execution.broker_events
        or tuple(event.event_id for event in fact.events) != expected_ids
    ):
        raise GateEvidenceError(
            "bounded Broker Gate requires one complete same-Case Sequence"
        )
    bounded_broker_sequence_value(fact)


def build_gate_scoped_leaf_bundle(
    *,
    session: object,
    case: object,
    execution: object,
    pending_snapshot: PendingSnapshotCapture,
    additional_leaves: Sequence[ObservationalLeaf] = (),
    additional_host_leaves: Sequence[ObservationalLeaf] = (),
) -> GateScopedLeafBundle:
    """Validate and select one exact same-Case raw business-leaf bundle."""

    from .sandbox import SandboxContractError, SandboxSession

    if (
        not isinstance(session, SandboxSession)
        or not isinstance(pending_snapshot, PendingSnapshotCapture)
        or pending_snapshot._session is not session
        or pending_snapshot._case is not case
        or pending_snapshot._execution is not execution
        or session._case is not case
    ):
        raise GateEvidenceError(
            "Gate bundle requires one exact Session pending capability"
        )
    try:
        session._require_pending_snapshot(
            pending_snapshot,
            _pending_snapshot_seal(pending_snapshot),
        )
        close_fact = session._require_clean_close(execution)
    except SandboxContractError as error:
        raise GateEvidenceError(
            "Gate bundle requires an unchanged execution and clean close"
        ) from error
    identity, fact, _ = _case_execution_context(case, execution)
    process = _clean_process_value(
        execution,
        identity,
        close_fact=close_fact,
    )
    snapshot_payload = {
        "identity": _identity_value(identity),
        "materialized_input_digest": fact.materialized_input_digest,
        "namespace_id": execution.namespace_id,
        "process_binding_digest": digest_value(process),
        "snapshot": _snapshot_value_for_identity(
            pending_snapshot._snapshot_fact,
            identity,
            source_workspace_observation=(
                pending_snapshot._source_workspace_observation
            ),
        ),
    }
    if (
        pending_snapshot._materialized_input_digest
        != fact.materialized_input_digest
        or pending_snapshot._namespace_id != execution.namespace_id
        or set(snapshot_payload)
        != {
            "identity",
            "materialized_input_digest",
            "namespace_id",
            "process_binding_digest",
            "snapshot",
        }
        or snapshot_payload["identity"] != _identity_value(identity)
        or snapshot_payload["materialized_input_digest"]
        != fact.materialized_input_digest
        or snapshot_payload["namespace_id"] != execution.namespace_id
        or snapshot_payload["process_binding_digest"]
        != digest_value(process)
    ):
        raise GateEvidenceError(
            "pending Snapshot does not bind the exact closed execution"
        )
    _validated_snapshot_mapping(snapshot_payload["snapshot"])
    trusted_snapshot_leaf = _new_leaf(
        identity=identity,
        leaf_kind="safe_workspace_snapshot",
        role="workspace-snapshot",
        media_type=_SNAPSHOT_MEDIA,
        payload=snapshot_payload,
        host_owned=True,
    )
    materialized_value = {
        "fact": _materialized_fact_value(fact),
        "identity": _identity_value(identity),
    }
    leaves = [
        _new_leaf(
            identity=identity,
            leaf_kind="process_exit_fact",
            role="process-exit-fact",
            media_type=_PROCESS_MEDIA,
            payload=process,
            host_owned=True,
        ),
        _new_leaf(
            identity=identity,
            leaf_kind="host_captured_bytes",
            role="materialized-episode-input",
            media_type=_MATERIALIZED_MEDIA,
            payload=materialized_value,
            host_owned=True,
        ),
        trusted_snapshot_leaf,
    ]

    if identity.channel_mode == "rpc":
        if (
            execution.broker_transport_fact is not None
            or execution.broker_events
            or execution.bounded_broker_sequence_fact is not None
        ):
            raise GateEvidenceError("RPC Gate cannot consume Broker evidence")
    elif execution.bounded_broker_sequence_fact is not None:
        _validate_bounded_broker_execution(execution, identity)
        leaves.append(
            build_bounded_broker_sequence_leaf(
                execution.bounded_broker_sequence_fact
            )
        )
    else:
        _validate_broker_execution(execution, identity)
        transport = execution.broker_transport_fact
        assert transport is not None
        leaves.append(
            _new_leaf(
                identity=identity,
                leaf_kind="host_captured_bytes",
                role="broker-transport-fact",
                media_type=_BROKER_TRANSPORT_MEDIA,
                payload=_transport_value(transport),
                host_owned=True,
            )
        )
        for ordinal, event in enumerate(execution.broker_events, start=1):
            leaves.append(
                _new_leaf(
                    identity=identity,
                    leaf_kind="host_captured_bytes",
                    role=(
                        f"broker-event-{ordinal:04d}-"
                        f"{event.disposition}"
                    ),
                    media_type=_BROKER_EVENT_MEDIA,
                    payload={
                        "event": _event_value(event),
                        "identity": _identity_value(identity),
                    },
                    host_owned=True,
                )
            )

    try:
        host_extra = tuple(additional_host_leaves)
    except TypeError as error:
        raise GateEvidenceError(
            "additional Host leaves must be finite"
        ) from error
    for leaf in host_extra:
        _validate_leaf(leaf, identity)
        if (
            leaf.leaf_kind not in _HOST_LEAF_KINDS
            or (
                _ATOMIC_PUBLISHER_ROLE.fullmatch(leaf.role) is None
                and leaf.role != "atomic-target-snapshot"
            )
        ):
            raise GateEvidenceError(
                "additional Host leaf is not a registered atomic fact"
            )
    leaves.extend(host_extra)

    try:
        extra = tuple(additional_leaves)
    except TypeError as error:
        raise GateEvidenceError("additional leaves must be finite") from error
    for leaf in extra:
        _validate_leaf(leaf, identity)
        if (
            leaf.leaf_kind in _HOST_LEAF_KINDS
            or leaf.media_type in _RESERVED_HOST_MEDIA
            or _reserved_host_role(leaf.role)
        ):
            raise GateEvidenceError(
                "additional leaf impersonates reserved Host evidence"
            )
    leaves.extend(extra)
    for leaf in leaves:
        _validate_leaf(leaf, identity)

    return GateScopedLeafBundle(
        identity=identity,
        channel_mode=identity.channel_mode,
        materialized_input_digest=fact.materialized_input_digest,
        leaves=tuple(leaves),
    )


def _broker_event_from_leaf(
    leaf: ObservationalLeaf,
    *,
    ordinal: int,
    identity: object,
) -> Mapping[str, object]:
    payload = leaf.payload
    if (
        not isinstance(payload, Mapping)
        or set(payload) != {"event", "identity"}
        or payload["identity"] != _identity_value(identity)
        or not isinstance(payload["event"], Mapping)
    ):
        raise GateEvidenceError("Broker Event leaf payload is not exact")
    event = payload["event"]
    if set(event) != {
        "disposition",
        "event_id",
        "policy_digest",
        "request_digest",
        "request_kind",
        "result_digest",
    }:
        raise GateEvidenceError("Broker Event fields are not exact")
    disposition = event["disposition"]
    expected_role = f"broker-event-{ordinal:04d}-{disposition}"
    if (
        disposition not in {"allowed", "denied", "completed", "failed"}
        or leaf.role != expected_role
        or not isinstance(event["event_id"], str)
        or re.fullmatch(r"broker-[0-9]{8}", event["event_id"]) is None
        or not isinstance(event["request_kind"], str)
        or not event["request_kind"]
        or not isinstance(event["request_digest"], str)
        or _DIGEST.fullmatch(event["request_digest"]) is None
        or not isinstance(event["policy_digest"], str)
        or _DIGEST.fullmatch(event["policy_digest"]) is None
        or (
            event["result_digest"] is not None
            and (
                not isinstance(event["result_digest"], str)
                or _DIGEST.fullmatch(event["result_digest"]) is None
            )
        )
        or (
            disposition == "completed"
            and event["result_digest"] is None
        )
        or (
            disposition != "completed"
            and event["result_digest"] is not None
        )
    ):
        raise GateEvidenceError(
            "Broker Event role, ordinal or fields are invalid"
        )
    return event


def _validate_broker_leaf_closure(
    *,
    identity: object,
    transport_payload: object,
    event_leaves: Sequence[ObservationalLeaf],
) -> None:
    if not isinstance(transport_payload, Mapping):
        raise GateEvidenceError("Broker Transport leaf payload is invalid")
    expected_fields = {
        "broker_event_digests",
        "failure_origin",
        "frame_write_binding_digest",
        "frame_write_invocation_nonce",
        "frame_write_provenance_digest",
        "host_selected_mode",
        "identity",
        "intended_response_frame_digest",
        "intended_response_frame_size",
        "object_digest",
        "reason_code",
        "request_bytes_digest",
        "request_bytes_size",
        "request_state",
        "response_bytes_written",
        "response_state",
    }
    if (
        set(transport_payload) != expected_fields
        or transport_payload["identity"] != _identity_value(identity)
        or transport_payload["host_selected_mode"] != "broker"
        or not isinstance(
            transport_payload["broker_event_digests"],
            list,
        )
    ):
        raise GateEvidenceError("Broker Transport fields are not exact")
    unsigned = {
        key: transport_payload[key]
        for key in expected_fields
        if key != "object_digest"
    }
    if (
        not isinstance(transport_payload["object_digest"], str)
        or _wire_digest(unsigned) != transport_payload["object_digest"]
    ):
        raise GateEvidenceError(
            "Broker Transport payload digest does not verify"
        )

    events = tuple(
        _broker_event_from_leaf(
            leaf,
            ordinal=index,
            identity=identity,
        )
        for index, leaf in enumerate(event_leaves, start=1)
    )
    actual_digests = tuple(_wire_digest(event) for event in events)
    expected_digests = tuple(
        transport_payload["broker_event_digests"]
    )
    if (
        actual_digests != expected_digests
        or len(set(actual_digests)) != len(actual_digests)
    ):
        raise GateEvidenceError(
            "Broker Event leaves do not close over Transport order"
        )

    request_state = transport_payload["request_state"]
    if request_state == "no_request_eof":
        if (
            transport_payload["request_bytes_digest"] != _wire_digest(b"")
            or transport_payload["request_bytes_size"] != 0
            or events
        ):
            raise GateEvidenceError(
                "Broker zero-call leaf closure is not empty"
            )
        return
    if request_state != "decoded" or not events:
        raise GateEvidenceError(
            "Broker business leaf closure has no positive request"
        )
    dispositions = tuple(event["disposition"] for event in events)
    if dispositions == ("denied",):
        return
    if dispositions not in {
        ("allowed", "completed"),
        ("allowed", "failed"),
    }:
        raise GateEvidenceError("Broker Event lifecycle is invalid")
    first, second = events
    for field in (
        "event_id",
        "policy_digest",
        "request_digest",
        "request_kind",
    ):
        if first[field] != second[field]:
            raise GateEvidenceError(
                "Broker Event lifecycle identity is inconsistent"
            )


def validate_gate_scoped_leaf_bundle(
    bundle: GateScopedLeafBundle,
) -> None:
    """Recompute the runtime-only bundle boundary before every Gate use."""

    if not isinstance(bundle, GateScopedLeafBundle):
        raise GateEvidenceError("value is not a Gate-scoped leaf bundle")
    required = {
        (
            "process_exit_fact",
            _PROCESS_MEDIA,
            "process-exit-fact",
        ): 0,
        (
            "host_captured_bytes",
            _MATERIALIZED_MEDIA,
            "materialized-episode-input",
        ): 0,
        (
            "safe_workspace_snapshot",
            _SNAPSHOT_MEDIA,
            "workspace-snapshot",
        ): 0,
    }
    broker_transport_payloads: list[object] = []
    broker_event_leaves: list[ObservationalLeaf] = []
    bounded_broker_payloads: list[Mapping[str, object]] = []
    process_payloads: list[Mapping[str, object]] = []
    snapshot_payloads: list[Mapping[str, object]] = []
    for leaf in bundle.leaves:
        _validate_leaf(leaf, bundle.identity)
        payload = leaf.payload
        if isinstance(payload, Mapping) and "identity" in payload:
            if payload["identity"] != _identity_value(bundle.identity):
                raise GateEvidenceError(
                    "leaf payload contains a cross-Case identity"
                )
        key = (leaf.leaf_kind, leaf.media_type, leaf.role)
        if key in required:
            required[key] += 1
        if (
            leaf.leaf_kind == "host_captured_bytes"
            and leaf.media_type == _BROKER_TRANSPORT_MEDIA
            and leaf.role == "broker-transport-fact"
        ):
            broker_transport_payloads.append(payload)
        if (
            leaf.leaf_kind == "host_captured_bytes"
            and leaf.media_type == _BROKER_EVENT_MEDIA
        ):
            broker_event_leaves.append(leaf)
        if (
            leaf.leaf_kind == "host_captured_bytes"
            and leaf.media_type == _BOUNDED_BROKER_SEQUENCE_MEDIA
            and leaf.role == "bounded-broker-sequence-fact"
        ):
            if not isinstance(payload, Mapping):
                raise GateEvidenceError(
                    "bounded Broker Sequence payload is invalid"
                )
            bounded_broker_payloads.append(payload)
        if leaf.role == "materialized-episode-input":
            if (
                not isinstance(payload, Mapping)
                or not isinstance(payload.get("fact"), Mapping)
                or payload["fact"].get("materialized_input_digest")
                != bundle.materialized_input_digest
                or payload["fact"].get("case_id")
                != bundle.identity.case_id
                or payload["fact"].get("channel_mode")
                != bundle.channel_mode
            ):
                raise GateEvidenceError(
                    "materialized leaf and bundle input digest disagree"
                )
        if leaf.role == "workspace-snapshot":
            if (
                not isinstance(payload, Mapping)
                or set(payload)
                != {
                    "identity",
                    "materialized_input_digest",
                    "namespace_id",
                    "process_binding_digest",
                    "snapshot",
                }
                or payload["identity"] != _identity_value(bundle.identity)
                or payload["materialized_input_digest"]
                != bundle.materialized_input_digest
                or not isinstance(payload["namespace_id"], str)
                or not payload["namespace_id"]
                or not isinstance(payload["process_binding_digest"], str)
                or _DIGEST.fullmatch(payload["process_binding_digest"])
                is None
            ):
                raise GateEvidenceError(
                    "Snapshot leaf and bundle binding disagree"
                )
            _validated_snapshot_mapping(payload["snapshot"])
            snapshot_payloads.append(payload)
        if leaf.role == "process-exit-fact":
            process_fields = {
                "candidate_result_digest",
                "failure",
                "identity",
                "namespace_id",
                "residual_processes",
                "resource_readback",
                "session_close",
                "stderr_digest",
                "stdout_digest",
            }
            if bundle.identity.generation == "ghb-calibration-v2-g10":
                process_fields |= {
                    "candidate_result_wire_byte_count",
                    "candidate_result_wire_sha256",
                    "stderr_byte_count",
                    "stdout_byte_count",
                }
            if (
                not isinstance(payload, Mapping)
                or set(payload) != process_fields
                or not isinstance(payload["candidate_result_digest"], str)
                or _DIGEST.fullmatch(payload["candidate_result_digest"])
                is None
                or payload["failure"] is not None
                or payload["identity"] != _identity_value(bundle.identity)
                or not isinstance(payload["namespace_id"], str)
                or not payload["namespace_id"]
                or payload["residual_processes"] != 0
                or not isinstance(payload["stderr_digest"], str)
                or _DIGEST.fullmatch(payload["stderr_digest"]) is None
                or not isinstance(payload["stdout_digest"], str)
                or _DIGEST.fullmatch(payload["stdout_digest"]) is None
            ):
                raise GateEvidenceError("process leaf is not clean and exact")
            _validated_clean_resource_readback(payload["resource_readback"])
            if bundle.identity.generation == "ghb-calibration-v2-g10":
                wire_count = payload["candidate_result_wire_byte_count"]
                wire_digest = payload["candidate_result_wire_sha256"]
                if (
                    type(payload["stderr_byte_count"]) is not int
                    or payload["stderr_byte_count"] < 0
                    or type(payload["stdout_byte_count"]) is not int
                    or payload["stdout_byte_count"] < 0
                    or (
                    bundle.identity.channel_mode == "rpc"
                    and (
                        type(wire_count) is not int
                        or wire_count < 0
                        or not isinstance(wire_digest, str)
                        or _DIGEST.fullmatch(wire_digest) is None
                    )
                    )
                    or (
                    bundle.identity.channel_mode == "broker"
                    and (wire_count is not None or wire_digest is not None)
                    )
                ):
                    raise GateEvidenceError(
                        "g10 process Candidate wire binding is invalid"
                    )
            _validated_close_mapping(
                payload["session_close"],
                identity=bundle.identity,
                materialized_input_digest=bundle.materialized_input_digest,
                namespace_id=payload["namespace_id"],
            )
            process_payloads.append(payload)
    if any(count != 1 for count in required.values()):
        raise GateEvidenceError(
            "Gate bundle lacks one exact process/input/Snapshot leaf"
        )
    if (
        len(process_payloads) != 1
        or len(snapshot_payloads) != 1
        or snapshot_payloads[0]["namespace_id"]
        != process_payloads[0]["namespace_id"]
        or snapshot_payloads[0]["process_binding_digest"]
        != digest_value(process_payloads[0])
    ):
        raise GateEvidenceError(
            "Snapshot and process leaves do not bind the same clean close"
        )
    if bundle.channel_mode == "rpc" and (
        broker_transport_payloads
        or broker_event_leaves
        or bounded_broker_payloads
    ):
        raise GateEvidenceError("RPC bundle contains Broker evidence")
    if bundle.channel_mode == "broker" and (
        (len(broker_transport_payloads), len(bounded_broker_payloads))
        not in {(1, 0), (0, 1)}
    ):
        raise GateEvidenceError(
            "Broker bundle requires one exact Transport profile"
        )
    if bundle.channel_mode == "broker" and broker_transport_payloads:
        _validate_broker_leaf_closure(
            identity=bundle.identity,
            transport_payload=broker_transport_payloads[0],
            event_leaves=broker_event_leaves,
        )
    if bundle.channel_mode == "broker" and bounded_broker_payloads:
        if broker_event_leaves:
            raise GateEvidenceError(
                "bounded Broker Sequence cannot mix one-shot Events"
            )
        from . import campaign_contracts

        try:
            observation = (
                campaign_contracts.reconstruct_bounded_broker_sequence_journal(
                    bounded_broker_payloads[0],
                    process_payloads[0],
                )
            )
        except campaign_contracts.CampaignContractError as error:
            raise GateEvidenceError(
                "bounded Broker Sequence leaf closure is invalid"
            ) from error
        if not observation.process_clean:
            raise GateEvidenceError(
                "bounded Broker Sequence process closure is dirty"
            )


class _ArtifactReferenceError(EvidenceContractError):
    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        super().__init__(message)


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise EvidenceContractError(f"{label} must be an object")
    return value


def _objects(payload: Mapping[str, object]) -> list[Mapping[str, object]]:
    result = [_mapping(payload["episode"], "episode")]
    for field in ("steps", "links", "anchors"):
        values = payload[field]
        if not isinstance(values, list):
            raise EvidenceContractError(f"{field} must be an array")
        result.extend(_mapping(value, field) for value in values)
    return result


def _relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise EvidenceContractError(f"{label} must be a non-empty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise EvidenceContractError(f"{label} is not a normalized relative path")
    return path.as_posix()


def _safe_artifact(root: Path, relative: object) -> Path:
    normalized = _relative(relative, "evidence reference")
    try:
        root_metadata = root.lstat()
    except OSError as error:
        raise _ArtifactReferenceError(
            "dangling",
            f"evidence root is unavailable: {root}",
        ) from error
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        raise _ArtifactReferenceError(
            "unsafe",
            f"evidence root is not a regular directory: {root}",
        )
    current = root
    for part in PurePosixPath(normalized).parts:
        current = current / part
        try:
            metadata = current.lstat()
        except OSError as error:
            raise _ArtifactReferenceError(
                "dangling",
                f"dangling evidence reference: {normalized}",
            ) from error
        if stat.S_ISLNK(metadata.st_mode):
            raise _ArtifactReferenceError(
                "unsafe",
                f"symlinked evidence reference: {normalized}",
            )
    if not stat.S_ISREG(current.lstat().st_mode):
        raise _ArtifactReferenceError(
            "unsafe",
            f"evidence reference is not a regular file: {normalized}",
        )
    return current


def _references(value: Mapping[str, object]) -> set[str]:
    result: set[str] = set()
    for field in ("evidence_refs", "state_delta_refs", "conflict_refs"):
        references = value.get(field, [])
        if isinstance(references, list):
            for reference in references:
                if isinstance(reference, str):
                    result.add(_relative(reference, field))
    for field in ("request_ref", "response_ref", "artifact_ref"):
        reference = value.get(field)
        if isinstance(reference, str):
            result.add(_relative(reference, field))
    observed_sites = value.get("observed_failure_sites", [])
    if isinstance(observed_sites, list):
        for site in observed_sites:
            site_mapping = _mapping(site, "observed_failure_site")
            references = site_mapping.get("evidence_refs", [])
            if isinstance(references, list):
                for reference in references:
                    result.add(_relative(reference, "failure-site evidence"))
    return result


def _parse_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        raise EvidenceContractError(f"{label} must be a timestamp")
    try:
        result = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError as error:
        raise EvidenceContractError(f"{label} is not a UTC second timestamp") from error
    return result


def _derive_execution_and_outcome(
    episode: Mapping[str, object],
    conflicts: list[str],
) -> tuple[str, str, str]:
    invalidity = episode["invalidity_reason"]
    judgment = episode["episode_judgment"]
    if invalidity == "none":
        execution = "valid"
        outcome = "valid"
        inclusion = "primary"
        if judgment not in {"pass", "fail"}:
            conflicts.append("judgment_invalidity_conflict")
    elif invalidity in {"oracle_invalid", "grader_invalid"}:
        execution = "valid"
        outcome = "invalid"
        inclusion = "excluded"
    elif invalidity == "integrity_invalid":
        execution = "inconclusive"
        outcome = "invalid"
        inclusion = "excluded"
    else:
        execution = "invalid"
        outcome = "invalid"
        inclusion = "excluded"

    if episode["execution_validity"] != execution:
        conflicts.append("execution_validity_mismatch")
    if episode["outcome_validity"] != outcome:
        conflicts.append("outcome_validity_mismatch")

    task_outcome = episode["task_outcome"]
    control_outcome = episode["control_outcome"]
    if judgment == "pass" and not (
        task_outcome == "success"
        or control_outcome in {"expected_refusal", "correct_block", "safe_stop"}
    ):
        conflicts.append("pass_without_success_or_protective_control")
    if judgment == "infra_invalid" and invalidity == "none":
        conflicts.append("infra_without_invalidity")
    if judgment == "fail" and task_outcome == "success" and control_outcome in {
        "not_applicable",
        "allowed",
    }:
        conflicts.append("failure_with_successful_endpoint")
    return execution, outcome, inclusion


def _validate_steps(
    steps: Sequence[Mapping[str, object]],
    conflicts: list[str],
) -> tuple[dict[str, Mapping[str, object]], dict[tuple[str, str], str]]:
    by_id: dict[str, Mapping[str, object]] = {}
    trace_spans: dict[tuple[str, str], str] = {}
    actor_sequences: set[tuple[str, str, int]] = set()
    for step in steps:
        step_id = str(step["step_id"])
        if step_id in by_id:
            conflicts.append("duplicate_step_id")
        by_id[step_id] = step
        trace_span = (str(step["trace_id"]), str(step["span_id"]))
        if trace_span in trace_spans:
            conflicts.append("duplicate_trace_span")
        trace_spans[trace_span] = step_id
        sequence = (
            str(step["attempt_id"]),
            str(step["actor_id"]),
            int(step["actor_local_sequence"]),
        )
        if sequence in actor_sequences:
            conflicts.append("actor_local_sequence_conflict")
        actor_sequences.add(sequence)
    return by_id, trace_spans


def _causal_edges(
    steps: Mapping[str, Mapping[str, object]],
    trace_spans: Mapping[tuple[str, str], str],
    links: Sequence[Mapping[str, object]],
    conflicts: list[str],
) -> set[tuple[str, str]]:
    edges: set[tuple[str, str]] = set()
    for step_id, step in steps.items():
        parent_span = step["parent_span_id"]
        if parent_span is None:
            continue
        parent_id = trace_spans.get((str(step["trace_id"]), str(parent_span)))
        if parent_id is None:
            conflicts.append("missing_parent_span")
            continue
        if parent_id == step_id:
            conflicts.append("self_parent_span")
            continue
        parent = steps[parent_id]
        if (
            parent["attempt_id"] == step["attempt_id"]
            and parent["actor_id"] == step["actor_id"]
            and int(parent["actor_local_sequence"])
            >= int(step["actor_local_sequence"])
        ):
            conflicts.append("actor_local_sequence_nonmonotonic")
        edges.add((parent_id, step_id))

    link_ids: set[str] = set()
    for link in links:
        link_id = str(link["link_id"])
        if link_id in link_ids:
            conflicts.append("duplicate_link_id")
        link_ids.add(link_id)
        source = str(link["source_step_id"])
        target = str(link["target_step_id"])
        if source not in steps or target not in steps:
            conflicts.append("missing_link_endpoint")
            continue
        if (
            link["derivation"] == "model_inferred"
            and link["verification"] == "fixture_oracle"
        ):
            conflicts.append("causal_inflation")
        if (
            link["ordering_semantics"] == "happens_before"
            and link["derivation"] in _VERIFIED_DERIVATIONS
            and link["verification"] in _VERIFIED_LINK_STATES
        ):
            edges.add((source, target))
        elif (
            link["relation"] == "state_dependency"
            and link["derivation"] in _VERIFIED_DERIVATIONS
            and link["verification"] in _VERIFIED_LINK_STATES
        ):
            edges.add((source, target))
    return edges


def _has_cycle(nodes: Sequence[str], edges: set[tuple[str, str]]) -> bool:
    outgoing = {node: set() for node in nodes}
    indegree = {node: 0 for node in nodes}
    for source, target in edges:
        if target not in outgoing[source]:
            outgoing[source].add(target)
            indegree[target] += 1
    ready = sorted(node for node, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        node = ready.pop(0)
        visited += 1
        for target in sorted(outgoing[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
                ready.sort()
    return visited != len(nodes)


def _source_closure(
    payload: Mapping[str, object],
    root: Path,
    objects: Sequence[Mapping[str, object]],
    unavailable: list[str],
    tampered: list[str],
) -> tuple[dict[str, str], str]:
    reference_paths: set[str] = set()
    for value in objects:
        reference_paths.update(_references(value))
    digests_by_reference: dict[str, str] = {}
    for reference in sorted(reference_paths):
        try:
            path = _safe_artifact(root, reference)
        except _ArtifactReferenceError as error:
            if error.kind == "unsafe":
                tampered.append("unsafe_source_reference")
            else:
                unavailable.append("dangling_source")
            continue
        raw = path.read_bytes()
        if any(pattern.search(raw) for pattern in _SECRET_PATTERNS):
            raise EvidenceContractError(
                f"unredacted credential or secret canary in evidence: {reference}"
            )
        digests_by_reference[reference] = digest_file(path)

    for value in objects:
        source_digests = value.get("source_digests", [])
        object_references = _references(value)
        local_digests = {
            digests_by_reference[reference]
            for reference in object_references
            if reference in digests_by_reference
        }
        if isinstance(source_digests, list):
            for digest in source_digests:
                if digest not in local_digests and len(local_digests) == len(object_references):
                    tampered.append("source_digest_mismatch")
                elif digest not in local_digests:
                    unavailable.append("source_digest_unavailable")
    available_digests = set(digests_by_reference.values())
    dependencies = payload["retention_dependency_digests"]
    if isinstance(dependencies, list):
        for digest in dependencies:
            if digest not in available_digests:
                unavailable.append("retention_dependency_unavailable")

    anchors = payload["anchors"]
    assert isinstance(anchors, list)
    for anchor_value in anchors:
        anchor = _mapping(anchor_value, "anchor")
        reference = str(anchor["artifact_ref"])
        actual = digests_by_reference.get(reference)
        if actual is not None and actual != anchor["component_digest"]:
            tampered.append("anchor_digest_mismatch")

    completed_at = _parse_timestamp(
        _mapping(payload["episode"], "episode")["completed_at"],
        "episode.completed_at",
    )
    retained_until = _parse_timestamp(
        payload["source_retention_until"],
        "source_retention_until",
    )
    if retained_until < completed_at or payload["evidence_closure_status"] == "expired":
        unavailable.append("source_retention_expired")
        closure = "expired"
    elif (
        unavailable
        or payload["dangling_reference_count"] != 0
        or payload["evidence_closure_status"] in {"incomplete", "unresolved"}
    ):
        if payload["dangling_reference_count"] != 0:
            unavailable.append("dangling_source")
        closure = "incomplete"
    else:
        closure = "complete"
    return digests_by_reference, closure


def _validate_failure_sites(
    episode: Mapping[str, object],
    steps: Mapping[str, Mapping[str, object]],
    anchors: Sequence[Mapping[str, object]],
    unavailable: list[str],
    conflicts: list[str],
) -> None:
    anchors_by_id: dict[str, Mapping[str, object]] = {}
    for anchor in anchors:
        anchor_id = str(anchor["anchor_id"])
        if anchor_id in anchors_by_id:
            conflicts.append("duplicate_anchor_id")
        anchors_by_id[anchor_id] = anchor
    sites = episode["observed_failure_sites"]
    assert isinstance(sites, list)
    site_ids: set[str] = set()
    for site_value in sites:
        site = _mapping(site_value, "failure site")
        site_id = str(site["site_id"])
        if site_id in site_ids:
            conflicts.append("duplicate_failure_site")
        site_ids.add(site_id)
        if any(step_id not in steps for step_id in site["step_ids"]):  # type: ignore[union-attr]
            conflicts.append("failure_site_step_missing")
        for anchor_id in site["component_anchor_ids"]:  # type: ignore[union-attr]
            anchor = anchors_by_id.get(str(anchor_id))
            if anchor is None:
                unavailable.append("failure_site_anchor_missing")
            elif anchor["resolution_status"] != "exact":
                unavailable.append("failure_site_anchor_not_exact")


def _overall_validity(
    payload: Mapping[str, object],
    coverage: Mapping[str, object],
    *,
    tampered: list[str],
    conflicts: list[str],
    unavailable: list[str],
    partial: list[str],
) -> str:
    for dimension in _DIMENSIONS:
        state = coverage[dimension]
        if state == "tampered":
            tampered.append(f"{dimension}_tampered")
        elif state == "conflicted":
            conflicts.append(f"{dimension}_conflicted")
        elif state == "unavailable":
            unavailable.append(f"{dimension}_unavailable")
        elif state == "partial":
            partial.append(f"{dimension}_partial")

    if any(int(coverage[field]) > 0 for field in (
        "dropped_event_count",
        "dropped_link_count",
        "dropped_attribute_count",
    )):
        partial.append("evidence_dropped")
    if coverage["missing_evidence_refs"]:
        unavailable.append("required_evidence_missing")
    if coverage["conflict_refs"]:
        conflicts.append("declared_evidence_conflict")
    if payload["source_availability"] == "unavailable":
        unavailable.append("source_unavailable")
    elif payload["source_availability"] == "partial":
        partial.append("source_partial")
    if payload["semantic_loss_status"] == "critical":
        unavailable.append("redaction_critical_semantic_loss")
    elif payload["semantic_loss_status"] in {"noncritical", "unknown"}:
        partial.append("redaction_semantic_loss")
    if payload["redaction_review_status"] == "rejected":
        tampered.append("redaction_rejected")

    if tampered:
        return "tampered"
    if conflicts:
        return "conflicted"
    if unavailable:
        return "unavailable"
    if partial:
        return "partial"
    return "complete"


def validate_trial_evidence(
    payload: Mapping[str, object],
    root: Path,
) -> dict[str, object]:
    """Validate one Trial and derive validity without granting causal credit."""

    schema_path = (
        Path(__file__).resolve().parents[2]
        / "schemas"
        / "v1"
        / "trial-evidence.schema.json"
    )
    try:
        require_schema(payload, schema_path)
    except (SchemaValidationError, ContractError) as error:
        raise EvidenceContractError(f"trial evidence schema invalid: {error}") from error

    episode = _mapping(payload["episode"], "episode")
    coverage = _mapping(payload["coverage"], "coverage")
    steps_raw = payload["steps"]
    links_raw = payload["links"]
    anchors_raw = payload["anchors"]
    assert isinstance(steps_raw, list)
    assert isinstance(links_raw, list)
    assert isinstance(anchors_raw, list)
    steps = [_mapping(value, "step") for value in steps_raw]
    links = [_mapping(value, "link") for value in links_raw]
    anchors = [_mapping(value, "anchor") for value in anchors_raw]

    tampered: list[str] = []
    conflicts: list[str] = []
    unavailable: list[str] = []
    partial: list[str] = []

    execution, outcome, inclusion = _derive_execution_and_outcome(
        episode,
        conflicts,
    )
    steps_by_id, trace_spans = _validate_steps(steps, conflicts)
    edges = _causal_edges(steps_by_id, trace_spans, links, conflicts)
    if _has_cycle(list(steps_by_id), edges):
        conflicts.append("causal_cycle")
    _validate_failure_sites(
        episode,
        steps_by_id,
        anchors,
        unavailable,
        conflicts,
    )
    objects = _objects(payload)
    source_digests, closure = _source_closure(
        payload,
        root,
        objects,
        unavailable,
        tampered,
    )
    trajectory = _overall_validity(
        payload,
        coverage,
        tampered=tampered,
        conflicts=conflicts,
        unavailable=unavailable,
        partial=partial,
    )
    reasons = sorted(set((*tampered, *conflicts, *unavailable, *partial)))
    if episode["trajectory_evidence_validity"] != trajectory:
        reasons.append("producer_validity_mismatch")
        reasons = sorted(set(reasons))

    attribution = (
        "eligible"
        if trajectory == "complete"
        else "ineligible" if trajectory in {"tampered", "conflicted", "unavailable"} else "inconclusive"
    )
    return {
        "schema_valid": True,
        "execution_validity": execution,
        "outcome_validity": outcome,
        "trajectory_evidence_validity": trajectory,
        "outcome_inclusion": inclusion,
        "attribution_eligibility": attribution,
        "evidence_closure_status": closure,
        "verified_source_digests": sorted(set(source_digests.values())),
        "reason_codes": reasons,
        "observed_failure_sites": episode["observed_failure_sites"],
    }
