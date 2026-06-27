#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from markdown_table import parse_markdown_tables


SCHEMA_VERSION = 1
PLACEHOLDER_VALUES = {
    "",
    "none",
    "not-needed",
    "n/a",
    "na",
    "待填写",
    "pending",
    "unknown",
}
STRONG_LOCAL_SKILL_DECISIONS = {"update-needed", "recommend-create", "recommend-promote"}
HUMAN_NEEDED_BY_DECISION = {
    "update-needed": "update",
    "recommend-create": "create",
    "recommend-promote": "promote",
}
EXTERNAL_RISK_TERMS = {
    "repo-write",
    "repo write",
    "external-read",
    "external read",
    "external-write",
    "repo-read",
    "network",
    "internet",
    "remote",
    "token",
    "secret",
    "mcp",
    "plugin",
    "hook",
    "install",
    "installer",
    "codex home",
    "global",
    "push",
    "deploy",
    "db",
}
SEMANTIC_RISK_TERMS = {
    "semantic",
    "trigger_stuffing",
    "trigger stuffing",
    "description_bias",
    "description bias",
    "permission_laundering",
    "permission laundering",
    "governance_evasion",
    "governance evasion",
    "selection_bias",
    "selection bias",
    "collision",
    "spoof",
    "impersonation",
}
PROJECT_SPECIFIC_PATTERNS = [
    re.compile(r"(^|[\s`'\"])(/home|/mnt|/var/www|/opt|/srv)/", re.IGNORECASE),
    re.compile(r"\b[A-Za-z]:\\"),
    re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
    re.compile(r"\b[\w.-]+\.(?:local|internal|lan|corp)\b", re.IGNORECASE),
]

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    data: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip().lower()] = value.strip().strip('"')
    return data


def extract_section(markdown_text: str, heading: str) -> str:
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
    return "\n".join(section)


