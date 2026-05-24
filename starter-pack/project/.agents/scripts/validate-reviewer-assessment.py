#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


PLACEHOLDERS = {
    "",
    "待填写",
    "missing",
    "pending",
    "required",
    "yes / no",
    "not-needed / preferred / started / unavailable / incomplete",
    "none / policy-auto / task / session / revoked",
    "yes / no / not-needed",
    "started / unavailable / incomplete / not-needed",
    "not-created",
}
TEMPLATE_MARKERS = ("待填写", "<run_id>")
HIGH_RISK_TIERS = {"high", "release"}
RESOLVED_DISPOSITIONS = {"accepted", "rejected", "needs-more-evidence", "deferred"}
ROLE_REVIEW_PLACEHOLDERS = {"", "not-needed", "待填写"}
VALID_DECISIONS = {
    "not-needed",
    "assessment-only",
    "preferred",
    "started",
    "unavailable",
    "incomplete",
    "not-authorized",
    "reviewer-unavailable",
    "review-incomplete",
    "packet-invalid",
    "brief-invalid",
}
PREFERRED_DECISIONS = {
    "preferred",
    "started",
    "unavailable",
    "incomplete",
    "reviewer-unavailable",
    "review-incomplete",
    "packet-invalid",
    "brief-invalid",
}
NO_START_DECISIONS = {"not-needed", "assessment-only"}
AUTHORIZED_SCOPES = {"policy-auto", "task", "session"}
VALID_AUTH_SCOPES = {"none", "policy-auto", "task", "session", "revoked", "not-needed"}
VALID_START_REQUIRED = {"yes", "no", "not-needed"}
VALID_START_RESULTS = {"started", "unavailable", "incomplete", "not-needed", "not-authorized", "packet-invalid", "brief-invalid"}
NO_AUTH_TERMS = (
    "no authorization",
    "not authorized",
    "not-authorized",
    "without authorization",
    "no user authorization",
    "user did not authorize",
    "未授权",
    "没有授权",
)
EXTERNAL_REVIEWER_TERMS = (
    "gemini",
    "claude",
    "external",
    "third-party",
    "第三方",
    "外部",
)
PREFERRED_SIGNALS = (
    "auth",
    "permission",
    "tenant",
    "db",
    "database",
    "migration",
    "data repair",
    "deploy",
    "deployment",
    "rollback",
    "container",
    "waiver",
    "tooling gap",
    "dirty worktree",
    "dirty-worktree",
    "long-session",
    "long session",
    "wsl",
    "ssh",
    "docker",
)


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("-", "_").replace("/", "_")


def is_placeholder(value: str, allow_not_needed: bool = False) -> bool:
    normalized = clean_cell(value).lower()
    if allow_not_needed and normalized == "not-needed":
        return False
    if normalized in PLACEHOLDERS:
        return True
    return any(marker.lower() in normalized for marker in TEMPLATE_MARKERS)


def is_template_path(path: Path) -> bool:
    return ".agents/templates" in path.as_posix()


def split_markdown_row(line: str) -> list[str]:
    return [clean_cell(cell) for cell in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(set(cell) <= {"-", ":", " "} for cell in cells)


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


def extract_table(markdown_text: str, heading: str) -> list[dict[str, str]]:
    section = extract_section(markdown_text, heading)
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in section:
        if not line.strip().startswith("|"):
            continue
        cells = split_markdown_row(line)
        if not cells:
            continue
        if header is None:
            header = [normalize_key(cell) for cell in cells]
            continue
        if is_separator_row(cells):
            continue
        if len(cells) != len(header):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def extract_named_section_value(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading)).lower()


def extract_risk_tier(markdown_text: str) -> str | None:
    risk_section = extract_named_section_value(markdown_text, "## Risk Tier")
    match = re.search(r"(?:^|\n)\s*-\s*tier\s*[:：]\s*`?([a-z-]+)`?", risk_section)
    if match and match.group(1) in {"low", "standard", "high", "release"}:
        return match.group(1)
    return None


def reviewer_assessment(rows: list[dict[str, str]]) -> dict[str, str]:
    assessment: dict[str, str] = {}
    for row in rows:
        item = normalize_key(row.get("item", ""))
        value = row.get("value", "")
        if item:
            assessment[item] = value
    return assessment


