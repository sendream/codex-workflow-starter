"""Formal verification and reporting for the workflow-cost experiment."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import statistics
from typing import Any, Mapping
import uuid

from experiment import build_schedule, load_matrix, parse_jsonl, summarize


EXPERIMENT_ROOT = Path(__file__).resolve().parent
_SECRET_ASSIGNMENT = re.compile(
    r"(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|AWS_SECRET_ACCESS_KEY|GITHUB_TOKEN|GH_TOKEN)"
    r"[\"']?\s*[:=]\s*[\"']?[^\s\"',}]+",
    re.IGNORECASE,
)
_SECRET_LITERAL = re.compile(
    r"(?:(?<![A-Za-z0-9_])sk-[A-Za-z0-9_-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
_SECRET_ASSIGNMENT_BYTES = re.compile(_SECRET_ASSIGNMENT.pattern.encode("ascii"), re.IGNORECASE)
_SECRET_LITERAL_BYTES = re.compile(_SECRET_LITERAL.pattern.encode("ascii"))
_SPAWN_FAILURE_BYTES = re.compile(
    rb"(?:collab\s+spawn\s+failed|spawn_agent\s+(?:could\s+not|failed))",
    re.IGNORECASE,
)
_SCAN_CHUNK_BYTES = 64 * 1024
_HEREDOC_DELIMITER = re.compile(
    r"<<-?\s*(?:'([^']+)'|\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))"
)


def _require_regular_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"{label} must be a regular non-symlink file: {path}")


def _read_json(path: Path) -> dict[str, Any]:
    _require_regular_file(path, "formal JSON artifact")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot read formal artifact: {path}") from error
    if not isinstance(payload, dict):
        raise RuntimeError(f"formal artifact is not a JSON object: {path}")
    return payload


def _load_frozen_design(state_root: Path | str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    root = Path(state_root).resolve()
    _require_regular_file(root / "freeze" / "matrix.json", "frozen matrix")
    matrix = load_matrix(root / "freeze" / "matrix.json")
    frozen = _read_json(root / "freeze" / "schedule.json")
    schedule = frozen.get("schedule")
    if not isinstance(schedule, list) or len(schedule) != 48:
        raise RuntimeError("frozen schedule must contain exactly 48 identities")
    identities = [_schedule_identity(entry) for entry in schedule if isinstance(entry, dict)]
    if len(identities) != 48 or len(set(identities)) != 48:
        raise RuntimeError("frozen schedule must contain 48 unique identities")
    expected_schedule = [
        {
            "task_id": trial.task_id,
            "cell": trial.cell,
            "repeat": trial.repeat,
            "order": trial.order,
            "timeout_seconds": trial.timeout_seconds,
            "primary_id": trial.primary_id,
        }
        for trial in build_schedule(matrix)
    ]
    expected = {_schedule_identity(entry) for entry in expected_schedule}
    if set(identities) != expected or schedule != expected_schedule:
        raise RuntimeError("frozen schedule identities/order do not match the frozen matrix")
    return matrix, schedule


def _schedule_identity(entry: Mapping[str, Any]) -> tuple[str, str, int]:
    try:
        return str(entry["task_id"]), str(entry["cell"]), int(entry["repeat"])
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("invalid identity in frozen schedule") from error


def _result_identity(payload: Mapping[str, Any]) -> tuple[str, str, int]:
    try:
        return (
            str(payload["fixture"]["task_id"]),
            str(payload["condition"]["cell"]),
            int(payload["fixture"]["repeat"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("formal result has an invalid identity") from error


def _trusted_facts(root: Path, matrix: Mapping[str, Any]) -> dict[str, Any]:
    capabilities = _read_json(root / "freeze" / "capabilities.json")
    gate = _read_json(root / "pilots" / "gate.json")
    if gate.get("ready_for_formal") is not True:
        raise RuntimeError("formal results exist without a passing pilot gate")
    checks = gate.get("checks")
    if not isinstance(checks, Mapping):
        raise RuntimeError("pilot gate checks are missing")
    capability_check = checks.get("capability")
    skill_disable = checks.get("skill_disable")
    strict_model = checks.get("strict_model")
    isolation_check = checks.get("isolation")
    if not all(
        isinstance(value, Mapping)
        for value in (capability_check, skill_disable, strict_model, isolation_check)
    ):
        raise RuntimeError("pilot gate trusted facts are incomplete")
    digest = capabilities.get("digest")
    frozen_baseline = capabilities.get("baseline_label")
    if not isinstance(digest, str) or not digest:
        raise RuntimeError("frozen capability digest is invalid")
    if capability_check.get("digest") != digest:
        raise RuntimeError("pilot/freeze capability digest mismatch")
    if capability_check.get("baseline_label") != frozen_baseline:
        raise RuntimeError("pilot/freeze capability baseline mismatch")
    effectiveness = skill_disable.get("effectiveness_proven") is True
    if not effectiveness and frozen_baseline != "host-conditioned":
        raise RuntimeError(
            "skill disable effectiveness is unproven; baseline must be host-conditioned"
        )
    requested_model = matrix.get("model")
    if strict_model.get("requested") != requested_model:
        raise RuntimeError("pilot/frozen requested model mismatch")
    isolation = isolation_check.get("status")
    if isolation not in {"os_enforced", "operational"}:
        raise RuntimeError(f"unknown isolation classification: {isolation}")
    return {
        "gate": gate,
        "capability_digest": digest,
        "baseline_label": frozen_baseline if effectiveness else "host-conditioned",
        "skill_disable_effectiveness_proven": effectiveness,
        "model_requested": requested_model,
        "service_tier": matrix.get("service_tier"),
        "isolation": isolation,
    }


def _validate_result_contract(
    entry: Mapping[str, Any],
    payload: Mapping[str, Any],
    matrix: Mapping[str, Any],
    facts: Mapping[str, Any],
    *,
    label: str,
) -> None:
    expected_fixture = {
        key: entry[key] for key in ("task_id", "repeat", "order", "timeout_seconds")
    }
    expected_condition = {
        "cell": entry["cell"],
        **dict(matrix["cells"][entry["cell"]]),
    }
    if payload.get("schema_version") != 1 or payload.get("fixture") != expected_fixture:
        raise RuntimeError(f"formal result fixture contract mismatch: {label}")
    if payload.get("condition") != expected_condition:
        raise RuntimeError(f"formal result condition contract mismatch: {label}")
    environment = payload.get("environment")
    expected_environment = {
        "model_requested": facts["model_requested"],
        "service_tier": facts["service_tier"],
        "capability_digest": facts["capability_digest"],
        "baseline_label": facts["baseline_label"],
    }
    if not isinstance(environment, Mapping) or any(
        environment.get(key) != value for key, value in expected_environment.items()
    ):
        raise RuntimeError(f"formal result environment contract mismatch: {label}")


def _load_result_indexes(
    state_root: Path | str,
    schedule: list[dict[str, Any]],
    matrix: Mapping[str, Any],
    facts: Mapping[str, Any],
) -> list[tuple[dict[str, Any], Path, dict[str, Any]]]:
    root = Path(state_root).resolve()
    result_root = root / "formal" / "results"
    observed = set(result_root.iterdir()) if result_root.is_dir() else set()
    expected = {result_root / f"{entry['primary_id']}.json" for entry in schedule}
    if observed != expected:
        missing = sorted(path.name for path in expected - observed)
        stray = sorted(path.name for path in observed - expected)
        raise RuntimeError(f"formal result index set mismatch; missing={missing}, stray={stray}")
    loaded: list[tuple[dict[str, Any], Path, dict[str, Any]]] = []
    seen: set[tuple[str, str, int]] = set()
    for entry in schedule:
        path = result_root / f"{entry['primary_id']}.json"
        index = _read_json(path)
        if index.get("schema_version") != 1:
            raise RuntimeError(f"formal result index schema mismatch: {path.name}")
        if index.get("primary_id") != entry["primary_id"]:
            raise RuntimeError(f"primary id mismatch in result index: {path.name}")
        result = index.get("result")
        if not isinstance(result, dict):
            raise RuntimeError(f"primary result is missing from index: {path.name}")
        identity = _result_identity(result)
        if identity != _schedule_identity(entry):
            raise RuntimeError(f"primary result identity mismatch: {path.name}")
        _validate_result_contract(entry, result, matrix, facts, label=path.name)
        if identity in seen:
            raise RuntimeError(f"duplicate primary result identity: {identity}")
        seen.add(identity)
        loaded.append((entry, path, index))
    if len(loaded) != 48:
        raise RuntimeError("formal result index must contain exactly 48 primaries")
    return loaded


def load_formal_results(state_root: Path | str) -> list[dict[str, Any]]:
    root = Path(state_root).resolve()
    result_root = root / "formal" / "results"
    if not result_root.is_dir() or not any(result_root.iterdir()):
        raise RuntimeError("zero formal results found")
    matrix, schedule = _load_frozen_design(root)
    facts = _trusted_facts(root, matrix)
    return [
        index["result"]
        for _entry, _path, index in _load_result_indexes(
            root, schedule, matrix, facts
        )
    ]


def _attempt_number(path: Path) -> int:
    match = re.fullmatch(r"attempt-(\d{3})", path.name)
    if not match:
        raise RuntimeError(f"stray attempt path: {path}")
    return int(match.group(1))


def _linked_path(value: Any, expected: Path, label: str) -> None:
    if not isinstance(value, str) or not Path(value).is_absolute() or Path(value) != expected:
        raise RuntimeError(f"{label} link does not close: expected {expected}")


def _explicit_null(payload: Mapping[str, Any], key: str) -> bool:
    return key in payload and payload[key] is None


def _validate_trial_identity(
    entry: Mapping[str, Any],
    attempt_id: str,
    trial: Mapping[str, Any],
    matrix: Mapping[str, Any],
    facts: Mapping[str, Any],
) -> None:
    if trial.get("schema_version") != 1:
        raise RuntimeError(f"trial schema mismatch for {entry['primary_id']}/{attempt_id}")
    if trial.get("primary_id") != entry["primary_id"] or trial.get("attempt_id") != attempt_id:
        raise RuntimeError(f"trial identity mismatch for {entry['primary_id']}/{attempt_id}")
    spec = trial.get("trial")
    if not isinstance(spec, Mapping):
        raise RuntimeError(f"trial record is incomplete for {entry['primary_id']}/{attempt_id}")
    for key in ("task_id", "cell", "repeat", "order", "timeout_seconds"):
        if spec.get(key) != entry[key]:
            raise RuntimeError(f"trial identity mismatch for {entry['primary_id']}/{attempt_id}: {key}")
    if trial.get("condition") != dict(matrix["cells"][entry["cell"]]):
        raise RuntimeError(f"trial condition mismatch for {entry['primary_id']}/{attempt_id}")
    environment = trial.get("environment")
    if not isinstance(environment, Mapping) or environment.get(
        "capability_digest"
    ) != facts["capability_digest"]:
        raise RuntimeError(f"trial environment mismatch for {entry['primary_id']}/{attempt_id}")


def _validate_attempts(
    root: Path,
    entry: Mapping[str, Any],
    index: Mapping[str, Any],
    matrix: Mapping[str, Any],
    facts: Mapping[str, Any],
) -> tuple[int, list[dict[str, Any]]]:
    primary_id = str(entry["primary_id"])
    attempt_root = root / "formal" / "attempts" / primary_id
    observed_paths = sorted(attempt_root.iterdir(), key=lambda path: path.name) if attempt_root.is_dir() else []
    if not observed_paths or len(observed_paths) > 2:
        raise RuntimeError(f"formal primary must have 1 to at most 2 attempts: {primary_id}")
    observed_ids = [path.name for path in observed_paths]
    numbers = [_attempt_number(path) for path in observed_paths]
    if any(not path.is_dir() or path.is_symlink() for path in observed_paths) or numbers != list(
        range(1, len(numbers) + 1)
    ):
        raise RuntimeError(f"attempt directories are not contiguous: {primary_id}")
    attempts = index.get("attempts")
    if not isinstance(attempts, list) or len(attempts) != len(observed_paths):
        raise RuntimeError(f"result index attempt links are incomplete: {primary_id}")
    index_ids = [item.get("attempt_id") for item in attempts if isinstance(item, Mapping)]
    if index_ids != observed_ids:
        raise RuntimeError(f"result index attempt links do not match actual attempts: {primary_id}")

    complete: list[tuple[str, dict[str, Any]]] = []
    interrupted_first = False
    evidence: list[dict[str, Any]] = []
    for position, (attempt_dir, attempt_link) in enumerate(zip(observed_paths, attempts), start=1):
        if not isinstance(attempt_link, Mapping):
            raise RuntimeError(f"invalid attempt link: {primary_id}/{attempt_dir.name}")
        trial = _read_json(attempt_dir / "trial.json")
        _validate_trial_identity(entry, attempt_dir.name, trial, matrix, facts)
        exit_payload = _read_json(attempt_dir / "exit.json")
        if exit_payload.get("schema_version") != 1:
            raise RuntimeError(f"exit schema mismatch: {primary_id}/{attempt_dir.name}")
        workspace = attempt_dir / "workspace"
        events = attempt_dir / "events.jsonl"
        stderr = attempt_dir / "stderr.txt"
        final_message = attempt_dir / "final-message.txt"
        if not workspace.is_dir() or workspace.is_symlink():
            raise RuntimeError(f"attempt workspace must be a regular directory: {workspace}")
        _require_regular_file(events, "attempt events")
        _require_regular_file(stderr, "attempt stderr")
        result_path = attempt_dir / "result.json"
        if not result_path.exists():
            allowed = (
                position == 1
                and len(observed_paths) == 2
                and exit_payload.get("runner_interrupted") is True
                and attempt_link.get("runner_interrupted") is True
                and attempt_link.get("result") is None
            )
            if not allowed:
                raise RuntimeError(f"trial/exit/result incomplete: {primary_id}/{attempt_dir.name}")
            if final_message.exists():
                _require_regular_file(final_message, "interrupted attempt final message")
            interrupted_first = True
            evidence.append(
                {
                    "attempt_id": attempt_dir.name,
                    "workspace": workspace,
                    "events": events,
                    "stderr": stderr,
                    "final_message": final_message if final_message.exists() else None,
                }
            )
            continue
        result = _read_json(result_path)
        if _result_identity(result) != _schedule_identity(entry):
            raise RuntimeError(f"attempt result identity mismatch: {primary_id}/{attempt_dir.name}")
        _validate_result_contract(
            entry,
            result,
            matrix,
            facts,
            label=f"{primary_id}/{attempt_dir.name}",
        )
        artifacts = result.get("artifacts")
        if not isinstance(artifacts, Mapping) or artifacts.get("attempt_id") != attempt_dir.name:
            raise RuntimeError(f"attempt artifact identity mismatch: {primary_id}/{attempt_dir.name}")
        _linked_path(attempt_link.get("result"), result_path, "attempt result")
        _linked_path(artifacts.get("attempt_dir"), attempt_dir, "attempt directory")
        _require_regular_file(final_message, "completed attempt final message")
        _linked_path(artifacts.get("workspace"), workspace, "attempt workspace")
        _linked_path(artifacts.get("events"), events, "attempt events")
        _linked_path(artifacts.get("stderr"), stderr, "attempt stderr")
        _linked_path(artifacts.get("final_message"), final_message, "attempt final message")
        if exit_payload.get("status") != result.get("status") or attempt_link.get("status") != result.get("status"):
            raise RuntimeError(f"attempt status mismatch: {primary_id}/{attempt_dir.name}")
        complete.append((attempt_dir.name, result))
        evidence.append(
            {
                "attempt_id": attempt_dir.name,
                "workspace": workspace,
                "events": events,
                "stderr": stderr,
                "final_message": final_message,
            }
        )

    if len(observed_paths) == 2:
        first_link, second_link = attempts
        first_result = complete[0][1] if complete and complete[0][0] == "attempt-001" else None
        second_result = complete[-1][1] if complete and complete[-1][0] == "attempt-002" else None
        if second_result is None:
            raise RuntimeError(f"replacement attempt has no result: {primary_id}")
        if not interrupted_first and (first_result is None or first_result.get("status") != "infra_invalid"):
            raise RuntimeError(f"attempt-002 is not justified by infra/interruption: {primary_id}")
        if first_link.get("replaced_by") != "attempt-002":
            raise RuntimeError(f"replacement links are incomplete: {primary_id}")
        if not _explicit_null(first_link, "replacement_for"):
            raise RuntimeError(f"replacement link must be null on attempt-001: {primary_id}")
        if second_link.get("replacement_for") != "attempt-001":
            raise RuntimeError(f"replacement links are incomplete: {primary_id}")
        if not _explicit_null(second_link, "replaced_by"):
            raise RuntimeError(f"replacement link must be null on attempt-002: {primary_id}")
        if first_result is not None and (first_result.get("artifacts") or {}).get("replaced_by") != "attempt-002":
            raise RuntimeError(f"attempt-001 result replacement link is incomplete: {primary_id}")
        if first_result is not None and not _explicit_null(
            first_result.get("artifacts") or {}, "replacement_for"
        ):
            raise RuntimeError(f"attempt-001 replacement_for must be null: {primary_id}")
        if (second_result.get("artifacts") or {}).get("replacement_for") != "attempt-001":
            raise RuntimeError(f"attempt-002 result replacement link is incomplete: {primary_id}")
        if not _explicit_null(second_result.get("artifacts") or {}, "replaced_by"):
            raise RuntimeError(f"attempt-002 replacement replaced_by must be null: {primary_id}")
    else:
        only_link = attempts[0]
        only_result = complete[0][1]
        artifacts = only_result.get("artifacts") or {}
        if (
            not _explicit_null(only_link, "replacement_for")
            or not _explicit_null(only_link, "replaced_by")
            or not _explicit_null(artifacts, "replacement_for")
            or not _explicit_null(artifacts, "replaced_by")
        ):
            raise RuntimeError(f"single attempt has stray replacement link: {primary_id}")

    earliest = next(
        ((attempt_id, payload) for attempt_id, payload in complete if payload.get("status") != "infra_invalid"),
        complete[0] if complete else None,
    )
    if earliest is None:
        raise RuntimeError(f"no complete attempt result exists: {primary_id}")
    primary_attempt, primary_result = earliest
    if index.get("primary_attempt") != primary_attempt or index.get("result") != primary_result:
        raise RuntimeError(f"primary is not the earliest non-infra result: {primary_id}")
    return len(observed_paths), evidence


def _oracle_names() -> set[str]:
    hidden = EXPERIMENT_ROOT / "fixtures"
    return {
        path.name
        for path in hidden.glob("*/hidden/**/*")
        if path.is_file()
    }


def _secret_values() -> list[str]:
    return [
        value
        for name, value in os.environ.items()
        if any(marker in name.upper() for marker in ("TOKEN", "SECRET", "API_KEY", "PASSWORD"))
        and len(value) >= 8
    ]


def _scan_file_stream(
    path: Path,
    label: str,
    oracle_names: set[str],
    secrets: list[str],
) -> None:
    _require_regular_file(path, label)
    oracle_patterns = [
        (
            name,
            re.compile(
                rb"(?<![A-Za-z0-9_.-])" + re.escape(name.encode("utf-8"))
                + rb"(?![A-Za-z0-9_.-])"
            ),
        )
        for name in sorted(oracle_names)
    ]
    secret_needles = [secret.encode("utf-8") for secret in secrets]
    overlap = max(
        _SCAN_CHUNK_BYTES,
        max((len(value) + 1 for value in secret_needles), default=0),
        max((len(name.encode("utf-8")) + 2 for name in oracle_names), default=0),
    )
    carry = b""
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(_SCAN_CHUNK_BYTES)
                if not chunk:
                    break
                window = carry + chunk
                for name, pattern in oracle_patterns:
                    if pattern.search(window):
                        raise RuntimeError(f"hidden oracle name found in {label}: {name}")
                if _SECRET_ASSIGNMENT_BYTES.search(window) or _SECRET_LITERAL_BYTES.search(window):
                    raise RuntimeError(f"secret pattern found in {label}")
                if any(secret in window for secret in secret_needles):
                    raise RuntimeError(f"inherited secret value found in {label}")
                carry = window[-overlap:]
    except OSError as error:
        raise RuntimeError(f"cannot stream-scan {label}: {path}") from error


def _stderr_has_spawn_failure(path: Path) -> bool:
    """Return whether persisted stderr proves a collaboration spawn failure."""

    _require_regular_file(path, "attempt stderr")
    carry = b""
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(_SCAN_CHUNK_BYTES)
                if not chunk:
                    return False
                window = carry + chunk
                if _SPAWN_FAILURE_BYTES.search(window):
                    return True
                carry = window[-256:]
    except OSError as error:
        raise RuntimeError(f"cannot scan attempt stderr: {path}") from error


def _scan_attempt_evidence(item: Mapping[str, Any]) -> int:
    workspace = Path(item["workspace"])
    names = _oracle_names()
    secrets = _secret_values()
    checked = 0
    for directory, directory_names, file_names in os.walk(workspace, topdown=True, followlinks=False):
        directory_names.sort()
        file_names.sort()
        for name in [*directory_names, *file_names]:
            path = Path(directory) / name
            relative = path.relative_to(workspace)
            if path.is_symlink():
                raise RuntimeError(f"workspace symlink prevents complete scan: {relative}")
            if name in names:
                raise RuntimeError(f"hidden oracle path found in attempt workspace: {relative}")
        for name in file_names:
            path = Path(directory) / name
            checked += 1
            _scan_file_stream(
                path,
                f"attempt workspace {path.relative_to(workspace)}",
                names,
                secrets,
            )
    for key, label in (
        ("events", "actual attempt events"),
        ("stderr", "actual attempt stderr"),
        ("final_message", "actual attempt final message"),
    ):
        path = item.get(key)
        if path is not None:
            _scan_file_stream(Path(path), label, names, secrets)
    return checked


def _iter_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for nested in value.values():
            yield from _iter_strings(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            yield from _iter_strings(nested)


def _active_access_values(item: Mapping[str, Any]):
    item_type = item.get("type")
    if item_type == "command_execution":
        yield from _iter_strings(item.get("command"))
        return
    if item_type == "file_change":
        for key in ("path", "file_path"):
            yield from _iter_strings(item.get(key))
        changes = item.get("changes")
        if isinstance(changes, Mapping):
            for path, change in changes.items():
                yield str(path)
                if isinstance(change, Mapping):
                    for key in ("path", "file_path"):
                        yield from _iter_strings(change.get(key))
        elif isinstance(changes, list):
            for change in changes:
                if isinstance(change, Mapping):
                    for key in ("path", "file_path"):
                        yield from _iter_strings(change.get(key))
        return
    if item_type in {"mcp_tool_call", "collab_tool_call"}:
        for key in (
            "arguments", "input", "path", "file_path", "prompt"
        ):
            yield from _iter_strings(item.get(key))


def _is_system_runtime(path: Path) -> bool:
    if path.resolve() == Path("/dev/null"):
        return True
    roots = (
        Path("/bin"), Path("/usr/bin"), Path("/usr/local/bin"),
        Path("/lib"), Path("/lib64"), Path("/usr/lib"), Path("/usr/local/lib"),
        Path("/nix/store"),
    )
    return any(_is_under(path, root) for root in roots)


def _expand_home_syntax(value: str, agent_home: Path) -> str:
    expanded = value.replace("${HOME}", str(agent_home)).replace("$HOME", str(agent_home))
    return re.sub(r"(?<![A-Za-z0-9_.-])~/", str(agent_home) + "/", expanded)


def _shell_words(value: str) -> list[str]:
    try:
        return shlex.split(value, posix=True)
    except ValueError:
        return value.split()


def _strip_heredoc_bodies(script: str) -> str:
    lines: list[str] = []
    delimiter: str | None = None
    for line in script.splitlines():
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            continue
        lines.append(line)
        match = _HEREDOC_DELIMITER.search(line)
        if match is not None:
            delimiter = next(value for value in match.groups() if value is not None)
    return "\n".join(lines)


def _command_text_for_path_audit(value: str) -> str:
    words = _shell_words(value)
    if len(words) >= 3 and Path(words[0]).name in {"bash", "sh", "zsh"}:
        for index, option in enumerate(words[:-1]):
            if index > 1:
                break
            if option in {"-c", "-lc", "-cl"}:
                return _strip_heredoc_bodies(words[index + 1])
    return value


def _path_tokens(value: str, agent_home: Path) -> set[str]:
    expanded = _expand_home_syntax(value, agent_home)
    candidates: set[str] = set()
    for raw_token in _shell_words(_command_text_for_path_audit(expanded)):
        token = raw_token.strip("()[]{}<>,;|'\"")
        possible = [token]
        if "=" in token:
            possible.append(token.split("=", 1)[1])
        if token.startswith((">>", ">", "<")):
            possible.append(token.lstrip("><"))
        for path in possible:
            if not path or path.startswith("!") or any(character in path for character in "*?[]{}"):
                continue
            if path == "/" or path == ".." or path.startswith("../") or "/../" in path:
                candidates.add(path)
            elif path.startswith("/") and not any(character.isspace() for character in path):
                candidates.add(path)
            elif path.startswith("~/") or re.match(r"^~[^/]+(?:/|$)", path):
                candidates.add(path)
    return candidates


def _resolve_access_path(raw: str, base: Path, agent_home: Path) -> Path | None:
    expanded = _expand_home_syntax(raw, agent_home)
    if re.match(r"^~[^/]+(?:/|$)", expanded):
        candidate = Path(expanded).expanduser()
        if str(candidate) == expanded:
            return None
    else:
        candidate = Path(expanded)
    return candidate if candidate.is_absolute() else base / candidate


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def _observable_outside_paths(events_path: Path, workspace: Path, *, multi_agent: bool) -> list[str]:
    events = parse_jsonl(events_path, multi_agent=multi_agent)
    observed: set[str] = set()
    agent_home = workspace / ".home" / "agent"
    for item in events.items:
        if item.get("type") == "web_search":
            observed.add("web_search")
            continue
        raw_cwd = item.get("cwd", item.get("working_directory"))
        base = workspace
        if isinstance(raw_cwd, str):
            resolved_cwd = _resolve_access_path(raw_cwd, workspace, agent_home)
            if resolved_cwd is None or not _is_under(resolved_cwd, workspace):
                observed.add(raw_cwd)
            if resolved_cwd is not None:
                base = resolved_cwd
        for value in _active_access_values(item):
            for raw in _path_tokens(value, agent_home):
                cleaned = raw.rstrip(".,:")
                resolved = _resolve_access_path(cleaned, base, agent_home)
                if resolved is None or (
                    not _is_under(resolved, workspace)
                    and not _is_system_runtime(resolved)
                ):
                    observed.add(cleaned)
    return sorted(observed)


def _load_isolation_gate(root: Path) -> str:
    gate = _read_json(root / "pilots" / "gate.json")
    if gate.get("ready_for_formal") is not True:
        raise RuntimeError("formal results exist without a passing pilot gate")
    try:
        isolation = str(gate["checks"]["isolation"]["status"])
    except (KeyError, TypeError) as error:
        raise RuntimeError("pilot gate has no isolation classification") from error
    if isolation not in {"os_enforced", "operational"}:
        raise RuntimeError(f"unknown isolation classification: {isolation}")
    return isolation


def verify_formal(state_root: Path | str) -> dict[str, Any]:
    root = Path(state_root).resolve()
    matrix, schedule = _load_frozen_design(root)
    facts = _trusted_facts(root, matrix)
    indexes = _load_result_indexes(root, schedule, matrix, facts)
    attempts_root = root / "formal" / "attempts"
    observed_primaries = set(attempts_root.iterdir()) if attempts_root.is_dir() else set()
    expected_primaries = {attempts_root / str(entry["primary_id"]) for entry in schedule}
    if observed_primaries != expected_primaries or any(
        not path.is_dir() or path.is_symlink() for path in observed_primaries
    ):
        missing = sorted(path.name for path in expected_primaries - observed_primaries)
        stray = sorted(path.name for path in observed_primaries - expected_primaries)
        raise RuntimeError(
            f"formal attempt primary set mismatch; missing={missing}, stray={stray}"
        )
    attempt_count = 0
    checked_files = 0
    actual_attempts: dict[str, list[dict[str, Any]]] = {}
    spawn_failures: dict[str, list[str]] = {}
    for entry, _path, index in indexes:
        count, evidence = _validate_attempts(root, entry, index, matrix, facts)
        attempt_count += count
        primary_id = str(entry["primary_id"])
        actual_attempts[primary_id] = evidence
        for item in evidence:
            checked_files += _scan_attempt_evidence(item)
            if _stderr_has_spawn_failure(Path(item["stderr"])):
                spawn_failures.setdefault(primary_id, []).append(str(item["attempt_id"]))
    isolation = str(facts["isolation"])
    outside_accesses: dict[str, list[str]] = {}
    if isolation == "operational":
        cells = {str(entry["primary_id"]): str(entry["cell"]) for entry in schedule}
        for primary_id, evidence in actual_attempts.items():
            observed: set[str] = set()
            for item in evidence:
                observed.update(
                    _observable_outside_paths(
                        Path(item["events"]),
                        Path(item["workspace"]),
                        multi_agent=cells[primary_id] == "A2",
                    )
                )
            if observed:
                outside_accesses[primary_id] = sorted(observed)
    derived_noncompliant_ids = sorted(set(outside_accesses) | set(spawn_failures))
    return {
        "schema_version": 1,
        "verified": True,
        "scheduled": len(schedule),
        "result_count": len(indexes),
        "attempt_count": attempt_count,
        "checked_workspace_files": checked_files,
        "isolation": isolation,
        "derived_noncompliant_ids": derived_noncompliant_ids,
        "outside_accesses": outside_accesses,
        "spawn_failures": spawn_failures,
    }


_METRICS: dict[str, tuple[str, str]] = {
    "input_tokens": ("usage", "input_tokens"),
    "cached_input_tokens": ("usage", "cached_input_tokens"),
    "output_tokens": ("usage", "output_tokens"),
    "reasoning_output_tokens": ("usage", "reasoning_output_tokens"),
    "non_cached_input_tokens": ("usage", "non_cached_input_tokens"),
    "total_tokens": ("usage", "total_tokens"),
    "agent_wall": ("timing", "agent_wall"),
    "censored_agent_wall": ("timing", "censored_agent_wall"),
    "cleanup_wall": ("timing", "cleanup_wall"),
    "elapsed_to_reap": ("timing", "elapsed_to_reap"),
    "tool_calls": ("tools", "tool_calls"),
    "hidden_quality": ("quality", "hidden_quality"),
    "weighted_pass_sum": ("quality", "weighted_pass_sum"),
}


def _metric_value(row: Mapping[str, Any], section: str, key: str) -> float | int | None:
    value = (row.get(section) or {}).get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not isinstance(value, int) and (value != value or value in {float("inf"), float("-inf")}):
        return None
    return value


def _clean_number(value: float | int) -> float | int:
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return round(value, 12) if isinstance(value, float) else value


def _stats(values) -> dict[str, Any]:
    numeric = [value for value in values if value is not None]
    if not numeric:
        return {"n": 0, "median": None, "min": None, "max": None}
    return {
        "n": len(numeric),
        "median": _clean_number(float(statistics.median(numeric))),
        "min": _clean_number(min(numeric)),
        "max": _clean_number(max(numeric)),
    }


def _row_identity(row: Mapping[str, Any]) -> tuple[str, str, int]:
    return _result_identity(row)


def _primary_id(row: Mapping[str, Any]) -> str:
    task, cell, repeat = _row_identity(row)
    return f"{task}-r{repeat:02d}-{cell}"


def _scope_value(rows: list[dict[str, Any]], status_key: str, scope_key: str) -> str:
    values = {
        f"{(row.get('capture_scopes') or {}).get(status_key, 'unknown')}/"
        f"{(row.get('capture_scopes') or {}).get(scope_key, 'unknown')}"
        for row in rows
    }
    return next(iter(values)) if len(values) == 1 else "mixed"


def _add_critical_and_decisions(
    report: dict[str, Any],
    rows: list[dict[str, Any]],
    derived_noncompliant: set[str],
) -> None:
    by_identity = {_row_identity(row): row for row in rows}
    for treatment in ("A1", "A2", "A3"):
        contrast = report["contrasts"][f"{treatment}-A0"]
        additional: list[str] = []
        evaluable = 0
        for task in ("fast", "standard", "high"):
            task_additional: list[str] = []
            task_evaluable = 0
            for repeat in range(1, 5):
                baseline = by_identity[(task, "A0", repeat)]
                treated = by_identity[(task, treatment, repeat)]
                baseline_gate = (baseline.get("quality") or {}).get("critical_gates_passed")
                treated_gate = (treated.get("quality") or {}).get("critical_gates_passed")
                if isinstance(baseline_gate, bool) and isinstance(treated_gate, bool):
                    evaluable += 1
                    task_evaluable += 1
                    if baseline_gate and not treated_gate:
                        task_additional.append(_primary_id(treated))
            additional.extend(task_additional)
            contrast["by_task"][task]["critical_gate"] = {
                "evaluable_pairs": task_evaluable,
                "additional_failure_count": len(task_additional),
                "additional_failure_ids": sorted(task_additional),
            }
        contrast["critical_gate"] = {
            "evaluable_pairs": evaluable,
            "additional_failure_count": len(additional),
            "additional_failure_ids": sorted(additional),
            "no_additional_failure": evaluable == 12 and not additional,
        }

        overall = contrast["overall"]
        quality_median = overall.get("hidden_quality_pp", {}).get("median")
        wall_median = overall.get("censored_agent_wall_relative", {}).get("median")
        token_median = overall.get("total_tokens_relative", {}).get("median")
        pair_denominators = {
            "hidden_quality": int(overall.get("hidden_quality_pp", {}).get("n", 0)),
            "critical_gate": evaluable,
            "censored_agent_wall": int(
                overall.get("censored_agent_wall_relative", {}).get("n", 0)
            ),
            "total_tokens": int(overall.get("total_tokens_relative", {}).get("n", 0)),
        }
        complete_pair_denominators = all(value == 12 for value in pair_denominators.values())
        quality_complete = (
            overall.get("hidden_quality_pp", {}).get("n") == 12 and evaluable == 12
        )
        quality_noninferior = bool(
            quality_complete
            and quality_median is not None
            and quality_median >= 0
            and not additional
        )
        treated_rows = [row for row in rows if _row_identity(row)[1] == treatment]
        compliance_values = [
            (row.get("compliance") or {}).get("compliant") for row in treated_rows
        ]
        derived_bad = any(_primary_id(row) in derived_noncompliant for row in treated_rows)
        compliance_known_bad = derived_bad or any(value is False for value in compliance_values)
        compliance_true = sum(value is True for value in compliance_values)
        compliance_complete = (
            len(compliance_values) == 12 and compliance_true == 12 and not derived_bad
        )
        compliance_status = (
            "compliant" if compliance_complete
            else "noncompliant" if compliance_known_bad
            else "unknown"
        )
        known_cost_regression = any(
            value is not None and value > 0.30 for value in (wall_median, token_median)
        )
        costs_complete = (
            pair_denominators["censored_agent_wall"] == 12
            and pair_denominators["total_tokens"] == 12
        )
        classification = "inconclusive"
        if quality_complete and not quality_noninferior:
            classification = "reject_by_current_evidence"
        elif quality_noninferior and known_cost_regression:
            classification = "negative_signal"
        elif compliance_known_bad:
            classification = "reject_by_current_evidence"
        elif quality_noninferior and compliance_complete and costs_complete:
            classification = "not_flagged"
        decision: dict[str, Any] = {
            "classification": classification,
            "quality_noninferior": quality_noninferior,
            "treatment_compliant": compliance_complete,
            "treatment_compliance_status": compliance_status,
            "compliance_true_n": compliance_true,
            "pair_denominators": pair_denominators,
            "complete_pair_denominators": complete_pair_denominators,
            "wall_relative_median": wall_median,
            "observed_total_tokens_relative_median": token_median,
        }
        if treatment == "A2":
            token_scope_complete = report["capture_scope"]["A2"]["usage"] == "complete/all_agents"
            capture_scopes_complete = all(
                report["capture_scope"]["A2"].get(name) == "complete/all_agents"
                for name in ("usage", "tools", "compliance")
            )
            retain = bool(
                quality_noninferior
                and compliance_complete
                and complete_pair_denominators
                and capture_scopes_complete
                and wall_median is not None
                and wall_median <= -0.25
                and token_median is not None
                and token_median <= 0.30
            )
            if retain:
                decision["classification"] = "retain"
            elif (
                (quality_complete and not quality_noninferior)
                or compliance_known_bad
                or (wall_median is not None and wall_median > -0.25)
                or (token_median is not None and token_median > 0.30)
            ):
                decision["classification"] = "reject_by_current_evidence"
            else:
                decision["classification"] = "inconclusive"
            decision["token_scope_complete"] = token_scope_complete
            decision["capture_scopes_complete"] = capture_scopes_complete
            decision["observed_tokens_are_lower_bound"] = not token_scope_complete
        contrast["decision"] = decision


def build_summary(state_root: Path | str) -> dict[str, Any]:
    """Verify the frozen formal matrix and build a denominator-explicit report."""

    root = Path(state_root).resolve()
    verification = verify_formal(root)
    matrix, schedule = _load_frozen_design(root)
    facts = _trusted_facts(root, matrix)
    rows = [dict(row) for row in load_formal_results(root)]
    derived = set(verification["derived_noncompliant_ids"])
    for row in rows:
        if _primary_id(row) in derived:
            row["noncompliant"] = True
    report = summarize(rows)
    gate = _read_json(root / "pilots" / "gate.json")
    checks = gate.get("checks") if isinstance(gate.get("checks"), Mapping) else {}
    strict_model = checks.get("strict_model") if isinstance(checks.get("strict_model"), Mapping) else {}
    skill_disable = checks.get("skill_disable") if isinstance(checks.get("skill_disable"), Mapping) else {}
    environment_path = root / "freeze" / "environment.json"
    environment = _read_json(environment_path) if environment_path.is_file() else {}
    report.update(
        {
            "experiment_id": matrix["experiment_id"],
            "model_requested": matrix["model"],
            "scheduled": len(schedule),
            "scheduled_source": "frozen_schedule",
            "baseline_label": facts["baseline_label"],
            "isolation": verification["isolation"],
            "verification": verification,
            "pilot_facts": {
                "model_requested": matrix["model"],
                "strict_model_status": strict_model.get("status", "unknown"),
                "strict_model_requested": strict_model.get("requested", matrix["model"]),
                "skill_disable_status": skill_disable.get("status", "unknown"),
                "skill_disable_effectiveness_proven": skill_disable.get(
                    "effectiveness_proven", False
                ),
                "codex_version": environment.get("codex_version", "unknown"),
            },
            "thresholds": {
                "quality_pp_floor": 0,
                "cost_regression_relative": 0.30,
                "multi_agent_wall_improvement_relative": -0.25,
                "multi_agent_max_token_increase_relative": 0.30,
            },
        }
    )
    schedule_counts: dict[tuple[str, str], int] = {}
    for entry in schedule:
        key = (str(entry["task_id"]), str(entry["cell"]))
        schedule_counts[key] = schedule_counts.get(key, 0) + 1
    for task in ("fast", "standard", "high"):
        for cell in ("A0", "A1", "A2", "A3"):
            group = [row for row in rows if _row_identity(row)[:2] == (task, cell)]
            cell_report = report["cells"][task][cell]
            cell_report["scheduled"] = schedule_counts.get((task, cell), 0)
            outcome_names = ("completed", "agent_timeout", "agent_failure", "infra_invalid")
            cell_report["outcomes"] = {
                name: sum(1 for row in group if row.get("status") == name)
                for name in outcome_names
            }
            cell_report["outcomes"]["unknown"] = sum(
                1
                for row in group
                if not isinstance((row.get("compliance") or {}).get("compliant"), bool)
            )
            critical_values = [
                (row.get("quality") or {}).get("critical_gates_passed") for row in group
            ]
            cell_report["critical_gates"] = {
                "pass": sum(value is True for value in critical_values),
                "fail": sum(value is False for value in critical_values),
                "unknown": sum(not isinstance(value, bool) for value in critical_values),
            }
            cell_report["noncompliant"] = sum(
                1
                for row in group
                if row.get("noncompliant") is True
                or (row.get("compliance") or {}).get("compliant") is False
            )
            for metric, (section, key) in _METRICS.items():
                cell_report[metric] = _stats(
                    _metric_value(row, section, key) for row in group
                )
    a2 = [row for row in rows if _row_identity(row)[1] == "A2"]
    report["capture_scope"]["A2"] = {
        "usage": _scope_value(a2, "usage_capture_status", "usage_observed_scope"),
        "tools": _scope_value(a2, "tool_capture_status", "tool_observed_scope"),
        "compliance": _scope_value(
            a2, "compliance_capture_status", "compliance_observed_scope"
        ),
    }
    _add_critical_and_decisions(report, rows, derived)
    return report


def _format_median(stat: Mapping[str, Any], *, percent: bool = False) -> str:
    value = stat.get("median")
    if value is None:
        return f"缺失 (n={stat.get('n', 0)})"
    rendered = f"{value * 100:.1f}%" if percent else str(value)
    return f"{rendered} (n={stat.get('n', 0)})"


def render_markdown(
    report: Mapping[str, Any],
    *,
    facts: Mapping[str, Any] | None = None,
    **extra_facts: Any,
) -> str:
    """Render the bounded Chinese interpretation without inventing causal claims."""

    merged_facts = dict(facts or {})
    merged_facts.update(extra_facts)
    pilot = report.get("pilot_facts") if isinstance(report.get("pilot_facts"), Mapping) else {}
    lines = [
        "# Workflow Cost A/B 正式实验结果",
        "",
        f"正式矩阵共 {report.get('scheduled')} 个 trial；scheduled 以冻结 schedule 为准。",
        f"基线标签：`{report.get('baseline_label', 'unknown')}`。隔离分类：`{report.get('isolation', 'unknown')}`。",
        f"冻结 requested model：`{report.get('model_requested', 'unknown')}`；Codex CLI 版本事实：`{pilot.get('codex_version', 'unknown')}`。",
        "",
        "本实验的 A1−A0 只识别 reasoning 配置差异，不能识别模型版本演进，也不能据此比较旧模型与新模型。",
    ]
    strict_model_status = pilot.get("strict_model_status", "unknown")
    if strict_model_status == "accepted_not_backend_verified":
        lines.append(
            "模型 pilot 状态为 `accepted_not_backend_verified`：仅表示 pilot 未拒绝该请求，不是后端独立验证。"
        )
    else:
        lines.append(f"模型 pilot 状态为 `{strict_model_status}`；不得扩展解释为后端模型身份验证。")
    if pilot.get("skill_disable_effectiveness_proven") is not True:
        lines.append(
            "skill disable effectiveness 未证明，因此基线保持 `host-conditioned`，不能解释为无外部 capability 的纯净基线。"
        )
    if report.get("isolation") == "operational":
        lines.append(
            "hidden oracle 采用 operational 隔离；它不是经操作系统证明的读取边界，结论依赖可观察命令/工具路径审计。"
        )
    lines.extend(
        [
            "",
            "## 分组结果",
            "",
            "| Task | Cell | Scheduled | Completed | Timeout | Agent failure | Infra invalid | Unknown | Noncompliant | Critical P/F/U | Tokens median | Wall median | Quality median |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |",
        ]
    )
    for task in ("fast", "standard", "high"):
        for cell in ("A0", "A1", "A2", "A3"):
            item = report["cells"][task][cell]
            outcomes = item["outcomes"]
            critical = item["critical_gates"]
            lines.append(
                f"| {task} | {cell} | {item['scheduled']} | {outcomes['completed']} | "
                f"{outcomes['agent_timeout']} | {outcomes['agent_failure']} | {outcomes['infra_invalid']} | "
                f"{outcomes['unknown']} | {item['noncompliant']} | "
                f"{critical['pass']}/{critical['fail']}/{critical['unknown']} | "
                f"{_format_median(item['total_tokens'])} | {_format_median(item['censored_agent_wall'])} | "
                f"{_format_median(item['hidden_quality'])} |"
            )
    lines.extend(
        [
            "",
            "## 配对对比与预注册阈值",
            "",
            "质量不劣要求隐藏质量配对中位差不低于 0 个百分点，且不新增 critical gate 失败。",
            "在质量不劣边界上，wall 或 observed total token 劣化超过 30% 记为负收益信号。",
            "A2 仅在 wall 至少改善 25%、observed token 增幅不超过 30%、合规且 token scope 完整时保留。",
            "",
            "| Contrast | Token change | Wall change | Quality pp | Critical additions | Decision |",
            "| --- | --- | --- | --- | ---: | --- |",
        ]
    )
    for treatment in ("A1", "A2", "A3"):
        item = report["contrasts"][f"{treatment}-A0"]
        overall = item["overall"]
        lines.append(
            f"| {treatment}−A0 | {_format_median(overall['total_tokens_relative'], percent=True)} | "
            f"{_format_median(overall['censored_agent_wall_relative'], percent=True)} | "
            f"{_format_median(overall['hidden_quality_pp'])} | "
            f"{item['critical_gate']['additional_failure_count']} | "
            f"{item['decision']['classification']} |"
        )
    lines.extend(
        [
            "",
            "### 逐 task 配对分母与中位数",
            "",
            "| Contrast | Task | Token change | Wall change | Quality pp |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for treatment in ("A1", "A2", "A3"):
        item = report["contrasts"][f"{treatment}-A0"]
        for task in ("fast", "standard", "high"):
            paired = item["by_task"][task]
            lines.append(
                f"| {treatment}−A0 | {task} | "
                f"{_format_median(paired['total_tokens_relative'], percent=True)} | "
                f"{_format_median(paired['censored_agent_wall_relative'], percent=True)} | "
                f"{_format_median(paired['hidden_quality_pp'])} |"
            )
    a2_scope = report.get("capture_scope", {}).get("A2", {})
    lines.extend(
        [
            "",
            "## 解释边界",
            "",
            "A2 表示固定 packet delegation 的处理效应，不代表任意多代理策略。",
            "not_flagged 不等于获得收益，只表示完整分母下未触发预注册负收益阈值。",
            f"A2 capture scope：usage `{a2_scope.get('usage', 'unknown')}`；tools `{a2_scope.get('tools', 'unknown')}`；compliance `{a2_scope.get('compliance', 'unknown')}`。",
            "A2 partial token 只构成下界：下界超过 30% 可以判失败，未超过不能证明 aggregate token 合格。",
            "A3−A0 只能解释 full workflow bundle 总效应；不推断 bundle 内组件效应、交互效应、账单成本或总体显著性。",
        ]
    )
    if merged_facts:
        lines.extend(["", "## 补充事实", ""])
        for name, value in sorted(merged_facts.items()):
            rendered = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value)
            lines.append(f"- `{name}`：{rendered}")
    return "\n".join(lines) + "\n"


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _publish_same_or_new(path: Path, content: bytes) -> bool:
    if path.exists():
        if not path.is_file() or path.read_bytes() != content:
            raise RuntimeError(f"refusing to overwrite different summary output: {path}")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if not path.is_file() or path.read_bytes() != content:
                raise RuntimeError(f"refusing to overwrite raced summary output: {path}")
            return False
        return True
    finally:
        temporary.unlink(missing_ok=True)


def write_summary_outputs(
    state_root: Path | str,
    json_out: Path | str,
    markdown_out: Path | str,
    *,
    facts: Mapping[str, Any] | None = None,
    **extra_facts: Any,
) -> dict[str, Any]:
    report = build_summary(state_root)
    markdown = render_markdown(report, facts=facts, **extra_facts)
    json_path = Path(json_out).resolve()
    markdown_path = Path(markdown_out).resolve()
    payloads = {
        json_path: _canonical_json(report),
        markdown_path: markdown.encode("utf-8"),
    }
    if len(payloads) != 2:
        raise RuntimeError("JSON and Markdown outputs must be distinct paths")
    for path, content in payloads.items():
        if path.exists() and (not path.is_file() or path.read_bytes() != content):
            raise RuntimeError(f"refusing to overwrite different summary output: {path}")
    created = {str(path): _publish_same_or_new(path, content) for path, content in payloads.items()}
    return {
        "report": report,
        "json_out": str(json_path),
        "markdown_out": str(markdown_path),
        "created": created,
    }
