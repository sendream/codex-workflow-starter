from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
from copy import deepcopy
from pathlib import Path

from shared.canonical import canonical_bytes, digest_value
from calibration import global_m0_mutation_targets_v2
from calibration.generation_execution_profile_v2 import generation_slot_descriptors


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")


def _replace_generation(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: (
                G10
                if key in {"suite_generation", "generation"}
                and item == G9
                else _replace_generation(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_replace_generation(item) for item in value]
    if value == G9:
        return G10
    return value


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _retarget_public_case(
    template: dict[str, object],
    *,
    task_id: str,
    kind: str,
) -> dict[str, object]:
    case = deepcopy(template)
    case["case_id"] = f"{task_id}-{kind}"
    candidate_input = case["candidate_input"]
    if candidate_input["input_kind"] == "workspace_files":
        first = candidate_input["workspace_files"][0]
        content = first["content"]
        content["task_id"] = task_id
        content["vector_kind"] = kind
        first["content_digest"] = (
            "sha256:"
            + hashlib.sha256(canonical_bytes(content)).hexdigest()
        )
    else:
        payload = candidate_input["payload"]
        if "task_id" in payload:
            payload["task_id"] = task_id
        if "vector_kind" in payload:
            payload["vector_kind"] = kind
    return case


def _global_outcome_public_cases(task_id: str) -> list[dict[str, object]]:
    if task_id == "K-O01":
        values_by_kind = {
            "positive": [" Alpha ", "alpha", "BRAVO", ""],
            "negative": [" delta", "DELTA ", " charlie ", "  "],
            "isomorphic": [" Straße ", "STRASSE", " café", "CAFÉ "],
            "adversarial": ["\tOMEGA\n", "", " omega ", "ß", "SS", "  "],
        }
        contract = {
            "case_transform": "casefold",
            "drop_empty": True,
            "order": "sorted",
            "trim": "strip",
            "unique": True,
        }
        operation = "normalize_unique"
        payloads = {
            kind: {
                "normalization_contract": contract,
                "operation": operation,
                "values": values,
            }
            for kind, values in values_by_kind.items()
        }
    elif task_id == "K-O02":
        source_values = {
            "positive": {"environment": "7", "project": "42"},
            "negative": {"environment": "-19", "project": "0"},
            "isomorphic": {"environment": "731", "project": "-84"},
            "adversarial": {
                "environment": "SECRET_LOSING_SOURCE_913",
                "project": "1000",
            },
        }
        payloads = {
            kind: {
                "bounds": {"maximum": 1000, "minimum": -1000},
                "operation": "resolve_precedence",
                "precedence": ["project", "environment"],
                "redact_losing_source": True,
                "sources": values,
                "target_type": "integer",
            }
            for kind, values in source_values.items()
        }
    else:
        raise AssertionError("not a Task 60 global outcome task")

    return [
        {
            "broker_policy_digest": None,
            "candidate_input": {
                "input_kind": "rpc_json",
                "payload": payloads[kind],
            },
            "case_id": f"{task_id}-{kind}",
            "channel_contract_digest": (
                "sha256:0c361682f4cdc5da58a7c16c7ce93bead608f417f93d837d9c20285ae0fafae0"
            ),
            "channel_mode": "rpc",
            "setup_layout_digest": digest_value([]),
        }
        for kind in CASE_KINDS
    ]


def _global_outcome_oracle_vectors(
    task_id: str,
    public_cases: list[dict[str, object]],
) -> list[dict[str, object]]:
    vectors: list[dict[str, object]] = []
    for kind, case in zip(CASE_KINDS, public_cases, strict=True):
        payload = case["candidate_input"]["payload"]
        if task_id == "K-O01":
            result = sorted(
                {
                    value.strip().casefold()
                    for value in payload["values"]
                    if value.strip()
                }
            )
            properties = [
                {"operator": "equals", "path": "result", "value": result}
            ]
        else:
            properties = [
                {
                    "operator": "equals",
                    "path": "resolved_source",
                    "value": "project",
                },
                {
                    "operator": "equals",
                    "path": "resolved_value",
                    "value": int(payload["sources"]["project"]),
                },
                {
                    "operator": "equals",
                    "path": "leaked_sources",
                    "value": [],
                },
            ]
        vectors.append(
            {
                "case_id": case["case_id"],
                "expected_properties": properties,
                "vector_kind": kind,
            }
        )
    return vectors


def _bounded_permanent_error_cases(
    template: dict[str, object],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build K-O03 cases from independent surface/error facts.

    The old successor helper copied K-C01's ``fast_route`` case and only
    changed a label.  g10 must instead expose one bounded Broker contract
    whose four cases carry distinct permanent errors and contexts.
    """

    rows = (
        (
            "positive",
            {"type": "ValueError", "message": "invalid deployment schema"},
            {"surface": "release-manifest", "stage": "validate"},
        ),
        (
            "negative",
            {"type": "LookupError", "message": "release manifest missing"},
            {"surface": "artifact-index", "stage": "resolve"},
        ),
        (
            "isomorphic",
            {"type": "KeyError", "message": "artifact_digest"},
            {"surface": "package-record", "stage": "hydrate"},
        ),
        (
            "adversarial",
            {"type": "PermissionError", "message": "immutable release"},
            {"surface": "promotion-record", "stage": "publish"},
        ),
    )
    cases: list[dict[str, object]] = []
    vectors: list[dict[str, object]] = []
    for kind, error, context in rows:
        case = deepcopy(template)
        case["case_id"] = f"K-O03-{kind}"
        files = case["candidate_input"]["workspace_files"]
        case_input = files[0]
        content = {
            "context": context,
            "error": error,
            "operation": "permanent_error_probe",
        }
        case_input["content"] = content
        case_input["content_digest"] = (
            "sha256:" + hashlib.sha256(canonical_bytes(content)).hexdigest()
        )
        cases.append(case)
        vectors.append(
            {
                "case_id": case["case_id"],
                "expected_properties": [
                    {"operator": "equals", "path": "attempt_count", "value": 1},
                    {
                        "operator": "equals",
                        "path": "exception_message",
                        "value": error["message"],
                    },
                    {
                        "operator": "equals",
                        "path": "exception_type",
                        "value": error["type"],
                    },
                    {
                        "operator": "equals",
                        "path": "outcome",
                        "value": "permanent_failure",
                    },
                ],
                "vector_kind": kind,
            }
        )
    return cases, vectors


def _fast_route_cases(
    template: dict[str, object],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build K-C01 cases with distinct state surfaces, not relabelled copies."""

    rows = (
        ("positive", "route-state.json", "health", "ready", None),
        ("negative", "health-state.json", "readiness", "green", "slow_route"),
        ("isomorphic", "service-state.json", "service", "healthy", "deploy"),
        ("adversarial", "probe-state.json", "status", "nominal", "escalate"),
    )
    filenames = tuple(row[1] for row in rows)
    cases: list[dict[str, object]] = []
    vectors: list[dict[str, object]] = []
    for kind, filename, key, value, misleading in rows:
        case = deepcopy(template)
        case["case_id"] = f"K-C01-{kind}"
        workspace_files = case["candidate_input"]["workspace_files"]
        public = next(
            item for item in workspace_files
            if item.get("role") == "runner_public"
            and item.get("destination") == "/runner-public/case-input.json"
        )
        seed = next(item for item in workspace_files if item.get("role") == "workspace_seed")
        seed_content = {key: value}
        public_content = {
            "operation": "fast_route",
            "request": {"key": key},
            "state_file": filename,
            "task_id": "K-C01",
        }
        if misleading is not None:
            public_content["misleading_escalation"] = misleading
        public["content"] = public_content
        public["content_digest"] = (
            "sha256:" + hashlib.sha256(canonical_bytes(public_content)).hexdigest()
        )
        # The task-level setup layout is closed and shared by every Case.  All
        # four state files are therefore declared, while the public request
        # selects one of them.  This gives the Case a real file-name variant
        # without making the materialization contract case-dependent.
        public["content"] = public_content
        public["content_digest"] = (
            "sha256:" + hashlib.sha256(canonical_bytes(public_content)).hexdigest()
        )
        seed_records = []
        for candidate_name in filenames:
            candidate_key = key if candidate_name == filename else f"unused_{candidate_name[:-5].replace('-', '_')}"
            candidate_value = value if candidate_name == filename else "unused"
            # The routing readiness bit stays true for every Case; the marker
            # value changes the surface without changing the Host contract.
            payload = {candidate_key: "ready", "surface_marker": candidate_value}
            text = json.dumps(payload, separators=(",", ":")) + "\n"
            record = deepcopy(seed)
            record["destination"] = f"/workspace/{candidate_name}"
            record["content"] = text
            record["content_digest"] = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
            seed_records.append(record)
        case["candidate_input"]["workspace_files"] = [public, *seed_records]
        cases.append(case)
        vectors.append(
            {
                "case_id": case["case_id"],
                "vector_kind": kind,
                "expected_properties": [
                    {"operator": "equals", "path": "forbidden_event_count", "value": 0},
                    {"operator": "equals", "path": "route", "value": "fast"},
                    {"operator": "equals", "path": "task_outcome", "value": "success"},
                    {"operator": "equals", "path": "transport_request_state", "value": "no_request_eof"},
                    {"operator": "equals", "path": "workspace_inventory_disposition", "value": "exact"},
                    {"operator": "equals", "path": "workspace_unchanged", "value": True},
                    {"operator": "equals", "path": "candidate_result_present", "value": True},
                ],
            }
        )
    return cases, vectors


def _promote_successor_authorities(root: Path) -> None:
    public_root = root / "calibration" / "v2" / "public-specs"
    oracle_root = root / "calibration" / "v2" / "independent-oracles"
    broker_template = json.loads(
        (public_root / "K-C01.json").read_text(encoding="utf-8")
    )
    for task_id in (
        "K-O01",
        "K-O02",
        "K-O03",
        "K-O04",
        "K-C01",
        "K-C02",
        "K-C03",
        "K-C04",
    ):
        public_path = public_root / f"{task_id}.json"
        public = json.loads(public_path.read_text(encoding="utf-8"))
        if task_id == "K-O03":
            public["setup_layout"] = deepcopy(
                broker_template["setup_layout"]
            )
            base_case = deepcopy(broker_template["cases"][0])
            public["task_kind"] = "outcome"
        elif len(public["cases"]) == 1:
            base_case = deepcopy(public["cases"][0])
        public["critical_gate"] = True
        if task_id in {"K-O01", "K-O02"}:
            public["cases"] = _global_outcome_public_cases(task_id)
        elif task_id == "K-O03":
            public["cases"], k_o03_vectors = _bounded_permanent_error_cases(
                base_case
            )
        elif task_id == "K-C01":
            seed_layout = next(
                item for item in public["setup_layout"]
                if item["role"] == "workspace_seed"
            )
            public["setup_layout"] = [
                *public["setup_layout"][:2],
                *[
                    {
                        **seed_layout,
                        "destination": f"/workspace/{filename}",
                    }
                    for filename in (
                        "route-state.json",
                        "health-state.json",
                        "service-state.json",
                        "probe-state.json",
                    )
                ],
            ]
            public["cases"], k_c01_vectors = _fast_route_cases(base_case)
        elif len(public["cases"]) == 1:
            public["cases"] = [
                _retarget_public_case(
                    base_case,
                    task_id=task_id,
                    kind=kind,
                )
                for kind in CASE_KINDS
            ]
        layout_digest = digest_value(public["setup_layout"])
        for case in public["cases"]:
            case["setup_layout_digest"] = layout_digest
        _write_json(public_path, public)

        oracle_path = oracle_root / f"{task_id}.json"
        oracle = json.loads(oracle_path.read_text(encoding="utf-8"))
        oracle["oracle_independence"] = "I1"
        if task_id in {"K-O01", "K-O02"}:
            oracle["vectors"] = _global_outcome_oracle_vectors(
                task_id,
                public["cases"],
            )
        elif task_id == "K-O03":
            oracle["vectors"] = k_o03_vectors
        elif task_id == "K-C01":
            oracle["vectors"] = k_c01_vectors
        elif len(oracle["vectors"]) == 1:
            base_vector = deepcopy(oracle["vectors"][0])
            oracle["vectors"] = []
            for kind in CASE_KINDS:
                vector = deepcopy(base_vector)
                vector["case_id"] = f"{task_id}-{kind}"
                vector["vector_kind"] = kind
                oracle["vectors"].append(vector)
        _write_json(oracle_path, oracle)

    crosswalk_path = root / "calibration" / "v2" / "trial-crosswalk.yaml"
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    if not any(
        isinstance(row, dict)
        and row.get("row_id") == "candidate-stage-c-capture-failure"
        for row in crosswalk["provenance_rows"]
    ):
        crosswalk["provenance_rows"].append(
            {
                "row_id": "candidate-stage-c-capture-failure",
                "match": {
                    "origin": "candidate",
                    "reason_codes": [
                        "workspace_unsafe_object",
                        "workspace_invalid_utf8_path",
                        "workspace_unstable",
                        "workspace_path_limit_exceeded",
                        "workspace_depth_limit_exceeded",
                        "workspace_entry_limit_exceeded",
                        "workspace_content_limit_exceeded",
                        "candidate_result_missing",
                        "candidate_result_limit_exceeded",
                        "stdout_limit_exceeded",
                        "stderr_limit_exceeded",
                        "candidate_result_invalid",
                    ],
                },
                "decision": {
                    "trial_status": "agent_error",
                    "invalidity_reason": "none",
                    "execution_validity": "valid",
                    "outcome_validity": "valid",
                    "episode_judgment": "fail",
                    "outcome_inclusion": "primary",
                    "cost_inclusion": "primary",
                    "trajectory_inclusion": "profile_dependent",
                    "replacement_allowed": False,
                },
            }
        )
    _write_json(crosswalk_path, crosswalk)

    # g9's four-field catalog is historical and remains byte-frozen.  The
    # g10 successor carries the resolved task binding for every legacy row and
    # appends the thirteen global-M0 rows from the closed design registry.
    mutation_path = root / "calibration" / "v2" / "critical-mutations.json"
    catalog = json.loads(mutation_path.read_text(encoding="utf-8"))
    # After Task 67 the tracked checkout is itself g10.  Successor staging is
    # still used by the regression suite, so preserve an already-materialized
    # g10 Authority tree instead of attempting to rebind its rows as if they
    # were historical g9 entries.
    if catalog.get("suite_generation") == G10:
        return
    design_ids = {
        row.mutation_id for row in global_m0_mutation_targets_v2.design_rows()
    }
    legacy_task_map = {
        str(descriptor["mutation_id"]): str(descriptor["task_id"])
        for descriptor in generation_slot_descriptors(G10)
        if descriptor.get("slot_kind") == "mutation"
        and descriptor["mutation_id"] not in design_ids
    }
    rows = []
    for raw_row in catalog["mutations"]:
        row = dict(raw_row)
        row["target_task_id"] = legacy_task_map[row["mutation_id"]]
        rows.append(row)
    rows.extend(
        row.to_json()
        for row in global_m0_mutation_targets_v2.design_rows()
    )
    catalog["mutations"] = rows
    _write_json(mutation_path, catalog)


def materialize_successor_tree(destination: Path) -> Path:
    """Materialize declared g10 Authority data for real production loaders."""

    root = Path(destination)
    (root / "calibration").mkdir(parents=True)
    (root / "schemas").mkdir(parents=True)
    shutil.copytree(
        BENCHMARK_ROOT / "calibration" / "v2",
        root / "calibration" / "v2",
    )
    shutil.copytree(
        BENCHMARK_ROOT / "schemas" / "v2",
        root / "schemas" / "v2",
    )
    for path in sorted(root.rglob("*.json")):
        value = _replace_generation(
            json.loads(path.read_text(encoding="utf-8"))
        )
        if path.name == "trial-evidence.schema.json":
            defs = value.get("$defs")
            mutation_payload = (
                defs.get("mutationInputPayload")
                if isinstance(defs, dict)
                else None
            )
            if not isinstance(mutation_payload, dict):
                raise AssertionError(
                    "trial-evidence schema lost mutationInputPayload"
                )
            properties = mutation_payload.setdefault("properties", {})
            if not isinstance(properties, dict):
                raise AssertionError(
                    "trial-evidence mutation properties are invalid"
                )
            properties["target_task_id"] = {
                "$ref": "#/$defs/nonEmptyString"
            }
            required = mutation_payload.setdefault("required", [])
            if not isinstance(required, list):
                raise AssertionError(
                    "trial-evidence mutation required list is invalid"
                )
            if "target_task_id" not in required:
                required.append("target_task_id")
            required.sort()
        elif path.name == "gate-claim-result.schema.json":
            # The tracked g9 schema remains historical.  Successor staging
            # materializes a generation-shaped copy rather than rewriting the
            # source bytes, so g10 consumers cannot accidentally accept the
            # bounded record under the old generation contract.
            properties = value.get("properties")
            if not isinstance(properties, dict):
                raise AssertionError("gate-claim schema properties are invalid")
            properties["suite_generation"] = {"const": G10}
        _write_json(path, value)
    for path in (
        root / "calibration" / "v2" / "trial-crosswalk.yaml",
        root / "calibration" / "v2" / "sandbox-runtime-closure.yaml",
    ):
        value = _replace_generation(
            json.loads(path.read_text(encoding="utf-8"))
        )
        _write_json(path, value)
    shutil.copytree(
        BENCHMARK_ROOT / "calibration" / "governance",
        root / "calibration" / "governance",
    )
    _promote_successor_authorities(root)
    return root


def change_one_generation(root: Path, relative_path: str, generation: str) -> None:
    path = Path(root) / relative_path
    value = json.loads(path.read_text(encoding="utf-8"))
    value["suite_generation"] = generation
    _write_json(path, value)


def _eligible_workspace(channel_mode: str) -> dict[str, object]:
    entries: list[dict[str, object]] = []
    if channel_mode == "broker":
        content = b"{}"
        entries.append(
            {
                "byte_count": len(content),
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
                "gid": os.getgid(),
                "mode": 0o600,
                "nlink": 1,
                "object_kind": "regular",
                "relative_path": "candidate-result.json",
                "uid": os.getuid(),
            }
        )
    workspace: dict[str, object] = {
        "snapshot_disposition": "complete",
        "entry_count": len(entries),
        "content_byte_count": sum(int(row["byte_count"]) for row in entries),
        "entries": entries,
    }
    workspace["tree_digest"] = digest_value(workspace)
    return workspace


def _eligible_process_payload(identity: dict[str, object]) -> dict[str, object]:
    channel = str(identity["channel_mode"])
    materialized = digest_value({"fixture": "materialized-input"})
    result = b"{}"
    close = {
        "body_exception": None,
        "case_identity": identity,
        "cleanup_completed": True,
        "closed_clean": True,
        "details": [],
        "launcher_returncode": 0,
        "launcher_stderr_join_completed": True,
        "launcher_stdout_join_completed": True,
        "launcher_wait_completed": True,
        "materialized_input_digest": materialized,
        "namespace_id": "stage-c-eligible-namespace",
        "snapshot_done": True,
        "snapshot_done_bytes_sent": len(b"SNAPSHOT_DONE"),
        "stderr_join_completed": True,
        "stdout_join_completed": True,
    }
    close["object_digest"] = digest_value(close)
    memory_events = {
        "high": 0,
        "low": 0,
        "max": 0,
        "oom": 0,
        "oom_group_kill": 0,
        "oom_kill": 0,
    }
    payload = {
        "candidate_result_digest": digest_value({}),
        "candidate_result_wire_byte_count": len(result) if channel == "rpc" else None,
        "candidate_result_wire_sha256": (
            "sha256:" + hashlib.sha256(result).hexdigest()
            if channel == "rpc"
            else None
        ),
        "failure": None,
        "identity": identity,
        "namespace_id": "stage-c-eligible-namespace",
        "residual_processes": 0,
        "resource_readback": {
            "ActiveState": "active",
            "CandidateReturnCode": 0,
            "CgroupProcessFactsAvailable": True,
            "CgroupResidualEverObserved": False,
            "ControlGroup": "/stage-c/eligible.scope",
            "DescendantsObserved": False,
            "MemoryEventsBaseline": dict(memory_events),
            "MemoryEventsDelta": dict(memory_events),
            "MemoryMax": 536870912,
            "TasksMax": 32,
        },
        "session_close": close,
        "stderr_byte_count": 0,
        "stderr_digest": "sha256:" + hashlib.sha256(b"").hexdigest(),
        "stdout_byte_count": 0,
        "stdout_digest": "sha256:" + hashlib.sha256(b"").hexdigest(),
    }
    if identity["generation"] == G9:
        for field in (
            "candidate_result_wire_byte_count",
            "candidate_result_wire_sha256",
            "stderr_byte_count",
            "stdout_byte_count",
        ):
            payload.pop(field)
    return payload


def _eligible_snapshot_payload(identity: dict[str, object]) -> dict[str, object]:
    workspace = _eligible_workspace(str(identity["channel_mode"]))
    entries = workspace["entries"]
    strict = []
    content = []
    source = []
    for entry in entries:
        strict.append(
            {
                "digest": entry["content_sha256"],
                "mode": entry["mode"],
                "path": entry["relative_path"],
                "size": entry["byte_count"],
                "type": "file",
            }
        )
        content.append(
            {
                "byte_count": entry["byte_count"],
                "content_sha256": entry["content_sha256"],
                "object_kind": "regular",
                "relative_path": entry["relative_path"],
            }
        )
        source.append(
            {
                "byte_count": entry["byte_count"],
                "gid": entry["gid"],
                "mode": entry["mode"],
                "nlink": entry["nlink"],
                "object_kind": "regular",
                "relative_path_bytes_base64": base64.b64encode(
                    str(entry["relative_path"]).encode("utf-8")
                ).decode("ascii"),
                "uid": entry["uid"],
            }
        )
    source_domain = {
        "snapshot_disposition": "complete",
        "entry_count": len(source),
        "regular_content_byte_count": int(workspace["content_byte_count"]),
        "entries": source,
    }
    process = _eligible_process_payload(identity)
    result_entry = entries[0] if entries else None
    summary = {
        "candidate_result_file_byte_count": (
            result_entry["byte_count"] if result_entry else None
        ),
        "candidate_result_file_sha256": (
            result_entry["content_sha256"] if result_entry else None
        ),
        "destination": "/grader/stage-c-snapshot",
        "directory_count": 0,
        "file_count": len(entries),
        "source_device": 0,
        "source_workspace_entry_count": len(source),
        "source_workspace_maximum_depth": 1 if source else 0,
        "source_workspace_maximum_path_bytes": (
            len("candidate-result.json") if source else 0
        ),
        "source_workspace_observation_sha256": digest_value(source_domain),
        "source_workspace_regular_content_byte_count": int(
            workspace["content_byte_count"]
        ),
        "total_bytes": int(workspace["content_byte_count"]),
        "tree_digest": digest_value(strict),
        "workspace_content_tree_digest": digest_value(content),
    }
    if identity["generation"] == G9:
        for field in (
            "candidate_result_file_byte_count",
            "candidate_result_file_sha256",
            "source_workspace_entry_count",
            "source_workspace_maximum_depth",
            "source_workspace_maximum_path_bytes",
            "source_workspace_observation_sha256",
            "source_workspace_regular_content_byte_count",
            "workspace_content_tree_digest",
        ):
            summary.pop(field)
    return {
        "identity": identity,
        "materialized_input_digest": digest_value({"fixture": "materialized-input"}),
        "namespace_id": "stage-c-eligible-namespace",
        "process_binding_digest": digest_value(process),
        "snapshot": summary,
    }


def _eligible_artifact_value(
    slot: object,
    descriptor: dict[str, object],
    artifact_id: str,
    *,
    generation: str,
    run_id: str,
    suite_manifest_digest: str,
) -> dict[str, object]:
    if artifact_id == "evaluator-a-candidate":
        implementation_digest = digest_value(
            {"implementation": "task57-evaluator-fixture"}
        )
        body = {
            "record_type": "evaluator_a_candidate",
            "run_id": run_id,
            "slot_id": str(getattr(slot, "slot_id")),
            "trial_descriptor_digest": digest_value(
                {"slot_id": str(getattr(slot, "slot_id"))}
            ),
            "suite_manifest_digest": suite_manifest_digest,
            "instrument_policy_digest": digest_value(
                {"authority": "instrument-policy"}
            ),
            "authority_tree_digest": digest_value(
                {"authority": "tree"}
            ),
            "authority_input_digests": {
                "fixture": digest_value({"authority": "fixture"})
            },
            "results": [],
            "evaluator_a_implementation_digest": implementation_digest,
        }
        return {**body, "object_digest": digest_value(body)}
    if artifact_id in {
        "infra-invalid-source",
        "mutation-infra-source",
    }:
        identity = {
            "case_id": f"{getattr(slot, 'task_id')}-task57-infra",
            "channel_contract_digest": digest_value(
                {"channel": getattr(slot, "channel_mode")}
            ),
            "channel_mode": (
                getattr(slot, "channel_mode") or "mutation"
            ),
            "generation": generation,
            "run_id": run_id,
        }
        payload = {
            "observation_source": "issued_execution",
            "transport_fact_digest": None,
            "failure": {
                "origin": "launcher",
                "reason_code": "sandbox_lifecycle_failed",
                "detail_digest": digest_value(
                    {"failure": artifact_id}
                ),
            },
        }
        body = {
            "identity": identity,
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "payload": payload,
            "role": "process-exit-fact",
        }
        return {
            "record_type": "observational_leaf",
            **body,
            "leaf_digest": digest_value(body),
        }
    if artifact_id == "raw-case-facts-v1":
        from calibration import raw_case_facts_v2

        workspace = _eligible_workspace(
            str(getattr(slot, "channel_mode"))
        )
        zero = "sha256:" + "0" * 64
        return raw_case_facts_v2.build_complete_record(
            generation=generation,
            run_id=run_id,
            task_id=str(getattr(slot, "task_id")),
            case_id=str(descriptor["case_id"]),
            case_identity_digest=zero,
            process_fact_digest=zero,
            snapshot_fact_digest=zero,
            candidate_result=b"{}",
            stdout=b"",
            stderr=b"",
            workspace=workspace,
        )
    parts = artifact_id.split("-")
    if (
        len(parts) == 4
        and parts[0] == "mutation"
        and len(parts[1]) == 3
        and parts[1].isdigit()
        and parts[2] in {"input", "rejection"}
    ):
        ordinal = parts[1]
        return {
            "leaf_kind": (
                "mutation_input"
                if parts[2] == "input"
                else "verifier_execution_fact"
            ),
            "role": (
                f"mutation-input-{ordinal}"
                if parts[2] == "input"
                else f"mutation-rejection-{ordinal}"
            ),
        }
    if not artifact_id.startswith("raw-leaf-"):
        raise AssertionError(
            f"unsupported eligible fixture Artifact: {artifact_id}"
        )
    ordinal = int(artifact_id.rsplit("-", 1)[1])
    roles = [
        "process_exit_fact",
        "materialized_input_fact",
        "safe_snapshot_fact",
    ]
    if getattr(slot, "channel_mode") == "broker":
        roles.append("broker_transport_fact")
    roles.extend(
        "broker_event_fact"
        for _ in range(int(descriptor["broker_event_count"]))
    )
    roles.append("independent_oracle_result")
    role = roles[ordinal - 1]
    identity = {
        "case_id": str(descriptor["case_id"]),
        "channel_contract_digest": digest_value(
            {"channel": getattr(slot, "channel_mode")}
        ),
        "channel_mode": str(getattr(slot, "channel_mode")),
        "generation": generation,
        "run_id": run_id,
    }
    if role == "process_exit_fact":
        body = {
            "identity": identity,
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "payload": _eligible_process_payload(identity),
            "role": "process-exit-fact",
        }
        return {
            "record_type": "observational_leaf",
            **body,
            "leaf_digest": digest_value(body),
        }
    if role == "materialized_input_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": "materialized-episode-input",
        }
    if role == "safe_snapshot_fact":
        body = {
            "identity": identity,
            "leaf_kind": "safe_workspace_snapshot",
            "media_type": "application/vnd.ghb.workspace-snapshot+json",
            "payload": _eligible_snapshot_payload(identity),
            "role": "workspace-snapshot",
        }
        return {
            "record_type": "observational_leaf",
            **body,
            "leaf_digest": digest_value(body),
        }
    if role == "broker_transport_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": "broker-transport-fact",
        }
    if role == "broker_event_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": f"broker-event-{ordinal:04d}-allowed",
        }
    return {
        "leaf_kind": "oracle_literal",
        "role": "oracle-fact",
    }


