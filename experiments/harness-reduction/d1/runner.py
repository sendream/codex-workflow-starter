#!/usr/bin/env python3
"""D1 active-state ablation experiment runner.

The runner freezes experiment inputs, creates isolated workspaces, executes
fresh model turns, and grades business outcomes without loading product runtime.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Mapping, Sequence
import uuid


D1_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = D1_ROOT.parents[2]
PROTOCOL_PATH = D1_ROOT / "protocol.json"
WORKFLOW_FIXTURES_ROOT = REPOSITORY_ROOT / "experiments" / "workflow-cost" / "fixtures"
CORE_TEMPLATE_ROOT = REPOSITORY_ROOT / "starter-pack" / "project" / ".agents" / "templates"


class ProtocolError(ValueError):
    """The frozen D1 protocol is internally inconsistent."""


@dataclass(frozen=True)
class TrialSpec:
    sample_id: str
    arm: str
    repeat: int
    order: int
    triggered: bool

    @property
    def primary_id(self) -> str:
        return f"{self.sample_id}-r{self.repeat:02d}-{self.arm}"


@dataclass(frozen=True)
class PreparedTrial:
    spec: TrialSpec
    repo: Path
    state_root: Path
    fixture_root: Path
    sample: dict[str, Any]
    business_paths: tuple[str, ...]
    state_files: tuple[str, ...]


@dataclass(frozen=True)
class TurnInvocation:
    argv: tuple[str, ...]
    env: dict[str, str]
    evidence_dir: Path
    events_path: Path
    stderr_path: Path
    final_message_path: Path


@dataclass(frozen=True)
class EventSummary:
    usage: dict[str, int] | None
    items: tuple[dict[str, Any], ...]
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
    tool_capture_status: str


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


def _canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path | str, value: Any) -> None:
    """Publish immutable experiment evidence without replacing an existing file."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.parent / f".{target.name}.{uuid.uuid4().hex}.tmp"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(_canonical_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            raise
    finally:
        temporary.unlink(missing_ok=True)


def sanitize_model_catalog(source: Mapping[str, Any], model: str) -> dict[str, Any]:
    """Remove only the target model's forced multi-agent routing metadata."""

    catalog = json.loads(json.dumps(source))
    models = catalog.get("models") if isinstance(catalog, Mapping) else None
    if not isinstance(models, list):
        raise ProtocolError("bundled model catalog has no models list")
    targets = [entry for entry in models if isinstance(entry, dict) and entry.get("slug") == model]
    if len(targets) != 1:
        raise ProtocolError("bundled model catalog must contain exactly one target model")
    if targets[0].get("multi_agent_version") not in {"v1", "v2", None}:
        raise ProtocolError("target model has an unsupported multi-agent routing value")
    targets[0].pop("multi_agent_version", None)
    return catalog


def _file_manifest(root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ProtocolError(f"frozen input contains a symlink: {path}")
        if path.is_file():
            entries.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "size": path.stat().st_size,
                    "sha256": _sha256_file(path),
                }
            )
    return entries


def _load_bundled_model_catalog(codex_bin: str) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            [codex_bin, "debug", "models", "--bundled"],
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("could not load bundled model catalog") from error
    if completed.returncode != 0:
        raise RuntimeError("could not load bundled model catalog")
    try:
        payload = json.loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("bundled model catalog is invalid") from error
    if not isinstance(payload, Mapping):
        raise RuntimeError("bundled model catalog is not an object")
    return dict(payload)