def risk_context(task_plan_text: str, progress_text: str) -> dict[str, Any]:
    risk_section = extract_named_section_value(task_plan_text, "## Risk Tier")
    impact_section = extract_named_section_value(task_plan_text, "## Impact Scope")
    combined = f"{task_plan_text}\n{progress_text}".lower()

    tier = extract_risk_tier(task_plan_text)
    high_or_release = tier in HIGH_RISK_TIERS if tier is not None else any(tier in risk_section for tier in HIGH_RISK_TIERS)
    release = tier == "release" if tier is not None else "release" in risk_section
    external_system = "external-system" in risk_section or "external-system" in impact_section
    preferred_signals = [signal for signal in PREFERRED_SIGNALS if signal in combined]
    preferred_required = external_system and (release or "release" in combined) and bool(preferred_signals)

    return {
        "tier": tier,
        "risk_section": risk_section.strip(),
        "impact_section": impact_section.strip(),
        "high_or_release": high_or_release,
        "release": release,
        "external_system": external_system,
        "preferred_signals": preferred_signals,
        "preferred_required": preferred_required,
    }


def role_review_summary_has_disposition(progress_text: str) -> bool:
    rows = extract_table(progress_text, "## Role Review Summary")
    for row in rows:
        disposition = clean_cell(row.get("disposition", "")).lower()
        if disposition in RESOLVED_DISPOSITIONS:
            return True
    return False


def role_review_summary_rows(progress_text: str) -> list[dict[str, str]]:
    real_rows: list[dict[str, str]] = []
    for row in extract_table(progress_text, "## Role Review Summary"):
        role = clean_cell(row.get("role", "")).lower()
        if role in ROLE_REVIEW_PLACEHOLDERS:
            continue
        real_rows.append(row)
    return real_rows


