#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from markdown_document import without_fenced_blocks


ACTIVE_TASK_PATTERNS = (
    re.compile(r"(?:Active task id|Current task|Current active task)\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"(?:当前 active task|当前任务)\s*[:：]\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
)
STALE_PRE_COMMIT_PATTERNS = (
    re.compile(r"未提交"),
    re.compile(r"尚未提交"),
    re.compile(r"等待提交"),
    re.compile(r"待提交"),
    re.compile(r"(?:下一步|Next Action|next action|待|等待|如用户|if user asks).{0,80}(?:提交|推送|commit|push)", re.IGNORECASE),
    re.compile(r"等待用户确认是否提交"),
    re.compile(r"等待用户(?:决定|确认)?.{0,40}(?:提交|推送)"),
    re.compile(r"如用户(?:要求|决定)?.{0,40}(?:提交|推送)"),
    re.compile(r"\bawaiting[-_ ]commit(?:[-_ ]decision)?\b", re.IGNORECASE),
    re.compile(r"\bnot committed\b", re.IGNORECASE),
    re.compile(r"\buncommitted\b", re.IGNORECASE),
    re.compile(r"\bwaiting for commit\b", re.IGNORECASE),
    re.compile(r"\bwaiting for user.{0,30}commit decision\b", re.IGNORECASE),
    re.compile(r"\bcommit and push\b", re.IGNORECASE),
    re.compile(r"\bcommit\s*/\s*push if user asks\b", re.IGNORECASE),
    re.compile(r"\bstaged only\b", re.IGNORECASE),
    re.compile(r"\bstaged push\b", re.IGNORECASE),
)
NON_STALE_CLOSEOUT_LINE_PATTERNS = (
    re.compile(r"^\s*(?:[-*]\s*)?(?:(?:下一步|Next Action|next action)[：:]\s*)?(?:已提交(?:并推送)?|已推送|提交(?:并推送)?完成|推送完成)[：:；;，,。\.\s]*(?:HEAD|origin|upstream|no uncommitted changes remain|工作区(?:干净|clean))?[：:；;，,。\.\s]*$", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*]\s*)?(?:(?:下一步|Next Action|next action)[：:]\s*)?已提交并推送[：:；;，,。\.\s]*no uncommitted changes remain[：:；;，,。\.\s]*$", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*]\s*)?(?:(?:下一步|Next Action|next action)[：:]\s*)?(?:无需提交|不需要提交|禁止提交)[：:；;，,。\.\s]*$", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*]\s*)?(?:(?:下一步|Next Action|next action)[：:]\s*)?(?:no commit decision needed|not awaiting commit(?: decision)?|no uncommitted(?: changes)?(?: remain| remains)?|nothing to commit)(?:[.;]\s*(?:HEAD|upstream|origin|is synchronized|no uncommitted changes remain|clean).*)?[.;\s]*$", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*]\s*)?(?:(?:下一步|Next Action|next action)[：:]\s*)?pre-commit phase;\s*no commit/push claim[.;\s]*$", re.IGNORECASE),
)
SUBMITTED_LIFECYCLE_STATES = {"submitted", "archived", "completed-and-submitted"}
STATUS_SECTION_HEADINGS = {
    "task_plan.md": {
        "## Active Task Snapshot",
        "## Evidence Required Before Done",
        "## Next Action",
    },
    "progress.md": {
        "## Current Status",
        "## Summary",
        "## Workflow Trace",
        "## Validation",
        "## Handoff",
        "## Ship Check",
    },
    "findings.md": {
        "## Active Task",
        "## Reboot Facts",
    },
}


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def clean(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def read_optional(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def extract_active_task_id(*texts: str) -> str | None:
    for text in texts:
        text = without_fenced_blocks(text)
        for pattern in ACTIVE_TASK_PATTERNS:
            match = pattern.search(text)
            if match:
                value = clean(match.group(1))
                if value and value.lower() not in {"none", "not-needed", "待填写"} and "待填写" not in value:
                    return value
    return None


def status_lines(filename: str, text: str) -> list[tuple[int, str]]:
    headings = STATUS_SECTION_HEADINGS.get(Path(filename).name, set())
    if not headings:
        return []
    text = without_fenced_blocks(text)
    current_heading = ""
    selected: list[tuple[int, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            current_heading = line.strip()
        if current_heading in headings:
            selected.append((line_no, line))
    return selected


def stale_pre_commit_hits(named_texts: dict[str, str]) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    for name, text in named_texts.items():
        for line_no, line in status_lines(name, text):
            if "post_commit_closeout" in line and re.search(r"\bnot[-_ ]needed\b", line, flags=re.IGNORECASE):
                continue
            if any(pattern.fullmatch(line.strip()) for pattern in NON_STALE_CLOSEOUT_LINE_PATTERNS):
                continue
            for pattern in STALE_PRE_COMMIT_PATTERNS:
                if pattern.search(line):
                    hits.append(
                        {
                            "file": name,
                            "line": str(line_no),
                            "pattern": pattern.pattern,
                            "line_sha256": hashlib.sha256(line.strip().encode("utf-8")).hexdigest(),
                        }
                    )
                    break
    return hits


def extract_lifecycle_state(progress_text: str) -> str:
    progress_text = without_fenced_blocks(progress_text)
    patterns = (
        re.compile(r"^\s*-\s*Lifecycle state\s*:\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE),
        re.compile(r"^\s*\|\s*Lifecycle state\s*\|\s*`?([^|`]+?)`?\s*\|\s*$", re.IGNORECASE | re.MULTILINE),
    )
    for pattern in patterns:
        match = pattern.search(progress_text)
        if match:
            return clean(match.group(1)).lower()
    return ""


def git_facts(root: Path) -> dict[str, Any]:
    facts: dict[str, Any] = {
        "inside_work_tree": False,
        "head": None,
        "upstream": None,
        "ahead": None,
        "behind": None,
        "staged_count": 0,
        "dirty_count": 0,
        "untracked_count": 0,
    }
    inside = run_git(root, ["rev-parse", "--is-inside-work-tree"])
    facts["inside_work_tree"] = inside.returncode == 0 and inside.stdout.strip() == "true"
    if not facts["inside_work_tree"]:
        return facts

    head = run_git(root, ["rev-parse", "--verify", "HEAD"])
    if head.returncode == 0:
        facts["head"] = head.stdout.strip()

    upstream = run_git(root, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"])
    if upstream.returncode == 0:
        facts["upstream"] = upstream.stdout.strip()
        counts = run_git(root, ["rev-list", "--left-right", "--count", "HEAD...@{u}"])
        if counts.returncode == 0:
            parts = counts.stdout.strip().split()
            if len(parts) == 2:
                facts["ahead"] = int(parts[0])
                facts["behind"] = int(parts[1])

    staged = run_git(root, ["diff", "--cached", "--name-only"])
    if staged.returncode == 0:
        facts["staged_count"] = len([line for line in staged.stdout.splitlines() if line.strip()])
    status = run_git(root, ["status", "--short", "--untracked-files=all"])
    if status.returncode == 0:
        status_lines = [line for line in status.stdout.splitlines() if line.strip() and not line.startswith("##")]
        facts["dirty_count"] = len(status_lines)
        facts["untracked_count"] = len([line for line in status_lines if line.startswith("??")])
    return facts


def matching_archives(root: Path, active_task_id: str | None) -> list[str]:
    if not active_task_id:
        return []
    tasks_dir = root / ".agents" / "tasks"
    if not tasks_dir.is_dir():
        return []
    matches = []
    for path in sorted(tasks_dir.iterdir()):
        if path.is_dir() and active_task_id in path.name:
            matches.append(str(path.relative_to(root)))
    return matches


def root_files_not_at_head(root: Path, paths: list[Path]) -> list[str]:
    drifted: list[str] = []
    for path in paths:
        try:
            relative = path.resolve().relative_to(root).as_posix()
        except ValueError:
            drifted.append(str(path))
            continue
        tracked = run_git(root, ["ls-files", "--error-unmatch", "--", relative])
        if tracked.returncode != 0:
            drifted.append(relative)
            continue
        compared = run_git(root, ["diff", "--quiet", "HEAD", "--", relative])
        if compared.returncode != 0:
            drifted.append(relative)
    return drifted


def validate(
    root: Path,
    task_plan_path: Path,
    progress_path: Path,
    findings_path: Path | None,
    require_upstream_synced: bool,
    require_archive: bool,
    require_clean_index: bool,
    require_submitted_lifecycle: bool,
    require_root_files_at_head: bool,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    task_plan_text = read_optional(task_plan_path)
    progress_text = read_optional(progress_path)
    findings_text = read_optional(findings_path) if findings_path else ""
    active_task_id = extract_active_task_id(task_plan_text, progress_text, findings_text)
    facts = git_facts(root)
    lifecycle_state = extract_lifecycle_state(progress_text)

    if not facts["inside_work_tree"]:
        return {
            "status": "skipped",
            "reason": "not inside a git worktree; post-commit closeout is not applicable",
            "errors": [],
            "warnings": [],
            "git": facts,
            "active_task_id": active_task_id,
        }

    if not facts["head"]:
        errors.append("post-commit closeout requires a HEAD commit")

    stale_hits = stale_pre_commit_hits(
        {
            str(task_plan_path.relative_to(root) if task_plan_path.is_absolute() and task_plan_path.is_relative_to(root) else task_plan_path): task_plan_text,
            str(progress_path.relative_to(root) if progress_path.is_absolute() and progress_path.is_relative_to(root) else progress_path): progress_text,
            str(findings_path.relative_to(root) if findings_path and findings_path.is_absolute() and findings_path.is_relative_to(root) else findings_path or "findings.md"): findings_text,
        }
    )
    if facts["head"] and stale_hits:
        errors.append("stale pre-commit status remains after HEAD commit; update/close/archive root three files before handoff")

    if require_submitted_lifecycle and lifecycle_state not in SUBMITTED_LIFECYCLE_STATES:
        errors.append(
            "source closeout requires submitted lifecycle after HEAD commit; "
            f"found {lifecycle_state or '<missing>'}"
        )

    if require_upstream_synced:
        if not facts["upstream"]:
            errors.append("--require-upstream-synced requires an upstream branch")
        elif facts["ahead"] != 0 or facts["behind"] != 0:
            errors.append(f"HEAD is not synchronized with upstream: ahead={facts['ahead']} behind={facts['behind']}")

    if require_clean_index and facts["staged_count"]:
        errors.append("post-commit closeout requires an empty staged index")

    root_file_drift = root_files_not_at_head(
        root,
        [path for path in (task_plan_path, progress_path, findings_path) if path is not None],
    ) if require_root_files_at_head and facts["head"] else []
    if root_file_drift:
        errors.append(
            "source closeout requires root task files to match HEAD; drifted or untracked: "
            + ", ".join(root_file_drift)
        )

    archives = matching_archives(root, active_task_id)
    if require_archive and not archives:
        errors.append(f"--require-archive found no .agents/tasks archive matching active task id {active_task_id or '<missing>'}")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "active_task_id": active_task_id,
        "lifecycle_state": lifecycle_state,
        "git": facts,
        "stale_pre_commit_hits": stale_hits,
        "root_files_not_at_head": root_file_drift,
        "archives": archives,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate post-commit task closeout against Git facts.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--task-plan", default="task_plan.md", help="Task plan markdown file.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--findings", default="findings.md", help="Findings markdown file.")
    parser.add_argument("--require-upstream-synced", action="store_true", help="Fail unless HEAD and upstream are synchronized.")
    parser.add_argument("--require-archive", action="store_true", help="Require a matching .agents/tasks/<task-id> archive after commit.")
    parser.add_argument("--require-clean-index", action="store_true", help="Fail if files remain staged after commit.")
    parser.add_argument(
        "--require-submitted-lifecycle",
        action="store_true",
        help="Require progress Lifecycle state to be submitted, archived, or completed-and-submitted.",
    )
    parser.add_argument(
        "--require-root-files-at-head",
        action="store_true",
        help="Require task_plan.md, progress.md, and findings.md to be tracked and identical to HEAD.",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    task_plan = Path(args.task_plan)
    progress = Path(args.progress)
    findings = Path(args.findings) if args.findings else None
    if not task_plan.is_absolute():
        task_plan = root / task_plan
    if not progress.is_absolute():
        progress = root / progress
    if findings and not findings.is_absolute():
        findings = root / findings

    payload = validate(
        root=root,
        task_plan_path=task_plan,
        progress_path=progress,
        findings_path=findings,
        require_upstream_synced=args.require_upstream_synced,
        require_archive=args.require_archive,
        require_clean_index=args.require_clean_index,
        require_submitted_lifecycle=args.require_submitted_lifecycle,
        require_root_files_at_head=args.require_root_files_at_head,
    )
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        for warning in payload.get("warnings", []):
            print(f"warning: {warning}")
        for error in payload.get("errors", []):
            print(f"error: {error}")
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
