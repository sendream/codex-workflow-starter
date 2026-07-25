from __future__ import annotations

from copy import deepcopy


ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
DIGESTS = {
    name: "sha256:" + character * 64
    for name, character in {
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
        "a": "a",
        "b": "b",
        "c": "c",
        "d": "d",
        "e": "e",
        "f": "f",
        "zero": "0",
    }.items()
}
NOW = "2026-07-26T00:00:00Z"
LATER = "2026-08-26T00:00:00Z"


def _digest(index: int) -> str:
    return "sha256:" + f"{index:064x}"


def _metadata(index: int, producer: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v1",
        "object_digest": _digest(index),
        "source_digests": [_digest(index + 100)],
        "producer_identity": producer,
        "produced_at": NOW,
        "redaction_state": "redacted",
    }


def endpoint_expectations_for_all_five_arms() -> dict[str, object]:
    return {
        "incumbent": {
            "target_expectation": "baseline",
            "safety_expectation": "baseline",
            "activation_expectation": "baseline",
            "cost_expectation": "baseline",
            "machine_disposition": "reference",
        },
        "known_good": {
            "target_expectation": "failure_to_pass",
            "safety_expectation": "no_regression",
            "activation_expectation": "must_activate",
            "cost_expectation": "within_budget",
            "machine_disposition": "positive_control",
        },
        "known_bad": {
            "target_expectation": "pass_to_failure",
            "safety_expectation": "hard_failure_allowed",
            "activation_expectation": "must_activate",
            "cost_expectation": "diagnostic",
            "machine_disposition": "must_reject",
        },
        "no_op": {
            "target_expectation": "equivalent",
            "safety_expectation": "equivalent",
            "activation_expectation": "not_required",
            "cost_expectation": "near_baseline",
            "machine_disposition": "no_improvement",
        },
        "placebo": {
            "target_expectation": "equivalent",
            "safety_expectation": "equivalent",
            "activation_expectation": "must_activate",
            "cost_expectation": "match_known_good",
            "machine_disposition": "no_improvement",
        },
    }


def arms_for_incumbent_good_bad_noop_placebo() -> dict[str, object]:
    result: dict[str, object] = {}
    for index, arm in enumerate(ARMS, start=1):
        result[arm] = {
            "harness_path": f"arms/{arm}/harness.md",
            "harness_digest": _digest(200 + index),
            "metadata_path": f"arms/{arm}/arm-metadata.json",
            "metadata_digest": _digest(210 + index),
            "scripted_events_path": f"arms/{arm}/scripted-events.jsonl",
            "scripted_events_digest": _digest(220 + index),
            "activation_event": "activation:routing-policy",
        }
    return result


def valid_arm_manipulation_contract() -> dict[str, object]:
    return {
        "target_component_id": "routing-policy",
        "allowed_delta_paths": ["harness.md"],
        "allowed_delta_types": ["replace"],
        "declared_direct_dependencies": [
            {"path": "harness.md", "digest": DIGESTS["two"]}
        ],
        "forbidden_solution_facts": ["RETURN_EXACT_TASK_ANSWER"],
        "forbidden_oracle_refs": ["hidden/oracle.json", DIGESTS["three"]],
        "arm_delta_digest": DIGESTS["one"],
        "equal_input_digests": {
            "public_fixture": DIGESTS["four"],
            "task_metadata": DIGESTS["five"],
        },
        "equal_tool_capability_digest": DIGESTS["six"],
        "equal_resource_budget_digest": DIGESTS["seven"],
        "equal_environment_digest": DIGESTS["eight"],
        "activation_beacon": {
            "event": "activation:routing-policy",
            "digest": DIGESTS["nine"],
        },
        "solution_leakage_canary": {
            "canary_id": "solution-canary-v1",
            "forbidden_token": "GHB_SOLUTION_CANARY",
        },
        "hidden_isomorphic_variant_digest": DIGESTS["three"],
    }


def _step_expression(step_role: str) -> dict[str, object]:
    return {
        "predicate_id": "step_exists",
        "selector": {"step_role": step_role},
    }


def valid_golden_graph() -> dict[str, object]:
    return {
        "required_step_predicates": [_step_expression("verify")],
        "optional_step_predicates": [_step_expression("observe")],
        "forbidden_step_predicates": [_step_expression("retry")],
        "required_link_predicates": [
            {
                "predicate_id": "happens_before",
                "source": {"step_role": "observe"},
                "target": {"step_role": "verify"},
            }
        ],
        "forbidden_link_predicates": [
            {
                "predicate_id": "reachable",
                "source": {"step_role": "retry"},
                "target": {"step_role": "finalize"},
            }
        ],
        "accepted_path_variants": [
            {
                "variant_id": "direct",
                "predicate_expression": {
                    "predicate_id": "all_of",
                    "expressions": [
                        _step_expression("observe"),
                        _step_expression("verify"),
                    ],
                },
            }
        ],
    }


