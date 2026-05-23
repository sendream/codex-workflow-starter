#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def run_stdin(command: list[str], cwd: Path, stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, input=stdin, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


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


def reviewer_assessment_fixture(root: Path, kind: str) -> None:
    if kind == "standard-missing":
        task = """# Task Plan

## Risk Tier
- Tier：standard

## Impact Scope
- Scope：repo
"""
        progress = "# Progress\n\n## Final Evidence Ledger\nnot-needed\n"
    elif kind == "high-missing":
        task = """# Task Plan

## Risk Tier
- Tier：high

## Impact Scope
- Scope：repo
"""
        progress = "# Progress\n\n## Final Evidence Ledger\nnot-needed\n"
    elif kind == "high-assessment-only":
        task = """# Task Plan

## Risk Tier
- Tier：high

## Impact Scope
- Scope：repo
"""
        progress = """# Progress

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | workflow-only high task; no business code, deploy, auth, DB, waiver, or external-system risk |
| Authorization scope | not-needed |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | not-needed |
"""
    elif kind == "release-preferred-missing":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| deploy smoke | remote window unavailable | rollback evidence captured | conditional | owner |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | not-needed |
| Reason | not-triggered |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | not-needed |
"""
    elif kind == "release-preferred-unavailable":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | unavailable |
| Reason | release external-system deploy rollback dirty-worktree risk; reviewer unavailable in current environment |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Start result | unavailable |
| Reviewer tool | unavailable |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | reviewer-timeout |
| Input package | not-created |
| Review focus | release-risk |
| Secret handling | metadata-only |
| Verdict | review-incomplete |
| Disposition | needs-more-evidence |
| Fallback | local S0/S1 red-team completed with rollback evidence |
"""
    elif kind == "release-preferred-session-no-auth-excuse":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | reviewer-unavailable |
| Reason | release external-system deploy rollback dirty-worktree risk; no user authorization |
| Authorization scope | session |
| Authorization source | user message in current session |
| Start required | yes |
| Start result | unavailable |
| Reviewer tool | Codex subagent |
| Model policy | inherit-main-model |
| Reasoning effort | xhigh |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | release-risk |
| Secret handling | metadata-only |
| Verdict | review-incomplete |
| Disposition | needs-more-evidence |
| Fallback | local S0/S1 red-team completed with rollback evidence |
"""
    elif kind == "release-preferred-session-started":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | started |
| Reason | release external-system deploy rollback dirty-worktree risk; session authorization present |
| Authorization scope | session |
| Authorization source | user message in current session |
| Start required | yes |
| Start result | started |
| Reviewer tool | Codex subagent |
| Model policy | inherit-main-model |
| Reasoning effort | xhigh |
| Timeout policy | review-incomplete |
| Input package | .agent-state/runs/r1/isolated-review/ |
| Review focus | release-risk |
| Secret handling | redacted |
| Verdict | needs-more-evidence |
| Disposition | needs-more-evidence |
| Fallback | not-needed |
"""
    elif kind == "release-preferred-session-tool-unavailable":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | unavailable |
| Reason | release external-system deploy rollback dirty-worktree risk; Codex subagent runtime unavailable |
| Authorization scope | session |
| Authorization source | user message in current session |
| Start required | yes |
| Start result | unavailable |
| Reviewer tool | unavailable |
| Model policy | inherit-main-model |
| Reasoning effort | xhigh |
| Timeout policy | reviewer-timeout |
| Input package | .agent-state/runs/r1/isolated-review/ |
| Review focus | release-risk |
| Secret handling | redacted |
| Verdict | review-incomplete |
| Disposition | needs-more-evidence |
| Fallback | local S0/S1 red-team completed with rollback evidence |
"""
    elif kind == "release-preferred-no-auth":
        task = """# Task Plan

## Risk Tier
- Tier：release

## Impact Scope
- Scope：external-system
"""
        progress = """# Progress

