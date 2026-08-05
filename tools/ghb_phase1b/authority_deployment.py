"""Contract and zero-model probe for the external Completion Authority.

This module deliberately does not start, install, or emulate the Authority.
It consumes an operator-owned socket and reports whether the externally
deployed service has produced the required non-secret evidence.  A missing
service or an incomplete rejection matrix is always ``blocked``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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
_RAW_FACT_RECORD_TYPE = "stage-d-authority-raw-fact-v1"
_ATTESTATION_RECORD_TYPE = "stage-d-authority-attestation-v1"
_ATTESTATION_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
        "issued_at_utc", "expires_at_utc", "ledger_head", "challenge", "signature",
    }
)
_ATTESTATION_BODY_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
    }
)
_EVIDENCE_FIELDS = frozenset(
    {
        "kind", "observed", "execution_id", "captured_by", "fact_record_type",
        "facts", "fact_digest", "raw_fact_path", "raw_fact_digest",
    }
)
_DEPLOYMENT_EVIDENCE_FIELDS = frozenset(
    {
        "record_type",
        "status",
        "observed_external_process",
        "contract_digest",
        "steps",
        "rejection_matrix",
        "provider_calls",
        "credentials_read",
        "redaction_status",
        "operator_observation_digest",
        "operator_attestation",
        "digest",
    }
)
_CAPTURED_BY = frozenset({"authority-probe-host", "operator-verifier"})
_FACT_KEYS = {
    "probe": frozenset(
        {
            "socket_uid", "socket_gid", "socket_mode", "peer_uid", "peer_gid",
            "client_uid", "client_gid", "pid", "exit_code", "request_count",
        }
    ),
    "prepare_commit_verify": frozenset(
        {
            "prepare_request_digest", "commit_request_digest", "verify_request_digest",
            "ledger_before_digest", "ledger_after_digest", "signature_verified",
        }
    ),
    "prepare_abort": frozenset(
        {
            "prepare_request_digest", "abort_request_digest",
            "ledger_before_digest", "ledger_after_digest", "aborted",
        }
    ),
    "restart_replay": frozenset(
        {"restart_instance_id", "ledger_before_digest", "ledger_after_digest", "replay_rejected", "exit_code"}
    ),
}
_REJECTION_FACT_KEYS = frozenset(
    {"case", "request_digest", "reason_code", "attempted", "accepted"}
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


def _validate_fact_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise AuthorityDeploymentError(f"{label} must be a sha256 digest")
    return value


def _parse_attestation_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value
    ):
        raise AuthorityDeploymentError(f"{label} is not a UTC timestamp")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise AuthorityDeploymentError(f"{label} is not a valid UTC timestamp") from error
    return parsed


def _attestation_payload(attestation: Mapping[str, object]) -> bytes:
    body = {key: attestation[key] for key in _ATTESTATION_BODY_FIELDS if key in attestation}
    return _canonical(body)


def _evidence_body_digest(value: Mapping[str, object]) -> str:
    body = {
        key: item for key, item in value.items()
        if key not in {"digest", "operator_attestation"}
    }
    return _digest(_canonical(body))


def _validate_attestation(
    value: object,
    *,
    contract: AuthorityDeploymentContract,
    evidence: Mapping[str, object],
    source_digest: str | None = None,
    runtime_commit: str | None = None,
) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _ATTESTATION_FIELDS:
        raise AuthorityDeploymentError("authority attestation fields are not closed")
    attestation = dict(value)
    if attestation["record_type"] != _ATTESTATION_RECORD_TYPE or attestation["schema_version"] != 1:
        raise AuthorityDeploymentError("authority attestation identity is invalid")
    if attestation["authority_id"] != contract.as_mapping()["authority_id"]:
        raise AuthorityDeploymentError("authority attestation authority identity drifted")
    if attestation["algorithm"] != contract.as_mapping()["algorithm"]:
        raise AuthorityDeploymentError("authority attestation algorithm drifted")
    if attestation["key_id"] != contract.key_id:
        raise AuthorityDeploymentError("authority attestation key identity drifted")
    if attestation["contract_digest"] != contract.digest():
        raise AuthorityDeploymentError("authority attestation contract binding drifted")
    _validate_fact_digest(attestation["evidence_body_digest"], "authority attestation evidence body digest")
    if attestation["evidence_body_digest"] != _evidence_body_digest(evidence):
        raise AuthorityDeploymentError("authority attestation evidence body binding drifted")
    _validate_fact_digest(attestation["source_digest"], "authority attestation source digest")
    if source_digest is not None and attestation["source_digest"] != source_digest:
        raise AuthorityDeploymentError("authority attestation source binding drifted")
    if not isinstance(attestation["runtime_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", attestation["runtime_commit"]):
        raise AuthorityDeploymentError("authority attestation runtime commit is invalid")
    if runtime_commit is not None and attestation["runtime_commit"] != runtime_commit:
        raise AuthorityDeploymentError("authority attestation runtime binding drifted")
    issued = _parse_attestation_timestamp(attestation["issued_at_utc"], "authority attestation issued_at_utc")
    expires = _parse_attestation_timestamp(attestation["expires_at_utc"], "authority attestation expires_at_utc")
    if expires <= issued:
        raise AuthorityDeploymentError("authority attestation expiry is not after issue time")
    if expires - issued > timedelta(hours=24):
        raise AuthorityDeploymentError("authority attestation validity window is too long")
    now = datetime.now(timezone.utc)
    if issued > now or expires <= now:
        raise AuthorityDeploymentError("authority attestation is outside its validity window")
    _validate_fact_digest(attestation["ledger_head"], "authority attestation ledger head")
    if not isinstance(attestation["challenge"], str) or not re.fullmatch(r"[0-9a-f]{64}", attestation["challenge"]):
        raise AuthorityDeploymentError("authority attestation challenge is invalid")
    if not isinstance(attestation["signature"], str) or not re.fullmatch(r"[0-9a-f]{64}", attestation["signature"]):
        raise AuthorityDeploymentError("authority attestation signature is invalid")
    return attestation


def _validate_raw_facts(
    *, name: str, facts: object, observed: bool, rejection: bool = False
) -> dict[str, object]:
    """Validate the typed raw facts that a leaf is allowed to summarize.

    A boolean ``observed`` marker is deliberately not sufficient.  A passing
    leaf must carry the fields an independent verifier needs to recompute the
    probe, transaction, restart, or rejection result.  A blocked leaf may
    only carry a reason code and never grants a positive gate.
    """

    if not isinstance(facts, Mapping):
        raise AuthorityDeploymentError("authority raw facts must be an object")
    if not observed:
        if set(facts) != {"reason_code"} or not isinstance(facts["reason_code"], str) or not facts["reason_code"]:
            raise AuthorityDeploymentError("blocked observation facts must contain only a reason code")
        return dict(facts)
    expected = _REJECTION_FACT_KEYS if rejection else _FACT_KEYS.get(name, _REJECTION_FACT_KEYS)
    if set(facts) != expected:
        raise AuthorityDeploymentError(f"raw facts for {name} are not closed")
    if not rejection and name in _FACT_KEYS:
        digest_fields = {
            key for key in expected
            if key.endswith("_digest")
        }
        for key in digest_fields:
            _validate_fact_digest(facts[key], f"facts.{key}")
        if name == "probe":
            for key in ("socket_uid", "socket_gid", "peer_uid", "peer_gid", "client_uid", "client_gid", "pid", "exit_code", "request_count"):
                if type(facts[key]) is not int or facts[key] < 0:
                    raise AuthorityDeploymentError(f"facts.{key} must be a non-negative integer")
            if facts["pid"] == 0 or facts["request_count"] == 0:
                raise AuthorityDeploymentError("probe facts must record a real process and request")
            if not isinstance(facts["socket_mode"], str) or not re.fullmatch(r"0[0-7]{3}", facts["socket_mode"]):
                raise AuthorityDeploymentError("facts.socket_mode is invalid")
        elif name == "prepare_commit_verify":
            if type(facts["signature_verified"]) is not bool or facts["signature_verified"] is not True:
                raise AuthorityDeploymentError("facts.signature_verified must be true")
        elif name == "prepare_abort":
            if type(facts["aborted"]) is not bool or facts["aborted"] is not True:
                raise AuthorityDeploymentError("facts.aborted must be true")
        elif name == "restart_replay":
            if not isinstance(facts["restart_instance_id"], str) or not facts["restart_instance_id"]:
                raise AuthorityDeploymentError("facts.restart_instance_id is invalid")
            if type(facts["replay_rejected"]) is not bool or facts["replay_rejected"] is not True:
                raise AuthorityDeploymentError("facts.replay_rejected must be true")
            if type(facts["exit_code"]) is not int or facts["exit_code"] < 0:
                raise AuthorityDeploymentError("facts.exit_code must be a non-negative integer")
    else:
        if facts["case"] != name or not isinstance(facts["case"], str):
            raise AuthorityDeploymentError("rejection fact case does not match the leaf")
        if not isinstance(facts["request_digest"], str) or _DIGEST.fullmatch(facts["request_digest"]) is None:
            raise AuthorityDeploymentError("rejection fact request digest is invalid")
        if not isinstance(facts["reason_code"], str) or not facts["reason_code"]:
            raise AuthorityDeploymentError("rejection fact reason code is invalid")
        if type(facts["attempted"]) is not bool or type(facts["accepted"]) is not bool:
            raise AuthorityDeploymentError("rejection fact booleans are invalid")
        if facts["accepted"] is not False:
            raise AuthorityDeploymentError("rejection fact must record a rejected operation")
    return dict(facts)


def _validate_leaf_evidence(
    *, name: str, source: str, evidence: object, observed: bool, rejection: bool = False
) -> dict[str, object]:
    if not isinstance(evidence, Mapping) or set(evidence) != _EVIDENCE_FIELDS:
        raise AuthorityDeploymentError("observation leaf evidence is not a raw-fact contract")
    if not isinstance(evidence["kind"], str) or not evidence["kind"]:
        raise AuthorityDeploymentError("observation leaf evidence kind is invalid")
    if type(evidence["observed"]) is not bool or evidence["observed"] != observed:
        raise AuthorityDeploymentError("observation leaf observed flag is invalid")
    if evidence["fact_record_type"] != _RAW_FACT_RECORD_TYPE:
        raise AuthorityDeploymentError("observation leaf raw fact record type is invalid")
    if evidence["captured_by"] not in _CAPTURED_BY:
        raise AuthorityDeploymentError("observation leaf captured_by is invalid")
    if source == "live-authority" and evidence["captured_by"] != "authority-probe-host":
        raise AuthorityDeploymentError("live authority leaves must be captured by the authority host")
    if source == "operator-observed" and evidence["captured_by"] != "operator-verifier":
        raise AuthorityDeploymentError("operator leaves must be captured by the operator verifier")
    if not isinstance(evidence["execution_id"], str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", evidence["execution_id"]):
        raise AuthorityDeploymentError("observation leaf execution id is invalid")
    facts = _validate_raw_facts(
        name=name,
        facts=evidence["facts"],
        observed=observed,
        rejection=rejection,
    )
    fact_digest = _validate_fact_digest(evidence["fact_digest"], "observation leaf fact digest")
    if fact_digest != _digest(_canonical(facts)):
        raise AuthorityDeploymentError("observation leaf raw fact digest drifted")
    raw_path = evidence["raw_fact_path"]
    raw_digest = evidence["raw_fact_digest"]
    if observed:
        _safe_absolute_path(raw_path, "observation leaf raw fact path")
        _validate_fact_digest(raw_digest, "observation leaf raw fact digest")
    elif raw_path is not None or raw_digest is not None:
        raise AuthorityDeploymentError("blocked observation cannot claim a raw fact source")
    return {
        "kind": evidence["kind"],
        "observed": observed,
        "execution_id": evidence["execution_id"],
        "captured_by": evidence["captured_by"],
        "fact_record_type": evidence["fact_record_type"],
        "facts": facts,
        "fact_digest": fact_digest,
        "raw_fact_path": raw_path,
        "raw_fact_digest": raw_digest,
    }


def _verify_raw_fact_source(leaf: Mapping[str, object]) -> None:
    evidence = leaf["evidence"]
    if evidence["observed"] is not True:
        return
    path = Path(str(evidence["raw_fact_path"]))
    if path.is_symlink() or not path.is_file():
        raise AuthorityDeploymentError("raw fact source is missing or unsafe")
    try:
        raw_bytes = path.read_bytes()
        raw = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("raw fact source cannot be read") from error
    if not isinstance(raw, Mapping) or set(raw) != {
        "record_type", "name", "execution_id", "captured_by", "facts", "digest"
    }:
        raise AuthorityDeploymentError("raw fact source fields are not closed")
    if raw["record_type"] != _RAW_FACT_RECORD_TYPE or raw["name"] != leaf["name"]:
        raise AuthorityDeploymentError("raw fact source identity is invalid")
    body = {key: raw[key] for key in raw if key != "digest"}
    digest = _validate_fact_digest(raw["digest"], "raw fact source digest")
    if digest != _digest(_canonical(body)) or digest != evidence["raw_fact_digest"]:
        raise AuthorityDeploymentError("raw fact source digest drifted")
    if raw["execution_id"] != evidence["execution_id"] or raw["captured_by"] != evidence["captured_by"]:
        raise AuthorityDeploymentError("raw fact source provenance drifted")
    if raw["facts"] != evidence["facts"]:
        raise AuthorityDeploymentError("raw fact source projection drifted")


def _validate_contract_bound_facts(
    *, contract: AuthorityDeploymentContract, steps: Mapping[str, object]
) -> None:
    """Check identity facts against the separately supplied deployment contract."""

    probe = steps["probe"]
    facts = probe["evidence"]["facts"]
    if (
        facts["socket_uid"] != contract.service_uid
        or facts["socket_gid"] != contract.socket_access_gid
        or facts["socket_mode"] != contract.as_mapping()["socket_mode"]
        or facts["peer_uid"] != contract.service_uid
        or facts["peer_gid"] != contract.service_gid
        or facts["client_uid"] != contract.client_uid
        or facts["client_gid"] != contract.client_gid
    ):
        raise AuthorityDeploymentError("probe raw facts do not match the deployment contract")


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
    rejection: bool = False,
) -> dict[str, object]:
    """Build one typed raw-fact observation leaf.

    Gate code derives status from validated leaves; callers cannot supply a
    bare ``"pass"`` marker or a lone ``observed=true`` flag.  The independent
    verifier rechecks the closed fact shape and its digest before accepting a
    positive leaf.
    """

    if not isinstance(name, str) or not name or not re.fullmatch(r"[a-z0-9_]+", name):
        raise AuthorityDeploymentError("observation leaf name is invalid")
    if outcome not in _LEAF_OUTCOMES or source not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    if not isinstance(evidence, Mapping):
        raise AuthorityDeploymentError("observation leaf evidence is not an object")
    if (outcome == "pass") != evidence.get("observed"):
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    normalized_evidence = _validate_leaf_evidence(
        name=name,
        source=source,
        evidence=evidence,
        observed=bool(evidence["observed"]),
        rejection=rejection,
    )
    body: dict[str, object] = {
        "record_type": _LEAF_RECORD_TYPE,
        "name": name,
        "outcome": outcome,
        "source": source,
        "evidence": normalized_evidence,
        "evidence_digest": _digest(_canonical(normalized_evidence)),
    }
    body["digest"] = _digest(_canonical(body))
    return body


def _validate_observation_leaf(
    value: object, *, expected_name: str, rejection: bool = False
) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _LEAF_FIELDS:
        raise AuthorityDeploymentError("observation leaf fields are not closed")
    leaf = dict(value)
    if leaf["record_type"] != _LEAF_RECORD_TYPE or leaf["name"] != expected_name:
        raise AuthorityDeploymentError("observation leaf identity is invalid")
    if leaf["outcome"] not in _LEAF_OUTCOMES or leaf["source"] not in _LEAF_SOURCES:
        raise AuthorityDeploymentError("observation leaf outcome or source is invalid")
    evidence = leaf["evidence"]
    if not isinstance(evidence, Mapping):
        raise AuthorityDeploymentError("observation leaf evidence is not an object")
    if (leaf["outcome"] == "pass") != evidence.get("observed"):
        raise AuthorityDeploymentError("observation leaf outcome disagrees with observed fact")
    normalized_evidence = _validate_leaf_evidence(
        name=expected_name,
        source=str(leaf["source"]),
        evidence=evidence,
        observed=bool(evidence.get("observed")),
        rejection=rejection,
    )
    evidence_digest = leaf["evidence_digest"]
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(evidence_digest) is None:
        raise AuthorityDeploymentError("observation leaf evidence digest is invalid")
    if evidence_digest != _digest(_canonical(normalized_evidence)):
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
            leaves[case] = _validate_observation_leaf(
                value, expected_name=case, rejection=True
            )
        except AuthorityDeploymentError:
            invalid.append(case)
    missing = [case for case in _REJECTION_CASES if case not in leaves]
    unattempted = sorted(
        case for case, leaf in leaves.items()
        if leaf["outcome"] == "pass"
        and leaf["evidence"]["facts"].get("attempted") is not True
    )
    status = "pass" if not missing and not unknown and not invalid and not unattempted and all(
        leaf["outcome"] == "pass" for leaf in leaves.values()
    ) else "blocked"
    return {
        "status": status,
        "required": list(_REJECTION_CASES),
        "missing": missing,
        "invalid": sorted(invalid),
        "unknown": unknown,
        "unattempted": unattempted,
        "observed": leaves,
    }


def build_authority_probe_result(
    *,
    contract_digest: str,
    observed_external_process: bool,
    steps: Mapping[str, object],
    rejection_matrix: Mapping[str, object],
    contract: AuthorityDeploymentContract | None = None,
    operator_observation_digest: str | None = None,
    operator_attestation: Mapping[str, object] | None = None,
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
    if status == "pass":
        if contract is None or contract.digest() != contract_digest:
            raise AuthorityDeploymentError("passing authority evidence requires the bound contract")
        _validate_contract_bound_facts(contract=contract, steps=step_values)
        if operator_observation_digest is None or _DIGEST.fullmatch(operator_observation_digest) is None:
            raise AuthorityDeploymentError("passing authority evidence requires operator observation provenance")
        for name, step in step_values.items():
            if name == "restart_replay":
                if step["source"] not in {"live-authority", "operator-observed"}:
                    raise AuthorityDeploymentError(
                        "restart replay must be a live or operator observation"
                    )
                if step["source"] == "operator-observed" and operator_observation_digest is None:
                    raise AuthorityDeploymentError(
                        "operator restart replay requires observation provenance"
                    )
            elif step["source"] != "live-authority":
                raise AuthorityDeploymentError(
                    "transaction steps must be live-authority observations"
                )
        step_execution_ids = {
            str(step["evidence"]["execution_id"]) for step in step_values.values()
        }
        if len(step_execution_ids) != 1:
            raise AuthorityDeploymentError("passing authority steps must share one execution id")
        if any(leaf["source"] != "operator-observed" for leaf in matrix["observed"].values()):
            raise AuthorityDeploymentError("passing rejection leaves must be operator observations")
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
        "operator_observation_digest": operator_observation_digest,
        "operator_attestation": dict(operator_attestation) if operator_attestation is not None else None,
    }
    result["digest"] = _digest(_canonical(result))
    return result


def verify_authority_deployment_evidence(
    value: Mapping[str, object], *, contract: AuthorityDeploymentContract | None = None
) -> dict[str, object]:
    """Recompute status from leaves and reject self-consistent forged status."""

    if not isinstance(value, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence must be an object")
    if value.get("record_type") != "stage-d-authority-deployment-evidence-v1":
        raise AuthorityDeploymentError("authority deployment evidence record type is invalid")
    if set(value) != _DEPLOYMENT_EVIDENCE_FIELDS:
        raise AuthorityDeploymentError(
            "authority deployment evidence fields are not closed"
        )
    body = dict(value)
    supplied = body.pop("digest", None)
    if not isinstance(supplied, str) or supplied != _digest(_canonical(body)):
        raise AuthorityDeploymentError("authority deployment evidence digest is invalid")
    steps = body.get("steps")
    matrix = body.get("rejection_matrix")
    if not isinstance(steps, Mapping) or not isinstance(matrix, Mapping):
        raise AuthorityDeploymentError("authority deployment evidence leaves are missing")
    if body.get("status") == "pass" and contract is None:
        raise AuthorityDeploymentError("passing authority evidence requires an external contract")
    rebuilt = build_authority_probe_result(
        contract_digest=str(body.get("contract_digest")),
        observed_external_process=body.get("observed_external_process") is True,
        steps=steps,
        rejection_matrix=matrix.get("observed", {}),
        contract=contract,
        operator_observation_digest=body.get("operator_observation_digest"),
        operator_attestation=body.get("operator_attestation"),
    )
    if rebuilt["status"] != body.get("status"):
        raise AuthorityDeploymentError("authority deployment status is not derived from leaves")
    if rebuilt["observed_external_process"] != body.get("observed_external_process"):
        raise AuthorityDeploymentError("authority deployment process fact drifted")
    if rebuilt.get("operator_attestation") != body.get("operator_attestation"):
        raise AuthorityDeploymentError("authority deployment attestation drifted")
    if body.get("operator_attestation") is not None:
        if contract is None:
            raise AuthorityDeploymentError("authority attestation requires a deployment contract")
        _validate_attestation(
            body["operator_attestation"],
            contract=contract,
            evidence=body,
        )
    if rebuilt["status"] == "pass":
        for leaf in rebuilt["steps"].values():
            _verify_raw_fact_source(leaf)
        for leaf in rebuilt["rejection_matrix"]["observed"].values():
            _verify_raw_fact_source(leaf)
    return dict(value)


def verify_authority_deployment_binding(
    value: Mapping[str, object], *, require_pass: bool = True,
    require_external_attestation: bool = False,
    source_digest: str | None = None,
    runtime_commit: str | None = None,
) -> dict[str, object]:
    """Verify one runtime authority bundle and return its bound digests.

    This is deliberately a structural verifier, not an external trust root:
    the caller must still supply operator-owned evidence whose provenance and
    retention are governed outside this module.  Keeping this operation as one
    closed entry point prevents manifest and live-boundary callers from
    reimplementing slightly different contract/evidence checks.
    """

    if not isinstance(value, Mapping) or set(value) != {"contract", "evidence"}:
        raise AuthorityDeploymentError("authority deployment bundle fields are not closed")
    contract = AuthorityDeploymentContract.from_mapping(value["contract"])
    evidence = verify_authority_deployment_evidence(value["evidence"], contract=contract)
    status = evidence.get("status")
    if require_pass and status != "pass":
        raise AuthorityDeploymentError("authority deployment evidence is not a passing external proof")
    evidence_digest = evidence.get("digest")
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(evidence_digest) is None:
        raise AuthorityDeploymentError("authority deployment evidence digest is invalid")
    if evidence.get("contract_digest") != contract.digest():
        raise AuthorityDeploymentError("authority deployment evidence contract binding drifted")
    attestation = evidence.get("operator_attestation")
    if require_external_attestation:
        if status != "pass":
            raise AuthorityDeploymentError("trusted authority binding requires passing evidence")
        normalized = _validate_attestation(
            attestation,
            contract=contract,
            evidence=evidence,
            source_digest=source_digest,
            runtime_commit=runtime_commit,
        )
        authority = ExternalCompletionAuthority(
            contract.socket_path,
            expected_key_id=contract.key_id,
            expected_service_uid=contract.service_uid,
            expected_service_gid=contract.service_gid,
            expected_client_uid=contract.client_uid,
            expected_client_gid=contract.client_gid,
            expected_socket_gid=contract.socket_access_gid,
        )
        authority.verify_attestation(
            _attestation_payload(normalized),
            str(normalized["signature"]),
            challenge=str(normalized["challenge"]),
            issued_at_utc=str(normalized["issued_at_utc"]),
            expires_at_utc=str(normalized["expires_at_utc"]),
            expected_ledger_head=str(normalized["ledger_head"]),
        )
    return {
        "contract": contract.as_mapping(),
        "evidence": dict(evidence),
        "contract_digest": contract.digest(),
        "evidence_digest": evidence_digest,
        "status": status,
        "operator_attestation": dict(attestation) if isinstance(attestation, Mapping) else None,
    }


def attach_external_attestation(
    evidence: Mapping[str, object],
    *,
    contract: AuthorityDeploymentContract,
    source_digest: str,
    runtime_commit: str,
) -> dict[str, object]:
    """Obtain a challenge-bound attestation from the operator-owned service.

    The service signs only a closed, source-bound attestation body.  It does
    not expose the completion-signing primitive or accept arbitrary bytes.
    """

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    if not isinstance(source_digest, str) or _DIGEST.fullmatch(source_digest) is None:
        raise AuthorityDeploymentError("authority attestation source digest is invalid")
    if not isinstance(runtime_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", runtime_commit):
        raise AuthorityDeploymentError("authority attestation runtime commit is invalid")
    verified = verify_authority_deployment_evidence(evidence, contract=contract)
    if verified.get("status") != "pass":
        raise AuthorityDeploymentError("only passing authority evidence can be attested")
    body = {
        "record_type": _ATTESTATION_RECORD_TYPE,
        "schema_version": 1,
        "authority_id": contract.as_mapping()["authority_id"],
        "algorithm": contract.as_mapping()["algorithm"],
        "key_id": contract.key_id,
        "contract_digest": contract.digest(),
        "evidence_body_digest": _evidence_body_digest(evidence),
        "source_digest": source_digest,
        "runtime_commit": runtime_commit,
    }
    authority = ExternalCompletionAuthority(
        contract.socket_path,
        expected_key_id=contract.key_id,
        expected_service_uid=contract.service_uid,
        expected_service_gid=contract.service_gid,
        expected_client_uid=contract.client_uid,
        expected_client_gid=contract.client_gid,
        expected_socket_gid=contract.socket_access_gid,
    )
    challenge = authority.attestation_challenge()
    response = authority.attest(_canonical(body), challenge=str(challenge["challenge"]))
    attestation = {
        **body,
        "issued_at_utc": str(response["issued_at_utc"]),
        "expires_at_utc": str(response["expires_at_utc"]),
        "ledger_head": str(response["ledger_head"]),
        "challenge": str(response["challenge"]),
        "signature": str(response["signature"]),
    }
    normalized = _validate_attestation(
        attestation,
        contract=contract,
        evidence=evidence,
        source_digest=source_digest,
        runtime_commit=runtime_commit,
    )
    authority.verify_attestation(
        _attestation_payload(normalized),
        str(normalized["signature"]),
        challenge=str(normalized["challenge"]),
        issued_at_utc=str(normalized["issued_at_utc"]),
        expires_at_utc=str(normalized["expires_at_utc"]),
        expected_ledger_head=str(normalized["ledger_head"]),
    )
    result = dict(evidence)
    result["operator_attestation"] = normalized
    result["digest"] = _digest(_canonical({key: value for key, value in result.items() if key != "digest"}))
    return result


def merge_operator_observation(
    result: Mapping[str, object], observation: Mapping[str, object],
    *, contract: AuthorityDeploymentContract | None = None,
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
        contract=contract,
        operator_observation_digest=_digest(_canonical(observation)),
    )
    rebuilt["operator_observation_digest"] = _digest(_canonical(observation))
    rebuilt["digest"] = _digest(_canonical({key: value for key, value in rebuilt.items() if key != "digest"}))
    return rebuilt


def _blocked_evidence(*, name: str, execution_id: str = "blocked-local-probe") -> dict[str, object]:
    facts = {"reason_code": "authority-unavailable"}
    return {
        "kind": f"authority-{name}",
        "observed": False,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "fact_record_type": _RAW_FACT_RECORD_TYPE,
        "facts": facts,
        "fact_digest": _digest(_canonical(facts)),
        "raw_fact_path": None,
        "raw_fact_digest": None,
    }


def _file_digest(path: Path) -> str:
    try:
        return _digest(path.read_bytes())
    except OSError:
        return _digest(b"<unavailable>")


def _live_fact_evidence(
    *,
    name: str,
    kind: str,
    contract: AuthorityDeploymentContract,
    facts: Mapping[str, object],
    execution_id: str,
    raw_fact_root: Path | None,
) -> dict[str, object]:
    normalized = _validate_raw_facts(name=name, facts=facts, observed=True)
    if raw_fact_root is None:
        raise GenerationTerminationError("external raw fact source is required for a passing probe")
    raw_fact_root = Path(raw_fact_root)
    raw_fact_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw_body = {
        "record_type": _RAW_FACT_RECORD_TYPE,
        "name": name,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "facts": normalized,
    }
    raw_digest = _digest(_canonical(raw_body))
    raw_path = raw_fact_root / f"{execution_id}-{name}.json"
    raw_path.write_text(
        json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {
        "kind": kind,
        "observed": True,
        "execution_id": execution_id,
        "captured_by": "authority-probe-host",
        "fact_record_type": _RAW_FACT_RECORD_TYPE,
        "facts": normalized,
        "fact_digest": _digest(_canonical(normalized)),
        "raw_fact_path": str(raw_path),
        "raw_fact_digest": raw_digest,
    }


def run_authority_deployment_probe(
    contract: AuthorityDeploymentContract, *, raw_fact_root: Path | None = None
) -> dict[str, object]:
    """Run only synthetic Authority transactions against the fixed socket."""

    if not isinstance(contract, AuthorityDeploymentContract):
        raise AuthorityDeploymentError("authority deployment contract is required")
    steps = {
        name: build_observation_leaf(
            name=name,
            outcome="blocked" if name != "restart_replay" else "not_observed",
            source="live-authority",
            evidence=_blocked_evidence(name=name),
        )
        for name in _REQUIRED_STEPS
    }
    execution_id = f"probe-{os.getpid()}"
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
        socket_info = contract.socket_path.stat()
        steps["probe"] = build_observation_leaf(
            name="probe", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="probe",
                kind="authority-probe",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "socket_uid": int(socket_info.st_uid),
                    "socket_gid": int(socket_info.st_gid),
                    "socket_mode": f"{stat.S_IMODE(socket_info.st_mode):04o}",
                    "peer_uid": contract.service_uid,
                    "peer_gid": contract.service_gid,
                    "client_uid": os.getuid(),
                    "client_gid": os.getgid(),
                    "pid": os.getpid(),
                    "exit_code": 0,
                    "request_count": 1,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
        commit_payload = b"ghb-authority-deployment-probe-v1\0commit"
        ledger_before = _file_digest(Path(str(contract.as_mapping()["ledger_path"])))
        token = authority.prepare(commit_payload)
        signature = authority.commit(token, commit_payload)
        authority.verify(commit_payload, signature)
        ledger_after = _file_digest(Path(str(contract.as_mapping()["ledger_path"])))
        steps["prepare_commit_verify"] = build_observation_leaf(
            name="prepare_commit_verify", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="prepare_commit_verify",
                kind="authority-transaction",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "prepare_request_digest": _digest(commit_payload),
                    "commit_request_digest": _digest(commit_payload + token.encode("utf-8")),
                    "verify_request_digest": _digest(commit_payload + signature.encode("utf-8")),
                    "ledger_before_digest": ledger_before,
                    "ledger_after_digest": ledger_after,
                    "signature_verified": True,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
        abort_payload = b"ghb-authority-deployment-probe-v1\0abort"
        ledger_before_abort = _file_digest(Path(str(contract.as_mapping()["ledger_path"])))
        abort_token = authority.prepare(abort_payload)
        authority.abort(abort_token, abort_payload)
        ledger_after_abort = _file_digest(Path(str(contract.as_mapping()["ledger_path"])))
        steps["prepare_abort"] = build_observation_leaf(
            name="prepare_abort", outcome="pass", source="live-authority",
            evidence=_live_fact_evidence(
                name="prepare_abort",
                kind="authority-transaction",
                contract=contract,
                execution_id=execution_id,
                facts={
                    "prepare_request_digest": _digest(abort_payload),
                    "abort_request_digest": _digest(abort_payload + abort_token.encode("utf-8")),
                    "ledger_before_digest": ledger_before_abort,
                    "ledger_after_digest": ledger_after_abort,
                    "aborted": True,
                },
                raw_fact_root=raw_fact_root,
            ),
        )
    except (GenerationTerminationError, OSError, ValueError, TypeError):
        pass
    return build_authority_probe_result(
        contract_digest=contract.digest(),
        observed_external_process=steps["probe"]["outcome"] == "pass",
        steps=steps,
        rejection_matrix={},
        contract=contract,
    )


__all__ = [
    "AuthorityDeploymentContract",
    "AuthorityDeploymentError",
    "attach_external_attestation",
    "build_observation_leaf",
    "build_authority_probe_result",
    "evaluate_rejection_matrix",
    "merge_operator_observation",
    "run_authority_deployment_probe",
    "verify_authority_deployment_binding",
    "verify_authority_deployment_evidence",
]
