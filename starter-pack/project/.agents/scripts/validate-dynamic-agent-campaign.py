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
    "runtime_enforced_budget",
    "external_reviewer_sanitizer",
    "stop_conditions",
    "role_reviews",
    "metrics_path",
    "disposition_summary_path",
    "progress_role_review_summary_ref",
)

REQUIRED_METRICS_FIELDS = (
    "reviewers_started",
    "reviewers_incomplete",
    "findings_total",
    "findings_accepted",
    "findings_needs_more_evidence",
    "findings_rejected",
    "false_positive_count",
    "rework_avoided_count",
    "post_review_rework_count",
    "escaped_defect_count",
    "review_incomplete_count",
    "tool_error_count",
    "retry_count",
    "accepted_severity_count",
    "plan_changed_by_reviewer",
    "elapsed_minutes",
    "token_accounting",
    "token_budget_class",
    "roi_claim_status",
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
FORBIDDEN_METRICS_FIELDS = {
    "task_status",
    "current_status",
    "next_action",
    "next_steps",
    "owner",
    "due_date",
    "deadline",
    "backlog",
    "auto_generate_eval",
    "generate_eval",
}
FORBIDDEN_METRICS_TERMS = (
    "next action",
    "next step",
    "owner",
    "due date",
    "deadline",
    "backlog",
    "auto-generate eval",
    "auto generate eval",
    "generate eval",
)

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
VALID_TOKEN_BUDGET_CLASSES = {"low", "medium", "high", "exact"}
VALID_MAIN_DISPOSITIONS = {"accepted", "rejected", "needs-more-evidence", "deferred"}
VALID_ROI_CLAIM_STATUS = {"not-claimed", "insufficient-data", "measured", "positive", "negative", "inconclusive"}
INTEGER_METRICS_FIELDS = {
    "reviewers_started",
    "reviewers_incomplete",
    "findings_total",
    "findings_accepted",
    "findings_needs_more_evidence",
    "findings_rejected",
    "false_positive_count",
    "rework_avoided_count",
    "post_review_rework_count",
    "escaped_defect_count",
    "review_incomplete_count",
    "tool_error_count",
    "retry_count",
}
BOOLEAN_METRICS_FIELDS = {"plan_changed_by_reviewer"}
ROLE_REVIEW_LINK_FIELDS = ("linked_acceptance_ids", "linked_scenario_ids", "linked_slice_ids")
ROLE_REVIEW_LINK_TO_FINDING_FIELD = {
    "linked_acceptance_ids": "linked_acceptance_id",
    "linked_scenario_ids": "linked_scenario_id",
    "linked_slice_ids": "linked_slice_id",
}
GENERIC_EVIDENCE_MARKERS = {
    "summary",
    "summary only",
    "pass summary",
    "see above",
    "none",
    "not-needed",
    "not needed",
    "n/a",
    "na",
    "待填写",
}
EVIDENCE_BINDING_TERMS = (
    ".agent-state/runs/",
    "review evidence index",
    "evidence-ledger.md",
    "diff.patch",
    "changed-files.txt",
    "waivers.md",
    "dirty-worktree-summary.json",
    "release-source",
    "artifact",
    "stdout",
    "stderr",
)
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
CHECK_ID_RE = re.compile(r"\bC\d+\b")
EVIDENCE_PATH_RE = re.compile(
    r"\b([A-Za-z0-9._/-]+\.(?:md|json|txt|log|patch|diff|html|png|jpg|jpeg|webp|xml|yaml|yml))(?:[:#][A-Za-z0-9_.-]+)?\b"
)
BUDGET_NEGATION_PATTERNS = (
    r"\b(?:no|not|without|missing|absent|lack|lacks|lacking|unavailable)\b.{0,48}\b(?:budget|timeout|turn|file|limit|manual fallback|hard timeout|hard turn|hard file|prompt soft)\b",
    r"\b(?:budget|timeout|turn|file|limit|manual fallback|hard timeout|hard turn|hard file|prompt soft)\b.{0,48}\b(?:not configured|missing|absent|unavailable|required but missing)\b",
    r"(?:无|没有|未设置|缺少).{0,24}(?:预算|超时|轮次|文件|限制)",
)


def clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith("`") and text.endswith("`") and len(text) >= 2:
        text = text[1:-1]
    return text.strip()


def normalize(value: Any) -> str:
    return clean(value).lower().replace(" ", "_").replace("-", "_").replace("/", "_")


def normalize_budget_text(value: Any) -> str:
    return clean(value).lower().replace("_", " ").replace("-", " ")


def has_budget_negation(value: Any) -> bool:
    normalized = normalize_budget_text(value)
    return any(re.search(pattern, normalized) for pattern in BUDGET_NEGATION_PATTERNS)


def has_runtime_budget(value: Any) -> bool:
    normalized = normalize_budget_text(value)
    if has_budget_negation(normalized):
        return False
    return any(
        term in normalized
        for term in ("hard timeout", "hard turn", "hard file", "prompt soft limit", "manual fallback")
    )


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


def metric_int(metrics: dict[str, Any], field: str, errors: list[str], metrics_name: str) -> int | None:
    value = metrics.get(field)
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{metrics_name}: {field} must be an integer count")
        return None
    if value < 0:
        errors.append(f"{metrics_name}: {field} must be non-negative")
        return None
    return value


def list_like_missing(value: Any) -> bool:
    if isinstance(value, list):
        return not value or any(is_placeholder(item) for item in value)
    return is_placeholder(value)


def list_values(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [clean(item) for item in value if not is_placeholder(item)]


def split_markdown_row(line: str) -> list[str]:
    return [clean(cell) for cell in line.strip().strip("|").split("|")]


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
            header = [normalize(cell) for cell in cells]
            continue
        if is_separator_row(cells):
            continue
        if len(cells) != len(header):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def declared_evidence_bindings(packet_dir: Path) -> tuple[set[str], set[str]]:
    check_ids: set[str] = set()
    paths: set[str] = set()
    for candidate in (packet_dir / "review-packet.md", packet_dir / "evidence-ledger.md"):
        if not candidate.is_file():
            continue
        for row in extract_table(candidate.read_text(encoding="utf-8", errors="ignore"), "## Review Evidence Index"):
            check_id = clean(row.get("check_id"))
            if check_id and not is_placeholder(check_id):
                check_ids.add(check_id)
            for field in ("artifact_path", "stdout_stderr_summary_path"):
                value = clean(row.get(field))
                if value and not is_placeholder(value):
                    paths.add(value)
    return check_ids, paths


def accepted_evidence_errors(evidence: str, packet_dir: Path | None) -> list[str]:
    normalized = clean(evidence).lower()
    if normalized in GENERIC_EVIDENCE_MARKERS:
        return ["accepted finding evidence must reference a declared check_id, packet file, or artifact path"]
    if any(marker in normalized for marker in ("summary only", "pass summary", "see above", "not-needed", "not needed", "待填写")):
        return ["accepted finding evidence must reference a declared check_id, packet file, or artifact path"]

    check_ids: set[str] = set()
    declared_paths: set[str] = set()
    if packet_dir is not None:
        check_ids, declared_paths = declared_evidence_bindings(packet_dir)

    errors: list[str] = []
    matched = False
    for check_id in CHECK_ID_RE.findall(evidence):
        matched = True
        if check_ids and check_id not in check_ids:
            errors.append(f"unknown check_id {check_id}")

    for path_ref in EVIDENCE_PATH_RE.findall(evidence):
        matched = True
        if path_ref in declared_paths:
            continue
        if packet_dir is not None and (packet_dir / path_ref).is_file():
            continue
        errors.append(f"evidence file does not exist or is not declared: {path_ref}")

    if not matched:
        errors.append("accepted finding evidence must reference a declared check_id, packet file, or artifact path")
    return errors


def validate_accepted_role_result(
    result_file: Path,
    context: str,
    allowed_links: dict[str, set[str]],
    *,
    packet_dir: Path | None = None,
    expected_role: str = "",
    expected_verdict: str = "",
) -> list[str]:
    payload, errors = load_json(result_file)
    if payload is None:
        return [f"{context}: {error}" for error in errors]
    result_role = clean(payload.get("role")).lower()
    result_verdict = clean(payload.get("verdict")).lower()
    if expected_role and result_role and result_role != expected_role:
        errors.append(f"{context}: result role {result_role} does not match campaign-manifest role {expected_role}")
    if expected_verdict and result_verdict and result_verdict != expected_verdict:
        errors.append(f"{context}: result verdict {result_verdict} does not match campaign-manifest verdict {expected_verdict}")
    findings = payload.get("findings")
    if not isinstance(findings, list):
        return [f"{context}: role-review-result findings must be a list"]
    for index, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict):
            errors.append(f"{context}: finding[{index}] must be an object")
            continue
        disposition = normalize(finding.get("recommended_disposition", finding.get("suggested_disposition", "")))
        if disposition != "accepted":
            continue
        finding_id = clean(finding.get("finding_id")) or f"#{index}"
        for field in ("linked_acceptance_id", "linked_scenario_id", "linked_slice_id"):
            value = clean(finding.get(field))
            if is_placeholder(value):
                errors.append(f"{context}: accepted finding {finding_id} missing {field}")
                continue
            allowed = allowed_links.get(field, set())
            if allowed and value not in allowed:
                errors.append(f"{context}: accepted finding {finding_id} {field}={value} is not declared in campaign-manifest")
        if is_placeholder(finding.get("case_class")):
            errors.append(f"{context}: accepted finding {finding_id} missing case_class")
        for evidence_error in accepted_evidence_errors(clean(finding.get("evidence")), packet_dir):
            errors.append(f"{context}: accepted finding {finding_id} {evidence_error}")
    return errors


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


def unsafe_relative_value(value: str) -> bool:
    normalized = clean(value)
    if not normalized:
        return True
    lowered = normalized.lower()
    if "://" in lowered or lowered.startswith("file:"):
        return True
    if re.match(r"^[a-zA-Z]:[\\/]", normalized) or normalized.startswith("\\\\"):
        return True
    path = Path(normalized)
    if path.is_absolute():
        return True
    return ".." in path.parts


def artifact_path(campaign: Path, root: Path, value: str) -> Path:
    path = Path(clean(value))
    if path.is_absolute():
        return path
    if path.as_posix().startswith(".agent-state/"):
        return root / path
    return campaign / path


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


def artifact_reports_pass(path: Path) -> tuple[bool, str]:
    payload, errors = load_json(path)
    if payload is None:
        return False, "; ".join(errors)
    status = clean(payload.get("status")).lower()
    exit_code = payload.get("exit_code")
    if status in {"fail", "failed", "error", "errored", "blocked"}:
        return False, f"{path.name}: status={status}"
    if status in {"pass", "passed", "ok", "success"}:
        return True, ""
    if exit_code == 0 or clean(exit_code) == "0":
        return True, ""
    return False, f"{path.name}: expected status=pass or exit_code=0 without explicit failing status"


def forbidden_key_paths(payload: Any, forbidden: set[str], prefix: str = "") -> list[str]:
    paths: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            normalized_key = normalize(key)
            current = f"{prefix}.{key}" if prefix else str(key)
            if normalized_key in forbidden:
                paths.append(current)
            paths.extend(forbidden_key_paths(value, forbidden, current))
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            paths.extend(forbidden_key_paths(item, forbidden, f"{prefix}[{index}]"))
    return paths


def validate_pass_artifact(campaign: Path, root: Path, value: str, label: str) -> list[str]:
    if is_placeholder(value):
        return [f"{label} is missing"]
    if unsafe_relative_value(value):
        return [f"{label} must be a repo-relative .agent-state/runs artifact path without parent traversal, URL, Windows, or absolute paths: {value}"]
    path = artifact_path(campaign, root, value)
    if not path.is_file():
        return [f"{label} does not exist: {value}"]
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return [f"{label} escapes project root: {value}"]
    if ".agent-state/runs" not in path.as_posix():
        return [f"{label} must live under .agent-state/runs: {value}"]
    passed, message = artifact_reports_pass(path)
    if not passed:
        return [f"{label} must report pass: {message}"]
    return []


def validate_external_sanitizer_artifact(campaign: Path, root: Path, value: str) -> list[str]:
    errors = validate_pass_artifact(campaign, root, value, "external_reviewer_sanitizer")
    if errors:
        return errors

    path = artifact_path(campaign, root, value)
    payload, load_errors = load_json(path)
    if payload is None:
        return [f"external_reviewer_sanitizer: {error}" for error in load_errors]

    required_fields = (
        "schema_version",
        "sanitizer",
        "input_packet_sha256",
        "output_packet_sha256",
        "redaction_policy",
        "external_reviewer",
    )
    for field in required_fields:
        if field not in payload or is_placeholder(payload.get(field)):
            errors.append(f"external_reviewer_sanitizer: missing required field {field}")

    for field in ("input_packet_sha256", "output_packet_sha256"):
        value_text = clean(payload.get(field))
        if value_text and not is_placeholder(value_text) and not SHA256_RE.fullmatch(value_text):
            errors.append(f"external_reviewer_sanitizer: {field} must be 64 hex characters")

    redaction_policy = clean(payload.get("redaction_policy")).lower()
    if redaction_policy and not any(term in redaction_policy for term in ("secret", "token", "credential", "env", "key", "脱敏")):
        errors.append("external_reviewer_sanitizer: redaction_policy must mention secret/token/credential/env/key redaction")

    return errors


def validate_manifest(campaign: Path, root: Path, manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []

    for field in REQUIRED_MANIFEST_FIELDS:
        if field not in manifest:
            errors.append(f"campaign-manifest.json: missing required field {field}")
        elif is_placeholder(manifest.get(field), allow_not_needed=field == "external_reviewer_sanitizer"):
            errors.append(f"campaign-manifest.json: {field} is missing")

    if manifest.get("derived_artifact") is not True:
        errors.append("campaign-manifest.json: derived_artifact must be true")

    progress_ref = clean(manifest.get("progress_role_review_summary_ref"))
    if progress_ref and "progress.md" not in progress_ref:
        errors.append("campaign-manifest.json: progress_role_review_summary_ref must point to progress.md Role Review Summary")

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
    if not role_reviews:
        errors.append("campaign-manifest.json: role_reviews must contain one row per selected role")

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
    if role_count <= 1 and metrics_collection and not clean(manifest.get("metrics_collection_reason")) and not (explicit_experiment or broad_audit):
        errors.append("campaign-manifest.json: single-reviewer metrics_collection requires metrics_collection_reason, explicit_experiment, or broad_audit")

    if role_count >= 2 and not release_external and not ((explicit_experiment or broad_audit or explicit_budget) and explicit_budget):
        errors.append("campaign-manifest.json: non release+external-system campaign with 2+ reviewers requires explicit experiment/broad-audit plus explicit_budget")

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
        errors.append("campaign-manifest.json: token_budget_class must be low/medium/high/exact or a numeric budget; unavailable is not a budget")

    runtime_budget = clean(manifest.get("runtime_enforced_budget")).lower().replace("_", "-")
    if not runtime_budget or is_placeholder(runtime_budget):
        errors.append("campaign-manifest.json: runtime_enforced_budget is missing")
    elif not has_runtime_budget(runtime_budget):
        errors.append("campaign-manifest.json: runtime_enforced_budget must identify hard-timeout, hard-turn-limit, hard-file-limit, prompt-soft-limit, or manual-fallback")

    stop_conditions = manifest.get("stop_conditions")
    if isinstance(stop_conditions, list):
        stop_text = " ".join(clean(item).lower() for item in stop_conditions)
    else:
        stop_text = clean(stop_conditions).lower()
    for term in ("packet insufficient", "secret", "timeout"):
        if term not in stop_text:
            errors.append(f"campaign-manifest.json: stop_conditions must include {term}")

    if uses_external_reviewer(manifest):
        sanitizer = clean(manifest.get("external_reviewer_sanitizer"))
        opt_in = has_true(manifest, "external_reviewer_standing_opt_in") or has_true(manifest, "external_reviewer_explicit_opt_in")
        if not opt_in:
            errors.append("campaign-manifest.json: external reviewer requires standing or explicit opt-in")
        errors.extend(validate_external_sanitizer_artifact(campaign, root, sanitizer))

    role_names: list[str] = []

    for index, row in enumerate(role_reviews, start=1):
        if not isinstance(row, dict):
            errors.append(f"role_reviews[{index}]: expected object")
            continue
        role = role_name(row)
        if role:
            role_names.append(role)
        if role and role not in INTERNAL_ROLES and not any(term in role for term in EXTERNAL_REVIEWER_TERMS):
            errors.append(f"role_reviews[{index}]: invalid role {role}")
        packet_path = clean(row.get("packet_path"))
        packet: Path | None = None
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
            errors.extend(validate_pass_artifact(campaign, root, packet_validator, f"role_reviews[{index}]: packet_validator_artifact"))

        result_path = clean(row.get("result_path"))
        disposition = clean(row.get("main_disposition")).lower()
        if is_placeholder(result_path):
            errors.append(f"role_reviews[{index}]: result_path is missing")
        else:
            result_file = relative_path(campaign, result_path)
            if not result_file.exists():
                errors.append(f"role_reviews[{index}]: result_path does not exist: {result_path}")
        if disposition not in VALID_MAIN_DISPOSITIONS:
            errors.append(f"role_reviews[{index}]: main_disposition must be accepted/rejected/needs-more-evidence/deferred")
        allowed_links: dict[str, set[str]] = {}
        for field in ROLE_REVIEW_LINK_FIELDS:
            value = row.get(field)
            if not isinstance(value, list):
                errors.append(f"role_reviews[{index}]: {field} must be a list")
                continue
            if list_like_missing(value):
                errors.append(f"role_reviews[{index}]: {field} is missing")
                continue
            finding_field = ROLE_REVIEW_LINK_TO_FINDING_FIELD[field]
            allowed_links[finding_field] = set(list_values(value))
        if disposition == "accepted" and not is_placeholder(result_path):
            result_file = relative_path(campaign, result_path)
            if result_file.exists():
                errors.extend(
                    validate_accepted_role_result(
                        result_file,
                        f"role_reviews[{index}]",
                        allowed_links,
                        packet_dir=packet,
                        expected_role=role,
                        expected_verdict=role_verdict(row),
                    )
                )

        profile = role_profile(row)
        verdict = role_verdict(row)
        if profile == "cheap-explorer" and risk_tier in {"high", "release"} and role in {"security", "release"} and verdict == "pass":
            errors.append("campaign-manifest.json: cheap-explorer cannot produce final pass for security/release high-risk review")

    selected_set = set(real_roles)
    role_set = set(role_names)
    if selected_set != role_set:
        errors.append("campaign-manifest.json: selected_roles must match role_reviews roles")

    forbidden_paths = forbidden_key_paths(manifest, FORBIDDEN_CAMPAIGN_FIELDS)
    if forbidden_paths:
        errors.append(f"campaign-manifest.json: forbidden state / write fields present: {', '.join(sorted(forbidden_paths))}")

    return errors


def validate_metrics(campaign: Path, manifest: dict[str, Any]) -> list[str]:
    metrics_path = clean(manifest.get("metrics_path"))
    if is_placeholder(metrics_path):
        return ["campaign-manifest.json: metrics_path is missing"]
    metrics_file = relative_path(campaign, metrics_path)
    metrics, errors = load_json(metrics_file)
    if metrics is None:
        return errors

    forbidden_paths = forbidden_key_paths(metrics, FORBIDDEN_METRICS_FIELDS)
    if forbidden_paths:
        errors.append(f"{metrics_file.name}: forbidden tracker / auto-generation fields present: {', '.join(sorted(forbidden_paths))}")

    for field in REQUIRED_METRICS_FIELDS:
        if field not in metrics:
            errors.append(f"{metrics_file.name}: missing required field {field}")
        elif is_placeholder(metrics.get(field), allow_not_needed=field == "token_accounting"):
            errors.append(f"{metrics_file.name}: {field} is missing")

    severity = metrics.get("accepted_severity_count")
    if not isinstance(severity, dict) or not {"S0", "S1", "S2", "S3"}.issubset(severity.keys()):
        errors.append(f"{metrics_file.name}: accepted_severity_count must include S0/S1/S2/S3")
    else:
        for level in ("S0", "S1", "S2", "S3"):
            value = severity.get(level)
            if isinstance(value, bool) or not isinstance(value, int):
                errors.append(f"{metrics_file.name}: accepted_severity_count.{level} must be an integer count")
            elif value < 0:
                errors.append(f"{metrics_file.name}: accepted_severity_count.{level} must be non-negative")

    for field in INTEGER_METRICS_FIELDS:
        if field in metrics:
            metric_int(metrics, field, errors, metrics_file.name)

    for field in BOOLEAN_METRICS_FIELDS:
        if field in metrics and not isinstance(metrics.get(field), bool):
            errors.append(f"{metrics_file.name}: {field} must be boolean")

    elapsed = metrics.get("elapsed_minutes")
    if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
        errors.append(f"{metrics_file.name}: elapsed_minutes must be numeric")
    elif elapsed < 0:
        errors.append(f"{metrics_file.name}: elapsed_minutes must be non-negative")

    roi_claim_status = clean(metrics.get("roi_claim_status")).lower()
    if roi_claim_status not in VALID_ROI_CLAIM_STATUS:
        errors.append(f"{metrics_file.name}: roi_claim_status must be one of {', '.join(sorted(VALID_ROI_CLAIM_STATUS))}")

    token_budget = clean(metrics.get("token_budget_class")).lower()
    if token_budget not in VALID_TOKEN_BUDGET_CLASSES and not re.search(r"\d+", token_budget):
        errors.append(f"{metrics_file.name}: token_budget_class must be low/medium/high/exact or numeric; unavailable is not a budget")

    notes = clean(metrics.get("notes")).lower()
    if "derived artifact" not in notes and metrics.get("derived_artifact") is not True:
        errors.append(f"{metrics_file.name}: must mark metrics as derived artifact")
    metrics_text = json.dumps(metrics, ensure_ascii=False).lower()
    for term in FORBIDDEN_METRICS_TERMS:
        if term in metrics_text:
            errors.append(f"{metrics_file.name}: metrics must not become a tracker or auto-eval queue")
            break

    role_reviews = manifest.get("role_reviews", [])
    if isinstance(role_reviews, list):
        actual = {
            "reviewers_started": 0,
            "findings_total": 0,
            "findings_accepted": 0,
            "findings_needs_more_evidence": 0,
            "findings_rejected": 0,
            "accepted_severity_count": {"S0": 0, "S1": 0, "S2": 0, "S3": 0},
        }
        for row in role_reviews:
            if not isinstance(row, dict):
                continue
            result_path = clean(row.get("result_path"))
            if is_placeholder(result_path):
                continue
            result_file = relative_path(campaign, result_path)
            result_payload, _ = load_json(result_file)
            if result_payload is None:
                continue
            actual["reviewers_started"] += 1
            findings = result_payload.get("findings")
            if not isinstance(findings, list):
                continue
            actual["findings_total"] += len(findings)
            for finding in findings:
                if not isinstance(finding, dict):
                    continue
                disposition = normalize(finding.get("recommended_disposition", finding.get("suggested_disposition", "")))
                severity_value = clean(finding.get("severity")).upper()
                if disposition == "accepted":
                    actual["findings_accepted"] += 1
                    if severity_value in actual["accepted_severity_count"]:
                        actual["accepted_severity_count"][severity_value] += 1
                elif disposition == "needs_more_evidence":
                    actual["findings_needs_more_evidence"] += 1
                elif disposition == "rejected":
                    actual["findings_rejected"] += 1

        for field in ("reviewers_started", "findings_total", "findings_accepted", "findings_needs_more_evidence", "findings_rejected"):
            recorded = metric_int(metrics, field, errors, metrics_file.name)
            if recorded is None:
                continue
            if recorded != actual[field]:
                errors.append(f"{metrics_file.name}: {field}={recorded} does not match role-review results ({actual[field]})")

        if isinstance(severity, dict):
            for level, expected_value in actual["accepted_severity_count"].items():
                recorded_value = severity.get(level)
                if isinstance(recorded_value, bool) or not isinstance(recorded_value, int):
                    continue
                recorded = recorded_value
                if recorded != expected_value:
                    errors.append(f"{metrics_file.name}: accepted_severity_count.{level}={recorded} does not match role-review results ({expected_value})")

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
    forbidden = ("next action", "next step", "owner", "task status", "current status", "blocked by")
    for term in forbidden:
        if term in text:
            return ["disposition summary must not become a task tracker; link dispositions back to progress/task_plan/findings"]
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
        errors.extend(validate_manifest(campaign, root, manifest))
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