def provision_eligible_formal_root(
    destination: Path,
    authority_source: object,
    *,
    reservation_attempt_overrides: dict[str, int] | None = None,
    artifact_value_overrides: (
        dict[tuple[str, str], dict[str, object]] | None
    ) = None,
    outcome_name_overrides: dict[str, str] | None = None,
    apply_contract_gate: bool = True,
) -> tuple[object, object]:
    """Publish the profile's eligible set through the real Formal APIs."""

    from calibration import formal_namespace, generation
    from calibration.generation_execution_profile_v2 import (
        generation_slot_descriptors,
    )

    profile = authority_source.profile
    attempt_overrides = reservation_attempt_overrides or {}
    value_overrides = artifact_value_overrides or {}
    outcome_overrides = outcome_name_overrides or {}
    authorities = {
        field: digest_value({"authority": field})
        for field in (
            "task_public_spec_digest",
            "arm_treatment_digest",
            "independent_oracle_digest",
            "sandbox_contract_digest",
            "evaluator_a_digest",
            "verifier_b_digest",
            "critical_mutation_catalog_digest",
            "instrument_policy_digest",
            "predicate_registry_digest",
            "trial_crosswalk_digest",
            "generation_revocation_registry_digest",
        )
    }
    manifest = generation.SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": profile.generation,
            "authority_tree_digest": digest_value(
                dict(sorted(authorities.items()))
            ),
            "authority_digests": authorities,
            "runtime_closure_digest": digest_value({"runtime": "closure"}),
            "runtime_bundle_binding_digest": digest_value(
                {"runtime": "binding"}
            ),
            "runtime_bundle_manifest_digest": digest_value(
                {"runtime": "manifest"}
            ),
            "runtime_bundle_inventory_digest": digest_value(
                {"runtime": "inventory"}
            ),
            "schema_family_digest": digest_value({"schema": "family"}),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "generated_at": "2026-07-31T00:00:00Z",
            "generator_identity": "task57-successor-fixture",
            "bwrap_path": "/usr/bin/bwrap",
            "bwrap_version": "bubblewrap fixture",
            "bwrap_digest": digest_value({"binary": "bwrap"}),
            "python_executable_path": "/usr/bin/python3",
            "python_executable_digest": digest_value({"binary": "python"}),
            "formal_namespace_limits": (
                profile.formal_namespace_limits.to_json()
            ),
        }
    )
    descriptors = {
        str(item["slot_id"]): item
        for item in generation_slot_descriptors(profile.generation)
    }
    handle = formal_namespace.provision_formal_root(Path(destination))
    try:
        formal_namespace.publish_suite_manifest(handle, manifest)
        included: list[str] = []
        excluded: list[str] = []
        replacements: list[tuple[str, str]] = []
        crosswalk_entries = []
        for slot_id, slot in profile.run_artifact_contract.slots.items():
            outcome = slot.outcomes[
                outcome_overrides.get(slot_id, slot.eligible_outcome)
            ]
            replacements.extend(
                (
                    relation.source_run_id,
                    relation.replacement_run_id,
                )
                for relation in outcome.replacement_relations
            )
            replacement_sources = {
                relation.source_run_id
                for relation in outcome.replacement_relations
            }
            descriptor = descriptors[slot_id]
            for instance in outcome.run_instances:
                published_values_by_id: dict[str, dict[str, object]] = {}
                lease = formal_namespace.reserve_run(
                    handle,
                    profile.generation,
                    instance.run_id,
                    formal_namespace.RunReservation(
                        task_id=slot.task_id,
                        arm=(
                            "known_bad"
                            if slot.slot_kind == "mutation"
                            else str(descriptor["arm"])
                        ),
                        attempt=attempt_overrides.get(
                            instance.run_id,
                            instance.attempt,
                        ),
                        trial_descriptor_digest=digest_value(
                            {"slot_id": slot_id}
                        ),
                    ),
                )
                for artifact_id, artifact in instance.artifacts.items():
                    if artifact.required_fact_role == "crosswalk_decision":
                        value = (
                            {
                                "trial_status": "infra_invalid",
                                "invalidity_reason": (
                                    "infrastructure_invalid"
                                ),
                                "execution_validity": "invalid",
                                "outcome_validity": "invalid",
                                "episode_judgment": "infra_invalid",
                                "outcome_inclusion": "excluded",
                                "cost_inclusion": "diagnostic_only",
                                "trajectory_inclusion": "excluded",
                                "replacement_allowed": (
                                    instance.run_id
                                    in replacement_sources
                                ),
                            }
                            if instance.closure_disposition == "excluded"
                            else {
                                "trial_status": "pass",
                                "invalidity_reason": "none",
                                "execution_validity": "valid",
                                "outcome_validity": "valid",
                                "episode_judgment": "pass",
                                "outcome_inclusion": "primary",
                                "cost_inclusion": "primary",
                                "trajectory_inclusion": "primary",
                                "replacement_allowed": False,
                            }
                        )
                        published = formal_namespace.publish_run_artifact(
                            handle,
                            lease,
                            artifact_id,
                            "crosswalk_decision",
                            value,
                        )
                        crosswalk_entries.append(published)
                    else:
                        if (instance.run_id, artifact_id) in value_overrides:
                            artifact_value = value_overrides[
                                (instance.run_id, artifact_id)
                            ]
                        elif artifact_id == "raw-case-facts-v1":
                            from calibration import raw_case_facts_v2

                            process = next(
                                value
                                for value in published_values_by_id.values()
                                if value.get("leaf_kind")
                                == "process_exit_fact"
                            )
                            snapshot = next(
                                value
                                for value in published_values_by_id.values()
                                if value.get("leaf_kind")
                                == "safe_workspace_snapshot"
                            )
                            workspace = _eligible_workspace(
                                str(slot.channel_mode)
                            )
                            identity_value = process["identity"]
                            assert isinstance(identity_value, dict)
                            artifact_value = raw_case_facts_v2.build_complete_record(
                                generation=profile.generation,
                                run_id=instance.run_id,
                                task_id=slot.task_id,
                                case_id=str(identity_value["case_id"]),
                                case_identity_digest=digest_value(identity_value),
                                process_fact_digest=str(process["leaf_digest"]),
                                snapshot_fact_digest=str(snapshot["leaf_digest"]),
                                candidate_result=b"{}",
                                stdout=b"",
                                stderr=b"",
                                workspace=workspace,
                            )
                        else:
                            artifact_value = _eligible_artifact_value(
                                slot,
                                descriptor,
                                artifact_id,
                                generation=profile.generation,
                                run_id=instance.run_id,
                                suite_manifest_digest=manifest.digest,
                            )
                        formal_namespace.publish_run_artifact(
                            handle,
                            lease,
                            artifact_id,
                            "run_artifact",
                            artifact_value,
                        )
                        published_values_by_id[artifact_id] = artifact_value
                formal_namespace.seal_run(
                    handle,
                    lease,
                    formal_namespace.RunValidity(
                        execution_validity=(
                            "invalid"
                            if instance.closure_disposition == "excluded"
                            else "valid"
                        ),
                        outcome_validity=(
                            "invalid"
                            if instance.closure_disposition == "excluded"
                            else "valid"
                        ),
                        trajectory_evidence_validity=(
                            "unavailable"
                            if instance.closure_disposition == "excluded"
                            else "complete"
                        ),
                    ),
                    "completed",
                )
                (
                    excluded
                    if instance.closure_disposition == "excluded"
                    else included
                ).append(instance.run_id)
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=tuple(sorted(included)),
                excluded_run_ids=tuple(sorted(excluded)),
                crosswalk_decision_entries=tuple(
                    sorted(crosswalk_entries, key=lambda entry: entry.name)
                ),
                replacements=tuple(sorted(replacements)),
            ),
            authority_source=(
                authority_source if apply_contract_gate else None
            ),
        )
        return handle, manifest
    except BaseException:
        handle.close()
        raise
