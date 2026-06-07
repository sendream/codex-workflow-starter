#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


REQUIRED_MANIFEST_FIELDS = (
    "campaign_id",
    "run_id",
    "active_task_id",
    "derived_artifact",
    "authoritative_state",
    "campaign_kind",
    "risk_tier",
    "impact_scope",
    "selected_roles",
    "max_reviewers",
    "max_turns_or_messages",
    "max_files_per_reviewer",
    "max_findings_per_reviewer",
    "max_elapsed_minutes",
    "token_budget_class",
    "external_reviewer_sanitizer",
    "stop_conditions",
    "role_reviews",
    "metrics_path",
    "disposition_summary_path",
)

REQUIRED_METRICS_FIELDS = (
    "reviewers_started",
    "reviewers_incomplete",
    "findings_total",
    "findings_accepted",
    "findings_needs_more_evidence",
    "findings_rejected",
    "false_positive_count",
    "review_incomplete_count",
    "tool_error_count",
    "retry_count",
    "accepted_severity_count",
    "plan_changed_by_reviewer",
    "elapsed_minutes",
    "token_accounting",
    "token_budget_class",
)

FORBIDDEN_CAMPAIGN_FIELDS = {
    "task_status",
    "current_status",
    "next_action",
    "next_steps",
    "owner",
    "write_scope",
    "repo_write_scope",
    "deploy",
    "push",
    "db_write",
    "secrets",
    "secret_access",
    "workflow_plan",
    "workflow_run",
}

FORBIDDEN_ROOT_STATE_FILES = {
    "workflow_trace.json",
    "workflow-trace.json",
    "workflow-plan.json",
    "workflow-run.json",
    "campaign-manifest.json",
}

PLACEHOLDERS = {
    "",
    "none",
    "n/a",
    "na",
    "optional",
    "todo",
    "tbd",
    "待填写",
    "missing",
    "pending",
    "required",
}

INTERNAL_ROLES = {
    "requirements",
    "plan-consistency",
    "architecture",
    "qa",
    "security",
    "release",
    "knowledge",
    "docs-api",
    "mixed",
}

EXTERNAL_REVIEWER_TERMS = ("external", "gemini", "claude", "third-party", "第三方", "外部")
VALID_TOKEN_BUDGET_CLASSES = {"low", "medium", "high", "exact", "unavailable"}


def clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith("`") and text.endswith("`") and len(text) >= 2:
        text = text[1:-1]
    return text.strip()


def normalize(value: Any) -> str:
    return clean(value).lower().replace(" ", "_").replace("-", "_").replace("/", "_")


def is_placeholder(value: Any, *, allow_not_needed: bool = False) -> bool:
    text = clean(value).lower()
    if allow_not_needed and text in {"not-needed", "none"}:
        return False
    return (
        text in PLACEHOLDERS
        or "待填写" in text
        or "<run_id>" in text
        or text.startswith("optional /")
    )


