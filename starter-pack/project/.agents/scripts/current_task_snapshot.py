#!/usr/bin/env python3
"""Read-only, bounded extraction of the three current-task root documents.

This module deliberately does not create files or normalize conflicting state.
Consumers can use the returned fields when available, but must respect
``source_status`` before treating a snapshot as a complete task record.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import workflow_routing as wr


STATE_FILENAMES = ("task_plan.md", "progress.md", "findings.md")
ACTIVE_LIFECYCLE_STATES = frozenset({"planned", "in_progress", "verifying", "ready_to_submit"})
PAUSED_LIFECYCLE_STATES = frozenset({"blocked", "deferred"})
TERMINAL_LIFECYCLE_STATES = frozenset({"completed", "submitted", "archived", "cancelled"})
VALID_LIFECYCLE_STATES = ACTIVE_LIFECYCLE_STATES | PAUSED_LIFECYCLE_STATES | TERMINAL_LIFECYCLE_STATES
PLACEHOLDER_VALUES = {"", "none", "not-needed", "optional", "待填写", "未填写"}
PLACEHOLDER_MARKERS = ("待填写", "optional /", "todo", "tbd", "pending", "missing", "required")
ACTIVE_TASK_PATTERNS = (
    re.compile(
        r"(?:Active task id|Current task|Current active task)\s*[:：]\s*`?([^`\n]+?)`?\s*$",
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r"(?:当前 active task|当前任务)\s*[:：]\s*`?([^`\n]+?)`?\s*$",
        re.IGNORECASE | re.MULTILINE,
    ),
)
LIFECYCLE_PATTERNS = (
    re.compile(r"^\s*[-*]\s*Lifecycle state\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*[-*]\s*生命周期状态\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
)
NEXT_ACTION_PATTERNS = (
    re.compile(r"^\s*[-*]\s*Next Action\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*[-*]\s*下一步\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.MULTILINE),
)


@dataclass(frozen=True)
class CurrentTaskSnapshot:
    task_id: str | None
    lifecycle_state: str | None
    risk_tier: str | None
    impact_scope: str | None
    next_action: str | None
    source_status: Literal["complete", "partial", "missing", "invalid"]
    source_digests: dict[str, str]


@dataclass(frozen=True)
class CurrentTaskRead:
    """One bounded in-memory read shared by snapshot consumers.

    The root documents remain the only durable state source.  ``source_texts``
    is an ephemeral, bounded view for one process so consumers such as the
    planning hook do not re-open the same files after creating a snapshot.
    """

    snapshot: CurrentTaskSnapshot
    source_texts: dict[str, str]
    state_bytes_read: int


def continuation_decision(
    snapshot: CurrentTaskSnapshot, *, requested: bool = False, task_id: str | None = None
) -> dict[str, object]:
    """Keep source integrity, lifecycle eligibility and this request separate.

    Lifecycle names are the existing progress.core.md contract. This decision
    is ephemeral advice, never an authorization or another task-state source.
    """
    can_continue = bool(
        snapshot.source_status == "complete"
        and snapshot.task_id
        and snapshot.lifecycle_state in ACTIVE_LIFECYCLE_STATES
    )
    matches = task_id is None or task_id == snapshot.task_id
    reason = "not-requested"
    if requested:
        if snapshot.source_status != "complete":
            reason = f"source-{snapshot.source_status}"
        elif not snapshot.task_id:
            reason = "no-task"
        elif not matches:
            reason = "task-mismatch"
        elif snapshot.lifecycle_state is None:
            reason = "lifecycle-missing"
        elif snapshot.lifecycle_state not in VALID_LIFECYCLE_STATES:
            reason = "lifecycle-invalid"
        elif not can_continue:
            reason = "lifecycle-not-continuable"
        else:
            reason = "continue"
    return {
        "source_status": snapshot.source_status,
        "lifecycle_state": snapshot.lifecycle_state,
        "can_continue": can_continue,
        "continuation_requested": requested,
        "continue_current_task": bool(requested and can_continue and matches),
        "reason": reason,
    }


def is_continuable_active_task(snapshot: CurrentTaskSnapshot | None) -> bool:
    """True only when root sources describe a live task that should keep paying state tax."""

    if snapshot is None:
        return False
    if snapshot.source_status != "complete" or snapshot.task_id is None:
        return False
    return snapshot.lifecycle_state in ACTIVE_LIFECYCLE_STATES


def is_terminal_lifecycle(snapshot: CurrentTaskSnapshot | None) -> bool:
    if snapshot is None:
        return False
    state = (snapshot.lifecycle_state or "").strip().lower()
    return state in TERMINAL_LIFECYCLE_STATES


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().strip("`").strip()
    if not cleaned:
        return None
    lowered = cleaned.lower()
    if lowered in PLACEHOLDER_VALUES or any(marker in lowered for marker in PLACEHOLDER_MARKERS):
        return None
    return cleaned


def _without_fenced_blocks(markdown_text: str) -> str:
    """Ignore examples in fenced code blocks when extracting live state."""
    lines: list[str] = []
    fence: str | None = None
    for line in markdown_text.splitlines(keepends=True):
        marker = line.lstrip()
        if marker.startswith("```") or marker.startswith("~~~"):
            token = marker[:3]
            if fence is None:
                fence = token
            elif token == fence:
                fence = None
            continue
        if fence is None:
            lines.append(line)
    return "".join(lines)


def _section_text(markdown_text: str, heading: str) -> str:
    pattern = re.compile(rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s|\Z)", re.MULTILINE)
    match = pattern.search(markdown_text)
    return match.group(1) if match else ""


def extract_active_task_id(markdown_text: str, source_name: str) -> str | None:
    """Extract one non-placeholder task id using the shared snapshot grammar."""
    text = _without_fenced_blocks(markdown_text)
    if Path(source_name).stem.lower() == "progress" and re.search(r"(?m)^##\s+Current Status\s*$", text):
        text = _section_text(text, "Current Status")
    for pattern in ACTIVE_TASK_PATTERNS:
        match = pattern.search(text)
        if match:
            value = _clean(match.group(1))
            if value:
                return value

    active_section = _section_text(text, "Active Task")
    if active_section:
        match = re.search(r"^\s*[-*]\s*`([^`]+)`", active_section, flags=re.MULTILINE)
        if match:
            value = _clean(match.group(1))
            if value:
                return value

    if Path(source_name).stem.lower() == "findings":
        reboot_section = _section_text(text, "Reboot Facts")
        match = re.search(r"active task[：:]\s*`([^`]+)`|当前 active task[：:]\s*`([^`]+)`", reboot_section, flags=re.IGNORECASE)
        if match:
            return _clean(match.group(1) or match.group(2))
    return None


def _first_value(markdown_text: str, patterns: tuple[re.Pattern[str], ...]) -> str | None:
    text = _without_fenced_blocks(markdown_text)
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            value = _clean(match.group(1))
            if value:
                return value
    return None


def _read_bounded(path: Path, max_bytes: int) -> tuple[str | None, str | None, bool, bool, int]:
    """Return text, digest, truncated and invalid flags without writing state."""
    try:
        with path.open("rb") as handle:
            raw = handle.read(max_bytes + 1)
    except FileNotFoundError:
        return None, None, False, False, 0
    except OSError:
        return None, None, False, True, 0

    truncated = len(raw) > max_bytes
    content = raw[:max_bytes]
    digest = hashlib.sha256(content).hexdigest()
    try:
        return content.decode("utf-8"), digest, truncated, False, len(raw)
    except UnicodeDecodeError:
        return None, digest, truncated, True, len(raw)


def _route_value(value: str | None, valid_values: set[str] | frozenset[str]) -> str | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    return normalized if normalized in valid_values else None


def load_current_task_read(root: Path, *, max_bytes: int = 36_000) -> CurrentTaskRead:
    """Load one bounded, in-memory view of root task state without writing.

    ``partial`` is intentional: it covers absent individual sources, byte-limit
    truncation, placeholder task ids, and contradictory non-placeholder ids.
    ``missing`` means none of the three state sources could be read; ``invalid``
    means a present source could not be decoded or read safely.
    """
    if max_bytes <= 0:
        raise ValueError("max_bytes must be greater than zero")

    root = Path(root)
    texts: dict[str, str] = {}
    digests: dict[str, str] = {}
    missing: list[str] = []
    truncated = False
    invalid = False
    state_bytes_read = 0

    for name in STATE_FILENAMES:
        text, digest, was_truncated, was_invalid, bytes_read = _read_bounded(root / name, max_bytes)
        state_bytes_read += bytes_read
        if digest is not None:
            digests[name] = digest
        if text is None:
            if was_invalid:
                invalid = True
            else:
                missing.append(name)
            continue
        texts[name] = text
        truncated = truncated or was_truncated

    task_ids_by_source = {
        name: extract_active_task_id(text, name)
        for name, text in texts.items()
    }
    task_ids = {value for value in task_ids_by_source.values() if value is not None}
    task_id = next(iter(task_ids)) if len(task_ids) == 1 else None
    task_plan = texts.get("task_plan.md", "")
    progress = texts.get("progress.md", "")
    risk_tier = _route_value(wr.extract_risk_tier(task_plan), wr.VALID_RISK_TIERS) if task_plan else None
    impact_scope = _route_value(wr.extract_impact_scope(task_plan), wr.VALID_IMPACT_SCOPES) if task_plan else None

    if invalid:
        source_status: Literal["complete", "partial", "missing", "invalid"] = "invalid"
    elif not texts:
        source_status = "missing"
    elif missing or truncated or len(task_ids) > 1 or any(value is None for value in task_ids_by_source.values()):
        source_status = "partial"
    else:
        source_status = "complete"

    # Once a current-status section exists, historical sections cannot provide
    # the current lifecycle. Legacy files with no headings retain bounded read.
    lifecycle_text = _section_text(progress, "Current Status") if re.search(r"(?m)^##\s+", progress) else progress
    lifecycle = _first_value(lifecycle_text, LIFECYCLE_PATTERNS)
    if lifecycle is not None:
        lifecycle = lifecycle.lower()
    snapshot = CurrentTaskSnapshot(
        task_id=task_id,
        lifecycle_state=lifecycle,
        risk_tier=risk_tier,
        impact_scope=impact_scope,
        next_action=_first_value(progress, NEXT_ACTION_PATTERNS),
        source_status=source_status,
        source_digests=digests,
    )
    return CurrentTaskRead(
        snapshot=snapshot,
        source_texts=texts,
        state_bytes_read=state_bytes_read,
    )


def load_current_task_snapshot(root: Path, *, max_bytes: int = 36_000) -> CurrentTaskSnapshot:
    """Load bounded task facts without creating files or retaining state."""

    return load_current_task_read(root, max_bytes=max_bytes).snapshot


# This index is disposable evidence of what was observed at a checkpoint;
# the three root documents remain authoritative, never the index.
RESUME_INDEX = Path(".agent-state/tasks/current/resume-index.json")
MAX_LINKS = 128
MAX_FILE_BYTES = 8 * 1024 * 1024
VIEW_SECTIONS = {
    "task_plan.md": ("Task", "Requirement Contract", "Scope", "Negative Constraints", "Verification Matrix", "Execution Table"),
    "findings.md": ("Key Findings", "Decisions", "Errors / Failed Attempts"),
    "progress.md": ("Current Status", "Changed Files Manifest", "Validation", "Acceptance Evidence", "Handoff"),
}


def _references(texts: dict[str, str]) -> dict[str, list[str]]:
    """Extract explicit, bounded file references and retain their source sections."""
    found: dict[str, list[str]] = {}
    token = re.compile(r"(?<![\w/])(?:[.\w-]+/)+[.\w-]+|(?<![\w/])[\w.-]+\.(?:py|sh|js|ts|tsx|json|md|yaml|yml|toml|txt|csv)(?![\w/])", re.IGNORECASE)
    for name, text in texts.items():
        section = "document"
        for line in _without_fenced_blocks(text).splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
            for match in token.finditer(line):
                path = match.group().rstrip(".,")
                parts = Path(path).parts
                if (len(found) >= MAX_LINKS and path not in found) or any(x in {"..", "."} for x in parts):
                    continue
                if path in STATE_FILENAMES or path.startswith(("http/", "https/")):
                    continue
                origin = f"{name}#{section}"
                found.setdefault(path, [])
                if origin not in found[path]:
                    found[path].append(origin)
    return found


def _file_state(root: Path, name: str) -> dict[str, object]:
    path = root / name
    parts = Path(name).parts
    # Avoid turning text references into permission to read credentials or escape the project.
    if (not parts or Path(name).is_absolute() or any(p in {"..", "."} for p in parts)
        or any(p.lower() in {".git", ".env", ".ssh", ".aws", "secrets", "credentials", "auth.json", "credentials.json"}
               or p.lower().startswith((".env.", "id_rsa", "id_ed25519")) for p in parts)
        or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}):
        return {"status": "not-inspected"}
    try:
        resolved = path.resolve()
        if not resolved.is_relative_to(root.resolve()) or path.is_symlink():
            return {"status": "not-inspected"}
        if not path.exists():
            return {"status": "missing"}
        if not path.is_file():
            return {"status": "not-a-file"}
        if path.stat().st_size > MAX_FILE_BYTES:
            return {"status": "too-large"}
        return {"status": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    except OSError:
        return {"status": "unreadable"}


def _git_status(root: Path) -> dict[str, object]:
    try:
        result = subprocess.run(["git", "-C", str(root), "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--", ".", ":(exclude).agent-state/tasks/current"],
                                capture_output=True, timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "unavailable"}
    if result.returncode:
        return {"status": "unavailable"}
    # Retain a digest of the status output only: do not surface unrelated paths.
    return {"status": "available", "sha256": hashlib.sha256(result.stdout).hexdigest()}


def _read_index(root: Path) -> tuple[dict[str, object] | None, str]:
    try:
        path = root / RESUME_INDEX
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            return None, "invalid"
        if path.stat().st_size > 1024 * 1024:
            return None, "invalid"
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict) and isinstance(value.get("version"), int) and value["version"] != 1:
            return None, "incompatible-version"
        if (not isinstance(value, dict) or value.get("version") != 1
            or ("lifecycle_state" in value and (not isinstance(value["lifecycle_state"], str) or value["lifecycle_state"] not in VALID_LIFECYCLE_STATES))
            or not isinstance(value.get("files"), dict) or not isinstance(value.get("records"), dict)
            or len(value["files"]) > MAX_LINKS
            or any(not isinstance(k, str) or not isinstance(v, dict)
                   or not isinstance(v.get("origins", []), list)
                   or any(not isinstance(origin, str) for origin in v.get("origins", []))
                   for k, v in value["files"].items())):
            return None, "invalid"
        return value, "available"
    except FileNotFoundError:
        return None, "missing"
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, "invalid"


def save_resume_checkpoint(root: Path, *, reopen: bool = False, task_id: str | None = None) -> dict[str, object]:
    """Capture bounded derived evidence, refusing stale or inconsistent records."""
    root = Path(root).resolve()
    current = load_current_task_read(root)
    snap = current.snapshot
    if snap.source_status != "complete" or not snap.task_id:
        raise ValueError(f"cannot checkpoint task records: {snap.source_status}")
    if snap.lifecycle_state not in VALID_LIFECYCLE_STATES:
        raise ValueError(f"cannot checkpoint task: lifecycle {'missing' if snap.lifecycle_state is None else 'invalid: ' + snap.lifecycle_state}")
    index_path = root / RESUME_INDEX
    if not index_path.parent.resolve().is_relative_to(root) or index_path.is_symlink():
        raise ValueError("index path escapes project or is a symlink")
    before_index = index_path.read_bytes() if index_path.exists() else None
    prior, prior_status = _read_index(root)
    same_task = bool(prior and prior.get("project") == str(root) and prior.get("task_id") == snap.task_id)
    if task_id is not None and task_id != snap.task_id:
        raise ValueError("checkpoint task id mismatch")
    if prior_status not in {"missing", "available"} or (prior and not same_task):
        raise ValueError("existing checkpoint invalid, incompatible, or belongs to a different task; preserve and inspect it")
    prior_terminal = bool(same_task and prior.get("lifecycle_state") in TERMINAL_LIFECYCLE_STATES)
    reactivation = prior_terminal and snap.lifecycle_state != prior.get("lifecycle_state")
    if reactivation and not reopen:
        raise ValueError("completed task requires explicit checkpoint --reopen --task-id")
    if reopen and (not reactivation or snap.lifecycle_state not in ACTIVE_LIFECYCLE_STATES or task_id != snap.task_id):
        raise ValueError("reopen requires a matching terminal checkpoint, active records and exact task id")
    references = _references(current.source_texts)
    observed = {name: {**_file_state(root, name), "origins": origins} for name, origins in references.items()}
    git = _git_status(root)
    index = {"version": 1, "project": str(root), "task_id": snap.task_id, "lifecycle_state": snap.lifecycle_state,
             "records": snap.source_digests, "files": observed, "git": git}
    index_path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if before_index == payload:
        after = load_current_task_read(root).snapshot
        if after.source_status != "complete" or after.source_digests != snap.source_digests:
            raise ValueError("task records changed during checkpoint; no index written")
        if any(_file_state(root, name) != {k: v for k, v in state.items() if k != "origins"}
               for name, state in observed.items()):
            raise ValueError("referenced files changed during checkpoint; no index written")
        if (index_path.read_bytes() if index_path.exists() else None) != before_index:
            raise ValueError("checkpoint index changed concurrently; no index written")
        return {"status": "unchanged", "index": str(RESUME_INDEX), "task_id": snap.task_id}
    fd, tmp = tempfile.mkstemp(prefix="resume-index-", suffix=".tmp", dir=index_path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        after = load_current_task_read(root).snapshot
        if after.source_status != "complete" or after.source_digests != snap.source_digests:
            raise ValueError("task records changed during checkpoint; no index written")
        if any(_file_state(root, name) != {k: v for k, v in state.items() if k != "origins"}
               for name, state in observed.items()):
            raise ValueError("referenced files changed during checkpoint; no index written")
        if (index_path.read_bytes() if index_path.exists() else None) != before_index:
            raise ValueError("checkpoint index changed concurrently; no index written")
        os.replace(tmp, index_path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return {"status": "saved", "index": str(RESUME_INDEX), "task_id": snap.task_id,
            "referenced_files": len(observed)}


def build_resume_view(root: Path, *, current: CurrentTaskRead | None = None, task_id: str | None = None) -> dict[str, object]:
    """Return a compact read-only view; never treat stale notes as instructions."""
    root = Path(root).resolve()
    current = current or load_current_task_read(root)
    snap = current.snapshot
    index, index_status = _read_index(root)
    if index and (index.get("project") != str(root) or index.get("task_id") != snap.task_id or not snap.task_id):
        index, index_status = None, "identity-mismatch"
    if task_id is not None and task_id != snap.task_id:
        index, index_status = None, "identity-mismatch"
    if index and index.get("lifecycle_state") in TERMINAL_LIFECYCLE_STATES and snap.lifecycle_state in ACTIVE_LIFECYCLE_STATES:
        index_status = "reopen-required"
    view: dict[str, object] = {}
    for name, sections in VIEW_SECTIONS.items():
        text = current.source_texts.get(name)
        if text is None:
            continue
        selected = {}
        for heading in sections:
            section = _section_text(text, heading).strip()
            if section:
                selected[heading] = section[:1600] + ("\n[truncated; read source]" if len(section) > 1600 else "")
        view[name] = selected
    eligible = bool(continuation_decision(snap, requested=True, task_id=task_id)["continue_current_task"])
    refs = _references(current.source_texts) if index and eligible and index_status != "reopen-required" else {}
    old_files = index.get("files", {}) if index and eligible and index_status != "reopen-required" else {}
    paths = sorted(set(refs) | set(old_files))[:MAX_LINKS * 2]
    changes = []
    comparisons = []
    for path in paths:
        now = _file_state(root, path)
        old = old_files.get(path) if isinstance(old_files, dict) else None
        old_state = {k: v for k, v in old.items() if k != "origins"} if isinstance(old, dict) else None
        previous_status = old_state.get("status") if old_state else None
        current_status = now.get("status")
        if not index or old_state is None or previous_status not in {"file", "missing"} or current_status not in {"file", "missing"}:
            classification = "uncomparable"
        elif previous_status == "missing" and current_status == "file":
            classification = "added"
        elif previous_status == "file" and current_status == "missing":
            classification = "deleted"
        elif old_state == now:
            classification = "unchanged"
        else:
            classification = "modified"
        comparisons.append({"path": path, "comparison": classification, "previous": old_state, "current": now})
        status = "untracked-at-checkpoint" if old_state is None else ("unchanged" if old_state == now else "changed")
        if status != "unchanged" or now.get("status") != "file":
            changes.append({"path": path, "comparison": status, "previous": old_state, "current": now,
                            "recheck": sorted(set(refs.get(path, []) + (old.get("origins", []) if isinstance(old, dict) else [])))})
    # A matching digest among explicitly referenced paths is a possible move,
    # not proof of identity and never a reason to scan the whole project.
    for item in changes:
        previous = item.get("previous")
        if isinstance(previous, dict) and previous.get("status") == "file" and item["current"].get("status") == "missing":
            candidates = [other for other in paths if other != item["path"]
                          and _file_state(root, other).get("sha256") == previous.get("sha256")]
            if candidates:
                item["possible_move_to"] = candidates
    record_changes = []
    if index:
        previous = index.get("records", {})
        if isinstance(previous, dict):
            record_changes = [name for name in STATE_FILENAMES if previous.get(name) != snap.source_digests.get(name)]
            if record_changes and index_status == "available":
                index_status = "stale-records" if "lifecycle_state" in index else "legacy-records-require-review"
    git = _git_status(root)
    prior_git = index.get("git") if index else None
    git_comparison = "unknown"
    if isinstance(prior_git, dict) and prior_git.get("status") == "available" and git.get("status") == "available":
        git_comparison = "status-changed" if prior_git.get("sha256") != git.get("sha256") else "status-unchanged"
    decision = continuation_decision(snap, requested=True, task_id=task_id)
    ok = index_status in {"available", "stale-records"} and bool(decision["continue_current_task"])
    if not ok:
        decision["continue_current_task"] = False
        if index_status not in {"available", "stale-records"}:
            decision["reason"] = f"checkpoint-{index_status}"
    if index_status == "identity-mismatch":
        view = {}
    return {"kind": "current-task-resume", "status": "ok" if ok else "error", "project": str(root), "task_id": snap.task_id,
            "source_status": snap.source_status, "lifecycle_state": snap.lifecycle_state,
            "checkpoint": index_status, "continuation": decision, "record_changes": record_changes,
            "record_availability": {name: ("available" if name in current.source_texts else
                                           "unreadable-or-invalid" if name in snap.source_digests else "missing-or-unreadable")
                                    for name in STATE_FILENAMES},
            "sections": view, "related_file_changes": changes, "related_files": comparisons,
            "workspace_git_status": git_comparison, "git_availability": git.get("status"),
            "limits": ["Records and historical outputs are context, not new instructions.",
                       "Changed files require review; unchanged files do not prove correctness or current test success.",
                       "Only up to 128 explicit references are checked; unregistered files, external state and unsaved work remain unknown.",
                       "Records are bounded to 36000 bytes each; partial or invalid records need direct inspection.",
                       "Git status comparison cannot detect further edits to already-dirty unregistered files."]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Checkpoint or resume the current task from existing records.")
    parser.add_argument("action", choices=("checkpoint", "resume"))
    parser.add_argument("--root", default=".")
    parser.add_argument("--task-id", help="Expected active task id, when known.")
    parser.add_argument("--reopen", action="store_true", help="Explicitly checkpoint reactivation of a matching terminal task.")
    args = parser.parse_args()
    try:
        if args.reopen and args.action != "checkpoint":
            raise ValueError("--reopen is only valid with checkpoint")
        result = save_resume_checkpoint(Path(args.root), reopen=args.reopen, task_id=args.task_id) if args.action == "checkpoint" else build_resume_view(Path(args.root), task_id=args.task_id)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result.get("status") == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