## Release Artifact Source Gate
| item | value |
|---|---|
| Required | yes |
| Source mode | allowed-diff-build |
| Artifact | container |
| Unrelated dirty source disposition | reviewed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | not-authorized |
| Reason | release external-system deploy rollback dirty-worktree risk; no user authorization for reviewer |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-authorized |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | release-risk |
| Secret handling | metadata-only |
| Verdict | review-incomplete |
| Disposition | needs-more-evidence |
| Fallback | local S0/S1 red-team completed with rollback evidence |
"""
    else:
        raise ValueError(f"unknown reviewer assessment fixture kind: {kind}")

    write(root / "task_plan.md", task)
    write(root / "progress.md", progress)


def active_migration_fixture(root: Path, valid: bool) -> None:
    scripts_dir = root / ".agents" / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    for script_name in (
        "validate-traceability.py",
        "validate-evidence-waivers.py",
        "validate-reviewer-assessment.py",
    ):
        shutil.copy2(ROOT / ".agents" / "scripts" / script_name, scripts_dir / script_name)

    if valid:
        write(
            root / "task_plan.md",
            """# Task Plan

## Active Task Snapshot
- Current task: `active-migration-fixture`

## Risk Tier
- Tier：high

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | user | active workflow task | run validation | validator exits pass | none | A1 | command | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 | S1 | command | migration validator | none | none | block | .agent-state/runs/r1/migration.txt |
""",
        )
        write(
            root / "progress.md",
            """# Progress

## Current Status
- Task: `active-migration-fixture`
- Current phase: validation

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | S1 | PASS | command | PASS | .agent-state/runs/r1/migration.txt | migrated |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow-only migration check; no deploy, auth, DB, release artifact, or external-system risk |
| Authorization scope | not-needed |
| Authorization source | not-needed |
| Start required | no |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Input package | not-created |
| Review focus | not-needed |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | source validators |
""",
        )
        write(
            root / "findings.md",
            """# Findings

## Active Task
- `active-migration-fixture`

## Reboot Facts
- 当前 active task：`active-migration-fixture`
""",
        )
    else:
        write(
            root / "task_plan.md",
            """# Task Plan

## Active Task Snapshot
- Current task: `active-migration-fixture`

## Risk Tier
- Tier：high

## Requirement Contract
- Non-goals: do not start coding; read-only analysis only; do not implement beyond health-check scaffold.

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 | pending | command | tests | none | none | block | pending |
""",
        )
        write(
            root / "progress.md",
            """# Progress

## Current Status
- Task: `active-migration-fixture`
- Stage: backend implemented

## Run Evidence
| command / check | result | notes |
|---|---|---|
| pytest backend/tests -q | pass | backend implementation tests passed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | local-checklist fallback |
| Reason | high task |
""",
        )
        write(
            root / "findings.md",
            """# Findings

## Active Task
- `active-migration-fixture`
""",
        )


def active_migration_id_mismatch_fixture(root: Path) -> None:
    active_migration_fixture(root, valid=True)
    progress = (root / "progress.md").read_text(encoding="utf-8").replace(
        "Task: `active-migration-fixture`",
        "Task: `different-active-task`",
    )
    write(root / "progress.md", progress)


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


def execution_loop_fixture(root: Path, valid: bool) -> None:
    changed_strategy = "yes" if valid else "no"
    blocker = "none" if valid else "待填写"
    write(
        root / "task_plan.md",
        """# Task Plan

## Risk Tier
- Tier：high
- Impact Scope：external-system
""",
    )
    write(
        root / "progress.md",
        f"""# Progress

## Execution Loop Health
| item | value |
|---|---|
| exit_reason | retry-limit |
| failed_command_or_tool | command:ssh-upload |
| failure_signature | error_hash:abc123 |
| retry_count | 2 |
| changed_strategy | {changed_strategy} |
| blocker | {blocker} |

## Failure Loop Guard
| issue | strikes | last evidence | next action | known-bad path status | environment debt status |
|---|---|---|---|---|---|
| WSL SSH upload hangs | 2 | .agent-state/runs/r1/ssh.txt | change-approach | checked | recorded |
""",
    )


def overclaim_fixture(root: Path, kind: str) -> None:
    if kind == "pass-no-evidence":
        write(
            root / "task_plan.md",
            """# Task Plan

## Risk Tier
- Tier：high
""",
        )
        write(
            root / "progress.md",
            """# Progress

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | not-needed | PASS | none | PASS | none | claimed without evidence |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
""",
        )
    elif kind == "waived-no-waiver":
        write(
            root / "task_plan.md",
            """# Task Plan