def load_json(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, [f"missing file: {path.name}"]
    except json.JSONDecodeError as exc:
        return None, [f"{path.name}: invalid JSON: {exc.msg}"]
    if not isinstance(payload, dict):
        return None, [f"{path.name}: expected JSON object"]
    return payload, []


def is_under_agent_state(path: Path) -> bool:
    parts = path.as_posix().split("/")
    for index, part in enumerate(parts):
        if part == ".agent-state" and index + 3 < len(parts):
            return parts[index + 1] == "runs" and parts[index + 3] == "multi-agent-campaign"
    return False


def relative_path(base: Path, value: str) -> Path:
    path = Path(clean(value))
    if path.is_absolute():
        return path
    return base / path


def role_name(row: dict[str, Any]) -> str:
    return clean(row.get("role") or row.get("name") or row.get("reviewer_role")).lower()


def role_profile(row: dict[str, Any]) -> str:
    return clean(row.get("model_profile") or row.get("profile") or row.get("model_policy")).lower()


def role_verdict(row: dict[str, Any]) -> str:
    return clean(row.get("verdict") or row.get("final_verdict") or row.get("result")).lower()


def uses_external_reviewer(manifest: dict[str, Any]) -> bool:
    selected_roles = manifest.get("selected_roles", [])
    if isinstance(selected_roles, list):
        selected_text = " ".join(clean(role).lower() for role in selected_roles)
        if any(term in selected_text for term in EXTERNAL_REVIEWER_TERMS):
            return True

    role_reviews = manifest.get("role_reviews", [])
    if not isinstance(role_reviews, list):
        return False
    for row in role_reviews:
        if not isinstance(row, dict):
            continue
        haystack = " ".join(
            clean(row.get(field)).lower()
            for field in ("role", "reviewer_tool", "model_profile", "model_policy")
        )
        if any(term in haystack for term in EXTERNAL_REVIEWER_TERMS):
            return True
    return False


def has_true(payload: dict[str, Any], key: str) -> bool:
    return payload.get(key) is True or clean(payload.get(key)).lower() in {"yes", "true", "enabled", "explicit", "provided"}


def validate_manifest(campaign: Path, manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []

    for field in REQUIRED_MANIFEST_FIELDS:
        if field not in manifest:
            errors.append(f"campaign-manifest.json: missing required field {field}")
        elif is_placeholder(manifest.get(field), allow_not_needed=field == "external_reviewer_sanitizer"):
            errors.append(f"campaign-manifest.json: {field} is missing")

    if manifest.get("derived_artifact") is not True:
        errors.append("campaign-manifest.json: derived_artifact must be true")

    authoritative = manifest.get("authoritative_state")
    if not isinstance(authoritative, list) or {"task_plan.md", "findings.md", "progress.md"} - set(map(clean, authoritative)):
        errors.append("campaign-manifest.json: authoritative_state must include task_plan.md, findings.md, and progress.md")

    selected_roles = manifest.get("selected_roles", [])
    if not isinstance(selected_roles, list):
        errors.append("campaign-manifest.json: selected_roles must be a list")
        selected_roles = []
    normalized_roles = [clean(role).lower() for role in selected_roles]
    real_roles = [role for role in normalized_roles if not is_placeholder(role)]
    if not real_roles:
        errors.append("campaign-manifest.json: selected_roles has no real reviewer roles")

    role_reviews = manifest.get("role_reviews", [])
    if not isinstance(role_reviews, list):
        errors.append("campaign-manifest.json: role_reviews must be a list")
        role_reviews = []

    role_count = max(len(real_roles), len(role_reviews))
    max_reviewers = manifest.get("max_reviewers")
    try:
        max_reviewers_int = int(max_reviewers)
    except (TypeError, ValueError):
        errors.append("campaign-manifest.json: max_reviewers must be an integer")
        max_reviewers_int = -1

    if max_reviewers_int >= 0 and role_count > max_reviewers_int:
        errors.append("campaign-manifest.json: selected reviewer count exceeds max_reviewers")

    risk_tier = clean(manifest.get("risk_tier")).lower()
    impact_scope = clean(manifest.get("impact_scope")).lower()
    release_external = risk_tier == "release" and impact_scope == "external-system"
    metrics_collection = has_true(manifest, "metrics_collection")
    explicit_experiment = has_true(manifest, "explicit_experiment")
    broad_audit = has_true(manifest, "broad_audit")
    explicit_budget = has_true(manifest, "explicit_budget")

    if role_count <= 1 and not (metrics_collection or explicit_experiment or broad_audit):
        errors.append("campaign-manifest.json: single-reviewer campaign requires metrics_collection, explicit_experiment, or broad_audit; otherwise use role-review/<role>/ only")

    if role_count >= 2 and not release_external and not (explicit_experiment or explicit_budget or broad_audit):
        errors.append("campaign-manifest.json: non release+external-system campaign with 2+ reviewers requires explicit experiment/budget or broad-audit justification")

    if role_count > 2 and not (explicit_budget and clean(manifest.get("user_budget_scope"))):
        errors.append("campaign-manifest.json: more than 2 reviewers requires explicit_budget and user_budget_scope")

    for field in (
        "max_turns_or_messages",
        "max_files_per_reviewer",
        "max_findings_per_reviewer",
        "max_elapsed_minutes",
    ):
        value = clean(manifest.get(field))
        if not re.search(r"\d+", value):
            errors.append(f"campaign-manifest.json: {field} must contain a numeric hard budget")

    token_budget = clean(manifest.get("token_budget_class")).lower()
    if token_budget not in VALID_TOKEN_BUDGET_CLASSES and not re.search(r"\d+", token_budget):
        errors.append("campaign-manifest.json: token_budget_class must be low/medium/high/exact/unavailable or a numeric budget")

    stop_conditions = manifest.get("stop_conditions")
    if isinstance(stop_conditions, list):
        stop_text = " ".join(clean(item).lower() for item in stop_conditions)
    else:
        stop_text = clean(stop_conditions).lower()
    for term in ("packet insufficient", "secret", "timeout"):
        if term not in stop_text:
            errors.append(f"campaign-manifest.json: stop_conditions must include {term}")

    if uses_external_reviewer(manifest):
        sanitizer = clean(manifest.get("external_reviewer_sanitizer")).lower()
        opt_in = has_true(manifest, "external_reviewer_standing_opt_in") or has_true(manifest, "external_reviewer_explicit_opt_in")
        if not opt_in:
            errors.append("campaign-manifest.json: external reviewer requires standing or explicit opt-in")
        if "pass" not in sanitizer and not sanitizer.startswith(".agent-state/runs/"):
            errors.append("campaign-manifest.json: external reviewer requires sanitizer-pass artifact before sending packets")

    for index, row in enumerate(role_reviews, start=1):
        if not isinstance(row, dict):
            errors.append(f"role_reviews[{index}]: expected object")
            continue
        role = role_name(row)
        if role and role not in INTERNAL_ROLES and not any(term in role for term in EXTERNAL_REVIEWER_TERMS):
            errors.append(f"role_reviews[{index}]: invalid role {role}")
        packet_path = clean(row.get("packet_path"))
        if is_placeholder(packet_path):
            errors.append(f"role_reviews[{index}]: packet_path is missing")
        else:
            packet = relative_path(campaign, packet_path)
            if not packet.exists():
                errors.append(f"role_reviews[{index}]: packet_path does not exist: {packet_path}")
        packet_validator = clean(row.get("packet_validator_artifact"))
        if is_placeholder(packet_validator):
            errors.append(f"role_reviews[{index}]: packet_validator_artifact is missing")
        else:
            artifact = relative_path(campaign, packet_validator)
            if not artifact.exists():
                errors.append(f"role_reviews[{index}]: packet_validator_artifact does not exist: {packet_validator}")

        result_path = clean(row.get("result_path"))
        disposition = clean(row.get("main_disposition")).lower()
        if not is_placeholder(result_path):
            result_file = relative_path(campaign, result_path)
            if not result_file.exists():
                errors.append(f"role_reviews[{index}]: result_path does not exist: {result_path}")
            if disposition not in {"accepted", "rejected", "needs-more-evidence", "deferred", "not-needed"}:
                errors.append(f"role_reviews[{index}]: result_path requires valid main_disposition")

        profile = role_profile(row)
        verdict = role_verdict(row)
        if profile == "cheap-explorer" and risk_tier in {"high", "release"} and role in {"security", "release"} and verdict == "pass":
            errors.append("campaign-manifest.json: cheap-explorer cannot produce final pass for security/release high-risk review")

    forbidden_keys = sorted(FORBIDDEN_CAMPAIGN_FIELDS & {normalize(key) for key in manifest.keys()})
    if forbidden_keys:
        errors.append(f"campaign-manifest.json: forbidden state / write fields present: {', '.join(forbidden_keys)}")

    return errors


def validate_metrics(campaign: Path, manifest: dict[str, Any]) -> list[str]:
    metrics_path = clean(manifest.get("metrics_path"))
    if is_placeholder(metrics_path):
        return ["campaign-manifest.json: metrics_path is missing"]
    metrics_file = relative_path(campaign, metrics_path)
    metrics, errors = load_json(metrics_file)
    if metrics is None:
        return errors

    for field in REQUIRED_METRICS_FIELDS:
        if field not in metrics:
            errors.append(f"{metrics_file.name}: missing required field {field}")
        elif is_placeholder(metrics.get(field), allow_not_needed=field == "token_accounting"):
            errors.append(f"{metrics_file.name}: {field} is missing")

    severity = metrics.get("accepted_severity_count")
    if not isinstance(severity, dict) or not {"S0", "S1", "S2", "S3"}.issubset(severity.keys()):
        errors.append(f"{metrics_file.name}: accepted_severity_count must include S0/S1/S2/S3")

    notes = clean(metrics.get("notes")).lower()
    if "derived artifact" not in notes and metrics.get("derived_artifact") is not True:
        errors.append(f"{metrics_file.name}: must mark metrics as derived artifact")

    return errors


def validate_disposition(campaign: Path, manifest: dict[str, Any]) -> list[str]:
    path_value = clean(manifest.get("disposition_summary_path"))
    if is_placeholder(path_value):
        return ["campaign-manifest.json: disposition_summary_path is missing"]
    path = relative_path(campaign, path_value)
    if not path.is_file():
        return [f"disposition summary missing: {path_value}"]
    text = path.read_text(encoding="utf-8", errors="ignore").lower()
    if "accepted" not in text and "rejected" not in text and "needs-more-evidence" not in text and "deferred" not in text:
        return ["disposition summary must include main Codex disposition terms"]
    return []


def validate(campaign: Path, root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not campaign.is_dir():
        return {"status": "fail", "errors": [f"campaign directory not found: {campaign}"], "warnings": []}

    if not is_under_agent_state(campaign):
        errors.append("campaign directory must live under .agent-state/runs/<run_id>/multi-agent-campaign/")

    for name in FORBIDDEN_ROOT_STATE_FILES:
        if (root / name).exists():
            errors.append(f"root-level dynamic workflow state file is forbidden: {name}")

    manifest, manifest_errors = load_json(campaign / "campaign-manifest.json")
    errors.extend(manifest_errors)
    if manifest is not None:
        errors.extend(validate_manifest(campaign, manifest))
        errors.extend(validate_metrics(campaign, manifest))
        errors.extend(validate_disposition(campaign, manifest))

    campaign_doc = campaign / "campaign.md"
    if not campaign_doc.is_file():
        warnings.append("campaign.md missing; campaign manifest is still structural source for this validator")
    elif "not a runner" not in campaign_doc.read_text(encoding="utf-8", errors="ignore").lower():
        warnings.append("campaign.md should state that campaign phases are not a runner")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "campaign": str(campaign),
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate dynamic agent campaign derived artifact structure.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--campaign", required=True, help="Campaign directory under .agent-state/runs/<run_id>/multi-agent-campaign/.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    campaign = Path(args.campaign)
    if not campaign.is_absolute():
        campaign = root / campaign

    payload = validate(campaign.resolve(), root)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        for warning in payload["warnings"]:
            print(f"warning: {warning}")
        for error in payload["errors"]:
            print(f"error: {error}")
    return 0 if payload["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
