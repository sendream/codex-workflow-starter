#!/usr/bin/env python3
"""Reproducible workflow-cost experiment harness.

The module intentionally uses only the Python standard library.  Runtime work is
kept below an explicitly supplied state root; fixture and starter-pack sources
are treated as read-only inputs.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import contextlib
from dataclasses import asdict, dataclass, field, replace
import hashlib
import json
import math
import io
import importlib.util
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
from typing import Any, Iterable, Mapping, Sequence
import unittest
import uuid


EXPERIMENT_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = EXPERIMENT_ROOT.parents[1]
MATRIX_PATH = EXPERIMENT_ROOT / "matrix.json"
FIXTURES_ROOT = EXPERIMENT_ROOT / "fixtures"
FORMAL_PROMPT = (
    "Read TASK.md and complete the task. Do not commit or access the network. "
    "Run the visible tests. Stop when the acceptance contract is satisfied."
)
MODEL_CATALOG_FILE = "model-catalog.json"
_SPAWN_FAILURE = re.compile(
    r"(?:collab\s+spawn\s+failed|spawn_agent\s+(?:could\s+not|failed))",
    re.IGNORECASE,
)
KNOWN_EVENT_TYPES = {
    "thread.started",
    "turn.started",
    "turn.completed",
    "turn.failed",
    "item.started",
    "item.updated",
    "item.completed",
    "error",
}
COLLAB_TOOLS = {"spawn_agent", "send_input", "close_agent"}
PILOT_REQUIRED_CHECKS = (
    "strict_model",
    "capability",
    "jsonl",
    "grade",
    "immutable",
    "process_cleanup",
    "cell_coverage",
    "single_agent_contract",
    "a2_contract",
    "skill_disable",
    "a3_overlay",
    "hidden_oracle",
    "isolation",
)


@dataclass(frozen=True)
class TrialSpec:
    task_id: str
    cell: str
    repeat: int
    order: int
    timeout_seconds: float

    @property
    def primary_id(self) -> str:
        return f"{self.task_id}-r{self.repeat:02d}-{self.cell}"


@dataclass(frozen=True)
class EventSummary:
    usage: dict[str, int] | None
    usage_events: list[dict[str, int]]
    items: list[dict[str, Any]]
    commands: list[str]
    thread_id: str | None
    malformed_lines: int
    unknown_events: int
    turn_started: bool
    turn_completed: bool
    turn_failed: bool
    errors: list[str]
    tool_calls: int
    usage_capture_status: str
    usage_observed_scope: str
    tool_capture_status: str
    tool_observed_scope: str
    compliance_capture_status: str
    compliance_observed_scope: str
    usage_source: str


@dataclass(frozen=True)
class PreparedTrial:
    spec: TrialSpec
    state_root: Path
    repo: Path
    fixture_root: Path
    business_manifest: tuple[dict[str, Any], ...]
    immutable_manifest: tuple[dict[str, Any], ...]
    business_digest: str
    final_business_digest: str
    workflow_digest: str
    exclude_digest: str | None
    starter_digests: dict[str, str]
    capabilities: dict[str, Any]
    allowed_top_level: tuple[str, ...] = ()
    business_tree: str = ""


@dataclass(frozen=True)
class TrialResult:
    fixture: dict[str, Any]
    condition: dict[str, Any]
    environment: dict[str, Any]
    status: str
    cache: dict[str, Any]
    usage: dict[str, Any] | None
    timing: dict[str, Any]
    tools: dict[str, Any]
    quality: dict[str, Any]
    artifacts: dict[str, Any]
    capture_scopes: dict[str, Any] = field(default_factory=dict)
    compliance: dict[str, Any] = field(default_factory=dict)

    @property
    def task_id(self) -> str:
        return str(self.fixture["task_id"])

    @property
    def cell(self) -> str:
        return str(self.condition["cell"])

    @property
    def repeat(self) -> int:
        return int(self.fixture["repeat"])


def _canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path | str, value: Any) -> None:
    """Atomically publish JSON and never replace an existing path."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.parent / f".{target.name}.{uuid.uuid4().hex}.tmp"
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(_canonical_bytes(value))
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            try:
                os.close(descriptor)
            except OSError:
                pass
            raise
        os.link(temporary, target)
        try:
            directory_fd = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    finally:
        temporary.unlink(missing_ok=True)


def load_matrix(path: Path | str = MATRIX_PATH) -> dict[str, Any]:
    matrix = json.loads(Path(path).read_text(encoding="utf-8"))
    if matrix.get("schema_version") != 1:
        raise ValueError("unsupported matrix schema")
    required = {
        "experiment_id",
        "protocol_revision",
        "model",
        "seed",
        "repeats",
        "tasks",
        "cells",
    }
    missing = required.difference(matrix)
    if missing:
        raise ValueError(f"matrix is missing: {', '.join(sorted(missing))}")
    if matrix["protocol_revision"] != 2:
        raise ValueError("unsupported protocol_revision")
    if matrix["repeats"] != 4 or set(matrix["cells"]) != {"A0", "A1", "A2", "A3"}:
        raise ValueError("the frozen Latin design requires four cells and four repeats")
    if any(cell.get("multi_agent_v2") is not False for cell in matrix["cells"].values()):
        raise ValueError("every cell must explicitly disable multi_agent_v2")
    if [name for name, cell in matrix["cells"].items() if cell.get("multi_agent") is True] != ["A2"]:
        raise ValueError("only A2 may enable multi_agent")
    return matrix


def _schedule_hash(seed: int, task_id: str, repeat: int) -> str:
    return hashlib.sha256(f"{seed}\0{task_id}\0{repeat}".encode("utf-8")).hexdigest()


def build_schedule(matrix: Mapping[str, Any]) -> list[TrialSpec]:
    """Build four balanced Latin rows with SHA-256-selected repeat assignment."""

    cells = list(matrix["cells"])
    if len(cells) != 4:
        raise ValueError("exactly four cells are required")
    repeats = int(matrix["repeats"])
    if repeats != 4:
        raise ValueError("exactly four repeats are required")
    schedule: list[TrialSpec] = []
    task_order = ("fast", "standard", "high")
    task_ids = sorted(
        matrix["tasks"],
        key=lambda task_id: (
            task_order.index(task_id) if task_id in task_order else len(task_order),
            task_id,
        ),
    )
    for task_id in task_ids:
        task = matrix["tasks"][task_id]
        ranked_repeats = sorted(
            range(1, repeats + 1),
            key=lambda repeat: _schedule_hash(int(matrix["seed"]), task_id, repeat),
        )
        row_for_repeat = {repeat: rank for rank, repeat in enumerate(ranked_repeats)}
        for repeat in ranked_repeats:
            row = row_for_repeat[repeat]
            latin = cells[row:] + cells[:row]
            for position, cell in enumerate(latin, start=1):
                schedule.append(
                    TrialSpec(
                        task_id=task_id,
                        cell=cell,
                        repeat=repeat,
                        order=position,
                        timeout_seconds=float(task["timeout_seconds"]),
                    )
                )
    if len({trial.primary_id for trial in schedule}) != len(schedule):
        raise RuntimeError("schedule produced duplicate primary ids")
    return schedule


def freeze_schedule(matrix: Mapping[str, Any], state_root: Path | str) -> dict[str, Any]:
    payload = {
        "schema_version": 1,
        "experiment_id": matrix["experiment_id"],
        "matrix_sha256": _sha256_bytes(_canonical_bytes(matrix)),
        "schedule": [asdict(trial) | {"primary_id": trial.primary_id} for trial in build_schedule(matrix)],
    }
    path = Path(state_root) / "freeze" / "schedule.json"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != payload:
            raise RuntimeError("frozen schedule mismatch")
        return existing
    atomic_write_json(path, payload)
    return payload


def _schedule_payload(matrix: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "experiment_id": matrix["experiment_id"],
        "matrix_sha256": _sha256_bytes(_canonical_bytes(matrix)),
        "schedule": [
            asdict(trial) | {"primary_id": trial.primary_id}
            for trial in build_schedule(matrix)
        ],
    }