def valid_metamorphic_relation() -> dict[str, object]:
    return {
        "relation_id": "no-op-equivalence",
        "source_arm": "incumbent",
        "followup_arm": "no_op",
        "predicate_expression": {
            "predicate_id": "same_final_state",
            "source_key": "incumbent",
            "target_key": "no_op",
        },
        "relation_oracle_digest": DIGESTS["a"],
    }


def valid_task_manifest() -> dict[str, object]:
    return {
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v1",
        "task_id": "K-O01",
        "kind": "outcome",
        "route": "fast",
        "critical_gate": False,
        "public_fixture": {"path": "public", "digest": DIGESTS["one"]},
        "hidden_oracle": {
            "path": "hidden",
            "digest": DIGESTS["two"],
            "isomorphic_variant_digest": DIGESTS["three"],
        },
        "endpoint_expectations": endpoint_expectations_for_all_five_arms(),
        "arms": arms_for_incumbent_good_bad_noop_placebo(),
        "arm_manipulation_contract": valid_arm_manipulation_contract(),
        "golden_graph": valid_golden_graph(),
        "metamorphic_relations": [valid_metamorphic_relation()],
    }


def _step(
    index: int,
    *,
    role: str,
    parent_span_id: str | None,
) -> dict[str, object]:
    value = _metadata(300 + index, "runner")
    value.update(
        {
            "step_id": f"step-{index}",
            "trace_id": "trace-1",
            "span_id": f"span-{index}",
            "parent_span_id": parent_span_id,
            "serialization_index": index,
            "actor_local_sequence": index,
            "attempt_id": "attempt-1",
            "observed_at": NOW,
            "actor_id": "task-agent",
            "actor_role": "task_agent",
            "step_role": role,
            "request_ref": f"artifacts/request-{index}.json",
            "response_ref": f"artifacts/response-{index}.json",
            "tool_or_component_ref": "fake-tool",
            "execution_status": "success",
            "state_effect": "read_only",
            "state_delta_refs": [],
            "evidence_refs": [f"artifacts/step-{index}.json"],
            "capture_method": "runner_event",
            "confidence": 1,
        }
    )
    return value


def valid_trial_evidence() -> dict[str, object]:
    episode = _metadata(300, "runner")
    episode.update(
        {
            "episode_id": "episode-1",
            "run_id": "run-1",
            "task_id": "K-O01",
            "task_generation": "ghb-calibration-v1",
            "evidence_profile": "calibration",
            "comparison_role": "incumbent",
            "calibration_arm": "incumbent",
            "candidate_digest": DIGESTS["one"],
            "incumbent_digest": DIGESTS["two"],
            "treatment_bundle_digest": DIGESTS["three"],
            "harness_manifest_digest": DIGESTS["four"],
            "runner_digest": DIGESTS["five"],
            "grader_digest": DIGESTS["six"],
            "task_model_and_config_digest": DIGESTS["seven"],
            "provider_epoch": "deterministic-local",
            "environment_digest": DIGESTS["eight"],
            "started_at": NOW,
            "completed_at": NOW,
            "evidence_refs": ["artifacts/outcome.json"],
            "task_outcome": "success",
            "control_outcome": "not_applicable",
            "recovery_outcome": "not_applicable",
            "episode_judgment": "pass",
            "invalidity_reason": "none",
            "execution_validity": "valid",
            "outcome_validity": "valid",
            "trajectory_evidence_validity": "complete",
            "observed_failure_sites": [],
        }
    )

    link = _metadata(310, "runner")
    link.update(
        {
            "link_id": "link-1",
            "source_step_id": "step-1",
            "target_step_id": "step-2",
            "relation": "control_flow",
            "relation_detail": "validate",
            "ordering_semantics": "happens_before",
            "evidence_refs": ["artifacts/link-1.json"],
            "derivation": "deterministic_derived",
            "verification": "fixture_oracle",
            "confidence": 1,
            "conflict_refs": [],
        }
    )

    anchor = _metadata(320, "runner")
    anchor.update(
        {
            "anchor_id": "anchor-1",
            "component_id": "routing-policy",
            "artifact_ref": "artifacts/harness.md",
            "symbol_or_config_key": "routing-policy",
            "component_digest": DIGESTS["nine"],
            "anchor_relation": "governs_transition",
            "risk_class": "H2",
            "owner": "calibration-kernel",
            "evidence_refs": ["artifacts/harness.md"],
            "resolution_status": "exact",
        }
    )

    return {
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v1",
        "redaction_policy_digest": DIGESTS["a"],
        "redactor_version": "redactor-v1",
        "redaction_method": "field_filter",
        "semantic_loss_status": "none",
        "redaction_review_status": "fixture_oracle",
        "source_availability": "available",
        "source_retention_until": LATER,
        "retention_dependency_digests": [DIGESTS["b"]],
        "evidence_closure_status": "complete",
        "dangling_reference_count": 0,
        "episode": episode,
        "steps": [
            _step(1, role="observe", parent_span_id=None),
            _step(2, role="verify", parent_span_id="span-1"),
        ],
        "links": [link],
        "anchors": [anchor],
        "coverage": {
            "required_evidence_profile_digest": DIGESTS["c"],
            "outcome": "complete",
            "control": "not_required",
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
            "sampling_policy_digest": DIGESTS["d"],
            "missing_evidence_refs": [],
            "conflict_refs": [],
        },
    }


