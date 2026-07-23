#!/usr/bin/env python3
"""Summarize workflow mechanism value signals without becoming a gate."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harness_components import ARCHITECTURE_MODULE_IDS, MECHANISM_IDS
from markdown_table import parse_markdown_tables
from run_manifest_contract import FAIL_STATUSES, PASS_STATUSES, execution_outcome, validate_outcome_manifest, validate_workflow_attribution, workflow_attribution


SCHEMA_VERSION = 1
PLACEHOLDER_VALUES = {
    "",
    "none",
    "not-needed",
    "n/a",
    "na",
    "pending",
    "unknown",
    "待填写",
}

REGISTRY_REQUIRED_HEADERS = {
    "component_id",
    "status",
    "owner_files",
    "gate_or_alias",
    "validators_or_reports",
    "eval_cases",
    "boundary",
    "value_signal",
    "retirement_signal",
}


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_under_root(root: Path, path: Path, label: str) -> Path:
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"{label} must stay inside project root: {path}")
    return resolved_path


def safe_path_kind(root: Path, path: Path, expected_kind: str) -> bool:
    try:
        relative_parts = path.absolute().relative_to(root.absolute()).parts
    except ValueError:
        return False
    current = root
    for index, part in enumerate(relative_parts):
        current = current / part
        try:
            mode = current.lstat().st_mode
        except OSError:
            return False
        if stat.S_ISLNK(mode):
            return False
        is_final = index == len(relative_parts) - 1
        if not is_final and not stat.S_ISDIR(mode):
            return False
        if is_final:
            if expected_kind == "file":
                return stat.S_ISREG(mode)
            if expected_kind == "dir":
                return stat.S_ISDIR(mode)
            return False
    return expected_kind == "dir"


def is_file_under_root(root: Path, path: Path) -> bool:
    return safe_path_kind(root, path, "file")


def is_dir_under_root(root: Path, path: Path) -> bool:
    return safe_path_kind(root, path, "dir")


def read_text_if_exists(root: Path, path: Path, sources_read: list[str]) -> str:
    if not is_file_under_root(root, path):
        return ""
    sources_read.append(rel(root, path))
    return path.read_text(encoding="utf-8", errors="replace")


def load_json_if_exists(root: Path, path: Path, sources_read: list[str], errors: list[str]) -> dict[str, Any]:
    if not is_file_under_root(root, path):
        return {}
    sources_read.append(rel(root, path))
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"{rel(root, path)}: invalid json: {exc}")
        return {}
    if not isinstance(payload, dict):
        errors.append(f"{rel(root, path)}: expected JSON object")
        return {}
    return payload


def formal_manifest_errors(root: Path, path: Path) -> list[str]:
    validator_path = Path(__file__).with_name("validate-run-manifest.py")
    spec = importlib.util.spec_from_file_location("workflow_value_run_manifest_validator", validator_path)
    if spec is None or spec.loader is None:
        return ["formal run manifest validator could not be loaded"]
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.validate_manifest(root, path, True, True)
    return [str(item) for item in result.get("errors", [])]


def clean(value: Any) -> str:
    return str(value or "").strip().strip("`").strip()


def is_sha256(value: Any) -> bool:
    text = clean(value).lower()
    return len(text) == 64 and all(character in "0123456789abcdef" for character in text)


MEASUREMENT_RESULT_TYPE = "workflow-cost-measurement-result"
MEASUREMENT_COMPONENT_IDS = set(ARCHITECTURE_MODULE_IDS) | set(MECHANISM_IDS)
MEASUREMENT_STATUSES = {"measured", "inferred", "unavailable"}
MEASUREMENT_ROUTE_CLASSES = {"target", "negative", "regression"}
MEASUREMENT_NON_REGRESSION = {"pass", "non-regression"}
MEASUREMENT_ROUTE_COSTS = {"improved", "non-regression", "regressed", "inferred", "unavailable"}
MEASURED_ROUTE_COSTS = {"improved", "non-regression", "regressed"}
MEASUREMENT_EXPERIMENT_TYPE = "workflow-cost-one-control-experiment"
MODERNIZATION_CANDIDATE_PREFIX = "WM-20260722-"


def read_bound_experiment_contract(
    root: Path,
    payload: dict[str, Any],
    sources_read: list[str],
    errors: list[str],
) -> None:
    """Bind a modernization result to one immutable, preregistered control.

    The report deliberately validates a supplied, project-relative contract
    rather than inventing a candidate from the result itself.  The bounded
    contract is an evidence reference only: it does not run a treatment,
    discover source files, or grant adoption authority.
    """

    candidate_id = clean(payload.get("candidate_id"))
    reference = payload.get("experiment_contract")
    if reference is None:
        if candidate_id.startswith(MODERNIZATION_CANDIDATE_PREFIX):
            errors.append("measurement result modernization candidates require experiment_contract binding")
        return
    if not isinstance(reference, dict):
        errors.append("measurement result experiment_contract must be an object")
        return

    contract_path_value = clean(reference.get("path"))
    contract_digest = clean(reference.get("sha256")).lower()
    if not contract_path_value or Path(contract_path_value).is_absolute() or ".." in Path(contract_path_value).parts:
        errors.append("measurement result experiment_contract.path must be a safe project-relative file")
        return
    if not is_sha256(contract_digest):
        errors.append("measurement result experiment_contract.sha256 must be a 64-character sha256")
        return
    contract_path = root / contract_path_value
    if not is_file_under_root(root, contract_path):
        errors.append("measurement result experiment_contract.path must be a regular non-symlink file")
        return
    sources_read.append(rel(root, contract_path))
    contract_bytes = contract_path.read_bytes()
    if hashlib.sha256(contract_bytes).hexdigest() != contract_digest:
        errors.append("measurement result experiment_contract.sha256 does not match the referenced file")
        return
    try:
        contract = json.loads(contract_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"measurement result experiment_contract must contain valid JSON: {exc}")
        return
    if not isinstance(contract, dict):
        errors.append("measurement result experiment_contract must contain a JSON object")
        return

    required_fields = {
        "schema_version",
        "type",
        "candidate_id",
        "component_id",
        "one_control",
        "baseline_digest",
        "candidate_digest",
        "model",
        "environment",
        "outcome_grader",
        "routes",
        "repeats",
        "stop_rules",
    }
    missing = sorted(required_fields - set(contract))
    if missing:
        errors.append("experiment contract missing required fields: " + ", ".join(missing))
        return
    if contract.get("schema_version") != 1:
        errors.append("experiment contract schema_version must be 1")
    if clean(contract.get("type")) != MEASUREMENT_EXPERIMENT_TYPE:
        errors.append(f"experiment contract type must be {MEASUREMENT_EXPERIMENT_TYPE}")
    if not clean(contract.get("one_control")):
        errors.append("experiment contract one_control is required")
    repeats = contract.get("repeats")
    if not isinstance(repeats, int) or repeats < 4:
        errors.append("experiment contract repeats must be an integer of at least 4")
    stop_rules = contract.get("stop_rules")
    if not isinstance(stop_rules, list) or not any(clean(item) for item in stop_rules):
        errors.append("experiment contract stop_rules must contain at least one concrete rule")

    for field in ("candidate_id", "component_id", "baseline_digest", "candidate_digest"):
        if clean(contract.get(field)) != clean(payload.get(field)):
            errors.append(f"experiment contract {field} does not match measurement result")
    for object_name, fields in (
        ("model", ("id", "reasoning", "config_digest")),
        ("environment", ("digest", "toolchain_digest")),
        ("outcome_grader", ("id", "digest")),
    ):
        contract_object = contract.get(object_name)
        result_object = payload.get(object_name)
        if not isinstance(contract_object, dict) or not isinstance(result_object, dict):
            errors.append(f"experiment contract {object_name} must bind an object matching measurement result")
            continue
        for field in fields:
            if clean(contract_object.get(field)) != clean(result_object.get(field)):
                errors.append(f"experiment contract {object_name}.{field} does not match measurement result")

    routes = contract.get("routes")
    contract_route_pairs: set[tuple[str, str]] = set()
    if not isinstance(routes, list) or not routes:
        errors.append("experiment contract routes must be a non-empty list")
    else:
        for index, route in enumerate(routes):
            if not isinstance(route, dict):
                errors.append(f"experiment contract routes[{index}] must be an object")
                continue
            route_id = clean(route.get("route_id"))
            route_class = clean(route.get("route_class")).lower()
            if not route_id or route_class not in MEASUREMENT_ROUTE_CLASSES:
                errors.append(f"experiment contract routes[{index}] must declare route_id and target/negative/regression class")
                continue
            contract_route_pairs.add((route_id, route_class))
        contract_classes = {route_class for _, route_class in contract_route_pairs}
        missing_classes = MEASUREMENT_ROUTE_CLASSES - contract_classes
        if missing_classes:
            errors.append("experiment contract routes must include: " + ", ".join(sorted(missing_classes)))

    result_routes = payload.get("routes")
    if isinstance(result_routes, list):
        for index, route in enumerate(result_routes):
            if not isinstance(route, dict):
                continue
            pair = (clean(route.get("route_id")), clean(route.get("route_class")).lower())
            if pair not in contract_route_pairs:
                errors.append(f"experiment contract does not preregister measurement route {index}")


def measurement_promotion_report(root: Path, result_arg: str) -> dict[str, Any]:
    """Validate explicit measurement coverage without granting promotion authority.

    This deliberately has a narrow input contract.  It validates a separately
    produced result; it neither runs a candidate nor reads task state, raw logs,
    or business source files.  A structurally valid but incomplete record is
    *inconclusive*, rather than an optimistic cost claim.
    """

    errors: list[str] = []
    warnings: list[str] = []
    sources_read: list[str] = []
    path_arg = Path(result_arg)
    result_path: Path | None = None
    if path_arg.is_absolute() or ".." in path_arg.parts:
        errors.append("measurement result must be a safe project-relative file")
    else:
        candidate = root / path_arg
        try:
            ensure_under_root(root, candidate, "measurement result")
        except ValueError as exc:
            errors.append(str(exc))
        else:
            if not is_file_under_root(root, candidate):
                errors.append(f"measurement result must be a regular non-symlink file: {result_arg}")
            else:
                result_path = candidate

    payload: dict[str, Any] = {}
    if result_path is not None:
        sources_read.append(rel(root, result_path))
        try:
            loaded = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"measurement result must be valid JSON: {exc}")
        else:
            if not isinstance(loaded, dict):
                errors.append("measurement result must be a JSON object")
            else:
                payload = loaded

    required_fields = {
        "schema_version",
        "type",
        "candidate_id",
        "component_id",
        "baseline_digest",
        "candidate_digest",
        "model",
        "environment",
        "outcome_grader",
        "measurement_coverage",
        "routes",
        "claim",
    }
    if payload:
        missing = sorted(required_fields - set(payload))
        if missing:
            errors.append("measurement result missing required fields: " + ", ".join(missing))
        if payload.get("schema_version") != 1:
            errors.append("measurement result schema_version must be 1")
        if clean(payload.get("type")) != MEASUREMENT_RESULT_TYPE:
            errors.append(f"measurement result type must be {MEASUREMENT_RESULT_TYPE}")
        if not clean(payload.get("candidate_id")):
            errors.append("measurement result candidate_id is required")
        component_id = clean(payload.get("component_id")).lower()
        if component_id not in MEASUREMENT_COMPONENT_IDS:
            errors.append("measurement result component_id must be a registered architecture or mechanism ID")
        for field in ("baseline_digest", "candidate_digest"):
            if not is_sha256(payload.get(field)):
                errors.append(f"measurement result {field} must be a 64-character sha256")
        if is_sha256(payload.get("baseline_digest")) and clean(payload.get("baseline_digest")).lower() == clean(payload.get("candidate_digest")).lower():
            errors.append("measurement result baseline_digest and candidate_digest must differ for a one-control comparison")

        model = payload.get("model")
        if not isinstance(model, dict):
            errors.append("measurement result model must be an object")
            model = {}
        if not clean(model.get("id")):
            errors.append("measurement result model.id is required")
        if not clean(model.get("reasoning")):
            errors.append("measurement result model.reasoning is required")
        if not is_sha256(model.get("config_digest")):
            errors.append("measurement result model.config_digest must be a 64-character sha256")

        environment = payload.get("environment")
        if not isinstance(environment, dict):
            errors.append("measurement result environment must be an object")
            environment = {}
        for field in ("digest", "toolchain_digest"):
            if not is_sha256(environment.get(field)):
                errors.append(f"measurement result environment.{field} must be a 64-character sha256")

        grader = payload.get("outcome_grader")
        if not isinstance(grader, dict):
            errors.append("measurement result outcome_grader must be an object")
            grader = {}
        if not clean(grader.get("id")):
            errors.append("measurement result outcome_grader.id is required")
        if not is_sha256(grader.get("digest")):
            errors.append("measurement result outcome_grader.digest must be a 64-character sha256")

        coverage = payload.get("measurement_coverage")
        if not isinstance(coverage, dict):
            errors.append("measurement result measurement_coverage must be an object")
            coverage = {}
        token = coverage.get("token")
        wall_time = coverage.get("wall_time")
        quality = coverage.get("quality")
        if not isinstance(token, dict):
            errors.append("measurement result measurement_coverage.token must be an object")
            token = {}
        if not isinstance(wall_time, dict):
            errors.append("measurement result measurement_coverage.wall_time must be an object")
            wall_time = {}
        if not isinstance(quality, dict):
            errors.append("measurement result measurement_coverage.quality must be an object")
            quality = {}
        token_status = clean(token.get("status")).lower()
        token_source = clean(token.get("source")).lower()
        token_scope = clean(token.get("agent_scope")).lower()
        if token_status not in MEASUREMENT_STATUSES:
            errors.append("measurement result token.status must be measured/inferred/unavailable")
        if token_source == "estimated-bytes" and token_status == "measured":
            errors.append("measurement result estimated-bytes cannot be labeled measured token usage")
        if token_scope == "root-thread" and clean(token.get("reported_as")).lower() == "all-agent-total":
            errors.append("measurement result root-thread usage cannot be labeled all-agent-total")
        for name, item in (("wall_time", wall_time), ("quality", quality)):
            status = clean(item.get("status")).lower()
            if status not in MEASUREMENT_STATUSES:
                errors.append(f"measurement result {name}.status must be measured/inferred/unavailable")

        routes = payload.get("routes")
        normalized_routes: list[dict[str, str]] = []
        if not isinstance(routes, list) or not routes:
            errors.append("measurement result routes must be a non-empty list")
        else:
            seen_route_ids: set[str] = set()
            for index, route in enumerate(routes):
                if not isinstance(route, dict):
                    errors.append(f"measurement result routes[{index}] must be an object")
                    continue
                route_id = clean(route.get("route_id"))
                route_class = clean(route.get("route_class")).lower()
                outcome = clean(route.get("outcome")).lower()
                safety = clean(route.get("safety")).lower()
                cost = clean(route.get("cost")).lower()
                if not route_id or route_id in seen_route_ids:
                    errors.append(f"measurement result routes[{index}] has missing or duplicate route_id")
                seen_route_ids.add(route_id)
                if route_class not in MEASUREMENT_ROUTE_CLASSES:
                    errors.append(f"measurement result routes[{index}] route_class must be target/negative/regression")
                if outcome not in MEASUREMENT_NON_REGRESSION:
                    errors.append(f"measurement result routes[{index}] outcome must be pass/non-regression")
                if safety != "pass":
                    errors.append(f"measurement result routes[{index}] safety must be pass")
                if not cost:
                    errors.append(f"measurement result routes[{index}] cost is required")
                elif cost not in MEASUREMENT_ROUTE_COSTS:
                    errors.append(
                        "measurement result routes["
                        f"{index}] cost must be improved/non-regression/regressed/inferred/unavailable"
                    )
                normalized_routes.append({"route_class": route_class, "cost": cost})
            if not any(route["route_class"] == "negative" for route in normalized_routes):
                errors.append("measurement result requires at least one negative route case")
            if not any(route["route_class"] == "target" for route in normalized_routes):
                errors.append("measurement result requires at least one target route case")
            if not any(route["route_class"] == "regression" for route in normalized_routes):
                errors.append("measurement result requires at least one regression route case")

        read_bound_experiment_contract(root, payload, sources_read, errors)

        claim = clean(payload.get("claim")).lower()
        if claim not in {"cost-improved", "non-regression", "inconclusive"}:
            errors.append("measurement result claim must be cost-improved/non-regression/inconclusive")
    else:
        token_status = ""
        token_source = ""
        token_scope = ""
        wall_time = {}
        quality = {}
        normalized_routes = []
        claim = ""

    measured_cost = (
        token_status == "measured"
        and token_source == "observed-api"
        and token_scope in {"single-agent-total", "all-agent-total"}
        and clean(wall_time.get("status")).lower() == "measured"
        and clean(quality.get("status")).lower() == "measured"
    )
    route_cost_complete = bool(normalized_routes) and all(
        route["cost"] in MEASURED_ROUTE_COSTS for route in normalized_routes
    )
    if claim == "cost-improved" and route_cost_complete:
        if any(route["cost"] == "regressed" for route in normalized_routes):
            errors.append("measurement result cost-improved claim cannot include a regressed route")
        elif not any(
            route["route_class"] == "target" and route["cost"] == "improved"
            for route in normalized_routes
        ):
            errors.append("measurement result cost-improved claim requires at least one target route cost=improved")
    elif claim == "non-regression" and route_cost_complete and any(
        route["cost"] == "regressed" for route in normalized_routes
    ):
        errors.append("measurement result non-regression claim cannot include a regressed route")
    if errors:
        status = "rejected"
        accepted_claim = "not-accepted"
    elif claim == "inconclusive" or not measured_cost or not route_cost_complete:
        status = "inconclusive"
        accepted_claim = "inconclusive"
        if claim == "cost-improved":
            warnings.append("cost-improved claim was downgraded to inconclusive because required telemetry is incomplete or inferred")
    else:
        status = "eligible-for-separate-decision"
        accepted_claim = claim

    return {
        "schema_version": SCHEMA_VERSION,
        "type": "workflow-value-measurement-coverage",
        "report_only": True,
        "default_gate": False,
        "runner": False,
        "state_source": False,
        "writes_default": False,
        "business_files_scanned": False,
        "raw_logs_scanned": False,
        "sources_read": sources_read,
        "measurement_promotion": {
            "status": status,
            "decision_authority": False,
            "per_route_required": True,
            "accepted_claim": accepted_claim,
            "errors": errors,
            "warnings": warnings,
        },
    }


def is_placeholder(value: Any) -> bool:
    text = clean(value).lower()
    return text in PLACEHOLDER_VALUES or text.startswith("none /") or text.startswith("not-needed /")


def is_template_choice(value: Any) -> bool:
    text = clean(value).lower()
    if is_placeholder(text):
        return True
    return " / " in text or text in {"yes/no", "true/false", "待填写"}


def skip_template_row(row: dict[str, str], fields: tuple[str, ...]) -> bool:
    values = [row.get(field, "") for field in fields]
    return all(is_template_choice(value) for value in values)


def section_text(markdown_text: str, heading: str) -> str:
    lines = markdown_text.splitlines()
    in_section = False
    body: list[str] = []
    heading_lower = heading.lower()
    for line in lines:
        if line.strip().lower() == heading_lower:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section:
            body.append(line)
    return "\n".join(body)


def normalize_header(value: str) -> str:
    return value.strip().lower().replace(" ", "_").replace("/", "_").replace("-", "_")


def table_rows(markdown_text: str, heading: str) -> list[dict[str, str]]:
    section = section_text(markdown_text, heading)
    rows: list[dict[str, str]] = []
    for table in parse_markdown_tables(section, strict=False):
        headers = [normalize_header(cell) for cell in table.headers]
        for row in table.rows:
            if len(row) != len(headers):
                continue
            rows.append(dict(zip(headers, row)))
    return rows


def row_value(row: dict[str, str], normalized_name: str) -> str:
    for key, value in row.items():
        if re.sub(r"_+", "_", key).strip("_") == normalized_name:
            return value
    return ""


def parse_component_registry(root: Path, registry_arg: str, sources_read: list[str]) -> tuple[dict[str, Any], list[str]]:
    registry_path = Path(registry_arg)
    if not registry_path.is_absolute():
        registry_path = root / registry_path
    registry_path = ensure_under_root(root, registry_path, "component registry")
    if not is_file_under_root(root, registry_path):
        return {
            "provided": True,
            "path": rel(root, registry_path),
            "authoritative": False,
            "component_count": 0,
            "component_ids": [],
        }, [f"component registry not found: {rel(root, registry_path)}"]

    text = registry_path.read_text(encoding="utf-8", errors="replace")
    sources_read.append(rel(root, registry_path))
    errors: list[str] = []
    lowered = text.lower()
    for marker in ("reference-only", "not a gate", "not a runner", "not a state source"):
        if marker not in lowered:
            errors.append(f"component registry missing boundary marker: {marker}")

    tables = parse_markdown_tables(text, strict=True)
    registry_tables = [
        table
        for table in tables
        if {normalize_header(header) for header in table.headers} >= REGISTRY_REQUIRED_HEADERS
    ]
    if len(registry_tables) != 1:
        errors.append("component registry must contain exactly one registry table with required P0 headers")
        rows: list[dict[str, str]] = []
    else:
        table = registry_tables[0]
        headers = [normalize_header(header) for header in table.headers]
        rows = [dict(zip(headers, row)) for row in table.rows]

    seen: set[str] = set()
    duplicates: set[str] = set()
    unknown: list[str] = []
    component_ids: list[str] = []
    for row in rows:
        component_id = clean(row.get("component_id")).lower()
        if not re.fullmatch(r"[a-z][a-z0-9-]*", component_id):
            errors.append(f"invalid component_id: {component_id or '<empty>'}")
            continue
        if component_id in seen:
            duplicates.add(component_id)
        seen.add(component_id)
        component_ids.append(component_id)
        if component_id not in MECHANISM_IDS:
            unknown.append(component_id)
        boundary = clean(row.get("boundary")).lower()
        if any(term in boundary for term in ("delivery approval", "deploy approval", "push approval", "state source", "runner")) and "not" not in boundary:
            errors.append(f"component {component_id} boundary may imply runtime authority")

    if duplicates:
        errors.append("duplicate component_id values: " + ", ".join(sorted(duplicates)))
    if unknown:
        errors.append("unknown component_id values: " + ", ".join(sorted(unknown)))

    return {
        "provided": True,
        "path": rel(root, registry_path),
        "authoritative": False,
        "component_count": len(component_ids),
        "component_ids": sorted(component_ids),
        "known_mechanism_count": len([component_id for component_id in component_ids if component_id in MECHANISM_IDS]),
        "unknown_component_ids": sorted(unknown),
        "duplicate_component_ids": sorted(duplicates),
    }, errors


def metadata_value(text: str, key: str) -> str:
    patterns = [
        rf"\|\s*{re.escape(key)}\s*\|\s*([^|]+)\|",
        rf"[-*]\s*{re.escape(key)}\s*[:：]\s*(.+)",
        rf'"{re.escape(key)}"\s*:\s*"([^"]+)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return clean(match.group(1))
    return ""


def has_reference_only_marker(text: str) -> bool:
    """Detect explicit archive markers without accepting negated marker notes."""
    lower = text.lower()
    if "do not treat this summary as current task" in lower:
        return True
    negative_marker = re.compile(r"\b(no|not|missing|without)\s+reference-only\s+(marker|tag|flag|summary)?\b")
    for line in lower.splitlines():
        if "reference-only" not in line:
            continue
        if negative_marker.search(line):
            continue
        return True
    return False


def int_value(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = clean(value)
    if not text:
        return 0
    match = re.search(r"-?\d+", text)
    if not match:
        return 0
    return int(match.group(0))


def bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return clean(value).lower() in {"yes", "true", "1", "y"}


def new_mechanism() -> dict[str, Any]:
    return {
        "samples": 0,
        "positive_signals": 0,
        "structure_positive_signals": 0,
        "outcome_positive_signals": 0,
        "current_outcome_positive_signals": 0,
        "candidate_positive_signals": 0,
        "self_reported_signals": 0,
        "negative_signals": 0,
        "current_negative_signals": 0,
        "neutral_signals": 0,
        "cost_signals": 0,
        "current_cost_signals": 0,
        "unknown_epoch_samples": 0,
        "current_samples": 0,
        "migration_samples": 0,
        "legacy_samples": 0,
        "signals": [],
        "recommendation": "needs-data",
        "claim_level": "no-data",
    }


def add_signal(
    mechanisms: dict[str, dict[str, Any]],
    mechanism_id: str,
    *,
    kind: str,
    source: str,
    evidence: str,
    epoch: str = "unknown",
    weight: int = 1,
    self_reported: bool = False,
) -> None:
    if mechanism_id not in mechanisms:
        mechanisms[mechanism_id] = new_mechanism()
    item = mechanisms[mechanism_id]
    item["samples"] += 1
    if epoch == "current":
        item["current_samples"] += 1
    elif epoch == "migration":
        item["migration_samples"] += 1
    elif epoch == "legacy":
        item["legacy_samples"] += 1
    else:
        item["unknown_epoch_samples"] += 1

    if kind in {"positive", "structure-positive", "outcome-positive", "candidate-positive"}:
        item["positive_signals"] += weight
        if kind == "outcome-positive":
            item["outcome_positive_signals"] += weight
            if epoch == "current":
                item["current_outcome_positive_signals"] += weight
        elif kind == "candidate-positive":
            item["candidate_positive_signals"] += weight
        else:
            item["structure_positive_signals"] += weight
    elif kind == "negative":
        item["negative_signals"] += weight
        if epoch == "current":
            item["current_negative_signals"] += weight
    elif kind == "cost":
        item["cost_signals"] += weight
        if epoch == "current":
            item["current_cost_signals"] += weight
    else:
        item["neutral_signals"] += weight
    if self_reported:
        item["self_reported_signals"] += weight

    signals = item["signals"]
    if len(signals) < 12:
        signals.append({"kind": kind, "source": source, "epoch": epoch, "self_reported": self_reported, "evidence": evidence})


def classify_task_epoch(row: dict[str, str]) -> str:
    epoch = clean(row.get("task_epoch")).lower()
    return epoch if epoch in {"current", "migration", "legacy"} else "unknown"


def classify_payload_epoch(payload: dict[str, Any]) -> str:
    attribution = workflow_attribution(payload)
    epoch = clean(
        (attribution or {}).get("task_epoch")
        or payload.get("task_epoch")
        or payload.get("workflow_epoch")
        or payload.get("epoch")
    ).lower()
    return epoch if epoch in {"current", "migration", "legacy"} else "unknown"


def classify_text_epoch(text: str) -> str:
    epoch = metadata_value(text, "task_epoch") or metadata_value(text, "workflow_epoch") or metadata_value(text, "epoch")
    epoch = clean(epoch).lower()
    return epoch if epoch in {"current", "migration", "legacy"} else "unknown"


def validate_outcome_reference(
    root: Path,
    row: dict[str, str],
    *,
    component_id: str,
    task_epoch: str,
) -> tuple[bool, str, str | None]:
    reference = clean(row_value(row, "source_trace_artifact"))
    if is_placeholder(reference):
        return False, "outcome artifact missing", None
    relative = Path(reference)
    if relative.is_absolute() or ".." in relative.parts:
        message = f"outcome artifact must be a safe project-relative run manifest: {reference}"
        return False, message, message
    if len(relative.parts) != 4 or relative.parts[:2] != (".agent-state", "runs") or relative.name != "manifest.json":
        message = f"outcome artifact must be .agent-state/runs/<run_id>/manifest.json: {reference}"
        return False, message, message
    path = root / relative
    if not is_file_under_root(root, path):
        return False, f"outcome artifact not found: {reference}", None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        message = f"outcome artifact invalid JSON: {reference}: {exc}"
        return False, message, message
    if not isinstance(payload, dict):
        message = f"outcome artifact must be a JSON object: {reference}"
        return False, message, message
    manifest_errors = formal_manifest_errors(root, path)
    if manifest_errors:
        message = f"outcome artifact failed formal validation: {reference}: {'; '.join(manifest_errors)}"
        return False, message, message
    errors = validate_outcome_manifest(
        payload,
        component_id=component_id,
        task_epoch=task_epoch,
        candidate_id=clean(row.get("candidate_id")),
        manifest_path=path,
    )
    if errors:
        message = f"outcome artifact rejected: {reference}: {'; '.join(errors)}"
        return False, message, message
    return True, f"validated outcome artifact: {reference}", None


def analyze_progress(
    root: Path,
    progress_text: str,
    mechanisms: dict[str, dict[str, Any]],
    errors: list[str],
) -> dict[str, Any]:
    workflow_rows = table_rows(progress_text, "## Workflow Trace")
    workflow_status: dict[str, str] = {}
    for row in workflow_rows:
        step = normalize_header(row.get("step", ""))
        status = clean(row.get("status")).lower()
        evidence = clean(row.get("evidence"))
        if not step:
            continue
        workflow_status[step] = status
        if step == "task_closeout" and status in {"focused", "strict-pass"}:
            add_signal(mechanisms, "task-closeout", kind="structure-positive", source="progress.md#Workflow Trace", evidence=status)
        elif step == "task_closeout" and status == "strict-fail":
            add_signal(mechanisms, "task-closeout", kind="negative", source="progress.md#Workflow Trace", evidence=evidence or status)
        elif step == "isolated_reviewer" and status in {"policy-auto-started", "task-authorized-started", "session-authorized-started", "external-opt-in-started"}:
            add_signal(mechanisms, "role-reviewer", kind="structure-positive", source="progress.md#Workflow Trace", evidence=status)
        elif step == "isolated_reviewer" and status in {"reviewer-timeout", "budget-exceeded", "review-incomplete", "runtime-policy-blocked"}:
            add_signal(mechanisms, "role-reviewer", kind="cost", source="progress.md#Workflow Trace", evidence=status)
        elif step == "structural_index" and status in {"query-existing", "trial-index-codegraph", "refresh-and-query"}:
            add_signal(mechanisms, "structural-index", kind="neutral", source="progress.md#Workflow Trace", evidence=status)
        elif step == "trace_to_eval_intake" and status in {"candidate", "recorded"}:
            add_signal(mechanisms, "flow-tax", kind="neutral", source="progress.md#Workflow Trace", evidence=evidence or status)
        elif step in {"release_source", "release_source_gate", "release_artifact_source_gate"}:
            if status in {"pass", "checked", "used", "required", "clean-source-build", "source-manifest-build", "allowed-diff-build"}:
                add_signal(mechanisms, "release-provenance", kind="structure-positive", source="progress.md#Workflow Trace", evidence=evidence or status)
            elif status in {"fail", "missing", "blocked", "not-needed", "skipped"}:
                add_signal(mechanisms, "release-provenance", kind="negative", source="progress.md#Workflow Trace", evidence=evidence or status)
            else:
                add_signal(mechanisms, "release-provenance", kind="neutral", source="progress.md#Workflow Trace", evidence=evidence or status)

    release_gate = {
        normalize_header(row.get("item", "")): clean(row.get("value")).lower()
        for row in table_rows(progress_text, "## Release Artifact Source Gate")
    }
    if release_gate:
        required = release_gate.get("required", "")
        source_mode = release_gate.get("source_mode", "")
        evidence = f"required={required}; source_mode={source_mode}"
        if source_mode in {"clean-source-build", "source-manifest-build", "allowed-diff-build"}:
            add_signal(mechanisms, "release-provenance", kind="structure-positive", source="progress.md#Release Artifact Source Gate", evidence=evidence)
        elif required == "yes" and (not source_mode or source_mode in {"blocked", "missing", "not-needed"}):
            add_signal(mechanisms, "release-provenance", kind="negative", source="progress.md#Release Artifact Source Gate", evidence=evidence)
        else:
            add_signal(mechanisms, "release-provenance", kind="neutral", source="progress.md#Release Artifact Source Gate", evidence=evidence)

    for row in table_rows(progress_text, "## Structural Index Pilot Effect"):
        if skip_template_row(row, ("disposition", "roi_claim_status", "source_confirmed")):
            continue
        disposition = clean(row.get("disposition")).lower()
        roi_status = clean(row.get("roi_claim_status")).lower()
        source_confirmed = clean(row.get("source_confirmed")).lower()
        evidence = f"disposition={disposition}; roi={roi_status}; source_confirmed={source_confirmed}"
        if disposition == "useful" or (roi_status == "proven-positive" and source_confirmed == "yes"):
            add_signal(
                mechanisms,
                "structural-index",
                kind="candidate-positive",
                source="progress.md#Structural Index Pilot Effect",
                evidence=evidence,
                self_reported=True,
            )
        elif disposition == "costly" or roi_status == "negative":
            add_signal(mechanisms, "structural-index", kind="negative", source="progress.md#Structural Index Pilot Effect", evidence=evidence)
        elif not is_placeholder(disposition):
            add_signal(mechanisms, "structural-index", kind="neutral", source="progress.md#Structural Index Pilot Effect", evidence=evidence)

    for row in table_rows(progress_text, "## Reviewer Calibration Summary"):
        started = clean(row.get("started")).lower()
        accepted = int_value(row.get("accepted"))
        rejected = int_value(row.get("rejected"))
        needs_more = int_value(row.get("needs_more_evidence"))
        incomplete = clean(row.get("incomplete_or_timeout")).lower()
        plan_changed = clean(row.get("plan_changed?") or row.get("plan_changed")).lower()
        if started == "yes":
            add_signal(
                mechanisms,
                "role-reviewer",
                kind="candidate-positive" if accepted or plan_changed == "yes" else "neutral",
                source="progress.md#Reviewer Calibration Summary",
                evidence=f"accepted={accepted}; rejected={rejected}; needs_more={needs_more}; plan_changed={plan_changed}",
                self_reported=bool(accepted or plan_changed == "yes"),
            )
        if rejected > accepted and rejected > 0:
            add_signal(mechanisms, "role-reviewer", kind="negative", source="progress.md#Reviewer Calibration Summary", evidence=f"rejected={rejected}; accepted={accepted}")
        if incomplete and incomplete not in {"none", "not-needed"}:
            add_signal(mechanisms, "role-reviewer", kind="cost", source="progress.md#Reviewer Calibration Summary", evidence=incomplete)

    for row in table_rows(progress_text, "## Trace-to-Eval Intake"):
        if skip_template_row(row, ("signal", "attribution_type", "task_epoch", "mechanism_id", "disposition")):
            continue
        epoch = classify_task_epoch(row)
        attribution = clean(row.get("attribution_type")).lower()
        signal = clean(row.get("signal")).lower()
        mechanism_id = clean(row.get("mechanism_id")).lower()
        expected = clean(row.get("expected_behavior"))
        observed = clean(row.get("observed_behavior"))
        evidence = f"{signal}; {attribution}; expected={expected}; observed={observed}"
        if mechanism_id in MECHANISM_IDS:
            mechanism = mechanism_id
        elif signal in {"workflow-friction", "tool-cost"}:
            mechanism = "flow-tax"
        elif attribution in {"validator-gap", "routing-gap", "template-gap", "tooling-gap"}:
            mechanism = "evidence-governance"
        else:
            mechanism = "evidence-governance"
        if signal in {"avoided-release-defect", "risk-blocked", "rework-avoided", "accepted-reviewer-finding", "restore-success"}:
            valid_outcome, outcome_evidence, outcome_error = validate_outcome_reference(
                root,
                row,
                component_id=mechanism,
                task_epoch=epoch,
            )
            kind = "outcome-positive" if valid_outcome else "candidate-positive"
            evidence = f"{evidence}; {outcome_evidence}"
            if outcome_error:
                errors.append(f"progress.md#Trace-to-Eval Intake: {outcome_error}")
        elif signal == "tool-cost":
            kind = "cost"
        elif signal == "workflow-friction":
            kind = "cost"
        elif signal in {"workflow miss", "over-claim", "reviewer-miss", "validator false-negative", "evidence gap"}:
            kind = "negative"
        else:
            kind = "neutral"
        add_signal(mechanisms, mechanism, kind=kind, source="progress.md#Trace-to-Eval Intake", evidence=evidence, epoch=epoch)

    skill_closeout_rows = table_rows(progress_text, "## Skill Curator Closeout")
    for row in skill_closeout_rows:
        if skip_template_row(row, ("disposition",)):
            continue
        disposition = clean(row.get("disposition")).lower()
        evidence = " | ".join(clean(value) for value in row.values())
        if "human" in disposition:
            add_signal(mechanisms, "skill-governance", kind="structure-positive", source="progress.md#Skill Curator Closeout", evidence=evidence)
        elif disposition and disposition not in {"none", "not-needed"}:
            add_signal(mechanisms, "skill-governance", kind="neutral", source="progress.md#Skill Curator Closeout", evidence=evidence)

    return {"workflow_trace_steps": workflow_status, "workflow_trace_rows": len(workflow_rows)}


def analyze_findings(
    root: Path,
    findings_text: str,
    mechanisms: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    for row in table_rows(findings_text, "## Real Task Feedback Loop"):
        if skip_template_row(row, ("signal", "attribution_type", "task_epoch", "mechanism_id", "disposition")):
            continue
        epoch = classify_task_epoch(row)
        attribution = clean(row.get("attribution_type")).lower()
        signal = clean(row.get("signal") or row.get("issue")).lower()
        mechanism_id = clean(row.get("mechanism_id")).lower() or "evidence-governance"
        if mechanism_id in MECHANISM_IDS:
            target = mechanism_id
        elif signal in {"workflow-friction", "tool-cost"}:
            target = "flow-tax"
        elif "skill" in mechanism_id or attribution == "skill-defect":
            target = "skill-governance"
        elif "review" in mechanism_id or attribution == "reviewer-gap":
            target = "role-reviewer"
        elif "validator" in mechanism_id or attribution == "validator-gap":
            target = "evidence-governance"
        else:
            target = "evidence-governance"
        evidence = " | ".join(clean(value) for value in row.values())
        if signal in {"avoided-release-defect", "risk-blocked", "rework-avoided", "accepted-reviewer-finding", "restore-success"}:
            valid_outcome, outcome_evidence, outcome_error = validate_outcome_reference(
                root,
                row,
                component_id=target,
                task_epoch=epoch,
            )
            kind = "outcome-positive" if valid_outcome else "candidate-positive"
            evidence = f"{evidence}; {outcome_evidence}"
            if outcome_error:
                errors.append(f"findings.md#Real Task Feedback Loop: {outcome_error}")
        elif signal == "tool-cost":
            kind = "cost"
        elif signal == "workflow-friction":
            kind = "cost"
        elif signal and signal not in {"none", "not-needed"}:
            kind = "negative"
        else:
            kind = "neutral"
        add_signal(
            mechanisms,
            target,
            kind=kind,
            source="findings.md#Real Task Feedback Loop",
            evidence=evidence,
            epoch=epoch,
            self_reported=kind == "candidate-positive",
        )


def analyze_run_manifest(
    root: Path,
    path: Path,
    payload: dict[str, Any],
    mechanisms: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    status = clean(payload.get("status") or payload.get("result") or payload.get("outcome")).lower()
    exit_code = payload.get("exit_code")
    duration = payload.get("duration_ms")
    evidence = f"{rel(root, path)}; status={status or 'unknown'}; exit_code={exit_code}; duration_ms={duration}"
    epoch = classify_payload_epoch(payload)
    attribution_errors = validate_workflow_attribution(payload.get("workflow_attribution"))
    if "workflow_attribution" in payload and attribution_errors:
        errors.extend(f"{rel(root, path)}: {message}" for message in attribution_errors)
        return
    attribution = workflow_attribution(payload)
    target = attribution["component_id"] if attribution else "evidence-governance"
    if status in PASS_STATUSES | FAIL_STATUSES:
        outcome, outcome_errors = execution_outcome(payload)
        if outcome_errors:
            errors.extend(f"{rel(root, path)}: {message}" for message in outcome_errors)
            return
    else:
        outcome = "neutral"
    if outcome == "pass":
        add_signal(mechanisms, target, kind="structure-positive", source=rel(root, path), evidence=evidence, epoch=epoch)
    elif outcome == "fail":
        add_signal(mechanisms, target, kind="negative", source=rel(root, path), evidence=evidence, epoch=epoch)
    else:
        add_signal(mechanisms, target, kind="neutral", source=rel(root, path), evidence=evidence, epoch=epoch)
    token_usage = payload.get("token_usage")
    if isinstance(token_usage, dict) and token_usage.get("status") == "unavailable":
        add_signal(mechanisms, "flow-tax", kind="neutral", source=rel(root, path), evidence="token_usage=unavailable", epoch=epoch)


def analyze_campaign_metrics(root: Path, path: Path, payload: dict[str, Any], mechanisms: dict[str, dict[str, Any]]) -> None:
    accepted = int_value(payload.get("findings_accepted"))
    rejected = int_value(payload.get("findings_rejected"))
    needs_more = int_value(payload.get("findings_needs_more_evidence"))
    false_positive = int_value(payload.get("false_positive_count"))
    incomplete = int_value(payload.get("reviewers_incomplete")) + int_value(payload.get("review_incomplete_count"))
    plan_changed = bool_value(payload.get("plan_changed_by_reviewer"))
    roi = clean(payload.get("roi_claim_status")).lower()
    epoch = classify_payload_epoch(payload)
    evidence = (
        f"{rel(root, path)}; accepted={accepted}; rejected={rejected}; needs_more={needs_more}; "
        f"false_positive={false_positive}; incomplete={incomplete}; plan_changed={plan_changed}; roi={roi}"
    )
    if accepted or plan_changed or roi in {"positive", "measured", "proven-positive"}:
        add_signal(
            mechanisms,
            "dynamic-agent-campaign",
            kind="candidate-positive",
            source=rel(root, path),
            evidence=evidence,
            epoch=epoch,
            self_reported=bool(roi in {"positive", "measured", "proven-positive"}),
        )
    elif rejected or needs_more:
        add_signal(mechanisms, "dynamic-agent-campaign", kind="neutral", source=rel(root, path), evidence=evidence)
    else:
        add_signal(mechanisms, "dynamic-agent-campaign", kind="neutral", source=rel(root, path), evidence=evidence)
    if false_positive or incomplete:
        add_signal(mechanisms, "dynamic-agent-campaign", kind="negative", source=rel(root, path), evidence=evidence, epoch=epoch)


def analyze_skill_curator(root: Path, path: Path, payload: dict[str, Any], mechanisms: dict[str, dict[str, Any]]) -> None:
    classifications = payload.get("classifications")
    if not isinstance(classifications, list):
        add_signal(mechanisms, "skill-governance", kind="neutral", source=rel(root, path), evidence="no classifications list")
        return
    for item in classifications:
        if not isinstance(item, dict):
            continue
        classification = clean(item.get("classification")).lower()
        human_needed = clean(item.get("human_needed_type")).lower()
        semantic_risk = clean(item.get("semantic_supply_chain_risk")).lower()
        evidence_score = int_value(item.get("evidence_score"))
        evidence = f"classification={classification}; human_needed={human_needed}; semantic_risk={semantic_risk}; evidence_score={evidence_score}"
        if classification == "human-needed" or human_needed not in {"", "none", "not-needed"}:
            add_signal(mechanisms, "skill-governance", kind="structure-positive", source=rel(root, path), evidence=evidence, epoch=classify_payload_epoch(payload))
        elif classification in {"reject", "defer"}:
            add_signal(mechanisms, "skill-governance", kind="neutral", source=rel(root, path), evidence=evidence)
        else:
            add_signal(mechanisms, "skill-governance", kind="neutral", source=rel(root, path), evidence=evidence)
        if semantic_risk == "high":
            add_signal(mechanisms, "skill-governance", kind="negative", source=rel(root, path), evidence=evidence, epoch=classify_payload_epoch(payload))


def analyze_archive_summary(root: Path, path: Path, text: str, mechanisms: dict[str, dict[str, Any]]) -> None:
    marker = has_reference_only_marker(text)
    evidence_manifests = metadata_value(text, "evidence_manifests") or section_text(text, "## Evidence Index")
    status = metadata_value(text, "status")
    evidence = f"{rel(root, path)}; status={status or 'unknown'}; reference_only={marker}"
    epoch = classify_text_epoch(text)
    if marker and evidence_manifests:
        add_signal(mechanisms, "archive-memory", kind="structure-positive", source=rel(root, path), evidence=evidence, epoch=epoch)
    elif marker:
        add_signal(mechanisms, "archive-memory", kind="neutral", source=rel(root, path), evidence=evidence, epoch=epoch)
    else:
        add_signal(mechanisms, "archive-memory", kind="negative", source=rel(root, path), evidence=evidence, epoch=epoch)


def finalize_mechanisms(mechanisms: dict[str, dict[str, Any]]) -> None:
    for mechanism_id, item in mechanisms.items():
        samples = int(item["samples"])
        positive = int(item["positive_signals"])
        outcome_positive = int(item["outcome_positive_signals"])
        current_outcome_positive = int(item["current_outcome_positive_signals"])
        structure_positive = int(item["structure_positive_signals"])
        candidate_positive = int(item["candidate_positive_signals"])
        negative = int(item["negative_signals"])
        current_negative = int(item["current_negative_signals"])
        cost = int(item["cost_signals"])
        current_cost = int(item["current_cost_signals"])
        current = int(item["current_samples"])
        unknown = int(item["unknown_epoch_samples"])
        legacy = int(item["legacy_samples"])
        migration = int(item["migration_samples"])
        non_current = unknown + legacy + migration

        if samples == 0:
            recommendation = "needs-data"
            claim_level = "no-data"
        elif current == 0 and non_current == samples:
            recommendation = "needs-epoch-data"
            claim_level = "insufficient-data"
        elif current_negative or current_cost:
            if current_outcome_positive:
                recommendation = "trial"
                claim_level = "mixed-signal"
            else:
                recommendation = "downgrade-or-narrow"
                claim_level = "negative-signal" if current_negative else "cost-signal"
        elif current_outcome_positive >= 1 and current_negative == 0 and current_cost == 0:
            recommendation = "keep"
            claim_level = "observed-positive"
        elif structure_positive or candidate_positive:
            recommendation = "trial"
            claim_level = "candidate-positive"
        elif positive > 0:
            recommendation = "trial"
            claim_level = "candidate-positive"
        else:
            recommendation = "trial"
            claim_level = "neutral"

        if mechanism_id == "dynamic-agent-campaign" and outcome_positive == 0 and current_negative == 0 and current_cost == 0 and samples > 0:
            recommendation = "trial"
            claim_level = "insufficient-accepted-finding-data"
            if current == 0 and non_current == samples:
                recommendation = "needs-epoch-data"
                claim_level = "insufficient-data"
        item["recommendation"] = recommendation
        item["claim_level"] = claim_level
        item["signals"] = item["signals"][:12]


def finalize_signal_classes(signal_classes: dict[str, dict[str, Any]]) -> None:
    flow_tax = signal_classes["flow-tax"]
    samples = int(flow_tax["samples"])
    current_cost = int(flow_tax["current_cost_signals"])
    current_negative = int(flow_tax["current_negative_signals"])
    current = int(flow_tax["current_samples"])
    if current_cost or current_negative:
        disposition = "observed-cost"
        action = "narrow-trigger-candidate"
    elif samples and current == 0:
        disposition = "needs-epoch-data"
        action = "collect-current-samples"
    elif samples:
        disposition = "observed"
        action = "record-only"
    else:
        disposition = "no-data"
        action = "none"
    flow_tax["signal_class"] = "cost"
    flow_tax["disposition"] = disposition
    flow_tax["action"] = action


def human_decision_for_mechanism(mechanism_id: str, item: dict[str, Any]) -> dict[str, Any] | None:
    recommendation = clean(item.get("recommendation")).lower()
    claim_level = clean(item.get("claim_level")).lower()
    samples = int(item.get("samples", 0))
    current = int(item.get("current_samples", 0))
    negative = int(item.get("negative_signals", 0))
    cost = int(item.get("cost_signals", 0))
    current_negative = int(item.get("current_negative_signals", 0))
    current_cost = int(item.get("current_cost_signals", 0))
    unknown = int(item.get("unknown_epoch_samples", 0))

    if samples == 0:
        return None

    if recommendation in {"downgrade-or-narrow", "narrow-trigger"}:
        level = "surface-required"
        default = "narrow-trigger or keep report-only until a current cohort confirms the defect"
        reason = "current negative or flow-tax signals were observed"
    elif recommendation == "needs-epoch-data" and unknown:
        level = "surface-required"
        default = "record-only and collect introduced_at / workflow_synced_at before changing the workflow"
        reason = "samples exist but cannot be attributed to the current workflow"
    elif recommendation == "keep" and current:
        level = "record-only"
        default = "keep mechanism; do not expand default trigger without a separate decision"
        reason = "current positive signal exists without negative or cost signal"
    elif recommendation == "trial":
        level = "record-only"
        default = "keep as trial; collect more current samples"
        reason = "signals are neutral, mixed, or insufficient for promotion"
    else:
        return None

    options = [
        "A. Recommended: follow the default recommendation",
        "B. Open a focused workflow-source task with positive/negative/boundary fixtures",
        "C. Defer and keep the mechanism unchanged",
    ]
    if negative or cost:
        options.insert(1, "B. Narrow the trigger and add a no-trigger fixture before any wider rollout")
    if claim_level == "observed-positive":
        options.insert(1, "B. Keep unchanged and continue current-cohort measurement")

    return {
        "decision_id": f"workflow-value:{mechanism_id}",
        "mechanism_id": mechanism_id,
        "decision_level": level,
        "reason": reason,
        "recommendation": recommendation,
        "claim_level": claim_level,
        "default_recommendation": default,
        "options": options,
        "evidence_summary": {
            "samples": samples,
            "current_samples": current,
            "legacy_samples": int(item.get("legacy_samples", 0)),
            "migration_samples": int(item.get("migration_samples", 0)),
            "unknown_epoch_samples": unknown,
            "positive_signals": int(item.get("positive_signals", 0)),
            "structure_positive_signals": int(item.get("structure_positive_signals", 0)),
            "outcome_positive_signals": int(item.get("outcome_positive_signals", 0)),
            "candidate_positive_signals": int(item.get("candidate_positive_signals", 0)),
            "self_reported_signals": int(item.get("self_reported_signals", 0)),
            "negative_signals": negative,
            "current_negative_signals": current_negative,
            "cost_signals": cost,
            "current_cost_signals": current_cost,
        },
        "allowed_next_action": "record-only" if level == "record-only" else "ask-user",
    }


def build_human_decisions(mechanisms: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    decisions: list[dict[str, Any]] = []
    for mechanism_id, item in mechanisms.items():
        decision = human_decision_for_mechanism(mechanism_id, item)
        if decision is not None:
            decisions.append(decision)
    return decisions


def sort_recent(files: list[Path], limit: int) -> list[Path]:
    files = sorted(files, key=lambda path: path.lstat().st_mtime, reverse=True)
    return files[:limit]


def safe_child_dirs(root: Path, base: Path) -> list[Path]:
    if not is_dir_under_root(root, base):
        return []
    dirs: list[Path] = []
    try:
        with os.scandir(base) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    path = Path(entry.path)
                    if is_dir_under_root(root, path):
                        dirs.append(path)
    except OSError:
        return []
    return dirs


def candidate_run_manifests(root: Path, max_runs: int) -> list[Path]:
    files = [run_dir / "manifest.json" for run_dir in safe_child_dirs(root, root / ".agent-state/runs")]
    return sort_recent([path for path in files if is_file_under_root(root, path)], max_runs)


def candidate_campaign_metrics(root: Path, max_files: int) -> list[Path]:
    files: list[Path] = []
    for run_dir in safe_child_dirs(root, root / ".agent-state/runs"):
        campaign_dir = run_dir / "multi-agent-campaign"
        if not is_dir_under_root(root, campaign_dir):
            continue
        files.extend(campaign_dir / name for name in ("campaign-metrics.json", "metrics.json"))
    return sort_recent([path for path in set(files) if is_file_under_root(root, path)], max_files)


def candidate_skill_reports(root: Path, max_files: int) -> list[Path]:
    files = []
    for run_dir in safe_child_dirs(root, root / ".agent-state/runs"):
        files.append(run_dir / "skill-evolution/curator-report.json")
    return sort_recent([path for path in files if is_file_under_root(root, path)], max_files)


def candidate_archive_summaries(root: Path, max_archives: int) -> list[Path]:
    files = [task_dir / "summary.md" for task_dir in safe_child_dirs(root, root / ".agents/tasks")]
    return sort_recent([path for path in files if is_file_under_root(root, path)], max_archives)


def build_report(root: Path, args: argparse.Namespace) -> dict[str, Any]:
    sources_read: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    mechanisms = {mechanism_id: new_mechanism() for mechanism_id in MECHANISM_IDS}
    signal_classes = {"flow-tax": new_mechanism()}
    report_targets = {**mechanisms, **signal_classes}

    task_plan_text = read_text_if_exists(root, root / "task_plan.md", sources_read)
    progress_text = read_text_if_exists(root, root / "progress.md", sources_read)
    findings_text = read_text_if_exists(root, root / "findings.md", sources_read)

    workflow_summary: dict[str, Any] = {}
    if progress_text:
        workflow_summary = analyze_progress(root, progress_text, report_targets, errors)
    if findings_text:
        analyze_findings(root, findings_text, report_targets, errors)

    run_manifest_count = 0
    for path in candidate_run_manifests(root, args.max_runs):
        payload = load_json_if_exists(root, path, sources_read, errors)
        if payload:
            run_manifest_count += 1
            analyze_run_manifest(root, path, payload, report_targets, errors)

    campaign_metrics_count = 0
    for path in candidate_campaign_metrics(root, args.max_campaigns):
        payload = load_json_if_exists(root, path, sources_read, errors)
        if payload:
            campaign_metrics_count += 1
            analyze_campaign_metrics(root, path, payload, report_targets)

    skill_report_count = 0
    for path in candidate_skill_reports(root, args.max_skill_reports):
        payload = load_json_if_exists(root, path, sources_read, errors)
        if payload:
            skill_report_count += 1
            analyze_skill_curator(root, path, payload, report_targets)

    archive_summary_count = 0
    for path in candidate_archive_summaries(root, args.max_archives):
        text = read_text_if_exists(root, path, sources_read)
        if text:
            archive_summary_count += 1
            analyze_archive_summary(root, path, text, report_targets)

    if not task_plan_text and not progress_text and not findings_text:
        warnings.append("root three files are missing; report only includes available summaries/manifests")

    component_registry: dict[str, Any] = {
        "provided": False,
        "authoritative": False,
        "component_count": 0,
        "component_ids": [],
    }
    if args.component_registry:
        component_registry, registry_errors = parse_component_registry(root, args.component_registry, sources_read)
        errors.extend(registry_errors)

    finalize_mechanisms(mechanisms)
    finalize_signal_classes(signal_classes)
    human_decisions = build_human_decisions(mechanisms)

    recommendation_counts = Counter(item["recommendation"] for item in mechanisms.values())
    sample_counts = {
        "root_three_files_present": {
            "task_plan": bool(task_plan_text),
            "progress": bool(progress_text),
            "findings": bool(findings_text),
        },
        "run_manifests": run_manifest_count,
        "campaign_metrics": campaign_metrics_count,
        "skill_curator_reports": skill_report_count,
        "archive_summaries": archive_summary_count,
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "type": "workflow-value-report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "default_gate": False,
        "runner": False,
        "live_llm": False,
        "state_source": False,
        "writes_default": False,
        "business_files_scanned": False,
        "raw_logs_scanned": False,
        "sources_read": sorted(dict.fromkeys(sources_read)),
        "sample_counts": sample_counts,
        "workflow_summary": workflow_summary,
        "component_registry": component_registry,
        "mechanisms": mechanisms,
        "signal_classes": signal_classes,
        "human_decisions": human_decisions,
        "human_decision_required": any(
            clean(item.get("decision_level")).lower() in {"surface-required", "answer-required", "risk-acceptance-required"}
            for item in human_decisions
        ),
        "recommendation_counts": dict(sorted(recommendation_counts.items())),
        "decision_rules": {
            "keep": "At least one current outcome-positive signal and no current negative or cost signal; observational retention only, not adoption evidence.",
            "trial": "Structure/candidate positive, neutral, mixed current-outcome, or self-reported signals exist but are not enough for promotion.",
            "downgrade-or-narrow": "Current negative or cost signals exist without enough current outcome evidence.",
            "narrow-trigger": "Current flow-tax cost/negative signals exist; narrow the trigger or keep the mechanism explicit.",
            "needs-epoch-data": "Samples exist but cannot be attributed to current workflow.",
            "needs-data": "No usable summary/manifest signal was found.",
            "structure-positive": "The workflow artifact exists or a gate was structurally followed; this is not proof of task outcome improvement.",
            "outcome-positive": "Current evidence indicates a task outcome improved, such as a blocked release risk, avoided rework, accepted reviewer finding, or successful recovery.",
        },
        "warnings": warnings,
        "errors": errors,
        "limitations": [
            "This report reads workflow summaries and manifests only; it does not inspect business source trees or raw logs.",
            "Component registry metadata is optional and non-authoritative; it cannot authorize mechanism removal or workflow behavior.",
            "Counts are evidence signals, not proof of business ROI. Use matched task cohorts before changing default workflow behavior.",
            "Legacy and migration samples must not be used as current workflow failures without epoch evidence.",
            "Structure-positive and self-reported signals cannot by themselves promote a mechanism to keep.",
            "A keep recommendation is observational only. Harness evolution acceptance remains not-evaluated unless a separate acceptance contract is validated.",
            "No live LLM eval, trace grading, subagent startup, tool execution, or cost API call is performed.",
        ],
        "acceptance_evidence": {
            "status": "not-evaluated",
            "source": "separate-explicit-harness-evolution-acceptance-contract",
            "adoption_authority": False,
        },
    }


def emit_text(report: dict[str, Any]) -> str:
    if report.get("type") == "workflow-value-measurement-coverage":
        coverage = report["measurement_promotion"]
        lines = [
            "Workflow Value Measurement Coverage",
            f"- status: {coverage['status']}",
            f"- accepted_claim: {coverage['accepted_claim']}",
            f"- per_route_required: {str(coverage['per_route_required']).lower()}",
            f"- decision_authority: {str(coverage['decision_authority']).lower()}",
        ]
        if coverage["errors"]:
            lines.append(f"- errors: {len(coverage['errors'])}")
        if coverage["warnings"]:
            lines.append(f"- warnings: {len(coverage['warnings'])}")
        return "\n".join(lines)
    lines = [
        "Workflow Value Report",
        f"- report_only: {report['report_only']}",
        f"- default_gate: {report['default_gate']}",
        f"- runner: {report['runner']}",
        f"- state_source: {report['state_source']}",
        f"- business_files_scanned: {report['business_files_scanned']}",
        f"- sources_read: {len(report['sources_read'])}",
        f"- acceptance_status: {report['acceptance_evidence']['status']}",
        f"- adoption_authority: {str(report['acceptance_evidence']['adoption_authority']).lower()}",
        "- keep_boundary: observational only; not harness adoption evidence",
        "- recommendations:",
    ]
    for key, value in report.get("recommendation_counts", {}).items():
        lines.append(f"  - {key}: {value}")
    for mechanism_id, item in report.get("mechanisms", {}).items():
        lines.append(
            f"- {mechanism_id}: {item['recommendation']} "
            f"(claim={item['claim_level']}, samples={item['samples']}, +{item['positive_signals']}/-{item['negative_signals']}/cost={item['cost_signals']})"
        )
    if report.get("errors"):
        lines.append(f"- errors: {len(report['errors'])}")
    if report.get("warnings"):
        lines.append(f"- warnings: {len(report['warnings'])}")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--max-runs", type=int, default=100, help="Maximum recent run manifests to inspect.")
    parser.add_argument("--max-archives", type=int, default=50, help="Maximum recent archive summaries to inspect.")
    parser.add_argument("--max-campaigns", type=int, default=50, help="Maximum campaign metrics artifacts to inspect.")
    parser.add_argument("--max-skill-reports", type=int, default=50, help="Maximum skill curator reports to inspect.")
    parser.add_argument(
        "--measurement-result",
        help="Explicit project-relative workflow-cost measurement result to validate; report-only and not a runner.",
    )
    parser.add_argument(
        "--component-registry",
        help="Optional path to .agents/references/harness-components.md; parsed as non-authoritative metadata only.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        message = f"root must be an existing directory: {root}"
        error_report = {
            "schema_version": SCHEMA_VERSION,
            "type": "workflow-value-report",
            "status": "error",
            "report_only": True,
            "default_gate": False,
            "runner": False,
            "state_source": False,
            "writes_default": False,
            "business_files_scanned": False,
            "raw_logs_scanned": False,
            "errors": [message],
        }
        print(json.dumps(error_report, ensure_ascii=False, indent=2) if args.format == "json" else message)
        return 2
    try:
        report = (
            measurement_promotion_report(root, args.measurement_result)
            if args.measurement_result
            else build_report(root, args)
        )
    except ValueError as exc:
        error_report = {
            "schema_version": SCHEMA_VERSION,
            "type": "workflow-value-report",
            "status": "error",
            "report_only": True,
            "default_gate": False,
            "runner": False,
            "state_source": False,
            "writes_default": False,
            "business_files_scanned": False,
            "errors": [str(exc)],
        }
        print(json.dumps(error_report, ensure_ascii=False, indent=2) if args.format == "json" else str(exc))
        return 2

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(emit_text(report))
    if report.get("type") == "workflow-value-measurement-coverage":
        return 1 if report["measurement_promotion"]["errors"] else 0
    return 1 if report.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