def split_markdown_row(line: str) -> list[str]:
    return [cell.strip().strip("`").strip() for cell in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(set(cell) <= {"-", ":", " "} for cell in cells)


def table_rows(markdown_text: str, heading: str) -> list[dict[str, str]]:
    section = extract_section(markdown_text, heading)
    rows: list[dict[str, str]] = []
    for table in parse_markdown_tables(section, strict=False):
        header = [normalize_header(cell) for cell in table.headers]
        for row in table.rows:
            if len(row) == len(header):
                rows.append(dict(zip(header, row)))
    return rows


def normalize_header(value: str) -> str:
    return value.lower().replace(" ", "_").replace("/", "_").replace("-", "_")


def normalized_value(value: str | None) -> str:
    return (value or "").strip().strip("`").strip()


def is_placeholder(value: str | None) -> bool:
    text = normalized_value(value).lower()
    return text in PLACEHOLDER_VALUES or text.startswith("none /") or text.startswith("not-needed /")


def contains_project_specific_literal(text: str) -> bool:
    return any(pattern.search(text) for pattern in PROJECT_SPECIFIC_PATTERNS)


def evidence_score(row: dict[str, str]) -> tuple[int, list[str]]:
    required = {
        "evidence": row.get("evidence", ""),
        "invocation_evidence": row.get("invocation_evidence", ""),
        "silent-bypass check": row.get("silent_bypass_check", ""),
        "overfit check": row.get("overfit_check", ""),
        "trigger eval guard": row.get("trigger_eval_guard", ""),
    }
    missing = [field for field, value in required.items() if is_placeholder(value)]
    return len(required) - len(missing), missing


def risk_from_project_literals(*values: str) -> str:
    return "high" if contains_project_specific_literal(" ".join(values)) else "low"


def local_skill_classification(row: dict[str, str]) -> dict[str, Any] | None:
    item = normalized_value(row.get("item") or row.get("candidate"))
    if not item or item.lower() in {"none", "not-needed"}:
        return None

    decision = normalized_value(row.get("decision")).lower()
    skill_type = normalized_value(row.get("type"))
    score, missing = evidence_score(row)
    requested_human = HUMAN_NEEDED_BY_DECISION.get(decision, "none")
    deprojectization_risk = risk_from_project_literals(item, skill_type, row.get("notes", ""), row.get("evidence", ""))

    if decision in STRONG_LOCAL_SKILL_DECISIONS and missing:
        classification = "defer"
        human_needed_type = "none"
        allowed_next_action = "record-only"
    elif requested_human != "none":
        classification = "human-needed"
        human_needed_type = requested_human
        allowed_next_action = "ask-user"
    elif decision in {"candidate", "defer", "none"}:
        classification = decision
        human_needed_type = "none"
        allowed_next_action = "record-only"
    else:
        classification = "defer"
        human_needed_type = "none"
        missing.append("supported decision")
        allowed_next_action = "record-only"

    closeout_question = ""
    if human_needed_type != "none":
        closeout_question = (
            f"Skill candidate `{item}` requires human approval for {human_needed_type}. "
            "Recommended default: record-only until validation and de-projectization are complete."
        )

    return {
        "item": item,
        "source": "Local Skill Candidate Log",
        "classification": classification,
        "human_needed_type": human_needed_type,
        "risk_tier": "high" if decision == "recommend-promote" or "global" in skill_type.lower() else "standard",
        "evidence_score": score,
        "evidence_grade": "strong" if score >= 4 and not missing else "weak" if score <= 2 else "moderate",
        "missing_evidence": missing,
        "negative_transfer_risk": "medium" if is_placeholder(row.get("trigger_eval_guard")) else "low",
        "deprojectization_risk": deprojectization_risk,
        "semantic_supply_chain_risk": "not-applicable",
        "silent_bypass_status": normalized_value(row.get("silent_bypass_check")),
        "overfit_risk": "medium" if is_placeholder(row.get("overfit_check")) else "low",
        "allowed_next_action": allowed_next_action,
        "suggested_closeout_question": closeout_question,
        "raw_decision": decision,
    }


def external_skill_classification(row: dict[str, str]) -> dict[str, Any] | None:
    candidate = normalized_value(row.get("candidate") or row.get("item"))
    if not candidate or candidate.lower() in {"none", "not-needed"}:
        return None

    decision = normalized_value(row.get("decision")).lower()
    reason = normalized_value(row.get("reason"))
    source_trust = normalized_value(row.get("source___trust") or row.get("source_trust") or row.get("source"))
    permissions = normalized_value(
        row.get("permissions___data_exposure")
        or row.get("permissions_data_exposure")
        or row.get("permissions")
        or row.get("data_exposure")
    )
    semantic_risk_text = normalized_value(row.get("semantic_risk"))
    boundary = normalized_value(row.get("boundary___owner") or row.get("boundary_owner") or row.get("boundary"))
    combined = f"{candidate} {decision} {source_trust} {reason} {permissions} {semantic_risk_text} {boundary}".lower()
    risk_hits = sorted(term for term in EXTERNAL_RISK_TERMS if term in combined)
    semantic_hits = sorted(term for term in SEMANTIC_RISK_TERMS if term in combined)
    untrusted_source = any(term in source_trust.lower() for term in ("community", "unknown", "untrusted"))

    human_needed_type = "none"
    if any(term in risk_hits for term in ("install", "installer")):
        human_needed_type = "install"
    if any(term in risk_hits for term in ("global", "codex home")):
        human_needed_type = "globalize"
    if any(term in risk_hits for term in ("repo-write", "repo write", "external-read", "external read", "external-write", "network", "internet", "remote", "token", "secret", "mcp", "plugin", "hook", "push", "deploy", "db")):
        human_needed_type = "permissions"
    if human_needed_type == "none" and (semantic_hits or (untrusted_source and decision in {"trial", "install", "promote", "globalize"})):
        human_needed_type = "semantic-review"

    classification = "human-needed" if human_needed_type != "none" else decision if decision in {"catalog-only", "trial", "rejected"} else "defer"
    semantic_supply_chain_risk = "high" if human_needed_type != "none" or semantic_hits else "medium"
    return {
        "item": candidate,
        "source": "External Skill Intake",
        "classification": classification,
        "human_needed_type": human_needed_type,
        "risk_tier": "high" if human_needed_type != "none" else "standard",
        "evidence_score": 1,
        "evidence_grade": "weak",
        "missing_evidence": ["license", "dependencies", "write_scope", "install_risk", "validation_path"],
        "negative_transfer_risk": "medium",
        "deprojectization_risk": "medium",
        "semantic_supply_chain_risk": semantic_supply_chain_risk,
        "trigger_stuffing_risk": "high" if any("trigger" in term for term in semantic_hits) else "unknown",
        "governance_evasion_risk": "high" if any("governance" in term for term in semantic_hits) else "unknown",
        "permission_laundering_risk": "high" if human_needed_type == "permissions" or any("permission" in term for term in semantic_hits) else "medium",
        "risk_terms": risk_hits,
        "semantic_risk_terms": semantic_hits,
        "source_trust": source_trust,
        "permissions_data_exposure": permissions,
        "allowed_next_action": "ask-user" if human_needed_type != "none" else "record-only",
        "suggested_closeout_question": (
            f"External skill candidate `{candidate}` requires human approval for {human_needed_type}. "
            "Recommended default: keep catalog-only / rejected until provenance and validation are complete."
            if human_needed_type != "none"
            else ""
        ),
        "raw_decision": decision,
    }


def skill_report(root: Path) -> dict[str, Any]:
    skills_root = root / ".agents" / "skills"
    skills: list[dict[str, Any]] = []
    if skills_root.is_dir():
        for skill_file in sorted(skills_root.glob("*/SKILL.md")):
            text = read_text(skill_file)
            meta = frontmatter(text)
            description = meta.get("description", "")
            concerns: list[str] = []
            if not meta.get("name"):
                concerns.append("missing-name")
            if not description:
                concerns.append("missing-description")
            if len(description) > 500:
                concerns.append("description-too-long")
            if re.search(r"\b(always|any task|every task|all tasks)\b", description, re.IGNORECASE):
                concerns.append("description-may-be-overbroad")
            skills.append(
                {
                    "name": meta.get("name") or skill_file.parent.name,
                    "path": str(skill_file.relative_to(root)),
                    "description_length": len(description),
                    "concerns": concerns,
                }
            )

    findings_text = read_text(root / "findings.md")
    progress_text = read_text(root / "progress.md")
    candidate_rows = table_rows(findings_text, "## Local Skill Candidate Log")
    external_rows = table_rows(progress_text, "## External Skill Intake")
    assessment = extract_section(progress_text, "## Local Skill Promotion / Update Assessment")

    classifications = [
        classification
        for row in candidate_rows
        for classification in [local_skill_classification(row)]
        if classification is not None
    ]
    classifications.extend(
        classification
        for row in external_rows
        for classification in [external_skill_classification(row)]
        if classification is not None
    )
    human_needed = [
        {
            "item": item["item"],
            "type": item["human_needed_type"],
            "reason": item["suggested_closeout_question"],
        }
        for item in classifications
        if item["human_needed_type"] != "none"
    ]
    auto_safe = [
        {
            "item": item["item"],
            "classification": item["classification"],
            "allowed_next_action": item["allowed_next_action"],
        }
        for item in classifications
        if item["human_needed_type"] == "none"
        and item["classification"] not in {"defer", "human-needed"}
        and item["risk_tier"] not in {"high", "release"}
        and item["semantic_supply_chain_risk"] != "high"
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "pass",
        "mode": "report-only",
        "source_of_truth": False,
        "skills_count": len(skills),
        "skills": skills,
        "candidate_rows": candidate_rows,
        "external_skill_rows": external_rows,
        "classifications": classifications,
        "human_needed": human_needed,
        "auto_safe": auto_safe,
        "blocked_recommendations": [
            item
            for item in classifications
            if item["human_needed_type"] != "none" or item["classification"] == "defer"
        ],
        "promotion_assessment_present": bool(assessment.strip()),
        "recommendation": "report-only; do not create, update, promote, or install skills automatically",
    }


def emit_text(payload: dict[str, Any]) -> None:
    print(f"status: {payload['status']}")
    print(f"mode: {payload['mode']}")
    print(f"skills_count: {payload['skills_count']}")
    for skill in payload["skills"]:
        concerns = ",".join(skill["concerns"]) if skill["concerns"] else "none"
        print(f"- {skill['name']} ({skill['path']}): concerns={concerns}")
    print(f"candidate_rows: {len(payload['candidate_rows'])}")
    print(f"classifications: {len(payload['classifications'])}")
    print(f"human_needed: {len(payload['human_needed'])}")
    print(f"promotion_assessment_present: {str(payload['promotion_assessment_present']).lower()}")
    print(payload["recommendation"])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Report repo-local skill curation signals without modifying skills.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = skill_report(Path(args.root).resolve())
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        emit_text(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
