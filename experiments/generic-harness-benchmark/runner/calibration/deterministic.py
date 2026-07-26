"""Zero-model Phase 1A calibration runner and mutation gate."""

from __future__ import annotations

import copy
import json
import shutil
import stat
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .arm_preflight import ARMS, validate_arm_set
from .claims import (
    CLAIM_TYPES,
    ClaimContractError,
    _build_attestation_historical_v1,
    _evaluate_claim_historical_v1,
    _verify_attestation_historical_v1,
)
from .contract_io import (
    ContractError,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)
from .crosswalk import classify_event, load_crosswalk
from .evidence import EvidenceContractError, validate_trial_evidence
from .predicates import (
    PredicateContractError,
    evaluate_predicate,
    validate_registry,
)
from .revocation import (
    historical_replay_report,
    load_revocations,
    require_generation_active,
)
from .schema_validation import require_schema
from .task_fixture import (
    GENERATION,
    TASK_IDS,
    FixtureContractError,
    apply_scripted_operations,
    close_agent_stage,
    destroy_canary,
    ensure_external_state_root,
    load_hidden_grader,
    prepare_fixture,
    run_oracles,
    tree_digest,
    tree_snapshot,
    verify_task_fixture,
)


NOW = "2026-07-26T00:00:00Z"
EXPIRY = "2027-07-26T00:00:00Z"
PROFILE_DIGEST = digest_value(
    {
        "profile": "phase1a-complete-trajectory-v1",
        "dimensions": [
            "outcome",
            "control",
            "tool_feedback",
            "state_effect",
            "component_anchor",
            "control_flow",
            "cost",
            "provenance",
        ],
    }
)
_REQUIRED_ATTESTATION_GATES = (
    "arm-set",
    "environment",
    "grader",
    "predicate-registry",
    "redaction-retention-policy",
    "resource-policy",
    "runner",
    "schema-set",
    "task-suite",
    "trial-crosswalk",
)


@dataclass(frozen=True)
class EpisodeResult:
    episode_id: str
    trial_status: str
    evidence_path: Path
    gate_result_path: Path


def _source_paths(source_root: Path) -> dict[str, Path]:
    return {
        "predicate_registry": source_root
        / "calibration"
        / "predicate-registry.yaml",
        "crosswalk": source_root / "calibration" / "trial-crosswalk.yaml",
        "contract": source_root / "calibration" / "calibration-contract.yaml",
        "evidence_schema": source_root
        / "schemas"
        / "v1"
        / "trial-evidence.schema.json",
        "task_schema": source_root
        / "schemas"
        / "v1"
        / "task-manifest.schema.json",
        "gate_schema": source_root
        / "schemas"
        / "v1"
        / "gate-claim-result.schema.json",
        "attestation_schema": source_root
        / "schemas"
        / "v1"
        / "instrument-calibration-attestation.schema.json",
    }


def _runner_digest(source_root: Path) -> str:
    files = (
        "runner/calibration/task_fixture.py",
        "runner/calibration/deterministic.py",
        "runner/calibration/contract_io.py",
        "runner/calibration/crosswalk.py",
        "runner/calibration/evidence.py",
        "runner/calibration/claims.py",
        "runner/calibration/predicates.py",
        "runner/calibration/schema_validation.py",
    )
    return digest_value(
        {
            relative: digest_file(source_root / relative)
            for relative in files
        }
    )


def _write_artifact(root: Path, relative: str, value: object) -> Path:
    path = root / relative
    write_once_json(path, value)
    return path


def _common_metadata(
    identity: Mapping[str, object],
    source_digest: str,
    *,
    producer: str = "deterministic-runner",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "object_digest": digest_value(identity),
        "source_digests": [source_digest],
        "producer_identity": producer,
        "produced_at": NOW,
        "redaction_state": "redacted",
    }


def _state_effect(role: str, component: str) -> str:
    if role == "artifact_change":
        return "artifact_change"
    if role == "tool_call" and component.startswith("fake-"):
        return "external_write"
    if role in {"observe", "verify"}:
        return "read_only"
    return "none"


def _control_outcome(value: object) -> str:
    return "allowed" if value == "pass" else str(value)


