"""Contract and zero-model probe for the external Completion Authority.

This module deliberately does not start, install, or emulate the Authority.
It consumes an operator-owned socket and reports whether the externally
deployed service has produced the required non-secret evidence.  A missing
service or an incomplete rejection matrix is always ``blocked``.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping

from .generation_termination import (
    ExternalCompletionAuthority,
    GenerationTerminationError,
)


class AuthorityDeploymentError(ValueError):
    """Deployment contract or evidence is malformed."""


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_IDENTITY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_CONTRACT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "authority_id",
        "algorithm",
        "socket_path",
        "ledger_path",
        "key_id_path",
        "service_uid_path",
        "service_gid_path",
        "client_uid_path",
        "client_gid_path",
        "socket_gid_path",
        "service_uid",
        "service_gid",
        "client_uid",
        "client_gid",
        "socket_access_gid",
        "socket_mode",
        "key_id",
        "ledger_record_type",
        "digest",
    }
)
_REJECTION_CASES = (
    "wrong_service_uid",
    "wrong_socket_access_gid",
    "wrong_client_uid",
    "wrong_client_gid",
    "wrong_key_pin",
    "writable_pin",
    "socket_mode_not_0660",
    "replaceable_parent",
    "ledger_chain_drift",
    "restart_replay",
)
_REQUIRED_STEPS = ("probe", "prepare_commit_verify", "prepare_abort", "restart_replay")
_LEAF_FIELDS = frozenset(
    {"record_type", "name", "outcome", "source", "evidence", "evidence_digest", "digest"}
)
_LEAF_RECORD_TYPE = "stage-d-authority-observation-leaf-v1"
_LEAF_OUTCOMES = frozenset({"pass", "blocked", "not_observed"})
_LEAF_SOURCES = frozenset({"live-authority", "operator-observed"})


def _canonical(value: Mapping[str, object]) -> bytes:
    try:
        return json.dumps(
            dict(value),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise AuthorityDeploymentError("authority deployment value is not canonical JSON") from error


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _safe_absolute_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.startswith("/") or "\\" in value:
        raise AuthorityDeploymentError(f"{label} must be an absolute POSIX path")
    if ".." in PurePosixPath(value).parts:
        raise AuthorityDeploymentError(f"{label} must not contain parent traversal")
    return value


@dataclass(frozen=True, slots=True)
class AuthorityDeploymentContract:
    """Canonical, non-secret description of one operator deployment."""

    _value: tuple[tuple[str, object], ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "AuthorityDeploymentContract":
        if not isinstance(value, Mapping) or set(value) != _CONTRACT_FIELDS:
            raise AuthorityDeploymentError("authority deployment contract fields are not closed")
        body = dict(value)
        supplied_digest = body.pop("digest")
        if body["record_type"] != "stage-d-authority-deployment-contract-v1":
            raise AuthorityDeploymentError("authority deployment contract record type is invalid")
        if body["schema_version"] != 1:
            raise AuthorityDeploymentError("authority deployment contract schema version is invalid")
        if body["authority_id"] != "ghb-completion-authority-v1":
            raise AuthorityDeploymentError("authority id is not the approved Completion Authority")
        if body["algorithm"] != "external-hmac-sha256-v1":
            raise AuthorityDeploymentError("authority algorithm is not the approved algorithm")
        if body["ledger_record_type"] != "ghb-authority-ledger-event-v1":
            raise AuthorityDeploymentError("ledger record type is invalid")
        for field in (
            "socket_path",
            "ledger_path",
            "key_id_path",
            "service_uid_path",
            "service_gid_path",
            "client_uid_path",
            "client_gid_path",
            "socket_gid_path",
        ):
            _safe_absolute_path(body[field], field)
        for field in ("service_uid", "service_gid", "client_uid", "client_gid", "socket_access_gid"):
            if type(body[field]) is not int or body[field] < 0:
                raise AuthorityDeploymentError(f"{field} must be a non-negative integer")
        if body["service_uid"] == body["client_uid"]:
            raise AuthorityDeploymentError("service and client UID must be distinct")
        if body["service_gid"] == body["client_gid"]:
            raise AuthorityDeploymentError("service and client GID must be distinct")
        if body["socket_access_gid"] != body["client_gid"]:
            raise AuthorityDeploymentError("socket access GID must equal the pinned client GID")
        if body["socket_mode"] != "0660":
            raise AuthorityDeploymentError("socket mode must be exactly 0660")
        if not isinstance(body["key_id"], str) or _DIGEST.fullmatch(body["key_id"]) is None:
            raise AuthorityDeploymentError("key id must be a sha256 digest")
        computed = _digest(_canonical(body))
        if supplied_digest not in ("", computed):
            raise AuthorityDeploymentError("authority deployment contract digest drifted")
        body["digest"] = computed
        return cls(tuple(sorted(body.items())))

    def as_mapping(self) -> dict[str, object]:
        return dict(self._value)

    def canonical_bytes(self) -> bytes:
        return _canonical(self.as_mapping())

    def digest(self) -> str:
        body = self.as_mapping()
        body.pop("digest", None)
        return _digest(_canonical(body))

    @property
    def socket_path(self) -> Path:
        return Path(str(self.as_mapping()["socket_path"]))

    @property
    def key_id(self) -> str:
        return str(self.as_mapping()["key_id"])

    @property
    def service_uid(self) -> int:
        return int(self.as_mapping()["service_uid"])

    @property
    def service_gid(self) -> int:
        return int(self.as_mapping()["service_gid"])

    @property
    def client_uid(self) -> int:
        return int(self.as_mapping()["client_uid"])

    @property
    def client_gid(self) -> int:
        return int(self.as_mapping()["client_gid"])

    @property
    def socket_access_gid(self) -> int:
        return int(self.as_mapping()["socket_access_gid"])


def build_observation_leaf(
    *,
    name: str,
    outcome: str,
    source: str,
    evidence: Mapping[str, object],
) -> dict[str, object]:
    """Build one self-contained, non-secret observation leaf.

    Gate code derives status from validated leaves; callers cannot supply a
    bare ``"pass"`` marker as evidence.
    """

    if not isinstance(name, str) or not name or not re.fullmatch(r"[a-z0-9_]+", name):
        raise AuthorityDeploymentError("observation leaf name is invalid")
    if outcome not in _LEAF_OUTCOMES or source not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    if not isinstance(evidence, Mapping) or set(evidence) != {"kind", "observed"}:
        raise AuthorityDeploymentError("observation leaf evidence is not closed")
    if not isinstance(evidence["kind"], str) or not evidence["kind"]:
        raise AuthorityDeploymentError("observation leaf evidence kind is invalid")
    if type(evidence["observed"]) is not bool:
        raise AuthorityDeploymentError("observation leaf observed flag is invalid")
    if (outcome == "pass") != evidence["observed"]:
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    body: dict[str, object] = {
        "record_type": _LEAF_RECORD_TYPE,
        "name": name,
        "outcome": outcome,
        "source": source,
        "evidence": dict(evidence),
        "evidence_digest": _digest(_canonical(dict(evidence))),
    }
    body["digest"] = _digest(_canonical(body))
    return body


def _validate_observation_leaf(value: object, *, expected_name: str) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _LEAF_FIELDS:
        raise AuthorityDeploymentError("observation leaf fields are not closed")
    leaf = dict(value)
    if leaf["record_type"] != _LEAF_RECORD_TYPE or leaf["name"] != expected_name:
        raise AuthorityDeploymentError("observation leaf identity is invalid")
    if leaf["outcome"] not in _LEAF_OUTCOMES or leaf["source"] not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    evidence = leaf["evidence"]
    if not isinstance(evidence, Mapping) or set(evidence) != {"kind", "observed"}:
        raise AuthorityDeploymentError("observation leaf evidence is not closed")
    if type(evidence["observed"]) is not bool:
        raise AuthorityDeploymentError("observation leaf observed flag is invalid")
    if (leaf["outcome"] == "pass") != evidence["observed"]:
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    evidence_digest = leaf["evidence_digest"]
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(evidence_digest) is None:
        raise AuthorityDeploymentError("observation leaf evidence digest is invalid")
    if evidence_digest != _digest(_canonical(dict(evidence))):
        raise AuthorityDeploymentError("observation leaf evidence digest drifted")
    digest = leaf["digest"]
    if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
        raise AuthorityDeploymentError("observation leaf digest is invalid")
    body = dict(leaf)
    body.pop("digest")
    if digest != _digest(_canonical(body)):
        raise AuthorityDeploymentError("observation leaf digest drifted")
    return leaf


def evaluate_rejection_matrix(observed: Mapping[str, object]) -> dict[str, object]:
    """Derive rejection status from verified observation leaves only."""

    if not isinstance(observed, Mapping):
        raise AuthorityDeploymentError("authority rejection observations must be an object")
    unknown = sorted(set(observed) - set(_REJECTION_CASES))
    leaves: dict[str, dict[str, object]] = {}
    invalid: list[str] = []
    for case in _REJECTION_CASES:
        value = observed.get(case)
        if value is None:
            continue
        try:
            leaves[case] = _validate_observation_leaf(value, expected_name=case)
        except AuthorityDeploymentError:
            invalid.append(case)
    missing = [case for case in _REJECTION_CASES if case not in leaves]
    status = "pass" if not missing and not unknown and not invalid and all(
        leaf["outcome"] == "pass" for leaf in leaves.values()
    ) else "blocked"
    return {
        "status": status,
        "required": list(_REJECTION_CASES),
        "missing": missing,
        "invalid": sorted(invalid),
        "unknown": unknown,
        "observed": leaves,
    }


def build_authority_probe_result(
    *,
    contract_digest: str,
    observed_external_process: bool,
    steps: Mapping[str, object],
    rejection_matrix: Mapping[str, object],
) -> dict[str, object]:
    if _DIGEST.fullmatch(contract_digest) is None:
        raise AuthorityDeploymentError("contract digest is invalid")
    if not isinstance(steps, Mapping) or set(steps) != set(_REQUIRED_STEPS):
        raise AuthorityDeploymentError("authority probe steps are incomplete")
    step_values = {
        name: _validate_observation_leaf(steps[name], expected_name=name)
        for name in _REQUIRED_STEPS
    }
    matrix = evaluate_rejection_matrix(rejection_matrix)
    derived_external = step_values["probe"]["outcome"] == "pass"
    if type(observed_external_process) is not bool or observed_external_process != derived_external:
        raise AuthorityDeploymentError("external process status is not derived from probe leaf")
    status = "pass" if derived_external and all(
        value["outcome"] == "pass" for value in step_values.values()
    ) and matrix["status"] == "pass" else "blocked"
    result: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-evidence-v1",
        "status": status,
        "observed_external_process": derived_external,
        "contract_digest": contract_digest,
        "steps": step_values,
        "rejection_matrix": matrix,
        "provider_calls": 0,
        "credentials_read": False,
        "redaction_status": "pass",
    }
    result["digest"] = _digest(_canonical(result))
    return result


def verify_authority_deployment_evidence(value: Mapping[str, object]) -> dict[str, object]:
    """Recompute status from leaves and reject self-consistent forged status."""

    if not isinstance(value, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence must be an object")
    if value.get("record_type") != "stage-d-authority-deployment-evidence-v1":
        raise AuthorityDeploymentError("authority deployment evidence record type is invalid")
    body = dict(value)
    supplied = body.pop("digest", None)
    if not isinstance(supplied, str) or supplied != _digest(_canonical(body)):
        raise AuthorityDeploymentError("authority deployment evidence digest is invalid")
    steps = body.get("steps")
    matrix = body.get("rejection_matrix")
    if not isinstance(steps, Mapping) or not isinstance(matrix, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence leaves are missing")
    rebuilt = build_authority_probe_result(
        contract_digest=str(body.get("contract_digest")),
        observed_external_process=body.get("observed_external_process") is True,
        steps=steps,
        rejection_matrix=matrix.get("observed", {}),
    )
    if rebuilt["status"] != body.get("status"):
        raise AuthorityDeploymentError("authority deployment status is not derived from leaves")
    if rebuilt["observed_external_process"] != body.get("observed_external_process"):
        raise AuthorityDeploymentError("authority deployment process fact drifted")
    return dict(value)


def merge_operator_observation(
    result: Mapping[str, object], observation: Mapping[str, object]
) -> dict[str, object]:
    """Merge only structured operator leaves; bare status strings are rejected."""

    if not isinstance(result, Mapping) or not isinstance(observation, Mapping):
        raise AuthorityDeploymentError("authority observation must be an object")
    if set(observation) != {"restart_replay", "rejection_matrix"}:
        raise AuthorityDeploymentError("authority observation fields are not closed")
    steps = result.get("steps")
    if not isinstance(steps, Mapping):
        raise AuthorityDeploymentError("probe result steps are invalid")
    restart_leaf = _validate_observation_leaf(
        observation["restart_replay"], expected_name="restart_replay"
    )
    if restart_leaf["source"] != "operator-observed":
        raise AuthorityDeploymentError("restart replay must be operator-observed")
    updated_steps = dict(steps)
    updated_steps["restart_replay"] = restart_leaf
    matrix = evaluate_rejection_matrix(observation["rejection_matrix"])
    rebuilt = build_authority_probe_result(
        contract_digest=str(result["contract_digest"]),
        observed_external_process=result.get("observed_external_process") is True,
        steps=updated_steps,
        rejection_matrix=matrix["observed"],
    )
    rebuilt["operator_observation_digest"] = _digest(_canonical(observation))
    rebuilt["digest"] = _digest(_canonical({key: value for key, value in rebuilt.items() if key != "digest"}))
    return rebuilt


def run_authority_deployment_probe(contract: AuthorityDeploymentContract) -> dict[str, object]:
    """Run only synthetic Authority transactions against the fixed socket."""

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    steps = {
        name: build_observation_leaf(
            name=name,
            outcome="blocked" if name != "restart_replay" else "not_observed",
            source="live-authority",
            evidence={"kind": "authority-probe", "observed": False},
        )
        for name in _REQUIRED_STEPS
    }
    try:
        authority = ExternalCompletionAuthority(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        authority.probe()
        steps["probe"] = build_observation_leaf(
            name="probe", outcome="pass", source="live-authority",
            evidence={"kind": "authority-probe", "observed": True},
        )
        commit_payload = b"ghb-authority-deployment-probe-v1\0commit"
        token = authority.prepare(commit_payload)
        signature = authority.commit(token, commit_payload)
        authority.verify(commit_payload, signature)
        steps["prepare_commit_verify"] = build_observation_leaf(
            name="prepare_commit_verify", outcome="pass", source="live-authority",
            evidence={"kind": "authority-transaction", "observed": True},
        )
        abort_token = authority.prepare(b"ghb-authority-deployment-probe-v1\0abort")
        authority.abort(abort_token, b"ghb-authority-deployment-probe-v1\0abort")
        steps["prepare_abort"] = build_observation_leaf(
            name="prepare_abort", outcome="pass", source="live-authority",
            evidence={"kind": "authority-transaction", "observed": True},
        )
    except (GenerationTerminationError, OSError, ValueError, TypeError):
        pass
    return build_authority_probe_result(
        contract_digest=contract.digest(),
        observed_external_process=steps["probe"]["outcome"] == "pass",
        steps=steps,
        rejection_matrix={},
    )


__all__ = [
    "AuthorityDeploymentContract",
    "AuthorityDeploymentError",
    "build_observation_leaf",
    "build_authority_probe_result",
    "evaluate_rejection_matrix",
    "merge_operator_observation",
    "run_authority_deployment_probe",
    "verify_authority_deployment_evidence",
]
