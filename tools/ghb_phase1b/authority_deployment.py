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
        "peer_uid_path",
        "peer_gid_path",
        "socket_gid_path",
        "service_uid",
        "service_gid",
        "peer_uid",
        "peer_gid",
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
    "wrong_peer_uid",
    "wrong_peer_gid",
    "wrong_key_pin",
    "writable_pin",
    "socket_mode_not_0660",
    "replaceable_parent",
    "ledger_chain_drift",
    "restart_replay",
)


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
        for field in ("socket_path", "ledger_path", "key_id_path", "peer_uid_path", "peer_gid_path", "socket_gid_path"):
            _safe_absolute_path(body[field], field)
        for field in ("service_uid", "service_gid", "peer_uid", "peer_gid", "socket_access_gid"):
            if type(body[field]) is not int or body[field] < 0:
                raise AuthorityDeploymentError(f"{field} must be a non-negative integer")
        if body["service_uid"] == body["peer_uid"]:
            raise AuthorityDeploymentError("service and peer UID must be distinct")
        if body["service_gid"] == body["peer_gid"]:
            raise AuthorityDeploymentError("service and peer GID must be distinct")
        if body["socket_access_gid"] != body["peer_gid"]:
            raise AuthorityDeploymentError("socket access GID must equal the pinned peer GID")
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
    def peer_uid(self) -> int:
        return int(self.as_mapping()["peer_uid"])

    @property
    def peer_gid(self) -> int:
        return int(self.as_mapping()["peer_gid"])

    @property
    def service_uid(self) -> int:
        return int(self.as_mapping()["service_uid"])

    @property
    def socket_access_gid(self) -> int:
        return int(self.as_mapping()["socket_access_gid"])


def evaluate_rejection_matrix(observed: Mapping[str, object]) -> dict[str, object]:
    """Evaluate operator-supplied, non-secret rejection observations."""

    if not isinstance(observed, Mapping):
        raise AuthorityDeploymentError("authority rejection observations must be an object")
    missing = [case for case in _REJECTION_CASES if observed.get(case) != "pass"]
    unknown = sorted(set(observed) - set(_REJECTION_CASES))
    return {
        "status": "pass" if not missing and not unknown else "blocked",
        "required": list(_REJECTION_CASES),
        "missing": missing,
        "unknown": unknown,
        "observed": {case: observed.get(case, "not_observed") for case in _REJECTION_CASES},
    }


def build_authority_probe_result(
    *,
    contract_digest: str,
    observed_external_process: bool,
    steps: Mapping[str, str],
    rejection_matrix: Mapping[str, object],
) -> dict[str, object]:
    if _DIGEST.fullmatch(contract_digest) is None:
        raise AuthorityDeploymentError("contract digest is invalid")
    required_steps = ("probe", "prepare_commit_verify", "prepare_abort", "restart_replay")
    step_values = {name: steps.get(name, "not_observed") for name in required_steps}
    matrix = evaluate_rejection_matrix(rejection_matrix)
    status = "pass" if observed_external_process and all(value == "pass" for value in step_values.values()) and matrix["status"] == "pass" else "blocked"
    result: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-evidence-v1",
        "status": status,
        "observed_external_process": observed_external_process,
        "contract_digest": contract_digest,
        "steps": step_values,
        "rejection_matrix": matrix,
        "provider_calls": 0,
        "credentials_read": False,
        "redaction_status": "pass",
    }
    result["digest"] = _digest(_canonical(result))
    return result


def merge_operator_observation(
    result: Mapping[str, object], observation: Mapping[str, object]
) -> dict[str, object]:
    """Merge only the two operator-observed portions of the deployment proof."""

    if not isinstance(result, Mapping) or not isinstance(observation, Mapping):
        raise AuthorityDeploymentError("authority observation must be an object")
    if set(observation) != {"restart_replay", "rejection_matrix"}:
        raise AuthorityDeploymentError("authority observation fields are not closed")
    steps = result.get("steps")
    if not isinstance(steps, Mapping):
        raise AuthorityDeploymentError("probe result steps are invalid")
    updated_steps = dict(steps)
    updated_steps["restart_replay"] = observation["restart_replay"]
    if observation["restart_replay"] != "pass":
        raise AuthorityDeploymentError("restart replay observation is not a pass")
    matrix = evaluate_rejection_matrix(observation["rejection_matrix"])
    rebuilt = build_authority_probe_result(
        contract_digest=str(result["contract_digest"]),
        observed_external_process=result.get("observed_external_process") is True,
        steps=updated_steps,
        rejection_matrix=observation["rejection_matrix"],
    )
    rebuilt["operator_observation_digest"] = _digest(_canonical(observation))
    rebuilt["rejection_matrix"] = matrix
    rebuilt["digest"] = _digest(_canonical({key: value for key, value in rebuilt.items() if key != "digest"}))
    return rebuilt


def run_authority_deployment_probe(contract: AuthorityDeploymentContract) -> dict[str, object]:
    """Run only synthetic Authority transactions against the fixed socket."""

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    steps = {"probe": "blocked", "prepare_commit_verify": "blocked", "prepare_abort": "blocked", "restart_replay": "not_observed"}
    try:
        authority = ExternalCompletionAuthority(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_peer_uid=contract.peer_uid,
            expected_peer_gid=contract.peer_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        authority.probe()
        steps["probe"] = "pass"
        commit_payload = b"ghb-authority-deployment-probe-v1\0commit"
        token = authority.prepare(b"ghb-authority-deployment-probe-v1\0commit")
        signature = authority.commit(token, commit_payload)
        authority.verify(commit_payload, signature)
        steps["prepare_commit_verify"] = "pass"
        abort_token = authority.prepare(b"ghb-authority-deployment-probe-v1\0abort")
        authority.abort(abort_token, b"ghb-authority-deployment-probe-v1\0abort")
        steps["prepare_abort"] = "pass"
    except (GenerationTerminationError, OSError, ValueError, TypeError):
        pass
    return build_authority_probe_result(
        contract_digest=contract.digest(),
        observed_external_process=steps["probe"] == "pass",
        steps=steps,
        rejection_matrix={},
    )


__all__ = [
    "AuthorityDeploymentContract",
    "AuthorityDeploymentError",
    "build_authority_probe_result",
    "evaluate_rejection_matrix",
    "merge_operator_observation",
    "run_authority_deployment_probe",
]