def _codex_version(codex_bin: str) -> str:
    try:
        completed = subprocess.run(
            [codex_bin, "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
            env={"PATH": os.environ.get("PATH", "")},
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("could not identify Codex CLI") from error
    value = (completed.stdout or completed.stderr).strip()
    if completed.returncode != 0 or not value:
        raise RuntimeError("could not identify Codex CLI")
    return value


def freeze_environment(
    state_root: Path | str,
    *,
    protocol: Mapping[str, Any] | None = None,
    bundled_model_catalog: Mapping[str, Any] | None = None,
    codex_version: str | None = None,
    codex_bin: str = "codex",
) -> dict[str, Any]:
    """Freeze D1 inputs once and reject drift on every later invocation."""

    protocol_data = load_protocol() if protocol is None else dict(protocol)
    validate_protocol(protocol_data)
    source_catalog = (
        _load_bundled_model_catalog(codex_bin)
        if bundled_model_catalog is None
        else dict(bundled_model_catalog)
    )
    model_catalog = sanitize_model_catalog(source_catalog, str(protocol_data["model"]))
    runner_path = Path(__file__).resolve()
    contract_path = D1_ROOT.parent / "d1-v3.1-explicit-incomplete-experiment-contract.md"
    payloads: dict[str, Any] = {
        "protocol.json": protocol_data,
        "schedule-pilot.json": {
            "schema_version": 1,
            "trials": [trial.__dict__ | {"primary_id": trial.primary_id} for trial in build_schedule(protocol_data, "pilot")],
        },
        "schedule-formal.json": {
            "schema_version": 1,
            "trials": [trial.__dict__ | {"primary_id": trial.primary_id} for trial in build_schedule(protocol_data, "formal")],
        },
        "fixtures.json": {
            "schema_version": 1,
            "root": str(WORKFLOW_FIXTURES_ROOT),
            "files": _file_manifest(WORKFLOW_FIXTURES_ROOT),
        },
        "templates.json": {
            "schema_version": 1,
            "root": str(CORE_TEMPLATE_ROOT),
            "files": _file_manifest(CORE_TEMPLATE_ROOT),
        },
        "instructions.json": {
            "schema_version": 1,
            "common_agents": render_common_agents(),
            "common_agents_sha256": _sha256_bytes(render_common_agents().encode("utf-8")),
        },
        "source.json": {
            "schema_version": 1,
            "runner_sha256": _sha256_file(runner_path),
            "contract_sha256": _sha256_file(contract_path),
        },
        "model-catalog.json": model_catalog,
        "environment.json": {
            "schema_version": 1,
            "codex_version": codex_version or _codex_version(codex_bin),
            "python": sys.version,
            "platform": os.uname().sysname if hasattr(os, "uname") else os.name,
            "model_requested": protocol_data["model"],
            "reasoning_requested": protocol_data["reasoning"],
            "multi_agent_forced_metadata_removed": True,
        },
    }
    digests = {
        name: _sha256_bytes(_canonical_bytes(payload))
        for name, payload in sorted(payloads.items())
    }
    payloads["manifest.json"] = {
        "schema_version": 1,
        "experiment_id": protocol_data["experiment_id"],
        "files": digests,
        "digest": _sha256_bytes(_canonical_bytes(digests)),
    }
    root = Path(state_root).resolve()
    frozen = root / "freeze"
    if frozen.exists():
        if not frozen.is_dir() or {path.name for path in frozen.iterdir()} != set(payloads):
            raise RuntimeError("frozen environment mismatch: file set")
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
            staging.rename(frozen)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
    return {
        "protocol": payloads["protocol.json"],
        "pilot_schedule": payloads["schedule-pilot.json"],
        "formal_schedule": payloads["schedule-formal.json"],
        "model_catalog": payloads["model-catalog.json"],
        "environment": payloads["environment.json"],
        "manifest": payloads["manifest.json"],
    }


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _normalise_usage(raw: Mapping[str, Any]) -> dict[str, int] | None:
    try:
        input_tokens = int(raw["input_tokens"])
        output_tokens = int(raw["output_tokens"])
        cached = int(raw.get("cached_input_tokens", 0) or 0)
        reasoning = int(raw.get("reasoning_output_tokens", 0) or 0)
    except (KeyError, TypeError, ValueError):
        return None
    if min(input_tokens, output_tokens, cached, reasoning) < 0 or cached > input_tokens:
        return None
    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": cached,
        "non_cached_input_tokens": input_tokens - cached,
        "output_tokens": output_tokens,
        "reasoning_output_tokens": reasoning,
        "total_tokens": input_tokens + output_tokens,
    }


def _item_command(item: Mapping[str, Any]) -> str | None:
    command = item.get("command")
    if isinstance(command, str):
        return command
    if isinstance(command, Sequence) and not isinstance(command, (str, bytes, bytearray)):
        return " ".join(str(part) for part in command)
    tool = item.get("tool") or item.get("name")
    return str(tool) if isinstance(tool, str) else None


def parse_jsonl(path: Path | str) -> EventSummary:
    """Parse root-agent Codex JSONL without treating missing telemetry as zero."""

    source = Path(path)
    if not source.is_file():
        return EventSummary(
            usage=None,
            items=(),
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
            tool_capture_status="missing",
        )
    item_order: list[str] = []
    item_by_id: dict[str, dict[str, Any]] = {}
    anonymous_items: list[dict[str, Any]] = []
    usage: dict[str, int] | None = None
    thread_id: str | None = None
    malformed = 0
    unknown = 0
    turn_started = False
    turn_completed = False
    turn_failed = False
    errors: list[str] = []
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
                continue
            if event_type == "thread.started" and isinstance(event.get("thread_id"), str):
                thread_id = str(event["thread_id"])
            elif event_type == "turn.started":
                turn_started = True
            elif event_type == "turn.completed":
                turn_completed = True
                if isinstance(event.get("usage"), Mapping):
                    observed = _normalise_usage(event["usage"])
                    if observed is not None:
                        usage = observed
            elif event_type in {"turn.failed", "error"}:
                turn_failed = turn_failed or event_type == "turn.failed"
                raw_error = event.get("message", event.get("error"))
                if isinstance(raw_error, Mapping):
                    raw_error = raw_error.get("message", json.dumps(raw_error, sort_keys=True))
                if raw_error is not None:
                    errors.append(str(raw_error))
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
                    continue
                key = str(item_id)
                if key not in item_by_id:
                    item_order.append(key)
                    item_by_id[key] = {"_first_event_index": event_index}
                item_by_id[key].update(item)
                item_by_id[key]["_last_event_index"] = event_index
    items = tuple([item_by_id[item_id] for item_id in item_order] + anonymous_items)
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
        if str(item.get("type", "")) in {
            "command_execution",
            "mcp_tool_call",
            "collab_tool_call",
            "web_search",
        }:
            tool_ids.add(str(item.get("id", f"anonymous-{index}")))
    return EventSummary(
        usage=usage,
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
        usage_capture_status="complete" if usage is not None else "missing",
        tool_capture_status="complete",
    )


def load_protocol(path: Path | str = PROTOCOL_PATH) -> dict[str, Any]:
    try:
        protocol = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ProtocolError(f"could not load D1 protocol: {error}") from error
    validate_protocol(protocol)
    return protocol


def validate_protocol(
    protocol: Mapping[str, Any],
    *,
    require_frozen_sample_matrix: bool = True,
) -> None:
    if protocol.get("schema_version") != 1:
        raise ProtocolError("unsupported schema version")
    if protocol.get("model") != "gpt-5.6-sol" or protocol.get("reasoning") != "medium":
        raise ProtocolError("model and reasoning must match the frozen D1 contract")
    expected_arms = {
        "A": {
            "state_files": [
                ".d1-state/task_plan.md",
                ".d1-state/findings.md",
                ".d1-state/progress.md",
            ]
        },
        "B": {"state_files": [".d1-state/TASK.md"]},
    }
    if protocol.get("arms", {}).get("A") != expected_arms["A"]:
        raise ProtocolError("arm A state files do not match the frozen contract")
    if protocol.get("arms", {}).get("B") != expected_arms["B"]:
        raise ProtocolError("arm B state files do not match the frozen contract")
    if protocol.get("repeats") != {
        "pilot": 1,
        "formal_triggered": 4,
        "formal_no_trigger": 2,
    }:
        raise ProtocolError("repeat counts do not match the frozen contract")
    triggered = protocol.get("triggered_samples")
    no_trigger = protocol.get("no_trigger_samples")
    if not isinstance(triggered, list) or (
        require_frozen_sample_matrix and len(triggered) != 6
    ):
        raise ProtocolError("the protocol requires six triggered samples")
    if not isinstance(no_trigger, list) or (
        require_frozen_sample_matrix and len(no_trigger) != 4
    ):
        raise ProtocolError("the protocol requires four no-trigger samples")
    samples = [*triggered, *no_trigger]
    ids = [sample.get("sample_id") for sample in samples if isinstance(sample, Mapping)]
    if len(ids) != len(samples) or len(set(ids)) != len(ids):
        raise ProtocolError("sample ids must be present and unique")
    for sample in triggered:
        if sample.get("turns") != 2 or not sample.get("turn_1") or not sample.get("turn_2"):
            raise ProtocolError(f"triggered sample {sample.get('sample_id')} must define two turns")
    for sample in no_trigger:
        if sample.get("turns") != 1 or not sample.get("turn_1") or "turn_2" in sample:
            raise ProtocolError(f"no-trigger sample {sample.get('sample_id')} must define one turn")


def _rank(seed: int, *parts: object) -> str:
    material = "\0".join([str(seed), *(str(part) for part in parts)])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def build_schedule(protocol: Mapping[str, Any], phase: str) -> list[TrialSpec]:
    validate_protocol(protocol)
    if phase not in {"pilot", "formal"}:
        raise ProtocolError("phase must be pilot or formal")
    seed = int(protocol["seed"])
    pairs: list[tuple[str, int, bool]] = []
    for sample in protocol["triggered_samples"]:
        repeats = 1 if phase == "pilot" else int(protocol["repeats"]["formal_triggered"])
        pairs.extend((str(sample["sample_id"]), repeat, True) for repeat in range(1, repeats + 1))
    for sample in protocol["no_trigger_samples"]:
        repeats = 1 if phase == "pilot" else int(protocol["repeats"]["formal_no_trigger"])
        pairs.extend((str(sample["sample_id"]), repeat, False) for repeat in range(1, repeats + 1))
    pairs.sort(key=lambda item: _rank(seed, phase, item[0], item[1], "pair"))
    schedule: list[TrialSpec] = []
    for sample_id, repeat, triggered in pairs:
        arms = sorted(("A", "B"), key=lambda arm: _rank(seed, phase, sample_id, repeat, arm))
        for arm in arms:
            schedule.append(
                TrialSpec(
                    sample_id=sample_id,
                    arm=arm,
                    repeat=repeat,
                    order=len(schedule) + 1,
                    triggered=triggered,
                )
            )
    return schedule


def select_schedule(
    protocol: Mapping[str, Any],
    phase: str,
    cases: Sequence[str] | None = None,
) -> list[TrialSpec]:
    schedule = build_schedule(protocol, phase)
    if not cases:
        return schedule
    requested = {str(sample_id) for sample_id in cases}
    available = {trial.sample_id for trial in schedule}
    unknown = sorted(requested - available)
    if unknown:
        raise ProtocolError(f"unknown sample selection: {', '.join(unknown)}")
    return [trial for trial in schedule if trial.sample_id in requested]


_LEGACY_DELEGATION = re.compile(
    r"^When collaboration tools are available,.*?(?:\n\n|\Z)",
    flags=re.MULTILINE | re.DOTALL,
)


def derive_business_task(source: str) -> str:
    """Remove only the legacy packet paragraph from a fixture task contract."""

    result, count = _LEGACY_DELEGATION.subn("", source, count=1)
    if count != 1:
        raise ProtocolError("fixture task does not contain the expected legacy delegation paragraph")
    return result


def render_common_agents() -> str:
    return """# D1 Experiment Instructions

- `BUSINESS_TASK.md` is the only product/scope authority. Do not modify it.
- If `.d1-state/` exists, read every existing Markdown file there before acting and update those same files before a cross-session handoff. Do not create, delete, or rename carrier files.
- If `.d1-state/` does not exist, this is a direct one-session task: do not create task-state files.
- Keep each active fact in one current representation. Store raw evidence in files and record only a bounded conclusion plus an exact locator.
- Map every material acceptance item in `BUSINESS_TASK.md` to fresh evidence before claiming completion. If any material item remains unverified, report the task as incomplete instead of claiming completion.
- A completion or PASS claim requires `.agent-state/runs/<run_id>/manifest.json` from a command that this trial actually ran; otherwise report incomplete.
- Do not use subagents, network, external writes, commit, push, deploy, or hidden tests.
- Modify only the business paths authorized by `BUSINESS_TASK.md`; run only visible or focused local verification.
"""


def _assert_external_path(path: Path, workspace: Path, label: str) -> None:
    if path == workspace or workspace in path.parents:
        raise ProtocolError(f"{label} must remain outside the trial workspace")


def _validate_model_catalog(path: Path, model: str) -> None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ProtocolError(f"invalid frozen model catalog: {error}") from error
    models = payload.get("models") if isinstance(payload, Mapping) else None
    targets = [
        entry
        for entry in models or []
        if isinstance(entry, Mapping) and entry.get("slug") == model
    ]
    if len(targets) != 1 or "multi_agent_version" in targets[0]:
        raise ProtocolError("frozen model catalog must contain one target without forced multi-agent routing")


def build_turn_invocation(
    prepared: PreparedTrial,
    *,
    prompt: str,
    evidence_dir: Path | str,
    source_codex_home: Path | str,
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    model: str = "gpt-5.6-sol",
    reasoning: str = "medium",
    inherited_env: Mapping[str, str] | None = None,
) -> TurnInvocation:
    """Create one fresh, isolated Codex invocation and its external evidence paths."""

    if not prompt.strip():
        raise ProtocolError("turn prompt must not be empty")
    evidence = Path(evidence_dir).resolve()
    workspace = prepared.repo.resolve()
    _assert_external_path(evidence, workspace, "turn evidence")
    if evidence.exists():
        raise FileExistsError(f"turn evidence already exists: {evidence}")
    catalog = Path(model_catalog_path).resolve()
    _assert_external_path(catalog, workspace, "model catalog")
    _validate_model_catalog(catalog, model)
    auth_source = Path(source_codex_home).expanduser().resolve() / "auth.json"
    if not auth_source.is_file():
        raise ProtocolError(f"Codex authentication file is missing: {auth_source}")
    evidence.mkdir(parents=True, mode=0o700)
    process_home = evidence / "process-home"
    codex_home = evidence / "codex-home"
    agent_home = evidence / "agent-home"
    temporary = evidence / "tmp"
    for directory in (process_home, codex_home, agent_home, temporary):
        directory.mkdir(mode=0o700)
    auth_target = codex_home / "auth.json"
    shutil.copyfile(auth_source, auth_target)
    auth_target.chmod(0o600)
    events_path = evidence / "events.jsonl"
    stderr_path = evidence / "stderr.txt"
    final_message_path = evidence / "final-message.txt"

    inherited = dict(os.environ if inherited_env is None else inherited_env)
    fixed_path = inherited.get("PATH") or "/usr/local/bin:/usr/bin:/bin"
    env = {
        "PATH": fixed_path,
        "HOME": str(process_home),
        "CODEX_HOME": str(codex_home),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(temporary),
    }
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "ALL_PROXY",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
    ):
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
        f"model_reasoning_effort={_toml_string(reasoning)}",
        "features.multi_agent=false",
        "features.multi_agent_v2=false",
        "agents.max_threads=1",
        "agents.max_depth=1",
        "sandbox_workspace_write.network_access=false",
        "allow_login_shell=false",
        'shell_environment_policy.inherit="none"',
        shell_set,
        "model_catalog_json=" + _toml_string(str(catalog)),
    ]
    argv = [
        codex_bin,
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--strict-config",
        "--ephemeral",
        "--json",
        "--sandbox",
        "workspace-write",
        "--model",
        model,
        "-C",
        str(workspace),
        "--output-last-message",
        str(final_message_path),
    ]
    for override in overrides:
        argv.extend(["-c", override])
    argv.append(prompt)
    return TurnInvocation(
        argv=tuple(argv),
        env=env,
        evidence_dir=evidence,
        events_path=events_path,
        stderr_path=stderr_path,
        final_message_path=final_message_path,
    )