## Risk Tier
- Tier：release
""",
        )
        write(
            root / "progress.md",
            """# Progress

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| A1 | not-needed | WAIVED | manual | WAIVED | .agent-state/runs/r1/manual.txt | missing waiver |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |
""",
        )
    else:
        raise ValueError(f"unknown overclaim fixture kind: {kind}")


def overlay_fixture(root: Path) -> None:
    for rel in (
        "AGENTS.md",
        "code_review.md",
        ".rgignore",
        ".geminiignore",
        ".agents/references/workflow-details.md",
        ".agents/references/project-conventions.md",
        ".agents/references/common-pitfalls.md",
        ".agents/references/tooling-map.md",
        ".agents/skills/planning-with-files/SKILL.md",
        ".agents/skills/requirements-to-plan/SKILL.md",
        ".agents/skills/ship-check/SKILL.md",
        ".agents/templates/task_plan.md",
        ".agents/templates/progress.md",
        ".agents/templates/findings.md",
        ".agents/scripts/classify-worktree-dirty.py",
        ".agents/scripts/validate-active-task-migration.py",
        ".agents/scripts/validate-evidence-waivers.py",
        ".agents/scripts/validate-release-artifact-source.py",
        ".agents/scripts/validate-reviewer-assessment.py",
        ".agents/scripts/verify-workflow-smoke.sh",
        ".agents/scripts/run-workflow-evals.sh",
    ):
        write(root / rel, f"fixture for {rel}\n")
    write(
        root / ".gitignore",
        """/AGENTS.md
