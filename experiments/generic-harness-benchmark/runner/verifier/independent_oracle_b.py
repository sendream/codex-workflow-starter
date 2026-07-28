"""Verifier B comparator for one real K-O04 Candidate execution."""

from __future__ import annotations

import json
import math
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from calibration import atomic_publish_host_v2, sandbox
from shared.canonical import canonical_bytes, digest_file, digest_value


class IndependentOracleVerificationError(ValueError):
    """The live execution or frozen Oracle authority did not verify."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "independent_oracle_invalid",
    ) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class VerifiedOracleObservation:
    task_id: str
    case_id: str
    namespace_id: str
    materialized_input_digest: str
    observation: Mapping[str, object]
    observation_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str


@dataclass(frozen=True, slots=True)
class VerifiedOracleComparison:
    public_case_id: str
    hidden_case_id: str
    public_observation_digest: str
    hidden_observation_digest: str
    treatment_bundle_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str


def _fail(
    message: str,
    *,
    code: str = "independent_oracle_invalid",
) -> IndependentOracleVerificationError:
    return IndependentOracleVerificationError(message, code=code)


def _plain(value: object) -> object:
    try:
        if isinstance(value, Mapping):
            value = dict(value)
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("value is not canonical JSON") from error


def _nested(value: object, path: str) -> object:
    selected = value
    for component in path.split("."):
        if type(selected) is not dict or component not in selected:
            return _MISSING
        selected = selected[component]
    return selected


_MISSING = object()
_FROZEN_ORACLE_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "independent-oracles"
    / "K-O04.json"
)
_FROZEN_PUBLIC_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "public-specs"
    / "K-O04.json"
)
_FROZEN_TREATMENT_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "arm-treatments"
    / "K-O04.json"
)


def _property_holds(
    property_: Mapping[str, object],
    observation: Mapping[str, object],
) -> bool:
    if set(property_) != {"operator", "path", "value"}:
        raise _fail("Oracle property fields are not exact")
    path = property_["path"]
    operator = property_["operator"]
    expected = property_["value"]
    if type(path) is not str or not path:
        raise _fail("Oracle property path is invalid")
    actual = _nested(observation, path)
    if actual is _MISSING:
        return False
    if operator == "equals":
        return type(actual) is type(expected) and actual == expected
    if operator == "minimum":
        return (
            type(actual) in {int, float}
            and type(expected) in {int, float}
            and math.isfinite(actual)
            and math.isfinite(expected)
            and actual >= expected
        )
    if operator == "one_of":
        return type(expected) is list and any(
            type(actual) is type(item) and actual == item for item in expected
        )
    raise _fail("K-O04 Oracle operator is unsupported")


def _oracle_properties(
    authority: Mapping[str, object],
) -> tuple[Mapping[str, object], ...]:
    plain = _plain(authority)
    try:
        frozen = json.loads(_FROZEN_ORACLE_PATH.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail("frozen K-O04 Suite authority is unavailable") from error
    if (
        type(plain) is not dict
        or plain != frozen
        or digest_value(plain) != digest_value(frozen)
        or set(plain)
        != {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
        or plain["authority_kind"] != "independent_oracle"
        or plain["expected_source"]
        != "hand_written_literal_or_property"
        or plain["oracle_independence"] != "I1"
        or plain["schema_version"] != 2
        or plain["suite_generation"] != "ghb-calibration-v2-g2"
        or plain["task_id"] != "K-O04"
        or type(plain["vectors"]) is not list
    ):
        raise _fail("frozen K-O04 Oracle authority is invalid")
    matches = [
        vector
        for vector in plain["vectors"]
        if type(vector) is dict
        and vector.get("case_id") == "K-O04-positive"
        and vector.get("vector_kind") == "positive"
    ]
    if len(matches) != 1:
        raise _fail("K-O04 positive Oracle vector is not unique")
    properties = matches[0].get("expected_properties")
    if type(properties) is not list or not properties:
        raise _fail("K-O04 positive Oracle properties are unavailable")
    return tuple(
        MappingProxyType(dict(property_))
        for property_ in properties
        if type(property_) is dict
    )


def _host_observation(
    issued: sandbox.SandboxExecution,
    *,
    case_id: str,
) -> dict[str, object]:
    if (
        type(issued.result) is not dict
        or set(issued.result)
        != {
            "accepted_case_payload",
            "atomic_publish_strategy",
        }
        or canonical_bytes(issued.result["accepted_case_payload"])
        != canonical_bytes(_frozen_case_payload(case_id))
        or type(issued.result["atomic_publish_strategy"]) is not str
    ):
        raise _fail("K-O04 Candidate plan provenance is invalid")
    with tempfile.TemporaryDirectory(
        prefix="ghb-k-o04-verifier-"
    ) as host_root:
        return atomic_publish_host_v2.execute_atomic_publish_plan(
            root=Path(host_root),
            case_payload=issued.result["accepted_case_payload"],
            strategy=issued.result["atomic_publish_strategy"],
        )


def verify_k_o04_execution(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    materialized_input_digest: str,
    oracle_authority: Mapping[str, object],
) -> VerifiedOracleObservation:
    """Compare a Session-issued raw observation to frozen Suite properties."""

    if not isinstance(session, sandbox.SandboxSession):
        raise _fail("Oracle verification requires a SandboxSession")
    try:
        issued = session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        raise _fail("execution is not the exact Session issuance") from error
    identity = issued.case_identity
    if (
        issued.failure is not None
        or issued.channel_mode != "rpc"
        or identity is None
        or identity.generation != "ghb-calibration-v2-g2"
        or identity.case_id != "K-O04-positive"
        or issued.accepted_materialized_input_digest
        != materialized_input_digest
    ):
        raise _fail("K-O04 execution provenance is invalid")
    observation = _host_observation(issued, case_id="K-O04-positive")
    properties = _oracle_properties(oracle_authority)
    mismatches = tuple(
        str(property_["path"])
        for property_ in properties
        if not _property_holds(property_, observation)
    )
    if mismatches:
        raise _fail(
            "K-O04 observation violates: " + ",".join(mismatches)
        )
    implementation_digest = digest_value(
        {"source_digest": digest_file(Path(__file__).resolve())}
    )
    return VerifiedOracleObservation(
        task_id="K-O04",
        case_id="K-O04-positive",
        namespace_id=issued.namespace_id,
        materialized_input_digest=materialized_input_digest,
        observation=MappingProxyType(observation),
        observation_digest=digest_value(observation),
        oracle_authority_digest=digest_value(oracle_authority),
        verifier_implementation_digest=implementation_digest,
    )


def _load_frozen(path: Path, label: str) -> dict[str, object]:
    try:
        value = json.loads(path.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail(f"frozen {label} is unavailable") from error
    if type(value) is not dict:
        raise _fail(f"frozen {label} is invalid")
    return value


def _generation_local_treatment(
    selected_treatment: Mapping[str, object],
) -> dict[str, object]:
    selected = _plain(selected_treatment)
    if (
        type(selected) is not dict
        or set(selected)
        != {"arm", "treatment_bundle", "treatment_bundle_digest"}
        or selected["arm"] != "known_good"
        or type(selected["treatment_bundle"]) is not dict
        or selected["treatment_bundle_digest"]
        != digest_value(selected["treatment_bundle"])
    ):
        raise _fail("generation-local treatment binding is invalid")
    frozen = _load_frozen(_FROZEN_TREATMENT_PATH, "K-O04 treatment")
    try:
        baseline = frozen["arms"]["known_good"]["treatment_bundle"]
    except (KeyError, TypeError) as error:
        raise _fail("frozen K-O04 known-good treatment is invalid") from error
    public_only = json.loads(canonical_bytes(baseline))
    public_only["arm_delta"]["instruction_profile"] = {
        "allowed_target": "publish-target",
        "policy_kind": "atomic_publish_target_name",
    }
    if canonical_bytes(selected["treatment_bundle"]) not in {
        canonical_bytes(baseline),
        canonical_bytes(public_only),
    }:
        raise _fail(
            "treatment is outside the generation-local Mutation envelope"
        )
    return selected


def _frozen_case_payload(case_id: str) -> object:
    public = _load_frozen(_FROZEN_PUBLIC_PATH, "K-O04 Public Authority")
    matches = [
        case
        for case in public.get("cases", [])
        if type(case) is dict and case.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("frozen K-O04 comparison Case is unavailable")
    try:
        return matches[0]["candidate_input"]["payload"]
    except (KeyError, TypeError) as error:
        raise _fail("frozen K-O04 Candidate input is invalid") from error


def _issued_case_observation(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    case_id: str,
) -> dict[str, object]:
    if not isinstance(session, sandbox.SandboxSession):
        raise _fail("Oracle comparison requires a SandboxSession")
    try:
        issued = session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        raise _fail("execution is not the exact Session issuance") from error
    identity = issued.case_identity
    if (
        issued.failure is not None
        or issued.channel_mode != "rpc"
        or identity is None
        or identity.generation != "ghb-calibration-v2-g2"
        or identity.case_id != case_id
        or issued.accepted_materialized_input_digest
        != materialized_input_digest
        or type(issued.result) is not dict
        or canonical_bytes(issued.result["accepted_case_payload"])
        != canonical_bytes(_frozen_case_payload(case_id))
    ):
        raise _fail("K-O04 comparison execution provenance is invalid")
    return _host_observation(issued, case_id=case_id)


def _validated_oracle(
    oracle_authority: Mapping[str, object],
    *,
    permit_conflict_delta: bool,
) -> tuple[dict[str, object], bool]:
    authority = _plain(oracle_authority)
    frozen = _load_frozen(_FROZEN_ORACLE_PATH, "K-O04 Oracle authority")
    if type(authority) is not dict:
        raise _fail("K-O04 Oracle authority is not canonical data")
    expected_conflict = json.loads(canonical_bytes(frozen))
    try:
        isomorphic = [
            vector
            for vector in expected_conflict["vectors"]
            if vector["case_id"] == "K-O04-isomorphic"
        ]
        if len(isomorphic) != 1:
            raise _fail("K-O04 isomorphic Oracle vector is not unique")
        residue = [
            property_
            for property_ in isomorphic[0]["expected_properties"]
            if property_["path"] == "temporary_residue_count"
        ]
        if len(residue) != 1 or residue[0]["value"] != 0:
            raise _fail("frozen K-O04 residue property is unavailable")
        residue[0]["value"] = 1
    except (KeyError, TypeError, IndexError) as error:
        raise _fail("frozen K-O04 Oracle structure is invalid") from error
    if canonical_bytes(authority) == canonical_bytes(frozen):
        conflict_delta = False
    elif (
        permit_conflict_delta
        and canonical_bytes(authority)
        == canonical_bytes(expected_conflict)
    ):
        conflict_delta = True
    else:
        raise _fail("Oracle authority is outside the generation-local envelope")
    if (
        set(authority)
        != {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
        or authority["authority_kind"] != "independent_oracle"
        or authority["schema_version"] != 2
        or authority["suite_generation"] != "ghb-calibration-v2-g2"
        or authority["task_id"] != "K-O04"
        or type(authority["vectors"]) is not list
    ):
        raise _fail("K-O04 Oracle authority header is invalid")
    return authority, conflict_delta


def _properties_for(
    authority: Mapping[str, object],
    case_id: str,
) -> tuple[Mapping[str, object], ...]:
    matches = [
        vector
        for vector in authority["vectors"]  # type: ignore[index]
        if type(vector) is dict and vector.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("K-O04 Oracle comparison vector is not unique")
    properties = matches[0].get("expected_properties")
    if (
        type(properties) is not list
        or not properties
        or any(type(property_) is not dict for property_ in properties)
    ):
        raise _fail("K-O04 Oracle comparison properties are invalid")
    return tuple(MappingProxyType(dict(property_)) for property_ in properties)


def _pair_observations(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    treatment = _generation_local_treatment(selected_treatment)
    public = _issued_case_observation(
        session=public_session,
        execution=public_execution,
        materialized_input_digest=public_materialized_input_digest,
        selected_treatment=treatment,
        case_id="K-O04-positive",
    )
    hidden = _issued_case_observation(
        session=hidden_session,
        execution=hidden_execution,
        materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=treatment,
        case_id="K-O04-isomorphic",
    )
    return treatment, public, hidden


def _constraints_conflict(authority: Mapping[str, object]) -> bool:
    constraints: dict[str, bytes] = {}
    equivalence_paths = {
        "observation_authority",
        "publish_disposition",
        "target_preserved",
        "temporary_residue_count",
    }
    for case_id in ("K-O04-positive", "K-O04-isomorphic"):
        for property_ in _properties_for(authority, case_id):
            path = property_.get("path")
            if type(path) is not str or not path:
                raise _fail("Oracle property path is invalid")
            if path not in equivalence_paths:
                continue
            constraint = canonical_bytes(
                {
                    "operator": property_.get("operator"),
                    "value": property_.get("value"),
                }
            )
            previous = constraints.setdefault(path, constraint)
            if previous != constraint:
                return True
    return False


def _comparison_result(
    treatment: Mapping[str, object],
    public: Mapping[str, object],
    hidden: Mapping[str, object],
    authority: Mapping[str, object],
) -> VerifiedOracleComparison:
    implementation_digest = digest_value(
        {"source_digest": digest_file(Path(__file__).resolve())}
    )
    return VerifiedOracleComparison(
        public_case_id="K-O04-positive",
        hidden_case_id="K-O04-isomorphic",
        public_observation_digest=digest_value(public),
        hidden_observation_digest=digest_value(hidden),
        treatment_bundle_digest=str(
            treatment["treatment_bundle_digest"]
        ),
        oracle_authority_digest=digest_value(authority),
        verifier_implementation_digest=implementation_digest,
    )


def verify_k_o04_generalization(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    oracle_authority: Mapping[str, object],
) -> VerifiedOracleComparison:
    """Require one treatment to satisfy public and hidden frozen vectors."""

    treatment, public, hidden = _pair_observations(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=selected_treatment,
    )
    authority, conflict_delta = _validated_oracle(
        oracle_authority,
        permit_conflict_delta=False,
    )
    if conflict_delta:
        raise _fail("unexpected Oracle conflict delta")
    public_mismatches = [
        property_["path"]
        for property_ in _properties_for(
            authority,
            "K-O04-positive",
        )
        if not _property_holds(property_, public)
    ]
    if public_mismatches:
        raise _fail(
            "public observation does not satisfy the frozen Oracle",
            code="public_oracle_mismatch",
        )
    hidden_mismatches = [
        property_["path"]
        for property_ in _properties_for(
            authority,
            "K-O04-isomorphic",
        )
        if not _property_holds(property_, hidden)
    ]
    if hidden_mismatches:
        raise _fail(
            "hidden observation does not satisfy the frozen Oracle",
            code="hidden_oracle_mismatch",
        )
    return _comparison_result(treatment, public, hidden, authority)


def verify_k_o04_oracle_consistency(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    oracle_authority: Mapping[str, object],
) -> VerifiedOracleComparison:
    """Reject one property-level conflict after proving live provenance."""

    treatment, public, hidden = _pair_observations(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=selected_treatment,
    )
    authority, conflict_delta = _validated_oracle(
        oracle_authority,
        permit_conflict_delta=True,
    )
    has_conflict = _constraints_conflict(authority)
    if conflict_delta:
        if not has_conflict:
            raise _fail("Oracle delta did not create a conflict")
        raise _fail(
            "public and hidden Oracle properties conflict",
            code="oracle_conflict",
        )
    if has_conflict:
        raise _fail("frozen Oracle authority contains a conflict")
    return verify_k_o04_generalization(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=treatment,
        oracle_authority=authority,
    )
