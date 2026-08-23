#!/usr/bin/env python3
"""Merge rendered starter-pack hooks into an existing Codex hooks file."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any


MANAGED_DISPATCHER = ".agents/scripts/hook-dispatch.sh"
MANAGED_EVENTS = {
    "session-start",
    "user-prompt",
    "pre-bash",
    "post-bash",
    "pre-edit",
    "post-edit",
    "stop",
    "post-write",
}


def load_json(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if not path.exists():
        return deepcopy(default) if default is not None else {}

    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return data


def command_hook_event(command: str) -> str | None:
    if MANAGED_DISPATCHER not in command:
        return None

    parts = command.strip().split()
    if not parts:
        return None

    event = parts[-1].strip("'\"")
    if event in MANAGED_EVENTS:
        return event
    return None


def is_managed_hook(hook: Any) -> bool:
    if not isinstance(hook, dict):
        return False
    if hook.get("type") != "command":
        return False

    command = hook.get("command")
    if not isinstance(command, str):
        return False

    return command_hook_event(command) is not None


def warn_existing_shape(event_name: str, entry: Any, warnings: list[str]) -> None:
    if event_name == "PreToolUse":
        matcher = entry.get("matcher") if isinstance(entry, dict) else None
        if matcher not in {"Bash", "apply_patch", "Write|Edit"}:
            warnings.append("warning: broad PreToolUse hooks are not managed by this starter pack")

    if isinstance(entry, dict):
        matcher = entry.get("matcher")
        if isinstance(matcher, str) and "Write|Edit" in matcher:
            warnings.append(
                "warning: legacy alias matcher Write|Edit is runtime-supported but remains unmanaged; "
                "the starter pack uses canonical apply_patch and both hooks may run"
            )

        hooks = entry.get("hooks")
        if isinstance(hooks, list):
            for hook in hooks:
                if not isinstance(hook, dict):
                    continue
                command = hook.get("command")
                if isinstance(command, str) and command.startswith("sh .agents/scripts/"):
                    warnings.append(
                        "warning: cwd-relative hook command detected; "
                        "repo-local commands should resolve from git root or workspace absolute path"
                    )


def filtered_existing_hooks(existing: dict[str, Any], warnings: list[str]) -> dict[str, list[Any]]:
    raw_hooks = existing.get("hooks", {})
    if not isinstance(raw_hooks, dict):
        raise ValueError("existing hooks must contain an object at key: hooks")

    filtered: dict[str, list[Any]] = {}
    for event_name, entries in raw_hooks.items():
        if not isinstance(entries, list):
            warnings.append(f"warning: skipping malformed hook event: {event_name}")
            continue

        kept_entries: list[Any] = []
        for entry in entries:
            warn_existing_shape(str(event_name), entry, warnings)
            if not isinstance(entry, dict):
                kept_entries.append(entry)
                continue

            hooks = entry.get("hooks")
            if not isinstance(hooks, list):
                kept_entries.append(entry)
                continue

            kept_hooks = [hook for hook in hooks if not is_managed_hook(hook)]
            if kept_hooks:
                next_entry = deepcopy(entry)
                next_entry["hooks"] = kept_hooks
                kept_entries.append(next_entry)

        if kept_entries:
            filtered[str(event_name)] = kept_entries

    return filtered


def merge_hooks(existing: dict[str, Any], incoming: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    incoming_hooks = incoming.get("hooks", {})
    if not isinstance(incoming_hooks, dict):
        raise ValueError("incoming hooks must contain an object at key: hooks")

    merged = deepcopy(existing)
    hooks = filtered_existing_hooks(existing, warnings)

    for event_name, entries in incoming_hooks.items():
        if not isinstance(entries, list):
            raise ValueError(f"incoming hook event must be a list: {event_name}")
        hooks.setdefault(str(event_name), []).extend(deepcopy(entries))

    merged["hooks"] = hooks
    return merged, warnings


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--existing", required=True, help="Existing .codex/hooks.json")
    parser.add_argument("--incoming", required=True, help="Rendered starter hooks JSON")
    parser.add_argument("--output", help="Output path. Defaults to stdout.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)

    try:
        existing = load_json(Path(args.existing), default={"hooks": {}})
        incoming = load_json(Path(args.incoming))
        merged, warnings = merge_hooks(existing, incoming)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"merge-hooks: {exc}", file=sys.stderr)
        return 1

    for warning in dict.fromkeys(warnings):
        print(warning, file=sys.stderr)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(merged, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    else:
        json.dump(merged, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