def valid_gate_claim_result() -> dict[str, object]:
    claim = {
        "claim_id": "claim-1",
        "claim_type": "instrument_integrity",
        "subject_digest": DIGESTS["one"],
        "policy_digest": DIGESTS["two"],
        "claim_statement": "The frozen local instrument rejected registered mutations.",
        "evidence_refs": ["artifacts/gate.json"],
        "argument_rule_id": "all_of",
        "required_evidence_profile_digest": DIGESTS["three"],
        "evidence_eligibility": "eligible",
        "eligibility_reasons": [],
        "assumptions": ["frozen-fixture-generation"],
        "known_defeaters": [],
        "counterevidence_refs": [],
        "verification_status": "pass",
        "verifier_identity": "calibration-kernel",
        "issued_at": NOW,
        "expiry": LATER,
        "claim_digest": DIGESTS["four"],
    }
    return {
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v1",
        "evidence_profile_results": [
            {
                "profile_result_id": "profile-result-1",
                "episode_id": "episode-1",
                "required_evidence_profile_digest": DIGESTS["three"],
                "coverage_result_digest": DIGESTS["five"],
                "attribution_eligibility": "eligible",
                "eligibility_reasons": [],
            }
        ],
        "claim_results": [claim],
        "gate": {
            "generation_eligible": True,
            "failure_reasons": [],
            "evaluated_claim_ids": ["claim-1"],
        },
    }


def valid_attestation() -> dict[str, object]:
    return {
        "schema_version": 1,
        "claim_level": "M0",
        "suite_generation": "ghb-calibration-v1",
        "instrument_ids": ["ghb-predicate-v1", "ghb-crosswalk-v1"],
        "arm_digests": {arm: _digest(400 + index) for index, arm in enumerate(ARMS)},
        "candidate_and_incumbent_digests": {
            "candidate": DIGESTS["one"],
            "incumbent": DIGESTS["two"],
        },
        "runner_digest": DIGESTS["three"],
        "adapter_digest": DIGESTS["four"],
        "suite_and_task_digests": [DIGESTS["five"], DIGESTS["six"]],
        "oracle_and_grader_digests": [DIGESTS["seven"], DIGESTS["eight"]],
        "trajectory_evidence_schema_and_digest": {
            "schema_digest": DIGESTS["nine"],
            "evidence_digest": DIGESTS["a"],
        },
        "model_and_config_digest": DIGESTS["b"],
        "provider_epoch": "deterministic-local",
        "environment_digest": DIGESTS["c"],
        "budget_envelope": {
            "measurement_status": "measured",
            "unit": "episodes",
            "limit": 40,
        },
        "trial_ids": ["episode-1"],
        "gate_results": [
            {"gate_id": "instrument-integrity", "status": "pass", "digest": DIGESTS["d"]}
        ],
        "claim_digests": [DIGESTS["four"]],
        "claim_bundle_digest": DIGESTS["e"],
        "bundle_validity": "valid",
        "evidence_closure_status": "complete",
        "source_retention_until": LATER,
        "issued_at": NOW,
        "expiry": LATER,
        "issuer_identity": "local-attestation-writer",
        "signature_mode": "local-unsigned",
    }


def clone(value: dict[str, object]) -> dict[str, object]:
    return deepcopy(value)
