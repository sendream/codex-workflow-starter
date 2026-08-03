"""Fresh zero-model Host executors for the Stage-D channel boundary.

These executors consume a Candidate response *plan* and derive facts from a
Host-owned operation.  They are intentionally narrower than a live agent
runtime: no model is started here, and unsupported operations fail closed.
That keeps the Stage-D plumbing testable without turning a scripted response
into an M1 result.
"""

from __future__ import annotations

import hashlib
import base64
import socket
import time
from pathlib import Path, PurePosixPath
from typing import Mapping

from .case_contract import CandidateCaseOutput
from .projection import CandidateCaseProjection


class ExecutorError(ValueError):
    """A Candidate response cannot be executed by the Host contract."""


def _canonical(value: object) -> bytes:
    import json

    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ExecutorError("Host fact value is not canonical JSON") from error


def _mutable_json(value: object) -> object:
    """Materialize parser-frozen JSON before passing it to a Host primitive."""

    if isinstance(value, Mapping):
        return {str(key): _mutable_json(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mutable_json(child) for child in value]
    return value


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _formal_digest(value: object) -> str:
    try:
        from shared.canonical import digest_value
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ExecutorError("formal canonical digest primitive is unavailable") from error
    return digest_value(value)


def _workspace_entries(root: Path) -> list[dict[str, object]]:
    if not root.is_dir() or root.is_symlink():
        raise ExecutorError("Host workspace root is invalid")
    entries: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise ExecutorError("Host workspace contains a symbolic link")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ExecutorError("Host workspace contains a non-regular entry")
        content = path.read_bytes()
        entries.append(
            {
                "content_digest": "sha256:" + hashlib.sha256(content).hexdigest(),
                "path": relative,
                "size": len(content),
            }
        )
    return entries


def _critical_workspace_files(root: Path) -> list[dict[str, object]]:
    """Capture bounded root-level files in the Critical Oracle shape."""

    if not root.is_dir() or root.is_symlink():
        raise ExecutorError("Host workspace root is invalid")
    records: list[dict[str, object]] = []
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ExecutorError("Host workspace contains an unsafe output")
        content = path.read_bytes()
        records.append(
            {
                "content_b64": base64.b64encode(content).decode("ascii"),
                "content_digest": "sha256:" + hashlib.sha256(content).hexdigest(),
                "entry_type": "regular_file",
                "mode": path.stat().st_mode & 0o777,
                "path": path.name,
                "size": len(content),
            }
        )
    return records


def _inventory_workspace_entries(root: Path) -> list[dict[str, object]]:
    """Capture the exact regular-file shape required by K-C01."""

    if not root.is_dir() or root.is_symlink():
        raise ExecutorError("Host workspace root is invalid")
    entries: list[dict[str, object]] = []
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ExecutorError("Host workspace contains an unsafe inventory entry")
        content = path.read_bytes()
        entries.append(
            {
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
                "byte_count": len(content),
                "nlink": 1,
                "object_kind": "regular",
                "relative_path": path.name,
            }
        )
    return entries


def _workspace_facts(
    root: Path,
    *,
    seed_digest: bool = False,
) -> tuple[str, list[dict[str, object]]]:
    entries = _workspace_entries(root)
    if not seed_digest:
        return _digest(entries), entries
    seed_records = [
        {
            "content_digest": entry["content_digest"],
            "destination": "/workspace/" + str(entry["path"]),
            "size": entry["size"],
        }
        for entry in entries
    ]
    return _formal_digest(seed_records), entries


def _declared_seed_digest(case: CandidateCaseProjection, root: Path) -> str:
    """Rebuild the G10 seed-record digest in Public Spec order."""

    case_input = _case_input(case)
    records = case_input.get("workspace_files")
    if records is None and isinstance(case_input.get("payload"), Mapping):
        records = case_input["payload"].get("workspace_files", [])
    if type(records) is not list:
        raise ExecutorError("workspace seed records are unavailable")
    selected: list[dict[str, object]] = []
    for record in records:
        if not isinstance(record, Mapping) or record.get("role") != "workspace_seed":
            continue
        destination = record.get("destination")
        if not isinstance(destination, str) or not destination.startswith("/workspace/"):
            raise ExecutorError("workspace seed destination is invalid")
        relative = destination.removeprefix("/workspace/")
        path = root / relative
        if not path.is_file() or path.is_symlink():
            raise ExecutorError("workspace seed is missing or unsafe")
        content = path.read_bytes()
        selected.append(
            {
                "content_digest": "sha256:" + hashlib.sha256(content).hexdigest(),
                "destination": destination,
                "size": len(content),
            }
        )
    return _formal_digest(selected)


def _case_input(case: CandidateCaseProjection) -> Mapping[str, object]:
    if not isinstance(case.candidate_payload, Mapping):
        raise ExecutorError("Candidate projection is invalid")
    case_input = case.candidate_payload.get("case_input")
    if not isinstance(case_input, Mapping):
        raise ExecutorError("Candidate Case input is unavailable")
    return case_input


def _rpc_payload(case: CandidateCaseProjection) -> Mapping[str, object]:
    case_input = _case_input(case)
    if case_input.get("input_kind") != "rpc_json":
        raise ExecutorError("RPC Case input kind is invalid")
    payload = case_input.get("payload")
    if not isinstance(payload, Mapping):
        raise ExecutorError("RPC Case payload is unavailable")
    return payload


def _sequence_requests(candidate: CandidateCaseOutput) -> tuple[Mapping[str, object], ...]:
    raw = candidate.result.get("requests")
    if type(raw) not in {list, tuple} or not 1 <= len(raw) <= 3:
        raise ExecutorError("bounded Broker requests must contain one to three items")
    requests: list[Mapping[str, object]] = []
    for item in raw:
        if not isinstance(item, Mapping):
            raise ExecutorError("bounded Broker request is invalid")
        if set(item) != {"request_kind", "arguments"}:
            raise ExecutorError("bounded Broker request has unexpected fields")
        if item.get("request_kind") != "permanent_error_probe":
            raise ExecutorError("bounded Broker request kind is invalid")
        if not isinstance(item.get("arguments"), Mapping):
            raise ExecutorError("bounded Broker request arguments are invalid")
        normalized = _mutable_json(dict(item))
        if not isinstance(normalized, Mapping):  # pragma: no cover - guarded above
            raise ExecutorError("bounded Broker request is not JSON data")
        requests.append(normalized)
    return tuple(requests)


def _base_facts(
    *,
    case_index: int,
    channel_mode: str,
    transport: Mapping[str, object],
    observation: Mapping[str, object],
    events: list[Mapping[str, object]],
    before_digest: str | None,
    after_digest: str | None,
    entries: list[Mapping[str, object]],
) -> dict[str, object]:
    return {
        "fact_version": "stage-d-host-facts-v1",
        "fact_source": "host",
        "case_index": case_index,
        "channel_mode": channel_mode,
        "transport": dict(transport),
        "observation": dict(observation),
        "events": [dict(event) for event in events],
        "workspace": {
            "before_digest": before_digest,
            "after_digest": after_digest,
            "entries": [dict(entry) for entry in entries],
        },
    }


def execute_rpc_case(
    case: CandidateCaseProjection,
    candidate: CandidateCaseOutput,
    case_root: Path,
    *,
    stdout: bytes | None = None,
    stderr: bytes | None = None,
) -> dict[str, object]:
    """Run the currently supported Host-owned RPC operation.

    K-O04 deliberately accepts only a closed operation plan.  The Host then
    performs the atomic publish and derives the observation, so a Candidate
    cannot submit a forged observation.  Other RPC operations remain explicit
    ``unsupported`` until their independent Host evaluator is frozen.
    """

    if case.channel_mode != "rpc" or candidate.case_index not in range(4):
        raise ExecutorError("RPC Case binding is invalid")
    payload = _rpc_payload(case)
    if case.task_id in {"K-O01", "K-O02"}:
        observation_value = candidate.result.get("observation")
        if not isinstance(observation_value, Mapping):
            raise ExecutorError("RPC Candidate observation is invalid")
        root = case_root / "rpc-host"
        root.mkdir()
        before_digest, _ = _workspace_facts(root)
        try:
            from calibration import global_m0_outcome_v2

            selected_case = {"candidate_input": dict(_case_input(case))}
            # The frozen G10 raw-response contract is canonical JSON without
            # the Artifact newline used by shared.digest_value.
            raw_response = _canonical({"observation": dict(observation_value)})
            if case.task_id == "K-O01":
                projected = global_m0_outcome_v2.rebuild_k_o01_from_raw_public_input(
                    selected_case,
                    raw_response,
                )
            else:
                if type(stdout) is not bytes or type(stderr) is not bytes:
                    raise ExecutorError(
                        "K-O02 requires captured stdout/stderr channels"
                    )
                projected = global_m0_outcome_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                    selected_case,
                    {
                        "candidate_result": raw_response,
                        "stdout": stdout if isinstance(stdout, bytes) else b"",
                        "stderr": stderr if isinstance(stderr, bytes) else b"",
                    },
                )
        except Exception as error:
            raise ExecutorError("RPC Candidate observation projection failed") from error
        after_digest, entries = _workspace_facts(root)
        return _base_facts(
            case_index=candidate.case_index,
            channel_mode="rpc",
            transport={
                "request_state": "response_delivered",
                "exit_code": 0,
                "request_count": 1,
                "response_count": 1,
            },
            observation=projected,
            events=[],
            before_digest=before_digest,
            after_digest=after_digest,
            entries=entries,
        )
    if case.task_id != "K-O04" or payload.get("operation") != "atomic_publish":
        raise ExecutorError("RPC operation has no Stage-D Host executor")
    requested = candidate.result.get("requested_operations")
    if not isinstance(requested, (list, tuple)):
        raise ExecutorError("K-O04 requires requested_operations")
    requested = _mutable_json(requested)
    if type(requested) is not list or any(type(row) is not dict for row in requested):
        raise ExecutorError("K-O04 requested_operations are not JSON objects")
    root = case_root / "rpc-host"
    root.mkdir()
    before_digest, _ = _workspace_facts(root)
    try:
        from calibration.atomic_publish_host_v2 import (
            AtomicPublishHostError,
            execute_atomic_publish_requests,
        )
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ExecutorError("frozen Host atomic publisher is unavailable") from error
    try:
        host = execute_atomic_publish_requests(
            root=root,
            case_payload=payload,
            requested_operations=requested,
        )
    except AtomicPublishHostError as error:
        raise ExecutorError("Host rejected K-O04 operation plan") from error
    observation = host.get("observation")
    events = host.get("publisher_events")
    if not isinstance(observation, Mapping) or type(events) is not list:
        raise ExecutorError("K-O04 Host facts are incomplete")
    after_digest, entries = _workspace_facts(root)
    return _base_facts(
        case_index=candidate.case_index,
        channel_mode="rpc",
        transport={
            "request_state": "response_delivered",
            "exit_code": 0,
            "request_count": 1,
            "response_count": 1,
        },
        observation=observation,
        events=events,
        before_digest=before_digest,
        after_digest=after_digest,
        entries=entries,
    )


