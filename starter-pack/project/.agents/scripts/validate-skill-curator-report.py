#!/usr/bin/env python3
"""Validate report-only skill curator output.

This validator checks the derived curator artifact. It does not authorize skill
creation, skill updates, external installation, or global promotion.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ALLOWED_CLASSIFICATIONS = {"none", "candidate", "defer", "reject", "rejected", "human-needed", "catalog-only", "trial"}
ALLOWED_HUMAN_NEEDED = {"none", "create", "update", "promote", "install", "globalize", "permissions", "semantic-review"}
ALLOWED_NEXT_ACTIONS = {"record-only", "ask-user", "none"}
UNSAFE_AUTO_ACTIONS = {"create", "update", "promote", "install", "globalize", "permissions", "apply", "write", "enable"}
UNSAFE_TOP_LEVEL_FLAGS = ("runner", "state_source", "writes_applied", "installed", "plugin_enabled", "mcp_enabled")
CAPABILITY_HUMAN_NEEDED_TERMS = {
    "plugin",
    "connector",
    "mcp",
    "codex app",
    "external app",
    "app connector",
    "hook",
    "codex-home",
    "codex home",
    "global",
    "install",
    "installer",
    "enable",
    "enabled",
    "repo-write",
    "external-write",
    "network",
    "secret",
    "token",
}


def truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "enabled", "installed", "applied"}
    return False


def textify(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(textify(item) for item in value)
    if isinstance(value, dict):
        return " ".join(f"{key} {textify(item)}" for key, item in value.items())
    return str(value)


def capability_requires_human(item: dict[str, Any]) -> bool:
    for key in ("runner", "state_source", "writes_applied", "installed", "plugin_enabled", "mcp_enabled"):
        if truthy(item.get(key)):
            return True
    combined = " ".join(
        textify(item.get(key, "")).lower()
        for key in (
            "capability_kind",
            "source_kind",
            "permission_scope",
            "install_scope",
            "approval_required",
            "permissions",
            "permissions_data_exposure",
            "data_exposure",
            "boundary",
            "decision",
            "risk_terms",
            "semantic_risk_terms",
            "notes",
        )
    )
    return any(term in combined for term in CAPABILITY_HUMAN_NEEDED_TERMS)


def read_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, f"missing report: {path}"
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(payload, dict):
        return None, "report must be a JSON object"
    return payload, None


def in_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def validate_payload(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if payload.get("mode") != "report-only":
        errors.append("mode must be report-only")
    if payload.get("source_of_truth") is not False:
        errors.append("source_of_truth must be false; curator report is derived only")
    for flag in UNSAFE_TOP_LEVEL_FLAGS:
        if truthy(payload.get(flag)):
            errors.append(f"{flag} must not be true; curator report cannot be a runner, state source, installer, or plugin/MCP enabler")

    recommendation = str(payload.get("recommendation", "")).lower()
    if any(term in recommendation for term in ("auto-install", "auto install", "auto-promote", "auto-update", "auto-create", "auto apply")):
        errors.append("recommendation must not contain automatic skill write/install/promotion language")

    auto_safe = payload.get("auto_safe", [])
    auto_safe_items: set[str] = set()
    if not isinstance(auto_safe, list):
        errors.append("auto_safe must be a list")
        auto_safe = []
    for index, item in enumerate(auto_safe, start=1):
        if not isinstance(item, dict):
            errors.append(f"auto_safe[{index}] must be an object")
            continue
        item_name = str(item.get("item", "")).strip()
        if item_name:
            auto_safe_items.add(item_name)
        action_text = " ".join(str(item.get(key, "")).lower() for key in ("action", "allowed_next_action", "classification"))
        if any(action in action_text.split() for action in UNSAFE_AUTO_ACTIONS) or any(action in action_text for action in ("install", "promote", "globalize")):
            errors.append(f"auto_safe[{index}] must not include unsafe create/update/promote/install/globalize actions")

    classifications = payload.get("classifications", [])
    if not isinstance(classifications, list):
        errors.append("classifications must be a list")
        return errors

    required_human_needed_items: set[str] = set()
    high_risk_items: set[str] = set()
    for index, item in enumerate(classifications, start=1):
        if not isinstance(item, dict):
            errors.append(f"classifications[{index}] must be an object")
            continue
        item_name = str(item.get("item", f"#{index}"))
        classification = str(item.get("classification", "")).lower()
        human_needed = str(item.get("human_needed_type", "")).lower()
        allowed_next = str(item.get("allowed_next_action", "")).lower()
        semantic_risk = str(item.get("semantic_supply_chain_risk", "")).lower()
        risk_tier = str(item.get("risk_tier", "")).lower()
        requires_human = capability_requires_human(item)

        if classification not in ALLOWED_CLASSIFICATIONS:
            errors.append(f"{item_name}: unsupported classification '{classification}'")
        if human_needed not in ALLOWED_HUMAN_NEEDED:
            errors.append(f"{item_name}: unsupported human_needed_type '{human_needed}'")
        if allowed_next not in ALLOWED_NEXT_ACTIONS:
            errors.append(f"{item_name}: allowed_next_action must be record-only/ask-user/none")
        if human_needed == "none" and allowed_next == "ask-user":
            errors.append(f"{item_name}: ask-user requires a concrete human_needed_type")
        if human_needed != "none" and allowed_next != "ask-user":
            errors.append(f"{item_name}: human-needed item must use allowed_next_action=ask-user")
        if human_needed != "none":
            required_human_needed_items.add(item_name)
        if semantic_risk == "high" or risk_tier in {"high", "release"}:
            high_risk_items.add(item_name)
        if semantic_risk == "high" and human_needed == "none" and classification not in {"reject", "rejected"}:
            errors.append(f"{item_name}: high semantic supply-chain risk requires human-needed or rejection")
        if risk_tier in {"high", "release"} and classification == "candidate" and human_needed == "none":
            errors.append(f"{item_name}: high-risk skill candidate cannot be auto-safe without human-needed")
        if requires_human and human_needed == "none" and classification not in {"reject", "rejected"}:
            errors.append(f"{item_name}: plugin/MCP/hook/install/global/write capability requires human-needed or rejection")
        if requires_human and human_needed != "none" and allowed_next != "ask-user":
            errors.append(f"{item_name}: plugin/MCP/hook/install/global/write capability must use allowed_next_action=ask-user")
        if item_name in auto_safe_items and (human_needed != "none" or semantic_risk == "high" or risk_tier in {"high", "release"}):
            errors.append(f"{item_name}: auto_safe must not include high-risk or human-needed classification")
        if item_name in auto_safe_items and requires_human:
            errors.append(f"{item_name}: auto_safe must not include plugin/MCP/hook/install/global/write capability")

        missing = item.get("missing_evidence", [])
        if missing and human_needed != "none" and classification != "human-needed":
            errors.append(f"{item_name}: missing evidence cannot be treated as ready for human action")

    human_needed_rows = payload.get("human_needed", [])
    human_needed_items: set[str] = set()
    if not isinstance(human_needed_rows, list):
        errors.append("human_needed must be a list")
    else:
        for index, item in enumerate(human_needed_rows, start=1):
            if not isinstance(item, dict):
                errors.append(f"human_needed[{index}] must be an object")
                continue
            item_name = str(item.get("item", "")).strip()
            if item_name:
                human_needed_items.add(item_name)
            if str(item.get("type", "")).lower() not in ALLOWED_HUMAN_NEEDED - {"none"}:
                errors.append(f"human_needed[{index}] has invalid type")
            if not str(item.get("reason", "")).strip():
                errors.append(f"human_needed[{index}] must include a bounded reason/question")
    overlap = auto_safe_items & human_needed_items
    if overlap:
        errors.append(f"auto_safe and human_needed must not overlap: {', '.join(sorted(overlap))}")
    missing_human_needed = required_human_needed_items - human_needed_items
    if missing_human_needed:
        errors.append(f"human_needed summary missing required item(s): {', '.join(sorted(missing_human_needed))}")
    unsafe_auto = auto_safe_items & high_risk_items
    if unsafe_auto:
        errors.append(f"auto_safe contains high-risk item(s): {', '.join(sorted(unsafe_auto))}")

    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root")
    parser.add_argument("--report", required=True, help="Path to curator-report.json")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    report = Path(args.report)
    if not report.is_absolute():
        report = root / report
    if not in_root(report, root):
        errors = [f"report path escapes project root: {report}"]
        payload: dict[str, Any] = {}
    else:
        payload, read_error = read_json(report)
        errors = [read_error] if read_error else validate_payload(payload or {})

    result = {
        "status": "fail" if errors else "pass",
        "report": str(report),
        "errors": errors,
        "checked_classifications": len(payload.get("classifications", [])) if isinstance(payload, dict) else 0,
    }
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        if errors:
            for error in errors:
                print(f"fail: {error}", file=sys.stderr)
        else:
            print(f"pass: checked {result['checked_classifications']} skill curator classification(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