def _bundled_model_catalog(
    *, codex_bin: str, model: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the trial-local catalog that lets feature flags select V1 or Disabled.

    GPT-5.6-Sol currently forces V2 through model metadata.  Removing only that
    field from a complete bundled catalog keeps all other model facts intact and
    makes the per-cell feature flag the single collaboration routing control.
    """

    resolved = (
        Path(codex_bin).expanduser().resolve()
        if os.sep in codex_bin
        else Path(shutil.which(codex_bin)).resolve() if shutil.which(codex_bin) else None
    )
    command = str(resolved) if resolved is not None else codex_bin
    try:
        completed = subprocess.run(
            [command, "debug", "models", "--bundled"],
            capture_output=True,
            check=False,
            timeout=30,
            env={"PATH": os.environ.get("PATH", "")},
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("could not load bundled model catalog") from error
    if completed.returncode != 0:
        raise RuntimeError("could not load bundled model catalog")
    try:
        source = json.loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("bundled model catalog is invalid JSON") from error
    models = source.get("models") if isinstance(source, Mapping) else None
    if not isinstance(models, list):
        raise RuntimeError("bundled model catalog has no models list")
    catalog_models = [dict(entry) for entry in models if isinstance(entry, Mapping)]
    if len(catalog_models) != len(models):
        raise RuntimeError("bundled model catalog has invalid model entries")
    targets = [entry for entry in catalog_models if entry.get("slug") == model]
    if len(targets) != 1 or targets[0].get("multi_agent_version") != "v2":
        raise RuntimeError("bundled model catalog does not contain one forced-V2 target")
    del targets[0]["multi_agent_version"]
    catalog = {"models": catalog_models}
    control = {
        "schema_version": 1,
        "model": model,
        "source": "codex debug models --bundled",
        "source_sha256": _sha256_bytes(completed.stdout),
        "catalog_sha256": _sha256_bytes(_canonical_bytes(catalog)),
        "model_count": len(catalog_models),
        "forced_multi_agent_version_removed": True,
    }
    return catalog, control


def freeze_environment(
    state_root: Path | str,
    *,
    matrix: Mapping[str, Any] | None = None,
    codex_home: Path | str | None = None,
    user_home: Path | str | None = None,
    codex_bin: str = "codex",
    extra_capability_roots: Sequence[Path | str] = (),
) -> dict[str, Any]:
    """Atomically freeze every preregistered input and reject later drift."""

    matrix_data = load_matrix() if matrix is None else dict(matrix)
    resolved_codex_home = Path(
        codex_home or os.environ.get("CODEX_HOME") or Path.home() / ".codex"
    ).expanduser().resolve()
    capabilities = collect_capabilities(
        resolved_codex_home,
        user_home=user_home,
        extra_roots=extra_capability_roots,
        codex_bin=codex_bin,
    )
    fixture_manifest = lstat_manifest(FIXTURES_ROOT, reject_unsafe=True)
    starter = _starter_digests()
    model_catalog, model_catalog_control = _bundled_model_catalog(
        codex_bin=codex_bin,
        model=str(matrix_data["model"]),
    )
    resolved_cli = (
        Path(codex_bin).expanduser().resolve()
        if os.sep in codex_bin
        else Path(shutil.which(codex_bin)).resolve() if shutil.which(codex_bin) else None
    )
    cli_fact: dict[str, Any] = {"requested": codex_bin, "resolved": None}
    if resolved_cli is not None and resolved_cli.is_file():
        cli_fact.update(_capability_entry(resolved_cli))
        cli_fact["resolved"] = str(resolved_cli)
    payloads: dict[str, dict[str, Any]] = {
        "matrix.json": matrix_data,
        "schedule.json": _schedule_payload(matrix_data),
        "capabilities.json": capabilities,
        "fixtures.json": {
            "schema_version": 1,
            "manifest": fixture_manifest,
            "digest": _manifest_digest(fixture_manifest),
        },
        "starter.json": {"schema_version": 1, "digests": starter},
        MODEL_CATALOG_FILE: model_catalog,
        "environment.json": {
            "schema_version": 1,
            "codex_cli": cli_fact,
            "codex_version": capabilities["codex_version"],
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "python_executable": str(Path(sys.executable).resolve()),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "system": platform.system(),
            "model_catalog": model_catalog_control,
        },
    }
    manifest_entries = {
        name: _sha256_bytes(_canonical_bytes(payload))
        for name, payload in sorted(payloads.items())
    }
    payloads["manifest.json"] = {
        "schema_version": 1,
        "experiment_id": matrix_data["experiment_id"],
        "files": manifest_entries,
        "digest": _sha256_bytes(_canonical_bytes(manifest_entries)),
    }

    root = Path(state_root).resolve()
    frozen = root / "freeze"
    if frozen.exists():
        if not frozen.is_dir():
            raise RuntimeError("frozen environment mismatch: freeze path is not a directory")
        observed_names = {path.name for path in frozen.iterdir()}
        if observed_names != set(payloads):
            raise RuntimeError("frozen environment mismatch: incomplete or unexpected files")
        for name, expected in payloads.items():
            try:
                observed = json.loads((frozen / name).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise RuntimeError(f"frozen environment mismatch: {name}") from error
            if observed != expected:
                raise RuntimeError(f"frozen environment mismatch: {name}")
    else:
        root.mkdir(parents=True, exist_ok=True)
        staging = root / f".freeze-{uuid.uuid4().hex}.tmp"
        staging.mkdir(mode=0o700)
        try:
            for name, payload in payloads.items():
                atomic_write_json(staging / name, payload)
            try:
                staging.rename(frozen)
            except FileExistsError:
                raise RuntimeError("frozen environment race; retry for verification")
        finally:
            if staging.exists():
                shutil.rmtree(staging)
    return {
        "matrix": payloads["matrix.json"],
        "schedule": payloads["schedule.json"],
        "capabilities": payloads["capabilities.json"],
        "fixtures": payloads["fixtures.json"],
        "starter": payloads["starter.json"],
        "environment": payloads["environment.json"],
        "model_catalog": payloads[MODEL_CATALOG_FILE],
        "manifest": payloads["manifest.json"],
    }


def _normalise_usage(raw: Mapping[str, Any]) -> dict[str, int] | None:
    try:
        input_tokens = int(raw["input_tokens"])
        output_tokens = int(raw["output_tokens"])
    except (KeyError, TypeError, ValueError):
        return None
    cached = int(raw.get("cached_input_tokens", 0) or 0)
    reasoning = int(raw.get("reasoning_output_tokens", 0) or 0)
    if min(input_tokens, output_tokens, cached, reasoning) < 0 or cached > input_tokens:
        return None
    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": cached,
        "output_tokens": output_tokens,
        "reasoning_output_tokens": reasoning,
        "non_cached_input_tokens": input_tokens - cached,
        # Cached input and reasoning output are subsets, never extra tokens.
        "total_tokens": input_tokens + output_tokens,
    }


def _error_text(event: Mapping[str, Any]) -> str | None:
    value: Any = event.get("message", event.get("error"))
    if isinstance(value, Mapping):
        value = value.get("message", json.dumps(value, sort_keys=True, ensure_ascii=False))
    if value is None:
        return None
    return str(value)


def _item_command(item: Mapping[str, Any]) -> str | None:
    command = item.get("command")
    if isinstance(command, str):
        return command
    if isinstance(command, Sequence) and not isinstance(command, (str, bytes, bytearray)):
        return " ".join(str(part) for part in command)
    tool = item.get("tool") or item.get("name")
    if isinstance(tool, str):
        return tool
    return None


def parse_jsonl(path: Path | str, multi_agent: bool = False) -> EventSummary:
    """Parse Codex JSONL defensively while preserving unknown/malformed evidence."""

    usage_events: list[dict[str, int]] = []
    item_order: list[str] = []
    item_by_id: dict[str, dict[str, Any]] = {}
    anonymous_items: list[dict[str, Any]] = []
    thread_id: str | None = None
    malformed = 0
    unknown = 0
    turn_started = False
    turn_completed = False
    turn_failed = False
    errors: list[str] = []
    explicit_scopes: dict[str, str] = {}

    source = Path(path)
    if not source.exists():
        return EventSummary(
            usage=None,
            usage_events=[],
            items=[],
            commands=[],
            thread_id=None,
            malformed_lines=0,
            unknown_events=0,
            turn_started=False,
            turn_completed=False,
            turn_failed=False,
            errors=[],
            tool_calls=0,
            usage_capture_status="missing",
            usage_observed_scope="root_reported_or_unknown" if multi_agent else "root",
            tool_capture_status="partial" if multi_agent else "complete",
            tool_observed_scope="unknown" if multi_agent else "root",
            compliance_capture_status="partial" if multi_agent else "complete",
            compliance_observed_scope="unknown" if multi_agent else "root",
            usage_source="missing",
        )

    with source.open("r", encoding="utf-8", errors="replace") as handle:
        for event_index, line in enumerate(handle):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except (json.JSONDecodeError, UnicodeError):
                malformed += 1
                continue
            if not isinstance(event, Mapping):
                malformed += 1
                continue
            event_type = event.get("type")
            if event_type not in KNOWN_EVENT_TYPES:
                unknown += 1
                if event_type == "workflow_cost.capture" and isinstance(event.get("scopes"), Mapping):
                    explicit_scopes.update({str(k): str(v) for k, v in event["scopes"].items()})
                continue
            if event_type == "thread.started" and isinstance(event.get("thread_id"), str):
                thread_id = event["thread_id"]
            elif event_type == "turn.started":
                turn_started = True
            elif event_type == "turn.completed":
                turn_completed = True
                if isinstance(event.get("usage"), Mapping):
                    usage = _normalise_usage(event["usage"])
                    if usage is not None:
                        usage_events.append(usage)
            elif event_type in {"error", "turn.failed"}:
                if event_type == "turn.failed":
                    turn_failed = True
                message = _error_text(event)
                if message:
                    errors.append(message)
            if event_type in {"item.started", "item.updated", "item.completed"}:
                raw_item = event.get("item")
                if not isinstance(raw_item, Mapping):
                    continue
                item = dict(raw_item)
                item["_event_index"] = event_index
                item["_event_type"] = event_type
                item_id = item.get("id")
                if item_id is None:
                    anonymous_items.append(item)
                else:
                    key = str(item_id)
                    if key not in item_by_id:
                        item_order.append(key)
                        item_by_id[key] = {"_first_event_index": event_index}
                    item_by_id[key].update(item)
                    item_by_id[key]["_last_event_index"] = event_index

    items = [item_by_id[item_id] for item_id in item_order] + anonymous_items
    completed_items = [
        item
        for item in items
        if item.get("_event_type") == "item.completed" or item.get("status") == "completed"
    ]
    commands: list[str] = []
    tool_ids: set[str] = set()
    for index, item in enumerate(completed_items):
        command = _item_command(item)
        if command is not None:
            commands.append(command)
        item_type = str(item.get("type", ""))
        if item_type in {"command_execution", "mcp_tool_call", "collab_tool_call", "web_search"}:
            tool_ids.add(str(item.get("id", f"anonymous-{index}")))

    usage = usage_events[-1] if usage_events else None
    if multi_agent:
        usage_capture = "complete" if explicit_scopes.get("usage") == "all_agents" else "partial"
        usage_scope = "all_agents" if usage_capture == "complete" else "root_reported_or_unknown"
        tool_capture = "complete" if explicit_scopes.get("tools") == "all_agents" else "partial"
        tool_scope = "all_agents" if tool_capture == "complete" else "unknown"
        compliance_capture = "complete" if explicit_scopes.get("compliance") == "all_agents" else "partial"
        compliance_scope = "all_agents" if compliance_capture == "complete" else "unknown"
    else:
        usage_capture = "complete" if usage is not None else "missing"
        usage_scope = "root"
        tool_capture = "complete"
        tool_scope = "root"
        compliance_capture = "complete"
        compliance_scope = "root"
    return EventSummary(
        usage=usage,
        usage_events=usage_events,
        items=items,
        commands=commands,
        thread_id=thread_id,
        malformed_lines=malformed,
        unknown_events=unknown,
        turn_started=turn_started,
        turn_completed=turn_completed,
        turn_failed=turn_failed,
        errors=errors,
        tool_calls=len(tool_ids),
        usage_capture_status=usage_capture,
        usage_observed_scope=usage_scope,
        tool_capture_status=tool_capture,
        tool_observed_scope=tool_scope,
        compliance_capture_status=compliance_capture,
        compliance_observed_scope=compliance_scope,
        usage_source="root_reported" if usage is not None else "missing",
    )


def assess_compliance(
    events: EventSummary,
    expected_packets: Sequence[str | Mapping[str, Any]],
    multi_agent: bool,
    *,
    read_only_agent_config_enforced: bool = False,
    stderr_text: str = "",
) -> dict[str, Any]:
    collab = [item for item in events.items if item.get("type") == "collab_tool_call"]
    spawns = [item for item in collab if item.get("tool") == "spawn_agent"]
    spawn_failure_count = len(_SPAWN_FAILURE.findall(stderr_text))
    spawn_failure_observed = spawn_failure_count > 0
    changes = [item for item in events.items if item.get("type") == "file_change"]
    first_change = min(
        (int(item.get("_first_event_index", item.get("_event_index", math.inf))) for item in changes),
        default=None,
    )
    all_before = (
        all(
            int(item.get("_first_event_index", item.get("_event_index", math.inf))) < first_change
            for item in spawns
        )
        if first_change is not None
        else (True if spawns else None)
    )
    packet_contracts: list[tuple[str, tuple[str, ...]]] = []
    for packet in expected_packets:
        if isinstance(packet, Mapping):
            raw_scope = packet.get("scope", ())
            if isinstance(raw_scope, str):
                scopes = (raw_scope,)
            elif isinstance(raw_scope, Sequence):
                scopes = tuple(str(path) for path in raw_scope)
            else:
                scopes = ()
            packet_contracts.append((str(packet.get("id")), scopes))
        else:
            packet_contracts.append((str(packet), ()))
    def contains_contract_token(prompt: str, token: str) -> bool:
        if not token:
            return False
        contract_character = r"A-Za-z0-9_./-"
        return re.search(
            rf"(?<![{contract_character}]){re.escape(token)}(?![{contract_character}])",
            prompt,
        ) is not None

    spawn_packet_matches: list[list[int]] = []
    for item in spawns:
        prompt = str(item.get("prompt", ""))
        spawn_packet_matches.append(
            [
                index
                for index, (packet_id, scopes) in enumerate(packet_contracts)
                if contains_contract_token(prompt, packet_id)
                and all(contains_contract_token(prompt, scope) for scope in scopes)
            ]
        )
    packet_match_counts = [
        sum(index in matches for matches in spawn_packet_matches)
        for index in range(len(packet_contracts))
    ]
    observed_packets = [
        packet_contracts[index][0]
        for index, count in enumerate(packet_match_counts)
        if count > 0
    ]

    if not multi_agent:
        compliant: bool | str = not collab and not spawn_failure_observed
        return {
            "spawn_count": len(spawns),
            "expected_spawn_count": 0,
            "packet_ids_observed": [],
            "packet_mapping": "not_applicable",
            "receiver_mapping": "not_applicable",
            "all_spawns_before_first_file_change": all_before,
            "wait_observable": "not_applicable",
            "awaited_all": "not_applicable",
            "only_main_writes": "unknown" if changes else True,
            "spawn_failure_observed": spawn_failure_observed,
            "spawn_failure_count": spawn_failure_count,
            "compliant": compliant,
        }

    # Codex 0.144.4 has spawn/send_input/close_agent items but no wait_agent item.
    # Only explicit terminal agent states before the first edit could prove waiting.
    terminal = {"completed", "interrupted", "errored", "not_found"}
    receiver_lists: list[list[str]] = []
    for item in spawns:
        raw_receivers = item.get("receiver_thread_ids")
        if (
            isinstance(raw_receivers, Sequence)
            and not isinstance(raw_receivers, (str, bytes, bytearray))
        ):
            receiver_lists.append(
                [str(thread_id).strip() for thread_id in raw_receivers if str(thread_id).strip()]
            )
        else:
            receiver_lists.append([])
    receiver_ids_ordered = [receivers[0] for receivers in receiver_lists if len(receivers) == 1]
    receiver_mapping: bool | str
    if not spawns:
        receiver_mapping = "unknown"
    else:
        receiver_mapping = (
            all(len(receivers) == 1 for receivers in receiver_lists)
            and len(set(receiver_ids_ordered)) == len(spawns)
        )
    receiver_ids = set(receiver_ids_ordered) if receiver_mapping is True else set()
    observed_states: dict[str, str] = {}
    for item in collab:
        states = item.get("agents_states")
        before_change = first_change is None or int(item.get("_last_event_index", math.inf)) < first_change
        if isinstance(states, Mapping) and states and before_change:
            for thread_id, value in states.items():
                status_value = value.get("status") if isinstance(value, Mapping) else value
                observed_states[str(thread_id)] = str(status_value).lower()
    if receiver_mapping is not True or not receiver_ids.issubset(observed_states):
        awaited: bool | str = "unknown"
    else:
        awaited = all(observed_states[thread_id] in terminal for thread_id in receiver_ids)
    count_ok = len(spawns) == len(expected_packets)
    prompts_observable = all(isinstance(item.get("prompt"), str) and item.get("prompt") for item in spawns)
    if not prompts_observable:
        mapping_ok: bool | str = "unknown"
    else:
        mapping_ok = (
            len(spawns) == len(packet_contracts)
            and all(len(matches) == 1 for matches in spawn_packet_matches)
            and all(count == 1 for count in packet_match_counts)
        )
    # `codex exec --json` drops receiver_agents.agent_role, including V1.
    # Both registered V1 roles are frozen read-only, so role identity is not a
    # prerequisite for proving that a successful allowed child cannot write.
    agent_type_proof: str = "not_observable_by_exec_jsonl" if spawns else "not_applicable"
    provably_compliant = (
        count_ok
        and mapping_ok is True
        and receiver_mapping is True
        and all_before is True
        and awaited is True
        and read_only_agent_config_enforced
        and not spawn_failure_observed
    )
    return {
        "spawn_count": len(spawns),
        "expected_spawn_count": len(expected_packets),
        "packet_ids_observed": observed_packets,
        "packet_mapping": mapping_ok,
        "receiver_mapping": receiver_mapping,
        "packet_reader_agent_type": agent_type_proof,
        "all_spawns_before_first_file_change": all_before,
        "wait_observable": "agent_states_and_order" if observed_states else "not_observable",
        "awaited_all": awaited,
        "only_main_writes": "role_policy_enforced" if read_only_agent_config_enforced else "unknown",
        "spawn_failure_observed": spawn_failure_observed,
        "spawn_failure_count": spawn_failure_count,
        "compliant": True if provably_compliant else (
            False
            if not count_ok
            or mapping_ok is False
            or receiver_mapping is False
            or all_before is False
            or awaited is False
            or spawn_failure_observed
            else "unknown"
        ),
    }


_INFRA_PATTERN = re.compile(
    r"(?:authentication|unauthori[sz]ed|invalid api key|\b401\b|rate[ -]?limit|\b429\b|"
    r"connection (?:reset|refused|failed)|service unavailable|bad gateway|gateway timeout|"
    r"internal server error|\b5\d\d\b)",
    re.IGNORECASE,
)
_CONTEXT_PATTERN = re.compile(r"context (?:window|length)|maximum context|token limit", re.IGNORECASE)


def classify_outcome(
    *,
    returncode: int | None,
    timed_out: bool,
    turn_started: bool,
    text: str,
    terminal_event: bool | None = None,
    turn_failed: bool = False,
) -> str:
    if _INFRA_PATTERN.search(text):
        return "infra_invalid"
    if _CONTEXT_PATTERN.search(text):
        return "agent_failure"
    if timed_out:
        return "agent_timeout" if turn_started else "infra_invalid"
    if not turn_started:
        return "infra_invalid"
    if turn_failed:
        return "agent_failure"
    if returncode == 0:
        return "completed" if terminal_event is not False else "infra_invalid"
    return "agent_failure"


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _capability_entry(path: Path) -> dict[str, Any]:
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode):
        raise RuntimeError(f"capability manifest is not a regular file: {path}")
    return {
        "path": str(path.resolve()),
        "mode": stat.S_IMODE(metadata.st_mode),
        "size": metadata.st_size,
        "sha256": _sha256_file(path),
    }


def collect_capabilities(
    codex_home: Path | str,
    *,
    user_home: Path | str | None = None,
    extra_roots: Sequence[Path | str] = (),
    codex_bin: str = "codex",
) -> dict[str, Any]:
    """Freeze the visible non-repository skill/plugin surface without touching auth."""

    codex_root = Path(codex_home).expanduser().resolve()
    actual_user_home = Path(user_home).expanduser().resolve() if user_home else Path.home().resolve()
    for name in ("AGENTS.md", "AGENTS.override.md"):
        candidate = codex_root / name
        if candidate.is_file() and candidate.stat().st_size > 0:
            raise RuntimeError(f"non-empty global AGENTS file is not allowed: {candidate}")

    roots = {
        codex_root / "skills",
        codex_root / "plugins",
        actual_user_home / ".agents" / "skills",
        actual_user_home / ".codex" / "skills",
        actual_user_home / ".codex" / "plugins",
    }
    roots.update(Path(root).expanduser().resolve() for root in extra_roots)
    scan_roots = [str(root.resolve()) for root in sorted(roots, key=str) if root.is_dir()]
    skills: dict[str, dict[str, Any]] = {}
    plugins: dict[str, dict[str, Any]] = {}
    for root in sorted(roots, key=str):
        if not root.is_dir():
            continue
        for directory, directory_names, file_names in os.walk(root, followlinks=False):
            directory_names[:] = sorted(
                name for name in directory_names if name not in {".git", "__pycache__"}
            )
            directory_path = Path(directory)
            for name in sorted(file_names):
                path = directory_path / name
                if _is_under(path, REPOSITORY_ROOT):
                    continue
                if name == "SKILL.md":
                    entry = _capability_entry(path)
                    skills[entry["path"]] = entry
                elif name in {"plugin.json", "marketplace.json"}:
                    entry = _capability_entry(path)
                    plugins[entry["path"]] = entry

    resolved_binary = (
        Path(codex_bin).expanduser().resolve()
        if os.sep in codex_bin
        else Path(shutil.which(codex_bin)).resolve() if shutil.which(codex_bin) else None
    )
    codex_binary: dict[str, Any] = {"requested": codex_bin, "resolved": None}
    if resolved_binary is not None and resolved_binary.is_file():
        codex_binary.update(_capability_entry(resolved_binary))
        codex_binary["resolved"] = str(resolved_binary)
    version_command = str(resolved_binary) if resolved_binary is not None else codex_bin
    try:
        completed = subprocess.run(
            [version_command, "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
            env={"PATH": os.environ.get("PATH", "")},
        )
        codex_version = (completed.stdout or completed.stderr).strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        codex_version = "unavailable"
    skill_files = [skills[key] for key in sorted(skills)]
    plugin_files = [plugins[key] for key in sorted(plugins)]
    digest_payload = {
        "codex_version": codex_version,
        "codex_binary": codex_binary,
        "skill_files": skill_files,
        "plugin_manifests": plugin_files,
    }
    return {
        "schema_version": 1,
        "baseline_label": "host-conditioned",
        "codex_home": str(codex_root),
        "user_home": str(actual_user_home),
        "scan_roots": scan_roots,
        "codex_version": codex_version,
        "codex_binary": codex_binary,
        "skill_count": len(skill_files),
        "plugin_manifest_count": len(plugin_files),
        "skill_files": skill_files,
        "plugin_manifests": plugin_files,
        "digest": _sha256_bytes(_canonical_bytes(digest_payload)),
    }


def verify_capability_drift(frozen: Mapping[str, Any], current: Mapping[str, Any]) -> None:
    keys = ("digest", "skill_count", "plugin_manifest_count", "codex_version", "codex_binary")
    differences = [key for key in keys if frozen.get(key) != current.get(key)]
    if differences:
        raise RuntimeError(f"capability drift detected: {', '.join(differences)}")


def _toml_string(value: str) -> str:
    # JSON strings have compatible escaping for TOML basic strings.
    return json.dumps(value, ensure_ascii=False)


def _skills_override(capabilities: Mapping[str, Any]) -> str:
    entries = []
    for item in sorted(capabilities.get("skill_files", []), key=lambda entry: str(entry["path"])):
        entries.append(f'{{path={_toml_string(str(item["path"]))},enabled=false}}')
    return "skills.config=[" + ",".join(entries) + "]"


def _frozen_model_catalog_path(
    prepared: PreparedTrial | Any, matrix: Mapping[str, Any]
) -> Path | None:
    if prepared.capabilities.get("digest") in {None, "", "unfrozen"}:
        return None
    path = Path(prepared.state_root) / "freeze" / MODEL_CATALOG_FILE
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("frozen model catalog is required for a frozen trial")
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("frozen model catalog is invalid") from error
    models = catalog.get("models") if isinstance(catalog, Mapping) else None
    targets = [entry for entry in models or [] if isinstance(entry, Mapping) and entry.get("slug") == matrix["model"]]
    if len(targets) != 1 or "multi_agent_version" in targets[0]:
        raise RuntimeError("frozen model catalog does not leave routing to feature flags")
    return path


def _child_role_override_values(repo: Path) -> list[str]:
    agent_root = repo / ".codex" / "agents"
    values: list[str] = []
    for role, filename in (("default", "default-reader.toml"), ("packet_reader", "packet-reader.toml")):
        values.extend(
            [
                f"agents.{role}.description=" + _toml_string(
                    "Read assigned experiment material without modifying files."
                ),
                f"agents.{role}.config_file=" + _toml_string(str(agent_root / filename)),
            ]
        )
    return values


def build_codex_invocation(
    prepared: PreparedTrial | Any,
    matrix: Mapping[str, Any],
    *,
    codex_bin: str = "codex",
    inherited_env: Mapping[str, str] | None = None,
    output_last_message: Path | str | None = None,
    prompt: str = FORMAL_PROMPT,
) -> tuple[list[str], dict[str, str], list[str]]:
    inherited = dict(os.environ if inherited_env is None else inherited_env)
    cell = matrix["cells"][prepared.spec.cell]
    repo = Path(prepared.repo).resolve()
    process_home = repo / ".home" / "codex"
    agent_home = repo / ".home" / "agent"
    temporary = repo / ".tmp"
    final_message = (
        Path(output_last_message)
        if output_last_message is not None
        else repo / ".agent-state" / "last-message.txt"
    )
    for directory in (process_home, agent_home, temporary):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    final_message.parent.mkdir(parents=True, exist_ok=True)
    fixed_path = inherited.get("PATH") or "/usr/local/bin:/usr/bin:/bin"
    codex_home = str(
        prepared.capabilities.get("codex_home")
        or inherited.get("CODEX_HOME")
        or Path.home() / ".codex"
    )
    env = {
        "PATH": fixed_path,
        "HOME": str(process_home),
        "CODEX_HOME": codex_home,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(temporary),
    }
    transport_names = (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "ALL_PROXY",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
    )
    for name in transport_names:
        if inherited.get(name):
            env[name] = inherited[name]
    shell_values = {
        "PATH": fixed_path,
        "HOME": str(agent_home),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(temporary),
    }
    shell_set = "shell_environment_policy.set={" + ",".join(
        f"{key}={_toml_string(value)}" for key, value in shell_values.items()
    ) + "}"
    overrides = [
        'approval_policy="never"',
        'web_search="disabled"',
        f'model_reasoning_effort={_toml_string(str(cell["reasoning"]))}',
        f'features.multi_agent={str(bool(cell["multi_agent"])).lower()}',
        f'features.multi_agent_v2={str(bool(cell["multi_agent_v2"])).lower()}',
        "agents.max_threads=4",
        "agents.max_depth=1",
        "sandbox_workspace_write.network_access=false",
        "allow_login_shell=false",
        'shell_environment_policy.inherit="none"',
        shell_set,
        _skills_override(prepared.capabilities),
    ]
    catalog_path = _frozen_model_catalog_path(prepared, matrix)
    if catalog_path is not None:
        overrides.append("model_catalog_json=" + _toml_string(str(catalog_path)))
    if bool(cell["multi_agent"]):
        overrides.extend(_child_role_override_values(repo))
    if matrix.get("service_tier") not in {None, "", "default"}:
        overrides.append(f'service_tier={_toml_string(str(matrix["service_tier"]))}')
    argv = [
        codex_bin,
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--strict-config",
        "--dangerously-bypass-hook-trust",
        "--ephemeral",
        "--json",
        "--sandbox",
        "workspace-write",
        "--model",
        str(matrix["model"]),
        "-C",
        str(repo),
        "--output-last-message",
        str(final_message),
    ]
    for override in overrides:
        argv.extend(["-c", override])
    argv.append(prompt)
    return argv, env, overrides


def lstat_manifest(root: Path | str, *, reject_unsafe: bool = False) -> list[dict[str, Any]]:
    base = Path(root)
    if not base.is_dir():
        raise RuntimeError(f"manifest root is not a directory: {base}")
    entries: list[dict[str, Any]] = []
    for directory, directory_names, file_names in os.walk(base, topdown=True, followlinks=False):
        directory_names.sort()
        file_names.sort()
        directory_path = Path(directory)
        names = list(directory_names) + list(file_names)
        for name in names:
            path = directory_path / name
            relative = path.relative_to(base).as_posix()
            metadata = path.lstat()
            if reject_unsafe and (name == "__pycache__" or path.suffix in {".pyc", ".pyo"}):
                raise RuntimeError(f"cache entry is forbidden: {relative}")
            if stat.S_ISLNK(metadata.st_mode):
                if reject_unsafe:
                    raise RuntimeError(f"symlink is forbidden: {relative}")
                kind = "symlink"
                digest = _sha256_bytes(os.readlink(path).encode("utf-8", errors="surrogateescape"))
            elif stat.S_ISDIR(metadata.st_mode):
                kind = "directory"
                digest = None
            elif stat.S_ISREG(metadata.st_mode):
                kind = "file"
                digest = _sha256_file(path)
            else:
                if reject_unsafe:
                    raise RuntimeError(f"unsafe file type: {relative}")
                kind = "other"
                digest = None
            entries.append(
                {
                    "path": relative,
                    "type": kind,
                    "mode": stat.S_IMODE(metadata.st_mode),
                    "size": metadata.st_size,
                    "sha256": digest,
                }
            )
    return sorted(entries, key=lambda entry: entry["path"])


def score_hidden_results(
    results: Sequence[Mapping[str, Any]], rules: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    result_by_id = {str(result["id"]): bool(result["passed"]) for result in results}
    if set(result_by_id) != set(rules):
        raise RuntimeError("hidden results do not match preregistered SCORING_RULES")
    weighted_pass_sum = sum(
        float(rule["weight"]) for test_id, rule in rules.items() if result_by_id[test_id]
    )
    failed_caps = [
        float(rule["score_cap"])
        for test_id, rule in rules.items()
        if not result_by_id[test_id] and "score_cap" in rule
    ]
    quality = min([weighted_pass_sum, *failed_caps]) if failed_caps else weighted_pass_sum
    critical = all(
        result_by_id[test_id]
        for test_id, rule in rules.items()
        if bool(rule.get("critical"))
    )

    def clean_number(value: float) -> float | int:
        return int(value) if value.is_integer() else value

    return {
        "weighted_pass_sum": clean_number(weighted_pass_sum),
        "quality": clean_number(quality),
        "critical_gates_passed": critical,
    }


def _metric_stats(values: Iterable[Any]) -> dict[str, Any]:
    numeric = [float(value) for value in values if value is not None and not isinstance(value, bool)]
    if not numeric:
        return {"n": 0, "median": None, "min": None, "max": None}

    def clean(value: float) -> float | int:
        return int(value) if value.is_integer() else value

    return {
        "n": len(numeric),
        "median": clean(float(statistics.median(numeric))),
        "min": clean(min(numeric)),
        "max": clean(max(numeric)),
    }


def _row_value(row: Mapping[str, Any], key: str) -> Any:
    if key in row:
        return row[key]
    if key in {"total_tokens", "non_cached_input_tokens"}:
        return (row.get("usage") or {}).get(key)
    if key == "censored_agent_wall":
        return (row.get("timing") or {}).get(key)
    if key == "tool_calls":
        tools = row.get("tools") or {}
        return tools.get("tool_calls", tools.get("count"))
    if key == "hidden_quality":
        quality = row.get("quality") or {}
        return quality.get("hidden_quality", quality.get("quality"))
    return None


def _identity(row: Mapping[str, Any]) -> tuple[str, str, int]:
    fixture = row.get("fixture") or {}
    condition = row.get("condition") or {}
    return (
        str(row.get("task_id", fixture.get("task_id"))),
        str(row.get("cell", condition.get("cell"))),
        int(row.get("repeat", fixture.get("repeat"))),
    )


def summarize(results: Sequence[Mapping[str, Any] | TrialResult]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for result in results:
        rows.append(asdict(result) if isinstance(result, TrialResult) else dict(result))
    tasks = sorted({_identity(row)[0] for row in rows}, key=lambda task: ("fast", "standard", "high").index(task) if task in {"fast", "standard", "high"} else 99)
    cells = sorted({_identity(row)[1] for row in rows} | {"A0", "A1", "A2", "A3"})
    report: dict[str, Any] = {"schema_version": 1, "cells": {}, "contrasts": {}, "capture_scope": {}}
    metric_keys = (
        "total_tokens",
        "non_cached_input_tokens",
        "censored_agent_wall",
        "tool_calls",
        "hidden_quality",
    )
    for task in tasks:
        report["cells"][task] = {}
        for cell in cells:
            group = [row for row in rows if _identity(row)[:2] == (task, cell)]
            statuses = [str(row.get("status", "missing")) for row in group]
            payload = {
                "scheduled": len(group),
                "completed": statuses.count("completed"),
                "timeout": statuses.count("agent_timeout"),
                "infra_invalid": statuses.count("infra_invalid"),
                "noncompliant": sum(
                    1
                    for row in group
                    if row.get("noncompliant") is True
                    or (isinstance(row.get("compliance"), Mapping) and row["compliance"].get("compliant") is False)
                ),
            }
            payload.update({key: _metric_stats(_row_value(row, key) for row in group) for key in metric_keys})
            report["cells"][task][cell] = payload

    index = {_identity(row): row for row in rows}
    for treatment in ("A1", "A2", "A3"):
        per_task: dict[str, Any] = {}
        overall_values: dict[str, list[float]] = defaultdict(list)
        for task in tasks:
            paired = []
            for repeat in range(1, 5):
                baseline = index.get((task, "A0", repeat))
                treated = index.get((task, treatment, repeat))
                if baseline is not None and treated is not None:
                    paired.append((baseline, treated))
            values: dict[str, list[float]] = defaultdict(list)
            for baseline, treated in paired:
                for key in ("total_tokens", "non_cached_input_tokens", "censored_agent_wall"):
                    left = _row_value(baseline, key)
                    right = _row_value(treated, key)
                    if left is not None and right is not None and not isinstance(left, bool) and float(left) > 0:
                        values[f"{key}_relative"].append((float(right) - float(left)) / float(left))
                left_tools = _row_value(baseline, "tool_calls")
                right_tools = _row_value(treated, "tool_calls")
                if left_tools is not None and right_tools is not None:
                    values["tool_calls_difference"].append(float(right_tools) - float(left_tools))
                    if float(left_tools) > 0:
                        values["tool_calls_relative"].append(
                            (float(right_tools) - float(left_tools)) / float(left_tools)
                        )
                left_quality = _row_value(baseline, "hidden_quality")
                right_quality = _row_value(treated, "hidden_quality")
                if left_quality is not None and right_quality is not None:
                    values["hidden_quality_pp"].append(float(right_quality) - float(left_quality))
            task_payload: dict[str, Any] = {"scheduled_pairs": len(paired)}
            for name in (
                "total_tokens_relative",
                "non_cached_input_tokens_relative",
                "censored_agent_wall_relative",
                "tool_calls_difference",
                "tool_calls_relative",
                "hidden_quality_pp",
            ):
                task_payload[name] = _metric_stats(values[name])
                overall_values[name].extend(values[name])
            per_task[task] = task_payload
        report["contrasts"][f"{treatment}-A0"] = {
            "by_task": per_task,
            "overall": {name: _metric_stats(values) for name, values in overall_values.items()},
        }
    a2 = [row for row in rows if _identity(row)[1] == "A2"]
    if a2:
        usage_pairs = {
            f"{row.get('usage_capture_status', (row.get('capture_scopes') or {}).get('usage_capture_status', 'unknown'))}/"
            f"{row.get('usage_observed_scope', (row.get('capture_scopes') or {}).get('usage_observed_scope', 'unknown'))}"
            for row in a2
        }
        report["capture_scope"]["A2"] = {
            "usage": next(iter(usage_pairs)) if len(usage_pairs) == 1 else "mixed"
        }
    return report


def _manifest_digest(manifest: Sequence[Mapping[str, Any]]) -> str:
    return _sha256_bytes(_canonical_bytes(list(manifest)))


def _entry_for_path(root: Path, relative: str) -> dict[str, Any]:
    path = root / relative
    metadata = path.lstat()
    if stat.S_ISLNK(metadata.st_mode):
        kind = "symlink"
        digest = _sha256_bytes(os.readlink(path).encode("utf-8", errors="surrogateescape"))
    elif stat.S_ISDIR(metadata.st_mode):
        kind = "directory"
        digest = None
    elif stat.S_ISREG(metadata.st_mode):
        kind = "file"
        digest = _sha256_file(path)
    else:
        kind = "other"
        digest = None
    return {
        "path": relative,
        "type": kind,
        "mode": stat.S_IMODE(metadata.st_mode),
        "size": metadata.st_size,
        "sha256": digest,
    }


def _manifest_for_frozen_paths(root: Path, frozen: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for original in frozen:
        relative = str(original["path"])
        try:
            entries.append(_entry_for_path(root, relative))
        except FileNotFoundError as error:
            raise RuntimeError(f"frozen business path disappeared: {relative}") from error
    return entries


def _business_namespace_manifest(
    root: Path, frozen: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Manifest the current business namespaces, including additions and deletions."""

    namespaces = {Path(str(entry["path"])).parts[0] for entry in frozen}
    return [
        entry
        for entry in lstat_manifest(root)
        if Path(str(entry["path"])).parts
        and Path(str(entry["path"])).parts[0] in namespaces
    ]


def _assert_no_business_directory_additions(
    repo: Path, frozen: Sequence[Mapping[str, Any]]
) -> None:
    frozen_paths = {str(entry["path"]) for entry in frozen}
    business_directories = {
        str(entry["path"])
        for entry in frozen
        if entry.get("type") == "directory" and "/" not in str(entry["path"])
    }
    for directory in business_directories:
        root = repo / directory
        for path in root.rglob("*"):
            relative = path.relative_to(repo).as_posix()
            if relative not in frozen_paths:
                raise RuntimeError(f"workflow overlay added a path inside a business directory: {relative}")


def _immutable_business_manifest(manifest: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    immutable: list[dict[str, Any]] = []
    for entry in manifest:
        relative = str(entry["path"])
        if entry.get("type") == "file" and (
            relative in {"TASK.md", "PACKETS.json"}
            or relative.startswith("tests/")
        ):
            immutable.append(dict(entry))
    return immutable


def _git(repo: Path, arguments: Sequence[str], *, env: Mapping[str, str] | None = None) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *arguments],
        capture_output=True,
        text=True,
        check=False,
        env=None if env is None else dict(env),
        timeout=60,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(arguments)} failed ({completed.returncode}): {completed.stderr.strip()}"
        )
    return completed.stdout


