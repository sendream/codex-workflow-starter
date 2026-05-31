#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


STALE_PLAN_PATTERNS = [
    r"\bdo not start coding\b",
    r"\bdo not implement\b",
    r"\bread-only\s*/\s*no-code\b",
    r"\bread-only\s+task\b",
    r"\bno-code\s+task\b",
    r"\bhealth-check scaffold\b",
    r"不开始编码",
    r"不启动编码",
    r"只读任务",
    r"不改代码",
    r"健康检查",
]

IMPLEMENTATION_PROGRESS_PATTERNS = [
    r"\bimplemented\b",
    r"\bbackend\b",
    r"\bfrontend\b",
    r"\bapi\b",
    r"\bmigration\b",
    r"\bpytest\b",
    r"\btests?\b",
    r"\bsmoke\b",
    r"已实现",
    r"后端",
    r"前端",
    r"测试",
    r"迁移",
]

SCRIPT_DIR = Path(__file__).resolve().parent


ACTIVE_TASK_PATTERNS = [
    re.compile(r"(?:Active task id|Current task|Current active task)\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"(?:当前 active task|当前任务)\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
]


def is_template_path(path: Path) -> bool:
    return ".agents/templates" in path.as_posix()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_section(markdown_text: str, heading: str) -> list[str]:
    lines = markdown_text.splitlines()
    in_section = False
    section: list[str] = []
    for line in lines:
        if line.strip() == heading:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section:
            section.append(line)
    return section


def section_text(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading))


def risk_tier(task_plan_text: str) -> str:
    risk_section = section_text(task_plan_text, "## Risk Tier").lower()
    tier_match = re.search(r"(?:^|\n)\s*-\s*tier\s*[:：]\s*`?([a-z-]+)`?", risk_section)
    if tier_match:
        tier = tier_match.group(1)
        if tier in {"low", "standard", "high", "release"}:
            return tier
    if "release" in risk_section:
        return "release"
    if "high" in risk_section:
        return "high"
    if "standard" in risk_section:
        return "standard"
    if "low" in risk_section:
        return "low"
    return "unknown"


def run_validator(command: list[str], cwd: Path) -> dict[str, Any]:
    result = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    payload: dict[str, Any] | None = None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        payload = None
    return {
        "command": command,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "json": payload,
    }


def contains_any(text: str, patterns: list[str]) -> list[str]:
    hits: list[str] = []
    for pattern in patterns:
        if re.search(pattern, text, flags=re.IGNORECASE):
            hits.append(pattern)
    return hits


def extract_active_task_id(markdown_text: str, source_name: str) -> str | None:
    for pattern in ACTIVE_TASK_PATTERNS:
        match = pattern.search(markdown_text)
        if match:
            value = match.group(1).strip()
            lowered = value.lower()
            if value and lowered not in {"optional", "待填写", "none", "not-needed"} and "待填写" not in lowered and "optional /" not in lowered:
                return value

    active_section = section_text(markdown_text, "## Active Task")
    if active_section:
        match = re.search(r"^\s*-\s*`([^`]+)`", active_section, flags=re.MULTILINE)
        if match:
            return match.group(1).strip()

    if source_name == "findings":
        reboot_section = section_text(markdown_text, "## Reboot Facts")
        match = re.search(r"active task[：:]\s*`([^`]+)`|当前 active task[：:]\s*`([^`]+)`", reboot_section, flags=re.IGNORECASE)
        if match:
            return (match.group(1) or match.group(2)).strip()
    return None


def validate_active_task_ids(task_plan_text: str, progress_text: str, findings_text: str | None, strict_required: bool) -> dict[str, Any]:
    ids = {
        "task_plan": extract_active_task_id(task_plan_text, "task_plan"),
        "progress": extract_active_task_id(progress_text, "progress"),
    }
    if findings_text is not None:
        ids["findings"] = extract_active_task_id(findings_text, "findings")

    present = {name: value for name, value in ids.items() if value}
    missing = [name for name, value in ids.items() if not value]
    unique = sorted(set(present.values()))
    errors: list[str] = []
    if strict_required and missing:
        errors.append("active task id is missing from: " + ", ".join(missing))
    if len(unique) > 1:
        errors.append("active task id mismatch across three files: " + ", ".join(f"{name}={value}" for name, value in present.items()))
    return {
        "ids": ids,
        "missing": missing,
        "unique": unique,
        "status": "pass" if not errors else "fail",
        "errors": errors,
    }


