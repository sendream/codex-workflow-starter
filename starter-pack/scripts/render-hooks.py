#!/usr/bin/env python3
"""Render Codex hooks from the starter-pack workflow manifest."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any


def load_manifest(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise ValueError("manifest root must be an object")
    return data


def render_command(
    manifest: dict[str, Any],
    strategy_name: str,
    event: str,
    preset: str,
    project_dir: Path | None,
) -> str:
    hooks = manifest.get("hooks")
    if not isinstance(hooks, dict):
        raise ValueError("manifest.hooks must be an object")

    dispatcher = hooks.get("dispatcher")
    if not isinstance(dispatcher, str) or not dispatcher:
        raise ValueError("manifest.hooks.dispatcher must be a non-empty string")

    strategies = hooks.get("rootStrategies")
    if not isinstance(strategies, dict) or strategy_name not in strategies:
        raise ValueError(f"unknown hook root strategy: {strategy_name}")

    strategy = strategies[strategy_name]
    if not isinstance(strategy, dict):
        raise ValueError(f"hook root strategy must be an object: {strategy_name}")

    template = strategy.get("commandTemplate")
    if not isinstance(template, str) or not template:
        raise ValueError(f"missing commandTemplate for strategy: {strategy_name}")

    if strategy_name == "workspace-absolute":
        if project_dir is None:
            raise ValueError("--project-dir is required for workspace-absolute hooks")
        rendered_project_dir = shlex.quote(project_dir.resolve().as_posix())
    else:
        rendered_project_dir = ""

    return template.format(
        dispatcher=dispatcher,
        event=shlex.quote(event),
        preset=shlex.quote(preset),
        projectDir=rendered_project_dir,
    )


def render_hooks(
    manifest: dict[str, Any],
    profile_name: str,
    root_strategy: str | None,
    project_dir: Path | None,
) -> dict[str, Any]:
    profiles = manifest.get("profiles")
    if not isinstance(profiles, dict) or profile_name not in profiles:
        raise ValueError(f"unknown profile: {profile_name}")

    profile = profiles[profile_name]
    if not isinstance(profile, dict):
        raise ValueError(f"profile must be an object: {profile_name}")

    strategy_name = root_strategy or profile.get("rootStrategy")
    if not isinstance(strategy_name, str) or not strategy_name:
        raise ValueError(f"profile missing rootStrategy: {profile_name}")

    profile_hooks = profile.get("hooks")
    if not isinstance(profile_hooks, dict):
        raise ValueError(f"profile hooks must be an object: {profile_name}")

    rendered: dict[str, list[dict[str, Any]]] = {}
    for event_name, entries in profile_hooks.items():
        if not isinstance(event_name, str):
            raise ValueError("hook event names must be strings")
        if not isinstance(entries, list):
            raise ValueError(f"hook entries must be a list: {event_name}")

        rendered_entries: list[dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"hook entry must be an object: {event_name}")

            dispatch_event = entry.get("event")
            if not isinstance(dispatch_event, str) or not dispatch_event:
                raise ValueError(f"hook entry missing event: {event_name}")

            rendered_entry: dict[str, Any] = {}
            matcher = entry.get("matcher")
            if matcher is not None:
                if not isinstance(matcher, str):
                    raise ValueError(f"matcher must be a string: {event_name}")
                rendered_entry["matcher"] = matcher

            command_hook: dict[str, Any] = {
                "type": "command",
                "command": render_command(
                    manifest,
                    strategy_name,
                    dispatch_event,
                    profile_name,
                    project_dir,
                ),
            }

            status_message = entry.get("statusMessage")
            if status_message is not None:
                if not isinstance(status_message, str):
                    raise ValueError(f"statusMessage must be a string: {event_name}")
                command_hook["statusMessage"] = status_message

            rendered_entry["hooks"] = [command_hook]
            rendered_entries.append(rendered_entry)

        rendered[event_name] = rendered_entries

    return {"hooks": rendered}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="Path to workflow.manifest.yaml")
    parser.add_argument("--profile", default="full", help="Manifest profile name")
    parser.add_argument("--project-dir", help="Target project root")
    parser.add_argument("--root-strategy", help="Override profile hook root strategy")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)

    project_dir = Path(args.project_dir) if args.project_dir else None
    try:
        manifest = load_manifest(Path(args.manifest))
        rendered = render_hooks(
            manifest=manifest,
            profile_name=args.profile,
            root_strategy=args.root_strategy,
            project_dir=project_dir,
        )
    except (OSError, ValueError) as exc:
        print(f"render-hooks: {exc}", file=sys.stderr)
        return 1

    json.dump(rendered, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
