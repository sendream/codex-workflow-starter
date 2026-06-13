#!/usr/bin/env python3
"""Report visible tool / skill surface area without enabling or executing tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HIGH_PERMISSION_PATTERNS = (
    "external-write",
    "repo-write",
    "destructive",
    "deploy",
    "push",
    "db write",
    "database write",
    "secrets",
    "token",
    "private key",
    "internet",
    "remote",
    "ci",
    "production",
)


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_under_root(root: Path, path: Path, label: str) -> Path:
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"{label} must stay inside project root: {path}")
    return resolved_path


def read_text_if_exists(root: Path, path: Path, sources_read: list[str]) -> str:
    if not path.exists() or not path.is_file():
        return ""
    ensure_under_root(root, path, "read path")
    sources_read.append(rel(root, path))
    return path.read_text(encoding="utf-8", errors="replace")


def file_stats(root: Path, path: Path, sources_read: list[str]) -> dict[str, Any]:
    text = read_text_if_exists(root, path, sources_read)
    if not text:
        return {"exists": False, "bytes": 0, "lines": 0}
    return {"exists": True, "bytes": len(text.encode("utf-8")), "lines": len(text.splitlines())}


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        return {}
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"')
    return data


def repo_local_skills(root: Path, sources_read: list[str]) -> dict[str, Any]:
    skill_root = root / ".agents" / "skills"
    skills: list[dict[str, Any]] = []
    total_bytes = 0
    if skill_root.is_dir():
        for skill_file in sorted(skill_root.glob("*/SKILL.md")):
            text = read_text_if_exists(root, skill_file, sources_read)
            if not text:
                continue
            total_bytes += len(text.encode("utf-8"))
            meta = parse_frontmatter(text)
            skills.append(
                {
                    "name": meta.get("name") or skill_file.parent.name,
                    "path": rel(root, skill_file),
                    "description_length": len(meta.get("description", "")),
                    "status": "present-routable",
                    "runtime_enabled": "unknown-without-runtime-manifest",
                }
            )
    return {
        "count": len(skills),
        "status": "present-routable-not-runtime-enabled",
        "total_bytes": total_bytes,
        "items": skills,
    }


def parse_hooks(root: Path, sources_read: list[str]) -> dict[str, Any]:
    hook_path = root / ".codex" / "hooks.json"
    text = read_text_if_exists(root, hook_path, sources_read)
    if not text:
        return {"exists": False, "event_count": 0, "hook_count": 0, "tool_surface_script_referenced": False}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"exists": True, "error": f"invalid json: {exc}", "event_count": 0, "hook_count": 0}
    hooks = payload.get("hooks", {})
    hook_count = 0
    if isinstance(hooks, dict):
        for entries in hooks.values():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if isinstance(entry, dict) and isinstance(entry.get("hooks"), list):
                    hook_count += len(entry["hooks"])
    return {
        "exists": True,
        "event_count": len(hooks) if isinstance(hooks, dict) else 0,
        "hook_count": hook_count,
        "tool_surface_script_referenced": "tool-surface-budget-report.py" in text,
    }


def markdown_table_rows_after_heading(text: str, heading: str) -> list[list[str]]:
    lines = text.splitlines()
    in_section = False
    rows: list[list[str]] = []
    for line in lines:
        stripped = line.strip()
        if stripped == heading:
            in_section = True
            continue
        if in_section and stripped.startswith("## "):
            break
        if not in_section or not stripped.startswith("|") or "---" in stripped:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and cells[0].lower() != "tool class":
            rows.append(cells)
    return rows


def high_permission_signals(text: str) -> list[str]:
    lowered = text.lower()
    return [pattern for pattern in HIGH_PERMISSION_PATTERNS if pattern in lowered]


def parse_tooling_map(root: Path, sources_read: list[str]) -> dict[str, Any]:
    path = root / ".agents" / "references" / "tooling-map.md"
    text = read_text_if_exists(root, path, sources_read)
    if not text:
        return {"exists": False, "registry_rows": 0, "capability_card_present": False, "high_permission_rows": []}
    rows = markdown_table_rows_after_heading(text, "## Tool Registry")
    status_counts: dict[str, int] = {}
    high_rows: list[str] = []
    for row in rows:
        row_text = " | ".join(row)
        status = row[2].lower() if len(row) > 2 else "unknown"
        status_counts[status] = status_counts.get(status, 0) + 1
        signals = high_permission_signals(row_text)
        if signals:
            tool_name = row[1] if len(row) > 1 else "unknown"
            high_rows.append(f"tooling-map:{tool_name}:{','.join(signals)}")
    return {
        "exists": True,
        "registry_rows": len(rows),
        "status_counts": status_counts,
        "capability_card_present": "## Tool / Connector Capability Card" in text,
        "high_permission_rows": high_rows,
    }


def normalize_manifest_items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    result: list[dict[str, Any]] = []
    for item in value:
        if isinstance(item, dict):
            result.append(item)
        elif isinstance(item, str):
            result.append({"name": item})
    return result


def short_hash(value: Any) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:12]


def enum_status(value: Any, allowed: set[str], default: str = "unknown") -> str:
    if value is None:
        return default
    text = str(value).strip().lower()
    if not text:
        return default
    return text if text in allowed else "custom-redacted"


def private_data_status(value: Any) -> str:
    if value is None:
        return "unknown"
    if value is False:
        return "none"
    text = str(value).strip().lower()
    if not text or text in {"none", "no", "false", "public"}:
        return "none"
    if text in {"unknown", "not-provided"}:
        return "unknown"
    return "provided-redacted"


def runtime_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "count": len(items),
        "items": [
            {
                "identifier_hash": short_hash(item.get("name", f"unnamed-{index}")),
                "capability_count": len(item.get("capabilities", [])) if isinstance(item.get("capabilities"), list) else 0,
                "capability_risk_signals": high_permission_signals(json.dumps(item.get("capabilities", []), sort_keys=True, default=str)),
                "write_scope": enum_status(
                    item.get("write_scope"),
                    {"none", "read-only", "repo-write", "external-write", "unknown"},
                ),
                "network": enum_status(
                    item.get("network"),
                    {"none", "local", "internet", "remote", "ci", "unknown"},
                ),
                "private_data_status": private_data_status(item.get("private_data")),
            }
            for index, item in enumerate(items)
        ],
    }


def runtime_high_permission_surfaces(runtime_payload: dict[str, Any]) -> list[str]:
    surfaces: list[str] = []
    for key in ("skills", "plugins", "mcp_servers", "connectors"):
        for index, item in enumerate(normalize_manifest_items(runtime_payload.get(key))):
            item_text = json.dumps(item, sort_keys=True, default=str)
            signals = high_permission_signals(item_text)
            if signals:
                surfaces.append(f"runtime:{key}:item-{index}:{short_hash(item.get('name', f'unnamed-{index}'))}:{','.join(signals)}")
    return surfaces


def load_runtime_manifest(root: Path, manifest_arg: str | None, sources_read: list[str]) -> tuple[str, dict[str, Any], list[str]]:
    if not manifest_arg:
        return "not-provided", {}, [
            "Runtime skills/plugins/MCP/connectors were not inspected; provide --runtime-manifest for explicit inventory."
        ]
    manifest_path = Path(manifest_arg)
    if not manifest_path.is_absolute():
        manifest_path = root / manifest_path
    manifest_path = ensure_under_root(root, manifest_path, "runtime manifest")
    sources_read.append(rel(root, manifest_path))
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"runtime manifest must be valid JSON: {exc}")
    if not isinstance(payload, dict):
        raise ValueError("runtime manifest must be a JSON object")
    return "provided", payload, []


def build_report(root: Path, runtime_manifest: str | None) -> dict[str, Any]:
    sources_read: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    agents_stats = file_stats(root, root / "AGENTS.md", sources_read)
    code_review_stats = file_stats(root, root / "code_review.md", sources_read)
    skill_summary = repo_local_skills(root, sources_read)
    hooks = parse_hooks(root, sources_read)
    tooling = parse_tooling_map(root, sources_read)

    references_root = root / ".agents" / "references"
    reference_files = sorted(references_root.glob("*.md")) if references_root.is_dir() else []
    reference_bytes = 0
    for reference in reference_files:
        text = read_text_if_exists(root, reference, sources_read)
        reference_bytes += len(text.encode("utf-8"))

    runtime_status, runtime_payload, runtime_limitations = load_runtime_manifest(root, runtime_manifest, sources_read)
    warnings.extend(runtime_limitations)

    runtime_skills = normalize_manifest_items(runtime_payload.get("skills"))
    plugins = normalize_manifest_items(runtime_payload.get("plugins"))
    mcp_servers = normalize_manifest_items(runtime_payload.get("mcp_servers"))
    connectors = normalize_manifest_items(runtime_payload.get("connectors"))

    high_permission = list(tooling.get("high_permission_rows", []))
    high_permission.extend(runtime_high_permission_surfaces(runtime_payload))
    if high_permission:
        warnings.append("High-permission surfaces are inventory warnings only; this report grants no execution authority.")

    always_visible_bytes = int(agents_stats.get("bytes", 0))
    on_demand_bytes = (
        int(code_review_stats.get("bytes", 0))
        + int(skill_summary.get("total_bytes", 0))
        + reference_bytes
    )
    tooling_text_bytes = 0
    tooling_path = root / ".agents" / "references" / "tooling-map.md"
    if tooling_path.is_file():
        tooling_text_bytes = tooling_path.stat().st_size

    return {
        "schema_version": 1,
        "type": "tool-surface-budget-report",
        "root": str(root.resolve()),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "default_gate": False,
        "business_files_scanned": False,
        "writes_default": False,
        "runtime_surface_status": runtime_status,
        "sources_read": sorted(dict.fromkeys(sources_read)),
        "repo_local_skills": skill_summary,
        "runtime_skills": runtime_summary(runtime_skills),
        "plugins": runtime_summary(plugins),
        "mcp_servers": runtime_summary(mcp_servers),
        "connectors": runtime_summary(connectors),
        "hooks": hooks,
        "tooling_capabilities": tooling,
        "context_surface": {
            "agents_md": agents_stats,
            "code_review_md": code_review_stats,
            "references_count": len(reference_files),
            "references_bytes": reference_bytes,
            "repo_local_skills_count": skill_summary.get("count", 0),
            "repo_local_skills_bytes": skill_summary.get("total_bytes", 0),
            "tooling_map_bytes": tooling_text_bytes,
        },
        "approx_cost": {
            "heuristic": "bytes / 4 rounded up; context model dependent",
            "always_visible_bytes": always_visible_bytes,
            "always_visible_tokens_estimate": math.ceil(always_visible_bytes / 4) if always_visible_bytes else 0,
            "on_demand_bytes": on_demand_bytes,
            "on_demand_tokens_estimate": math.ceil(on_demand_bytes / 4) if on_demand_bytes else 0,
        },
        "high_permission_surfaces": high_permission,
        "warnings": warnings,
        "errors": errors,
        "limitations": [
            "This script uses an allowlist of workflow files and does not recursively scan business source trees.",
            "Repo-local skills are reported as present/routable, not runtime-enabled.",
            "Runtime plugins, MCP servers, connectors, and system skills are unknown unless supplied via --runtime-manifest.",
            "Token estimates are rough byte heuristics and are not billing measurements.",
            "This report does not authorize tool execution, reviewer startup, writes, deploy, push, or external access.",
        ],
    }


def emit_text(report: dict[str, Any]) -> str:
    return "\n".join(
        [
            "Tool Surface Budget Report",
            f"- report_only: {report['report_only']}",
            f"- default_gate: {report['default_gate']}",
            f"- runtime_surface_status: {report['runtime_surface_status']}",
            f"- repo_local_skills: {report['repo_local_skills']['count']}",
            f"- plugins: {report['plugins']['count']}",
            f"- mcp_servers: {report['mcp_servers']['count']}",
            f"- connectors: {report['connectors']['count']}",
            f"- hooks: {report['hooks'].get('hook_count', 0)}",
            f"- tooling_registry_rows: {report['tooling_capabilities'].get('registry_rows', 0)}",
            f"- high_permission_surfaces: {len(report['high_permission_surfaces'])}",
        ]
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root to inspect.")
    parser.add_argument("--runtime-manifest", help="Optional JSON inventory of runtime skills/plugins/MCP/connectors.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(json.dumps({"status": "error", "errors": [f"root is not a directory: {root}"]}, indent=2), file=sys.stderr)
        return 2
    try:
        report = build_report(root, args.runtime_manifest)
    except ValueError as exc:
        payload = {"schema_version": 1, "type": "tool-surface-budget-report", "status": "error", "errors": [str(exc)]}
        if args.format == "json":
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(emit_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