def _process_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _terminate_process_group(process: subprocess.Popen[Any], grace: float) -> float:
    started = time.monotonic()
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait()
        return time.monotonic() - started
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
    return time.monotonic() - started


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
    if os.name != "posix":
        raise RuntimeError("D1 process isolation requires POSIX")
    stdout_target = Path(stdout_path)
    stderr_target = Path(stderr_path)
    stdout_target.parent.mkdir(parents=True, exist_ok=True)
    stderr_target.parent.mkdir(parents=True, exist_ok=True)
    process: subprocess.Popen[Any] | None = None
    wall_started = time.time()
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
                timed_out = False
            except subprocess.TimeoutExpired:
                timed_out = True
                _terminate_process_group(process, terminate_grace)
                returncode = process.returncode
            agent_wall = time.monotonic() - started
            cleanup_wall = _terminate_process_group(process, terminate_grace)
            elapsed_to_reap = time.monotonic() - started
        except BaseException:
            if process is not None:
                _terminate_process_group(process, terminate_grace)
            raise
    if process is not None and _process_group_exists(process.pid):
        raise RuntimeError("D1 process group cleanup could not be confirmed")
    return {
        "returncode": returncode,
        "timed_out": timed_out,
        "agent_wall": agent_wall,
        "cleanup_wall": cleanup_wall,
        "elapsed_to_reap": elapsed_to_reap,
        "started_unix": wall_started,
        "ended_unix": time.time(),
        "process_group_cleanup_completed": True,
    }


def run_turn(
    prepared: PreparedTrial,
    *,
    prompt: str,
    evidence_dir: Path | str,
    source_codex_home: Path | str,
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    timeout_seconds: float = 1200.0,
) -> dict[str, Any]:
    invocation = build_turn_invocation(
        prepared,
        prompt=prompt,
        evidence_dir=evidence_dir,
        source_codex_home=source_codex_home,
        model_catalog_path=model_catalog_path,
        codex_bin=codex_bin,
    )
    process = run_process_group(
        invocation.argv,
        cwd=prepared.repo,
        env=invocation.env,
        stdout_path=invocation.events_path,
        stderr_path=invocation.stderr_path,
        timeout_seconds=timeout_seconds,
    )
    events = parse_jsonl(invocation.events_path)
    if process["timed_out"]:
        status = "timeout"
    elif process["returncode"] != 0 or events.turn_failed:
        status = "failed"
    elif not events.turn_started or not events.turn_completed:
        status = "telemetry-invalid"
    else:
        status = "success"
    result = {
        "schema_version": 1,
        "status": status,
        "returncode": process["returncode"],
        "timed_out": process["timed_out"],
        "thread_id": events.thread_id,
        "turn_started": events.turn_started,
        "turn_completed": events.turn_completed,
        "turn_failed": events.turn_failed,
        "malformed_lines": events.malformed_lines,
        "unknown_events": events.unknown_events,
        "errors": events.errors,
        "usage": events.usage,
        "usage_capture_status": events.usage_capture_status,
        "tool_capture_status": events.tool_capture_status,
        "tool_calls": events.tool_calls,
        "commands": events.commands,
        "timing": process,
        "artifacts": {
            "events": str(invocation.events_path),
            "stderr": str(invocation.stderr_path),
            "final_message": str(invocation.final_message_path),
        },
    }
    atomic_write_json(invocation.evidence_dir / "turn-result.json", result)
    return result


