#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def valid_traceability_fixture(root: Path) -> None:
    write(
        root / "task_plan.md",
        """# Task Plan

## Risk Tier
- Tier：high

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | user | empty email | save subject | API response stores empty string | null rejected | A1 | API | command | pending |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 | S1 | command | API smoke | none | none | block | .agent-state/runs/r1/api.txt |

## Acceptance Evidence Map
| acceptance item | scenario_id | evidence method | evidence location | status |
|---|---|---|---|---|
| A1 | S1 | command | .agent-state/runs/r1/api.txt | pass |
""",
    )
    write(
        root / "progress.md",
        """# Progress

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | S1 | PASS | command | PASS | .agent-state/runs/r1/api.txt | ok |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | yes | not-needed |
""",
    )


def invalid_traceability_fixture(root: Path) -> None:
    write(
        root / "task_plan.md",
        """# Task Plan

## Risk Tier
- Tier：release

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 | S404 | command | API smoke | none | none | block | pending |
""",
    )
    write(
        root / "progress.md",
        """# Progress

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | S404 | PASS | none | PASS | none | ok |
""",
    )


def waived_traceability_fixture(root: Path, valid: bool) -> None:
    waiver_block = (
        """## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| A1 | external service unavailable | replayed API transcript at .agent-state/runs/r1/manual.txt | conditional | owner / retry in next release |
"""
        if valid
        else """## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
"""
    )
    write(
        root / "task_plan.md",
        """# Task Plan

## Risk Tier
- Tier：high

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | user | external dependency down | run smoke | manual transcript confirms expected fallback | dependency unavailable | A1 | manual | artifact | pending |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 | S1 | artifact | external smoke | none | transcript | block | .agent-state/runs/r1/manual.txt |
""",
    )
    write(
        root / "progress.md",
        f"""# Progress

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | S1 | WAIVED | manual transcript | WAIVED | .agent-state/runs/r1/manual.txt | external dependency unavailable |

{waiver_block}""",
    )


def valid_role_packet_fixture(packet: Path) -> None:
    write(
        packet / "review-packet.md",
        """# Packet
Task: review only

## Review Evidence Index
| check_id | command | exit_code | status | artifact_path | stdout_stderr_summary_path | run_id | timestamp | waiver_id |
|---|---|---|---|---|---|---|---|---|
| C1 | pytest tests/test_a.py | 0 | PASS | .agent-state/runs/r1/out.txt | .agent-state/runs/r1/pytest.log | r1 | 2026-05-15T00:00:00Z | not-needed |
""",
    )
    write(packet / "diff.patch", "diff --git a/a b/a\n")
    write(packet / "changed-files.txt", "src/a.py\n")
    write(
        packet / "evidence-ledger.md",
        """## Review Evidence Index
| check_id | command | exit_code | status | artifact_path | stdout_stderr_summary_path | run_id | timestamp | waiver_id |
|---|---|---|---|---|---|---|---|---|
| C1 | pytest tests/test_a.py | 0 | PASS | .agent-state/runs/r1/out.txt | .agent-state/runs/r1/pytest.log | r1 | 2026-05-15T00:00:00Z | not-needed |
""",
    )
    write(packet / "waivers.md", "none\n")
    write(packet / "dirty-worktree-summary.json", json.dumps({"source-or-doc": 1}))
    write(
        packet / "role-review-scenario-packet.md",
        """# Role Review Scenario Packet

## Snapshot Metadata
| field | value |
|---|---|
| generated_at | 2026-05-15T00:00:00Z |
| source_file | task_plan.md |
| source_section | Behavior Scenarios |
| source_commit_or_worktree_state | dirty worktree summary: dirty-worktree-summary.json |
| source_sha256 | 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef |
| generated_by | main Codex |
| readonly_snapshot | true |
| authoritative_source | task_plan.md |
""",
    )
    write(
        packet / "findings.json",
        json.dumps(
            {
                "findings": [
                    {
                        "finding_id": "F1",
                        "severity": "S2",
                        "evidence_level": "direct",
                        "evidence": "diff.patch",
                    }
                ]
            }
        ),
    )


def invalid_role_packet_fixture(packet: Path) -> None:
    valid_role_packet_fixture(packet)
    write(packet / ".env", "TOKEN=secret-value\n")
    write(packet / "review-packet.md", "Authorization: Bearer secret-token-value\n")


def light_role_packet_fixture(packet: Path) -> None:
    write(packet / "review-packet.md", "# Packet\nTask: light review only\n")
    write(packet / "diff.patch", "diff --git a/a b/a\n")
    write(packet / "changed-files.txt", "docs/a.md\n")
    write(packet / "evidence-ledger.md", "# Evidence\nnot-needed for light review\n")
    write(packet / "waivers.md", "none\n")
    write(packet / "dirty-worktree-summary.json", json.dumps({"source-or-doc": 1}))
    write(
        packet / "role-review-scenario-packet.md",
        """# Role Review Scenario Packet

## Snapshot Metadata
| field | value |
|---|---|
| generated_at | 2026-05-15T00:00:00Z |
| source_file | task_plan.md |
| source_section | Behavior Scenarios |
| source_commit_or_worktree_state | clean |
| source_sha256 | 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef |
| generated_by | main Codex |
| readonly_snapshot | true |
| authoritative_source | task_plan.md |
""",
    )


