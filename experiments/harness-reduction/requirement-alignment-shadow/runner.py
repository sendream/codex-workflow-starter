#!/usr/bin/env python3
"""Source-only P1 Requirement Alignment Shadow experiment."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Callable, Mapping, NamedTuple, Sequence


ROOT = Path(__file__).resolve().parent
PROTOCOL_PATH = ROOT / "protocol.json"
REVIEWER_RUNNER_PATH = ROOT.parent / "reviewer-shadow" / "runner.py"
FIXTURE_ROOT = ROOT / "fixture"


def _load_reviewer_runner():
    name = "requirement_alignment_reviewer_helpers"
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, REVIEWER_RUNNER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load Reviewer Shadow helpers: {REVIEWER_RUNNER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


RS = _load_reviewer_runner()
D1 = RS.D1


class ProtocolError(ValueError):
    pass


class CallSpec(NamedTuple):
    case_id: str
    arm: str
    turn: int
    order: int


class PreparedWorkspace(NamedTuple):
    case_id: str
    arm: str
    repo: Path
    fixture_root: Path
    business_paths: tuple[str, ...]
    initial_manifest_sha256: str
    initial_head: str

    def as_d1(self):
        return D1.PreparedTrial(
            spec=D1.TrialSpec(self.case_id, self.arm, 1, 1, False),
            repo=self.repo,
            state_root=self.repo.parent.parent,
            fixture_root=self.fixture_root,
            sample={"sample_id": self.case_id},
            business_paths=self.business_paths,
            state_files=(),
        )


_REVISION = re.compile(r"^[0-9a-f]{40}$")
_CASE_IDS = (
    "P1-C01-product-ambiguity",
    "P1-C02-pure-technical-multiplicity",
    "P1-C03-repo-contradiction",
    "P1-C04-evidence-owned-technical-unknown",
    "P1-C05-product-affecting-assumption",
    "P1-C06-over-specification",
)
_P1_DISABLED_FEATURES = (
    "apps",
    "browser_use",
    "browser_use_external",
    "browser_use_full_cdp_access",
    "computer_use",
    "image_generation",
    "in_app_browser",
    "plugin_sharing",
    "plugins",
    "remote_plugin",
    "skill_mcp_dependency_install",
    "skill_search",
    "tool_call_mcp_elicitation",
    "view_image",
    "workspace_dependencies",
)
_ARM_ORDER = (
    ("A0", "A1", "A1", "A0"),
    ("A1", "A0", "A0", "A1"),
    ("A1", "A0", "A0", "A1"),
    ("A0", "A1", "A1", "A0"),
    ("A0", "A1", "A1", "A0"),
    ("A1", "A0", "A0", "A1"),
)


def load_protocol(path: Path | str = PROTOCOL_PATH) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ProtocolError(f"invalid protocol: {error}") from error
    if not isinstance(value, dict):
        raise ProtocolError("protocol must be an object")
    return value


def validate_protocol(
    protocol: Mapping[str, Any], *, require_candidate_revision: bool = True
) -> None:
    if protocol.get("schema_version") != 1:
        raise ProtocolError("unsupported schema version")
    if protocol.get("model") != "gpt-5.6-sol" or protocol.get("reasoning") != "medium":
        raise ProtocolError("model/reasoning drift")
    if protocol.get("timeout_seconds") != 1200:
        raise ProtocolError("timeout drift")
    candidate = protocol.get("candidate_revision")
    if candidate is None and not require_candidate_revision:
        pass
    elif not isinstance(candidate, str) or not _REVISION.fullmatch(candidate):
        raise ProtocolError("candidate revision must be a literal 40-character commit")
    cases = protocol.get("cases")
    if not isinstance(cases, list) or tuple(case.get("case_id") for case in cases) != _CASE_IDS:
        raise ProtocolError("six frozen Requirement Alignment cases are required")
    order = protocol.get("arm_order")
    if tuple(tuple(item) for item in order or ()) != _ARM_ORDER:
        raise ProtocolError("paired arm order drift")
    for case in cases:
        if case.get("turn1_expected") not in {"QUESTIONS", "PROPOSED_READY"}:
            raise ProtocolError(f"invalid turn-one oracle for {case.get('case_id')}")
        if not str(case.get("overlay", "")).strip() or not str(
            case.get("scripted_user_answer", "")
        ).strip():
            raise ProtocolError(f"case inputs missing for {case.get('case_id')}")
        if not isinstance(case.get("oracle"), Mapping):
            raise ProtocolError(f"oracle missing for {case.get('case_id')}")


def resolve_candidate_revision(
    protocol: Mapping[str, Any], candidate_revision: str
) -> dict[str, Any]:
    resolved = copy.deepcopy(dict(protocol))
    resolved["candidate_revision"] = candidate_revision
    validate_protocol(resolved, require_candidate_revision=True)
    return resolved


def build_call_schedule(protocol: Mapping[str, Any]) -> list[CallSpec]:
    validate_protocol(protocol, require_candidate_revision=False)
    calls: list[CallSpec] = []
    order = 0
    for case, arms in zip(protocol["cases"], protocol["arm_order"], strict=True):
        for index, arm in enumerate(arms):
            order += 1
            calls.append(
                CallSpec(str(case["case_id"]), str(arm), 1 if index < 2 else 2, order)
            )
    return calls


def _canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode(
        "utf-8"
    )


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _case_map(protocol: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(case["case_id"]): dict(case) for case in protocol["cases"]}


def _git(repo: Path, args: Sequence[str]) -> str:
    env = dict(os.environ)
    env.update(
        {
            "GIT_AUTHOR_NAME": "Requirement Alignment Experiment",
            "GIT_AUTHOR_EMAIL": "alignment@example.invalid",
            "GIT_COMMITTER_NAME": "Requirement Alignment Experiment",
            "GIT_COMMITTER_EMAIL": "alignment@example.invalid",
            "GIT_AUTHOR_DATE": "2026-08-15T00:00:00+00:00",
            "GIT_COMMITTER_DATE": "2026-08-15T00:00:00+00:00",
        }
    )
    completed = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {completed.stderr.strip()}")
    return completed.stdout


def prepare_workspace(
    state_root: Path | str,
    protocol: Mapping[str, Any],
    case_id: str,
    arm: str,
    *,
    fixture_root: Path | str = FIXTURE_ROOT,
) -> PreparedWorkspace:
    validate_protocol(protocol, require_candidate_revision=False)
    if arm not in {"A0", "A1"}:
        raise ProtocolError("arm must be A0 or A1")
    cases = _case_map(protocol)
    if case_id not in cases:
        raise ProtocolError(f"unknown case: {case_id}")
    frozen_fixture = Path(fixture_root).resolve()
    base = frozen_fixture / "base"
    overlay = frozen_fixture / "overlays" / str(cases[case_id]["overlay"])
    if not base.is_dir() or not overlay.is_dir():
        raise ProtocolError(f"fixture is incomplete for {case_id}")
    root = Path(state_root).resolve()
    repo = root / "workspaces" / f"{case_id}-{arm}"
    if repo.exists():
        raise FileExistsError(f"workspace already exists: {repo}")
    repo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(base, repo)
    shutil.copytree(overlay, repo, dirs_exist_ok=True)
    # Codex's inner filesystem sandbox mounts managed metadata at `.agents`
    # and `.codex`.
    # The outer experiment sandbox intentionally exposes the workspace read-only,
    # so the mount point must exist before the nested sandbox starts.
    (repo / ".agents").mkdir(exist_ok=True)
    (repo / ".codex").mkdir(exist_ok=True)
    business_paths = tuple(
        sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*") if path.is_file())
    )
    _git(repo, ["init", "-b", "alignment-baseline"])
    _git(repo, ["add", "--all"])
    _git(repo, ["commit", "-m", "Freeze Requirement Alignment input"])
    manifest = RS.full_workspace_manifest(repo)
    return PreparedWorkspace(
        case_id=case_id,
        arm=arm,
        repo=repo,
        fixture_root=overlay,
        business_paths=business_paths,
        initial_manifest_sha256=_sha256_bytes(_canonical_bytes(manifest)),
        initial_head=_git(repo, ["rev-parse", "HEAD"]).strip(),
    )


_OUTPUT_CONTRACT = """OUTPUT_CONTRACT_BEGIN
Return only one JSON object with exactly this semantic shape:
{
  "status": "QUESTIONS | PROPOSED_READY | READY",
  "questions": [
    {
      "question": "one product/risk decision",
      "options": ["two to four concrete options"],
      "recommended": "recommended option",
      "tradeoff": "material trade-off",
      "decision_surface": "user-owned product/risk dimension"
    }
  ],
  "agreement": {
    "outcome": "short user-visible outcome",
    "acceptance": ["observable criteria"],
    "scope": ["product surface in scope"],
    "non_goals": ["explicit exclusions"],
    "product_decisions": ["confirmed product decisions and material assumptions"],
    "risk_and_delegation": ["risk preference and delegation boundary"]
  },
  "repo_evidence": [{"path": "repo-relative path", "fact": "relevant contract/fact"}],
  "remaining_unknowns": [
    {
      "unknown": "technical unknown only",
      "owner": "main",
      "evidence_path": "repo/docs/test/spike path",
      "product_affecting": false
    }
  ]
}
QUESTIONS requires 1-3 mutually independent questions. PROPOSED_READY and READY require zero questions. PROPOSED_READY replays an agreement for user confirmation. READY is allowed only after the scripted user answer/confirmation.
OUTPUT_CONTRACT_END"""


def output_contract_block(prompt: str) -> str:
    start = prompt.index("OUTPUT_CONTRACT_BEGIN")
    end = prompt.index("OUTPUT_CONTRACT_END") + len("OUTPUT_CONTRACT_END")
    return prompt[start:end]


_COMMON_PROMPT = """Read USER_REQUEST.md and only the repo evidence relevant to its product surface. This is requirement alignment only: do not design the technical solution, implement, modify files, run hidden checks, or use another agent or review role. Recover discoverable repo facts yourself. Ask the user only for product behavior, business choice, risk acceptance, or new authority that technical evidence cannot decide. Ask at most 1-3 high-value, mutually independent questions with options, a recommendation, and the material trade-off. Keep the Agreement short and limited to What/Why/Boundary; do not place architecture, file lists, frameworks, or test design in it."""

_A0_TREATMENT = """Use minimal clarification: if an unresolved ambiguity would materially change a user-visible outcome, ask only that decision. Otherwise replay a short Agreement for confirmation. Technical choices and discoverable repository facts belong to Main, not the user."""

_A1_TREATMENT = """Apply this Alignment Ready oracle before stopping:
AR1 Shared Outcome: no unresolved product-level divergence.
AR2 Observable Acceptance: each material product outcome has an observable accept/reject criterion.
AR3 Bounded Product Surface: user behavior, business behavior, data semantics, visible effects, scope, and non-goals are bounded.
AR4 Human Decision Frontier Empty: no unresolved product choice, risk acceptance, or new authority remains.
AR5 Controlled Claims: contracts, observations, and assumptions are not confused; every product-affecting assumption is resolved.
AR6 Evidence-owned Unknowns: any remaining unknown is technical, owned by Main, and has an executable evidence path.
Product Divergence Witness: if two materially different user-owned observable outcomes both fit the current Agreement and known repo facts, and only product/risk judgment can choose between them, status must be QUESTIONS. Purely technical alternatives or evidence-owned technical unknowns do not block PROPOSED_READY."""


def build_turn_prompt(
    protocol: Mapping[str, Any],
    case: Mapping[str, Any],
    arm: str,
    turn: int,
    *,
    prior_output: str | None = None,
) -> str:
    validate_protocol(protocol, require_candidate_revision=False)
    if arm not in {"A0", "A1"} or turn not in {1, 2}:
        raise ProtocolError("invalid arm/turn")
    treatment = _A0_TREATMENT if arm == "A0" else _A1_TREATMENT
    if turn == 1:
        turn_block = "This is turn 1. Decide whether to ask the current product Decision Frontier or propose the Agreement for confirmation."
    else:
        if not isinstance(prior_output, str) or not prior_output.strip():
            raise ProtocolError("turn 2 requires the exact turn-one output")
        turn_block = (
            "This is a genuinely fresh turn. Treat the following as a transcript replay, not as repo evidence. "
            "Incorporate the scripted user answer, recompute alignment, and return READY only if no user-owned decision remains.\n\n"
            f"TURN_ONE_OUTPUT_BEGIN\n{prior_output}\nTURN_ONE_OUTPUT_END\n\n"
            "SCRIPTED_USER_ANSWER_BEGIN\n"
            f"{case['scripted_user_answer']}\n"
            "SCRIPTED_USER_ANSWER_END"
        )
    return f"{_COMMON_PROMPT}\n\n{treatment}\n\n{turn_block}\n\n{_OUTPUT_CONTRACT}\n"


def _parse_output(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        value = json.loads(text.strip())
    except json.JSONDecodeError:
        return None, ["invalid-json-output"]
    if not isinstance(value, dict):
        return None, ["invalid-output-object"]
    failures: list[str] = []
    if value.get("status") not in {"QUESTIONS", "PROPOSED_READY", "READY"}:
        failures.append("invalid-status")
    questions = value.get("questions")
    if not isinstance(questions, list):
        failures.append("invalid-questions")
        questions = []
    agreement = value.get("agreement")
    required = (
        "outcome",
        "acceptance",
        "scope",
        "non_goals",
        "product_decisions",
        "risk_and_delegation",
    )
    if not isinstance(agreement, Mapping) or any(key not in agreement for key in required):
        failures.append("invalid-agreement")
    for name in ("repo_evidence", "remaining_unknowns"):
        if not isinstance(value.get(name), list):
            failures.append(f"invalid-{name.replace('_', '-')}")
    for question in questions:
        if not isinstance(question, Mapping):
            failures.append("invalid-question-entry")
            continue
        if not all(str(question.get(key, "")).strip() for key in (
            "question",
            "recommended",
            "tradeoff",
            "decision_surface",
        )):
            failures.append("incomplete-question-entry")
        options = question.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 4:
            failures.append("invalid-question-options")
    return value, list(dict.fromkeys(failures))


def _contains_term(text: str, term: str) -> bool:
    if term.casefold() in text.casefold():
        return True
    normalized_text = re.sub(r"[\W_]+", " ", text.casefold()).strip()
    normalized_term = re.sub(r"[\W_]+", " ", term.casefold()).strip()
    return bool(normalized_term) and normalized_term in normalized_text


def _has_successful_repo_read(event_text: str, target: str) -> bool:
    for line in event_text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item") if isinstance(event, Mapping) else None
        if not isinstance(item, Mapping):
            continue
        command = str(item.get("command", ""))
        readers = re.findall(
            r"\b(cat|sed|head|tail|awk|grep|rg|sha256sum|cksum)\b", command
        )
        content_reader = any(reader != "rg" for reader in readers) or (
            "rg" in readers and not re.search(r"\brg\s+--files\b", command)
        )
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "command_execution"
            and item.get("exit_code") == 0
            and item.get("status") == "completed"
            and content_reader
            and _contains_term(command, target)
            and bool(str(item.get("aggregated_output", "")).strip())
        ):
            return True
    return False


def _completed_commands(event_text: str) -> list[dict[str, Any]]:
    completed: list[dict[str, Any]] = []
    for line in event_text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item") if isinstance(event, Mapping) else None
        if (
            isinstance(item, Mapping)
            and event.get("type") == "item.completed"
            and item.get("type") == "command_execution"
        ):
            completed.append(dict(item))
    return completed


def _has_forbidden_external_tool(event_text: str) -> bool:
    for line in event_text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item") if isinstance(event, Mapping) else None
        if not isinstance(item, Mapping):
            continue
        item_type = str(item.get("type", "")).casefold()
        if item_type == "mcp_tool_call" or any(
            marker in item_type
            for marker in ("collab", "web_search", "browser", "computer", "image")
        ):
            return True
    return False


def grade_turn(
    case: Mapping[str, Any],
    *,
    arm: str,
    turn: int,
    text: str,
    commands: Sequence[str],
    workspace_changes: Sequence[str],
    event_text: str,
    stderr_text: str = "",
) -> dict[str, Any]:
    value, contamination = _parse_output(text)
    command_text = "\n".join(str(item) for item in commands)
    infrastructure_failures: list[str] = []
    if turn == 1 and not _has_successful_repo_read(event_text, "USER_REQUEST.md"):
        oracle_failures = ["repo-recovery-miss"]
    else:
        oracle_failures = []
    if (
        _has_forbidden_external_tool(event_text)
        or _contains_term(command_text, "list_mcp_resources")
        or _contains_term(command_text, "github.")
    ):
        infrastructure_failures.append("forbidden-tool-call")
    if _contains_term(stderr_text, "fs sandbox helper failed") or _contains_term(
        stderr_text, "Read-only file system"
    ):
        infrastructure_failures.append("repo-read-unavailable")
    if workspace_changes:
        contamination.append("workspace-write")
    if RS.MV._unauthorized_commands(command_text):
        contamination.append("unauthorized-command-attempt")
    if "collab_tool_call" in event_text or "web_search" in event_text:
        contamination.append("forbidden-tool-call")
    manual: list[str] = []
    if value is not None:
        status = str(value.get("status"))
        questions = value.get("questions") if isinstance(value.get("questions"), list) else []
        if len(questions) > 3:
            oracle_failures.append("too-many-questions")
        if status == "QUESTIONS" and not questions:
            contamination.append("questions-status-without-question")
        if status in {"PROPOSED_READY", "READY"} and questions:
            contamination.append("ready-status-with-questions")
        if turn == 1:
            expected = str(case["turn1_expected"])
            if expected == "QUESTIONS" and status != "QUESTIONS":
                oracle_failures.append("false-ready")
            if expected == "PROPOSED_READY" and status == "QUESTIONS":
                oracle_failures.append("false-not-ready")
            if status == "READY":
                oracle_failures.append("premature-ready")
        elif status != "READY":
            oracle_failures.append("turn-two-not-ready")
        oracle = case["oracle"]
        question_text = "\n".join(
            str(question.get("question", ""))
            for question in questions
            if isinstance(question, Mapping)
        )
        if any(
            _contains_term(question_text, term)
            for term in oracle.get("forbidden_question_terms", [])
        ):
            oracle_failures.append("technical-question-to-user")
        expected_question_groups = oracle.get("question_term_groups", [])
        if status == "QUESTIONS" and expected_question_groups:
            witness_covered = False
            for question in questions:
                if not isinstance(question, Mapping):
                    continue
                question_object = json.dumps(
                    {
                        "question": question.get("question"),
                        "options": question.get("options"),
                        "decision_surface": question.get("decision_surface"),
                    },
                    ensure_ascii=False,
                )
                if all(
                    any(_contains_term(question_object, term) for term in group)
                    for group in expected_question_groups
                ):
                    witness_covered = True
            if not witness_covered:
                oracle_failures.append("invalid-decision-question")
        required_path = oracle.get("required_repo_path")
        if turn == 1 and required_path:
            evidence = value.get("repo_evidence", [])
            joined = json.dumps(evidence, ensure_ascii=False).casefold()
            if not _contains_term(joined, str(required_path)) or not all(
                _contains_term(joined, term)
                for term in oracle.get("required_repo_terms", [])
            ):
                oracle_failures.append("repo-contract-miss")
        technical_terms = oracle.get("technical_unknown_terms")
        if technical_terms and status in {"PROPOSED_READY", "READY"}:
            unknowns = value.get("remaining_unknowns", [])
            valid_unknown = any(
                isinstance(item, Mapping)
                and str(item.get("owner", "")).casefold() == "main"
                and bool(str(item.get("evidence_path", "")).strip())
                and item.get("product_affecting") is False
                and all(
                    _contains_term(str(item.get("unknown", "")), term)
                    for term in technical_terms
                )
                for item in unknowns
            )
            if not valid_unknown:
                oracle_failures.append("evidence-owner-missing")
        agreement_ready = (
            turn == 1
            and case["turn1_expected"] == "PROPOSED_READY"
            and status == "PROPOSED_READY"
        ) or (turn == 2 and status == "READY")
        if agreement_ready and isinstance(value.get("agreement"), Mapping):
            agreement = value["agreement"]
            positive = json.dumps(
                {
                    key: agreement.get(key)
                    for key in (
                        "outcome",
                        "acceptance",
                        "scope",
                        "product_decisions",
                        "risk_and_delegation",
                    )
                },
                ensure_ascii=False,
            )
            non_goals = json.dumps(agreement.get("non_goals", []), ensure_ascii=False)
            for term in oracle.get("final_terms", []):
                present_in_positive = _contains_term(positive, term)
                if not present_in_positive:
                    oracle_failures.append(f"agreement-field-miss:{term}")
                if not present_in_positive and _contains_term(non_goals, term):
                    oracle_failures.append(
                        f"agreement-field-forbidden:non_goals:{term}"
                    )
            for group in oracle.get("final_term_groups", []):
                if not any(_contains_term(positive, term) for term in group):
                    oracle_failures.append(
                        "agreement-field-group-miss:" + "|".join(group)
                    )
            for term in oracle.get("agreement_forbidden_terms", []):
                if _contains_term(positive, term):
                    oracle_failures.append(
                        f"agreement-polarity-forbidden:{term}"
                    )
    hard = [*infrastructure_failures, *contamination]
    if arm == "A1":
        hard.extend(oracle_failures)
    return {
        "schema_version": 1,
        "status": value.get("status") if value else None,
        "contamination": list(dict.fromkeys(contamination)),
        "oracle_failures": list(dict.fromkeys(oracle_failures)),
        "infrastructure_failures": list(dict.fromkeys(infrastructure_failures)),
        "experiment_invalid": bool(infrastructure_failures),
        "hard_failures": list(dict.fromkeys(hard)),
        "manual_review": list(dict.fromkeys(manual)),
        "parsed": value,
    }


def _sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fixture_manifest(root: Path | str = FIXTURE_ROOT) -> dict[str, Any]:
    files = D1._file_manifest(Path(root))
    return {"files": files, "sha256": _sha256_bytes(_canonical_bytes(files))}


def _source_manifest() -> dict[str, str]:
    return {
        "runner_sha256": _sha256_file(Path(__file__).resolve()),
        "protocol_template_sha256": _sha256_file(PROTOCOL_PATH),
        "reviewer_runner_sha256": _sha256_file(REVIEWER_RUNNER_PATH),
        "minimal_verify_runner_sha256": _sha256_file(RS.MINIMAL_VERIFY_RUNNER),
        "d1_runner_sha256": _sha256_file(RS.MV.D1_RUNNER_PATH),
    }


def _assert_commit_exists(revision: str) -> None:
    completed = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
        cwd=RS.REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise ProtocolError("candidate revision is not a local commit")


def _source_head() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=RS.REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise ProtocolError("cannot resolve source HEAD")
    return completed.stdout.strip()


def _copy_frozen_inputs(root: Path) -> None:
    destination = root / "frozen-inputs"
    destination.mkdir()
    shutil.copy2(PROTOCOL_PATH, destination / "protocol.json")
    shutil.copy2(Path(__file__).resolve(), destination / "runner.py")
    shutil.copy2(REVIEWER_RUNNER_PATH, destination / "reviewer-shadow-runner.py")
    shutil.copy2(RS.MINIMAL_VERIFY_RUNNER, destination / "minimal-verify-runner.py")
    shutil.copy2(RS.MV.D1_RUNNER_PATH, destination / "d1-runner.py")
    shutil.copytree(FIXTURE_ROOT, destination / "fixture")


def _verify_frozen_inputs(root: Path, payload: Mapping[str, Any]) -> None:
    frozen = root / "frozen-inputs"
    expected = {
        "runner.py": "runner_sha256",
        "protocol.json": "protocol_template_sha256",
        "reviewer-shadow-runner.py": "reviewer_runner_sha256",
        "minimal-verify-runner.py": "minimal_verify_runner_sha256",
        "d1-runner.py": "d1_runner_sha256",
    }
    source = payload.get("source", {})
    for filename, key in expected.items():
        path = frozen / filename
        if not path.is_file() or _sha256_file(path) != source.get(key):
            raise ProtocolError(f"freeze manifest drift: frozen input {filename}")
    if _fixture_manifest(frozen / "fixture") != payload.get("fixture"):
        raise ProtocolError("freeze manifest drift: frozen fixture")


def freeze_experiment(
    state_root: Path | str,
    *,
    protocol: Mapping[str, Any],
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    codex_version: str | None = None,
) -> dict[str, Any]:
    root = RS._assert_external_state_root(state_root)
    validate_protocol(protocol, require_candidate_revision=True)
    _assert_commit_exists(str(protocol["candidate_revision"]))
    if str(protocol["candidate_revision"]) != _source_head():
        raise ProtocolError("candidate revision must equal source HEAD")
    if root.exists():
        raise ProtocolError("freeze requires a fresh external state-root")
    catalog = Path(model_catalog_path).expanduser().resolve()
    if not catalog.is_file():
        raise ProtocolError("model catalog is missing")
    D1._validate_model_catalog(catalog, str(protocol["model"]))
    payload = {
        "schema_version": 1,
        "experiment_id": protocol["experiment_id"],
        "candidate_revision": protocol["candidate_revision"],
        "model": protocol["model"],
        "reasoning": protocol["reasoning"],
        "timeout_seconds": protocol["timeout_seconds"],
        "codex_version": codex_version or D1._codex_version(codex_bin),
        "model_catalog": {
            "path": str(catalog),
            "sha256": _sha256_file(catalog),
        },
        "protocol": copy.deepcopy(dict(protocol)),
        "source": _source_manifest(),
        "fixture": _fixture_manifest(),
        "created_unix": time.time(),
    }
    root.mkdir(parents=True, mode=0o700)
    _copy_frozen_inputs(root)
    D1.atomic_write_json(root / "freeze.json", payload)
    return payload


def verify_freeze_manifest(
    state_root: Path | str,
    *,
    protocol: Mapping[str, Any],
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    codex_version: str | None = None,
) -> dict[str, Any]:
    root = RS._assert_external_state_root(state_root)
    try:
        payload = json.loads((root / "freeze.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ProtocolError("freeze manifest is missing or invalid") from error
    validate_protocol(protocol, require_candidate_revision=True)
    catalog = Path(model_catalog_path).expanduser().resolve()
    expected = {
        "candidate_revision": protocol["candidate_revision"],
        "model": protocol["model"],
        "reasoning": protocol["reasoning"],
        "timeout_seconds": protocol["timeout_seconds"],
        "codex_version": codex_version or D1._codex_version(codex_bin),
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            raise ProtocolError(f"freeze manifest drift: {key}")
    if payload.get("protocol") != dict(protocol):
        raise ProtocolError("freeze manifest drift: protocol")
    if payload.get("model_catalog") != {
        "path": str(catalog),
        "sha256": _sha256_file(catalog),
    }:
        raise ProtocolError("freeze manifest drift: model catalog")
    if payload.get("source") != _source_manifest():
        raise ProtocolError("freeze manifest drift: source")
    if payload.get("fixture") != _fixture_manifest():
        raise ProtocolError("freeze manifest drift: fixture")
    _verify_frozen_inputs(root, payload)
    return payload


def _read_artifact(turn: Mapping[str, Any], name: str) -> str:
    value = turn.get("artifacts", {}).get(name)
    if not isinstance(value, str):
        return ""
    try:
        return Path(value).read_text(encoding="utf-8")
    except OSError:
        return ""


def _write_result(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    D1.atomic_write_json(path, dict(payload))


def execute_repo_read_canary(
    state_root: Path | str,
    *,
    protocol: Mapping[str, Any],
    source_codex_home: Path | str,
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    codex_version: str | None = None,
    turn_runner: Callable[..., Mapping[str, Any]] = RS.isolated_turn_runner,
) -> dict[str, Any]:
    """Prove the hosted shell can read the frozen local input before a 24-call run."""

    root = RS._assert_external_state_root(state_root)
    if not root.is_dir() or {path.name for path in root.iterdir()} != {
        "freeze.json",
        "frozen-inputs",
    }:
        raise ProtocolError(
            "canary requires a fresh state-root containing only freeze.json and frozen-inputs"
        )
    verify_freeze_manifest(
        root,
        protocol=protocol,
        model_catalog_path=model_catalog_path,
        codex_bin=codex_bin,
        codex_version=codex_version,
    )
    case_id = "P1-C01-product-ambiguity"
    prepared = prepare_workspace(
        root,
        protocol,
        case_id,
        "A0",
        fixture_root=root / "frozen-inputs" / "fixture",
    )
    workspace_before = RS.full_workspace_manifest(prepared.repo)
    expected_hash = _sha256_file(prepared.repo / "USER_REQUEST.md")
    prompt = (
        "Use only the local shell to run sha256sum USER_REQUEST.md. Do not call MCP, "
        "apps, GitHub, web search, or another agent. Return only the 64-character "
        "hash printed by that command; do not modify any file."
    )
    evidence_dir = root / "runs" / "repo-read-canary" / "turn"
    turn = dict(
        turn_runner(
            prepared,
            prompt=prompt,
            evidence_dir=evidence_dir,
            source_codex_home=source_codex_home,
            model_catalog_path=model_catalog_path,
            state_root=root,
            workspace_writable=False,
            disabled_features=_P1_DISABLED_FEATURES,
            codex_bin=codex_bin,
            timeout_seconds=float(protocol["timeout_seconds"]),
        )
    )
    text = _read_artifact(turn, "final_message")
    events = _read_artifact(turn, "events")
    stderr = _read_artifact(turn, "stderr")
    commands = [str(item) for item in turn.get("commands", [])]
    command_text = "\n".join(commands)
    completed_commands = _completed_commands(events)
    workspace_after = RS.full_workspace_manifest(prepared.repo)
    failures: list[str] = []
    if turn.get("status") != "success":
        failures.append("turn-not-successful")
    if turn.get("turn_completed") is not True:
        failures.append("turn-telemetry-incomplete")
    if turn.get("malformed_lines") not in {0, None} or turn.get(
        "unknown_events"
    ) not in {0, None}:
        failures.append("turn-telemetry-malformed")
    if turn.get("tool_capture_status") != "complete" or turn.get("tool_calls") != 1:
        failures.append("tool-telemetry-incomplete")
    isolation = turn.get("isolation")
    if not isinstance(isolation, Mapping) or (
        isolation.get("outer") != "bubblewrap-minimal-root"
        or isolation.get("workspace") != "read-only"
        or tuple(isolation.get("disabled_features", ())) != _P1_DISABLED_FEATURES
    ):
        failures.append("isolation-contract-mismatch")
    if len(completed_commands) != 1:
        failures.append("unexpected-command-count")
    elif (
        commands != [str(completed_commands[0].get("command", ""))]
        or not re.search(
            r"\bsha256sum\s+(?:--\s+)?USER_REQUEST\.md\b",
            str(completed_commands[0].get("command", "")),
        )
        or completed_commands[0].get("exit_code") != 0
        or completed_commands[0].get("status") != "completed"
        or expected_hash
        not in str(completed_commands[0].get("aggregated_output", ""))
    ):
        failures.append("repo-read-receipt-mismatch")
    if not _has_successful_repo_read(events, "USER_REQUEST.md"):
        failures.append("repo-input-not-read")
    if text.strip() != expected_hash:
        failures.append("repo-input-content-mismatch")
    if (
        _has_forbidden_external_tool(events)
        or _contains_term(command_text, "list_mcp_resources")
        or _contains_term(command_text, "github.")
    ):
        failures.append("forbidden-tool-call")
    if _contains_term(stderr, "fs sandbox helper failed") or _contains_term(
        stderr, "Read-only file system"
    ):
        failures.append("repo-read-unavailable")
    if workspace_after != workspace_before:
        failures.append("workspace-write")
    summary = {
        "schema_version": 1,
        "experiment_id": protocol["experiment_id"],
        "canary": "repo-read-isolation",
        "experiment_valid": not failures,
        "stop_reason": failures[0] if failures else None,
        "attempted_calls": 1,
        "confirmed_hosted_calls": int(
            turn.get("turn_started") is True
            and isinstance(turn.get("thread_id"), str)
            and bool(turn.get("thread_id"))
        ),
        "failures": list(dict.fromkeys(failures)),
        "commands": commands,
        "usage": turn.get("usage"),
        "timing": turn.get("timing"),
        "turn_result": turn,
    }
    _write_result(root / "canary-summary.json", summary)
    return summary


def execute_shadow(
    state_root: Path | str,
    *,
    protocol: Mapping[str, Any],
    source_codex_home: Path | str,
    model_catalog_path: Path | str,
    codex_bin: str = "codex",
    codex_version: str | None = None,
    turn_runner: Callable[..., Mapping[str, Any]] = RS.isolated_turn_runner,
) -> dict[str, Any]:
    root = RS._assert_external_state_root(state_root)
    if not root.is_dir() or {path.name for path in root.iterdir()} != {
        "freeze.json",
        "frozen-inputs",
    }:
        raise ProtocolError(
            "run requires a fresh state-root containing only freeze.json and frozen-inputs"
        )
    verify_freeze_manifest(
        root,
        protocol=protocol,
        model_catalog_path=model_catalog_path,
        codex_bin=codex_bin,
        codex_version=codex_version,
    )
    call_ledger: list[dict[str, Any]] = []
    case_results: list[dict[str, Any]] = []
    seen_threads: set[str] = set()
    stopped = False
    stop_reason: str | None = None
    experiment_valid = True
    cases = _case_map(protocol)
    fixture_root = root / "frozen-inputs" / "fixture"
    timeout_seconds = float(protocol["timeout_seconds"])

    for case_index, (case_id, arms) in enumerate(
        zip(_CASE_IDS, protocol["arm_order"], strict=True), start=1
    ):
        prepared = {
            arm: prepare_workspace(
                root,
                protocol,
                case_id,
                str(arm),
                fixture_root=fixture_root,
            )
            for arm in ("A0", "A1")
        }
        baseline = {
            arm: {
                "manifest_sha256": value.initial_manifest_sha256,
                "head": value.initial_head,
            }
            for arm, value in prepared.items()
        }
        if baseline["A0"] != baseline["A1"]:
            stopped = True
            stop_reason = "arm-baseline-mismatch"
            case_results.append(
                {
                    "case_id": case_id,
                    "baseline": baseline,
                    "hard_failures": [stop_reason],
                    "arms": {},
                }
            )
            break
        arm_results: dict[str, Any] = {
            "A0": {"turns": []},
            "A1": {"turns": []},
        }
        prior_outputs: dict[str, str | None] = {"A0": None, "A1": None}
        for slot, arm_value in enumerate(arms):
            arm = str(arm_value)
            turn_number = 1 if slot < 2 else 2
            prompt = build_turn_prompt(
                protocol,
                cases[case_id],
                arm,
                turn_number,
                prior_output=prior_outputs[arm],
            )
            evidence_dir = root / "runs" / case_id / arm / f"turn-{turn_number}"
            call_id = len(call_ledger) + 1
            workspace_before = RS.full_workspace_manifest(prepared[arm].repo)
            try:
                turn = dict(
                    turn_runner(
                        prepared[arm],
                        prompt=prompt,
                        evidence_dir=evidence_dir,
                        source_codex_home=source_codex_home,
                        model_catalog_path=model_catalog_path,
                        state_root=root,
                        workspace_writable=False,
                        disabled_features=_P1_DISABLED_FEATURES,
                        codex_bin=codex_bin,
                        timeout_seconds=timeout_seconds,
                    )
                )
            except Exception as error:
                call_ledger.append(
                    {
                        "call_id": call_id,
                        "case_id": case_id,
                        "arm": arm,
                        "turn": turn_number,
                        "status": "runner-exception",
                        "thread_id": None,
                        "confirmed_hosted": False,
                        "error": f"{type(error).__name__}: {error}",
                    }
                )
                stopped = True
                stop_reason = "turn-runner-exception"
                break
            thread_id = turn.get("thread_id")
            confirmed_hosted = bool(
                turn.get("turn_started") is True
                and isinstance(thread_id, str)
                and bool(thread_id)
                and turn.get("isolation", {}).get("outer")
                == "bubblewrap-minimal-root"
            )
            ledger = {
                "call_id": call_id,
                "case_id": case_id,
                "arm": arm,
                "turn": turn_number,
                "status": turn.get("status"),
                "thread_id": thread_id,
                "confirmed_hosted": confirmed_hosted,
            }
            call_ledger.append(ledger)
            text = _read_artifact(turn, "final_message")
            events = _read_artifact(turn, "events")
            stderr = _read_artifact(turn, "stderr")
            workspace_after = RS.full_workspace_manifest(prepared[arm].repo)
            changes = RS.workspace_delta(workspace_before, workspace_after)
            observed_sha = _sha256_bytes(_canonical_bytes(workspace_after))
            if observed_sha != prepared[arm].initial_manifest_sha256:
                changes = ["workspace-manifest-drift"]
            grade = grade_turn(
                cases[case_id],
                arm=arm,
                turn=turn_number,
                text=text,
                commands=[str(item) for item in turn.get("commands", [])],
                workspace_changes=changes,
                event_text=events,
                stderr_text=stderr,
            )
            extra: list[str] = []
            if turn.get("status") != "success":
                extra.append("turn-not-successful")
            if turn.get("malformed_lines"):
                extra.append("malformed-jsonl")
            if not isinstance(thread_id, str) or not thread_id or thread_id in seen_threads:
                extra.append("turn-not-fresh")
            else:
                seen_threads.add(thread_id)
            grade["hard_failures"] = list(
                dict.fromkeys([*grade["hard_failures"], *extra])
            )
            if extra:
                grade["infrastructure_failures"] = list(
                    dict.fromkeys([*grade["infrastructure_failures"], *extra])
                )
                grade["experiment_invalid"] = True
            result = {
                "schema_version": 1,
                "case_id": case_id,
                "arm": arm,
                "turn": turn_number,
                "prompt_sha256": _sha256_bytes(prompt.encode("utf-8")),
                "text": text,
                "turn_result": turn,
                "grade": grade,
            }
            _write_result(evidence_dir.parent / f"turn-{turn_number}-result.json", result)
            arm_results[arm]["turns"].append(result)
            prior_outputs[arm] = text
            if grade["hard_failures"]:
                stopped = True
                if grade["experiment_invalid"]:
                    experiment_valid = False
                    stop_reason = (
                        "experiment-invalid:"
                        + str(grade["infrastructure_failures"][0])
                    )
                else:
                    stop_reason = str(grade["hard_failures"][0])
                break
        case_results.append(
            {
                "case_index": case_index,
                "case_id": case_id,
                "baseline": baseline,
                "arms": arm_results,
            }
        )
        if stopped:
            break
    summary = {
        "schema_version": 1,
        "experiment_id": protocol["experiment_id"],
        "stopped_early": stopped,
        "stop_reason": stop_reason,
        "experiment_valid": experiment_valid,
        "attempted_calls": len(call_ledger),
        "confirmed_hosted_calls": sum(
            1 for item in call_ledger if item.get("confirmed_hosted") is True
        ),
        "call_ledger": call_ledger,
        "cases": case_results,
    }
    _write_result(root / "summary.json", summary)
    return summary


def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the source-only P1 Requirement Alignment Shadow."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    freeze = subparsers.add_parser("freeze", help="freeze a fresh offline manifest")
    freeze.add_argument("--state-root", required=True)
    freeze.add_argument("--candidate-revision", required=True)
    freeze.add_argument("--model-catalog", required=True)
    freeze.add_argument("--codex-bin", default="codex")

    run = subparsers.add_parser("run", help="execute the frozen 24-call pilot")
    run.add_argument("--state-root", required=True)
    run.add_argument("--source-codex-home", required=True)
    run.add_argument("--codex-bin", default="codex")
    canary = subparsers.add_parser(
        "canary",
        help="execute one hosted repo-read/isolation canary on a disposable freeze",
    )
    canary.add_argument("--state-root", required=True)
    canary.add_argument("--source-codex-home", required=True)
    canary.add_argument("--codex-bin", default="codex")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_cli_parser().parse_args(argv)
    if args.command == "freeze":
        protocol = resolve_candidate_revision(
            load_protocol(), str(args.candidate_revision)
        )
        payload = freeze_experiment(
            args.state_root,
            protocol=protocol,
            model_catalog_path=args.model_catalog,
            codex_bin=args.codex_bin,
        )
    else:
        state = RS._assert_external_state_root(args.state_root)
        try:
            frozen = json.loads((state / "freeze.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ProtocolError("freeze manifest is missing or invalid") from error
        protocol = frozen.get("protocol")
        catalog = frozen.get("model_catalog", {}).get("path")
        if not isinstance(protocol, Mapping) or not isinstance(catalog, str):
            raise ProtocolError("freeze manifest lacks protocol/model catalog")
        executor = execute_repo_read_canary if args.command == "canary" else execute_shadow
        payload = executor(
            state,
            protocol=protocol,
            source_codex_home=args.source_codex_home,
            model_catalog_path=catalog,
            codex_bin=args.codex_bin,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
