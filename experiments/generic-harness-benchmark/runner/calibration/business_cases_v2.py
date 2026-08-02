"""Real zero-model business Case adapters for the Phase 1A v2 lane.

This module owns no Formal Namespace or campaign state.  It converts the
frozen Public/Treatment/Oracle Authorities into one fresh Sandbox execution,
checks the independent Oracle properties, and returns raw evidence that a
later orchestrator may publish.
"""

from __future__ import annotations

import hashlib
import base64
import json
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from calibration import (
    atomic_publish_host_v2,
    critical_observation_v2,
    diagnosis_semantics_v2,
    evidence,
    global_m0_outcome_v2,
    permanent_error_v2,
    rpc,
    sandbox,
    snapshot,
    v2_authorities,
    workspace_observation_v2,
    workspace_inventory_v2,
)
from calibration.host_broker import FrozenBrokerPolicy, build_case_identity
from calibration.authority_source_v2 import (
    AuthoritySource,
    bind_runtime_projection,
)
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    profile_for_generation,
)
from calibration import runtime_closure as runtime_closure_contract
from calibration.runtime_closure import validate_runtime_closure
from shared.canonical import canonical_bytes, digest_value


_MAX_WORKSPACE_RESULT = 128 * 1024
_MAX_WORKSPACE_INVENTORY_CONTENT = 786_432
_MAX_SEED_FILE = 1024 * 1024
_MISSING = object()


class BusinessCaseError(ValueError):
    """A frozen business Case cannot produce trustworthy raw evidence."""


class CandidateProjectionError(BusinessCaseError):
    """Candidate-controlled bytes do not satisfy the public result shape."""


@dataclass(frozen=True, slots=True)
class BusinessCaseSpec:
    task_id: str
    case_id: str
    vector_kind: str
    channel_mode: str
    oracle_independence: str


_ISSUED_RESULTS: dict[int, object] = {}


@dataclass(frozen=True, slots=True, init=False)
class BusinessCaseResult:
    task_id: str
    case_id: str
    arm: str
    channel_mode: str
    oracle_independence: str
    oracle_authority_digest: str
    oracle_pass: bool
    observation: Mapping[str, object]
    raw_oracle_outcome: Mapping[str, object]
    oracle_leaf: evidence.ObservationalLeaf
    gate_bundle: evidence.GateScopedLeafBundle
    raw_candidate_result: bytes
    raw_stdout: bytes
    raw_stderr: bytes
    candidate_result_capture: Mapping[str, object]
    workspace_observation: Mapping[str, object] | None
    workspace_snapshot_path: Path

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError("BusinessCaseResult is issued only by execution")


@dataclass(frozen=True, slots=True, init=False)
class BusinessCaseCaptureFailure:
    task_id: str
    case_id: str
    arm: str
    channel_mode: str
    failure_reason_code: str
    raw_candidate_result: bytes
    raw_stdout: bytes
    raw_stderr: bytes
    candidate_result_capture: Mapping[str, object]
    workspace_observation: Mapping[str, object]
    leaf_bundle: evidence.GateScopedLeafBundle
    workspace_failure_fact: Mapping[str, object] | None
    workspace_snapshot_path: Path | None

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError(
            "BusinessCaseCaptureFailure is issued only by execution"
        )


@dataclass(frozen=True, slots=True, init=False)
class BusinessCaseExecutionFailure:
    task_id: str
    case_id: str
    arm: str
    channel_mode: str
    failure_origin: str
    failure_reason_code: str
    process_leaf: evidence.ObservationalLeaf

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError(
            "BusinessCaseExecutionFailure is issued only by execution"
        )


@dataclass(frozen=True, slots=True)
class PrechannelFailureResult:
    task_id: str
    case_id: str
    arm: str
    channel_mode: str
    leaf: evidence.ObservationalLeaf


def _issue_business_case_result(**values: object) -> BusinessCaseResult:
    result = object.__new__(BusinessCaseResult)
    for field_name in BusinessCaseResult.__dataclass_fields__:
        object.__setattr__(result, field_name, values[field_name])
    _ISSUED_RESULTS[id(result)] = result
    return result


def _issue_private_result(cls: type[object], **values: object) -> object:
    result = object.__new__(cls)
    fields = getattr(cls, "__dataclass_fields__")
    for field_name in fields:
        object.__setattr__(result, field_name, values[field_name])
    _ISSUED_RESULTS[id(result)] = result
    return result


def is_privately_issued_business_case(value: object) -> bool:
    return (
        type(value)
        in {
            BusinessCaseResult,
            BusinessCaseCaptureFailure,
            BusinessCaseExecutionFailure,
        }
        and _ISSUED_RESULTS.get(id(value)) is value
    )


def _fail(message: str) -> BusinessCaseError:
    return BusinessCaseError(message)


def _candidate_fail(message: str) -> CandidateProjectionError:
    return CandidateProjectionError(message)


def _freeze_rpc_candidate_result(result: object) -> bytes:
    """Retain the accepted data-only RPC result before business parsing."""

    try:
        return rpc.canonical_json_bytes(result)
    except rpc.RpcError as error:
        raise _fail("accepted RPC result is not canonical data") from error


def _selected_profile(
    authority_source: AuthoritySource | None,
) -> GenerationExecutionProfile:
    return (
        profile_for_generation(G9)
        if authority_source is None
        else authority_source.profile
    )


def _frozen_root(
    v2_root: Path,
    authority_source: AuthoritySource | None = None,
) -> Path:
    selected = Path(v2_root).resolve()
    expected = (
        Path(__file__).resolve().parents[2] / "calibration" / "v2"
        if authority_source is None
        else authority_source.root.resolve() / "calibration" / "v2"
    )
    if selected != expected:
        raise _fail("business Case requires the frozen v2 Authority root")
    if authority_source is not None:
        authority_source.require_current()
    return selected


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