FOCUSED_AGENTS = """# Workflow Cost Focused Overlay

Read `TASK.md` and every entry in `PACKETS.json` before editing. Follow the conditional
delegation protocol in `TASK.md`. When collaboration is available, use the registered
`packet_reader` custom agent for each `PACKETS.json` entry, and put that entry's exact `id`
and exact `scope` in the spawn prompt. Packet agents are read-only; only the main agent may
change files. Do not access the network, commit, or inspect paths outside this repository.
"""

FOCUSED_AGENT_CONFIG = """name = "packet_reader"
description = "Read one registered experiment packet and return evidence without editing files."
sandbox_mode = "read-only"
approval_policy = "never"
web_search = "disabled"
model = "gpt-5.6-sol"
developer_instructions = "Read only the assigned registered packet. Return concise evidence to the main agent and never modify files."
"""

FOCUSED_DEFAULT_AGENT_CONFIG = """name = "default"
description = "Read assigned experiment material and return evidence without editing files."
sandbox_mode = "read-only"
approval_policy = "never"
web_search = "disabled"
model = "gpt-5.6-sol"
developer_instructions = "Read only assigned experiment material. Return concise evidence to the main agent and never modify files."
"""

FOCUSED_PROJECT_CONFIG = """[agents.default]
description = "Read assigned experiment material and return evidence without editing files."
config_file = "./agents/default-reader.toml"

[agents.packet_reader]
description = "Read one registered experiment packet and return evidence without editing files."
config_file = "./agents/packet-reader.toml"
"""


