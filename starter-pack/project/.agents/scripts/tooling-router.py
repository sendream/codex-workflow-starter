#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


PLACEHOLDERS = ("待填写", "TODO", "TBD", "optional /", "disabled / trial / available / required")
RISK_TIERS = ("low", "standard", "high", "release")
RUNNABLE_STATUS = {"available", "required"}
TRIAL_STATUS = {"trial"}

TOOL_NAME_TO_CLASS = {
    "ast-grep": "semantic-search",
    "sg": "semantic-search",
    "gitleaks": "secret-scan",
    "semgrep": "sast",
    "codeql": "sast",
    "dependency-check": "dependency-scan",
    "owasp dependency-check": "dependency-scan",
    "openrewrite": "modernization",
    "rewrite": "modernization",
    "repomix": "context-pack",
    "pre-commit": "git-hooks",
    "lefthook": "git-hooks",
    "renovate": "dependency-update",
}

INFER_RULES = (
    (
        "secret-scan",
        ("密钥", "secret", "credential", "token", "api key", "配置", "部署", "env", "ci"),
    ),
    (
        "sast",
        ("权限", "认证", "安全", "输入", "sql", "命令", "文件上传", "auth", "permission", "upload", "xss", "csrf"),
    ),
    (
        "dependency-scan",
        ("依赖", "dependency", "package", "npm", "maven", "gradle", "pip", "升级"),
    ),
    (
        "semantic-search",
        ("跨模块", "跨层", "重构", "批量", "影响面", "refactor", "migration", "rewrite"),
    ),
    (
        "modernization",
        ("java", "spring", "openrewrite", "现代化", "框架迁移"),
    ),
    (
        "context-pack",
        ("大范围", "全仓", "上下文", "handoff", "context", "repomix"),
    ),
)


@dataclass
class ToolEntry:
    tool_class: str
    tool: str
    status: str
    trigger: str
    command: str
    blocking_policy: str
    owner: str
    notes: str


@dataclass
class SelectedTool:
    tool_class: str
    tool: str
    status: str
    blocking_policy: str
    command: str
    action: str
    reason: str