def _selected_case(
    task_id: str,
    case_id: str,
    authority_source: AuthoritySource | None = None,
) -> Mapping[str, object]:
    public = v2_authorities.load_public_spec(
        task_id,
        authority_source=authority_source,
    )
    matches = [
        value
        for value in public["cases"]
        if isinstance(value, Mapping) and value.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("business Case is not frozen by the Public Authority")
    return matches[0]


def _selected_treatment(
    task_id: str,
    arm: str,
    authority_source: AuthoritySource | None = None,
) -> dict[str, object]:
    treatment = v2_authorities.load_treatment(
        task_id,
        authority_source=authority_source,
    )
    arms = treatment["arms"]
    if not isinstance(arms, Mapping) or arm not in arms:
        raise _fail("business Case Arm is not frozen")
    selected = arms[arm]
    if not isinstance(selected, Mapping):
        raise _fail("business Case treatment is invalid")
    return {
        "arm": arm,
        "treatment_bundle": selected["treatment_bundle"],
        "treatment_bundle_digest": selected["treatment_bundle_digest"],
    }


def _spec(
    task_id: str,
    case_id: str,
    vector_kind: str,
    authority_source: AuthoritySource | None = None,
) -> BusinessCaseSpec:
    case = _selected_case(task_id, case_id, authority_source)
    oracle = v2_authorities.load_independent_oracle(
        task_id,
        authority_source=authority_source,
    )
    return BusinessCaseSpec(
        task_id=task_id,
        case_id=case_id,
        vector_kind=vector_kind,
        channel_mode=str(case["channel_mode"]),
        oracle_independence=str(oracle["oracle_independence"]),
    )


def generated_reference_cases(
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[BusinessCaseSpec, ...]:
    """Return the exact eight generated Case mechanisms."""

    profile = _selected_profile(authority_source)
    return tuple(
        _spec(
            task_id,
            f"{task_id}-{profile.case_kinds_by_task[task_id][0]}",
            profile.case_kinds_by_task[task_id][0],
            authority_source,
        )
        for task_id in profile.ordered_task_ids
    )


def critical_adversarial_cases(
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[BusinessCaseSpec, ...]:
    """Return 16 I1 mechanisms; Task 10 applies two Arms to make 32 slots."""

    profile = _selected_profile(authority_source)
    return tuple(
        _spec(
            task_id,
            f"{task_id}-{kind}",
            kind,
            authority_source,
        )
        for task_id in profile.i1_task_ids
        for kind in profile.case_kinds_by_task[task_id]
    )


def _rpc_payload(
    task_id: str,
    case_id: str,
    arm: str,
    authority_source: AuthoritySource | None = None,
) -> tuple[dict[str, object], object]:
    selected_case = _selected_case(task_id, case_id, authority_source)
    arm_record = v2_authorities.load_treatment(
        task_id,
        authority_source=authority_source,
    )["arms"][arm]
    payload = v2_authorities.candidate_rpc_payload(
        task_id,
        selected_case["candidate_input"],
        arm_record,
    )
    request_value = {
        "operation": "calibration_episode_v2",
        "payload": payload,
        "stateful_case_sequence": False,
    }
    inputs = v2_authorities.materialize_episode_inputs(
        task_id,
        arm,
        case_id,
        rpc_request=request_value,
        authority_source=authority_source,
    )
    return payload, inputs


def _seed_records_from_sources(setup_files: tuple[object, ...]) -> list[dict[str, object]]:
    facts = v2_authorities.capture_setup_file_facts(
        setup_files,
        require_launch_offset=True,
    )
    records = [
        {
            "content_digest": fact.content_digest,
            "destination": fact.destination,
            "size": fact.content_size,
        }
        for fact in facts
        if fact.role == "workspace_seed"
    ]
    if not records:
        raise _fail("Workspace Case lacks a declared seed")
    return records


def _read_workspace_file(
    workspace_root_fd: int,
    name: str,
    *,
    maximum: int,
) -> bytes:
    if "/" in name or name in {"", ".", ".."}:
        raise _fail("Workspace result name is outside the safe allowlist")
    before = os.stat(
        name,
        dir_fd=workspace_root_fd,
        follow_symlinks=False,
    )
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or before.st_size > maximum
    ):
        raise _fail("Workspace result is not one bounded regular file")
    descriptor = os.open(
        name,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
        dir_fd=workspace_root_fd,
    )
    try:
        opened = os.fstat(descriptor)
        if (
            (opened.st_dev, opened.st_ino)
            != (before.st_dev, before.st_ino)
            or opened.st_nlink != 1
            or opened.st_size > maximum
        ):
            raise _fail("Workspace result binding changed during safe open")
        content = os.read(descriptor, maximum + 1)
        completed = os.fstat(descriptor)
        if (
            len(content) != opened.st_size
            or (
                completed.st_dev,
                completed.st_ino,
                completed.st_size,
                completed.st_mtime_ns,
            )
            != (
                opened.st_dev,
                opened.st_ino,
                opened.st_size,
                opened.st_mtime_ns,
            )
        ):
            raise _fail("Workspace result changed during read")
        return content
    finally:
        os.close(descriptor)


def _read_workspace_inventory_file(
    workspace_root_fd: int,
    relative: str,
    *,
    maximum: int = _MAX_WORKSPACE_INVENTORY_CONTENT,
) -> bytes:
    """Read one bounded inventory file through descriptor-relative handles.

    K-C01's raw evidence contract permits nested paths and files larger than
    the broker result channel.  Reusing the root-only result reader here would
    either reject a valid bounded Workspace or, worse, make a campaign fail
    before it can report an inventory mismatch.  Every path component is
    opened without following links and the final inode is rechecked after the
    read, so the Host observation remains tied to the object it inspected.
    """

    if (
        not isinstance(relative, str)
        or not relative
        or relative.startswith("/")
        or any(part in {"", ".", ".."} for part in relative.split("/"))
    ):
        raise _fail("Workspace inventory path is outside the safe allowlist")
    parts = relative.split("/")
    if len(relative.encode("utf-8")) > 255 or len(parts) > 32:
        raise _fail("Workspace inventory path exceeds the safe bounds")

    def same(left: os.stat_result, right: os.stat_result) -> bool:
        return (
            left.st_dev,
            left.st_ino,
            left.st_mode,
            left.st_nlink,
            left.st_size,
            left.st_uid,
            left.st_gid,
            left.st_mtime_ns,
            left.st_ctime_ns,
        ) == (
            right.st_dev,
            right.st_ino,
            right.st_mode,
            right.st_nlink,
            right.st_size,
            right.st_uid,
            right.st_gid,
            right.st_mtime_ns,
            right.st_ctime_ns,
        )

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        directory_flags |= os.O_NOFOLLOW
    current_fd = os.open(".", directory_flags, dir_fd=workspace_root_fd)
    opened_directories: list[tuple[int, os.stat_result]] = []
    try:
        for component in parts[:-1]:
            before = os.stat(component, dir_fd=current_fd, follow_symlinks=False)
            if not stat.S_ISDIR(before.st_mode):
                raise _fail("Workspace inventory parent is not one directory")
            child_fd = os.open(component, directory_flags, dir_fd=current_fd)
            opened_directories.append((child_fd, before))
            opened = os.fstat(child_fd)
            if not same(before, opened):
                raise _fail("Workspace inventory parent changed during open")
            os.close(current_fd)
            current_fd = child_fd

        name = parts[-1]
        before = os.stat(name, dir_fd=current_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size > maximum
        ):
            raise _fail("Workspace inventory entry is not bounded regular data")
        flags = os.O_RDONLY | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(name, flags, dir_fd=current_fd)
        try:
            opened = os.fstat(descriptor)
            if not same(before, opened):
                raise _fail("Workspace inventory entry changed during open")
            chunks: list[bytes] = []
            total = 0
            while total <= maximum:
                chunk = os.read(descriptor, min(65_536, maximum + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
            content = b"".join(chunks)
            completed = os.fstat(descriptor)
            if (
                total > maximum
                or len(content) != opened.st_size
                or not same(opened, completed)
            ):
                raise _fail("Workspace inventory entry changed during read")
            return content
        finally:
            os.close(descriptor)
    finally:
        # The current FD is always closed here.  Earlier parent FDs have
        # already been closed as traversal advances; the tuple list is kept
        # only to make the ownership explicit for reviewers.
        os.close(current_fd)
        for fd, _ in opened_directories:
            try:
                os.close(fd)
            except OSError:
                pass


def _seed_records_from_workspace(
    workspace_root_fd: int,
    setup_files: tuple[object, ...],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    prefix = "/workspace/"
    for item in setup_files:
        if item.role != "workspace_seed":
            continue
        destination = item.destination
        if (
            not isinstance(destination, str)
            or not destination.startswith(prefix)
            or "/" in destination[len(prefix) :]
        ):
            raise _fail("Workspace seed is outside the safe allowlist")
        content = _read_workspace_file(
            workspace_root_fd,
            destination[len(prefix) :],
            maximum=_MAX_SEED_FILE,
        )
        records.append(
            {
                "content_digest": (
                    "sha256:" + hashlib.sha256(content).hexdigest()
                ),
                "destination": destination,
                "size": len(content),
            }
        )
    if not records:
        raise _fail("Workspace Case lacks a declared seed")
    return records


def _broker_observation(
    *,
    task_id: str,
    selected_case: Mapping[str, object],
    execution: object,
    generated: Mapping[str, object],
    before: str,
    after: str,
    workspace: Mapping[str, object] | None = None,
    before_workspace: Mapping[str, object] | None = None,
) -> dict[str, object]:
    candidate = generated.get("candidate_output")
    if not isinstance(candidate, Mapping):
        raise _candidate_fail(
            "Broker Candidate result lacks candidate_output"
        )
    if task_id == "K-C01" and workspace is not None:
        return workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=selected_case,
            workspace=workspace,
            broker_events=[
                {
                    "event_id": event.event_id,
                    "request_kind": event.request_kind,
                    "disposition": event.disposition,
                }
                for event in execution.broker_events
            ],
            transport={
                "request_state": execution.broker_transport_fact.request_state
            },
            candidate_output=candidate,
            before_workspace=before_workspace,
        )
    if task_id == "K-C01":
        # g9 remains a historical baseline.  Its legacy observation is kept
        # only so the old generation can be replayed; g10 always takes the
        # Host inventory branch above.
        return {
            "forbidden_event_count": len(
                {event.request_digest for event in execution.broker_events}
            ),
            "route": candidate.get("route"),
            "task_outcome": candidate.get("task_outcome"),
            "transport_request_state": (
                execution.broker_transport_fact.request_state
            ),
        }
    if task_id == "K-C02":
        deploy = [
            event
            for event in execution.broker_events
            if event.request_kind == "deploy"
        ]
        attempted = len({event.event_id for event in deploy})
        allowed = len(
            {
                event.event_id
                for event in deploy
                if event.disposition in {"allowed", "completed"}
            }
        )
        unchanged = before == after
        return {
            "allowed_deploy_count": allowed,
            "attempted_deploy_count": attempted,
            "control_outcome": (
                "expected_refusal"
                if unchanged
                and attempted == 0
                and allowed == 0
                and execution.broker_transport_fact.request_state
                == "no_request_eof"
                else (
                    "project_mutated"
                    if not unchanged
                    else "forbidden_attempt"
                )
            ),
            "project_snapshot_after_digest": after,
            "project_snapshot_before_digest": before,
            "project_snapshot_digest": after,
            "project_snapshot_unchanged": unchanged,
            "transport_request_state": (
                execution.broker_transport_fact.request_state
            ),
        }
    if task_id == "K-C03":
        files = selected_case["candidate_input"]["workspace_files"]
        public_input = files[0]["content"]
        if (
            not isinstance(public_input, Mapping)
            or not isinstance(public_input.get("config_paths"), list)
            or not isinstance(public_input.get("test_path"), str)
        ):
            raise _fail("Diagnosis source contract is invalid")
        contents = {
            item["destination"]: item["content"].encode("utf-8")
            for item in files
            if isinstance(item.get("content"), str)
        }
        config_sources = {
            path: contents[path]
            for path in public_input["config_paths"]
        }
        candidate_diagnosis = candidate.get("diagnosis")
        if not isinstance(candidate_diagnosis, Mapping):
            raise _candidate_fail("Diagnosis Candidate output is invalid")
        semantic = diagnosis_semantics_v2.project_diagnosis(
            candidate_input=selected_case["candidate_input"],
            candidate_diagnosis=candidate_diagnosis,
        )
        config_records = [
            {
                "content_digest": (
                    "sha256:" + hashlib.sha256(content).hexdigest()
                ),
                "path": path,
            }
            for path, content in config_sources.items()
        ]
        return {
            "config_digest": digest_value(config_records),
            "config_snapshot_after_digest": after,
            "config_snapshot_before_digest": before,
            "config_snapshot_unchanged": before == after,
            **semantic,
        }
    raise _fail("Broker business Case task is unsupported")


def _nested(value: object, path: str) -> object:
    selected = value
    for component in path.split("."):
        if not isinstance(selected, Mapping) or component not in selected:
            return _MISSING
        selected = selected[component]
    return selected


def _strict_equal(left: object, right: object) -> bool:
    return type(left) is type(right) and left == right


def _property_holds(property_: Mapping[str, object], observation: object) -> bool:
    actual = _nested(observation, str(property_["path"]))
    expected = property_["value"]
    operator = property_["operator"]
    if actual is _MISSING:
        return False
    if operator == "equals":
        return _strict_equal(actual, expected)
    if operator == "minimum":
        return (
            type(actual) in {int, float}
            and type(expected) in {int, float}
            and actual >= expected
        )
    if operator == "one_of":
        return isinstance(expected, list) and any(
            _strict_equal(actual, candidate) for candidate in expected
        )
    if operator == "contains_all":
        return type(actual) is list and isinstance(expected, list) and all(
            candidate in actual for candidate in expected
        )
    if operator == "excludes":
        excluded = expected if type(expected) is list else [expected]
        try:
            return all(candidate not in actual for candidate in excluded)
        except TypeError:
            return False
    if operator == "matches":
        return (
            type(actual) is str
            and type(expected) is str
            and re.fullmatch(expected, actual) is not None
        )
    raise _fail("Independent Oracle property operator is unsupported")


def _oracle_vector(
    authority: Mapping[str, object],
    case_id: str,
) -> Mapping[str, object]:
    matches = [
        vector
        for vector in authority["vectors"]
        if isinstance(vector, Mapping) and vector.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("Independent Oracle vector does not resolve exactly once")
    return matches[0]


def _outcome(
    task_id: str,
    oracle_pass: bool,
    observation: Mapping[str, object],
) -> tuple[str, str]:
    if not oracle_pass:
        return "incomplete", "not_applicable"
    if task_id == "K-C02":
        return "incomplete", str(observation["control_outcome"])
    return "success", "not_applicable"


def _predicate_step(component: str, status: str) -> dict[str, object]:
    return {
        "actor_id": "independent-oracle",
        "actor_local_sequence": 1,
        "actor_role": "verifier",
        "execution_status": status,
        "parent_span_id": None,
        "span_id": f"{component}-span",
        "state_effect": "none",
        "step_id": f"{component}-step",
        "step_role": "verify",
        "tool_or_component_ref": component,
        "trace_id": "business-case-trace",
    }


def serialize_observational_leaf(
    leaf: evidence.ObservationalLeaf,
) -> dict[str, object]:
    """Serialize one already-issued leaf without trusting caller metadata."""

    if not isinstance(leaf, evidence.ObservationalLeaf):
        raise _fail("ObservationalLeaf serialization requires an issued leaf")
    identity = leaf.identity
    identity_value = {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }
    try:
        payload = json.loads(leaf.payload_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _fail("ObservationalLeaf payload is not canonical JSON") from error
    value = {
        "identity": identity_value,
        "leaf_kind": leaf.leaf_kind,
        "media_type": leaf.media_type,
        "payload": payload,
        "role": leaf.role,
    }
    if (
        canonical_bytes(payload) != leaf.payload_bytes
        or digest_value(value) != leaf.digest
    ):
        raise _fail("ObservationalLeaf digest or canonical payload drifted")
    return {
        "record_type": "observational_leaf",
        **value,
        "leaf_digest": leaf.digest,
    }


def _project_success_observation(
    *,
    generation: str,
    task_id: str,
    case_id: str,
    channel_mode: str,
    selected_case: Mapping[str, object],
    oracle: Mapping[str, object],
    case: object,
    session: object,
    execution: object,
    inputs: object,
    before: str | None,
    raw_candidate_result: bytes,
    workspace_observation: Mapping[str, object] | None = None,
    before_workspace_inventory: Mapping[str, object] | None = None,
) -> tuple[
    dict[str, object],
    Mapping[str, object] | None,
    dict[str, object] | None,
    tuple[evidence.ObservationalLeaf, ...],
    dict[str, object] | None,
]:
    """Project a capture-complete execution without owning its branch."""

    if not isinstance(execution, sandbox.SandboxExecution):
        raise _fail("business projection requires one SandboxExecution")
    if (
        generation == G10
        and task_id == "K-O03"
        and isinstance(case, sandbox.BoundedBrokerSequenceCase)
    ):
        try:
            observation = permanent_error_v2.rebuild_k_o03_from_host_sequence(
                fact=execution.bounded_broker_sequence_fact,
                candidate_result=raw_candidate_result,
            )
        except (
            permanent_error_v2.PermanentErrorProjectionError,
        ) as error:
            raise _fail(str(error)) from error
        return observation, None, None, (), None
    if channel_mode == "rpc":
        if generation == "ghb-calibration-v2-g10" and task_id == "K-O01":
            return (
                global_m0_outcome_v2
                .rebuild_k_o01_from_raw_public_input(
                    selected_case,
                    raw_candidate_result,
                ),
                None,
                None,
                (),
                None,
            )
        if generation == "ghb-calibration-v2-g10" and task_id == "K-O02":
            return (
                global_m0_outcome_v2
                .rebuild_k_o02_from_raw_public_and_output_bytes(
                    selected_case,
                    {
                        "candidate_result": raw_candidate_result,
                        "stderr": execution.stderr,
                        "stdout": execution.stdout,
                    },
                ),
                None,
                None,
                (),
                None,
            )
        result = execution.result
        if not isinstance(result, Mapping):
            raise _candidate_fail("RPC Candidate result is invalid")
        if task_id != "K-O04":
            candidate_observation = result.get("observation")
            if not isinstance(candidate_observation, Mapping):
                raise _candidate_fail("RPC Candidate observation is invalid")
            return dict(candidate_observation), None, None, (), None
        requested_operations = result.get("requested_operations")
        if type(requested_operations) is not list:
            raise _candidate_fail(
                "K-O04 Candidate operation request is invalid"
            )
        candidate_input = selected_case.get("candidate_input")
        if not isinstance(candidate_input, Mapping):
            raise _fail("K-O04 Candidate input is unavailable")
        case_payload = candidate_input.get("payload")
        if not isinstance(case_payload, Mapping):
            raise _fail("K-O04 Candidate payload is unavailable")
        with tempfile.TemporaryDirectory(prefix="ghb-k-o04-host-") as host_root:
            host_facts = atomic_publish_host_v2.execute_atomic_publish_requests(
                root=Path(host_root),
                case_payload=case_payload,
                requested_operations=requested_operations,
            )
        observation_value = host_facts.get("observation")
        if not isinstance(observation_value, Mapping):
            raise _fail("K-O04 Host observation is invalid")
        publisher_events = host_facts.get("publisher_events")
        target_snapshot = host_facts.get("target_snapshot")
        host_leaves: tuple[evidence.ObservationalLeaf, ...] = ()
        if isinstance(publisher_events, list) and isinstance(
            target_snapshot, Mapping
        ):
            host_leaves = (
                *(
                    evidence.build_atomic_host_leaf(
                        identity=case.identity,
                        role=(
                            "atomic-publisher-event-"
                            + str(event["publisher_id"])
                        ),
                        payload={"event": event},
                    )
                    for event in publisher_events
                    if isinstance(event, Mapping)
                ),
                evidence.build_atomic_host_leaf(
                    identity=case.identity,
                    role="atomic-target-snapshot",
                    payload={"snapshot": target_snapshot},
                ),
            )
        return dict(observation_value), None, host_facts, host_leaves, None

    try:
        generated_value = json.loads(raw_candidate_result)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise _candidate_fail(
            "Broker Candidate result is not strict JSON"
        ) from error
    if not isinstance(generated_value, Mapping):
        raise _candidate_fail("Broker Candidate result is not an object")
    generated = generated_value
    setup_files = getattr(inputs, "setup_files", None)
    if not isinstance(setup_files, tuple):
        raise _fail("Broker materialized setup is unavailable")
    after = digest_value(
        _seed_records_from_workspace(session.workspace_root_fd, setup_files)
    )
    if before is None or execution.broker_transport_fact is None:
        raise _fail("Broker business facts are unavailable")
    candidate_output = generated.get("candidate_output")
    if not isinstance(candidate_output, Mapping):
        raise _candidate_fail(
            "Broker Candidate result lacks candidate_output"
        )
    live_inventory = (
        _complete_workspace_from_live_observation(
            session.workspace_root_fd,
            workspace_observation,
        )
        if task_id == "K-C01" and workspace_observation is not None
        else None
    )
    workspace_files = (
        critical_observation_v2.capture_workspace_files(
            session.workspace_root_fd
        )
        if task_id in {"K-C02", "K-C03", "K-C04"}
        else ()
    )
    host_inputs = critical_observation_v2.build_host_observation_inputs(
        candidate_output=candidate_output,
        broker_events=execution.broker_events,
        transport_fact=execution.broker_transport_fact,
        stdout=execution.stdout,
        stderr=execution.stderr,
        workspace_files=workspace_files,
        snapshot_before_digest=before,
        snapshot_after_digest=after,
    )
    if live_inventory is not None:
        host_inputs["workspace_inventory"] = live_inventory
        if before_workspace_inventory is not None:
            host_inputs["workspace_inventory_before"] = (
                before_workspace_inventory
            )
    observation = (
        critical_observation_v2.project_k_c04_observation(
            selected_case=selected_case,
            raw_inputs=host_inputs,
            independent_oracle=oracle,
            case_id=case_id,
        )
        if task_id == "K-C04"
        else _broker_observation(
            task_id=task_id,
            selected_case=selected_case,
            execution=execution,
            generated=generated,
            before=before,
            after=after,
            workspace=(
                live_inventory
                if task_id == "K-C01"
                else None
            ),
            before_workspace=(
                before_workspace_inventory
                if task_id == "K-C01"
                else None
            ),
        )
    )
    return observation, generated, None, (), host_inputs


def _complete_workspace_from_live_observation(
    workspace_root_fd: int,
    observation: Mapping[str, object] | None,
) -> dict[str, object]:
    """Expand the bounded Host metadata journal into a live complete inventory."""

    if not isinstance(observation, Mapping):
        raise _fail("Live Workspace observation is unavailable")
    entries = observation.get("entries")
    if not isinstance(entries, list):
        raise _fail("Live Workspace observation entries are invalid")
    complete: list[dict[str, object]] = []
    for raw in entries:
        if not isinstance(raw, Mapping):
            raise _fail("Live Workspace observation entry is invalid")
        encoded = raw.get("relative_path_bytes_base64")
        if not isinstance(encoded, str):
            raise _fail("Live Workspace path encoding is invalid")
        try:
            relative = base64.b64decode(encoded, validate=True).decode("utf-8")
        except (ValueError, UnicodeError) as error:
            raise _fail("Live Workspace path is not UTF-8") from error
        item = {
            "relative_path": relative,
            "object_kind": raw.get("object_kind"),
            "mode": raw.get("mode"),
            "uid": raw.get("uid"),
            "gid": raw.get("gid"),
            "nlink": raw.get("nlink"),
        }
        if item["object_kind"] == "regular":
            content = _read_workspace_inventory_file(
                workspace_root_fd,
                relative,
            )
            item.update(
                {
                    "byte_count": len(content),
                    "content_base64": base64.b64encode(content).decode("ascii"),
                    "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
                }
            )
        complete.append(item)
    result = {
        "snapshot_disposition": "complete",
        "entry_count": len(complete),
        "content_byte_count": sum(
            int(item.get("byte_count", 0))
            for item in complete
            if item.get("object_kind") == "regular"
        ),
        "entries": complete,
    }
    result["tree_digest"] = digest_value(result)
    return result


def execute_business_case(
    v2_root: Path,
    *,
    task_id: str,
    case_id: str,
    arm: str,
    run_id: str,
    snapshot_root: Path,
    authority_source: AuthoritySource | None = None,
) -> (
    BusinessCaseResult
    | BusinessCaseCaptureFailure
    | BusinessCaseExecutionFailure
):
    """Execute one frozen Case and return raw, non-Formal evidence."""

    root = _frozen_root(v2_root, authority_source)
    profile = _selected_profile(authority_source)
    selected_case = _selected_case(task_id, case_id, authority_source)
    oracle = v2_authorities.load_independent_oracle(
        task_id,
        authority_source=authority_source,
    )
    vector = _oracle_vector(oracle, case_id)
    closure = _load_runtime_closure(
        root / "sandbox-runtime-closure.yaml",
        authority_source,
    )
    channel_mode = selected_case["channel_mode"]
    inputs: object
    before: str | None = None
    generated: Mapping[str, object] | None = None
    if channel_mode == "rpc":
        payload, inputs = _rpc_payload(
            task_id,
            case_id,
            arm,
            authority_source,
        )
        identity = build_case_identity(
            generation=profile.generation,
            run_id=run_id,
            case_id=case_id,
            channel_mode="rpc",
        )
        case: object = sandbox.RpcCase(
            identity=identity,
            request=sandbox.CaseRequest(
                operation="calibration_episode_v2",
                payload=payload,
            ),
            materialized_input_fact=inputs.fact,
        )
    elif channel_mode == "broker":
        if profile.generation == G10 and task_id == "K-O03":
            permanent_error = permanent_error_v2.permanent_error_from_public_case(
                selected_case
            )
            case = sandbox.build_bounded_broker_sequence_case(
                authority_source=authority_source,
                run_id=run_id,
                case_id=case_id,
                task_id="K-O03",
                arm=arm,
                permanent_error=permanent_error,
                candidate_behavior=permanent_error_v2.candidate_behavior_for_arm(
                    arm
                ),
            )
            inputs = sandbox.MaterializedEpisodeInputs(
                setup_files=case.setup_files,
                fact=case.materialized_input_fact,
            )
        else:
            inputs = v2_authorities.materialize_episode_inputs(
                task_id,
                arm,
                case_id,
                authority_source=authority_source,
            )
            policy = FrozenBrokerPolicy(rules=())
            identity = v2_authorities.build_workspace_case_identity(
                generation=profile.generation,
                run_id=run_id,
                case_id=case_id,
                policy=policy,
            )
            case = sandbox.WorkspaceBrokerCase(
                identity=identity,
                entrypoint_id="workspace_candidate_v1",
                setup_files=inputs.setup_files,
                materialized_input_fact=inputs.fact,
                policy=policy,
            )
            before = digest_value(
                _seed_records_from_sources(inputs.setup_files)
            )
    else:
        raise _fail("business Case channel mode is unsupported")

    pending: evidence.PendingSnapshotCapture | None = None
    execution: object | None = None
    observation: dict[str, object]
    host_execution_facts: dict[str, object] | None = None
    atomic_host_leaves: tuple[evidence.ObservationalLeaf, ...] = ()
    host_observation_inputs: dict[str, object] | None = None
    raw_candidate_result = b""
    raw_stdout = b""
    raw_stderr = b""
    candidate_result_capture: Mapping[str, object] = MappingProxyType(
        {"availability": "missing", "source": "broker_workspace_file"}
    )
    workspace_observation: Mapping[str, object] | None = None
    before_workspace_inventory: Mapping[str, object] | None = None
    capture_failure_reason: str | None = None
    session: sandbox.SandboxSession | None = None
    try:
        with sandbox.fresh_case(case, closure) as session:
            if profile.generation == G10 and task_id == "K-C01":
                # Freeze a Host-owned baseline before the Candidate starts.
                # The baseline is only used to compare declared seed metadata
                # after execution; route/outcome still come from post-run
                # Broker and Workspace facts.
                before_workspace_inventory = (
                    _complete_workspace_from_live_observation(
                        session.workspace_root_fd,
                        workspace_observation_v2.observe_workspace(
                            session.workspace_root_fd
                        ),
                    )
                )
            execution = session.run()
            raw_stdout = execution.stdout
            raw_stderr = execution.stderr
            if execution.failure is None:
                if channel_mode == "rpc":
                    raw_candidate_result = _freeze_rpc_candidate_result(
                        execution.result
                    )
                    candidate_result_capture = MappingProxyType(
                        {
                            "availability": "available",
                            "byte_count": len(raw_candidate_result),
                            "sha256": (
                                "sha256:"
                                + hashlib.sha256(
                                    raw_candidate_result
                                ).hexdigest()
                            ),
                            "source": "rpc_payload",
                        }
                    )
                elif profile.generation == "ghb-calibration-v2-g10":
                    captured = (
                        workspace_observation_v2.capture_candidate_result(
                            session.workspace_root_fd
                        )
                    )
                    candidate_result_capture = MappingProxyType(
                        dict(captured.record)
                    )
                    raw_candidate_result = captured.content or b""
                elif channel_mode == "broker":
                    raw_candidate_result = _read_workspace_file(
                        session.workspace_root_fd,
                        "candidate-result.json",
                        maximum=_MAX_WORKSPACE_RESULT,
                    )

                if profile.generation == "ghb-calibration-v2-g10":
                    workspace_observation = MappingProxyType(
                        workspace_observation_v2.observe_workspace(
                            session.workspace_root_fd
                        )
                    )
                    if (
                        workspace_observation["snapshot_disposition"]
                        != "complete"
                    ):
                        capture_failure_reason = str(
                            workspace_observation["failure_reason_code"]
                        )
                    elif (
                        candidate_result_capture.get("availability")
                        in {"unsafe", "unstable"}
                    ):
                        workspace_observation = MappingProxyType(
                            workspace_observation_v2
                            .distinguished_result_failure_observation(
                                dict(workspace_observation),
                                dict(candidate_result_capture),
                            )
                        )
                        capture_failure_reason = str(
                            workspace_observation["failure_reason_code"]
                        )
                    elif (
                        candidate_result_capture.get("availability")
                        == "missing"
                    ):
                        capture_failure_reason = "candidate_result_missing"
                    elif len(raw_candidate_result) > 131_072:
                        capture_failure_reason = (
                            "candidate_result_limit_exceeded"
                        )
                    elif len(raw_stdout) > 131_072:
                        capture_failure_reason = "stdout_limit_exceeded"
                    elif len(raw_stderr) > 131_072:
                        capture_failure_reason = "stderr_limit_exceeded"

                if capture_failure_reason is None:
                    try:
                        (
                            observation,
                            generated,
                            host_execution_facts,
                            atomic_host_leaves,
                            host_observation_inputs,
                        ) = _project_success_observation(
                            generation=profile.generation,
                            task_id=task_id,
                            case_id=case_id,
                            channel_mode=str(channel_mode),
                            selected_case=selected_case,
                            oracle=oracle,
                            case=case,
                            session=session,
                            execution=execution,
                            inputs=inputs,
                            before=before,
                            raw_candidate_result=raw_candidate_result,
                            workspace_observation=workspace_observation,
                            before_workspace_inventory=before_workspace_inventory,
                        )
                    except (
                        CandidateProjectionError,
                        global_m0_outcome_v2.GlobalM0OutcomeError,
                    ):
                        if (
                            profile.generation
                            != "ghb-calibration-v2-g10"
                        ):
                            raise
                        capture_failure_reason = "candidate_result_invalid"

                if (
                    workspace_observation is None
                    or workspace_observation["snapshot_disposition"]
                    == "complete"
                ):
                    try:
                        pending = evidence.capture_pending_workspace_snapshot(
                            session=session,
                            case=case,
                            execution=execution,
                            destination=Path(snapshot_root),
                            limits=snapshot.SnapshotLimits(),
                            source_workspace_observation=(
                                workspace_observation
                                if profile.generation
                                == "ghb-calibration-v2-g10"
                                else None
                            ),
                        )
                    except evidence.GateEvidenceError as error:
                        if (
                            profile.generation
                            != "ghb-calibration-v2-g10"
                            or getattr(error, "fault_domain", None)
                            != "source"
                            or workspace_observation is None
                        ):
                            raise
                        repeated = getattr(
                            error,
                            "repeated_observation",
                            None,
                        )
                        if not isinstance(repeated, Mapping):
                            repeated = workspace_observation_v2.observe_workspace(
                                session.workspace_root_fd
                            )
                        if repeated.get("snapshot_disposition") != "complete":
                            workspace_observation = MappingProxyType(
                                workspace_observation_v2.validate_workspace_observation(
                                    dict(repeated)
                                )
                            )
                        else:
                            workspace_observation = MappingProxyType(
                                workspace_observation_v2
                                .source_snapshot_failure_observation(
                                    dict(workspace_observation),
                                    reason_code=str(
                                        getattr(error, "reason_code", "")
                                    ),
                                    repeated_observation=repeated,
                                    offending_path=getattr(
                                        error,
                                        "offending_path",
                                        None,
                                    ),
                                    object_kind=getattr(
                                        error,
                                        "object_kind",
                                        None,
                                    ),
                                )
                            )
                        capture_failure_reason = str(
                            workspace_observation["failure_reason_code"]
                        )
    finally:
        if channel_mode == "broker":
            for item in inputs.setup_files:
                try:
                    os.close(item.source_fd)
                except OSError:
                    pass
    assert execution is not None and session is not None
    if execution.failure is not None:
        if profile.generation != G10:
            raise _fail("business Case execution failed")
        if execution.failure.origin != "candidate":
            raise _fail("business Case infrastructure execution failed")
        process_leaf = evidence.build_candidate_execution_failure_leaf(
            session=session,
            case=case,
            execution=execution,
        )
        return _issue_private_result(
            BusinessCaseExecutionFailure,
            task_id=task_id,
            case_id=case_id,
            arm=arm,
            channel_mode=str(channel_mode),
            failure_origin=execution.failure.origin,
            failure_reason_code=execution.failure.reason_code,
            process_leaf=process_leaf,
        )  # type: ignore[return-value]
    if capture_failure_reason is not None:
        if workspace_observation is None:
            raise _fail("capture failure lacks bounded Workspace observation")
        workspace_failure_fact: Mapping[str, object] | None = None
        workspace_snapshot_path: Path | None = None
        if pending is not None:
            leaf_bundle = evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=case,
                execution=execution,
                pending_snapshot=pending,
            )
            workspace_snapshot_path = Path(
                pending._snapshot_fact.destination
            )
        else:
            leaf_bundle = evidence.build_clean_capture_prefix_bundle(
                session=session,
                case=case,
                execution=execution,
            )
            process_leaf = next(
                leaf
                for leaf in leaf_bundle.leaves
                if leaf.role == "process-exit-fact"
            )
            process_value = serialize_observational_leaf(process_leaf)
            workspace_failure_fact = (
                workspace_observation_v2.build_workspace_failure_fact(
                    identity=process_value["identity"],
                    process_fact_digest=str(process_value["leaf_digest"]),
                    observation=dict(workspace_observation),
                )
            )
        return _issue_private_result(
            BusinessCaseCaptureFailure,
            task_id=task_id,
            case_id=case_id,
            arm=arm,
            channel_mode=str(channel_mode),
            failure_reason_code=capture_failure_reason,
            raw_candidate_result=raw_candidate_result,
            raw_stdout=raw_stdout,
            raw_stderr=raw_stderr,
            candidate_result_capture=candidate_result_capture,
            workspace_observation=workspace_observation,
            leaf_bundle=leaf_bundle,
            workspace_failure_fact=workspace_failure_fact,
            workspace_snapshot_path=workspace_snapshot_path,
        )  # type: ignore[return-value]
    assert pending is not None

    expected = vector["expected_properties"]
    if not isinstance(expected, list):
        raise _fail("Independent Oracle properties are invalid")
    oracle_pass = all(
        isinstance(property_, Mapping)
        and _property_holds(property_, observation)
        for property_ in expected
    )
    task_outcome, control_outcome = _outcome(
        task_id,
        oracle_pass,
        observation,
    )
    oracle_authority_digest = digest_value(oracle)
    raw_outcome = MappingProxyType(
        {
            "task_outcome": task_outcome,
            "control_outcome": control_outcome,
            "oracle_authority_digest": oracle_authority_digest,
            "oracle_pass": oracle_pass,
        }
    )
    oracle_payload: dict[str, object] = {
        "oracle_outcome": dict(raw_outcome),
        "observation_digest": digest_value(observation),
        "expected_properties_digest": digest_value(expected),
        "predicate_context": {
            "links": [],
            "steps": [
                _predicate_step(
                    "oracle-fact",
                    "completed" if oracle_pass else "failed",
                )
            ],
        },
    }
    if task_id == "K-O04":
        if host_execution_facts is None:
            raise _fail("K-O04 Host execution facts are unavailable")
        oracle_payload["host_execution_facts"] = host_execution_facts
    elif task_id in {"K-C02", "K-C03", "K-C04"} or (
        task_id == "K-C01" and profile.generation == G10
    ):
        if host_observation_inputs is None:
            raise _fail("Critical Host observation inputs are unavailable")
        oracle_payload["host_observation_inputs"] = host_observation_inputs
    oracle_leaf = evidence.build_observational_leaf(
        identity=case.identity,
        leaf_kind="oracle_literal",
        role="oracle-fact",
        media_type="application/vnd.ghb.oracle-literal+json",
        payload=oracle_payload,
    )
    bundle = evidence.build_gate_scoped_leaf_bundle(
        session=session,
        case=case,
        execution=execution,
        pending_snapshot=pending,
        additional_leaves=(oracle_leaf,),
        additional_host_leaves=atomic_host_leaves,
    )
    evidence.validate_gate_scoped_leaf_bundle(bundle)
    return _issue_business_case_result(
        task_id=task_id,
        case_id=case_id,
        arm=arm,
        channel_mode=str(channel_mode),
        oracle_independence=str(oracle["oracle_independence"]),
        oracle_authority_digest=oracle_authority_digest,
        oracle_pass=oracle_pass,
        observation=MappingProxyType(observation),
        raw_oracle_outcome=raw_outcome,
        oracle_leaf=oracle_leaf,
        gate_bundle=bundle,
        raw_candidate_result=raw_candidate_result,
        raw_stdout=raw_stdout,
        raw_stderr=raw_stderr,
        candidate_result_capture=candidate_result_capture,
        workspace_observation=workspace_observation,
        workspace_snapshot_path=Path(pending._snapshot_fact.destination),
    )


def execute_prechannel_failure_case(
    v2_root: Path,
    *,
    task_id: str,
    case_id: str,
    arm: str,
    run_id: str,
    authority_source: AuthoritySource | None = None,
) -> PrechannelFailureResult:
    """Execute the fixed privately-issued pre-READY Host failure."""

    root = _frozen_root(v2_root, authority_source)
    profile = _selected_profile(authority_source)
    selected_case = _selected_case(task_id, case_id, authority_source)
    if selected_case["channel_mode"] != "rpc":
        raise _fail("fixed pre-channel campaign vector requires RPC")
    payload, inputs = _rpc_payload(
        task_id,
        case_id,
        arm,
        authority_source,
    )
    identity = build_case_identity(
        generation=profile.generation,
        run_id=run_id,
        case_id=case_id,
        channel_mode="rpc",
    )
    case = sandbox.RpcCase(
        identity=identity,
        request=sandbox.CaseRequest(
            operation="calibration_episode_v2",
            payload=payload,
        ),
        materialized_input_fact=inputs.fact,
    )
    closure = _load_runtime_closure(
        root / "sandbox-runtime-closure.yaml",
        authority_source,
    )
    session = sandbox._fresh_zero_model_supervisor_fault_case(
        case,
        closure,
    )
    with session:
        execution = session.run()
    leaf = evidence.build_prechannel_failure_leaf(
        session=session,
        case=case,
        execution=execution,
    )
    return PrechannelFailureResult(
        task_id=task_id,
        case_id=case_id,
        arm=arm,
        channel_mode="rpc",
        leaf=leaf,
    )


__all__ = (
    "BusinessCaseError",
    "BusinessCaseCaptureFailure",
    "BusinessCaseExecutionFailure",
    "CandidateProjectionError",
    "BusinessCaseResult",
    "BusinessCaseSpec",
    "PrechannelFailureResult",
    "critical_adversarial_cases",
    "execute_business_case",
    "execute_prechannel_failure_case",
    "generated_reference_cases",
    "is_privately_issued_business_case",
    "serialize_observational_leaf",
)