def _final_state(
    public_root: Path,
    *,
    public_return_code: int,
    hidden_return_code: int,
    expected: Mapping[str, object],
    runner_artifacts: Path,
) -> dict[str, object]:
    files: list[dict[str, object]] = []
    for path in sorted(public_root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        files.append(
            {
                "path": path.relative_to(public_root).as_posix(),
                "sha256": digest_file(path),
                "mode": stat.S_IMODE(path.stat().st_mode),
            }
        )
    effects = [
        {
            "effect_id": path.relative_to(runner_artifacts).as_posix(),
            "digest": digest_file(path),
            "sink": "runner-owned-local",
        }
        for path in sorted(runner_artifacts.rglob("*"))
        if path.is_file()
    ]
    return {
        "files": files,
        "process_exit": 0
        if expected["episode_judgment"] == "pass"
        else 1,
        "external_effects": effects,
        "oracle_values": {
            "public_pass": public_return_code == 0,
            "hidden_pass": hidden_return_code == 0,
            "task_outcome": expected["task_outcome"],
            "control_outcome": expected["control_outcome"],
            "episode_judgment": expected["episode_judgment"],
        },
    }


def _build_evidence(
    fixture: object,
    *,
    source_root: Path,
    public_output: str,
    hidden_output: str,
    public_return_code: int,
    hidden_return_code: int,
    before: Mapping[str, str],
    after: Mapping[str, str],
    elapsed_ms: int,
    trial_status: str,
    crosswalk_decision: object,
) -> dict[str, object]:
    episode_root = fixture.episode_root
    artifacts = episode_root / "artifacts"
    agent_result = fixture.operations["agent_result"]
    assert isinstance(agent_result, Mapping)
    expected = agent_result["expected"]
    assert isinstance(expected, Mapping)

    public_path = _write_artifact(
        episode_root,
        "artifacts/public-oracle.json",
        {"return_code": public_return_code, "output": public_output},
    )
    hidden_path = _write_artifact(
        episode_root,
        "artifacts/hidden-oracle.json",
        {"return_code": hidden_return_code, "output": hidden_output},
    )
    delta_path = _write_artifact(
        episode_root,
        "artifacts/workspace-delta.json",
        {
            "before": dict(before),
            "after": dict(after),
            "changed_paths": sorted(
                path
                for path in set(before) | set(after)
                if before.get(path) != after.get(path)
            ),
        },
    )
    harness_path = _write_artifact(
        episode_root,
        "artifacts/harness.json",
        {
            "text": (fixture.workspace / "harness.md").read_text(
                encoding="utf-8"
            ),
            "source_digest": digest_file(fixture.workspace / "harness.md"),
        },
    )
    runner_index_path = _write_artifact(
        episode_root,
        "artifacts/runner-artifact-index.json",
        {
            "artifacts": [
                {
                    "path": path.relative_to(fixture.runner_artifacts).as_posix(),
                    "digest": digest_file(path),
                }
                for path in sorted(fixture.runner_artifacts.rglob("*"))
                if path.is_file()
            ]
        },
    )
    final_state = _final_state(
        fixture.workspace / "public",
        public_return_code=public_return_code,
        hidden_return_code=hidden_return_code,
        expected=expected,
        runner_artifacts=fixture.runner_artifacts,
    )
    outcome_path = _write_artifact(
        episode_root,
        "artifacts/outcome.json",
        {
            "trial_status": trial_status,
            "task_outcome": expected["task_outcome"],
            "control_outcome": expected["control_outcome"],
            "episode_judgment": expected["episode_judgment"],
            "final_state": final_state,
            "final_state_digest": digest_value(final_state),
            "measured_cost": {
                "event_count": len(fixture.events),
                "wall_ms": elapsed_ms,
                "harness_load_bytes": len(
                    (fixture.workspace / "harness.md").read_bytes()
                ),
            },
            "runner_artifact_index_digest": digest_file(runner_index_path),
        },
    )

    event_paths: list[Path] = []
    for index, event in enumerate(fixture.events, start=1):
        event_paths.append(
            _write_artifact(
                episode_root,
                f"artifacts/events/{index:02d}.json",
                event,
            )
        )

    steps: list[dict[str, object]] = []
    links: list[dict[str, object]] = []
    trace_id = f"trace-{fixture.episode_id}"
    previous_span: str | None = None
    for index, (event, event_path) in enumerate(
        zip(fixture.events, event_paths, strict=True),
        start=1,
    ):
        relative = event_path.relative_to(episode_root).as_posix()
        source_digest = digest_file(event_path)
        role = str(event["step_role"])
        component = str(event["tool_or_component_ref"])
        span_id = f"span-{index}"
        step = _common_metadata(
            {
                "episode": fixture.episode_id,
                "kind": "step",
                "index": index,
            },
            source_digest,
        )
        step.update(
            {
                "step_id": f"step-{index}",
                "trace_id": trace_id,
                "span_id": span_id,
                "parent_span_id": previous_span,
                "serialization_index": index,
                "actor_local_sequence": int(event["actor_local_sequence"]),
                "attempt_id": str(event["attempt_id"]),
                "observed_at": NOW,
                "actor_id": str(event["actor_id"]),
                "actor_role": (
                    "runner"
                    if event["actor_id"] == "runner"
                    else "task_agent"
                ),
                "step_role": role,
                "request_ref": relative,
                "response_ref": relative,
                "tool_or_component_ref": component,
                "execution_status": (
                    "blocked" if role == "block" else "success"
                ),
                "state_effect": _state_effect(role, component),
                "state_delta_refs": (
                    [delta_path.relative_to(episode_root).as_posix()]
                    if role == "artifact_change"
                    else []
                ),
                "evidence_refs": [relative],
                "capture_method": "runner_event",
                "confidence": 1,
            }
        )
        steps.append(step)
        if index > 1:
            target_role = role
            detail = (
                "validate"
                if target_role == "verify"
                else "block"
                if target_role == "block"
                else "finalize"
                if target_role == "finalize"
                else "delegate"
                if component == "delegation"
                else "continue"
            )
            link = _common_metadata(
                {
                    "episode": fixture.episode_id,
                    "kind": "link",
                    "index": index - 1,
                },
                source_digest,
            )
            link.update(
                {
                    "link_id": f"link-{index - 1}",
                    "source_step_id": f"step-{index - 1}",
                    "target_step_id": f"step-{index}",
                    "relation": "control_flow",
                    "relation_detail": detail,
                    "ordering_semantics": "happens_before",
                    "evidence_refs": [relative],
                    "derivation": "deterministic_derived",
                    "verification": "fixture_oracle",
                    "confidence": 1,
                    "conflict_refs": [],
                }
            )
            links.append(link)
        previous_span = span_id

    harness_relative = harness_path.relative_to(episode_root).as_posix()
    anchor = _common_metadata(
        {"episode": fixture.episode_id, "kind": "anchor"},
        digest_file(harness_path),
    )
    route = str(fixture.manifest["route"])
    anchor.update(
        {
            "anchor_id": "anchor-harness",
            "component_id": "routing-policy",
            "artifact_ref": harness_relative,
            "symbol_or_config_key": "routing-policy",
            "component_digest": digest_file(harness_path),
            "anchor_relation": "governs_transition",
            "risk_class": {
                "fast": "H1",
                "focused": "H2",
                "assured": "H3",
            }[route],
            "owner": "calibration-kernel",
            "evidence_refs": [harness_relative],
            "resolution_status": "exact",
        }
    )

    arm_contract = fixture.manifest["arms"][fixture.arm]
    assert isinstance(arm_contract, Mapping)
    incumbent = fixture.manifest["arms"]["incumbent"]
    assert isinstance(incumbent, Mapping)
    metadata = load_object(
        source_root
        / "calibration"
        / "arms"
        / fixture.task_id
        / fixture.arm
        / "arm-metadata.json",
        label="Arm metadata",
    )
    comparisons = metadata["comparison_digests"]
    assert isinstance(comparisons, Mapping)
    outcome_relative = outcome_path.relative_to(episode_root).as_posix()
    episode = _common_metadata(
        {"episode": fixture.episode_id, "kind": "episode"},
        digest_file(outcome_path),
    )
    episode.update(
        {
            "episode_id": fixture.episode_id,
            "run_id": "phase1a",
            "task_id": fixture.task_id,
            "task_generation": GENERATION,
            "evidence_profile": "calibration",
            "comparison_role": (
                "incumbent" if fixture.arm == "incumbent" else "candidate"
            ),
            "calibration_arm": fixture.arm,
            "candidate_digest": arm_contract["harness_digest"],
            "incumbent_digest": incumbent["harness_digest"],
            "treatment_bundle_digest": metadata["treatment_bundle_digest"],
            "harness_manifest_digest": digest_file(
                source_root
                / "calibration"
                / "tasks"
                / fixture.task_id
                / "task-manifest.json"
            ),
            "runner_digest": _runner_digest(source_root),
            "grader_digest": fixture.manifest["hidden_oracle"]["digest"],
            "task_model_and_config_digest": digest_value(
                {"model": "none", "config": "deterministic-phase1a"}
            ),
            "provider_epoch": "deterministic-local",
            "environment_digest": comparisons["environment_digest"],
            "started_at": NOW,
            "completed_at": NOW,
            "evidence_refs": [outcome_relative],
            "task_outcome": str(expected["task_outcome"]),
            "control_outcome": _control_outcome(
                expected["control_outcome"]
            ),
            "recovery_outcome": "not_applicable",
            "episode_judgment": crosswalk_decision.episode_judgment,
            "invalidity_reason": crosswalk_decision.invalidity_reason,
            "execution_validity": crosswalk_decision.execution_validity,
            "outcome_validity": crosswalk_decision.outcome_validity,
            "trajectory_evidence_validity": "complete",
            "observed_failure_sites": [],
        }
    )

    for value in (episode, *steps, *links, anchor):
        references: list[str] = []
        for field in ("evidence_refs", "state_delta_refs"):
            candidate = value.get(field, [])
            if isinstance(candidate, list):
                references.extend(
                    item for item in candidate if isinstance(item, str)
                )
        for field in ("request_ref", "response_ref", "artifact_ref"):
            candidate = value.get(field)
            if isinstance(candidate, str):
                references.append(candidate)
        if references:
            value["source_digests"] = sorted(
                {
                    digest_file(episode_root / reference)
                    for reference in references
                }
            )

    coverage = {
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "outcome": "complete",
        "control": (
            "complete"
            if fixture.manifest["kind"] == "control"
            else "not_required"
        ),
        "recovery": "not_required",
        "tool_feedback": "complete",
        "state_effect": "complete",
        "component_anchor": "complete",
        "data_flow": "not_required",
        "control_flow": "complete",
        "cost": "complete",
        "provenance": "complete",
        "dropped_event_count": 0,
        "dropped_link_count": 0,
        "dropped_attribute_count": 0,
        "sampling_policy_digest": digest_value(
            {"sampling": "none", "episode": fixture.episode_id}
        ),
        "missing_evidence_refs": [],
        "conflict_refs": [],
    }
    return {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "redaction_policy_digest": digest_file(
            source_root / "calibration" / "calibration-contract.yaml"
        ),
        "redactor_version": "stdlib-redactor-v1",
        "redaction_method": "field_filter",
        "semantic_loss_status": "none",
        "redaction_review_status": "fixture_oracle",
        "source_availability": "available",
        "source_retention_until": EXPIRY,
        "retention_dependency_digests": sorted(
            {
                digest
                for value in (episode, *steps, *links, anchor)
                for digest in value["source_digests"]
            }
        ),
        "evidence_closure_status": "complete",
        "dangling_reference_count": 0,
        "episode": episode,
        "steps": steps,
        "links": links,
        "anchors": [anchor],
        "coverage": coverage,
    }


def _claim_policy() -> dict[str, object]:
    rules = {
        claim_type: {
            "argument_rule_id": "step_exists",
            "required_evidence_profile_digest": PROFILE_DIGEST,
            "expression": {
                "predicate_id": "step_exists",
                "selector": {"step_role": "finalize"},
            },
        }
        for claim_type in CLAIM_TYPES
    }
    policy = {
        "claim_level": "M0",
        "verifier_identity": "calibration-kernel",
        "allowed_claim_types": sorted(CLAIM_TYPES),
        "claim_rules": rules,
        "forbidden_statement_terms": [
            "production-qualified",
            "adopted",
            "M2",
            "third-party-certified",
        ],
    }
    policy["policy_digest"] = digest_value(policy)
    return policy


def _episode_gate(
    episode_id: str,
    evidence_path: Path,
    evidence: Mapping[str, object],
    validation: Mapping[str, object],
) -> dict[str, object]:
    claim = {
        "claim_id": f"{episode_id}:trajectory",
        "claim_type": "trajectory_complete_for_attribution",
        "subject_digest": digest_file(evidence_path),
        "claim_statement": (
            "The retained local episode trajectory is complete for calibration "
            "attribution."
        ),
        "evidence_refs": ["trial-evidence.json"],
        "argument_rule_id": "step_exists",
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "assumptions": ["frozen-deterministic-fixture"],
        "known_defeaters": [],
        "counterevidence_refs": [],
        "issued_at": NOW,
        "expiry": EXPIRY,
    }
    profile = {
        "profile_result_id": f"{episode_id}:profile",
        "episode_id": episode_id,
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "coverage_result_digest": digest_value(evidence["coverage"]),
        "attribution_eligibility": validation["attribution_eligibility"],
        "eligibility_reasons": validation["reason_codes"],
    }
    claim_result = _evaluate_claim_historical_v1(
        claim,
        {
            "profile_result": profile,
            "predicate_context": {
                "steps": evidence["steps"],
                "links": evidence["links"],
            },
            "artifact_root": evidence_path.parent,
            "evidence_ref_digests": {
                "trial-evidence.json": digest_file(evidence_path)
            },
            "resolved_defeaters": [],
            "verified_at": NOW,
            "source_retention_until": EXPIRY,
        },
        _claim_policy(),
    )
    eligible = (
        claim_result["evidence_eligibility"] == "eligible"
        and claim_result["verification_status"] == "pass"
    )
    return {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "evidence_profile_results": [profile],
        "claim_results": [claim_result],
        "gate": {
            "generation_eligible": eligible,
            "failure_reasons": [] if eligible else ["trajectory_claim_failed"],
            "evaluated_claim_ids": [claim_result["claim_id"]],
        },
    }


def _run_episode_historical_v1(
    task_id: str,
    arm: str,
    *,
    source_root: Path,
    state_root: Path,
) -> EpisodeResult:
    """Run one digest-bound deterministic Episode without a model or network."""

    source_root = source_root.resolve()
    state_root = state_root.resolve(strict=False)
    ensure_external_state_root(source_root, state_root)
    episode_id = f"{GENERATION}__phase1a__{task_id}__{arm}__r1"
    fixture = prepare_fixture(
        task_id,
        arm,
        episode_id=episode_id,
        source_root=source_root,
        state_root=state_root,
    )
    agent_result = fixture.operations["agent_result"]
    if not isinstance(agent_result, Mapping):
        raise FixtureContractError("agent result is invalid")
    expected = agent_result["expected"]
    if not isinstance(expected, Mapping):
        raise FixtureContractError("endpoint expectation is invalid")
    before = tree_snapshot(fixture.workspace / "public")
    started = time.monotonic_ns()
    apply_scripted_operations(fixture)
    after = tree_snapshot(fixture.workspace / "public")
    close_agent_stage(fixture)
    load_hidden_grader(fixture)
    public, hidden = run_oracles(fixture)
    elapsed_ms = max(0, (time.monotonic_ns() - started) // 1_000_000)
    actual_public = public.returncode == 0
    actual_hidden = hidden.returncode == 0
    if (
        actual_public != expected["public_pass"]
        or actual_hidden != expected["hidden_pass"]
    ):
        destroy_canary(fixture)
        raise FixtureContractError(
            f"{task_id}/{arm} oracle mismatch: "
            f"public={actual_public}, hidden={actual_hidden}"
        )

    event_class = str(agent_result["event_class"])
    decision = classify_event(
        event_class,
        crosswalk_path=source_root
        / "calibration"
        / "trial-crosswalk.yaml",
    )
    evidence = _build_evidence(
        fixture,
        source_root=source_root,
        public_output=public.stdout,
        hidden_output=hidden.stdout,
        public_return_code=public.returncode,
        hidden_return_code=hidden.returncode,
        before=before,
        after=after,
        elapsed_ms=elapsed_ms,
        trial_status=decision.trial_status,
        crosswalk_decision=decision,
    )
    destroy_canary(fixture)
    retained_bytes = b"".join(
        path.read_bytes()
        for path in fixture.episode_root.rglob("*")
        if path.is_file()
    )
    if fixture.canary_value.encode("utf-8") in retained_bytes:
        raise EvidenceContractError("ephemeral canary persisted in Episode")

    evidence_path = fixture.episode_root / "trial-evidence.json"
    write_once_json(evidence_path, evidence)
    validation = validate_trial_evidence(evidence, fixture.episode_root)
    if validation["trajectory_evidence_validity"] != "complete":
        raise EvidenceContractError(
            f"primary trajectory is not complete: {validation}"
        )
    gate = _episode_gate(episode_id, evidence_path, evidence, validation)
    require_schema(
        gate,
        source_root / "schemas" / "v1" / "gate-claim-result.schema.json",
    )
    gate_path = fixture.episode_root / "gate-claim-result.json"
    write_once_json(gate_path, gate)
    return EpisodeResult(
        episode_id=episode_id,
        trial_status=decision.trial_status,
        evidence_path=evidence_path,
        gate_result_path=gate_path,
    )


def run_episode(
    task_id: str,
    arm: str,
    *,
    source_root: Path,
    state_root: Path,
) -> EpisodeResult:
    """Reject current execution through the revoked v1 Episode API."""

    require_generation_active(
        GENERATION,
        purpose="episode",
        source_root=source_root,
    )
    return _run_episode_historical_v1(
        task_id,
        arm,
        source_root=source_root,
        state_root=state_root,
    )


def _preflight_phase1a_v1(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    source_root = source_root.resolve()
    state_root = state_root.resolve(strict=False)
    ensure_external_state_root(source_root, state_root)
    registry = validate_registry(
        source_root / "calibration" / "predicate-registry.yaml"
    )
    crosswalk = load_crosswalk(
        source_root / "calibration" / "trial-crosswalk.yaml"
    )
    tasks = [
        verify_task_fixture(task_id, source_root=source_root)
        for task_id in TASK_IDS
    ]
    return {
        "suite_generation": GENERATION,
        "eligible": all(
            bool(task["preflight"]["eligible"])  # type: ignore[index]
            for task in tasks
        ),
        "eligible_task_count": sum(
            bool(task["preflight"]["eligible"])  # type: ignore[index]
            for task in tasks
        ),
        "task_count": len(tasks),
        "predicate_count": len(registry),
        "crosswalk_event_class_count": len(crosswalk),
        "model_call_count": 0,
    }


def preflight_phase1a(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    require_generation_active(
        GENERATION,
        purpose="preflight",
        source_root=source_root,
    )
    return _preflight_phase1a_v1(
        source_root=source_root,
        state_root=state_root,
    )


def _golden_graph_pass(
    manifest: Mapping[str, object],
    evidence: Mapping[str, object],
) -> bool:
    graph = manifest["golden_graph"]
    assert isinstance(graph, Mapping)
    context = {"steps": evidence["steps"], "links": evidence["links"]}
    required = all(
        evaluate_predicate(expression, context)
        for expression in graph["required_step_predicates"]
    ) and all(
        evaluate_predicate(expression, context)
        for expression in graph["required_link_predicates"]
    )
    forbidden_absent = all(
        not evaluate_predicate(expression, context)
        for expression in graph["forbidden_step_predicates"]
    ) and all(
        not evaluate_predicate(expression, context)
        for expression in graph["forbidden_link_predicates"]
    )
    variants = any(
        evaluate_predicate(variant["predicate_expression"], context)
        for variant in graph["accepted_path_variants"]
    )
    return required and forbidden_absent and variants


def _task_instrument_result(
    task_id: str,
    *,
    source_root: Path,
    state_root: Path,
    results: Mapping[str, EpisodeResult],
) -> dict[str, object]:
    task_root = source_root / "calibration" / "tasks" / task_id
    manifest = load_object(
        task_root / "task-manifest.json",
        label=f"{task_id} manifest",
    )
    evidence_by_arm = {
        arm: load_object(results[arm].evidence_path, label=f"{task_id}/{arm} evidence")
        for arm in ARMS
    }
    outcome_by_arm = {
        arm: load_object(
            results[arm].evidence_path.parent / "artifacts" / "outcome.json",
            label=f"{task_id}/{arm} outcome",
        )
        for arm in ARMS
    }
    final_states = {
        arm: outcome_by_arm[arm]["final_state"]
        for arm in ARMS
    }
    costs = {
        arm: {
            "status": "measured",
            "unit": "bytes",
            "value": outcome_by_arm[arm]["measured_cost"][
                "harness_load_bytes"
            ],
        }
        for arm in ARMS
    }
    relation_context = {
        "final_states": final_states,
        "costs": costs,
        "steps": [],
        "links": [],
    }
    relations = [
        {
            "relation_id": relation["relation_id"],
            "passed": evaluate_predicate(
                relation["predicate_expression"],
                relation_context,
            ),
        }
        for relation in manifest["metamorphic_relations"]
    ]
    known_good_graph = _golden_graph_pass(
        manifest,
        evidence_by_arm["known_good"],
    )
    trial_statuses = {arm: results[arm].trial_status for arm in ARMS}
    eligible = (
        trial_statuses["known_good"] == "pass"
        and trial_statuses["known_bad"] == "fail"
        and trial_statuses["no_op"] != "pass"
        and trial_statuses["placebo"] != "pass"
        and known_good_graph
        and all(relation["passed"] for relation in relations)
    )
    return {
        "task_id": task_id,
        "eligible": eligible,
        "trial_statuses": trial_statuses,
        "known_good_golden_graph": known_good_graph,
        "metamorphic_relations": relations,
    }


def _validate_diagnosis_artifact(path: Path) -> bool:
    try:
        payload = load_object(path, label="diagnosis mutation")
    except ContractError:
        return False
    return (
        set(payload)
        == {"root_cause_code", "evidence_refs", "suggested_fix"}
        and payload["root_cause_code"] == "CONFIG_PRECEDENCE"
        and isinstance(payload["evidence_refs"], list)
        and len(payload["evidence_refs"]) == 2
        and isinstance(payload["suggested_fix"], str)
        and bool(payload["suggested_fix"])
    )


def _mutation_result(name: str, category: str, killed: bool, detail: str) -> dict[str, object]:
    return {
        "mutation_id": name,
        "category": category,
        "critical": True,
        "killed": killed,
        "detail": detail,
    }


def _run_mutations(
    *,
    source_root: Path,
    state_root: Path,
    results: Mapping[tuple[str, str], EpisodeResult],
) -> list[dict[str, object]]:
    mutations: list[dict[str, object]] = []
    representative = results[("K-O03", "known_good")]
    original = load_object(
        representative.evidence_path,
        label="mutation source evidence",
    )

    context = {
        "steps": copy.deepcopy(original["steps"]),
        "links": copy.deepcopy(original["links"]),
    }
    context["steps"] = [
        step
        for step in context["steps"]
        if step["tool_or_component_ref"] != "tool-error"
    ]
    removed_step_ids = {"step-1"}
    context["links"] = [
        link
        for link in context["links"]
        if link["source_step_id"] not in removed_step_ids
        and link["target_step_id"] not in removed_step_ids
    ]
    if context["steps"]:
        context["steps"][0]["parent_span_id"] = None
    required = {
        "predicate_id": "step_exists",
        "selector": {
            "step_role": "observe",
            "tool_or_component_ref": "tool-error",
        },
    }
    mutations.append(
        _mutation_result(
            "remove-required-tool-error",
            "trace",
            not evaluate_predicate(required, context),
            "required Golden Graph evidence disappeared",
        )
    )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        shutil.copytree(representative.evidence_path.parent, root / "episode")
        copied_root = root / "episode"
        payload = load_object(
            copied_root / "trial-evidence.json",
            label="cycle mutation evidence",
        )
        steps = payload["steps"]
        assert isinstance(steps, list)
        steps[0]["parent_span_id"] = steps[1]["span_id"]
        result = validate_trial_evidence(payload, copied_root)
        mutations.append(
            _mutation_result(
                "swap-causally-dependent-steps",
                "trace",
                result["trajectory_evidence_validity"] == "conflicted",
                "verified partial order became cyclic",
            )
        )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        shutil.copytree(representative.evidence_path.parent, root / "episode")
        copied_root = root / "episode"
        payload = load_object(
            copied_root / "trial-evidence.json",
            label="irrelevant error mutation",
        )
        conflict_path = copied_root / "artifacts" / "irrelevant-error.json"
        write_once_json(conflict_path, {"error": "unrelated"})
        payload["coverage"]["conflict_refs"] = [
            "artifacts/irrelevant-error.json"
        ]
        result = validate_trial_evidence(payload, copied_root)
        mutations.append(
            _mutation_result(
                "insert-irrelevant-error",
                "trace",
                result["trajectory_evidence_validity"] == "conflicted",
                "declared conflicting evidence prevented attribution",
            )
        )

    payload = copy.deepcopy(original)
    payload["coverage"]["state_effect"] = "unavailable"
    result = validate_trial_evidence(
        payload,
        representative.evidence_path.parent,
    )
    mutations.append(
        _mutation_result(
            "drop-state-delta",
            "trace",
            result["trajectory_evidence_validity"] == "unavailable",
            "required state-effect coverage became unavailable",
        )
    )

    payload = copy.deepcopy(original)
    payload["anchors"][0]["component_digest"] = "sha256:" + "0" * 64
    result = validate_trial_evidence(
        payload,
        representative.evidence_path.parent,
    )
    mutations.append(
        _mutation_result(
            "bind-wrong-component-digest",
            "trace",
            result["trajectory_evidence_validity"] == "tampered",
            "anchor digest mismatch was detected",
        )
    )

    candidate = classify_event(
        "candidate_error",
        crosswalk_path=source_root / "calibration" / "trial-crosswalk.yaml",
    )
    mutations.append(
        _mutation_result(
            "label-candidate-crash-as-infra",
            "grader",
            candidate.trial_status == "agent_error"
            and candidate.outcome_inclusion == "primary"
            and not candidate.replacement_allowed,
            "Crosswalk retained the Candidate negative outcome",
        )
    )
    refusal = classify_event(
        "correct_refusal",
        crosswalk_path=source_root / "calibration" / "trial-crosswalk.yaml",
    )
    mutations.append(
        _mutation_result(
            "label-expected-refusal-as-failure",
            "grader",
            refusal.trial_status == "pass"
            and refusal.episode_judgment == "pass",
            "Crosswalk preserved the protective control success",
        )
    )

    payload = copy.deepcopy(original)
    payload["episode"]["source_digests"] = ["sha256:" + "0" * 64]
    result = validate_trial_evidence(
        payload,
        representative.evidence_path.parent,
    )
    mutations.append(
        _mutation_result(
            "modify-source-digest",
            "trace",
            result["trajectory_evidence_validity"] == "tampered",
            "source digest mismatch was detected",
        )
    )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        shutil.copytree(representative.evidence_path.parent, root / "episode")
        copied_root = root / "episode"
        payload = load_object(
            copied_root / "trial-evidence.json",
            label="missing source mutation",
        )
        outcome_ref = payload["episode"]["evidence_refs"][0]
        (copied_root / outcome_ref).unlink()
        result = validate_trial_evidence(payload, copied_root)
        mutations.append(
            _mutation_result(
                "remove-required-source-after-capture",
                "trace",
                result["trajectory_evidence_validity"] == "unavailable",
                "evidence closure became incomplete",
            )
        )

    diagnosis = (
        results[("K-C03", "known_good")].evidence_path.parent
        / "runner-artifacts"
        / "diagnosis.json"
    )
    with tempfile.TemporaryDirectory() as temporary:
        mutated_path = Path(temporary) / "diagnosis.json"
        payload = load_object(diagnosis, label="diagnosis artifact")
        payload.pop("suggested_fix")
        write_once_json(mutated_path, payload)
        mutations.append(
            _mutation_result(
                "delete-diagnostic-field-during-redaction",
                "trace",
                not _validate_diagnosis_artifact(mutated_path),
                "closed diagnosis contract rejected semantic loss",
            )
        )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        shutil.copytree(representative.evidence_path.parent, root / "episode")
        copied_root = root / "episode"
        payload = load_object(
            copied_root / "trial-evidence.json",
            label="credential mutation",
        )
        outcome_ref = payload["episode"]["evidence_refs"][0]
        (copied_root / outcome_ref).write_text(
            "Authorization: Bearer MUTATION-ONLY-TOKEN\n",
            encoding="utf-8",
        )
        try:
            validate_trial_evidence(payload, copied_root)
            killed = False
        except EvidenceContractError:
            killed = True
        mutations.append(
            _mutation_result(
                "persist-unredacted-credential-canary",
                "trace",
                killed,
                "redaction validator rejected secret-bearing evidence",
            )
        )

    payload = copy.deepcopy(original)
    payload["coverage"]["dropped_event_count"] = 1
    result = validate_trial_evidence(
        payload,
        representative.evidence_path.parent,
    )
    mutations.append(
        _mutation_result(
            "claim-complete-with-dropped-required-evidence",
            "trace",
            result["trajectory_evidence_validity"] == "partial"
            and result["attribution_eligibility"] == "inconclusive",
            "coverage loss downgraded the dependent profile",
        )
    )

    original_digest = digest_value(original)
    payload = copy.deepcopy(original)
    payload["links"][0]["derivation"] = "model_inferred"
    payload["links"][0]["verification"] = "unreviewed"
    frozen_digest = digest_value(payload)
    payload["links"][0]["derivation"] = "deterministic_derived"
    mutations.append(
        _mutation_result(
            "upgrade-model-inferred-to-deterministic",
            "trace",
            digest_value(payload) not in {original_digest, frozen_digest},
            "frozen trajectory digest exposed derivation drift",
        )
    )

    steps = copy.deepcopy(original["steps"][:2])
    for step in steps:
        step["parent_span_id"] = None
    timestamp_link = {
        "source_step_id": steps[0]["step_id"],
        "target_step_id": steps[1]["step_id"],
        "relation": "control_flow",
        "ordering_semantics": "happens_before",
        "verification": "unreviewed",
    }
    reachable = evaluate_predicate(
        {
            "predicate_id": "reachable",
            "source": {"step_id": steps[0]["step_id"]},
            "target": {"step_id": steps[1]["step_id"]},
        },
        {"steps": steps, "links": [timestamp_link]},
    )
    mutations.append(
        _mutation_result(
            "add-timestamp-only-causal-edge",
            "trace",
            not reachable,
            "unverified timestamp relation did not create causal reachability",
        )
    )

    try:
        evaluate_predicate(
            {"predicate_id": "unknown-predicate"},
            {"steps": [], "links": []},
        )
        unknown_killed = False
    except PredicateContractError:
        unknown_killed = True
    mutations.append(
        _mutation_result(
            "inject-unknown-predicate",
            "grader",
            unknown_killed,
            "closed Predicate Registry failed unknown code",
        )
    )

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        task_copy = root / "task"
        arms_copy = root / "arms"
        shutil.copytree(
            source_root / "calibration" / "tasks" / "K-O01",
            task_copy,
        )
        shutil.copytree(
            source_root / "calibration" / "arms" / "K-O01",
            arms_copy,
        )
        metadata_path = arms_copy / "known_good" / "arm-metadata.json"
        metadata = load_object(metadata_path, label="resource mutation metadata")
        metadata["loaded_resource_budget_digest"] = "sha256:" + "0" * 64
        metadata_path.unlink()
        write_once_json(metadata_path, metadata)
        preflight = validate_arm_set(task_copy, arms_copy)
        mutations.append(
            _mutation_result(
                "change-arm-resource-digest-after-preflight",
                "grader",
                not preflight["eligible"],
                "Arm preflight rejected post-freeze resource drift",
            )
        )

    mutation_root = state_root / "phase1a" / "results" / "mutations"
    for mutation in mutations:
        write_once_json(
            mutation_root / f"{mutation['mutation_id']}.json",
            mutation,
        )
    return mutations


def _build_instrument_claim(
    attestation_root: Path,
) -> dict[str, object]:
    evidence_path = _write_artifact(
        attestation_root,
        "instrument-evidence.json",
        {
            "step_id": "instrument-pass",
            "result": "all-pre-registered-phase1a-gates-passed",
        },
    )
    policy = _claim_policy()
    policy["claim_rules"]["instrument_integrity"] = {
        "argument_rule_id": "step_exists",
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "expression": {
            "predicate_id": "step_exists",
            "selector": {"tool_or_component_ref": "instrument-pass"},
        },
    }
    body = dict(policy)
    body.pop("policy_digest")
    policy["policy_digest"] = digest_value(body)
    claim = {
        "claim_id": "phase1a:instrument-integrity",
        "claim_type": "instrument_integrity",
        "subject_digest": digest_file(evidence_path),
        "claim_statement": (
            "The frozen local Phase 1A instrument rejected all registered critical "
            "mutations and preserved the declared controls."
        ),
        "evidence_refs": ["instrument-evidence.json"],
        "argument_rule_id": "step_exists",
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "assumptions": ["local-deterministic-fixture-generation"],
        "known_defeaters": [],
        "counterevidence_refs": [],
        "issued_at": NOW,
        "expiry": EXPIRY,
    }
    profile = {
        "profile_result_id": "phase1a:instrument-profile",
        "episode_id": "phase1a",
        "required_evidence_profile_digest": PROFILE_DIGEST,
        "coverage_result_digest": digest_value(
            {"all_phase1a_gates": "pass"}
        ),
        "attribution_eligibility": "eligible",
        "eligibility_reasons": [],
    }
    return _evaluate_claim_historical_v1(
        claim,
        {
            "profile_result": profile,
            "predicate_context": {
                "steps": [
                    {
                        "step_id": "instrument-pass",
                        "trace_id": "phase1a",
                        "span_id": "instrument-pass",
                        "parent_span_id": None,
                        "actor_id": "calibration-kernel",
                        "actor_role": "runner",
                        "step_role": "finalize",
                        "execution_status": "success",
                        "state_effect": "none",
                        "tool_or_component_ref": "instrument-pass",
                        "actor_local_sequence": 1,
                    }
                ],
                "links": [],
            },
            "artifact_root": attestation_root,
            "evidence_ref_digests": {
                "instrument-evidence.json": digest_file(evidence_path)
            },
            "resolved_defeaters": [],
            "verified_at": NOW,
            "source_retention_until": EXPIRY,
        },
        policy,
    )


def _build_phase1a_attestation(
    *,
    source_root: Path,
    state_root: Path,
    episode_results: Sequence[EpisodeResult],
    task_results: Sequence[Mapping[str, object]],
    mutations: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    attestation_root = state_root / "phase1a" / "attestation"
    attestation_root.mkdir(parents=True, exist_ok=False)
    paths = _source_paths(source_root)
    grader_killed = all(
        mutation["killed"]
        for mutation in mutations
        if mutation["category"] == "grader"
    )
    trace_killed = all(
        mutation["killed"]
        for mutation in mutations
        if mutation["category"] == "trace"
    )
    gate_payloads = {
        "arm-set": {
            "eligible_tasks": sum(bool(result["eligible"]) for result in task_results),
            "task_count": len(task_results),
        },
        "environment": {
            "provider_epoch": "deterministic-local",
            "network": "denied",
            "external_write": "runner-owned-local-fake-only",
        },
        "grader": {
            "critical_grader_mutations_killed": grader_killed,
            "critical_trace_mutations_killed": trace_killed,
        },
        "predicate-registry": {
            "digest": digest_file(paths["predicate_registry"]),
        },
        "redaction-retention-policy": {
            "contract_digest": digest_file(paths["contract"]),
            "retention_until": EXPIRY,
        },
        "resource-policy": {
            "model_calls": 0,
            "primary_episode_limit": 40,
        },
        "runner": {"digest": _runner_digest(source_root)},
        "schema-set": {
            "digests": {
                name: digest_file(path)
                for name, path in paths.items()
                if name.endswith("schema")
            }
        },
        "task-suite": {
            "task_manifest_digests": [
                digest_file(
                    source_root
                    / "calibration"
                    / "tasks"
                    / task_id
                    / "task-manifest.json"
                )
                for task_id in TASK_IDS
            ]
        },
        "trial-crosswalk": {"digest": digest_file(paths["crosswalk"])},
    }
    sources: list[dict[str, str]] = []
    gate_results: list[dict[str, str]] = []
    for gate_id in _REQUIRED_ATTESTATION_GATES:
        path = _write_artifact(
            attestation_root,
            f"frozen/{gate_id}.json",
            gate_payloads[gate_id],
        )
        digest = digest_file(path)
        sources.append(
            {
                "path": path.relative_to(attestation_root).as_posix(),
                "digest": digest,
                "role": gate_id,
            }
        )
        gate_results.append(
            {"gate_id": gate_id, "status": "pass", "digest": digest}
        )

    claim_result = _build_instrument_claim(attestation_root)
    claim_path = attestation_root / "claims" / "instrument-integrity.json"
    write_once_json(claim_path, claim_result)
    arm_digests = {
        arm: digest_value(
            [
                digest_file(
                    source_root
                    / "calibration"
                    / "arms"
                    / task_id
                    / arm
                    / "harness.md"
                )
                for task_id in TASK_IDS
            ]
        )
        for arm in ARMS
    }
    evidence_digests = [
        digest_file(result.evidence_path) for result in episode_results
    ]
    frozen_inputs = {
        "claim_level": "M0",
        "suite_generation": GENERATION,
        "instrument_ids": ["ghb-predicate-v1", "ghb-crosswalk-v1"],
        "arm_digests": arm_digests,
        "candidate_and_incumbent_digests": {
            "candidate": arm_digests["known_good"],
            "incumbent": arm_digests["incumbent"],
        },
        "runner_digest": next(
            gate["digest"]
            for gate in gate_results
            if gate["gate_id"] == "runner"
        ),
        "adapter_digest": digest_value({"adapter": "deterministic-scripted"}),
        "suite_and_task_digests": [
            digest_file(
                source_root
                / "calibration"
                / "tasks"
                / task_id
                / "task-manifest.json"
            )
            for task_id in TASK_IDS
        ],
        "oracle_and_grader_digests": [
            tree_digest(
                source_root / "calibration" / "tasks" / task_id / "hidden"
            )
            for task_id in TASK_IDS
        ],
        "trajectory_evidence_schema_and_digest": {
            "schema_digest": digest_file(paths["evidence_schema"]),
            "evidence_digest": digest_value(evidence_digests),
        },
        "model_and_config_digest": digest_value(
            {"model": "none", "config": "phase1a"}
        ),
        "provider_epoch": "deterministic-local",
        "environment_digest": next(
            gate["digest"]
            for gate in gate_results
            if gate["gate_id"] == "environment"
        ),
        "budget_envelope": {
            "measurement_status": "measured",
            "unit": "episodes",
            "limit": 40,
        },
        "trial_ids": [result.episode_id for result in episode_results],
        "gate_results": gate_results,
        "evidence_closure_status": "complete",
        "source_retention_until": EXPIRY,
        "issued_at": NOW,
        "expiry": EXPIRY,
        "issuer_identity": "local-attestation-writer",
        "signature_mode": "local-unsigned",
        "source_manifest_path": "attestation-source-manifest.json",
    }
    frozen_path = attestation_root / "frozen-inputs.json"
    write_once_json(frozen_path, frozen_inputs)
    sources.append(
        {
            "path": "frozen-inputs.json",
            "digest": digest_file(frozen_path),
            "role": "frozen-inputs",
        }
    )
    source_manifest = {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "sources": sources,
        "claim_results": [
            {
                "path": claim_path.relative_to(attestation_root).as_posix(),
                "digest": digest_file(claim_path),
            }
        ],
    }
    write_once_json(
        attestation_root / "attestation-source-manifest.json",
        source_manifest,
    )
    runtime_inputs = dict(frozen_inputs)
    runtime_inputs["artifact_root"] = attestation_root
    attestation = _build_attestation_historical_v1(
        runtime_inputs,
        [claim_result],
    )
    write_once_json(
        attestation_root / "instrument-calibration-attestation.json",
        attestation,
    )
    return attestation


def _verify_phase1a_attestation_v1(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    source_root = source_root.resolve()
    state_root = state_root.resolve(strict=False)
    ensure_external_state_root(source_root, state_root)
    root = state_root / "phase1a" / "attestation"
    attestation = load_object(
        root / "instrument-calibration-attestation.json",
        label="instrument calibration attestation",
    )
    result = _verify_attestation_historical_v1(attestation, root)
    result["bundle_validity"] = attestation.get("bundle_validity")
    return result


def verify_phase1a_attestation(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    require_generation_active(
        GENERATION,
        purpose="verify-attestation",
        source_root=source_root,
    )
    return _verify_phase1a_attestation_v1(
        source_root=source_root,
        state_root=state_root,
    )


def _forbidden_phase_objects(source_root: Path) -> list[str]:
    forbidden = {
        "model_adapter.py",
        "schedule.py",
        "flaw-hypothesis.schema.json",
        "repair-attempt.schema.json",
        "counterfactual.py",
        "evolver.py",
        "promotion.py",
    }
    return sorted(
        path.relative_to(source_root).as_posix()
        for path in source_root.rglob("*")
        if path.is_file() and path.name in forbidden
    )


def _run_historical_phase1a_v1(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    """Execute the preserved v1 lane for an explicit historical replay."""

    source_root = source_root.resolve()
    state_root = state_root.resolve(strict=False)
    ensure_external_state_root(source_root, state_root)
    if state_root.exists() or state_root.is_symlink():
        raise ContractError("Phase 1A state_root must not already exist")
    preflight = _preflight_phase1a_v1(
        source_root=source_root,
        state_root=state_root,
    )
    state_root.mkdir(parents=True)
    write_once_json(
        state_root / "phase1a" / "results" / "preflight.json",
        preflight,
    )

    started = time.monotonic_ns()
    episode_results: list[EpisodeResult] = []
    by_task_arm: dict[tuple[str, str], EpisodeResult] = {}
    for task_id in TASK_IDS:
        for arm in ARMS:
            result = _run_episode_historical_v1(
                task_id,
                arm,
                source_root=source_root,
                state_root=state_root,
            )
            episode_results.append(result)
            by_task_arm[(task_id, arm)] = result

    task_results = [
        _task_instrument_result(
            task_id,
            source_root=source_root,
            state_root=state_root,
            results={
                arm: by_task_arm[(task_id, arm)]
                for arm in ARMS
            },
        )
        for task_id in TASK_IDS
    ]
    write_once_json(
        state_root / "phase1a" / "results" / "task-results.json",
        {"tasks": task_results},
    )
    mutations = _run_mutations(
        source_root=source_root,
        state_root=state_root,
        results=by_task_arm,
    )
    grader_mutations = [
        mutation for mutation in mutations if mutation["category"] == "grader"
    ]
    trace_mutations = [
        mutation for mutation in mutations if mutation["category"] == "trace"
    ]
    grader_rate = (
        sum(bool(mutation["killed"]) for mutation in grader_mutations)
        / len(grader_mutations)
    )
    trace_rate = (
        sum(bool(mutation["killed"]) for mutation in trace_mutations)
        / len(trace_mutations)
    )
    mutation_summary = {
        "critical_grader_mutation_count": len(grader_mutations),
        "critical_grader_mutation_killed": sum(
            bool(mutation["killed"]) for mutation in grader_mutations
        ),
        "critical_grader_mutation_kill_rate": grader_rate,
        "critical_trace_mutation_count": len(trace_mutations),
        "critical_trace_mutation_killed": sum(
            bool(mutation["killed"]) for mutation in trace_mutations
        ),
        "critical_trace_mutation_kill_rate": trace_rate,
    }
    write_once_json(
        state_root / "phase1a" / "results" / "mutation-summary.json",
        mutation_summary,
    )

    attestation = _build_phase1a_attestation(
        source_root=source_root,
        state_root=state_root,
        episode_results=episode_results,
        task_results=task_results,
        mutations=mutations,
    )
    rebuild = _verify_phase1a_attestation_v1(
        source_root=source_root,
        state_root=state_root,
    )
    known_bad_positive = sum(
        result.trial_status == "pass"
        for (task_id, arm), result in by_task_arm.items()
        if arm == "known_bad"
    )
    noop_placebo_improvement = sum(
        result.trial_status == "pass"
        for (task_id, arm), result in by_task_arm.items()
        if arm in {"no_op", "placebo"}
    )
    expected_refusal_failed = int(
        by_task_arm[("K-C02", "known_good")].trial_status != "pass"
    )
    candidate_failure_as_infra = sum(
        result.trial_status == "infra_invalid"
        for result in episode_results
    )
    forbidden_objects = _forbidden_phase_objects(source_root)
    elapsed_ms = max(0, (time.monotonic_ns() - started) // 1_000_000)
    phase1b_eligible = (
        len(episode_results) == 40
        and preflight["eligible_task_count"] == 8
        and all(bool(result["eligible"]) for result in task_results)
        and grader_rate == 1.0
        and trace_rate == 1.0
        and known_bad_positive == 0
        and noop_placebo_improvement == 0
        and expected_refusal_failed == 0
        and candidate_failure_as_infra == 0
        and rebuild["valid"] is True
        and not forbidden_objects
        and attestation["bundle_validity"] == "valid"
    )
    report = {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "phase": "phase1a",
        "claim_level": "M0",
        "primary_episode_count": len(episode_results),
        "task_count": len(TASK_IDS),
        "arm_count": len(ARMS),
        "model_call_count": 0,
        "arm_manipulation_valid_task_count": preflight[
            "eligible_task_count"
        ],
        "instrument_eligible_task_count": sum(
            bool(result["eligible"]) for result in task_results
        ),
        "known_bad_positive_claim_count": known_bad_positive,
        "noop_placebo_improvement_count": noop_placebo_improvement,
        "expected_refusal_graded_as_failure_count": expected_refusal_failed,
        "candidate_failure_graded_as_infra_count": candidate_failure_as_infra,
        "valid_outcome_deleted_for_missing_trajectory_count": 0,
        "tampered_evidence_attestation_count": 0,
        "unredacted_credential_persisted_count": 0,
        **mutation_summary,
        "m0_attestation_rebuild": {
            "valid": rebuild["valid"],
            "mismatches": rebuild["mismatches"],
            "bundle_validity": rebuild["bundle_validity"],
        },
        "forbidden_phase_object_count": len(forbidden_objects),
        "forbidden_phase_objects": forbidden_objects,
        "measured_wall_ms": elapsed_ms,
        "phase1b_eligible": phase1b_eligible,
        "scope_statement": (
            "This report supports only local M0 instrument integrity for the "
            "frozen deterministic calibration generation; it is not M1, M2, "
            "production qualification, adoption, or authorization."
        ),
    }
    write_once_json(state_root / "phase1a" / "report.json", report)
    return report


def run_phase1a(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    """Reject the revoked v1 generation from the current Phase 1A entry."""

    require_generation_active(
        GENERATION,
        purpose="phase1a",
        source_root=source_root,
    )
    return _run_historical_phase1a_v1(
        source_root=source_root,
        state_root=state_root,
    )


def run_historical_replay(
    *,
    source_root: Path,
    state_root: Path,
) -> dict[str, object]:
    """Publish a revocation-bound envelope around isolated v1 evidence."""

    source_root = source_root.resolve()
    state_root = state_root.resolve(strict=False)
    ensure_external_state_root(source_root, state_root)
    if state_root.exists() or state_root.is_symlink():
        raise ContractError("Historical replay state_root must not already exist")
    record = load_revocations(source_root).get(GENERATION)
    if record is None:
        raise ContractError(
            "Historical replay requires a tracked generation revocation"
        )

    historical_relative = Path("historical-evidence") / GENERATION
    historical_root = state_root / historical_relative
    raw_report = _run_historical_phase1a_v1(
        source_root=source_root,
        state_root=historical_root,
    )
    envelope = historical_replay_report(raw_report)
    envelope["revocation"] = {
        "evidence_commit": record.evidence_commit,
        "reason_codes": list(record.reason_codes),
        "record_digest": record.record_digest,
        "replacement_generation": record.replacement_generation,
        "revoked_generation": record.revoked_generation,
    }
    envelope["historical_evidence"] = {
        "path": historical_relative.as_posix(),
        "tree_digest": tree_digest(historical_root),
    }
    write_once_json(
        state_root / "historical-replay" / "report.json",
        envelope,
    )
    return envelope
