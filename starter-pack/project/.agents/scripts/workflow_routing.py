#!/usr/bin/env python3
from __future__ import annotations

import re
from dataclasses import dataclass


VALID_RISK_TIERS = ("low", "standard", "high", "release")
VALID_IMPACT_SCOPES = ("visible", "file-linked", "cross-package", "external-system")
RISK_TIER_RANK = {value: index for index, value in enumerate(VALID_RISK_TIERS)}
IMPACT_SCOPE_RANK = {value: index for index, value in enumerate(VALID_IMPACT_SCOPES)}
ROUTING_HEADINGS = ("Workflow Routing", "Risk Tier", "Impact Scope")


@dataclass(frozen=True)
class RoutingField:
    value: str
    source_heading: str
    source_key: str
    source_value: str


@dataclass(frozen=True)
class TaskRouting:
    risk_tier: RoutingField | None
    impact_scope: RoutingField | None


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("-", "_").replace("/", "_")


def normalize_heading(value: str) -> str:
    return re.sub(r"\s+", " ", clean_cell(value)).lower()


def split_markdown_row(line: str) -> list[str]:
    return [clean_cell(cell) for cell in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(set(cell) <= {"-", ":", " "} for cell in cells)


def extract_section(markdown_text: str, heading: str) -> list[str]:
    wanted = normalize_heading(heading)
    lines = markdown_text.splitlines()
    in_section = False
    section_level = 0
    section: list[str] = []

    for line in lines:
        heading_match = re.match(r"^(#{2,6})\s+(.+?)\s*$", line.strip())
        if heading_match:
            level = len(heading_match.group(1))
            title = normalize_heading(heading_match.group(2))
            if in_section and level <= section_level:
                break
            if title == wanted:
                in_section = True
                section_level = level
                continue
        if in_section:
            section.append(line)
    return section


def section_text(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading))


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


def _field_key(raw_key: str, heading: str) -> str | None:
    key = normalize_key(raw_key)
    normalized_heading = normalize_heading(heading)
    if key in {"risk_tier", "risk", "risk_level"}:
        return "risk_tier"
    if key == "tier" and normalized_heading == "risk tier":
        return "risk_tier"
    if key in {"impact_scope", "impact", "scope"}:
        return "impact_scope"
    if key == "scope" and normalized_heading == "impact scope":
        return "impact_scope"
    return None


def _bare_enum_from_value(value: str, allowed: tuple[str, ...]) -> str | None:
    normalized = clean_cell(value).lower()
    if not normalized:
        return None
    normalized = re.sub(r"^`(?P<token>[a-z]+(?:-[a-z]+)*)`(?P<rest>\s*(?:$|[(/,;#:-]).*)", r"\g<token>\g<rest>", normalized)
    normalized = normalized.strip("`")
    hits = [token for token in re.findall(r"[a-z]+(?:-[a-z]+)*", normalized) if token in allowed]
    if len(set(hits)) != 1:
        return None
    token_match = re.match(r"^(?P<token>[a-z]+(?:-[a-z]+)*)(?P<rest>\s*(?:$|[(/,;#:-]))", normalized)
    if not token_match:
        return None
    token = token_match.group("token")
    if token not in allowed:
        return None
    rest = normalized[token_match.end("token") :].strip()
    if not rest:
        return token
    if not re.match(r"^(?:[/,;#:-]|\(|（)", rest):
        return None
    return token


def _line_fields(markdown_text: str, heading: str) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    for line in extract_section(markdown_text, heading):
        match = re.match(
            r"^\s*(?:[-*]\s*)?(?P<key>[A-Za-z][A-Za-z _/-]{0,48})\s*[:：=]\s*(?P<value>.+?)\s*$",
            line,
        )
        if match:
            field = _field_key(match.group("key"), heading)
            if field:
                fields.append((field, clean_cell(match.group("value"))))
                continue

        bare = re.sub(r"^\s*[-*]\s*", "", line).strip()
        if normalize_heading(heading) == "risk tier" and _bare_enum_from_value(bare, VALID_RISK_TIERS):
            fields.append(("risk_tier", bare))
        if normalize_heading(heading) == "impact scope" and _bare_enum_from_value(bare, VALID_IMPACT_SCOPES):
            fields.append(("impact_scope", bare))
    return fields


def _table_fields(markdown_text: str, heading: str) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    for row in extract_table(markdown_text, heading):
        for key, value in row.items():
            field = _field_key(key, heading)
            if field:
                fields.append((field, value))

        row_key = (
            row.get("item", "")
            or row.get("field", "")
            or row.get("key", "")
            or row.get("check", "")
            or row.get("name", "")
        )
        row_value = row.get("value", "") or row.get("status", "") or row.get("decision", "")
        field = _field_key(row_key, heading)
        if field and row_value:
            fields.append((field, row_value))
    return fields


def _most_conservative(candidates: list[RoutingField], ranks: dict[str, int]) -> RoutingField | None:
    if not candidates:
        return None
    return max(candidates, key=lambda candidate: ranks[candidate.value])


def parse_task_routing(markdown_text: str) -> TaskRouting:
    risk_candidates: list[RoutingField] = []
    impact_candidates: list[RoutingField] = []

    for heading in ROUTING_HEADINGS:
        for field, raw_value in (*_line_fields(markdown_text, heading), *_table_fields(markdown_text, heading)):
            if field == "risk_tier":
                value = _bare_enum_from_value(raw_value, VALID_RISK_TIERS)
                if value:
                    risk_candidates.append(RoutingField(value=value, source_heading=heading, source_key=field, source_value=raw_value))
            if field == "impact_scope":
                value = _bare_enum_from_value(raw_value, VALID_IMPACT_SCOPES)
                if value:
                    impact_candidates.append(RoutingField(value=value, source_heading=heading, source_key=field, source_value=raw_value))
    risk = _most_conservative(risk_candidates, RISK_TIER_RANK)
    impact = _most_conservative(impact_candidates, IMPACT_SCOPE_RANK)
    return TaskRouting(risk_tier=risk, impact_scope=impact)


def extract_risk_tier(markdown_text: str) -> str | None:
    routing = parse_task_routing(markdown_text)
    return routing.risk_tier.value if routing.risk_tier is not None else None


def risk_tier_or_unknown(markdown_text: str) -> str:
    return extract_risk_tier(markdown_text) or "unknown"


def extract_impact_scope(markdown_text: str) -> str | None:
    routing = parse_task_routing(markdown_text)
    return routing.impact_scope.value if routing.impact_scope is not None else None


def has_external_system_scope(markdown_text: str) -> bool:
    return extract_impact_scope(markdown_text) == "external-system"


def routing_context_text(markdown_text: str) -> str:
    return "\n".join(section_text(markdown_text, heading) for heading in ROUTING_HEADINGS).lower()