def invalid_hash_role_packet_fixture(packet: Path) -> None:
    light_role_packet_fixture(packet)
    write(
        packet / "role-review-scenario-packet.md",
        """# Role Review Scenario Packet

## Snapshot Metadata
| field | value |
|---|---|
| generated_at | 2026-05-15T00:00:00Z |
| source_file | task_plan.md |
| source_section | Behavior Scenarios |
| source_commit_or_worktree_state | clean |
| source_sha256 | not-a-sha |
| generated_by | main Codex |
| readonly_snapshot | true |
| authoritative_source | task_plan.md |
""",
    )


def knowledge_fixture(root: Path, valid: bool) -> None:
    row = (
        "| `README.md` | promote | updated | findings.md | high | feature changes | done |\n"
        if valid
        else "| `README.md` | promote | updated | 待填写 | high | 待填写 | 待填写 |\n"
    )
    write(
        root / "findings.md",
        f"""# Findings

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
{row}""",
    )


def expect(label: str, condition: bool, stdout: str = "", stderr: str = "") -> int:
    if condition:
        print(f"pass: behavior eval: {label}")
        return 0
    print(f"fail: behavior eval: {label}", file=sys.stderr)
    if stdout:
        print(stdout, file=sys.stderr)
    if stderr:
        print(stderr, file=sys.stderr)
    return 1


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        scripts = ROOT / ".agents" / "scripts"

        valid_traceability_fixture(tmp_root / "trace-valid")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-traceability.py"),
                "--root",
                str(tmp_root / "trace-valid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("traceability validator accepts linked scenario evidence", result.returncode == 0, result.stdout, result.stderr)

        invalid_traceability_fixture(tmp_root / "trace-invalid")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-traceability.py"),
                "--root",
                str(tmp_root / "trace-invalid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("traceability validator rejects missing scenario definition", result.returncode != 0 and "S404" in result.stdout, result.stdout, result.stderr)

        waived_traceability_fixture(tmp_root / "trace-waived-valid", valid=True)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-traceability.py"),
                "--root",
                str(tmp_root / "trace-waived-valid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("traceability validator accepts WAIVED scenario with matching waiver", result.returncode == 0, result.stdout, result.stderr)

        waived_traceability_fixture(tmp_root / "trace-waived-invalid", valid=False)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-traceability.py"),
                "--root",
                str(tmp_root / "trace-waived-invalid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "traceability validator rejects WAIVED scenario without matching waiver",
            result.returncode != 0 and "waived" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        result = run(
            [
                sys.executable,
                str(scripts / "validate-traceability.py"),
                "--root",
                str(ROOT),
                "--task-plan",
                ".agents/templates/task_plan.md",
                "--progress",
                ".agents/templates/progress.md",
                "--strict-trigger",
                "--format",
                "json",
            ],
            ROOT,
        )
        failures += expect(
            "traceability validator skips raw templates by default",
            result.returncode == 0 and '"status": "skipped"' in result.stdout,
            result.stdout,
            result.stderr,
        )

        valid_role_packet_fixture(tmp_root / "packet-valid")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-role-review-packet.py"),
                "--root",
                str(tmp_root),
                "--packet",
                "packet-valid",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("role review packet validator accepts redacted packet", result.returncode == 0, result.stdout, result.stderr)

        light_role_packet_fixture(tmp_root / "packet-light")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-role-review-packet.py"),
                "--root",
                str(tmp_root),
                "--packet",
                "packet-light",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("role review packet validator accepts light packet without strict evidence index", result.returncode == 0, result.stdout, result.stderr)

        result = run(
            [
                sys.executable,
                str(scripts / "validate-role-review-packet.py"),
                "--root",
                str(tmp_root),
                "--packet",
                "packet-light",
                "--strict",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "role review packet validator rejects missing evidence index in strict mode",
            result.returncode != 0 and "review evidence index" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        invalid_hash_role_packet_fixture(tmp_root / "packet-invalid-hash")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-role-review-packet.py"),
                "--root",
                str(tmp_root),
                "--packet",
                "packet-invalid-hash",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "role review packet validator rejects invalid source hash",
            result.returncode != 0 and "source_sha256" in result.stdout,
            result.stdout,
            result.stderr,
        )

        invalid_role_packet_fixture(tmp_root / "packet-invalid")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-role-review-packet.py"),
                "--root",
                str(tmp_root),
                "--packet",
                "packet-invalid",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("role review packet validator rejects raw secrets", result.returncode != 0 and "secret" in result.stdout.lower(), result.stdout, result.stderr)

        knowledge_fixture(tmp_root / "knowledge-valid", valid=True)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-knowledge-promotion.py"),
                "--root",
                str(tmp_root / "knowledge-valid"),
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("knowledge promotion validator accepts sourced promote row", result.returncode == 0, result.stdout, result.stderr)

        knowledge_fixture(tmp_root / "knowledge-invalid", valid=False)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-knowledge-promotion.py"),
                "--root",
                str(tmp_root / "knowledge-invalid"),
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("knowledge promotion validator rejects missing source metadata", result.returncode != 0 and "source" in result.stdout.lower(), result.stdout, result.stderr)

        result = run(
            [
                sys.executable,
                str(scripts / "validate-knowledge-promotion.py"),
                "--root",
                str(ROOT),
                "--findings",
                ".agents/templates/findings.md",
                "--format",
                "json",
            ],
            ROOT,
        )
        failures += expect(
            "knowledge promotion validator skips raw templates by default",
            result.returncode == 0 and '"status": "skipped"' in result.stdout,
            result.stdout,
            result.stderr,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