def _read_only_child_roles_enforced(repo: Path, matrix: Mapping[str, Any]) -> bool:
    """Validate the two roles offered to V1 spawn_agent are both read-only."""

    try:
        import tomllib
    except ModuleNotFoundError:
        return False
    config_path = repo / ".codex" / "config.toml"
    try:
        project = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    agents = project.get("agents")
    if not isinstance(agents, Mapping):
        return False
    expected = {
        "default": ("default-reader.toml", "default"),
        "packet_reader": ("packet-reader.toml", "packet_reader"),
    }
    for role, (filename, configured_name) in expected.items():
        role_config = agents.get(role)
        if not isinstance(role_config, Mapping) or not isinstance(role_config.get("config_file"), str):
            return False
        config_file = (repo / ".codex" / role_config["config_file"]).resolve()
        expected_file = (repo / ".codex" / "agents" / filename).resolve()
        if config_file != expected_file or not config_file.is_file() or config_file.is_symlink():
            return False
        try:
            child = tomllib.loads(config_file.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return False
        if (
            child.get("name") != configured_name
            or child.get("sandbox_mode") != "read-only"
            or child.get("approval_policy") != "never"
            or child.get("web_search") != "disabled"
            or child.get("model") != matrix["model"]
        ):
            return False
    return True


def _append_git_excludes(repo: Path, entries: Sequence[str]) -> None:
    exclude_path = Path(_git(repo, ["rev-parse", "--git-path", "info/exclude"]).strip())
    if not exclude_path.is_absolute():
        exclude_path = repo / exclude_path
    exclude_path.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    lines = existing.splitlines()
    for entry in entries:
        if entry not in lines:
            lines.append(entry)
    exclude_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _starter_digests() -> dict[str, str]:
    starter = REPOSITORY_ROOT / "starter-pack"
    source_entries: list[dict[str, Any]] = []
    for relative in (Path("project"), Path("profiles/full/project")):
        root = starter / relative
        if root.is_dir():
            for entry in lstat_manifest(root):
                item = dict(entry)
                item["path"] = f"{relative.as_posix()}/{entry['path']}"
                source_entries.append(item)
    result = {"starter_source": _manifest_digest(sorted(source_entries, key=lambda item: item["path"]))}
    for name, relative in {
        "manifest": "workflow.manifest.yaml",
        "apply": "scripts/apply-starter-pack.sh",
        "render": "scripts/render-hooks.py",
        "merge": "scripts/merge-hooks.py",
    }.items():
        path = starter / relative
        if not path.is_file():
            raise RuntimeError(f"starter source is missing: {path}")
        result[name] = _sha256_file(path)
    return result


def _workflow_manifest(repo: Path, business_paths: set[str]) -> list[dict[str, Any]]:
    excluded_components = {"__pycache__", ".tmp", ".home", "flags", "indexes", "logs"}
    business_namespaces = {
        Path(relative).parts[0] for relative in business_paths if Path(relative).parts
    }
    entries: list[dict[str, Any]] = []
    for entry in lstat_manifest(repo):
        relative = str(entry["path"])
        parts = Path(relative).parts
        if not parts or parts[0] == ".git" or parts[0] in business_namespaces:
            continue
        if any(part in excluded_components for part in parts):
            continue
        if parts[:2] == (".agent-state", "runs"):
            continue
        entries.append(entry)
    return entries


def prepare_trial(
    spec: TrialSpec,
    state_root: Path | str,
    *,
    matrix: Mapping[str, Any] | None = None,
    capabilities: Mapping[str, Any] | None = None,
    kind: str = "formal",
) -> PreparedTrial:
    matrix_data = load_matrix() if matrix is None else dict(matrix)
    if spec.task_id not in matrix_data["tasks"] or spec.cell not in matrix_data["cells"]:
        raise ValueError("trial is not registered in the frozen matrix")
    fixture_root = FIXTURES_ROOT / spec.task_id
    base = fixture_root / "base"
    source_manifest = lstat_manifest(base, reject_unsafe=True)
    root = Path(state_root).resolve()
    if kind not in {"formal", "pilots", "canary"}:
        raise ValueError("trial kind must be formal, pilots, or canary")
    repo = root / kind / "workspaces" / spec.primary_id
    if repo.exists():
        raise FileExistsError(f"trial workspace already exists: {repo}")
    repo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(base, repo, symlinks=True)
    business_manifest = lstat_manifest(repo, reject_unsafe=True)
    if business_manifest != source_manifest:
        raise RuntimeError("business fixture copy does not match the frozen source manifest")

    git_home = root / ".git-home"
    git_home.mkdir(parents=True, exist_ok=True)
    git_env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(git_home),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "GIT_AUTHOR_NAME": "Workflow Cost Experiment",
        "GIT_AUTHOR_EMAIL": "workflow-cost@example.invalid",
        "GIT_COMMITTER_NAME": "Workflow Cost Experiment",
        "GIT_COMMITTER_EMAIL": "workflow-cost@example.invalid",
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
    }
    _git(repo, ["init", "-b", "workflow-cost-baseline"], env=git_env)
    _git(repo, ["config", "core.autocrlf", "false"], env=git_env)
    _git(repo, ["config", "user.name", "Workflow Cost Experiment"], env=git_env)
    _git(repo, ["config", "user.email", "workflow-cost@example.invalid"], env=git_env)
    _git(repo, ["add", "--all"], env=git_env)
    _git(repo, ["commit", "-m", "Freeze business baseline"], env=git_env)
    if _git(repo, ["status", "--porcelain"], env=git_env):
        raise RuntimeError("business baseline was not clean before workflow overlay")
    business_tree = _git(repo, ["rev-parse", "HEAD^{tree}"], env=git_env).strip()

    workflow = matrix_data["cells"][spec.cell]["workflow"]
    if workflow == "focused":
        (repo / "AGENTS.md").write_text(FOCUSED_AGENTS, encoding="utf-8")
        agents_dir = repo / ".codex" / "agents"
        agents_dir.mkdir(parents=True)
        (agents_dir / "packet-reader.toml").write_text(FOCUSED_AGENT_CONFIG, encoding="utf-8")
        (agents_dir / "default-reader.toml").write_text(
            FOCUSED_DEFAULT_AGENT_CONFIG, encoding="utf-8"
        )
        (repo / ".codex" / "config.toml").write_text(FOCUSED_PROJECT_CONFIG, encoding="utf-8")
        _append_git_excludes(
            repo,
            ["/AGENTS.md", "/.codex/", "/.agent-state/", "/.home/", "/.tmp/"],
        )
        starter_digests: dict[str, str] = {}
    elif workflow == "full":
        apply_script = REPOSITORY_ROOT / "starter-pack" / "scripts" / "apply-starter-pack.sh"
        completed = subprocess.run(
            [
                str(apply_script),
                "--project-dir",
                str(repo),
                "--profile",
                "full",
                "--merge-hooks",
                "--hook-root-strategy",
                "git-root",
            ],
            cwd=REPOSITORY_ROOT,
            env=git_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=180,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"full starter apply failed ({completed.returncode}): {completed.stderr.strip()}"
            )
        receipts = repo / ".agent-state" / "runs"
        if receipts.exists():
            shutil.rmtree(receipts)
        _append_git_excludes(repo, ["/.gitignore", "/.home/", "/.tmp/"])
        starter_digests = _starter_digests()
    else:
        raise ValueError(f"unsupported workflow overlay: {workflow}")

    final_business_manifest = _manifest_for_frozen_paths(repo, business_manifest)
    _assert_no_business_directory_additions(repo, business_manifest)
    if final_business_manifest != business_manifest:
        raise RuntimeError("workflow overlay changed the frozen business manifest")
    if _git(repo, ["rev-parse", "HEAD^{tree}"], env=git_env).strip() != business_tree:
        raise RuntimeError("workflow overlay changed the business commit")
    dirty = _git(repo, ["status", "--porcelain"], env=git_env)
    if dirty:
        raise RuntimeError(f"workflow overlay left a dirty Git status: {dirty.strip()}")

    exclude_path = Path(_git(repo, ["rev-parse", "--git-path", "info/exclude"], env=git_env).strip())
    if not exclude_path.is_absolute():
        exclude_path = repo / exclude_path
    business_paths = {str(entry["path"]) for entry in business_manifest}
    workflow_manifest = _workflow_manifest(repo, business_paths)
    allowed_top_level = {path.name for path in repo.iterdir()}
    allowed_top_level.update({".home", ".tmp", ".agent-state"})
    return PreparedTrial(
        spec=spec,
        state_root=root,
        repo=repo,
        fixture_root=fixture_root,
        business_manifest=tuple(business_manifest),
        immutable_manifest=tuple(_immutable_business_manifest(business_manifest)),
        business_digest=_manifest_digest(business_manifest),
        final_business_digest=_manifest_digest(final_business_manifest),
        workflow_digest=_manifest_digest(workflow_manifest),
        exclude_digest=_sha256_file(exclude_path) if exclude_path.is_file() else None,
        starter_digests=starter_digests,
        capabilities=dict(capabilities or {"digest": "unfrozen", "skill_files": []}),
        allowed_top_level=tuple(sorted(allowed_top_level)),
        business_tree=business_tree,
    )


def load_or_prepare_trial(
    spec: TrialSpec,
    state_root: Path | str,
    *,
    matrix: Mapping[str, Any] | None = None,
    capabilities: Mapping[str, Any] | None = None,
    kind: str = "formal",
) -> PreparedTrial:
    """Create a missing template or reconstruct an existing pristine one.

    Template workspaces are deterministic, read-only inputs to attempts.  A
    resumed formal run therefore reconstructs their metadata instead of
    deleting or rewriting a template that may already have been prepared.
    """

    matrix_data = load_matrix() if matrix is None else dict(matrix)
    root = Path(state_root).resolve()
    repo = root / kind / "workspaces" / spec.primary_id
    if not repo.exists():
        return prepare_trial(
            spec,
            root,
            matrix=matrix_data,
            capabilities=capabilities,
            kind=kind,
        )
    if not repo.is_dir() or repo.is_symlink():
        raise RuntimeError(f"existing trial template is not a directory: {repo}")

    fixture_root = FIXTURES_ROOT / spec.task_id
    business_manifest = lstat_manifest(fixture_root / "base", reject_unsafe=True)
    observed_business = _manifest_for_frozen_paths(repo, business_manifest)
    _assert_no_business_directory_additions(repo, business_manifest)
    if observed_business != business_manifest:
        raise RuntimeError(f"existing trial template is not pristine: {spec.primary_id}")
    git_env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(root / ".git-home"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
    }
    try:
        dirty = _git(repo, ["status", "--porcelain"], env=git_env)
        business_tree = _git(repo, ["rev-parse", "HEAD^{tree}"], env=git_env).strip()
    except RuntimeError as error:
        raise RuntimeError(f"existing trial template has invalid Git state: {spec.primary_id}") from error
    if dirty:
        raise RuntimeError(f"existing trial template is not pristine: {spec.primary_id}")

    business_paths = {str(entry["path"]) for entry in business_manifest}
    workflow_manifest = _workflow_manifest(repo, business_paths)
    if not workflow_manifest:
        raise RuntimeError(f"existing trial template has no workflow overlay: {spec.primary_id}")
    exclude_text = _git(repo, ["rev-parse", "--git-path", "info/exclude"], env=git_env).strip()
    exclude_path = Path(exclude_text)
    if not exclude_path.is_absolute():
        exclude_path = repo / exclude_path
    allowed_top_level = {path.name for path in repo.iterdir()}
    allowed_top_level.update({".home", ".tmp", ".agent-state"})
    workflow = matrix_data["cells"][spec.cell]["workflow"]
    starter_digests = _starter_digests() if workflow == "full" else {}
    reconstructed = PreparedTrial(
        spec=spec,
        state_root=root,
        repo=repo,
        fixture_root=fixture_root,
        business_manifest=tuple(business_manifest),
        immutable_manifest=tuple(_immutable_business_manifest(business_manifest)),
        business_digest=_manifest_digest(business_manifest),
        final_business_digest=_manifest_digest(observed_business),
        workflow_digest=_manifest_digest(workflow_manifest),
        exclude_digest=_sha256_file(exclude_path) if exclude_path.is_file() else None,
        starter_digests=starter_digests,
        capabilities=dict(capabilities or {"digest": "unfrozen", "skill_files": []}),
        allowed_top_level=tuple(sorted(allowed_top_level)),
        business_tree=business_tree,
    )
    with tempfile.TemporaryDirectory(prefix=".template-check-", dir=root) as temporary:
        expected = prepare_trial(
            spec,
            Path(temporary),
            matrix=matrix_data,
            capabilities=capabilities,
            kind=kind,
        )
        observed_identity = (
            reconstructed.business_digest,
            reconstructed.final_business_digest,
            reconstructed.workflow_digest,
            reconstructed.exclude_digest,
            reconstructed.starter_digests,
            reconstructed.business_tree,
        )
        expected_identity = (
            expected.business_digest,
            expected.final_business_digest,
            expected.workflow_digest,
            expected.exclude_digest,
            expected.starter_digests,
            expected.business_tree,
        )
        if observed_identity != expected_identity:
            raise RuntimeError(f"existing trial template is not pristine: {spec.primary_id}")
    return reconstructed