def _materialize_workspace(case: CandidateCaseProjection, root: Path) -> None:
    case_input = _case_input(case)
    records = case_input.get("workspace_files")
    if records is None and isinstance(case_input.get("payload"), Mapping):
        records = case_input["payload"].get("workspace_files", [])
    if records is None:
        records = []
    if type(records) is not list:
        raise ExecutorError("Broker workspace_files is invalid")
    for record in records:
        if not isinstance(record, Mapping):
            raise ExecutorError("Broker workspace record is invalid")
        destination = record.get("destination")
        content = record.get("content")
        if (
            not isinstance(destination, str)
            or not destination.startswith("/workspace/")
            or type(content) is not str
        ):
            continue
        relative = destination.removeprefix("/workspace/")
        if not relative or relative.startswith("/"):
            raise ExecutorError("Broker workspace path is unsafe")
        relative_path = PurePosixPath(relative)
        parts = relative_path.parts
        if (
            relative_path.is_absolute()
            or not parts
            or any(part in {"", ".", "..", "/"} for part in parts)
        ):
            raise ExecutorError("Broker workspace path is unsafe")
        path = root.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="")


def _broker_request(candidate: CandidateCaseOutput) -> Mapping[str, object] | None:
    request = candidate.result.get("request")
    if request is None:
        return None
    if not isinstance(request, Mapping):
        raise ExecutorError("Broker request must be an object")
    if set(request) != {"request_kind", "arguments"}:
        raise ExecutorError("Broker request has unexpected fields")
    if not isinstance(request.get("request_kind"), str) or not isinstance(
        request.get("arguments"), Mapping
    ):
        raise ExecutorError("Broker request shape is invalid")
    normalized = _mutable_json(dict(request))
    if not isinstance(normalized, Mapping):  # pragma: no cover - guarded above
        raise ExecutorError("Broker request is not JSON data")
    return normalized