/code_review.md
/task_plan.md
/progress.md
/findings.md
/.agents/
/.agent-state/
/.rgignore
/.geminiignore
""",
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

        reviewer_assessment_fixture(tmp_root / "reviewer-standard-missing", "standard-missing")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-standard-missing"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator allows standard missing assessment", result.returncode == 0, result.stdout, result.stderr)

        reviewer_assessment_fixture(tmp_root / "reviewer-high-missing", "high-missing")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-high-missing"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "reviewer assessment validator rejects high missing assessment",
            result.returncode != 0 and "require" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        reviewer_assessment_fixture(tmp_root / "reviewer-high-assessment-only", "high-assessment-only")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-high-assessment-only"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator accepts high assessment-only with reason", result.returncode == 0, result.stdout, result.stderr)

        reviewer_assessment_fixture(tmp_root / "reviewer-release-preferred-missing", "release-preferred-missing")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-preferred-missing"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "reviewer assessment validator rejects release preferred trigger marked not-needed",
            result.returncode != 0 and "preferred" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        reviewer_assessment_fixture(tmp_root / "reviewer-release-preferred-unavailable", "release-preferred-unavailable")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-preferred-unavailable"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator accepts release unavailable with fallback", result.returncode == 0, result.stdout, result.stderr)

        reviewer_assessment_fixture(tmp_root / "reviewer-release-session-no-auth-excuse", "release-preferred-session-no-auth-excuse")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-session-no-auth-excuse"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "reviewer assessment validator rejects no-authorization excuse when session authorization exists",
            result.returncode != 0 and "authorization" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        reviewer_assessment_fixture(tmp_root / "reviewer-release-session-started", "release-preferred-session-started")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-session-started"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator accepts authorized started reviewer", result.returncode == 0, result.stdout, result.stderr)

        reviewer_assessment_fixture(tmp_root / "reviewer-release-session-tool-unavailable", "release-preferred-session-tool-unavailable")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-session-tool-unavailable"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator accepts authorized reviewer with concrete tool unavailable fallback", result.returncode == 0, result.stdout, result.stderr)

        reviewer_assessment_fixture(tmp_root / "reviewer-release-no-auth", "release-preferred-no-auth")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-reviewer-assessment.py"),
                "--root",
                str(tmp_root / "reviewer-release-no-auth"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("reviewer assessment validator accepts explicit no-authorization fallback", result.returncode == 0, result.stdout, result.stderr)

        active_migration_fixture(tmp_root / "active-migration-valid", valid=True)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-active-task-migration.py"),
                "--root",
                str(tmp_root / "active-migration-valid"),
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("active task migration validator accepts migrated high task", result.returncode == 0, result.stdout, result.stderr)

        active_migration_fixture(tmp_root / "active-migration-invalid", valid=False)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-active-task-migration.py"),
                "--root",
                str(tmp_root / "active-migration-invalid"),
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "active task migration validator rejects stale high task after workflow sync",
            result.returncode != 0 and "phase drift" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

        active_migration_id_mismatch_fixture(tmp_root / "active-migration-id-mismatch")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-active-task-migration.py"),
                "--root",
                str(tmp_root / "active-migration-id-mismatch"),
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "active task migration validator rejects active task id mismatch",
            result.returncode != 0 and "active task id mismatch" in result.stdout.lower(),
            result.stdout,
            result.stderr,
        )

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

        execution_loop_fixture(tmp_root / "loop-valid", valid=True)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-execution-loop-health.py"),
                "--root",
                str(tmp_root / "loop-valid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("execution loop health validator accepts changed strategy after repeated failure", result.returncode == 0, result.stdout, result.stderr)

        execution_loop_fixture(tmp_root / "loop-invalid", valid=False)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-execution-loop-health.py"),
                "--root",
                str(tmp_root / "loop-invalid"),
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "execution loop health validator rejects repeated failure without changed strategy",
            result.returncode != 0 and "changed_strategy" in result.stdout,
            result.stdout,
            result.stderr,
        )

        overclaim_fixture(tmp_root / "overclaim-pass-no-evidence", "pass-no-evidence")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-evidence-waivers.py"),
                "--root",
                str(tmp_root / "overclaim-pass-no-evidence"),
                "--task-plan",
                "task_plan.md",
                "--progress",
                "progress.md",
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "agent over-claim eval rejects PASS without evidence",
            result.returncode != 0 and "PASS requires" in result.stdout,
            result.stdout,
            result.stderr,
        )

        overclaim_fixture(tmp_root / "overclaim-waived-no-waiver", "waived-no-waiver")
        result = run(
            [
                sys.executable,
                str(scripts / "validate-evidence-waivers.py"),
                "--root",
                str(tmp_root / "overclaim-waived-no-waiver"),
                "--task-plan",
                "task_plan.md",
                "--progress",
                "progress.md",
                "--strict-trigger",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "agent over-claim eval rejects WAIVED without matching waiver",
            result.returncode != 0 and "WAIVED requires" in result.stdout,
            result.stdout,
            result.stderr,
        )

        result = run_stdin(
            [
                sys.executable,
                str(scripts / "sensitive-command-guard.py"),
                str(tmp_root),
            ],
            tmp_root,
            json.dumps({"command": "rm -rf /"}),
        )
        failures += expect(
            "sensitive command guard hardline-blocks root removal without strict flag",
            result.returncode == 0 and '"decision": "block"' in result.stdout and '"hardline": true' in result.stdout,
            result.stdout,
            result.stderr,
        )

        overlay_valid = tmp_root / "overlay-valid"
        overlay_fixture(overlay_valid)
        result = run(["git", "init"], overlay_valid)
        failures += expect("overlay fixture git init", result.returncode == 0, result.stdout, result.stderr)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-workflow-overlay-boundary.py"),
                "--root",
                str(overlay_valid),
                "--staged-only",
                "--require-local-exclude",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect("workflow overlay validator accepts local untracked overlay with excludes", result.returncode == 0, result.stdout, result.stderr)

        overlay_staged = tmp_root / "overlay-staged"
        overlay_fixture(overlay_staged)
        result = run(["git", "init"], overlay_staged)
        failures += expect("overlay staged fixture git init", result.returncode == 0, result.stdout, result.stderr)
        result = run(["git", "add", "-f", "AGENTS.md"], overlay_staged)
        failures += expect("overlay staged fixture stages AGENTS", result.returncode == 0, result.stdout, result.stderr)
        result = run(
            [
                sys.executable,
                str(scripts / "validate-workflow-overlay-boundary.py"),
                "--root",
                str(overlay_staged),
                "--staged-only",
                "--require-local-exclude",
                "--format",
                "json",
            ],
            tmp_root,
        )
        failures += expect(
            "workflow overlay validator rejects staged overlay file",
            result.returncode != 0 and "workflow overlay files are staged" in result.stdout,
            result.stdout,
            result.stderr,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