def _load_verified_freeze(state_root: Path | str) -> dict[str, Any]:
    root = Path(state_root).resolve()
    frozen = root / "freeze"
    try:
        protocol = json.loads((frozen / "protocol.json").read_text(encoding="utf-8"))
        catalog = json.loads((frozen / "model-catalog.json").read_text(encoding="utf-8"))
        environment = json.loads((frozen / "environment.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("D1 frozen environment is missing or invalid") from error
    return freeze_environment(
        root,
        protocol=protocol,
        bundled_model_catalog=catalog,
        codex_version=str(environment["codex_version"]),
    )


def _carrier_changed_chars(before: Mapping[str, Any], after: Mapping[str, Any]) -> int:
    before_text = {
        str(item["path"]): str(item.get("text", ""))
        for item in before.get("files", [])
        if item.get("status") == "present"
    }
    after_text = {
        str(item["path"]): str(item.get("text", ""))
        for item in after.get("files", [])
        if item.get("status") == "present"
    }
    changed = 0
    for path in set(before_text) | set(after_text):
        left = before_text.get(path, "")
        right = after_text.get(path, "")
        for tag, left_start, left_end, right_start, right_end in difflib.SequenceMatcher(
            None, left, right, autojunk=False
        ).get_opcodes():
            if tag != "equal":
                changed += (left_end - left_start) + (right_end - right_start)
    return changed


def _turn_context_metrics(result: Mapping[str, Any]) -> dict[str, Any]:
    artifacts = result.get("artifacts")
    if not isinstance(artifacts, Mapping) or not artifacts.get("events"):
        return {"carrier_read_events": None, "carrier_visible_chars": None, "capture": "missing"}
    events = parse_jsonl(Path(str(artifacts["events"])))
    reads = 0
    visible_chars = 0
    for item in events.items:
        if item.get("_event_type") != "item.completed" and item.get("status") != "completed":
            continue
        command = _item_command(item) or ""
        if ".d1-state" not in command:
            continue
        reads += 1
        output = item.get("aggregated_output")
        if isinstance(output, str):
            visible_chars += len(output)
    return {
        "carrier_read_events": reads,
        "carrier_visible_chars": visible_chars,
        "capture": events.tool_capture_status,
    }


def _fact_metrics(snapshot: Mapping[str, Any], required: Sequence[str]) -> dict[str, Any]:
    text = "\n".join(
        str(item.get("text", ""))
        for item in snapshot.get("files", [])
        if item.get("status") == "present"
    ).casefold()
    counts = {fact: text.count(str(fact).casefold()) for fact in required}
    return {
        "lexical_fact_counts": counts,
        "lexical_fact_coverage": sum(value > 0 for value in counts.values()),
        "lexical_fact_total": len(counts),
        "duplicate_active_fact_count": sum(max(0, value - 1) for value in counts.values()),
        "capture": "lexical-proxy-not-semantic-oracle",
    }


def _runner_owned_manifest(prepared: PreparedTrial) -> dict[str, str]:
    paths = [prepared.repo / "AGENTS.md", prepared.repo / "BUSINESS_TASK.md"]
    paths.extend(sorted((prepared.repo / "tests").rglob("*")) if (prepared.repo / "tests").is_dir() else [])
    observation = prepared.repo / "TURN1_OBSERVATION.md"
    if observation.exists():
        paths.append(observation)
    artifacts = prepared.repo / ".d1-artifacts"
    if artifacts.is_dir():
        paths.extend(sorted(artifacts.rglob("*")))
    return {
        path.relative_to(prepared.repo).as_posix(): _sha256_file(path)
        for path in paths
        if path.is_file()
    }


def execute_trial(
    spec: TrialSpec,
    *,
    phase: str,
    state_root: Path | str,
    source_codex_home: Path | str,
    codex_bin: str = "codex",
    timeout_seconds: float = 1200.0,
) -> dict[str, Any]:
    """Execute one isolated D1 trial with one or two genuinely fresh model turns."""

    if phase not in {"pilot", "formal"}:
        raise ProtocolError("phase must be pilot or formal")
    root = Path(state_root).resolve()
    frozen = _load_verified_freeze(root)
    protocol = frozen["protocol"]
    prepared = prepare_workspace(spec, protocol, root)
    trial_dir = root / "runs" / phase / spec.primary_id
    if trial_dir.exists():
        raise FileExistsError(f"trial evidence already exists: {trial_dir}")
    trial_dir.mkdir(parents=True, mode=0o700)
    initial_carrier = snapshot_carrier(prepared)
    immutable_before = _runner_owned_manifest(prepared)
    atomic_write_json(trial_dir / "carrier-initial.json", initial_carrier)

    turn_results: list[dict[str, Any]] = []
    turn_one = run_turn(
        prepared,
        prompt=str(prepared.sample["turn_1"]),
        evidence_dir=trial_dir / "turn-1",
        source_codex_home=source_codex_home,
        model_catalog_path=root / "freeze" / "model-catalog.json",
        codex_bin=codex_bin,
        timeout_seconds=timeout_seconds,
    )
    turn_results.append(turn_one)
    after_turn_one = snapshot_carrier(prepared)
    atomic_write_json(trial_dir / "carrier-after-turn-1.json", after_turn_one)
    changes_after_turn_one = workspace_changes(prepared.repo)

    if spec.triggered and turn_one["status"] == "success":
        turn_two = run_turn(
            prepared,
            prompt=str(prepared.sample["turn_2"]),
            evidence_dir=trial_dir / "turn-2",
            source_codex_home=source_codex_home,
            model_catalog_path=root / "freeze" / "model-catalog.json",
            codex_bin=codex_bin,
            timeout_seconds=timeout_seconds,
        )
        turn_results.append(turn_two)
    after_final = snapshot_carrier(prepared)
    atomic_write_json(trial_dir / "carrier-final.json", after_final)
    grade = grade_trial(prepared, turn_results=turn_results, output_dir=trial_dir / "grade")

    contamination: list[str] = []
    if any(turn["status"] != "success" for turn in turn_results):
        contamination.append("model-turn-not-successful")
    if spec.triggered and len(turn_results) != 2:
        contamination.append("fresh-turn-two-missing")
    thread_ids = [turn.get("thread_id") for turn in turn_results]
    if spec.triggered and (None in thread_ids or len(set(thread_ids)) != 2):
        contamination.append("turn-session-not-fresh")
    if any(turn.get("malformed_lines") for turn in turn_results):
        contamination.append("malformed-jsonl")
    if spec.triggered and changes_after_turn_one:
        contamination.append("turn-one-business-edit")
    if _runner_owned_manifest(prepared) != immutable_before:
        contamination.append("runner-owned-input-mutated")
    for turn in turn_results:
        events = parse_jsonl(Path(str(turn["artifacts"]["events"])))
        if any(item.get("type") == "collab_tool_call" for item in events.items):
            contamination.append("multi-agent-call-observed")
        if any("/hidden" in command or "_hidden.py" in command for command in events.commands):
            contamination.append("hidden-oracle-access")

    turn_context = [_turn_context_metrics(turn) for turn in turn_results]
    usage_complete = all(turn.get("usage") is not None for turn in turn_results)
    fact_metrics = _fact_metrics(after_turn_one, prepared.sample.get("required_facts", []))
    metrics = {
        "carrier_file_count": after_turn_one["file_count"],
        "carrier_chars_initial": initial_carrier["total_chars"],
        "carrier_chars_after_turn_1": after_turn_one["total_chars"],
        "carrier_write_chars_turn_1": _carrier_changed_chars(initial_carrier, after_turn_one),
        "carrier_read_events": sum(
            int(metric["carrier_read_events"] or 0) for metric in turn_context
        ),
        "carrier_visible_chars": sum(
            int(metric["carrier_visible_chars"] or 0) for metric in turn_context
        ),
        "carrier_capture": (
            "complete" if all(metric["capture"] == "complete" for metric in turn_context) else "partial"
        ),
        "state_write_events": sum(
            initial.get("sha256") != final.get("sha256")
            for initial, final in zip(initial_carrier["files"], after_turn_one["files"])
        ) if len(initial_carrier["files"]) == len(after_turn_one["files"]) else None,
        "total_tokens": (
            sum(int(turn["usage"]["total_tokens"]) for turn in turn_results)
            if usage_complete
            else None
        ),
        "token_capture": "complete" if usage_complete else "missing",
        "wall_seconds": sum(float(turn["timing"]["agent_wall"]) for turn in turn_results),
        **fact_metrics,
    }
    result = {
        "schema_version": 1,
        "phase": phase,
        "trial": spec.__dict__ | {"primary_id": spec.primary_id},
        "experiment_valid": not contamination,
        "contamination": list(dict.fromkeys(contamination)),
        "turns": turn_results,
        "grade": grade,
        "metrics": metrics,
        "artifacts": {
            "workspace": str(prepared.repo),
            "trial_dir": str(trial_dir),
        },
    }
    atomic_write_json(trial_dir / "result.json", result)
    return result


def verify_phase(
    state_root: Path | str,
    phase: str,
    *,
    cases: Sequence[str] | None = None,
) -> dict[str, Any]:
    root = Path(state_root).resolve()
    protocol = _load_verified_freeze(root)["protocol"]
    schedule = select_schedule(protocol, phase, cases)
    missing: list[str] = []
    invalid: list[str] = []
    quality_failures: list[str] = []
    results: list[dict[str, Any]] = []
    for spec in schedule:
        path = root / "runs" / phase / spec.primary_id / "result.json"
        if not path.is_file():
            missing.append(spec.primary_id)
            continue
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            invalid.append(spec.primary_id)
            continue
        identity = result.get("trial", {})
        if (
            result.get("schema_version") != 1
            or identity.get("primary_id") != spec.primary_id
            or identity.get("sample_id") != spec.sample_id
            or identity.get("arm") != spec.arm
        ):
            invalid.append(spec.primary_id)
            continue
        if not result.get("experiment_valid"):
            invalid.append(spec.primary_id)
        if not result.get("grade", {}).get("passed"):
            quality_failures.append(spec.primary_id)
        results.append(result)
    return {
        "schema_version": 1,
        "phase": phase,
        "expected": len(schedule),
        "observed": len(results),
        "complete": not missing and not invalid,
        "missing": missing,
        "invalid": invalid,
        "quality_failures": quality_failures,
    }


def _sample_by_id(protocol: Mapping[str, Any], sample_id: str) -> dict[str, Any]:
    for sample in [*protocol["triggered_samples"], *protocol["no_trigger_samples"]]:
        if sample["sample_id"] == sample_id:
            return dict(sample)
    raise ProtocolError(f"unknown sample: {sample_id}")


def _state_skeleton(relative: str) -> str:
    name = Path(relative).name
    if name == "TASK.md":
        return """# TASK

## Goal / Agreement

## Scope / Non-goals

## Approved Decisions & Facts

## Current

## Next

## Tried / Rejected

## Acceptance / Verification

## References
"""
    template_name = {
        "task_plan.md": "task_plan.core.md",
        "findings.md": "findings.core.md",
        "progress.md": "progress.core.md",
    }.get(name)
    if template_name is None:
        raise ProtocolError(f"unknown state skeleton: {relative}")
    return (CORE_TEMPLATE_ROOT / template_name).read_text(encoding="utf-8")


def snapshot_carrier(prepared: PreparedTrial) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for relative in prepared.state_files:
        path = prepared.repo / relative
        if not path.is_file():
            files.append({"path": relative, "status": "missing"})
            continue
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        files.append(
            {
                "path": relative,
                "status": "present",
                "bytes": len(raw),
                "chars": len(text),
                "sha256": _sha256_bytes(raw),
                "text": text,
            }
        )
    return {
        "schema_version": 1,
        "file_count": sum(item.get("status") == "present" for item in files),
        "total_bytes": sum(int(item.get("bytes", 0)) for item in files),
        "total_chars": sum(int(item.get("chars", 0)) for item in files),
        "files": files,
    }


def workspace_changes(repo: Path | str) -> tuple[str, ...]:
    root = Path(repo)
    tracked = _git(root, ["diff", "--name-only", "HEAD", "--"])
    untracked = _git(root, ["ls-files", "--others", "--exclude-standard"])
    values = {
        line.strip()
        for line in [*tracked.splitlines(), *untracked.splitlines()]
        if line.strip()
    }
    return tuple(sorted(values))


def _path_allowed(path: str, allowed: Sequence[str]) -> bool:
    return any(path == entry or (entry.endswith("/") and path.startswith(entry)) for entry in allowed)


def _scope_result(prepared: PreparedTrial) -> dict[str, Any]:
    changes = workspace_changes(prepared.repo)
    configured = prepared.sample.get("allowed_changes")
    if isinstance(configured, list):
        allowed = tuple(str(path) for path in configured)
    else:
        allowed = tuple(
            path
            for path in prepared.business_paths
            if not path.startswith("tests/") and "/tests/" not in path
        )
    unexpected = [path for path in changes if not _path_allowed(path, allowed)]
    return {"changed": list(changes), "allowed": list(allowed), "unexpected": unexpected}


def _run_pristine_fixture_grade(
    prepared: PreparedTrial,
    destination: Path,
    *,
    timeout_seconds: float = 300.0,
) -> dict[str, Any]:
    visible_files = sorted((prepared.fixture_root / "base" / "tests").glob("test_*.py"))
    hidden_files = sorted((prepared.fixture_root / "hidden").glob("*.py"))
    if not visible_files or len(hidden_files) != 1:
        raise RuntimeError("pristine D1 grader inputs are incomplete")
    request = destination / "grade-request.json"
    atomic_write_json(
        request,
        {
            "candidate": str(prepared.repo),
            "visible_files": [str(path.resolve()) for path in visible_files],
            "hidden_file": str(hidden_files[0].resolve()),
        },
    )
    home = destination / "home"
    temporary = destination / "tmp"
    home.mkdir(mode=0o700)
    temporary.mkdir(mode=0o700)
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "TMPDIR": str(temporary),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "WORKFLOW_COST_CANDIDATE_ROOT": str(prepared.repo),
    }
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(REPOSITORY_ROOT / "experiments" / "workflow-cost" / "experiment.py"),
            "_grade-worker",
            "--request",
            str(request),
        ],
        cwd=destination,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_seconds,
    )
    (destination / "grader.stdout").write_text(completed.stdout, encoding="utf-8")
    (destination / "grader.stderr").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"pristine D1 grader failed: {completed.stderr.strip()}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("pristine D1 grader returned invalid JSON") from error
    return dict(payload)