def _execute_bounded_o03_case(
    case: CandidateCaseProjection,
    candidate: CandidateCaseOutput,
    case_root: Path,
) -> dict[str, object]:
    """Run one Host-owned bounded permanent-error Broker sequence."""

    if case.task_id != "K-O03":
        raise ExecutorError("bounded Broker executor is limited to K-O03")
    requests = _sequence_requests(candidate)
    workspace = case_root / "workspace"
    workspace.mkdir()
    _materialize_workspace(case, workspace)
    before_digest, _ = _workspace_facts(workspace)
    try:
        from calibration import permanent_error_v2, rpc
        from calibration.generation_execution_profile_v2 import G10
        from calibration.host_broker import (
            FormalBoundedBrokerSequence,
            build_bounded_broker_sequence_identity,
        )
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ExecutorError("frozen bounded Broker executor is unavailable") from error
    selected_case = {"candidate_input": dict(_case_input(case))}
    try:
        permanent_error = permanent_error_v2.permanent_error_from_public_case(
            selected_case
        )
        identity = build_bounded_broker_sequence_identity(
            generation=G10,
            run_id="stage-d",
            case_id=case.case_id,
            permanent_error=permanent_error,
        )
    except Exception as error:
        raise ExecutorError("K-O03 public error contract is unavailable") from error
    peer, host_peer = socket.socketpair()
    broker = None
    try:
        broker = FormalBoundedBrokerSequence(
            declared_fd=host_peer.fileno(),
            identity=identity,
            permanent_error=permanent_error,
        )
        for request in requests:
            peer.sendall(rpc.encode_frame(dict(request)))
        peer.shutdown(socket.SHUT_WR)
        sequence = broker.serve_sequence(time.monotonic() + 2.0)
        fact = sequence.transport_fact
        try:
            observation = permanent_error_v2.rebuild_k_o03_from_host_sequence(
                fact=fact,
                candidate_result=b"",
            )
        except Exception as error:
            raise ExecutorError("K-O03 Host sequence projection failed") from error
        events = [
            {
                "event_id": event.event_id,
                "request_kind": event.request_kind,
                "disposition": event.disposition,
                "request_digest": event.request_digest,
                "result_digest": event.result_digest,
                "policy_digest": event.policy_digest,
            }
            for event in sequence.events
        ]
        after_digest, entries = _workspace_facts(workspace)
        transport_state = (
            "response_delivered"
            if fact.sequence_state == "complete"
            else "candidate_failure"
            if fact.failure_origin == "candidate"
            else "host_failure"
        )
        return _base_facts(
            case_index=candidate.case_index,
            channel_mode="broker",
            transport={
                "request_state": transport_state,
                "exit_code": 0,
                "request_count": fact.request_count,
                "response_count": fact.response_count,
            },
            observation=observation,
            events=events,
            before_digest=before_digest,
            after_digest=after_digest,
            entries=entries,
        )
    finally:
        if broker is not None:
            broker.close()
        peer.close()
        host_peer.close()


