#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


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
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = split_markdown_row(line)
        if header is None:
            header = [cell.lower().replace(" ", "_").replace("/", "_") for cell in cells]
            continue
        if is_separator_row(cells):
            continue
        if len(cells) == len(header):
            rows.append(dict(zip(header, cells)))
    return rows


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
    assessment = extract_section(progress_text, "## Local Skill Promotion / Update Assessment")

    return {
        "status": "pass",
        "skills_count": len(skills),
        "skills": skills,
        "candidate_rows": candidate_rows,
        "promotion_assessment_present": bool(assessment.strip()),
        "recommendation": "report-only; do not create, update, promote, or install skills automatically",
    }


def emit_text(payload: dict[str, Any]) -> None:
    print(f"status: {payload['status']}")
    print(f"skills_count: {payload['skills_count']}")
    for skill in payload["skills"]:
        concerns = ",".join(skill["concerns"]) if skill["concerns"] else "none"
        print(f"- {skill['name']} ({skill['path']}): concerns={concerns}")
    print(f"candidate_rows: {len(payload['candidate_rows'])}")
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