def validate(root: Path, task_plan_path: Path, progress_path: Path, findings_path: Path | None = None, check_template: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}

    if is_template_path(task_plan_path) and not check_template:
        return {
            "status": "skipped",
            "errors": [],
            "warnings": ["template path detected; pass --check-template to validate template placeholders intentionally"],
            "risk_tier": "unknown",
            "checks": {},
        }

    if not task_plan_path.is_file():
        return {"status": "fail", "errors": [f"task plan file not found: {task_plan_path}"], "warnings": [], "checks": {}}
    if not progress_path.is_file():
        return {"status": "fail", "errors": [f"progress file not found: {progress_path}"], "warnings": [], "checks": {}}

    task_plan_text = read_text(task_plan_path)
    progress_text = read_text(progress_path)
    findings_text: str | None = None
    if findings_path is not None and findings_path.is_file():
        findings_text = read_text(findings_path)
    tier = risk_tier(task_plan_text)
    strict_required = tier in {"high", "release"}

    scripts_dir = root / ".agents" / "scripts"
    # Normal project runs use root/.agents/scripts. Starter-pack maintenance can
    # invoke this script against root-level task files before those scripts exist
    # at the repository root, so fall back to the script's own directory.
    if not (scripts_dir / "validate-traceability.py").is_file() and (SCRIPT_DIR / "validate-traceability.py").is_file():
        scripts_dir = SCRIPT_DIR
    validators = {
        "traceability": [
            sys.executable,
            str(scripts_dir / "validate-traceability.py"),
            "--root",
            str(root),
            "--task-plan",
            str(task_plan_path),
            "--progress",
            str(progress_path),
            "--strict-trigger",
            "--format",
            "json",
        ],
        "evidence_waivers": [
            sys.executable,
            str(scripts_dir / "validate-evidence-waivers.py"),
            "--root",
            str(root),
            "--task-plan",
            str(task_plan_path),
            "--progress",
            str(progress_path),
            "--strict-trigger",
            "--format",
            "json",
        ],
        "reviewer_assessment": [
            sys.executable,
            str(scripts_dir / "validate-reviewer-assessment.py"),
            "--root",
            str(root),
            "--task-plan",
            str(task_plan_path),
            "--progress",
            str(progress_path),
            "--strict-trigger",
            "--format",
            "json",
        ],
        "review_authorization": [
            sys.executable,
            str(scripts_dir / "validate-review-authorization.py"),
            "--root",
            str(root),
            "--task-plan",
            str(task_plan_path),
            "--progress",
            str(progress_path),
            "--strict-trigger",
            "--format",
            "json",
        ],
    }

    if strict_required:
        active_task_check = validate_active_task_ids(task_plan_text, progress_text, findings_text, strict_required)
        checks["active_task_id"] = active_task_check
        errors.extend(active_task_check["errors"])
        for name, command in validators.items():
            if not Path(command[1]).is_file():
                errors.append(f"{name} validator is missing: {command[1]}")
                continue
            result = run_validator(command, root)
            checks[name] = {
                "status": "pass" if result["returncode"] == 0 else "fail",
                "returncode": result["returncode"],
                "details": result["json"] if result["json"] is not None else result["stdout"].strip(),
            }
            if result["returncode"] != 0:
                errors.append(f"{name} validator failed; active high/release task needs migration or explicit waiver")
    else:
        warnings.append("risk tier is not high/release; strict active-task migration checks are not required")

    stale_hits = contains_any(task_plan_text, STALE_PLAN_PATTERNS)
    implementation_hits = contains_any(progress_text, IMPLEMENTATION_PROGRESS_PATTERNS)
    checks["phase_drift"] = {
        "stale_plan_patterns": stale_hits,
        "implementation_progress_patterns": implementation_hits[:8],
    }
    if stale_hits and implementation_hits:
        errors.append(
            "possible phase drift: task_plan still contains read-only/no-code constraints while progress shows implementation or tests"
        )

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "risk_tier": tier,
        "strict_required": strict_required,
        "checks": checks,
    }


def emit_text(payload: dict[str, Any]) -> None:
    print(f"status: {payload['status']}")
    print(f"risk_tier: {payload.get('risk_tier', 'unknown')}")
    print(f"strict_required: {str(payload.get('strict_required', False)).lower()}")
    if payload.get("warnings"):
        print("warnings:")
        for warning in payload["warnings"]:
            print(f"- {warning}")
    if payload.get("errors"):
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
    checks = payload.get("checks") or {}
    if checks:
        print("checks:")
        for name, check in checks.items():
            if isinstance(check, dict) and "status" in check:
                print(f"- {name}: {check['status']}")
            else:
                print(f"- {name}: recorded")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate that active task files were migrated after workflow gate updates.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--task-plan", default="task_plan.md", help="Task plan markdown file.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--findings", default="findings.md", help="Findings markdown file used for active task id consistency.")
    parser.add_argument("--check-template", action="store_true", help="Validate raw templates intentionally.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    task_plan_path = Path(args.task_plan)
    if not task_plan_path.is_absolute():
        task_plan_path = root / task_plan_path
    progress_path = Path(args.progress)
    if not progress_path.is_absolute():
        progress_path = root / progress_path
    findings_path = Path(args.findings) if args.findings else None
    if findings_path is not None and not findings_path.is_absolute():
        findings_path = root / findings_path

    payload = validate(root, task_plan_path, progress_path, findings_path=findings_path, check_template=args.check_template)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        emit_text(payload)
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