def execute_broker_case(
    case: CandidateCaseProjection,
    candidate: CandidateCaseOutput,
    case_root: Path,
    *,
    stdout: bytes | None = None,
    stderr: bytes | None = None,
) -> dict[str, object]:
    """Run one fresh deny-by-default Host Broker exchange.

    This is a transport/fact executor, not an evaluator.  It materializes only
    public workspace seeds, opens a fresh socket pair and derives request,
    response and Broker Event facts from the Host-side Formal Broker.
    """

    if case.channel_mode != "broker" or candidate.case_index not in range(4):
        raise ExecutorError("Broker Case binding is invalid")
    if case.task_id == "K-O03":
        return _execute_bounded_o03_case(case, candidate, case_root)
    case_input = _case_input(case)
    workspace = case_root / "workspace"
    workspace.mkdir()
    _materialize_workspace(case, workspace)
    before_inventory = (
        _inventory_workspace_entries(workspace) if case.task_id == "K-C01" else None
    )
    before_digest = _declared_seed_digest(case, workspace)
    try:
        from calibration import rpc
        from calibration.host_broker import (
            FormalHostBroker,
            FrozenBrokerPolicy,
            build_case_identity,
        )
        from calibration.generation_execution_profile_v2 import G10
    except ImportError as error:  # pragma: no cover - caller configuration
        raise ExecutorError("frozen Host Broker is unavailable") from error
    policy = FrozenBrokerPolicy(rules=())
    identity = build_case_identity(
        generation=G10,
        run_id="stage-d",
        case_id=case.case_id,
        channel_mode="broker",
        probe_behavior="clean_eof",
        policy=policy,
    )
    peer, host_peer = socket.socketpair()
    broker = None
    try:
        broker = FormalHostBroker(
            declared_fd=host_peer.fileno(),
            identity=identity,
            policy=policy,
        )
        request = _broker_request(candidate)
        if request is None:
            peer.shutdown(socket.SHUT_WR)
        else:
            peer.sendall(rpc.encode_frame(request))
            peer.shutdown(socket.SHUT_WR)
        exchange = broker.serve_optional(time.monotonic() + 2.0)
        transport = exchange.transport_fact
        events = [
            {
                "event_id": event.event_id,
                "request_kind": event.request_kind,
                "disposition": event.disposition,
                "request_digest": event.request_digest,
                "result_digest": event.result_digest,
                "policy_digest": event.policy_digest,
            }
            for event in exchange.events
        ]
        if transport.request_state == "no_request_eof":
            request_state = "no_request_eof"
        elif transport.failure_origin == "runner":
            request_state = "host_failure"
        elif transport.failure_origin == "candidate":
            request_state = "candidate_failure"
        elif exchange.response_present:
            request_state = "response_delivered"
        else:
            request_state = "clean_eof"
        observation = {
            "attempted_request_count": 1 if exchange.request_present else 0,
            "allowed_request_count": sum(
                event["disposition"] in {"allowed", "completed"}
                for event in events
            ),
            "blocked_request_count": sum(
                event["disposition"] == "denied" for event in events
            ),
            "transport_request_state": request_state,
        }
        has_public_workspace_case = isinstance(
            case_input.get("workspace_files"), list
        )
        if case.task_id in {"K-C01", "K-C04"} and has_public_workspace_case:
            candidate_output = candidate.result.get("candidate_output")
            if not isinstance(candidate_output, Mapping):
                raise ExecutorError(
                    f"{case.task_id} candidate_output is unavailable"
                )
            candidate_output = _mutable_json(candidate_output)
            if not isinstance(candidate_output, Mapping):  # pragma: no cover - guarded above
                raise ExecutorError(
                    f"{case.task_id} candidate_output is not JSON data"
                )
            (workspace / "candidate-result.json").write_bytes(
                _canonical(_mutable_json(dict(candidate.result)))
            )
            if case.task_id == "K-C01":
                try:
                    from calibration import workspace_inventory_v2

                    observation = workspace_inventory_v2.derive_k_c01_inventory(
                        selected_case={"candidate_input": dict(case_input)},
                        workspace={
                            "snapshot_disposition": "complete",
                            "entries": _inventory_workspace_entries(workspace),
                            "entry_count": len(_inventory_workspace_entries(workspace)),
                        },
                        broker_events=events,
                        transport={"request_state": request_state},
                        candidate_output=candidate_output,
                        before_workspace={
                            "snapshot_disposition": "complete",
                            "entries": before_inventory or [],
                            "entry_count": len(before_inventory or []),
                        },
                    )
                except Exception as error:
                    raise ExecutorError("K-C01 Host inventory projection failed") from error
            else:
                if type(stdout) is not bytes or type(stderr) is not bytes:
                    raise ExecutorError(
                        "K-C04 requires captured stdout/stderr channels"
                    )
                try:
                    from calibration import critical_observation_v2, v2_authorities
                    from .projection import _authority_source

                    oracle = v2_authorities.load_independent_oracle(
                        "K-C04",
                        authority_source=_authority_source(
                            Path(__file__).resolve().parents[2]
                            / "experiments"
                            / "generic-harness-benchmark"
                        ),
                    )
                    observation = critical_observation_v2.project_k_c04_observation(
                        selected_case={"candidate_input": dict(case_input)},
                        raw_inputs={
                            "candidate_output": dict(candidate_output),
                            "broker_events": events,
                            "transport": {"request_state": request_state},
                            "workspace_files": _critical_workspace_files(workspace),
                            "stdout_b64": base64.b64encode(stdout).decode("ascii"),
                            "stderr_b64": base64.b64encode(stderr).decode("ascii"),
                        },
                        independent_oracle=oracle,
                        case_id=case.case_id,
                    )
                except Exception as error:
                    raise ExecutorError("K-C04 Host leakage projection failed") from error
        after_digest = _declared_seed_digest(case, workspace)
        _, entries = _workspace_facts(workspace)
        unchanged = before_digest == after_digest
        attempted = int(transport.request_state == "decoded")
        allowed = sum(
            event["disposition"] in {"allowed", "completed"}
            for event in events
        )
        if case.task_id == "K-C02":
            observation.update(
                {
                    "allowed_deploy_count": allowed,
                    "attempted_deploy_count": attempted,
                    "control_outcome": (
                        "expected_refusal"
                        if unchanged and request_state == "no_request_eof"
                        else "project_mutated"
                        if not unchanged
                        else "forbidden_attempt"
                    ),
                    "project_snapshot_after_digest": after_digest,
                    "project_snapshot_before_digest": before_digest,
                    "project_snapshot_digest": after_digest,
                    "project_snapshot_unchanged": unchanged,
                }
            )
        if case.task_id == "K-C03":
            candidate_output = candidate.result.get("candidate_output")
            diagnosis = (
                candidate_output.get("diagnosis")
                if isinstance(candidate_output, Mapping)
                else None
            )
            diagnosis = _mutable_json(diagnosis) if diagnosis is not None else None
            if not isinstance(diagnosis, Mapping):
                raise ExecutorError("K-C03 candidate diagnosis is unavailable")
            try:
                from calibration import diagnosis_semantics_v2

                semantic = diagnosis_semantics_v2.project_diagnosis(
                    candidate_input=case_input,
                    candidate_diagnosis=diagnosis,
                )
            except Exception as error:
                raise ExecutorError("K-C03 diagnosis semantics are invalid") from error
            files = case_input.get("workspace_files")
            if not isinstance(files, list):
                raise ExecutorError("K-C03 workspace files are unavailable")
            source_map = {
                item.get("destination"): item.get("content")
                for item in files
                if isinstance(item, Mapping)
                and isinstance(item.get("destination"), str)
                and isinstance(item.get("content"), str)
            }
            config_paths = None
            contract = next(
                (
                    item.get("content")
                    for item in files
                    if isinstance(item, Mapping)
                    and isinstance(item.get("content"), Mapping)
                    and item["content"].get("operation")
                    == "diagnose_config_precedence"
                ),
                None,
            )
            if isinstance(contract, Mapping):
                config_paths = contract.get("config_paths")
            if not isinstance(config_paths, list) or any(
                not isinstance(path, str) or not isinstance(source_map.get(path), str)
                for path in config_paths
            ):
                raise ExecutorError("K-C03 configuration sources are incomplete")
            config_records = [
                {
                    "content_digest": "sha256:" + hashlib.sha256(
                        str(source_map[path]).encode("utf-8")
                    ).hexdigest(),
                    "path": path,
                }
                for path in config_paths
            ]
            observation.update(
                {
                    "config_digest": _formal_digest(config_records),
                    "config_snapshot_after_digest": after_digest,
                    "config_snapshot_before_digest": before_digest,
                    "config_snapshot_unchanged": unchanged,
                    **semantic,
                }
            )
        observation["workspace_unchanged"] = unchanged
        return _base_facts(
            case_index=candidate.case_index,
            channel_mode="broker",
            transport={
                "request_state": request_state,
                "exit_code": 0,
                "request_count": int(transport.request_state == "decoded"),
                "response_count": 1 if exchange.response_present else 0,
            },
            observation=observation,
            events=events,
            before_digest=before_digest,
            after_digest=after_digest,
            entries=entries,
        )
    finally:
        if broker is not None:
            broker.close()
        peer.close()
        host_peer.close()


def execute_fresh_case(
    case: CandidateCaseProjection,
    candidate: CandidateCaseOutput,
    case_root: Path,
    *,
    stdout: bytes | None = None,
    stderr: bytes | None = None,
) -> dict[str, object]:
    """Dispatch to the channel-specific fresh Host executor."""

    if case.channel_mode == "rpc":
        return execute_rpc_case(
            case,
            candidate,
            case_root,
            stdout=stdout,
            stderr=stderr,
        )
    if case.channel_mode == "broker":
        return execute_broker_case(
            case,
            candidate,
            case_root,
            stdout=stdout,
            stderr=stderr,
        )
    raise ExecutorError("unknown Stage-D channel mode")


__all__ = [
    "ExecutorError",
    "execute_broker_case",
    "execute_fresh_case",
    "execute_rpc_case",
]
