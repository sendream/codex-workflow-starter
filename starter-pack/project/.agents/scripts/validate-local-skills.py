#!/usr/bin/env python3
"""Validate repo-local workflow skills against the Codex skill contract."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
ALLOWED_FRONTMATTER_KEYS = {"name", "description", "metadata", "license", "allowed-tools"}
DISALLOWED_AUX_FILES = {
    "README.md",
    "INSTALLATION_GUIDE.md",
    "QUICK_REFERENCE.md",
    "CHANGELOG.md",
}
STRICT_REQUIRED_SECTIONS = {
    "forbidden actions": "Forbidden Actions",
    "validation": "Validation",
    "references boundary": "References Boundary",
}
BROAD_TRIGGER_RE = re.compile(r"\b(always|every task|all tasks|any task)\b", re.IGNORECASE)
PROJECT_SPECIFIC_RE = re.compile(
    r"(/home/|/mnt/|/var/www/|/opt/|/srv/|[A-Za-z]:\\|\b\d{1,3}(?:\.\d{1,3}){3}\b|[\w.-]+\.(?:local|internal|lan|corp)\b)",
    re.IGNORECASE,
)


def parse_scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str, skill_md: Path) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    if not text.startswith("---\n"):
        return {}, [f"{skill_md}: missing YAML frontmatter"]

    match = re.match(r"^---\n(.*?)\n---\n?", text, re.DOTALL)
    if not match:
        return {}, [f"{skill_md}: invalid YAML frontmatter boundary"]

    data: dict[str, str] = {}
    for line_number, line in enumerate(match.group(1).splitlines(), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            continue
        if ":" not in line:
            errors.append(f"{skill_md}:{line_number}: unsupported frontmatter line")
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if key not in ALLOWED_FRONTMATTER_KEYS:
            allowed = ", ".join(sorted(ALLOWED_FRONTMATTER_KEYS))
            errors.append(f"{skill_md}:{line_number}: unexpected key '{key}' (allowed: {allowed})")
            continue
        data[key] = parse_scalar(value)

    return data, errors


def has_section(text: str, section_name: str) -> bool:
    pattern = re.compile(rf"^##+\s+{re.escape(section_name)}\s*$", re.IGNORECASE | re.MULTILINE)
    return bool(pattern.search(text))


def validate_skill(skill_dir: Path, *, strict_quality: bool = False) -> list[str]:
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir}: missing SKILL.md"]

    text = skill_md.read_text(encoding="utf-8")
    frontmatter, parse_errors = parse_frontmatter(text, skill_md)
    errors.extend(parse_errors)

    name = frontmatter.get("name", "").strip()
    description = frontmatter.get("description", "").strip()

    if not name:
        errors.append(f"{skill_md}: missing frontmatter field 'name'")
    elif not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        errors.append(f"{skill_md}: name must be lowercase hyphen-case")
    elif len(name) > MAX_NAME_LENGTH:
        errors.append(f"{skill_md}: name is longer than {MAX_NAME_LENGTH} characters")
    elif name != skill_dir.name:
        errors.append(f"{skill_md}: name '{name}' must match folder '{skill_dir.name}'")

    if not description:
        errors.append(f"{skill_md}: missing frontmatter field 'description'")
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"{skill_md}: description is longer than {MAX_DESCRIPTION_LENGTH} characters")
    elif "<" in description or ">" in description:
        errors.append(f"{skill_md}: description must not contain angle brackets")
    elif strict_quality and BROAD_TRIGGER_RE.search(description):
        errors.append(f"{skill_md}: description must not use broad always-on trigger language")

    if strict_quality:
        for section_key, section_label in STRICT_REQUIRED_SECTIONS.items():
            if not has_section(text, section_label):
                errors.append(f"{skill_md}: missing required section '{section_label}'")
        if PROJECT_SPECIFIC_RE.search(text):
            errors.append(f"{skill_md}: project-specific literal must live in .agents/references, not SKILL.md")

    for filename in DISALLOWED_AUX_FILES:
        if (skill_dir / filename).exists():
            errors.append(f"{skill_dir / filename}: auxiliary docs do not belong in a skill")

    return errors


def skill_dirs(root: Path) -> list[Path]:
    skills_root = root / ".agents" / "skills"
    if not skills_root.is_dir():
        return []
    return sorted(path.parent for path in skills_root.glob("*/SKILL.md"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root_arg", nargs="?", help="Project root containing .agents/skills")
    parser.add_argument("--root", dest="root_opt", help="Project root containing .agents/skills")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--strict-quality",
        action="store_true",
        help="Enforce trigger, forbidden action, validation, references-boundary, and project-literal quality checks.",
    )
    args = parser.parse_args(argv)

    root_value = args.root_opt or args.root_arg or "."
    root = Path(root_value).resolve()
    dirs = skill_dirs(root)
    if not dirs:
        result = {
            "status": "fail",
            "root": str(root),
            "strict_quality": args.strict_quality,
            "checked_skills": 0,
            "errors": [f"no repo-local skills found under {root}/.agents/skills"],
        }
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print(f"fail: {result['errors'][0]}", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    passed: list[str] = []
    for directory in dirs:
        errors = validate_skill(directory, strict_quality=args.strict_quality)
        if errors:
            all_errors.extend(errors)
        else:
            passed.append(str(directory.relative_to(root)))
            if args.format == "text":
                print(f"pass: skill contract {directory.relative_to(root)}")

    result = {
        "status": "fail" if all_errors else "pass",
        "root": str(root),
        "strict_quality": args.strict_quality,
        "checked_skills": len(dirs),
        "passed": passed,
        "errors": all_errors,
    }
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for error in all_errors:
            print(f"fail: {error}", file=sys.stderr)

    if all_errors:
        return 1

    if args.format == "text":
        print(f"pass: validated {len(dirs)} repo-local skill(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
