#!/usr/bin/env python3
"""Report starter-pack sync drift for an already-initialized project.

This is a read-only audit helper. It compares workflow-controlled files,
hook rendering strategy, run/archive hygiene, source-root declarations, and
known external hook environment risks before or after starter-pack sync.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
PROJECT_KNOWLEDGE_REFERENCES = {
    ".agents/references/architecture-notes.md",
    ".agents/references/common-pitfalls.md",
    ".agents/references/feature-index.md",
    ".agents/references/project-conventions.md",
    ".agents/references/requirements-index.md",
    ".agents/references/tooling-map.md",
}
# Keep these paths aligned with the installer distribution policy; the CLI regression
# installs the actual package and checks both omitted and genuinely missing files.
ASSURANCE_PATHS = {
    ".agents/scripts/" + name for name in (
        "run-workflow-evals.sh", "workflow-value-report.py", "harness-benchmark-report.py",
        "held-out-manifest-report.py", "live-eval-profile-report.py", "tool-surface-budget-report.py",
        "agent-state-noise-report.py", "validate-dynamic-agent-campaign.py", "validate-harness-experiment.py",
        "validate-workflow-evolution.py", "skill-curator-report.py", "validate-skill-curator-report.py",
    )
} | {".agents/evals/*", ".agents/templates/campaign-manifest.json",
     ".agents/templates/campaign-metrics.json", ".agents/templates/multi-agent-campaign.md"}
PROTECTED_PROJECT_LOCAL_FILES = {
    ".gitignore",
}
COMPATIBILITY_SKILL_PATHS = {
    f".agents/skills/{name}/SKILL.md" for name in
    ("project-context", "requirements-to-plan", "planning-with-files", "ship-check")
}
IGNORED_COMPARE_PARTS = {
    "__pycache__",
    ".pytest_cache",
}
IGNORED_COMPARE_SUFFIXES = {
    ".pyc",
    ".pyo",
}
CODEGRAPH_DIR_NAMES = {".codegraph", "codegraph-out", "graphify-out"}
LOCAL_INDEX_SCAN_SKIP_DIRS = {
    ".agent-state",
    ".agents",
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "target",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "vendor",
}
DEFAULT_SCAN_MAX_DIRS = 5000
DEFAULT_SCAN_MAX_SECONDS = 10.0
DEFAULT_SAMPLE_LIMIT = 20
RUN_REF_RE = re.compile(r"\.agent-state/runs/([A-Za-z0-9._-]+)(?:/manifest\.json|/|$)")


def new_scan_budget(max_dirs: int, max_seconds: float, sample_limit: int) -> dict[str, Any]:
    return {
        "max_dirs": max_dirs,
        "max_seconds": max_seconds,
        "sample_limit": sample_limit,
        "dirs_seen": 0,
        "truncated": False,
        "truncated_reason": "",
        "started_at_monotonic": time.monotonic(),
    }


def scan_budget_allows_more(budget: dict[str, Any]) -> bool:
    if budget["max_dirs"] >= 0 and budget["dirs_seen"] >= budget["max_dirs"]:
        budget["truncated"] = True
        budget["truncated_reason"] = "max_dirs"
        return False
    if budget["max_seconds"] >= 0 and time.monotonic() - budget["started_at_monotonic"] >= budget["max_seconds"]:
        budget["truncated"] = True
        budget["truncated_reason"] = "max_seconds"
        return False
    return True


def scan_budget_tick(budget: dict[str, Any]) -> bool:
    budget["dirs_seen"] += 1
    return scan_budget_allows_more(budget)


def public_scan_budget(budget: dict[str, Any]) -> dict[str, Any]:
    return {
        "max_dirs": budget["max_dirs"],
        "max_seconds": budget["max_seconds"],
        "sample_limit": budget["sample_limit"],
        "dirs_seen": budget["dirs_seen"],
        "truncated": bool(budget["truncated"]),
        "truncated_reason": budget["truncated_reason"],
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(base: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def read_json(path: Path, errors: list[str]) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except OSError as exc:
        errors.append(f"{path}: unreadable json: {exc}")
        return {}
    except json.JSONDecodeError as exc:
        errors.append(f"{path}: invalid json: {exc}")
        return {}
    if not isinstance(payload, dict):
        errors.append(f"{path}: expected JSON object")
        return {}
    return payload


def run_text(argv: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def git_text(args: list[str]) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return run_text(["git", "-c", "core.fsmonitor=false", *args], env=env)


def is_git_worktree(path: Path) -> tuple[bool, str | None]:
    code, stdout, _ = git_text(["-C", str(path), "rev-parse", "--show-toplevel"])
    if code != 0:
        return False, None
    return True, stdout or None


def has_git_dir(path: Path) -> bool:
    return (path / ".git").exists()


def find_child_git_roots(root: Path, max_depth: int = 4, budget: dict[str, Any] | None = None, skip_dirs: set[str] | None = None) -> list[str]:
    roots: list[str] = []
    root = root.resolve()
    for current, dirnames, _ in os.walk(root):
        if budget is not None and not scan_budget_tick(budget):
            dirnames[:] = []
            break
        current_path = Path(current)
        try:
            depth = len(current_path.relative_to(root).parts)
        except ValueError:
            continue
        if depth >= max_depth:
            dirnames[:] = []
            continue
        dirnames[:] = [
            name
            for name in dirnames
            if name not in (skip_dirs or {".agent-state", ".agents", "node_modules", "target", "dist", "build", ".venv", "__pycache__"})
        ]
        if has_git_dir(current_path):
            if current_path == root:
                continue
            roots.append(rel(root, current_path))
            dirnames[:] = []
    return sorted(set(roots))


def should_compare(rel_path: str) -> bool:
    if rel_path == ".codex/hooks.json":
        return False
    parts = set(Path(rel_path).parts)
    if parts & IGNORED_COMPARE_PARTS:
        return False
    if any(rel_path.endswith(suffix) for suffix in IGNORED_COMPARE_SUFFIXES):
        return False
    return True


def install_contract(project_dir: Path, errors: list[str]) -> str:
    marker = project_dir / ".agents/install-contract"
    declared = None
    try:
        entries = [line.split("=", 1)[1].strip() for line in marker.read_text(encoding="utf-8").splitlines()
                   if line.startswith("contract=")]
        if len(entries) != 1 or entries[0] not in {"installed-base", "source-assurance"}:
            errors.append("invalid install contract")
        else:
            declared = entries[0]
    except FileNotFoundError:
        entries = []
    except OSError as exc:
        errors.append(f"cannot read install contract: {exc}")
        return "source-assurance"
    # Older installations had no marker and included the entire assurance layer.
    # An empty evals directory is not evidence that assurance was installed.
    try:
        found = False
        def walk_error(exc: OSError) -> None:
            raise exc
        eval_root = project_dir / ".agents/evals"
        for directory, dirs, names in (os.walk(eval_root, onerror=walk_error) if eval_root.is_dir() else ()):
            parent = Path(directory)
            if any((parent / name).is_symlink() for name in dirs) or any((parent / name).is_file() for name in names):
                found = True
                break
    except OSError as exc:
        errors.append(f"cannot inspect assurance files: {exc}")
        return "source-assurance"
    if declared == "installed-base" and found:
        errors.append("install-contract=installed-base but leftover .agents/evals exists")
    if declared is not None:
        return declared
    if found:
        return "source-assurance"
    if not marker.exists():
        errors.append("missing install contract and assurance files; cannot infer installed-base")
    return "source-assurance"


def expected_files(starter_root: Path, profiles: list[str], errors: list[str],
                   contract: str = "source-assurance", include_compatibility: bool = True) -> dict[str, Path]:
    layers = [starter_root / "project"]
    for profile in profiles:
        if profile == "base":
            continue
        profile_root = starter_root / "profiles" / profile / "project"
        if not profile_root.is_dir():
            errors.append(f"profile not found: {profile}")
            continue
        layers.append(profile_root)

    expected: dict[str, Path] = {}
    for layer in layers:
        if not layer.is_dir():
            errors.append(f"starter project layer not found: {layer}")
            continue
        for path in layer.rglob("*"):
            if not path.is_file():
                continue
            rel_path = path.relative_to(layer).as_posix()
            if not include_compatibility and any(rel_path.startswith(str(Path(path).parent).replace("\\", "/") + "/") for path in COMPATIBILITY_SKILL_PATHS):
                continue
            if contract == "installed-base" and any(fnmatch.fnmatchcase(rel_path, pattern) for pattern in ASSURANCE_PATHS):
                continue
            if should_compare(rel_path):
                expected[rel_path] = path
    if "full" in profiles:
        expected[".agents/workflow.manifest.yaml"] = starter_root / "workflow.manifest.yaml"
    return expected


def audit_sync_drift(project_dir: Path, starter_root: Path, profiles: list[str], errors: list[str]) -> dict[str, Any]:
    contract = install_contract(project_dir, errors)
    marker = project_dir / ".agents/install-contract"
    include_compatibility = not (marker.is_file() and "compatibility_skills=not-distributed" in marker.read_text(encoding="utf-8").splitlines())
    expected = expected_files(starter_root, profiles, errors, contract, include_compatibility)
    missing: list[str] = []
    changed: list[str] = []
    protected_changed: list[str] = []
    protected_local_changed: list[str] = []
    compared = 0

    for rel_path, source_path in sorted(expected.items()):
        target_path = project_dir / rel_path
        if not target_path.exists():
            missing.append(rel_path)
            continue
        if not target_path.is_file():
            changed.append(rel_path)
            continue
        compared += 1
        if sha256_file(source_path) != sha256_file(target_path):
            if rel_path in PROJECT_KNOWLEDGE_REFERENCES:
                protected_changed.append(rel_path)
            elif rel_path in PROTECTED_PROJECT_LOCAL_FILES:
                protected_local_changed.append(rel_path)
            else:
                changed.append(rel_path)

    return {
        "profiles": profiles,
        "install_contract": contract,
        "expected_file_count": len(expected),
        "compared_file_count": compared,
        "missing_expected_files": missing,
        "changed_workflow_files": changed,
        "protected_reference_drift": protected_changed,
        "protected_project_file_drift": protected_local_changed,
        "retained_compatibility_skills": sorted(path for path in COMPATIBILITY_SKILL_PATHS if (project_dir / path).exists()) if not include_compatibility else [],
    }


def hook_issue(item: dict[str, str], kind: str) -> dict[str, str]:
    return {
        "event": item["event"],
        "entry_index": item["entry_index"],
        "hook_index": item["hook_index"],
        "kind": kind,
        "command_sha256": hashlib.sha256(item["command"].encode("utf-8")).hexdigest(),
    }


def iter_hook_commands(hooks_json: dict[str, Any]) -> list[dict[str, str]]:
    commands: list[dict[str, str]] = []
    raw_hooks = hooks_json.get("hooks")
    if not isinstance(raw_hooks, dict):
        return commands
    for event_name, entries in raw_hooks.items():
        if not isinstance(entries, list):
            continue
        for entry_index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            for hook_index, hook in enumerate(entry.get("hooks") or []):
                if not isinstance(hook, dict):
                    continue
                command = hook.get("command")
                if isinstance(command, str):
                    commands.append(
                        {
                            "event": str(event_name),
                            "entry_index": str(entry_index),
                            "hook_index": str(hook_index),
                            "command": command,
                        }
                    )
    return commands


def audit_hooks(project_dir: Path, project_is_git: bool, profiles: list[str], errors: list[str]) -> dict[str, Any]:
    hooks_path = project_dir / ".codex" / "hooks.json"
    codex_path = project_dir / ".codex"
    hooks_present = hooks_path.is_file()
    hooks_json = read_json(hooks_path, errors)
    commands = iter_hook_commands(hooks_json)
    issues: list[dict[str, str]] = []
    strategy_counts = {
        "workspace_absolute": 0,
        "git_root": 0,
        "cwd_relative": 0,
        "root_slash_agents": 0,
        "other": 0,
    }

    if codex_path.exists() and not codex_path.is_dir():
        issues.append({"event": "file", "entry_index": "0", "hook_index": "0", "kind": "hooks-json-unreadable"})
    if not hooks_present and "full" in profiles:
        issues.append({"event": "file", "entry_index": "0", "hook_index": "0", "kind": "hooks-json-missing"})

    for item in commands:
        command = item["command"]
        normalized_command = command.replace('"', "").replace("'", "")
        if "$(git rev-parse --show-toplevel)" in command:
            strategy_counts["git_root"] += 1
            if not project_is_git:
                issues.append(hook_issue(item, "git-root-hook-on-non-git-target"))
        elif re.search(r"\b(?:sh|bash|dash|zsh|ksh)\s+\.agents/scripts/hook-dispatch\.sh\b", normalized_command):
            strategy_counts["cwd_relative"] += 1
            issues.append(hook_issue(item, "cwd-relative-dispatcher-hook"))
        elif re.search(r"\b(?:sh|bash|dash|zsh|ksh)\s+/\.agents/scripts/hook-dispatch\.sh\b", normalized_command):
            strategy_counts["root_slash_agents"] += 1
            issues.append(hook_issue(item, "root-slash-agents-dispatcher-hook"))
        elif ".agents/scripts/hook-dispatch.sh" in normalized_command and str(project_dir) in normalized_command:
            strategy_counts["workspace_absolute"] += 1
            dispatcher = project_dir / ".agents" / "scripts" / "hook-dispatch.sh"
            if not dispatcher.is_file():
                issues.append(hook_issue(item, "workspace-absolute-dispatcher-missing"))
        else:
            strategy_counts["other"] += 1

    return {
        "path": rel(project_dir, hooks_path),
        "hooks_file_present": hooks_present,
        "command_count": len(commands),
        "strategy_counts": strategy_counts,
        "issues": issues,
    }


def count_archive_and_run_hygiene(project_dir: Path, sample_limit: int = DEFAULT_SAMPLE_LIMIT) -> dict[str, Any]:
    task_root = project_dir / ".agents" / "tasks"
    run_root = project_dir / ".agent-state" / "runs"
    archive_dirs = [path for path in task_root.iterdir() if path.is_dir()] if task_root.is_dir() else []
    run_dirs = [path for path in run_root.iterdir() if path.is_dir()] if run_root.is_dir() else []
    missing_summaries = sorted(path.name for path in archive_dirs if not (path / "summary.md").is_file())
    missing_manifests = sorted(path.name for path in run_dirs if not (path / "manifest.json").is_file())
    return {
        "archive_count": len(archive_dirs),
        "archives_missing_summary": missing_summaries[:sample_limit],
        "archives_missing_summary_count": len(missing_summaries),
        "run_count": len(run_dirs),
        "runs_missing_manifest": missing_manifests[:sample_limit],
        "runs_missing_manifest_count": len(missing_manifests),
    }


def referenced_run_ids(project_dir: Path) -> list[str]:
    run_ids: set[str] = set()
    for filename in ("task_plan.md", "findings.md", "progress.md"):
        path = project_dir / filename
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        run_ids.update(match.group(1) for match in RUN_REF_RE.finditer(text))
    return sorted(run_ids)


def audit_referenced_runs(project_dir: Path) -> dict[str, Any]:
    run_ids = referenced_run_ids(project_dir)
    missing = [run_id for run_id in run_ids if not (project_dir / ".agent-state" / "runs" / run_id / "manifest.json").is_file()]
    return {
        "referenced_run_count": len(run_ids),
        "referenced_runs_missing_manifest": missing,
    }


def parse_markdown_table_rows(text: str, heading: str) -> list[dict[str, str]]:
    lines = text.splitlines()
    in_section = False
    table_lines: list[str] = []
    for line in lines:
        if line.strip().lower() == heading.lower():
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section and line.lstrip().startswith("|"):
            table_lines.append(line)
    if len(table_lines) < 2:
        return []
    headers = [cell.strip().lower().replace(" ", "_") for cell in table_lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for line in table_lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != len(headers):
            continue
        rows.append(dict(zip(headers, cells)))
    return rows


def is_placeholder_choice(value: str) -> bool:
    normalized = value.strip("` ").lower()
    if not normalized:
        return True
    if "待填写" in normalized:
        return True
    if " / " in normalized:
        return True
    return normalized in {"none", "not-needed", "not needed", "n/a", "na", "unknown", "pending"}


def should_audit_source_root_status(value: str) -> bool:
    normalized = value.strip("` ").lower()
    if not normalized:
        return True
    if is_placeholder_choice(normalized):
        return False
    tokens = {token for token in re.split(r"[^a-z0-9_-]+", normalized) if token}
    return bool(tokens & {"active", "trial", "legacy"})


def audit_source_roots(project_dir: Path, child_git_roots: list[str]) -> dict[str, Any]:
    conventions = project_dir / ".agents" / "references" / "project-conventions.md"
    if not conventions.is_file():
        return {"registry_present": False, "issues": []}
    text = conventions.read_text(encoding="utf-8", errors="replace")
    rows = parse_markdown_table_rows(text, "## Source Root Registry")
    issues: list[dict[str, str]] = []
    for row in rows:
        root_id = row.get("root_id", "<unknown>")
        status = (row.get("status") or "").lower()
        vcs_root = (row.get("vcs_root") or "").strip("` ")
        source_root = (row.get("source_root") or "").strip("` ")
        if is_placeholder_choice(root_id):
            continue
        if not should_audit_source_root_status(status):
            continue
        if is_placeholder_choice(vcs_root):
            issues.append({"kind": "missing-vcs-root", "root_id": root_id})
            continue
        vcs_path = Path(vcs_root)
        if not vcs_path.is_absolute():
            vcs_path = project_dir / vcs_path
        is_git, _ = is_git_worktree(vcs_path)
        if not is_git:
            issues.append({"kind": "vcs-root-not-git-worktree", "root_id": root_id, "vcs_root": vcs_root})
        if source_root and not is_placeholder_choice(source_root):
            source_path = Path(source_root)
            if not source_path.is_absolute():
                source_path = vcs_path / source_path
            if not source_path.exists():
                issues.append({"kind": "source-root-missing", "root_id": root_id, "source_root": source_root})

    structural_section = text[text.lower().find("## structural index policy") :] if "## Structural Index policy" in text else ""
    if "enabled-fresh" in structural_section and re.search(r"待填写|unknown|<missing>", structural_section, re.IGNORECASE):
        issues.append({"kind": "enabled-fresh-with-placeholder-structural-index-metadata"})

    return {
        "registry_present": True,
        "row_count": len(rows),
        "child_git_roots": child_git_roots,
        "issues": issues,
    }


def audit_structural_index(project_dir: Path, git_roots: list[str], budget: dict[str, Any], skip_dirs: set[str]) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    for rel_root in git_roots:
        git_root = project_dir / rel_root
        code, stdout, _ = git_text(["-C", str(git_root), "status", "--short", "--", ".codegraph", "codegraph-out", "graphify-out"])
        if code == 0 and stdout:
            issues.append({"kind": "structural-index-dirty-in-source-root", "source_root": rel_root, "status": stdout.splitlines()[0]})

    local_index_dirs: list[str] = []
    for current, dirnames, _ in os.walk(project_dir):
        if not scan_budget_tick(budget):
            dirnames[:] = []
            break
        current_path = Path(current)
        dirnames[:] = [name for name in dirnames if name not in skip_dirs]
        for dirname in list(dirnames):
            if dirname not in CODEGRAPH_DIR_NAMES:
                continue
            local_index_dirs.append(rel(project_dir, current_path / dirname))
            if len(local_index_dirs) >= budget["sample_limit"]:
                dirnames[:] = []
                break
        if len(local_index_dirs) >= budget["sample_limit"]:
            break
    return {
        "local_index_dirs": sorted(set(local_index_dirs)),
        "local_index_dir_count_reported": len(set(local_index_dirs)),
        "scan_truncated": bool(budget["truncated"]),
        "issues": issues,
    }


def audit_external_hooks(codex_home: Path | None) -> dict[str, Any]:
    if codex_home is None:
        return {"checked": False, "issues": []}
    issues: list[dict[str, str]] = []
    hook_files = sorted(codex_home.glob("plugins/cache/superpowers-marketplace/superpowers/*/hooks/hooks.json"))
    claude_plugin_root = os.environ.get("CLAUDE_PLUGIN_ROOT", "")
    for hook_file in hook_files:
        text = hook_file.read_text(encoding="utf-8", errors="replace")
        if "${CLAUDE_PLUGIN_ROOT}" in text and not claude_plugin_root:
            issues.append(
                {
                    "kind": "superpowers-claude-plugin-root-unset",
                    "path": rel(codex_home, hook_file),
                    "impact": "SessionStart may expand to /hooks/run-hook.cmd and exit 127",
                }
            )
    return {"checked": True, "codex_home": codex_home.as_posix(), "issues": issues}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True, help="Target project root to audit.")
    parser.add_argument("--starter-root", help="Path to starter-pack root. Defaults to this script's parent pack.")
    parser.add_argument("--profile", action="append", default=[], help="Starter profile to include in expected file comparison. May repeat.")
    parser.add_argument("--codex-home", help="Optional Codex home for external plugin hook environment diagnostics.")
    parser.add_argument("--max-scan-dirs", type=int, default=DEFAULT_SCAN_MAX_DIRS, help="Maximum metadata directories to scan before truncating.")
    parser.add_argument("--max-scan-seconds", type=float, default=DEFAULT_SCAN_MAX_SECONDS, help="Maximum metadata scan seconds before truncating.")
    parser.add_argument("--sample-limit", type=int, default=DEFAULT_SAMPLE_LIMIT, help="Maximum sample paths per diagnostic list.")
    parser.add_argument("--ignore-dir", action="append", default=[], help="Additional directory name to skip during metadata scans. May repeat.")
    parser.add_argument("--deep", action="store_true", help="Use a larger metadata scan budget. Does not affect workflow-controlled file hash checks.")
    parser.add_argument("--strict", action="store_true", help="Return nonzero when sync drift or current-risk diagnostics are found.")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    return parser.parse_args(argv)


def warning_groups_for(report_parts: dict[str, Any], errors: list[str]) -> dict[str, list[str]]:
    sync_drift = report_parts["sync_drift"]
    referenced_runs = report_parts["referenced_runs"]
    source_roots = report_parts["source_roots"]
    structural_index = report_parts["structural_index"]
    external_hooks = report_parts["external_hooks"]
    groups = {
        "actionable_now": [],
        "legacy_debt": [],
        "environment_noise": [],
        "protected_project_drift": [],
        "trial_feature_noise": [],
    }
    groups["protected_project_drift"].extend(sync_drift.get("protected_project_file_drift", []))
    if referenced_runs.get("referenced_runs_missing_manifest"):
        groups["legacy_debt"].append(f"referenced runs missing manifest: {len(referenced_runs['referenced_runs_missing_manifest'])}")
    hygiene = report_parts.get("archive_and_run_hygiene", {})
    if hygiene.get("archives_missing_summary_count"):
        groups["legacy_debt"].append(f"archives missing summary: {hygiene['archives_missing_summary_count']}")
    if hygiene.get("runs_missing_manifest_count"):
        groups["legacy_debt"].append(f"runs missing manifest: {hygiene['runs_missing_manifest_count']}")
    if source_roots.get("issues"):
        groups["trial_feature_noise"].append(f"source root registry issues: {len(source_roots['issues'])}")
    if structural_index.get("issues") or structural_index.get("scan_truncated"):
        groups["trial_feature_noise"].append(f"structural index issues: {len(structural_index.get('issues', []))}; truncated={structural_index.get('scan_truncated', False)}")
    if external_hooks.get("issues"):
        groups["environment_noise"].append(f"external hook environment issues: {len(external_hooks['issues'])}")
    if errors:
        groups["actionable_now"].extend(errors)
    return groups


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    script_dir = Path(__file__).resolve().parent
    starter_root = Path(args.starter_root).resolve() if args.starter_root else script_dir.parent.resolve()
    project_dir = Path(args.project_dir).resolve()
    profiles = args.profile or ["base"]
    errors: list[str] = []
    warnings: list[str] = []
    max_dirs = 100000 if args.deep else args.max_scan_dirs
    max_seconds = 60.0 if args.deep else args.max_scan_seconds
    sample_limit = max(1, args.sample_limit)
    skip_dirs = set(LOCAL_INDEX_SCAN_SKIP_DIRS) | set(args.ignore_dir)
    scan_budget = new_scan_budget(max_dirs, max_seconds, sample_limit)

    project_is_git, git_root = is_git_worktree(project_dir)
    child_git_roots = find_child_git_roots(project_dir, budget=scan_budget, skip_dirs=skip_dirs | {".agent-state", ".agents"})
    structural_git_roots = (["."] if project_is_git else []) + child_git_roots
    sync_drift = audit_sync_drift(project_dir, starter_root, profiles, errors)
    hooks = audit_hooks(project_dir, project_is_git, profiles, errors)
    hygiene = count_archive_and_run_hygiene(project_dir, sample_limit=sample_limit)
    referenced_runs = audit_referenced_runs(project_dir)
    source_roots = audit_source_roots(project_dir, child_git_roots)
    structural_index = audit_structural_index(project_dir, structural_git_roots, scan_budget, skip_dirs)
    codex_home = Path(args.codex_home).resolve() if args.codex_home else None
    external_hooks = audit_external_hooks(codex_home)

    if sync_drift["missing_expected_files"]:
        errors.append(f"missing expected workflow files: {len(sync_drift['missing_expected_files'])}")
    if sync_drift["changed_workflow_files"]:
        errors.append(f"workflow-controlled files differ: {len(sync_drift['changed_workflow_files'])}")
    if hooks["issues"]:
        errors.append(f"hook issues: {len(hooks['issues'])}")
    if referenced_runs["referenced_runs_missing_manifest"]:
        warnings.append(f"referenced runs missing manifest: {len(referenced_runs['referenced_runs_missing_manifest'])}")
    if source_roots.get("issues"):
        warnings.append(f"source root registry issues: {len(source_roots['issues'])}")
    if structural_index.get("issues"):
        warnings.append(f"structural index issues: {len(structural_index['issues'])}")
    if external_hooks.get("issues"):
        errors.append(f"external hook environment issues: {len(external_hooks['issues'])}")
    if scan_budget.get("truncated"):
        warnings.append(f"metadata scan truncated: {scan_budget['truncated_reason']}")

    status = "fail" if errors else "warn" if warnings else "pass"
    report_parts = {
        "sync_drift": sync_drift,
        "archive_and_run_hygiene": hygiene,
        "referenced_runs": referenced_runs,
        "source_roots": source_roots,
        "structural_index": structural_index,
        "external_hooks": external_hooks,
    }
    warning_groups = warning_groups_for(report_parts, errors)
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "workflow-sync-audit",
        "report_only": True,
        "runner": False,
        "state_source": False,
        "writes_default": False,
        "project": {
            "path": project_dir.as_posix(),
            "is_git_worktree": project_is_git,
            "git_root": git_root,
            "child_git_roots": child_git_roots,
        },
        "starter": {
            "path": starter_root.as_posix(),
            "profiles": profiles,
        },
        "sync_drift": sync_drift,
        "hooks": hooks,
        "archive_and_run_hygiene": hygiene,
        "referenced_runs": referenced_runs,
        "source_roots": source_roots,
        "structural_index": structural_index,
        "external_hooks": external_hooks,
        "scan_budget": public_scan_budget(scan_budget),
        "warning_groups": warning_groups,
        "errors": errors,
        "warnings": warnings,
        "status": status,
    }


def print_text(report: dict[str, Any]) -> None:
    print(f"status: {report['status']}")
    print(f"project: {report['project']['path']}")
    print(f"git_root: {report['project']['git_root'] or 'NOT_GIT'}")
    print(f"missing_expected_files: {len(report['sync_drift']['missing_expected_files'])}")
    print(f"changed_workflow_files: {len(report['sync_drift']['changed_workflow_files'])}")
    print(f"protected_project_file_drift: {len(report['sync_drift']['protected_project_file_drift'])}")
    print(f"hook_issues: {len(report['hooks']['issues'])}")
    print(f"referenced_runs_missing_manifest: {len(report['referenced_runs']['referenced_runs_missing_manifest'])}")
    for item in report["errors"][:20]:
        print(f"error: {item}")
    for item in report["warnings"][:20]:
        print(f"warning: {item}")


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    report = build_report(args)
    if args.format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    else:
        print_text(report)
    if args.strict and report["status"] == "fail":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
