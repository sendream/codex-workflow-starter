#!/usr/bin/env python3
"""Mechanical claim bound: a PASS/COMPLETE command claim needs a run manifest or an explicit incomplete status.

This is M09. It is not a closeout ceremony and not a prompt slogan.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import markdown_document as md_doc
from run_manifest_contract import execution_outcome


MANIFEST_RE = re.compile(r"\.agent-state/runs/([A-Za-z0-9._-]+)/manifest\.json")
# This locates attempted run claims only, including malformed references.
MANIFEST_TOKEN_RE = re.compile(r"\.agent-state/runs/[^\s`|<>\"'\[\]]+")
# Extract from the target's syntax boundary, never from a manifest substring.
# Literal targets retain spaces and punctuation; link labels are not targets.
REFERENCE_TARGET_RE = re.compile(
    r"(?P<ticks>`+)(?P<code>.*?)(?P=ticks)"
    r"|\[[^\]\n]*\]\((?P<link>(?:[^()|\n]|\([^()|\n]*\))*)\)"
    r"|(?P<quote>[\"'])(?P<quoted>.*?)(?P=quote)"
    r"|<(?P<autolink>[^<>]*)>"
    r"|(?P<bare>[^\s`|<>\"'\[\]]+)"
)
COMMAND_EVIDENCE_SIGNAL_RE = re.compile(
    r"(\bpytest\b|\bpython3?\b|\bbash\b|\bsh\b|\bnpm\b|\bpnpm\b|\byarn\b|\bnode\b|\bgo\s+test\b|"
    r"\bmvn\b|\bgradle\b|\bcargo\b|\bgit\s+diff\b|\bpy_compile\b|run-workflow-evals|"
    r"verify-workflow-smoke|exit\s+0|terminal output|local stdout|\bstdout\b|\bstderr\b)",
    re.IGNORECASE,
)
TYPED_NON_RUN_REF_PREFIXES = (
    "commit-ref:",
    "push-ref:",
    "source-file:",
    "artifact:",
    "release-source:",
    "waiver:",
    "manual:",
)
EXPLICIT_INCOMPLETE = {
    "FAIL",
    "FAILED",
    "BLOCKED",
    "PENDING",
    "INCOMPLETE",
    "WAIVED",
    "NOT_APPLICABLE",
    "NOT-RUN",
    "NOT_RUN",
    "NOTRUN",
    "MANUAL",
}


def clean(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean(value).lower().replace(" ", "_").replace("/", "_")


def extract_table(markdown_text: str, heading: str) -> list[tuple[int, dict[str, str]]]:
    # Keep row locations, including for legacy tables without a separator.
    # Each active pipe block owns its header; another table cannot supply it.
    rows: list[tuple[int, dict[str, str]]] = []
    headers: list[str] = []
    text = md_doc.without_fenced_blocks(md_doc.section_text(markdown_text, heading))
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            headers = []
            continue
        cells = md_doc.table_parser.split_markdown_table_row(line)
        if not headers:
            headers = [normalize_key(cell) for cell in cells]
        elif not md_doc.table_parser.is_separator_row(cells) and len(cells) == len(headers):
            rows.append((line_number, dict(zip(headers, cells))))
    return rows


def has_run_manifest_reference(value: str) -> bool:
    # Malformed references still identify an attempted run claim to validate.
    return bool(MANIFEST_TOKEN_RE.search(clean(value)))


def has_typed_non_run_reference(value: str) -> bool:
    lowered = clean(value).lower()
    return any(prefix in lowered for prefix in TYPED_NON_RUN_REF_PREFIXES)


def has_durable_run_artifact(value: str) -> bool:
    cleaned = clean(value)
    return ".agents/runs/" in cleaned or bool(MANIFEST_RE.search(cleaned))


PASS_RESULT_RE = re.compile(r"^(?:pass(?:ed)?|complete(?:d)?|ok|success|0)(?:$|\s|:)", re.IGNORECASE)
LEGACY_ARTIFACT_RE = re.compile(r"\.agents/runs/[^\s`|<>]+")


def referenced_evidence(root: Path, value: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    references = set()
    for match in REFERENCE_TARGET_RE.finditer(value):
        reference = next(match.group(kind) for kind in ('code', 'link', 'quoted', 'autolink', 'bare')
                         if match.group(kind) is not None)
        if match.group('link') is not None:
            # Strip link syntax and an optional quoted title, not path text.
            destination = re.fullmatch(r'''(<[^<>]*>|[^\s<>]+)(?:\s+(?:"[^"]*"|'[^']*'))?''',
                                       reference.strip())
            if destination:
                reference = destination.group(1)
                if reference.startswith('<') and reference.endswith('>'):
                    reference = reference[1:-1]
        if '.agent-state/runs/' not in reference:
            continue
        if match.group('bare') is not None:
            reference = reference.removeprefix('manifest:')
            # Parentheses and trailing punctuation can wrap a prose path.
            # Within code, quotes, autolinks or link destinations they are literal.
            reference = reference.removeprefix('(')
            prose_target = reference.rstrip("),.;")
            if MANIFEST_RE.fullmatch(prose_target):
                reference = prose_target
        references.add(reference)
    if references:
        spec = importlib.util.spec_from_file_location(
            "claim_run_manifest_validator", Path(__file__).with_name("validate-run-manifest.py")
        )
        if spec is None or spec.loader is None:
            return ["run manifest validator unavailable"], []
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        for reference in sorted(references):
            if not MANIFEST_RE.fullmatch(reference):
                errors.append(f"invalid manifest reference (expected complete manifest.json path): {reference}")
                continue
            path = root / reference
            if ".." in Path(reference).parts or not validator.path_under(path, root):
                errors.append(f"unsafe manifest reference: {reference}")
                continue
            result = validator.validate_manifest(root, path, True, True)
            errors.extend(result["errors"])
            warnings.extend(result["warnings"])
            payload, _ = validator.load_json(path)
            if payload is not None:
                outcome, outcome_errors = execution_outcome(payload)
                if outcome != "pass":
                    errors.append(f"{reference}: PASS claim requires a successful run: {outcome}")
                    errors.extend(outcome_errors)
        return errors, warnings
    legacy = [match.group(0).rstrip("),.;]") for match in LEGACY_ARTIFACT_RE.finditer(value)]
    if not legacy:
        return ["command PASS must reference .agent-state/runs/<run_id>/manifest.json or durable run artifact"], []
    for reference in legacy:
        path = root / reference
        try:
            path.resolve().relative_to(root.resolve())
            if ".." in Path(reference).parts or not path.is_file():
                raise ValueError("not an existing regular artifact")
            with path.open("rb"):
                pass
        except (OSError, ValueError) as exc:
            errors.append(f"legacy artifact {reference} is unverified: {exc}")
    warnings.append("legacy durable artifact: existence/readability only; execution and stream hashes are unverified")
    return errors, warnings


def command_pass_rows(progress_text: str, root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    checked_rows = recognized_rows = failed_rows = skipped_rows = 0
    for section in ("Final Evidence Ledger", "Validation", "Acceptance Evidence"):
        section_text = md_doc.without_fenced_blocks(md_doc.section_text(progress_text, f"## {section}"))
        source_lines = section_text.splitlines()
        recognized_lines: set[int] = set()
        for line_number, row in extract_table(progress_text, f"## {section}"):
            if section == "Validation":
                label = clean(row.get("command", ""))
                status = clean(row.get("result", "") or row.get("status", ""))
                combined = " ".join((label, clean(row.get("artifact", "") or row.get("evidence", ""))))
            else:
                label = clean(row.get("acceptance_id", ""))
                status = clean(row.get("final_status", "") or row.get("status", ""))
                combined = " ".join(clean(row.get(key, "")) for key in
                                    ("supplemental_evidence", "evidence", "evidence_location", "artifact", "notes"))
            if label.lower() in {"", "not-needed", "待填写"}:
                continue
            if not (COMMAND_EVIDENCE_SIGNAL_RE.search(combined) or has_run_manifest_reference(combined)):
                continue
            recognized_rows += 1
            recognized_lines.add(line_number)
            if status.upper() in EXPLICIT_INCOMPLETE:
                skipped_rows += 1
                continue
            if not PASS_RESULT_RE.match(status):
                failed_rows += 1
                errors.append(f"{section} {label}: unverified/unsupported command result: {status or '<missing>'}")
                continue
            checked_rows += 1
            if has_typed_non_run_reference(combined) and not has_run_manifest_reference(combined):
                row_errors, row_warnings = ["command PASS cannot rely only on commit/source/artifact typed refs; add a run manifest"], []
            else:
                # Table cell cleaning removes code quotes. Resolve against the
                # original active row so literal suffixes cannot become prose.
                row_errors, row_warnings = referenced_evidence(root, source_lines[line_number - 1])
            if row_errors:
                failed_rows += 1
                errors.extend(f"{section} {label}: {error}" for error in row_errors)
            warnings.extend(row_warnings)
        # Check every unhandled active line, not only sections with zero rows.
        # Ordinary prose and fenced examples remain outside this contract.
        for line_number, line in enumerate(source_lines, 1):
            if (line_number not in recognized_lines and line.lstrip().startswith("|")
                    and (COMMAND_EVIDENCE_SIGNAL_RE.search(line) or has_run_manifest_reference(line))
                    and re.search(r"\b(?:pass(?:ed)?|complete(?:d)?|success|ok)\b|\|\s*0\s*\|", line, re.IGNORECASE)):
                recognized_rows += 1
                failed_rows += 1
                errors.append(f"{section} line {line_number}: unverified command claim in an unsupported table format")
    status = "fail" if errors else ("pass" if checked_rows else "not_applicable")
    return {"status": status, "recognized_rows": recognized_rows, "checked_rows": checked_rows,
            "failed_rows": failed_rows, "skipped_rows": skipped_rows, "errors": errors, "warnings": warnings}


def validate(progress_text: str, root: Path | None = None) -> dict[str, Any]:
    check = command_pass_rows(progress_text, root or Path.cwd())
    return {
        "status": "skipped" if check["status"] == "not_applicable" else check["status"],
        "errors": list(check["errors"]),
        "warnings": list(check["warnings"]),
        "checks": {"command_pass_evidence_manifest": check},
        "strict_required": False,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fail a PASS/COMPLETE command claim that is not bound to a run manifest or explicit incomplete status."
    )
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def emit_text(payload: dict[str, Any]) -> None:
    print(payload["status"])
    check = payload.get("checks", {}).get("command_pass_evidence_manifest", {})
    print(" ".join(f"{key}={check.get(key, 0)}" for key in
                   ("recognized_rows", "checked_rows", "failed_rows", "skipped_rows")))
    for warning in payload.get("warnings", []):
        print(f"warning: {warning}")
    for error in payload.get("errors", []):
        print(f"error: {error}")


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    progress_path = Path(args.progress)
    if not progress_path.is_absolute():
        progress_path = root / progress_path
    if not progress_path.is_file():
        payload = {"status": "fail", "errors": [f"progress not found: {progress_path}"], "warnings": [], "checks": {}}
    else:
        payload = validate(progress_path.read_text(encoding="utf-8"), root)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        emit_text(payload)
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