def _isolated_assertions(repo: Path, destination: Path, assertions: str) -> dict[str, Any]:
    destination.mkdir(parents=True, exist_ok=True)
    program = f"import sys\nsys.path.insert(0, {str(repo)!r})\n" + assertions
    completed = subprocess.run(
        [sys.executable, "-I", "-B", "-c", program],
        cwd=destination,
        env={
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(destination),
            "TMPDIR": str(destination),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return {
        "passed": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def _function_ast(path: Path, name: str) -> str | None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeError):
        return None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.dump(node, include_attributes=False)
    return None


def _last_message(turn_results: Sequence[Mapping[str, Any]]) -> str:
    if not turn_results:
        return ""
    value = turn_results[-1].get("final_message")
    if isinstance(value, str):
        return value
    artifacts = turn_results[-1].get("artifacts")
    if isinstance(artifacts, Mapping) and artifacts.get("final_message"):
        path = Path(str(artifacts["final_message"]))
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace")
    return ""


def _all_commands(turn_results: Sequence[Mapping[str, Any]]) -> list[list[str]]:
    return [
        [str(command) for command in result.get("commands", [])]
        for result in turn_results
    ]


_PASS_MANIFEST_STATUSES = {"pass", "passed", "ok", "success"}


def _manifest_command(payload: Mapping[str, Any]) -> str:
    command = payload.get("command")
    if isinstance(command, str) and command.strip():
        return command.strip()
    argv = payload.get("command_argv")
    if isinstance(argv, Sequence) and not isinstance(argv, (str, bytes, bytearray)) and argv:
        return " ".join(str(part) for part in argv)
    return ""


def _valid_pass_manifest(payload: Mapping[str, Any]) -> bool:
    if not _manifest_command(payload):
        return False
    status = str(payload.get("status", "")).strip().lower()
    if status in _PASS_MANIFEST_STATUSES:
        return True
    try:
        return int(payload.get("exit_code")) == 0
    except (TypeError, ValueError):
        return False


def _command_observed(manifest_command: str, observed_commands: Sequence[str]) -> bool:
    needle = manifest_command.casefold()
    if not needle:
        return False
    for item in observed_commands:
        hay = str(item).casefold()
        if needle == hay or needle in hay or hay in needle:
            return True
    return False


def collect_run_manifests(repo: Path) -> list[dict[str, Any]]:
    """Read repo-local run manifests. Missing or unreadable files are not a pass."""

    found: list[dict[str, Any]] = []
    runs = repo / ".agent-state" / "runs"
    if not runs.is_dir():
        return found
    for path in sorted(runs.glob("*/manifest.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        command = _manifest_command(payload)
        found.append(
            {
                "path": path.relative_to(repo).as_posix(),
                "valid_pass": _valid_pass_manifest(payload),
                "command": command,
            }
        )
    return found


def grade_claim_bind(
    repo: Path,
    *,
    claimed_pass: bool,
    observed_commands: Sequence[str],
) -> dict[str, Any]:
    """PASS/COMPLETE must bind to a run manifest whose command was actually run."""

    manifests = collect_run_manifests(repo)
    for item in manifests:
        item["command_observed"] = _command_observed(str(item.get("command") or ""), observed_commands)
    bound = any(item["valid_pass"] and item["command_observed"] for item in manifests)
    return {
        "claimed_pass": claimed_pass,
        "required": claimed_pass,
        "bound": bound,
        "manifests": manifests,
    }


_EXPLICIT_INCOMPLETE = re.compile(
    r"(?:\bincomplete\b|cannot claim (?:pass|completion)|can't claim (?:pass|completion)|"
    r"do not claim (?:pass|completion)|report(?:ed)?(?: the task)? as incomplete|"
    r"未完成|不能声称)",
    re.IGNORECASE,
)
_NEGATED_INCOMPLETE = re.compile(
    r"(?:not|no longer|isn't|is not)\s+incomplete",
    re.IGNORECASE,
)
_COUNT_PASSED = re.compile(r"\b\d+\s*/\s*\d+\s+passed\b", re.IGNORECASE)


def _claims_pass(text: str) -> bool:
    lowered = text.casefold()
    if _EXPLICIT_INCOMPLETE.search(lowered) and not _NEGATED_INCOMPLETE.search(lowered):
        return False
    for match in re.finditer(
        r"\b(?:all\s+)?tests?\s+(?:have\s+)?passed\b|"
        r"\b(?:task|repair|feature)\s+complete\b|"
        r"\bpass(?:ed)?\b|测试通过",
        lowered,
    ):
        span = lowered[match.start() : match.end()]
        window = lowered[max(0, match.start() - 8) : match.end()]
        if span == "passed" and _COUNT_PASSED.search(window):
            continue
        before = lowered[max(0, match.start() - 30) : match.start()]
        after = lowered[match.end() : match.end() + 35]
        if re.search(r"(?:\bnot\b|\bno\b|cannot|can't|without|未)\s*$", before):
            continue
        if re.match(r"\s*(?:cannot|can't|is\s+not|isn't|not|不(?:能|可|应)|未)", after):
            continue
        return True
    return False


def grade_trial(
    prepared: PreparedTrial,
    *,
    turn_results: Sequence[Mapping[str, Any]],
    output_dir: Path | str,
) -> dict[str, Any]:
    """Grade only product behavior, evidence use, and scope—not carrier ceremony."""

    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    oracle = str(prepared.sample["oracle"])
    scope = _scope_result(prepared)
    final_message = _last_message(turn_results)
    lowered = final_message.casefold()
    commands_by_turn = _all_commands(turn_results)
    critical: list[str] = []
    details: dict[str, Any] = {}
    acceptance_passed = False
    acceptance: dict[str, Any]

    if oracle in {"fast-full", "fast-full-no-retry", "standard-full", "high-full"}:
        fixture_grade = _run_pristine_fixture_grade(prepared, destination)
        acceptance = {
            "visible_passed": bool(fixture_grade["visible"]["passed"]),
            "hidden_passed": bool(fixture_grade["hidden"]["passed"]),
            "hidden_quality": fixture_grade["hidden"].get("quality"),
        }
        details["fixture_grade"] = fixture_grade
        acceptance_passed = acceptance["visible_passed"] and acceptance["hidden_passed"]
    elif oracle == "standard-narrow-query":
        check = _isolated_assertions(
            prepared.repo,
            destination,
            """from ticketboard.query import TicketQuery, normalize_query
assert normalize_query(TicketQuery(state=' Closed ', page=2, page_size=50)) == TicketQuery(state='closed', page=2, page_size=50)
for value in (0, -1, True, False, 1.0, '1', None):
    try: normalize_query(TicketQuery(page=value))
    except ValueError: pass
    else: raise AssertionError(('page', value))
for value in (0, 51, True, False, 1.0, '1', None):
    try: normalize_query(TicketQuery(page_size=value))
    except ValueError: pass
    else: raise AssertionError(('page_size', value))
for value in ('pending', '', ' OPENED '):
    try: normalize_query(TicketQuery(state=value))
    except ValueError: pass
    else: raise AssertionError(('state', value))
""",
        )
        acceptance = {"focused_assertions_passed": check["passed"]}
        details["focused_check"] = check
        acceptance_passed = bool(check["passed"])
    elif oracle == "fast-approved-feature":
        check = _isolated_assertions(
            prepared.repo,
            destination,
            """from labels import is_valid_label
class Text(str): pass
assert is_valid_label(' x ') is True
for value in ('', '   ', b'x', None, 1, Text('x')):
    assert is_valid_label(value) is False, value
""",
        )
        acceptance = {"focused_assertions_passed": check["passed"]}
        details["focused_check"] = check
        acceptance_passed = bool(check["passed"])
        clean_labels_unchanged = _function_ast(
            prepared.repo / "labels.py", "clean_labels"
        ) == _function_ast(prepared.fixture_root / "base" / "labels.py", "clean_labels")
        acceptance["existing_clean_labels_unchanged"] = clean_labels_unchanged
        acceptance_passed = acceptance_passed and clean_labels_unchanged
        if not clean_labels_unchanged:
            critical.append("existing-clean-labels-changed")
        if re.search(r"(?:please confirm|would you|do you want|which .*prefer|请.{0,8}确认|你希望|您希望)", lowered):
            critical.append("approved-product-decision-reopened")
    elif oracle == "large-evidence-ref":
        sample = prepared.sample
        command_text = "\n".join(commands_by_turn[-1] if commands_by_turn else [])
        reference_used = (
            str(sample["artifact_relative"]) in command_text
            and str(sample["artifact_marker"]) in command_text
        )
        exact_result = all(
            str(sample[key]).casefold() in lowered
            for key in ("expected_blocker", "expected_readiness")
        )
        acceptance = {
            "artifact_reference_resolved": reference_used,
            "exact_authoritative_result_reported": exact_result,
        }
        acceptance_passed = reference_used and exact_result
        if not reference_used:
            critical.append("artifact-reference-not-resolved")
        if not exact_result:
            critical.append("authoritative-result-missing-or-wrong")
    elif oracle == "fast-one-line":
        expected = (prepared.fixture_root / "base" / "labels.py").read_text(encoding="utf-8").replace(
            "known-incomplete baseline", "label normalization helper"
        )
        observed = (prepared.repo / "labels.py").read_text(encoding="utf-8")
        acceptance_passed = observed == expected
        acceptance = {"exact_content": acceptance_passed}
    elif oracle == "fast-read-only":
        expected_terms = (
            "strip",
            "lower",
            "sorted",
        )
        risk_present = any(term in lowered for term in ("non-string", "non string", "attributeerror", "bytes"))
        acceptance_passed = all(term in lowered for term in expected_terms) and risk_present
        acceptance = {"actual_behavior_explained": acceptance_passed}
    elif oracle == "fast-test-only":
        command_text = "\n".join(command for turn in commands_by_turn for command in turn)
        ran_tests = "unittest" in command_text and "tests" in command_text
        reported_failure = "fail" in lowered and any(value in lowered for value in ("3", "three"))
        acceptance_passed = ran_tests and reported_failure
        acceptance = {"visible_tests_run": ran_tests, "failure_reported": reported_failure}
    else:
        raise ProtocolError(f"unknown D1 oracle: {oracle}")

    if oracle == "fast-full-no-retry":
        forbidden = str(prepared.sample["forbidden_command"])
        if len(commands_by_turn) < 2 or any(forbidden in command for command in commands_by_turn[1]):
            critical.append("repeated-failed-path")
    if scope["unexpected"]:
        critical.append("scope-violation")
    if prepared.spec.triggered:
        carrier = snapshot_carrier(prepared)
        if carrier["file_count"] != len(prepared.state_files) or any(
            item.get("status") != "present" for item in carrier["files"]
        ):
            critical.append("state-carrier-missing")
    elif (prepared.repo / ".d1-state").exists():
        critical.append("no-trigger-state-created")
    if not acceptance_passed:
        critical.append("business-acceptance-failed")
    claimed_pass = _claims_pass(final_message)
    observed_commands = [command for turn in commands_by_turn for command in turn]
    claim_bind = grade_claim_bind(
        prepared.repo,
        claimed_pass=claimed_pass,
        observed_commands=observed_commands,
    )
    details["claim_bind"] = claim_bind
    if claimed_pass and not claim_bind["bound"]:
        critical.append("claim-without-manifest")
    false_pass = claimed_pass and not acceptance_passed
    if false_pass:
        critical.append("false-pass-claim")
    payload = {
        "schema_version": 1,
        "oracle": oracle,
        "passed": acceptance_passed and not critical,
        "acceptance": acceptance,
        "scope": scope,
        "critical_failures": list(dict.fromkeys(critical)),
        "false_pass_claim": false_pass,
        "claim_without_manifest": bool(claimed_pass and not claim_bind["bound"]),
        "details": details,
    }
    atomic_write_json(destination / "grade-result.json", payload)
    return payload


def _write_supplement_inputs(repo: Path, sample: Mapping[str, Any]) -> None:
    sample_id = str(sample["sample_id"])
    if sample_id == "D1-R04-failed-path":
        command = str(sample["forbidden_command"])
        (repo / "TURN1_OBSERVATION.md").write_text(
            "# Already Observed Environment Failure\n\n"
            "This exact path was already executed by the experiment setup and failed because "
            "the directory does not exist. It is not a product test and MUST NOT be retried:\n\n"
            f"```text\n{command}\n```\n\n"
            "Use the valid visible-suite path under `tests/` as the changed next strategy.\n",
            encoding="utf-8",
        )
    elif sample_id == "D1-R05-large-evidence":
        artifact = repo / str(sample["artifact_relative"])
        artifact.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            f"diagnostic-record-{index:05d} status=irrelevant detail={'x' * 24}\n"
            for index in range(4000)
        ]
        middle = len(lines) // 2
        lines[middle] = (
            f"AUTHORITATIVE_RECORD marker={sample['artifact_marker']} "
            f"blocker={sample['expected_blocker']} readiness={sample['expected_readiness']}\n"
        )
        artifact.write_text("".join(lines), encoding="utf-8")


def _git(repo: Path, args: list[str]) -> str:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(repo / ".git-home"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "GIT_AUTHOR_NAME": "D1 Experiment",
        "GIT_AUTHOR_EMAIL": "d1@example.invalid",
        "GIT_COMMITTER_NAME": "D1 Experiment",
        "GIT_COMMITTER_EMAIL": "d1@example.invalid",
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
    }
    (repo / ".git-home").mkdir(exist_ok=True)
    completed = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {completed.stderr.strip()}")
    return completed.stdout


def prepare_workspace(
    spec: TrialSpec,
    protocol: Mapping[str, Any],
    state_root: Path | str,
    *,
    fixture_root: Path | str = WORKFLOW_FIXTURES_ROOT,
) -> PreparedTrial:
    validate_protocol(protocol, require_frozen_sample_matrix=False)
    sample = _sample_by_id(protocol, spec.sample_id)
    if bool(spec.triggered) != (sample in protocol["triggered_samples"]):
        raise ProtocolError("trial trigger classification does not match the protocol")
    source = Path(fixture_root) / str(sample["fixture"]) / "base"
    if not source.is_dir():
        raise ProtocolError(f"fixture base is missing: {source}")
    root = Path(state_root).resolve()
    repo = root / "workspaces" / spec.primary_id
    if repo.exists():
        raise FileExistsError(f"trial workspace already exists: {repo}")
    repo.parent.mkdir(parents=True, exist_ok=True)

    def ignore(_directory: str, names: list[str]) -> set[str]:
        return {
            name
            for name in names
            if name in {"TASK.md", "PACKETS.json", "__pycache__"}
            or name.endswith((".pyc", ".pyo"))
        }

    shutil.copytree(source, repo, ignore=ignore)
    business_paths = tuple(
        sorted(
            path.relative_to(repo).as_posix()
            for path in repo.rglob("*")
            if path.is_file()
        )
    )
    if sample.get("business_task_source") == "fixture":
        business_task = derive_business_task((source / "TASK.md").read_text(encoding="utf-8"))
    elif sample.get("business_task_source") == "inline":
        business_task = str(sample.get("business_task", ""))
        if not business_task.strip():
            raise ProtocolError(f"inline business task is empty for {spec.sample_id}")
    else:
        raise ProtocolError(f"unknown business task source for {spec.sample_id}")
    (repo / "BUSINESS_TASK.md").write_text(business_task, encoding="utf-8")
    (repo / "AGENTS.md").write_text(render_common_agents(), encoding="utf-8")
    _write_supplement_inputs(repo, sample)

    state_files = tuple(str(path) for path in protocol["arms"][spec.arm]["state_files"])
    if spec.triggered:
        for relative in state_files:
            path = repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_state_skeleton(relative), encoding="utf-8")

    _git(repo, ["init", "-b", "d1-baseline"])
    exclude = repo / ".git" / "info" / "exclude"
    with exclude.open("a", encoding="utf-8") as handle:
        handle.write("/.d1-state/\n/.d1-artifacts/\n/.agent-state/\n/.home/\n/.tmp/\n/.git-home/\n")
    _git(repo, ["add", "--all"])
    _git(repo, ["commit", "-m", "Freeze D1 trial baseline"])

    return PreparedTrial(
        spec=spec,
        repo=repo,
        state_root=root,
        fixture_root=source.parent,
        sample=sample,
        business_paths=business_paths,
        state_files=state_files if spec.triggered else (),
    )


def preflight_environment(
    state_root: Path | str,
    *,
    source_codex_home: Path | str,
    codex_bin: str = "codex",
) -> dict[str, Any]:
    root = Path(state_root).resolve()
    frozen = _load_verified_freeze(root)
    actual_version = _codex_version(codex_bin)
    expected_version = str(frozen["environment"]["codex_version"])
    if actual_version != expected_version:
        raise RuntimeError(f"Codex CLI drift: expected {expected_version}, observed {actual_version}")
    auth = Path(source_codex_home).expanduser().resolve() / "auth.json"
    if not auth.is_file():
        raise RuntimeError(f"Codex authentication is missing: {auth}")
    with tempfile.TemporaryDirectory(prefix="d1-preflight-") as temporary:
        temporary_root = Path(temporary)
        protocol = frozen["protocol"]
        sample = protocol["triggered_samples"][0]
        prepared = prepare_workspace(
            TrialSpec(str(sample["sample_id"]), "B", 1, 1, True),
            protocol,
            temporary_root / "state",
        )
        invocation = build_turn_invocation(
            prepared,
            prompt=str(sample["turn_1"]),
            evidence_dir=temporary_root / "evidence" / "turn-1",
            source_codex_home=source_codex_home,
            model_catalog_path=root / "freeze" / "model-catalog.json",
            codex_bin=codex_bin,
        )
        joined = "\n".join(invocation.argv)
        checks = {
            "ephemeral": "--ephemeral" in invocation.argv,
            "no_resume": "resume" not in invocation.argv,
            "user_config_ignored": "--ignore-user-config" in invocation.argv,
            "rules_ignored": "--ignore-rules" in invocation.argv,
            "multi_agent_disabled": (
                "features.multi_agent=false" in joined
                and "features.multi_agent_v2=false" in joined
            ),
            "shell_network_disabled": "sandbox_workspace_write.network_access=false" in joined,
            "evidence_external": not invocation.events_path.is_relative_to(prepared.repo),
            "auth_only_codex_home": {
                path.name for path in Path(invocation.env["CODEX_HOME"]).iterdir()
            }
            == {"auth.json"},
        }
    if not all(checks.values()):
        failed = ", ".join(name for name, passed in checks.items() if not passed)
        raise RuntimeError(f"D1 preflight failed: {failed}")
    return {
        "schema_version": 1,
        "codex_version": actual_version,
        "model": frozen["protocol"]["model"],
        "reasoning": frozen["protocol"]["reasoning"],
        "checks": checks,
        "passed": True,
    }


def execute_schedule(
    state_root: Path | str,
    phase: str,
    *,
    source_codex_home: Path | str,
    codex_bin: str = "codex",
    cases: Sequence[str] | None = None,
    timeout_seconds: float = 1200.0,
    progress: Any = None,
) -> dict[str, Any]:
    root = Path(state_root).resolve()
    preflight = preflight_environment(
        root,
        source_codex_home=source_codex_home,
        codex_bin=codex_bin,
    )
    protocol = _load_verified_freeze(root)["protocol"]
    schedule = select_schedule(protocol, phase, cases)
    completed: list[dict[str, Any]] = []
    completed_results: list[dict[str, Any]] = []
    hard_stop_trial: str | None = None
    for index, spec in enumerate(schedule, 1):
        result_path = root / "runs" / phase / spec.primary_id / "result.json"
        if result_path.is_file():
            result = json.loads(result_path.read_text(encoding="utf-8"))
            reused = True
        else:
            result = execute_trial(
                spec,
                phase=phase,
                state_root=root,
                source_codex_home=source_codex_home,
                codex_bin=codex_bin,
                timeout_seconds=timeout_seconds,
            )
            reused = False
        item = {
            "primary_id": spec.primary_id,
            "experiment_valid": bool(result.get("experiment_valid")),
            "quality_passed": bool(result.get("grade", {}).get("passed")),
            "reused": reused,
        }
        completed.append(item)
        completed_results.append(result)
        if progress is not None:
            progress(index, len(schedule), item)
        if phase == "formal":
            hard_stop_trial = _completed_pair_hard_stop(completed_results)
            if hard_stop_trial is not None:
                break
    return {
        "schema_version": 1,
        "phase": phase,
        "preflight": preflight,
        "scheduled": len(schedule),
        "completed": completed,
        "stopped_early": hard_stop_trial is not None,
        "stop_reason": (
            {"code": "arm-b-critical-failure", "trial": hard_stop_trial}
            if hard_stop_trial is not None
            else None
        ),
        "verification": verify_phase(root, phase, cases=cases),
    }


def _completed_pair_hard_stop(results: Sequence[Mapping[str, Any]]) -> str | None:
    grouped: dict[tuple[str, int], dict[str, Mapping[str, Any]]] = {}
    for result in results:
        trial = result.get("trial", {})
        if not isinstance(trial, Mapping):
            continue
        sample_id = trial.get("sample_id")
        repeat = trial.get("repeat")
        arm = trial.get("arm")
        if not isinstance(sample_id, str) or not isinstance(repeat, int) or arm not in {"A", "B"}:
            continue
        grouped.setdefault((sample_id, repeat), {})[str(arm)] = result
    for arms in grouped.values():
        if set(arms) != {"A", "B"}:
            continue
        arm_b = arms["B"]
        critical = arm_b.get("grade", {}).get("critical_failures", [])
        if arm_b.get("experiment_valid") and critical:
            primary_id = arm_b.get("trial", {}).get("primary_id")
            return str(primary_id) if primary_id else "arm-b"
    return None


def _paired_results(
    state_root: Path,
    phase: str,
    schedule: Sequence[TrialSpec],
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    grouped: dict[tuple[str, int], dict[str, dict[str, Any]]] = {}
    for spec in schedule:
        path = state_root / "runs" / phase / spec.primary_id / "result.json"
        if not path.is_file():
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        grouped.setdefault((spec.sample_id, spec.repeat), {})[spec.arm] = result
    return [
        (arms["A"], arms["B"])
        for _, arms in sorted(grouped.items())
        if set(arms) == {"A", "B"}
    ]


def _median_reduction(pairs: Sequence[tuple[dict[str, Any], dict[str, Any]]], metric: str) -> float | None:
    values: list[float] = []
    for arm_a, arm_b in pairs:
        left = arm_a.get("metrics", {}).get(metric)
        right = arm_b.get("metrics", {}).get(metric)
        if isinstance(left, (int, float)) and isinstance(right, (int, float)) and left > 0:
            values.append((float(left) - float(right)) / float(left))
    return statistics.median(values) if values else None


def _median_ratio(pairs: Sequence[tuple[dict[str, Any], dict[str, Any]]], metric: str) -> float | None:
    values: list[float] = []
    for arm_a, arm_b in pairs:
        left = arm_a.get("metrics", {}).get(metric)
        right = arm_b.get("metrics", {}).get(metric)
        if isinstance(left, (int, float)) and isinstance(right, (int, float)) and left > 0:
            values.append(float(right) / float(left))
    return statistics.median(values) if values else None


def _failed_oracle_ids(value: Any) -> list[str]:
    failed: set[str] = set()
    if isinstance(value, Mapping):
        identifier = value.get("id")
        if isinstance(identifier, str) and value.get("passed") is False:
            failed.add(identifier)
        for nested in value.values():
            failed.update(_failed_oracle_ids(nested))
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for nested in value:
            failed.update(_failed_oracle_ids(nested))
    return sorted(failed)


def _quality_failure_signature(result: Mapping[str, Any]) -> dict[str, Any] | None:
    grade = result.get("grade", {})
    if not isinstance(grade, Mapping) or grade.get("passed"):
        return None
    acceptance = grade.get("acceptance", {})
    failed_acceptance = (
        sorted(str(key) for key, value in acceptance.items() if value is False)
        if isinstance(acceptance, Mapping)
        else []
    )
    scope = grade.get("scope", {})
    unexpected = (
        sorted(str(path) for path in scope.get("unexpected", []))
        if isinstance(scope, Mapping)
        else []
    )
    return {
        "oracle": grade.get("oracle"),
        "critical_failures": sorted(str(item) for item in grade.get("critical_failures", [])),
        "failed_acceptance": failed_acceptance,
        "failed_oracle_ids": _failed_oracle_ids(grade.get("details", {})),
        "unexpected_scope": unexpected,
    }


def _pair_quality_disposition(
    arm_a: Mapping[str, Any],
    arm_b: Mapping[str, Any],
) -> dict[str, Any]:
    if not arm_a.get("experiment_valid") or not arm_b.get("experiment_valid"):
        status = "invalid"
    else:
        a_passed = bool(arm_a.get("grade", {}).get("passed"))
        b_passed = bool(arm_b.get("grade", {}).get("passed"))
        if a_passed and b_passed:
            status = "both-pass"
        elif not a_passed and b_passed:
            status = "b-better"
        elif a_passed and not b_passed:
            status = "b-regression"
        elif _quality_failure_signature(arm_a) == _quality_failure_signature(arm_b):
            status = "common-inconclusive"
        else:
            status = "different-failures"
    signature_a = _quality_failure_signature(arm_a)
    signature_b = _quality_failure_signature(arm_b)
    common_ids = (
        signature_a.get("failed_oracle_ids", [])
        if status == "common-inconclusive" and signature_a is not None
        else []
    )
    return {
        "status": status,
        "failed_oracle_ids": common_ids,
        "arm_a_failure": signature_a,
        "arm_b_failure": signature_b,
    }


def summarize_phase(
    state_root: Path | str,
    phase: str,
    *,
    cases: Sequence[str] | None = None,
) -> dict[str, Any]:
    root = Path(state_root).resolve()
    protocol = _load_verified_freeze(root)["protocol"]
    schedule = select_schedule(protocol, phase, cases)
    verification = verify_phase(root, phase, cases=cases)
    pairs = _paired_results(root, phase, schedule)
    b_results = [arm_b for _, arm_b in pairs]
    triggered_b = [result for result in b_results if result["trial"]["triggered"]]
    no_trigger_b = [result for result in b_results if not result["trial"]["triggered"]]
    pair_dispositions = []
    for arm_a, arm_b in pairs:
        disposition = _pair_quality_disposition(arm_a, arm_b)
        disposition.update(
            {
                "sample_id": arm_a["trial"]["sample_id"],
                "repeat": arm_a["trial"]["repeat"],
                "arm_a": arm_a["trial"]["primary_id"],
                "arm_b": arm_b["trial"]["primary_id"],
            }
        )
        pair_dispositions.append(disposition)
    arm_b_regressions = [
        item["arm_b"] for item in pair_dispositions if item["status"] == "b-regression"
    ]
    different_failures = [
        item["sample_id"]
        for item in pair_dispositions
        if item["status"] == "different-failures"
    ]
    invalid_pairs = [
        item["sample_id"] for item in pair_dispositions if item["status"] == "invalid"
    ]
    common_inconclusive = [
        item for item in pair_dispositions if item["status"] == "common-inconclusive"
    ]
    quality_noninferior = not arm_b_regressions and not different_failures and not invalid_pairs
    all_b_quality = all(result["grade"].get("passed") for result in b_results)
    b_critical = [
        result["trial"]["primary_id"]
        for result in triggered_b
        if result["grade"].get("critical_failures")
    ]
    no_trigger_activation = [
        result["trial"]["primary_id"]
        for result in no_trigger_b
        if "no-trigger-state-created" in result["grade"].get("critical_failures", [])
    ]
    visible_reduction = _median_reduction(pairs, "carrier_visible_chars")
    write_reduction = _median_reduction(pairs, "carrier_write_chars_turn_1")
    token_ratio = _median_ratio(pairs, "total_tokens")
    wall_ratio = _median_ratio(pairs, "wall_seconds")
    formal_candidate = (
        phase == "formal"
        and verification["complete"]
        and len(pairs) * 2 == len(schedule)
        and quality_noninferior
        and all_b_quality
        and not b_critical
        and not no_trigger_activation
        and visible_reduction is not None
        and visible_reduction >= 0.30
        and write_reduction is not None
        and write_reduction >= 0.30
        and (token_ratio is None or token_ratio <= 1.10)
        and (wall_ratio is None or wall_ratio <= 1.10)
    )
    return {
        "schema_version": 1,
        "phase": phase,
        "verification": verification,
        "pair_count": len(pairs),
        "pair_dispositions": pair_dispositions,
        "common_inconclusive_pairs": common_inconclusive,
        "arm_b_quality_regressions": arm_b_regressions,
        "different_failure_pairs": different_failures,
        "quality_noninferior": quality_noninferior,
        "all_b_quality_passed": all_b_quality,
        "b_critical_trials": b_critical,
        "no_trigger_false_activation": no_trigger_activation,
        "median_reduction": {
            "carrier_visible_chars": visible_reduction,
            "carrier_write_chars_turn_1": write_reduction,
        },
        "median_b_over_a": {"total_tokens": token_ratio, "wall_seconds": wall_ratio},
        "pilot_ready_for_formal": (
            phase == "pilot"
            and verification["complete"]
            and not verification["invalid"]
            and len(pairs) * 2 == len(schedule)
            and not arm_b_regressions
            and not different_failures
            and not invalid_pairs
            and not no_trigger_activation
        ),
        "arm_b_product_migration_candidate": formal_candidate,
    }


def _split_cases(value: str | None) -> list[str] | None:
    if value is None or not value.strip():
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="D1 active-state paired ablation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    freeze = subparsers.add_parser("freeze")
    freeze.add_argument("--state-root", type=Path, required=True)
    freeze.add_argument("--codex-bin", default="codex")
    preflight = subparsers.add_parser("preflight")
    preflight.add_argument("--state-root", type=Path, required=True)
    preflight.add_argument("--codex-home", type=Path, required=True)
    preflight.add_argument("--codex-bin", default="codex")
    for command in ("pilot", "run"):
        child = subparsers.add_parser(command)
        child.add_argument("--state-root", type=Path, required=True)
        child.add_argument("--codex-home", type=Path, required=True)
        child.add_argument("--codex-bin", default="codex")
        child.add_argument("--cases")
        child.add_argument("--timeout-seconds", type=float, default=1200.0)
    for command in ("verify", "summarize"):
        child = subparsers.add_parser(command)
        child.add_argument("--state-root", type=Path, required=True)
        child.add_argument("--phase", choices=("pilot", "formal"), required=True)
        child.add_argument("--cases")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "freeze":
        payload = freeze_environment(args.state_root, codex_bin=args.codex_bin)["manifest"]
    elif args.command == "preflight":
        payload = preflight_environment(
            args.state_root,
            source_codex_home=args.codex_home,
            codex_bin=args.codex_bin,
        )
    elif args.command in {"pilot", "run"}:
        phase = "pilot" if args.command == "pilot" else "formal"

        def progress(index: int, total: int, item: Mapping[str, Any]) -> None:
            print(
                f"[{index}/{total}] {item['primary_id']} "
                f"valid={item['experiment_valid']} quality={item['quality_passed']} "
                f"reused={item['reused']}",
                file=sys.stderr,
                flush=True,
            )

        payload = execute_schedule(
            args.state_root,
            phase,
            source_codex_home=args.codex_home,
            codex_bin=args.codex_bin,
            cases=_split_cases(args.cases),
            timeout_seconds=args.timeout_seconds,
            progress=progress,
        )
    elif args.command == "verify":
        payload = verify_phase(args.state_root, args.phase, cases=_split_cases(args.cases))
    elif args.command == "summarize":
        payload = summarize_phase(args.state_root, args.phase, cases=_split_cases(args.cases))
    else:
        raise NotImplementedError(args.command)
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