@dataclass
class RunResult:
    tool_class: str
    tool: str
    blocking_policy: str
    status: str
    returncode: int
    stdout: str
    stderr: str


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def section(text: str, title: str) -> str:
    pattern = re.compile(
        rf"^## {re.escape(title)}\s*$([\s\S]*?)(?=^## |\Z)",
        re.MULTILINE,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def has_placeholder(value: str) -> bool:
    compact = value.strip()
    if not compact:
        return True
    return any(marker.lower() in compact.lower() for marker in PLACEHOLDERS)


def normalize_token(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


def normalize_status(value: str) -> str:
    token = normalize_token(value)
    if "/" in token or has_placeholder(token):
        return "disabled"
    return token


def normalize_policy(value: str) -> str:
    token = normalize_token(value)
    if "/" in token or has_placeholder(token):
        return "none"
    if token in {"block", "warn", "none"}:
        return token
    if "block" in token:
        return "block"
    if "warn" in token:
        return "warn"
    return "none"


def parse_markdown_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    tables: list[tuple[list[str], list[list[str]]]] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line.startswith("|"):
            index += 1
            continue

        table_lines: list[str] = []
        while index < len(lines) and lines[index].strip().startswith("|"):
            table_lines.append(lines[index].strip())
            index += 1

        if len(table_lines) < 2:
            continue

        header = split_table_row(table_lines[0])
        separator = split_table_row(table_lines[1])
        if not all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in separator):
            continue

        rows = [split_table_row(row) for row in table_lines[2:]]
        tables.append((header, rows))
    return tables


def split_table_row(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def parse_risk_tier(task_plan: str) -> str:
    risk = section(task_plan, "Risk Tier")
    for line in risk.splitlines():
        normalized = normalize_token(line)
        for tier in RISK_TIERS:
            if re.search(rf"\b{tier}\b", normalized):
                return tier
    for tier in RISK_TIERS:
        if re.search(rf"\b{tier}\b", normalize_token(task_plan)):
            return tier
    return "standard"


def parse_verification_matrix(task_plan: str) -> list[dict[str, str]]:
    matrix = section(task_plan, "Verification Matrix")
    rows_out: list[dict[str, str]] = []
    for header, rows in parse_markdown_tables(matrix):
        keys = [normalize_token(cell) for cell in header]
        if not any("tool" in key or "工具" in key for key in keys):
            continue
        for row in rows:
            values = row + [""] * (len(keys) - len(row))
            rows_out.append({keys[index]: values[index] for index in range(len(keys))})
    return rows_out


def parse_tool_registry(tooling_map: str) -> list[ToolEntry]:
    entries: list[ToolEntry] = []
    for header, rows in parse_markdown_tables(tooling_map):
        keys = [normalize_token(cell) for cell in header]
        if "tool class" not in keys or "tool" not in keys:
            continue

        def cell(row: list[str], name: str) -> str:
            if name not in keys:
                return ""
            idx = keys.index(name)
            return row[idx] if idx < len(row) else ""

        for row in rows:
            if not row or all(not cell.strip() for cell in row):
                continue
            entries.append(
                ToolEntry(
                    tool_class=normalize_token(cell(row, "tool class")),
                    tool=cell(row, "tool").strip(),
                    status=normalize_status(cell(row, "status")),
                    trigger=cell(row, "trigger").strip(),
                    command=cell(row, "command").strip(),
                    blocking_policy=normalize_policy(cell(row, "blocking policy")),
                    owner=cell(row, "owner").strip(),
                    notes=cell(row, "notes").strip(),
                )
            )
    return entries


def split_tooling_cell(value: str) -> set[str]:
    normalized = normalize_token(value)
    if not normalized or normalized in {"none", "无", "n/a", "-"}:
        return set()
    parts = re.split(r"[,，/、;；\n]+", normalized)
    classes: set[str] = set()
    for raw in parts:
        token = raw.strip(" `")
        if not token or token in {"none", "无", "待填写"}:
            continue
        classes.add(TOOL_NAME_TO_CLASS.get(token, token))
    return classes


def infer_tool_classes(rows: list[dict[str, str]], risk_tier: str) -> set[str]:
    if risk_tier not in {"high", "release"}:
        return set()

    combined = " ".join(" ".join(row.values()) for row in rows).lower()
    classes: set[str] = set()
    for tool_class, keywords in INFER_RULES:
        if any(keyword.lower() in combined for keyword in keywords):
            classes.add(tool_class)
    if risk_tier == "release":
        classes.update({"secret-scan", "dependency-scan"})
    return classes


def required_tool_classes(rows: list[dict[str, str]], risk_tier: str) -> set[str]:
    classes: set[str] = set()
    for row in rows:
        for key, value in row.items():
            if "tool" in key or "工具" in key:
                classes.update(split_tooling_cell(value))
    classes.update(infer_tool_classes(rows, risk_tier))
    return {item for item in classes if item and item != "none"}


def command_ready(command: str) -> bool:
    return not has_placeholder(command)


def select_tools(entries: list[ToolEntry], needed_classes: set[str], include_trial: bool) -> list[SelectedTool]:
    selected: list[SelectedTool] = []
    for entry in entries:
        if entry.tool_class not in needed_classes:
            continue
        if entry.status in RUNNABLE_STATUS:
            if command_ready(entry.command):
                action = "run"
                reason = "matched-required-class"
            else:
                action = "configure"
                reason = "command-not-configured"
        elif entry.status in TRIAL_STATUS and include_trial:
            if command_ready(entry.command):
                action = "run"
                reason = "matched-trial-class"
            else:
                action = "configure"
                reason = "command-not-configured"
        elif entry.status in TRIAL_STATUS:
            action = "skip"
            reason = "trial-not-included"
        else:
            action = "skip"
            reason = f"status-{entry.status}"
        selected.append(
            SelectedTool(
                tool_class=entry.tool_class,
                tool=entry.tool,
                status=entry.status,
                blocking_policy=entry.blocking_policy,
                command=entry.command,
                action=action,
                reason=reason,
            )
        )
    return selected


def validate_entries(entries: list[ToolEntry]) -> list[str]:
    issues: list[str] = []
    for entry in entries:
        must_be_ready = entry.status == "required" or entry.blocking_policy == "block"
        if not must_be_ready:
            continue
        label = f"{entry.tool_class}/{entry.tool}"
        if has_placeholder(entry.owner):
            issues.append(f"{label}: owner is required for required/block tools")
        if not command_ready(entry.command):
            issues.append(f"{label}: command is required for required/block tools")
        if entry.blocking_policy == "block" and entry.status not in RUNNABLE_STATUS:
            issues.append(f"{label}: block tools must be available or required")
    return issues


def run_selected(root: Path, selected: list[SelectedTool], timeout: int) -> tuple[list[RunResult], int]:
    results: list[RunResult] = []
    exit_code = 0
    for item in selected:
        if item.action != "run":
            continue
        try:
            completed = subprocess.run(
                item.command,
                cwd=root,
                shell=True,
                text=True,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
            stdout = completed.stdout.strip()
            stderr = completed.stderr.strip()
            returncode = completed.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or "").strip() if isinstance(exc.stdout, str) else ""
            stderr = (exc.stderr or "").strip() if isinstance(exc.stderr, str) else ""
            returncode = 124

        status = "passed" if returncode == 0 else "failed"
        if returncode != 0 and item.blocking_policy == "block":
            exit_code = 2
        results.append(
            RunResult(
                tool_class=item.tool_class,
                tool=item.tool,
                blocking_policy=item.blocking_policy,
                status=status,
                returncode=returncode,
                stdout=stdout[:4000],
                stderr=stderr[:4000],
            )
        )
    return results, exit_code


def build_payload(root: Path, include_trial: bool) -> dict[str, Any]:
    task_plan = read_text(root / "task_plan.md")
    tooling_map = read_text(root / ".agents" / "references" / "tooling-map.md")
    risk_tier = parse_risk_tier(task_plan)
    matrix_rows = parse_verification_matrix(task_plan)
    needed_classes = required_tool_classes(matrix_rows, risk_tier)
    entries = parse_tool_registry(tooling_map)
    selected = select_tools(entries, needed_classes, include_trial)
    validation_issues = validate_entries(entries)
    return {
        "risk_tier": risk_tier,
        "needed_classes": sorted(needed_classes),
        "selected": [asdict(item) for item in selected],
        "validation_issues": validation_issues,
    }


def emit(payload: dict[str, Any], output_format: str) -> None:
    if output_format == "json":
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return

    print(f"Risk Tier: {payload.get('risk_tier', 'unknown')}")
    print("Needed classes: " + ", ".join(payload.get("needed_classes", [])))
    if payload.get("validation_issues"):
        print("Validation issues:")
        for issue in payload["validation_issues"]:
            print(f"- {issue}")
    if payload.get("selected"):
        print("Selected tools:")
        for item in payload["selected"]:
            print(
                f"- {item['tool_class']} / {item['tool']}: "
                f"{item['action']} ({item['blocking_policy']}, {item['reason']})"
            )
    if payload.get("results"):
        print("Run results:")
        for item in payload["results"]:
            print(f"- {item['tool']}: {item['status']} ({item['returncode']})")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Route project tooling checks from task_plan.md and tooling-map.md.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--mode", choices=("plan", "run", "validate"), default="plan")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--include-trial", action="store_true", help="Allow trial tools to run when selected.")
    parser.add_argument("--timeout", type=int, default=120, help="Per-tool timeout in seconds.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    payload = build_payload(root, include_trial=args.include_trial)

    if args.mode == "validate":
        payload["exit_code"] = 2 if payload["validation_issues"] else 0
        emit(payload, args.format)
        return int(payload["exit_code"])

    if args.mode == "run":
        selected = [
            SelectedTool(
                tool_class=item["tool_class"],
                tool=item["tool"],
                status=item["status"],
                blocking_policy=item["blocking_policy"],
                command=item["command"],
                action=item["action"],
                reason=item["reason"],
            )
            for item in payload["selected"]
        ]
        results, exit_code = run_selected(root, selected, args.timeout)
        payload["results"] = [asdict(item) for item in results]
        payload["exit_code"] = exit_code
        emit(payload, args.format)
        return exit_code

    payload["exit_code"] = 0
    emit(payload, args.format)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