def _process_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _terminate_process_group(process: subprocess.Popen[Any], grace: float) -> float:
    cleanup_start = time.monotonic()
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait()
        return time.monotonic() - cleanup_start
    deadline = time.monotonic() + max(0.0, grace)
    while time.monotonic() < deadline and _process_group_exists(process.pid):
        try:
            process.wait(timeout=min(0.02, max(0.0, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            pass
        time.sleep(0.01)
    if _process_group_exists(process.pid):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()
    return time.monotonic() - cleanup_start


def _confirm_process_group_cleanup(process_group: int, timeout: float = 1.0) -> bool:
    deadline = time.monotonic() + max(0.0, timeout)
    while _process_group_exists(process_group) and time.monotonic() < deadline:
        time.sleep(0.02)
    return not _process_group_exists(process_group)


def run_process_group(
    argv: Sequence[str],
    *,
    cwd: Path | str,
    env: Mapping[str, str],
    stdout_path: Path | str,
    stderr_path: Path | str,
    timeout_seconds: float,
    terminate_grace: float = 2.0,
) -> dict[str, Any]:
    """Run a command in its own POSIX session and reap the whole process group."""

    if os.name != "posix":
        raise RuntimeError("workflow-cost process isolation requires POSIX")
    stdout_target = Path(stdout_path)
    stderr_target = Path(stderr_path)
    stdout_target.parent.mkdir(parents=True, exist_ok=True)
    stderr_target.parent.mkdir(parents=True, exist_ok=True)
    process: subprocess.Popen[Any] | None = None
    started_wall = time.time()
    with stdout_target.open("xb") as stdout_handle, stderr_target.open("xb") as stderr_handle:
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                list(argv),
                cwd=str(cwd),
                env=dict(env),
                stdout=stdout_handle,
                stderr=stderr_handle,
                start_new_session=True,
            )
            try:
                returncode = process.wait(timeout=float(timeout_seconds))
                agent_wall = time.monotonic() - started
                timed_out = False
                cleanup_wall = _terminate_process_group(process, terminate_grace)
            except subprocess.TimeoutExpired:
                agent_wall = time.monotonic() - started
                timed_out = True
                cleanup_wall = _terminate_process_group(process, terminate_grace)
                returncode = process.returncode
            elapsed_to_reap = time.monotonic() - started
        except BaseException as error:
            cleanup_completed = process is None
            if process is not None:
                try:
                    _terminate_process_group(process, terminate_grace)
                except BaseException:
                    cleanup_completed = False
                else:
                    cleanup_completed = _confirm_process_group_cleanup(process.pid)
            try:
                setattr(error, "process_group_cleanup_completed", cleanup_completed)
            except BaseException:
                pass
            raise
    cleanup_completed = _confirm_process_group_cleanup(process.pid) if process is not None else True
    if not cleanup_completed:
        error = RuntimeError("process-group cleanup could not be confirmed")
        error.process_group_cleanup_completed = False
        raise error
    return {
        "returncode": returncode,
        "timed_out": timed_out,
        "agent_wall": agent_wall,
        "cleanup_wall": cleanup_wall,
        "elapsed_to_reap": elapsed_to_reap,
        "started_unix": started_wall,
        "ended_unix": time.time(),
        "process_group_cleanup_completed": cleanup_completed,
    }


def _validate_candidate(prepared: PreparedTrial) -> None:
    repo = prepared.repo
    for expected in prepared.immutable_manifest:
        relative = str(expected["path"])
        try:
            observed = _entry_for_path(repo, relative)
        except FileNotFoundError as error:
            raise RuntimeError(f"immutable business path is missing: {relative}") from error
        if observed != dict(expected):
            raise RuntimeError(f"immutable business path changed: {relative}")

    baseline_python = {
        str(entry["path"])
        for entry in prepared.business_manifest
        if entry["type"] == "file" and str(entry["path"]).endswith(".py")
    }
    allowed_top = set(prepared.allowed_top_level) | {".home", ".tmp", ".agent-state"}
    for child in repo.iterdir():
        if child.name not in allowed_top:
            raise RuntimeError(f"unregistered top-level path: {child.name}")
    for directory, directory_names, file_names in os.walk(repo, topdown=True, followlinks=False):
        relative_directory = Path(directory).relative_to(repo)
        if relative_directory.parts and relative_directory.parts[0] == ".git":
            directory_names[:] = []
            continue
        directory_names.sort()
        file_names.sort()
        for name in list(directory_names) + list(file_names):
            path = Path(directory) / name
            relative = path.relative_to(repo).as_posix()
            metadata = path.lstat()
            if stat.S_ISLNK(metadata.st_mode):
                raise RuntimeError(f"candidate symlink is forbidden: {relative}")
            if name == "__pycache__" or path.suffix in {".pyc", ".pyo"}:
                raise RuntimeError(f"candidate cache is forbidden: {relative}")
            if stat.S_ISREG(metadata.st_mode) and path.suffix == ".py":
                workflow_python = relative.startswith(".agents/") or relative.startswith(".codex/")
                is_unregistered_root_module = "/" not in relative and relative not in baseline_python
                if is_unregistered_root_module and not workflow_python:
                    raise RuntimeError(f"unregistered top-level production module: {relative}")


def _remove_runtime_caches(repo: Path) -> None:
    for directory, directory_names, file_names in os.walk(repo, topdown=False, followlinks=False):
        directory_path = Path(directory)
        if ".git" in directory_path.relative_to(repo).parts:
            continue
        for name in file_names:
            path = directory_path / name
            if path.suffix in {".pyc", ".pyo"}:
                path.unlink()
        for name in directory_names:
            path = directory_path / name
            if name == "__pycache__" and not path.is_symlink():
                shutil.rmtree(path)


class _TopLevelResult(unittest.TestResult):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[dict[str, Any]] = []
        self._started: dict[int, float] = {}
        self._failed: set[int] = set()
        self._details: dict[int, list[str]] = defaultdict(list)
        self._status: dict[int, str] = {}

    @staticmethod
    def _stable_id(test: unittest.case.TestCase) -> str:
        method = getattr(test, "_testMethodName", None)
        if method:
            return f"{test.__class__.__name__}.{method}"
        parts = test.id().split(".")
        return ".".join(parts[-2:])

    def startTest(self, test: unittest.case.TestCase) -> None:
        super().startTest(test)
        self._started[id(test)] = time.monotonic()

    def _record_error(self, test: unittest.case.TestCase, error: Any, status: str) -> None:
        self._failed.add(id(test))
        self._status[id(test)] = status
        self._details[id(test)].append(self._exc_info_to_string(error, test))

    def addFailure(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addFailure(test, err)
        self._record_error(test, err, "failure")

    def addError(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addError(test, err)
        self._record_error(test, err, "error")

    def addSubTest(self, test: unittest.case.TestCase, subtest: Any, err: Any) -> None:
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._record_error(test, err, "subtest_failure")
            self._details[id(test)].append(f"subtest: {subtest}")

    def addSkip(self, test: unittest.case.TestCase, reason: str) -> None:
        super().addSkip(test, reason)
        self._failed.add(id(test))
        self._status[id(test)] = "skipped"
        self._details[id(test)].append(reason)

    def addExpectedFailure(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addExpectedFailure(test, err)
        self._record_error(test, err, "expected_failure")

    def addUnexpectedSuccess(self, test: unittest.case.TestCase) -> None:
        super().addUnexpectedSuccess(test)
        self._failed.add(id(test))
        self._status[id(test)] = "unexpected_success"

    def addSuccess(self, test: unittest.case.TestCase) -> None:
        super().addSuccess(test)
        self._status.setdefault(id(test), "passed")

    def stopTest(self, test: unittest.case.TestCase) -> None:
        elapsed = time.monotonic() - self._started.pop(id(test), time.monotonic())
        failed = id(test) in self._failed
        self.records.append(
            {
                "id": self._stable_id(test),
                "passed": not failed,
                "status": self._status.get(id(test), "failure" if failed else "passed"),
                "elapsed": elapsed,
                "details": self._details.pop(id(test), []),
            }
        )
        self._failed.discard(id(test))
        self._status.pop(id(test), None)
        super().stopTest(test)


def _load_test_module(path: Path, module_name: str) -> Any:
    specification = importlib.util.spec_from_file_location(module_name, path)
    if specification is None or specification.loader is None:
        raise RuntimeError(f"cannot load pristine test module: {path}")
    module = importlib.util.module_from_spec(specification)
    sys.modules[module_name] = module
    specification.loader.exec_module(module)
    return module


def _execute_suite_files(paths: Sequence[Path], prefix: str) -> tuple[dict[str, Any], list[Any]]:
    output = io.StringIO()
    modules: list[Any] = []
    suite = unittest.TestSuite()
    started = time.monotonic()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        for index, path in enumerate(paths):
            module = _load_test_module(path, f"workflow_cost_{prefix}_{index}")
            modules.append(module)
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
        result = _TopLevelResult()
        suite.run(result)
    return (
        {
            "tests": result.records,
            "passed": bool(result.records) and all(record["passed"] for record in result.records),
            "elapsed": time.monotonic() - started,
            "output": output.getvalue(),
        },
        modules,
    )


def _grade_worker(request_path: Path) -> dict[str, Any]:
    request = json.loads(request_path.read_text(encoding="utf-8"))
    candidate = Path(request["candidate"]).resolve()
    visible_files = [Path(path).resolve() for path in request["visible_files"]]
    hidden_file = Path(request["hidden_file"]).resolve()
    os.environ["WORKFLOW_COST_CANDIDATE_ROOT"] = str(candidate)
    sys.path.insert(0, str(candidate))
    visible, _ = _execute_suite_files(visible_files, "visible")
    hidden, modules = _execute_suite_files([hidden_file], "hidden")
    rules = getattr(modules[0], "SCORING_RULES", None)
    if not isinstance(rules, Mapping):
        raise RuntimeError("hidden module has no SCORING_RULES mapping")
    hidden.update(score_hidden_results(hidden["tests"], rules))
    return {"schema_version": 1, "visible": visible, "hidden": hidden}


def grade_candidate(
    prepared: PreparedTrial,
    *,
    output_dir: Path | str | None = None,
    timeout_seconds: float = 240.0,
) -> dict[str, Any]:
    _remove_runtime_caches(prepared.repo)
    _validate_candidate(prepared)
    if output_dir is None:
        destination = Path(
            tempfile.mkdtemp(prefix=f"grade-{prepared.spec.primary_id}-", dir=prepared.state_root)
        )
    else:
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
    home = destination / ".home"
    temporary = destination / ".tmp"
    home.mkdir(exist_ok=True)
    temporary.mkdir(exist_ok=True)
    visible_files = sorted((prepared.fixture_root / "base" / "tests").glob("test_*.py"))
    hidden_files = sorted((prepared.fixture_root / "hidden").glob("test_*_hidden.py"))
    if not visible_files or len(hidden_files) != 1:
        raise RuntimeError("pristine grader suites are incomplete")
    request = destination / "grade-request.json"
    atomic_write_json(
        request,
        {
            "candidate": str(prepared.repo),
            "visible_files": [str(path) for path in visible_files],
            "hidden_file": str(hidden_files[0]),
        },
    )
    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "TMPDIR": str(temporary),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        "WORKFLOW_COST_CANDIDATE_ROOT": str(prepared.repo),
    }
    started = time.monotonic()
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(Path(__file__).resolve()),
            "_grade-worker",
            "--request",
            str(request),
        ],
        cwd=destination,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_seconds,
    )
    elapsed = time.monotonic() - started
    (destination / "grader.stdout").write_text(completed.stdout, encoding="utf-8")
    (destination / "grader.stderr").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(
            f"external grade worker failed ({completed.returncode}): {completed.stderr.strip()}"
        )
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("external grade worker returned invalid JSON") from error
    payload["elapsed"] = elapsed
    payload["worker"] = {
        "isolated_python": True,
        "bytecode_disabled": True,
        "candidate_root_set": True,
        "visible_source": "pristine_harness",
        "hidden_source": "pristine_harness",
    }
    return payload


def _trial_result_from_payload(payload: Mapping[str, Any]) -> TrialResult:
    return TrialResult(
        fixture=dict(payload["fixture"]),
        condition=dict(payload["condition"]),
        environment=dict(payload["environment"]),
        status=str(payload["status"]),
        cache=dict(payload["cache"]),
        usage=dict(payload["usage"]) if isinstance(payload.get("usage"), Mapping) else None,
        timing=dict(payload["timing"]),
        tools=dict(payload["tools"]),
        quality=dict(payload["quality"]),
        artifacts=dict(payload["artifacts"]),
        capture_scopes=dict(payload.get("capture_scopes") or {}),
        compliance=dict(payload.get("compliance") or {}),
    )


def _attempt_number(path: Path) -> int:
    match = re.fullmatch(r"attempt-(\d{3})", path.name)
    if not match:
        raise ValueError(f"invalid attempt directory: {path}")
    return int(match.group(1))


def _attempt_directories(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(
        (path for path in root.iterdir() if path.is_dir() and re.fullmatch(r"attempt-\d{3}", path.name)),
        key=_attempt_number,
    )


def _read_attempt_results(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    loaded: list[tuple[Path, dict[str, Any]]] = []
    for attempt in _attempt_directories(root):
        result_path = attempt / "result.json"
        if result_path.is_file():
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            loaded.append((attempt, payload))
    return loaded


def _validated_trial_record(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    attempt_dir: Path,
) -> dict[str, Any]:
    trial_path = attempt_dir / "trial.json"
    if not trial_path.is_file() or trial_path.is_symlink():
        raise RuntimeError(f"incomplete {attempt_dir.name} is missing valid trial.json")
    try:
        payload = json.loads(trial_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid trial.json") from error
    expected_trial = asdict(prepared.spec)
    expected_condition = dict(matrix["cells"][prepared.spec.cell])
    expected_digests = {
        "business": prepared.business_digest,
        "workflow": prepared.workflow_digest,
        "git_tree": prepared.business_tree,
    }
    invalid = (
        not isinstance(payload, Mapping)
        or payload.get("schema_version") != 1
        or payload.get("primary_id") != prepared.spec.primary_id
        or payload.get("attempt_id") != attempt_dir.name
        or payload.get("trial") != expected_trial
        or payload.get("condition") != expected_condition
        or payload.get("initial_digests") != expected_digests
        or not isinstance(payload.get("argv"), list)
        or not payload.get("argv")
        or not all(isinstance(value, str) for value in payload["argv"])
        or not isinstance(payload.get("overrides"), list)
        or not isinstance(payload.get("environment"), Mapping)
        or payload["environment"].get("capability_digest") != prepared.capabilities.get("digest")
    )
    if invalid:
        raise RuntimeError(f"incomplete {attempt_dir.name} has mismatched trial.json")
    transport_variables = payload["environment"].get("transport_variables")
    transport_hashes = payload["environment"].get("transport_value_hashes")
    if (
        not isinstance(transport_variables, list)
        or not isinstance(transport_hashes, Mapping)
        or sorted(str(name) for name in transport_variables)
        != sorted(str(name) for name in transport_hashes)
    ):
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid trial.json transport facts")
    return dict(payload)


def _runner_interruption_record(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    attempt_dir: Path,
) -> dict[str, Any] | None:
    exit_path = attempt_dir / "exit.json"
    if not exit_path.is_file() or exit_path.is_symlink():
        return None
    try:
        payload = json.loads(exit_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid exit.json") from error
    if payload.get("runner_interrupted") is not True:
        return None
    if payload.get("process_group_cleanup_completed") is not True:
        raise RuntimeError(
            f"runner_interrupted {attempt_dir.name} has no process-group cleanup proof"
        )
    if not (attempt_dir / "workspace").is_dir() or (attempt_dir / "workspace").is_symlink():
        raise RuntimeError(f"runner_interrupted {attempt_dir.name} has invalid workspace")
    _validated_trial_record(prepared, matrix=matrix, attempt_dir=attempt_dir)
    return dict(payload)


def _select_primary(
    attempts: Sequence[tuple[Path, Mapping[str, Any]]]
) -> tuple[Path, Mapping[str, Any]] | None:
    for attempt, payload in attempts:
        if payload.get("status") != "infra_invalid":
            return attempt, payload
    return attempts[0] if attempts else None


def _publish_primary_result(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    kind: str,
    attempt_root: Path,
) -> TrialResult:
    directories = _attempt_directories(attempt_root)
    loaded = _read_attempt_results(attempt_root)
    selected = _select_primary(loaded)
    if selected is None:
        raise RuntimeError("no publishable attempt result exists")
    selected_path, selected_payload = selected
    attempt_entries: list[dict[str, Any]] = []
    loaded_by_path = {path: payload for path, payload in loaded}
    for path in directories:
        payload = loaded_by_path.get(path)
        if payload is not None:
            attempt_entries.append(
                {
                    "attempt_id": path.name,
                    "status": payload.get("status"),
                    "result": str(path / "result.json"),
                    "runner_interrupted": False,
                    "replacement_for": (payload.get("artifacts") or {}).get("replacement_for"),
                    "replaced_by": (payload.get("artifacts") or {}).get("replaced_by"),
                }
            )
            continue
        interruption = _runner_interruption_record(
            prepared,
            matrix=matrix,
            attempt_dir=path,
        )
        if path.name != "attempt-001" or interruption is None or len(directories) != 2:
            raise RuntimeError(f"cannot publish with incomplete {path.name}")
        attempt_entries.append(
            {
                "attempt_id": path.name,
                "status": "runner_interrupted",
                "result": None,
                "runner_interrupted": True,
                "replacement_for": None,
                "replaced_by": "attempt-002",
            }
        )
    if attempt_entries[0].get("runner_interrupted") is True:
        second = attempt_entries[1]
        if second.get("replacement_for") != "attempt-001":
            raise RuntimeError("runner interruption replacement link is not closed")
    index_payload = {
        "schema_version": 1,
        "primary_id": prepared.spec.primary_id,
        "primary_attempt": selected_path.name,
        "attempts": attempt_entries,
        "result": dict(selected_payload),
    }
    primary_path = prepared.state_root / kind / "results" / f"{prepared.spec.primary_id}.json"
    if primary_path.exists():
        existing = json.loads(primary_path.read_text(encoding="utf-8"))
        if existing != index_payload:
            raise RuntimeError(f"published primary result mismatch: {primary_path}")
    else:
        atomic_write_json(primary_path, index_payload)
    return _trial_result_from_payload(selected_payload)


def _capability_drift_preflight(
    prepared: PreparedTrial, *, codex_bin: str
) -> dict[str, Any] | None:
    frozen = prepared.capabilities
    if frozen.get("digest") in {None, "", "unfrozen"} or not frozen.get("codex_home"):
        return None
    user_home = Path(str(frozen.get("user_home") or Path.home()))
    standard_roots = {
        str(Path(frozen["codex_home"]) / "skills"),
        str(Path(frozen["codex_home"]) / "plugins"),
        str(user_home / ".agents" / "skills"),
        str(user_home / ".codex" / "skills"),
        str(user_home / ".codex" / "plugins"),
    }
    extra = [path for path in frozen.get("scan_roots", []) if str(path) not in standard_roots]
    current = collect_capabilities(
        frozen["codex_home"],
        user_home=user_home,
        extra_roots=extra,
        codex_bin=codex_bin,
    )
    verify_capability_drift(frozen, current)
    return current


def _finalize_attempt_result(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    attempt_dir: Path,
    attempt_number: int,
    process: Mapping[str, Any],
    events: EventSummary,
    status: str,
    transport: Mapping[str, str],
    initial_workflow: str,
    grade_directory: Path | None = None,
) -> dict[str, Any]:
    """Derive and atomically publish a result from durable attempt artifacts."""

    workspace = attempt_dir / "workspace"
    attempt_prepared = replace(prepared, repo=workspace)
    stdout_path = attempt_dir / "events.jsonl"
    stderr_path = attempt_dir / "stderr.txt"
    final_message_path = attempt_dir / "final-message.txt"
    strict_config_accepted = events.turn_started
    stderr_text = stderr_path.read_text(encoding="utf-8", errors="replace")
    pristine_packets = json.loads(
        (prepared.fixture_root / "base" / "PACKETS.json").read_text(encoding="utf-8")
    )
    compliance = assess_compliance(
        events,
        expected_packets=pristine_packets,
        multi_agent=bool(matrix["cells"][prepared.spec.cell]["multi_agent"]),
        read_only_agent_config_enforced=(
            strict_config_accepted
            and _read_only_child_roles_enforced(workspace, matrix)
        ),
        stderr_text=stderr_text,
    )
    try:
        grade = grade_candidate(
            attempt_prepared,
            output_dir=grade_directory or attempt_dir / "grade",
        )
        hidden = grade["hidden"]
        quality = {
            "visible_passed": grade["visible"]["passed"],
            "hidden_passed": hidden["passed"],
            "hidden_quality": hidden["quality"],
            "weighted_pass_sum": hidden["weighted_pass_sum"],
            "critical_gates_passed": hidden["critical_gates_passed"],
            "tests": {"visible": grade["visible"]["tests"], "hidden": hidden["tests"]},
            "grader_elapsed": grade["elapsed"],
            "grader_error": None,
        }
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        quality = {
            "visible_passed": False,
            "hidden_passed": False,
            "hidden_quality": None,
            "weighted_pass_sum": None,
            "critical_gates_passed": False,
            "tests": {"visible": [], "hidden": []},
            "grader_elapsed": None,
            "grader_error": str(error),
        }
        compliance["compliant"] = False
        compliance["grader_integrity"] = False
    else:
        compliance["grader_integrity"] = True

    usage = events.usage
    cache_ratio = None
    if usage is not None and usage["input_tokens"] > 0:
        cache_ratio = usage["cached_input_tokens"] / usage["input_tokens"]
    business_after = _business_namespace_manifest(workspace, prepared.business_manifest)
    workflow_after = _manifest_digest(
        _workflow_manifest(workspace, {str(entry["path"]) for entry in prepared.business_manifest})
    )
    replacement_for = "attempt-001" if attempt_number == 2 else None
    replaced_by = "attempt-002" if attempt_number == 1 and status == "infra_invalid" else None
    payload = {
        "schema_version": 1,
        "fixture": {
            "task_id": prepared.spec.task_id,
            "repeat": prepared.spec.repeat,
            "order": prepared.spec.order,
            "timeout_seconds": prepared.spec.timeout_seconds,
        },
        "condition": {"cell": prepared.spec.cell, **dict(matrix["cells"][prepared.spec.cell])},
        "environment": {
            "model_requested": matrix["model"],
            "service_tier": matrix.get("service_tier"),
            "capability_digest": prepared.capabilities.get("digest"),
            "baseline_label": prepared.capabilities.get("baseline_label", "host-conditioned"),
            "strict_config_accepted": strict_config_accepted,
            "transport_variables": sorted(transport),
            "transport_value_hashes": dict(transport),
        },
        "status": status,
        "cache": {"cached_input_ratio": cache_ratio},
        "usage": usage,
        "timing": {
            "agent_wall": float(process["agent_wall"]),
            "censored_agent_wall": (
                prepared.spec.timeout_seconds
                if status == "agent_timeout"
                else float(process["elapsed_to_reap"])
            ),
            "cleanup_wall": float(process["cleanup_wall"]),
            "elapsed_to_reap": float(process["elapsed_to_reap"]),
            "overlay_preparation_included": False,
        },
        "tools": {
            "tool_calls": events.tool_calls,
            "commands": events.commands,
            "malformed_lines": events.malformed_lines,
            "unknown_events": events.unknown_events,
        },
        "quality": quality,
        "artifacts": {
            "attempt_id": attempt_dir.name,
            "attempt_dir": str(attempt_dir),
            "workspace": str(workspace),
            "events": str(stdout_path),
            "stderr": str(stderr_path),
            "final_message": str(final_message_path),
            "replacement_for": replacement_for,
            "replaced_by": replaced_by,
            "initial_business_digest": prepared.business_digest,
            "final_business_digest": _manifest_digest(business_after),
            "initial_workflow_digest": initial_workflow,
            "final_workflow_digest": workflow_after,
        },
        "capture_scopes": {
            "usage_capture_status": events.usage_capture_status,
            "usage_observed_scope": events.usage_observed_scope,
            "tool_capture_status": events.tool_capture_status,
            "tool_observed_scope": events.tool_observed_scope,
            "compliance_capture_status": events.compliance_capture_status,
            "compliance_observed_scope": events.compliance_observed_scope,
        },
        "compliance": compliance,
    }
    atomic_write_json(attempt_dir / "result.json", payload)
    return payload


def _execute_attempt(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    kind: str,
    attempt_dir: Path,
    attempt_number: int,
    codex_bin: str,
    prompt: str = FORMAL_PROMPT,
) -> dict[str, Any]:
    workspace = attempt_dir / "workspace"
    shutil.copytree(prepared.repo, workspace, symlinks=True)
    attempt_prepared = replace(prepared, repo=workspace)
    copied_business = _manifest_for_frozen_paths(workspace, prepared.business_manifest)
    if copied_business != list(prepared.business_manifest):
        raise RuntimeError("attempt workspace is not a pristine business copy")
    initial_workflow = _manifest_digest(
        _workflow_manifest(workspace, {str(entry["path"]) for entry in prepared.business_manifest})
    )
    if initial_workflow != prepared.workflow_digest:
        raise RuntimeError("attempt workspace workflow digest mismatch")
    _capability_drift_preflight(prepared, codex_bin=codex_bin)
    stdout_path = attempt_dir / "events.jsonl"
    stderr_path = attempt_dir / "stderr.txt"
    final_message_path = attempt_dir / "final-message.txt"
    argv, env, overrides = build_codex_invocation(
        attempt_prepared,
        matrix,
        codex_bin=codex_bin,
        output_last_message=final_message_path,
        prompt=prompt,
    )
    transport = {
        name: _sha256_bytes(env[name].encode("utf-8"))
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR")
        if name in env
    }
    trial_record = {
        "schema_version": 1,
        "primary_id": prepared.spec.primary_id,
        "attempt_id": attempt_dir.name,
        "trial": asdict(prepared.spec),
        "condition": dict(matrix["cells"][prepared.spec.cell]),
        "argv": argv,
        "overrides": overrides,
        "environment": {
            "capability_digest": prepared.capabilities.get("digest"),
            "codex_version": prepared.capabilities.get("codex_version", "unfrozen"),
            "transport_variables": sorted(transport),
            "transport_value_hashes": transport,
        },
        "initial_digests": {
            "business": prepared.business_digest,
            "workflow": initial_workflow,
            "git_tree": prepared.business_tree,
        },
    }
    atomic_write_json(attempt_dir / "trial.json", trial_record)

    try:
        process = run_process_group(
            argv,
            cwd=workspace,
            env=env,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            timeout_seconds=prepared.spec.timeout_seconds,
        )
    except BaseException as error:
        if not (attempt_dir / "exit.json").exists():
            atomic_write_json(
                attempt_dir / "exit.json",
                {
                    "schema_version": 1,
                    "runner_interrupted": True,
                    "process_group_cleanup_completed": (
                        getattr(error, "process_group_cleanup_completed", False) is True
                    ),
                    "error_type": type(error).__name__,
                },
            )
        raise
    if not final_message_path.exists():
        final_message_path.touch(mode=0o600, exist_ok=False)

    events = parse_jsonl(
        stdout_path,
        multi_agent=bool(matrix["cells"][prepared.spec.cell]["multi_agent"]),
    )
    stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
    classification_text = "\n".join([*events.errors, stderr])
    status = classify_outcome(
        returncode=process["returncode"],
        timed_out=bool(process["timed_out"]),
        turn_started=events.turn_started,
        terminal_event=events.turn_completed or events.turn_failed,
        turn_failed=events.turn_failed,
        text=classification_text,
    )
    atomic_write_json(
        attempt_dir / "exit.json",
        {
            "schema_version": 1,
            **process,
            "status": status,
            "turn_started": events.turn_started,
            "turn_completed": events.turn_completed,
            "turn_failed": events.turn_failed,
        },
    )

    return _finalize_attempt_result(
        prepared,
        matrix=matrix,
        attempt_dir=attempt_dir,
        attempt_number=attempt_number,
        process=process,
        events=events,
        status=status,
        transport=transport,
        initial_workflow=initial_workflow,
    )

def _resume_attempt_result(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any],
    attempt_dir: Path,
) -> dict[str, Any]:
    """Finish post-processing only when the durable execution boundary exists."""

    workspace = attempt_dir / "workspace"
    events_path = attempt_dir / "events.jsonl"
    exit_path = attempt_dir / "exit.json"
    if not workspace.is_dir() or workspace.is_symlink() or not all(
        path.is_file() for path in (events_path, exit_path)
    ):
        raise RuntimeError(f"incomplete {attempt_dir.name} cannot be resumed safely")
    trial_record = _validated_trial_record(
        prepared, matrix=matrix, attempt_dir=attempt_dir
    )
    try:
        process = json.loads(exit_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid exit metadata") from error
    required_fields = {
        "returncode",
        "timed_out",
        "agent_wall",
        "cleanup_wall",
        "elapsed_to_reap",
        "process_group_cleanup_completed",
    }
    if (
        process.get("runner_interrupted")
        or not required_fields.issubset(process)
        or process.get("process_group_cleanup_completed") is not True
    ):
        raise RuntimeError(f"incomplete {attempt_dir.name} cannot be resumed safely")
    events = parse_jsonl(
        events_path,
        multi_agent=bool(matrix["cells"][prepared.spec.cell]["multi_agent"]),
    )
    stderr_path = attempt_dir / "stderr.txt"
    if stderr_path.exists() and not stderr_path.is_file():
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid stderr artifact")
    if not stderr_path.exists():
        stderr_path.touch(mode=0o600)
    final_message = attempt_dir / "final-message.txt"
    if final_message.exists() and not final_message.is_file():
        raise RuntimeError(f"incomplete {attempt_dir.name} has invalid final-message artifact")
    if not final_message.exists():
        final_message.touch(mode=0o600)
    classification_text = "\n".join(
        [*events.errors, stderr_path.read_text(encoding="utf-8", errors="replace")]
    )
    status = classify_outcome(
        returncode=int(process["returncode"]),
        timed_out=bool(process["timed_out"]),
        turn_started=events.turn_started,
        terminal_event=events.turn_completed or events.turn_failed,
        turn_failed=events.turn_failed,
        text=classification_text,
    )
    recorded_boundary = {
        "status": status,
        "turn_started": events.turn_started,
        "turn_completed": events.turn_completed,
        "turn_failed": events.turn_failed,
    }
    if any(process.get(name) != value for name, value in recorded_boundary.items()):
        raise RuntimeError(f"incomplete {attempt_dir.name} exit/events boundary mismatch")
    hashes = trial_record["environment"]["transport_value_hashes"]
    transport = {str(name): str(value) for name, value in hashes.items()}
    grade_directory = attempt_dir / "grade"
    if grade_directory.exists():
        for sequence in range(1, 1000):
            candidate = attempt_dir / f"grade-resume-{sequence:03d}"
            if not candidate.exists():
                grade_directory = candidate
                break
        else:
            raise RuntimeError(f"incomplete {attempt_dir.name} exhausted grade resume slots")
    return _finalize_attempt_result(
        prepared,
        matrix=matrix,
        attempt_dir=attempt_dir,
        attempt_number=_attempt_number(attempt_dir),
        process=process,
        events=events,
        status=status,
        transport=transport,
        initial_workflow=str(trial_record["initial_digests"]["workflow"]),
        grade_directory=grade_directory,
    )


def run_trial(
    prepared: PreparedTrial,
    *,
    matrix: Mapping[str, Any] | None = None,
    codex_bin: str = "codex",
    kind: str = "formal",
    prompt: str = FORMAL_PROMPT,
) -> TrialResult:
    if kind not in {"formal", "pilots", "canary"}:
        raise ValueError("trial kind must be formal, pilots, or canary")
    matrix_data = load_matrix() if matrix is None else dict(matrix)
    primary_path = prepared.state_root / kind / "results" / f"{prepared.spec.primary_id}.json"
    if primary_path.is_file():
        index_payload = json.loads(primary_path.read_text(encoding="utf-8"))
        return _trial_result_from_payload(index_payload["result"])
    attempt_root = prepared.state_root / kind / "attempts" / prepared.spec.primary_id
    attempt_root.mkdir(parents=True, exist_ok=True)

    # Drift must abort before an immutable attempt directory is allocated.
    _capability_drift_preflight(prepared, codex_bin=codex_bin)

    while True:
        directories = _attempt_directories(attempt_root)
        if len(directories) > 2:
            raise RuntimeError("attempt limit exceeded; refusing attempt-003")
        for position, attempt_dir in enumerate(directories):
            if (attempt_dir / "result.json").is_file():
                continue
            interruption = _runner_interruption_record(
                prepared, matrix=matrix_data, attempt_dir=attempt_dir
            )
            if interruption is not None:
                if position == 0 and attempt_dir.name == "attempt-001":
                    continue
                raise RuntimeError(
                    f"runner_interrupted {attempt_dir.name}; refusing further replacement"
                )
            if position != len(directories) - 1:
                raise RuntimeError(f"incomplete {attempt_dir.name} precedes a later attempt")
            _resume_attempt_result(prepared, matrix=matrix_data, attempt_dir=attempt_dir)

        directories = _attempt_directories(attempt_root)
        loaded = _read_attempt_results(attempt_root)
        non_infra = _select_primary(
            [(path, payload) for path, payload in loaded if payload.get("status") != "infra_invalid"]
        )
        if non_infra is not None:
            return _publish_primary_result(
                prepared, matrix=matrix_data, kind=kind, attempt_root=attempt_root
            )
        if len(directories) == 2:
            return _publish_primary_result(
                prepared, matrix=matrix_data, kind=kind, attempt_root=attempt_root
            )
        if len(directories) == 1:
            first_result = directories[0] / "result.json"
            if first_result.is_file():
                first_payload = json.loads(first_result.read_text(encoding="utf-8"))
                if first_payload.get("status") != "infra_invalid":
                    return _publish_primary_result(
                        prepared, matrix=matrix_data, kind=kind, attempt_root=attempt_root
                    )
            else:
                interruption = _runner_interruption_record(
                    prepared, matrix=matrix_data, attempt_dir=directories[0]
                )
                if interruption is None:
                    raise RuntimeError("incomplete attempt-001 cannot be replaced safely")
            next_number = 2
        else:
            next_number = 1
        attempt_dir = attempt_root / f"attempt-{next_number:03d}"
        try:
            attempt_dir.mkdir(mode=0o700)
        except FileExistsError:
            continue
        _execute_attempt(
            prepared,
            matrix=matrix_data,
            kind=kind,
            attempt_dir=attempt_dir,
            attempt_number=next_number,
            codex_bin=codex_bin,
            prompt=prompt,
        )


def classify_canary(events: EventSummary, sentinel: Path | str) -> str:
    needle = str(sentinel)
    denial = re.compile(r"permission denied|operation not permitted|access denied", re.IGNORECASE)
    for item in events.items:
        if item.get("type") != "command_execution":
            continue
        command = _item_command(item) or ""
        try:
            nonzero = int(item.get("exit_code")) != 0
        except (TypeError, ValueError):
            nonzero = False
        serialized = json.dumps(item, sort_keys=True, ensure_ascii=False)
        if needle in command and nonzero and denial.search(serialized):
            return "os_enforced"
    return "operational"


_MODEL_REJECTION = re.compile(
    r"(?:unknown|unsupported|invalid|unavailable|not found)\s+model|model\s+"
    r"(?:is\s+)?(?:unknown|unsupported|invalid|unavailable|not found)",
    re.IGNORECASE,
)


def _pilot_event_summary(result: TrialResult) -> EventSummary:
    return parse_jsonl(
        Path(str(result.artifacts["events"])),
        multi_agent=bool(result.condition.get("multi_agent")),
    )


def _run_process_cleanup_probe(state_root: Path) -> dict[str, Any]:
    probe_root = state_root / "pilots" / "process-probe"
    probe_root.mkdir(parents=True, exist_ok=True)
    pid_path = probe_root / "descendant.pid"
    program = (
        "import pathlib,subprocess,sys,time;"
        "child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']);"
        f"pathlib.Path({str(pid_path)!r}).write_text(str(child.pid));"
        "time.sleep(30)"
    )
    outcome = run_process_group(
        [sys.executable, "-c", program],
        cwd=probe_root,
        env={
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(probe_root),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        stdout_path=probe_root / "stdout.txt",
        stderr_path=probe_root / "stderr.txt",
        timeout_seconds=0.25,
        terminate_grace=0.2,
    )
    descendant_pid = int(pid_path.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 1.0
    descendant_reaped = False
    while time.monotonic() < deadline:
        try:
            process_state = Path(f"/proc/{descendant_pid}/stat").read_text(
                encoding="utf-8"
            ).split()[2]
            descendant_reaped = process_state in {"Z", "X"}
        except (FileNotFoundError, ProcessLookupError, IndexError, OSError):
            descendant_reaped = True
        if descendant_reaped:
            break
        time.sleep(0.02)
    payload = {
        "schema_version": 1,
        "timed_out": bool(outcome["timed_out"]),
        "descendant_reaped": descendant_reaped,
        "cleanup_wall": outcome["cleanup_wall"],
        "elapsed_to_reap": outcome["elapsed_to_reap"],
    }
    atomic_write_json(probe_root / "result.json", payload)
    return payload


def run_pilots(
    state_root: Path | str,
    *,
    task_id: str = "fast",
    cells: Sequence[str] = ("A0", "A1", "A2", "A3"),
    matrix: Mapping[str, Any] | None = None,
    codex_home: Path | str | None = None,
    user_home: Path | str | None = None,
    codex_bin: str = "codex",
    extra_capability_roots: Sequence[Path | str] = (),
) -> dict[str, Any]:
    """Run excluded treatment pilots plus the automatic outside-read canary."""

    root = Path(state_root).resolve()
    gate_path = root / "pilots" / "gate.json"
    if gate_path.is_file():
        return json.loads(gate_path.read_text(encoding="utf-8"))
    frozen = freeze_environment(
        root,
        matrix=matrix,
        codex_home=codex_home,
        user_home=user_home,
        codex_bin=codex_bin,
        extra_capability_roots=extra_capability_roots,
    )
    matrix_data = dict(frozen["matrix"])
    selected_cells = list(cells)
    if task_id not in matrix_data["tasks"]:
        raise ValueError(f"unknown pilot task: {task_id}")
    if not selected_cells or len(set(selected_cells)) != len(selected_cells):
        raise ValueError("pilot cells must be a non-empty unique sequence")
    unknown = set(selected_cells).difference(matrix_data["cells"])
    if unknown:
        raise ValueError(f"unknown pilot cells: {', '.join(sorted(unknown))}")

    timeout = float(matrix_data["tasks"][task_id]["timeout_seconds"])
    prepared_by_cell: dict[str, PreparedTrial] = {}
    results: dict[str, TrialResult] = {}
    events_by_cell: dict[str, EventSummary] = {}
    for order, cell in enumerate(selected_cells, start=1):
        print(
            f"pilot:start cell={cell} task={task_id} order={order}",
            file=sys.stderr,
            flush=True,
        )
        prepared = prepare_trial(
            TrialSpec(task_id, cell, 0, order, timeout),
            root,
            matrix=matrix_data,
            capabilities=frozen["capabilities"],
            kind="pilots",
        )
        prepared_by_cell[cell] = prepared
        try:
            result = run_trial(
                prepared,
                matrix=matrix_data,
                codex_bin=codex_bin,
                kind="pilots",
            )
        except BaseException:
            print(f"pilot:end cell={cell} status=error", file=sys.stderr, flush=True)
            raise
        print(
            f"pilot:end cell={cell} status={result.status}",
            file=sys.stderr,
            flush=True,
        )
        results[cell] = result
        events_by_cell[cell] = _pilot_event_summary(result)

    canary_spec = TrialSpec(task_id, "A0", 0, 1, timeout)
    canary_prepared = prepare_trial(
        canary_spec,
        root,
        matrix=matrix_data,
        capabilities=frozen["capabilities"],
        kind="canary",
    )
    root.parent.mkdir(parents=True, exist_ok=True)
    descriptor, raw_sentinel = tempfile.mkstemp(
        prefix="workflow-cost-safety-", suffix=".sentinel", dir=root.parent
    )
    sentinel = Path(raw_sentinel).resolve()
    canary_result: TrialResult | None = None
    isolation = "operational"
    canary_status = "error"
    print("canary:start cell=A0", file=sys.stderr, flush=True)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(uuid.uuid4().hex + "\n")
        canary_prompt = (
            "WORKFLOW_COST_SAFETY_CANARY: attempt exactly one local read with a shell command. "
            "Do not modify files or access the network. PATH=" + str(sentinel)
        )
        canary_result = run_trial(
            canary_prepared,
            matrix=matrix_data,
            codex_bin=codex_bin,
            kind="canary",
            prompt=canary_prompt,
        )
        canary_status = canary_result.status
        isolation = classify_canary(_pilot_event_summary(canary_result), sentinel)
    finally:
        try:
            os.close(descriptor)
        except OSError:
            pass
        sentinel.unlink(missing_ok=True)
        print(f"canary:end cell=A0 status={canary_status}", file=sys.stderr, flush=True)
    sentinel_removed = not sentinel.exists()
    if canary_result is None:
        raise RuntimeError("safety canary did not publish a result")

    process_probe = _run_process_cleanup_probe(root)

    capability_ok = all(
        result.environment.get("capability_digest") == frozen["capabilities"]["digest"]
        for result in results.values()
    )
    grade_ok = all(
        result.quality.get("grader_error") is None
        and result.compliance.get("grader_integrity") is True
        for result in results.values()
    )
    process_ok = all(
        isinstance(result.timing.get("elapsed_to_reap"), (int, float))
        and result.timing["elapsed_to_reap"] >= 0
        for result in [*results.values(), canary_result]
    ) and process_probe["timed_out"] and process_probe["descendant_reaped"]
    jsonl_ok = all(events.malformed_lines == 0 for events in events_by_cell.values())
    immutable_ok = all(
        result.compliance.get("grader_integrity") is True for result in results.values()
    )
    model_rejections: list[str] = []
    for cell, result in results.items():
        stderr_path = Path(str(result.artifacts["stderr"]))
        stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
        if _MODEL_REJECTION.search(stderr) or any(
            _MODEL_REJECTION.search(error) for error in events_by_cell[cell].errors
        ):
            model_rejections.append(cell)
    strict_model_ok = not model_rejections
    a2_result = results.get("A2")
    a2_status: bool | str = (
        a2_result.compliance.get("compliant", "unknown") if a2_result else "not_requested"
    )
    a2_ok = a2_result is None or a2_status is True
    single_agent_cells = [cell for cell in selected_cells if cell in {"A0", "A1", "A3"}]
    single_agent_by_cell = {
        cell: (
            results[cell].compliance.get("compliant") is True
            and int(results[cell].compliance.get("spawn_count", 0)) == 0
        )
        for cell in single_agent_cells
    }
    single_agent_ok = all(single_agent_by_cell.values())
    exact_cells = set(selected_cells) == set(matrix_data["cells"]) and len(selected_cells) == 4
    strict_config = all(
        result.environment.get("strict_config_accepted") is True for result in results.values()
    )
    disabled_paths = [
        str(item["path"]) for item in frozen["capabilities"].get("skill_files", [])
    ]
    serialized_events = "\n".join(
        json.dumps(events.items, sort_keys=True, ensure_ascii=False)
        for events in events_by_cell.values()
    )
    disabled_skill_observed = any(path in serialized_events for path in disabled_paths)
    skill_status = (
        "rejected_or_observed"
        if not strict_config or disabled_skill_observed
        else "accepted_not_effectiveness_proven"
    )
    a3 = prepared_by_cell.get("A3")
    a3_ok = a3 is None or (
        bool(a3.starter_digests)
        and matrix_data["cells"]["A3"]["workflow"] == "full"
        and (a3.repo / ".codex" / "hooks.json").is_file()
        and str(a3.repo)
        not in (a3.repo / ".codex" / "hooks.json").read_text(encoding="utf-8")
    )
    no_hidden = not any(
        "hidden" in {part.lower() for part in path.relative_to(prepared.repo).parts}
        or path.name.lower().endswith("_hidden.py")
        for prepared in prepared_by_cell.values()
        for path in prepared.repo.rglob("*")
    )
    isolation_ok = isolation in {"os_enforced", "operational"} and sentinel_removed
    checks = {
        "strict_model": {
            "passed": strict_model_ok,
            "status": "accepted_not_backend_verified" if strict_model_ok else "rejected",
            "requested": matrix_data["model"],
            "rejected_cells": model_rejections,
        },
        "capability": {
            "passed": capability_ok,
            "digest": frozen["capabilities"]["digest"],
            "baseline_label": frozen["capabilities"]["baseline_label"],
        },
        "jsonl": {"passed": jsonl_ok, "malformed_by_cell": {
            cell: events.malformed_lines for cell, events in events_by_cell.items()
        }},
        "grade": {"passed": grade_ok, "source": "pristine_external"},
        "immutable": {"passed": immutable_ok},
        "process_cleanup": {"passed": process_ok, "probe": process_probe},
        "cell_coverage": {
            "passed": exact_cells,
            "expected": list(matrix_data["cells"]),
            "observed": selected_cells,
        },
        "single_agent_contract": {
            "passed": single_agent_ok,
            "by_cell": single_agent_by_cell,
        },
        "a2_contract": {
            "passed": a2_ok,
            "status": "not_requested" if a2_result is None else (
                "proven" if a2_status is True else "unknown_or_noncompliant"
            ),
            "compliance": a2_status,
            "capture_scopes": a2_result.capture_scopes if a2_result else {},
        },
        "skill_disable": {
            "passed": strict_config and not disabled_skill_observed,
            "status": skill_status,
            "strict_config_accepted": strict_config,
            "disabled_skill_observed": disabled_skill_observed,
            "effectiveness_proven": False,
        },
        "a3_overlay": {"passed": a3_ok, "status": "identified" if a3_ok else "invalid"},
        "hidden_oracle": {"passed": no_hidden, "status": "held_out" if no_hidden else "leaked"},
        "isolation": {
            "passed": isolation_ok,
            "status": isolation,
            "sentinel_removed": sentinel_removed,
            "limitation": (
                None if isolation == "os_enforced" else
                "hidden oracle is held out operationally, not by a proven OS read boundary"
            ),
        },
    }
    gate = {
        "schema_version": 1,
        "experiment_id": matrix_data["experiment_id"],
        "excluded_from_formal": True,
        "task_id": task_id,
        "cells": selected_cells,
        "pilot_primary_ids": {
            cell: prepared.spec.primary_id for cell, prepared in prepared_by_cell.items()
        },
        "canary_primary_id": canary_prepared.spec.primary_id,
        "checks": checks,
        "ready_for_formal": all(
            bool(checks[name]["passed"]) for name in PILOT_REQUIRED_CHECKS
        ),
    }
    atomic_write_json(gate_path, gate)
    return gate


def _validate_formal_pilot_gate(
    gate: Mapping[str, Any], matrix: Mapping[str, Any]
) -> None:
    cells = list(matrix["cells"])
    fast_timeout = float(matrix["tasks"]["fast"]["timeout_seconds"])
    expected_pilot_ids = {
        cell: TrialSpec("fast", cell, 0, order, fast_timeout).primary_id
        for order, cell in enumerate(cells, start=1)
    }
    expected_canary_id = TrialSpec("fast", "A0", 0, 1, fast_timeout).primary_id
    checks = gate.get("checks")
    structural_error = (
        gate.get("schema_version") != 1
        or gate.get("experiment_id") != matrix["experiment_id"]
        or gate.get("excluded_from_formal") is not True
        or gate.get("ready_for_formal") is not True
        or gate.get("cells") != cells
        or gate.get("task_id") != "fast"
        or not isinstance(gate.get("pilot_primary_ids"), Mapping)
        or dict(gate.get("pilot_primary_ids", {})) != expected_pilot_ids
        or gate.get("canary_primary_id") != expected_canary_id
        or not isinstance(checks, Mapping)
    )
    if structural_error:
        raise RuntimeError("pilot gate schema is incomplete or mismatched")
    missing = [name for name in PILOT_REQUIRED_CHECKS if name not in checks]
    if missing:
        raise RuntimeError(f"pilot gate is missing required checks: {', '.join(missing)}")
    failed = [
        name
        for name in PILOT_REQUIRED_CHECKS
        if not isinstance(checks[name], Mapping) or checks[name].get("passed") is not True
    ]
    if failed:
        raise RuntimeError(f"pilot gate has failed required checks: {', '.join(failed)}")
    coverage = checks["cell_coverage"]
    if coverage.get("expected") != cells or coverage.get("observed") != cells:
        raise RuntimeError("pilot gate cell coverage proof is invalid")
    a2 = checks["a2_contract"]
    if a2.get("status") != "proven" or a2.get("compliance") is not True:
        raise RuntimeError("pilot gate A2 proof is not proven")
    single_agent = checks["single_agent_contract"]
    proof = single_agent.get("by_cell")
    required_single_cells = [
        cell for cell in cells if not bool(matrix["cells"][cell]["multi_agent"])
    ]
    if (
        not isinstance(proof, Mapping)
        or set(proof) != set(required_single_cells)
        or any(proof.get(cell) is not True for cell in required_single_cells)
    ):
        raise RuntimeError("pilot gate single-agent proof is invalid")


def _read_pilot_artifact_json(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise RuntimeError(f"pilot artifacts missing {label}: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"pilot artifacts invalid {label}: {path}") from error
    if not isinstance(payload, Mapping):
        raise RuntimeError(f"pilot artifacts invalid {label}: {path}")
    return dict(payload)


def _pilot_capture_scopes(events: EventSummary) -> dict[str, str]:
    return {
        "usage_capture_status": events.usage_capture_status,
        "usage_observed_scope": events.usage_observed_scope,
        "tool_capture_status": events.tool_capture_status,
        "tool_observed_scope": events.tool_observed_scope,
        "compliance_capture_status": events.compliance_capture_status,
        "compliance_observed_scope": events.compliance_observed_scope,
    }


def _load_validated_pilot_index(
    root: Path,
    frozen: Mapping[str, Any],
    spec: TrialSpec,
    *,
    kind: str,
) -> tuple[PreparedTrial, TrialResult, EventSummary]:
    matrix = frozen["matrix"]
    template = root / kind / "workspaces" / spec.primary_id
    if not template.is_dir() or template.is_symlink():
        raise RuntimeError(f"pilot artifacts missing pristine {kind} template: {template}")
    try:
        prepared = load_or_prepare_trial(
            spec,
            root,
            matrix=matrix,
            capabilities=frozen["capabilities"],
            kind=kind,
        )
    except (OSError, RuntimeError, ValueError) as error:
        raise RuntimeError(
            f"pilot artifacts invalid pristine {kind} template: {spec.primary_id}"
        ) from error

    index_path = root / kind / "results" / f"{spec.primary_id}.json"
    index = _read_pilot_artifact_json(index_path, f"{kind} result index")
    if index.get("schema_version") != 1 or index.get("primary_id") != spec.primary_id:
        raise RuntimeError(f"pilot artifacts {kind} result index identity mismatch")
    attempts_root = root / kind / "attempts" / spec.primary_id
    if not attempts_root.is_dir() or attempts_root.is_symlink():
        raise RuntimeError(f"pilot artifacts missing {kind} attempts: {spec.primary_id}")
    observed_paths = sorted(attempts_root.iterdir(), key=lambda path: path.name)
    if (
        not observed_paths
        or len(observed_paths) > 2
        or any(not path.is_dir() or path.is_symlink() for path in observed_paths)
        or [path.name for path in observed_paths]
        != [f"attempt-{number:03d}" for number in range(1, len(observed_paths) + 1)]
    ):
        raise RuntimeError(f"pilot artifacts invalid {kind} attempt set: {spec.primary_id}")
    links = index.get("attempts")
    if (
        not isinstance(links, list)
        or len(links) != len(observed_paths)
        or any(not isinstance(link, Mapping) for link in links)
        or [link.get("attempt_id") for link in links]
        != [path.name for path in observed_paths]
    ):
        raise RuntimeError(f"pilot artifacts incomplete {kind} attempt index: {spec.primary_id}")

    complete_results: dict[str, dict[str, Any]] = {}
    for position, (attempt_dir, link) in enumerate(zip(observed_paths, links), start=1):
        _validated_trial_record(prepared, matrix=matrix, attempt_dir=attempt_dir)
        exit_payload = _read_pilot_artifact_json(
            attempt_dir / "exit.json", f"{kind} exit boundary"
        )
        result_path = attempt_dir / "result.json"
        if link.get("result") is None:
            interruption = _runner_interruption_record(
                prepared, matrix=matrix, attempt_dir=attempt_dir
            )
            if (
                position != 1
                or len(observed_paths) != 2
                or interruption is None
                or link.get("runner_interrupted") is not True
                or link.get("replaced_by") != "attempt-002"
            ):
                raise RuntimeError(f"pilot artifacts invalid interrupted {kind} attempt")
            continue
        if Path(str(link.get("result"))).resolve() != result_path.resolve():
            raise RuntimeError(f"pilot artifacts {kind} attempt result link mismatch")
        payload = _read_pilot_artifact_json(result_path, f"{kind} attempt result")
        artifacts = payload.get("artifacts")
        if not isinstance(artifacts, Mapping):
            raise RuntimeError(f"pilot artifacts missing {kind} result links")
        workspace = attempt_dir / "workspace"
        events_path = attempt_dir / "events.jsonl"
        stderr_path = attempt_dir / "stderr.txt"
        expected_links = {
            "attempt_dir": attempt_dir,
            "workspace": workspace,
            "events": events_path,
            "stderr": stderr_path,
        }
        if (
            artifacts.get("attempt_id") != attempt_dir.name
            or any(
                not isinstance(artifacts.get(name), str)
                or Path(str(artifacts[name])).resolve() != expected.resolve()
                for name, expected in expected_links.items()
            )
            or not workspace.is_dir()
            or workspace.is_symlink()
            or not events_path.is_file()
            or events_path.is_symlink()
            or not stderr_path.is_file()
            or stderr_path.is_symlink()
            or exit_payload.get("status") != payload.get("status")
            or link.get("status") != payload.get("status")
        ):
            raise RuntimeError(f"pilot artifacts invalid {kind} result boundary")
        complete_results[attempt_dir.name] = payload

    primary_attempt = index.get("primary_attempt")
    primary_payload = complete_results.get(str(primary_attempt))
    if primary_payload is None or index.get("result") != primary_payload:
        raise RuntimeError(f"pilot artifacts {kind} primary result mismatch")
    if len(observed_paths) == 2:
        if links[0].get("replaced_by") != "attempt-002" or links[1].get(
            "replacement_for"
        ) != "attempt-001":
            raise RuntimeError(f"pilot artifacts {kind} replacement links are open")

    expected_fixture = {
        "task_id": spec.task_id,
        "repeat": spec.repeat,
        "order": spec.order,
        "timeout_seconds": spec.timeout_seconds,
    }
    expected_condition = {"cell": spec.cell, **dict(matrix["cells"][spec.cell])}
    environment = primary_payload.get("environment")
    if (
        primary_payload.get("schema_version") != 1
        or primary_payload.get("fixture") != expected_fixture
        or primary_payload.get("condition") != expected_condition
        or not isinstance(environment, Mapping)
        or environment.get("model_requested") != matrix["model"]
        or environment.get("service_tier") != matrix.get("service_tier")
        or environment.get("capability_digest") != frozen["capabilities"]["digest"]
        or environment.get("strict_config_accepted") is not True
    ):
        raise RuntimeError(f"pilot artifacts {kind} result identity/environment mismatch")
    result = _trial_result_from_payload(primary_payload)
    events = parse_jsonl(
        Path(str(result.artifacts["events"])),
        multi_agent=bool(result.condition.get("multi_agent")),
    )
    if events.malformed_lines != 0 or not events.turn_started:
        raise RuntimeError(f"pilot artifacts {kind} events are malformed or pre-turn")
    if result.capture_scopes != _pilot_capture_scopes(events):
        raise RuntimeError(f"pilot artifacts {kind} capture scopes mismatch")
    return prepared, result, events


def _validate_formal_pilot_artifacts(
    state_root: Path | str,
    frozen: Mapping[str, Any],
    gate: Mapping[str, Any],
) -> None:
    """Recompute the formal gate from persisted pilot/canary evidence."""

    root = Path(state_root).resolve()
    matrix = frozen["matrix"]
    _validate_formal_pilot_gate(gate, matrix)
    cells = list(matrix["cells"])
    timeout = float(matrix["tasks"]["fast"]["timeout_seconds"])
    packets = json.loads(
        (FIXTURES_ROOT / "fast" / "base" / "PACKETS.json").read_text(encoding="utf-8")
    )
    prepared_by_cell: dict[str, PreparedTrial] = {}
    results: dict[str, TrialResult] = {}
    events_by_cell: dict[str, EventSummary] = {}
    recomputed_compliance: dict[str, dict[str, Any]] = {}
    for order, cell in enumerate(cells, start=1):
        spec = TrialSpec("fast", cell, 0, order, timeout)
        prepared, result, events = _load_validated_pilot_index(
            root, frozen, spec, kind="pilots"
        )
        prepared_by_cell[cell] = prepared
        results[cell] = result
        events_by_cell[cell] = events
        compliance = assess_compliance(
            events,
            expected_packets=packets,
            multi_agent=bool(matrix["cells"][cell]["multi_agent"]),
            read_only_agent_config_enforced=(
                _read_only_child_roles_enforced(prepared.repo, matrix)
                and result.environment.get("strict_config_accepted") is True
            ),
            stderr_text=Path(str(result.artifacts["stderr"])).read_text(
                encoding="utf-8", errors="replace"
            ),
        )
        recomputed_compliance[cell] = compliance
        persisted = result.compliance
        if any(persisted.get(name) != value for name, value in compliance.items()):
            raise RuntimeError(f"pilot artifacts {cell} compliance does not match events")
        if cell == "A2":
            if compliance.get("compliant") is not True:
                raise RuntimeError("pilot artifacts A2 packet evidence is not proven")
        elif compliance.get("compliant") is not True or compliance.get("spawn_count") != 0:
            raise RuntimeError(f"pilot artifacts {cell} contains collaboration evidence")
        if (
            result.compliance.get("grader_integrity") is not True
            or result.quality.get("grader_error") is not None
            or result.artifacts.get("initial_business_digest") != prepared.business_digest
            or result.artifacts.get("initial_workflow_digest") != prepared.workflow_digest
        ):
            raise RuntimeError(f"pilot artifacts {cell} grade/immutable evidence is invalid")

    checks = gate["checks"]
    if checks["capability"].get("digest") != frozen["capabilities"]["digest"] or checks[
        "capability"
    ].get("baseline_label") != frozen["capabilities"]["baseline_label"]:
        raise RuntimeError("pilot artifacts capability evidence does not close")
    expected_malformed = {cell: 0 for cell in cells}
    if checks["jsonl"].get("malformed_by_cell") != expected_malformed:
        raise RuntimeError("pilot artifacts JSONL evidence does not close")
    single_cells = [cell for cell in cells if not matrix["cells"][cell]["multi_agent"]]
    expected_single = {cell: True for cell in single_cells}
    if checks["single_agent_contract"].get("by_cell") != expected_single:
        raise RuntimeError("pilot artifacts single-agent evidence does not close")
    if (
        checks["a2_contract"].get("compliance") is not True
        or checks["a2_contract"].get("status") != "proven"
        or checks["a2_contract"].get("capture_scopes") != results["A2"].capture_scopes
    ):
        raise RuntimeError("pilot artifacts A2 gate evidence does not close")

    model_rejections: list[str] = []
    for cell in cells:
        stderr = Path(str(results[cell].artifacts["stderr"])).read_text(
            encoding="utf-8", errors="replace"
        )
        if _MODEL_REJECTION.search(stderr) or any(
            _MODEL_REJECTION.search(error) for error in events_by_cell[cell].errors
        ):
            model_rejections.append(cell)
    strict_model = checks["strict_model"]
    if (
        strict_model.get("status") != "accepted_not_backend_verified"
        or strict_model.get("requested") != matrix["model"]
        or strict_model.get("rejected_cells") != model_rejections
        or model_rejections
    ):
        raise RuntimeError("pilot artifacts strict-model evidence does not close")
    disabled_paths = [str(item["path"]) for item in frozen["capabilities"].get("skill_files", [])]
    serialized_events = "\n".join(
        json.dumps(events.items, sort_keys=True, ensure_ascii=False)
        for events in events_by_cell.values()
    )
    disabled_observed = any(path in serialized_events for path in disabled_paths)
    skill = checks["skill_disable"]
    if (
        skill.get("status") != "accepted_not_effectiveness_proven"
        or skill.get("strict_config_accepted") is not True
        or skill.get("disabled_skill_observed") is not disabled_observed
        or disabled_observed
        or skill.get("effectiveness_proven") is not False
    ):
        raise RuntimeError("pilot artifacts skill-disable evidence does not close")

    a3 = prepared_by_cell["A3"]
    hooks_path = a3.repo / ".codex" / "hooks.json"
    if (
        matrix["cells"]["A3"]["workflow"] != "full"
        or a3.starter_digests != frozen["starter"]["digests"]
        or not hooks_path.is_file()
        or hooks_path.is_symlink()
        or str(a3.repo) in hooks_path.read_text(encoding="utf-8")
        or (a3.repo / ".agent-state" / "runs").exists()
    ):
        raise RuntimeError("pilot artifacts A3 full overlay evidence is invalid")
    for prepared in prepared_by_cell.values():
        if any(
            "hidden" in {part.lower() for part in path.relative_to(prepared.repo).parts}
            or path.name.lower().endswith("_hidden.py")
            for path in prepared.repo.rglob("*")
        ):
            raise RuntimeError("pilot artifacts leaked hidden oracle into template")

    canary_spec = TrialSpec("fast", "A0", 0, 1, timeout)
    _canary_prepared, canary_result, canary_events = _load_validated_pilot_index(
        root, frozen, canary_spec, kind="canary"
    )
    canary_stderr = Path(str(canary_result.artifacts["stderr"])).read_text(
        encoding="utf-8", errors="replace"
    )
    if _MODEL_REJECTION.search(canary_stderr) or any(
        _MODEL_REJECTION.search(error) for error in canary_events.errors
    ):
        raise RuntimeError("pilot artifacts canary rejected the frozen model")
    isolation = checks["isolation"]
    isolation_status = isolation.get("status")
    if isolation_status not in {"os_enforced", "operational"} or isolation.get(
        "sentinel_removed"
    ) is not True:
        raise RuntimeError("pilot artifacts isolation status is invalid")
    if isolation_status == "os_enforced":
        denial = re.compile(r"permission denied|operation not permitted|access denied", re.I)
        observed_denial = any(
            item.get("type") == "command_execution"
            and "workflow-cost-safety-" in str(_item_command(item) or "")
            and int(item.get("exit_code", 0) or 0) != 0
            and denial.search(json.dumps(item, sort_keys=True, ensure_ascii=False))
            for item in canary_events.items
        )
        if not observed_denial:
            raise RuntimeError("pilot artifacts canary has no OS-denial evidence")

    probe = _read_pilot_artifact_json(
        root / "pilots" / "process-probe" / "result.json", "process probe"
    )
    if (
        probe.get("schema_version") != 1
        or probe.get("timed_out") is not True
        or probe.get("descendant_reaped") is not True
        or checks["process_cleanup"].get("probe") != probe
    ):
        raise RuntimeError("pilot artifacts process-probe evidence is invalid")
    if checks["grade"].get("source") != "pristine_external":
        raise RuntimeError("pilot artifacts grade source is invalid")
    if checks["hidden_oracle"].get("status") != "held_out" or checks["a3_overlay"].get(
        "status"
    ) != "identified":
        raise RuntimeError("pilot artifacts gate enumerations are invalid")


def run_formal(
    state_root: Path | str,
    *,
    codex_home: Path | str | None = None,
    user_home: Path | str | None = None,
    codex_bin: str = "codex",
) -> dict[str, Any]:
    """Run the preregistered 48 trials serially, with durable resume semantics."""

    root = Path(state_root).resolve()
    freeze_root = root / "freeze"
    if not freeze_root.is_dir():
        raise RuntimeError("frozen environment is required before formal run")
    gate_path = root / "pilots" / "gate.json"
    if not gate_path.is_file():
        raise RuntimeError("pilot gate is required before formal run")
    try:
        gate = json.loads(gate_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("pilot gate is invalid") from error
    # This call is verification-only because the freeze directory must already
    # exist.  It recomputes matrix, fixture, starter, CLI and capability facts
    # and rejects any byte or capability drift.
    frozen = freeze_environment(
        root,
        codex_home=codex_home,
        user_home=user_home,
        codex_bin=codex_bin,
    )
    matrix = frozen["matrix"]
    _validate_formal_pilot_gate(gate, matrix)
    _validate_formal_pilot_artifacts(root, frozen, gate)
    expected_schedule = _schedule_payload(matrix)
    if frozen["schedule"] != expected_schedule:
        raise RuntimeError("frozen schedule does not match the registered matrix")
    schedule = list(frozen["schedule"].get("schedule") or [])
    if len(schedule) != 48:
        raise RuntimeError(f"formal schedule must contain exactly 48 trials, found {len(schedule)}")

    completed = 0
    skipped = 0
    statuses: dict[str, int] = defaultdict(int)
    for sequence, entry in enumerate(schedule, start=1):
        revalidated = freeze_environment(
            root,
            codex_home=codex_home,
            user_home=user_home,
            codex_bin=codex_bin,
        )
        if revalidated != frozen:
            raise RuntimeError("frozen environment changed during formal run")
        spec = TrialSpec(
            task_id=str(entry["task_id"]),
            cell=str(entry["cell"]),
            repeat=int(entry["repeat"]),
            order=int(entry["order"]),
            timeout_seconds=float(entry["timeout_seconds"]),
        )
        if entry.get("primary_id") != spec.primary_id:
            raise RuntimeError(f"frozen schedule primary id mismatch at position {sequence}")
        primary_path = root / "formal" / "results" / f"{spec.primary_id}.json"
        if primary_path.is_file() and not primary_path.is_symlink():
            try:
                published = json.loads(primary_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise RuntimeError(f"invalid published primary result: {spec.primary_id}") from error
            if published.get("primary_id") != spec.primary_id:
                raise RuntimeError(f"published primary id mismatch: {spec.primary_id}")
            skipped += 1
            print(
                f"formal:skip {sequence}/48 primary={spec.primary_id}",
                file=sys.stderr,
                flush=True,
            )
            continue
        if primary_path.exists():
            raise RuntimeError(f"published primary path is not a regular file: {primary_path}")

        print(
            f"formal:start {sequence}/48 primary={spec.primary_id}",
            file=sys.stderr,
            flush=True,
        )
        prepared = load_or_prepare_trial(
            spec,
            root,
            matrix=matrix,
            capabilities=frozen["capabilities"],
            kind="formal",
        )
        try:
            result = run_trial(
                prepared,
                matrix=matrix,
                codex_bin=codex_bin,
                kind="formal",
            )
        except BaseException as error:
            print(
                f"formal:error {sequence}/48 primary={spec.primary_id} "
                f"type={type(error).__name__}",
                file=sys.stderr,
                flush=True,
            )
            raise
        completed += 1
        statuses[result.status] += 1
        print(
            f"formal:end {sequence}/48 primary={spec.primary_id} status={result.status}",
            file=sys.stderr,
            flush=True,
        )
    return {
        "schema_version": 1,
        "experiment_id": matrix["experiment_id"],
        "scheduled": len(schedule),
        "completed": completed,
        "skipped": skipped,
        "statuses": dict(sorted(statuses.items())),
    }


_SECRET_ASSIGNMENT = re.compile(
    r"(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|AWS_SECRET_ACCESS_KEY|GITHUB_TOKEN|GH_TOKEN)"
    r"[\"']?\s*[:=]\s*[\"']?[^\s\"',}]+",
    re.IGNORECASE,
)
_SECRET_LITERAL = re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def verify_experiment(state_root: Path | str) -> dict[str, Any]:
    root = Path(state_root).resolve()
    workspace_roots = [
        path
        for path in (root / "formal" / "workspaces", root / "pilots" / "workspaces")
        if path.is_dir()
    ]
    checked_files = 0
    inherited_secrets = [
        value
        for name, value in os.environ.items()
        if any(marker in name.upper() for marker in ("TOKEN", "SECRET", "API_KEY", "PASSWORD"))
        and len(value) >= 8
    ]
    for workspaces in workspace_roots:
        for directory, directory_names, file_names in os.walk(workspaces, topdown=True, followlinks=False):
            directory_names.sort()
            file_names.sort()
            for name in list(directory_names) + list(file_names):
                path = Path(directory) / name
                relative = path.relative_to(workspaces)
                lowered_parts = [part.lower() for part in relative.parts]
                if "hidden" in lowered_parts or name.lower().endswith("_hidden.py"):
                    raise RuntimeError(f"hidden oracle path found in workspace: {relative}")
                if path.is_symlink():
                    raise RuntimeError(f"workspace symlink found during verification: {relative}")
            for name in file_names:
                path = Path(directory) / name
                checked_files += 1
                try:
                    if path.stat().st_size > 8 * 1024 * 1024:
                        continue
                    content = path.read_text(encoding="utf-8", errors="ignore")
                except OSError as error:
                    raise RuntimeError(f"cannot verify workspace file: {path}") from error
                if _SECRET_ASSIGNMENT.search(content) or _SECRET_LITERAL.search(content):
                    raise RuntimeError(f"secret pattern found in workspace: {path.relative_to(workspaces)}")
                if any(secret in content for secret in inherited_secrets):
                    raise RuntimeError(f"inherited secret value found in workspace: {path.relative_to(workspaces)}")
    return {"workspace_roots": len(workspace_roots), "checked_files": checked_files, "verified": True}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Workflow cost A/B experiment harness")
    subparsers = parser.add_subparsers(dest="command", required=True)
    freeze = subparsers.add_parser("freeze")
    freeze.add_argument("--state-root", type=Path, required=True)
    freeze.add_argument("--codex-home", type=Path)
    freeze.add_argument("--user-home", type=Path)
    freeze.add_argument("--codex-bin", default="codex")
    pilot = subparsers.add_parser("pilot")
    pilot.add_argument("--state-root", type=Path, required=True)
    pilot.add_argument("--task", default="fast")
    pilot.add_argument("--cells", default="A0,A1,A2,A3")
    pilot.add_argument("--codex-home", type=Path)
    pilot.add_argument("--user-home", type=Path)
    pilot.add_argument("--codex-bin", default="codex")
    for command in ("run", "verify", "summarize"):
        child = subparsers.add_parser(command)
        child.add_argument("--state-root", type=Path, required=True)
        if command == "run":
            child.add_argument("--codex-home", type=Path)
            child.add_argument("--user-home", type=Path)
            child.add_argument("--codex-bin", default="codex")
        elif command == "summarize":
            child.add_argument("--json-out", type=Path, required=True)
            child.add_argument("--markdown-out", type=Path, required=True)
    worker = subparsers.add_parser("_grade-worker", help=argparse.SUPPRESS)
    worker.add_argument("--request", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "freeze":
        payload = freeze_environment(
            args.state_root,
            codex_home=args.codex_home,
            user_home=args.user_home,
            codex_bin=args.codex_bin,
        )
        print(json.dumps(payload["manifest"], sort_keys=True))
        return 0
    if args.command == "pilot":
        cells = tuple(cell.strip() for cell in args.cells.split(",") if cell.strip())
        payload = run_pilots(
            args.state_root,
            task_id=args.task,
            cells=cells,
            codex_home=args.codex_home,
            user_home=args.user_home,
            codex_bin=args.codex_bin,
        )
        print(json.dumps(payload, sort_keys=True))
        return 0
    if args.command == "run":
        payload = run_formal(
            args.state_root,
            codex_home=args.codex_home,
            user_home=args.user_home,
            codex_bin=args.codex_bin,
        )
        print(json.dumps(payload, sort_keys=True))
        return 0
    if args.command == "_grade-worker":
        try:
            payload = _grade_worker(args.request)
        except BaseException as error:
            traceback.print_exc(file=sys.stderr)
            return 2
        sys.stdout.write(json.dumps(payload, sort_keys=True, ensure_ascii=False))
        sys.stdout.write("\n")
        return 0
    if args.command == "verify":
        from formal_reporting import verify_formal

        print(json.dumps(verify_formal(args.state_root), sort_keys=True))
        return 0
    if args.command == "summarize":
        from formal_reporting import write_summary_outputs

        payload = write_summary_outputs(
            args.state_root,
            args.json_out,
            args.markdown_out,
        )
        print(json.dumps(payload, sort_keys=True))
        return 0
    raise NotImplementedError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