def role_review_summary_disposition_errors(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    for row in rows:
        role = clean_cell(row.get("role", "unknown"))
        disposition = clean_cell(row.get("disposition", "")).lower()
        if disposition not in RESOLVED_DISPOSITIONS:
            errors.append(f"Role Review Summary row for {role} requires main Codex disposition")
    return errors


def explicit_extra_reviewer_budget(progress_text: str) -> bool:
    text = progress_text.lower()
    return ("explicit user" in text or "用户明确" in text or "user request" in text) and (
        "budget" in text or "预算" in text or "time" in text or "token" in text
    )


def validate(
    task_plan_path: Path,
    progress_path: Path,
    strict_trigger: bool = False,
    check_template: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not task_plan_path.is_file():
        return {"status": "fail", "errors": [f"task plan file not found: {task_plan_path}"], "warnings": []}
    if not progress_path.is_file():
        return {"status": "fail", "errors": [f"progress file not found: {progress_path}"], "warnings": []}

    if (is_template_path(task_plan_path) or is_template_path(progress_path)) and not check_template:
        return {
            "status": "skipped",
            "errors": [],
            "warnings": ["template path detected; pass --check-template to validate template placeholders intentionally"],
            "strict_trigger_required": False,
            "assessment_present": False,
            "trigger_decision": "",
            "preferred_required": False,
        }

    task_text = task_plan_path.read_text(encoding="utf-8")
    progress_text = progress_path.read_text(encoding="utf-8")
    context = risk_context(task_text, progress_text)
    strict_required = strict_trigger and context["high_or_release"]

    rows = extract_table(progress_text, "## Isolated Reviewer")
    assessment = reviewer_assessment(rows)
    assessment_present = bool(assessment)
    trigger_decision = clean_cell(assessment.get("trigger_decision", "")).lower()
    required_assessment = clean_cell(assessment.get("required_assessment", "")).lower()
    reason = assessment.get("reason", "")
    fallback = assessment.get("fallback", "")
    authorization_scope = clean_cell(assessment.get("authorization_scope", "")).lower()
    authorization_source = assessment.get("authorization_source", "")
    start_required = clean_cell(assessment.get("start_required", "")).lower()
    start_result = clean_cell(assessment.get("start_result", "")).lower()
    input_package = assessment.get("input_package", "")
    reviewer_tool = assessment.get("reviewer_tool", "")
    input_package_normalized = clean_cell(input_package).lower()
    reason_and_tool = f"{reason}\n{reviewer_tool}".lower()
    authorized = authorization_scope in AUTHORIZED_SCOPES
    policy_auto = authorization_scope == "policy-auto"
    external_reviewer = any(term in clean_cell(reviewer_tool).lower() for term in EXTERNAL_REVIEWER_TERMS)
    has_role_review_disposition = role_review_summary_has_disposition(progress_text)
    role_rows = role_review_summary_rows(progress_text)
    role_count = len(role_rows)

    if strict_required and not assessment_present:
        errors.append("high/release tasks require an Isolated Reviewer assessment record in progress.md")
    if strict_required and assessment_present:
        if required_assessment != "yes":
            errors.append("high/release tasks require Isolated Reviewer Required assessment = yes")
        if is_placeholder(authorization_scope, allow_not_needed=True):
            errors.append("high/release tasks require Isolated Reviewer Authorization scope")
        elif authorization_scope not in VALID_AUTH_SCOPES:
            errors.append(f"Isolated Reviewer Authorization scope is invalid: {authorization_scope}")
        if authorization_scope in {"task", "session"} and is_placeholder(authorization_source):
            errors.append("task/session reviewer authorization requires Authorization source")
        if policy_auto:
            if not context["high_or_release"] and not context["external_system"]:
                errors.append("policy-auto reviewer authorization is only valid for high/release/external-system tasks")
            if "agents.md" not in authorization_source.lower() and "policy-auto" not in authorization_source.lower():
                errors.append("policy-auto reviewer authorization requires Authorization source = AGENTS.md Policy-Auto Reviewer")
            if external_reviewer and "standing opt-in" not in progress_text.lower() and "external model allowed | yes" not in progress_text.lower():
                errors.append("policy-auto external model reviewer requires standing opt-in; internal Codex subagent reviewers only are policy-auto by default")
        if is_placeholder(start_required, allow_not_needed=True):
            errors.append("high/release tasks require Isolated Reviewer Start required")
        elif start_required not in VALID_START_REQUIRED:
            errors.append(f"Isolated Reviewer Start required is invalid: {start_required}")
        if is_placeholder(start_result, allow_not_needed=True):
            errors.append("high/release tasks require Isolated Reviewer Start result")
        elif start_result not in VALID_START_RESULTS:
            errors.append(f"Isolated Reviewer Start result is invalid: {start_result}")
        if is_placeholder(trigger_decision):
            errors.append("Isolated Reviewer Trigger decision is missing")
        elif trigger_decision not in VALID_DECISIONS:
            errors.append(f"Isolated Reviewer Trigger decision is invalid: {trigger_decision}")
        if trigger_decision in NO_START_DECISIONS and is_placeholder(reason):
            errors.append("Isolated Reviewer assessment-only/not-needed requires a concrete Reason")
        if trigger_decision in {"unavailable", "incomplete", "reviewer-unavailable", "review-incomplete", "packet-invalid", "brief-invalid"} and is_placeholder(fallback):
            errors.append("Isolated Reviewer unavailable/incomplete requires a concrete Fallback")

    if strict_trigger and context["preferred_required"]:
        if not assessment_present:
            errors.append("release/external-system preferred reviewer trigger requires assessment record")
        elif trigger_decision in NO_START_DECISIONS:
            signals = ", ".join(context["preferred_signals"])
            errors.append(f"release/external-system preferred reviewer signals require preferred/start/unavailable decision, got {trigger_decision}: {signals}")
        elif authorized and trigger_decision in {"not-authorized", "reviewer-unavailable", "unavailable"} and any(term in reason_and_tool for term in NO_AUTH_TERMS):
            errors.append("preferred reviewer has policy-auto/task/session authorization; unavailable/not-authorized cannot be justified by missing user authorization")
        elif trigger_decision in PREFERRED_DECISIONS and trigger_decision in {"unavailable", "incomplete", "reviewer-unavailable", "review-incomplete", "packet-invalid", "brief-invalid"} and is_placeholder(fallback):
            errors.append("preferred reviewer unavailable/incomplete path requires fallback evidence")
        if assessment_present and authorized:
            if start_required != "yes":
                errors.append("preferred reviewer with policy-auto/task/session authorization requires Start required = yes")
            if trigger_decision == "started":
                if start_result != "started":
                    errors.append("started reviewer requires Start result = started")
                if is_placeholder(input_package):
                    errors.append("started reviewer requires concrete Input package")
            elif trigger_decision in {"packet-invalid", "brief-invalid"}:
                if start_result != trigger_decision:
                    errors.append(f"{trigger_decision} reviewer path requires Start result = {trigger_decision}")
                if is_placeholder(input_package):
                    errors.append(f"{trigger_decision} reviewer path requires concrete Input package")
                if is_placeholder(fallback):
                    errors.append(f"{trigger_decision} reviewer path requires fallback evidence")
            elif trigger_decision in {"preferred", "unavailable", "incomplete", "reviewer-unavailable", "review-incomplete"}:
                if start_result not in {"unavailable", "incomplete"} and trigger_decision != "preferred":
                    errors.append("authorized preferred reviewer not started requires Start result unavailable/incomplete")
                if trigger_decision == "preferred":
                    errors.append("authorized preferred reviewer cannot remain only preferred; it must start or record unavailable/incomplete")
            if policy_auto and trigger_decision in {"started", "unavailable", "incomplete", "reviewer-unavailable", "review-incomplete"}:
                if is_placeholder(input_package):
                    errors.append("policy-auto preferred reviewer requires concrete review packet path before start/unavailable/incomplete disposition")
                if input_package_normalized != "not-created" and not input_package_normalized.startswith(".agent-state/runs/"):
                    errors.append("policy-auto reviewer packet must live under .agent-state/runs/<run_id>/")
        if assessment_present and not authorized and trigger_decision == "not-authorized":
            if not any(term in reason_and_tool for term in NO_AUTH_TERMS):
                errors.append("not-authorized reviewer decision requires explicit authorization reason")

    if strict_trigger and assessment_present:
        errors.extend(role_review_summary_disposition_errors(role_rows))
        if role_count > 1 and not (context["release"] and context["external_system"]):
            errors.append("multiple role reviewers are only allowed for release + external-system or explicit user-scoped budget")
        if role_count > 2 and not explicit_extra_reviewer_budget(progress_text):
            errors.append("more than two role reviewers requires explicit user request plus scope/time/token budget")
        if context["tier"] == "low" and trigger_decision in {"preferred", "started"} and not authorized:
            errors.append("low/fast-path tasks cannot start or prefer isolated reviewer without explicit user authorization")
        if authorized and trigger_decision == "preferred":
            errors.append("authorized preferred reviewer cannot remain preferred; it must start or record unavailable/incomplete")
        if trigger_decision in {"started", "unavailable", "incomplete", "reviewer-unavailable", "review-incomplete"} or not is_placeholder(input_package, allow_not_needed=True):
            if not has_role_review_disposition:
                errors.append("started/unavailable/incomplete reviewer paths require Role Review Summary with main Codex disposition")

    if assessment_present and not strict_required and trigger_decision and trigger_decision not in VALID_DECISIONS and not is_placeholder(trigger_decision):
        warnings.append(f"Isolated Reviewer Trigger decision is not recognized: {trigger_decision}")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "strict_trigger_required": strict_required,
        "assessment_present": assessment_present,
        "required_assessment": required_assessment,
        "trigger_decision": trigger_decision,
        "authorization_scope": authorization_scope,
        "start_required": start_required,
        "start_result": start_result,
        "preferred_required": context["preferred_required"],
        "preferred_signals": context["preferred_signals"],
        "high_or_release": context["high_or_release"],
        "release": context["release"],
        "external_system": context["external_system"],
        "role_review_disposition_present": has_role_review_disposition,
        "role_review_count": role_count,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate that high/release tasks recorded isolated reviewer assessment.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--task-plan", default="task_plan.md", help="Task plan markdown file.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--strict-trigger", action="store_true", help="Require assessment for high/release and preferred reviewer signals.")
    parser.add_argument(
        "--check-template",
        action="store_true",
        help="Validate raw templates intentionally. By default, .agents/templates files are skipped.",
    )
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

    payload = validate(
        task_plan_path,
        progress_path,
        strict_trigger=args.strict_trigger,
        check_template=args.check_template,
    )
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload["status"])
        for error in payload.get("errors", []):
            print(f"error: {error}", file=sys.stderr)
        for warning in payload.get("warnings", []):
            print(f"warning: {warning}", file=sys.stderr)
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
