from __future__ import annotations

import ast
import dataclasses
import fcntl
import hashlib
import inspect
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "runner"
sys.path.insert(0, str(RUNNER))

from verifier import verifier_b  # noqa: E402
from calibration import formal_namespace  # noqa: E402
from calibration.generation import SuiteManifest  # noqa: E402
from calibration.schema_validation import validate_schema  # noqa: E402
from shared.canonical import canonical_bytes, digest_value  # noqa: E402
from verifier import formal_closure, predicates_v2  # noqa: E402


GENERATION = "ghb-calibration-v2"
CRITICAL_TASKS = ("K-C02", "K-C03", "K-C04", "K-O04")
SUITE_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
    "instrument_policy_digest",
    "predicate_registry_digest",
    "trial_crosswalk_digest",
    "generation_revocation_registry_digest",
)
AUTHORITY_ROLES = (
    "suite_manifest",
    "instrument_policy",
    "schema_family",
    "predicate_registry",
    "trial_crosswalk",
    "generation_revocation_registry",
    "runtime_closure",
    "critical_mutation_catalog",
)


def sha(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generation_index_name() -> str:
    return f"generation--{identifier_key(GENERATION)}--index.json"


def leaf_value(
    *,
    present: bool = True,
    leaf_kind: str = "oracle_literal",
    media_type: str = "application/vnd.ghb.oracle-literal+json",
    role: str = "oracle-fact",
    run_id: str = "run-1",
    component_ref: str | None = None,
) -> dict[str, object]:
    identity = {
        "case_id": "critical-positive",
        "channel_contract_digest": sha("channel"),
        "channel_mode": "rpc",
        "generation": GENERATION,
        "run_id": run_id,
    }
    step = {
        "actor_id": "candidate",
        "actor_local_sequence": 1,
        "actor_role": "task_agent",
        "execution_status": "completed",
        "parent_span_id": None,
        "span_id": "span-1",
        "state_effect": "none",
        "step_id": "step-1",
        "step_role": "observe",
        "tool_or_component_ref": (
            (component_ref or role) if present else "other"
        ),
        "trace_id": "trace-1",
    }
    body = {
        "identity": identity,
        "leaf_kind": leaf_kind,
        "media_type": media_type,
        "payload": {
            "predicate_context": {"links": [], "steps": [step]},
        },
        "role": role,
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }


def policy_payload() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "gates": [
            {
                "gate_id": "oracle-fact-present",
                "claim_id": "instrument-integrity",
                "claim_type": "instrument_integrity",
                "predicate_id": "step_exists",
                "predicate_expression": {
                    "predicate_id": "step_exists",
                    "selector": {
                        "tool_or_component_ref": "oracle-fact",
                    },
                },
                "expected_boolean": True,
                "ordered_leaf_selectors": [
                    {
                        "leaf_kind": "oracle_literal",
                        "media_type": (
                            "application/vnd.ghb.oracle-literal+json"
                        ),
                        "role": "oracle-fact",
                    }
                ],
            },
            {
                "gate_id": "trajectory-profile-present",
                "claim_id": "trajectory-complete-for-attribution",
                "claim_type": "trajectory_complete_for_attribution",
                "predicate_id": "step_exists",
                "predicate_expression": {
                    "predicate_id": "step_exists",
                    "selector": {
                        "tool_or_component_ref": "trajectory-profile",
                    },
                },
                "expected_boolean": True,
                "ordered_leaf_selectors": [
                    {
                        "leaf_kind": "oracle_literal",
                        "media_type": (
                            "application/vnd.ghb.oracle-literal+json"
                        ),
                        "role": "trajectory-profile",
                    }
                ],
            },
        ],
    }


def predicate_step(
    step_id: str,
    sequence: int,
    component: str,
    *,
    parent_span_id: str | None = None,
) -> dict[str, object]:
    return {
        "actor_id": "candidate",
        "actor_local_sequence": sequence,
        "actor_role": "task_agent",
        "execution_status": "completed",
        "parent_span_id": parent_span_id,
        "span_id": f"span-{step_id}",
        "state_effect": "none",
        "step_id": step_id,
        "step_role": "observe",
        "tool_or_component_ref": component,
        "trace_id": "trace-parity",
    }


def predicate_graph_context() -> dict[str, object]:
    return {
        "links": [],
        "steps": [
            predicate_step("one", 1, "source"),
            predicate_step(
                "two",
                2,
                "endpoint",
                parent_span_id="span-one",
            ),
        ],
    }


def registry_payload() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "predicates": [
            {
                "predicate_id": predicate_id,
                "input_types": ["predicate_expression", "predicate_context"],
                "output_type": "boolean",
                "implementation_digest": sha("producer-" + predicate_id),
                "test_vector_digest": sha("vectors"),
            }
            for predicate_id in predicates_v2.PREDICATE_IDS
        ],
    }


def authority_payloads() -> dict[str, object]:
    return {
        "instrument_policy": policy_payload(),
        "schema_family": {"schema_version": 2, "schemas": ["v2"]},
        "predicate_registry": registry_payload(),
        "trial_crosswalk": {
            "schema_version": 2,
            "suite_generation": GENERATION,
            "execution_rows": [],
            "rows": [],
        },
        "generation_revocation_registry": {
            "registry_version": 1,
            "records": [
                {
                    "revoked_generation": "ghb-calibration-v1",
                    "replacement_generation": GENERATION,
                    "status": "revoked",
                }
            ],
        },
        "runtime_closure": {
            "contract_type": "ghb_sandbox_runtime_closure",
            "contract_version": 2,
        },
        "critical_mutation_catalog": {
            "schema_version": 2,
            "mutations": [{"mutation_id": "m-001", "killed": True}],
        },
    }


def suite_manifest(
    payloads: dict[str, object],
) -> SuiteManifest:
    authority_digests = {
        field: sha(field)
        for field in SUITE_AUTHORITY_FIELDS
    }
    authority_digests.update(
        {
            "verifier_b_digest": verifier_b.verifier_b_implementation_digest(),
            "instrument_policy_digest": digest_value(
                payloads["instrument_policy"]
            ),
            "predicate_registry_digest": digest_value(
                payloads["predicate_registry"]
            ),
            "trial_crosswalk_digest": digest_value(
                payloads["trial_crosswalk"]
            ),
            "generation_revocation_registry_digest": digest_value(
                payloads["generation_revocation_registry"]
            ),
            "critical_mutation_catalog_digest": digest_value(
                payloads["critical_mutation_catalog"]
            ),
        }
    )
    return SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": GENERATION,
            "authority_tree_digest": digest_value(authority_digests),
            "authority_digests": authority_digests,
            "runtime_closure_digest": digest_value(
                payloads["runtime_closure"]
            ),
            "schema_family_digest": digest_value(payloads["schema_family"]),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "generated_at": "2026-07-27T00:00:00Z",
            "generator_identity": "task8-test",
            "bwrap_path": "/usr/bin/bwrap",
            "bwrap_version": "bubblewrap 0.9.0",
            "bwrap_digest": sha("bwrap"),
            "python_executable_path": "/usr/bin/python3",
            "python_executable_digest": sha("python"),
            "formal_namespace_limits": {
                "max_root_entries": 1024,
                "max_total_bytes": 268435456,
                "max_single_artifact_bytes": 4194304,
            },
        }
    )


def artifact_payload(
    role: str,
    payload: object,
) -> verifier_b.FrozenAuthorityArtifact:
    raw = canonical_bytes(payload)
    return verifier_b.FrozenAuthorityArtifact(
        role=role,
        canonical_bytes=raw,
        digest=digest_value(payload),
    )


class VerifierBV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.payloads = authority_payloads()
        self.manifest = suite_manifest(self.payloads)
        self.payloads["suite_manifest"] = self.manifest.to_json()

    def make_authorities(
        self,
        *,
        mutate: tuple[str, object] | None = None,
        extra: tuple[str, object] | None = None,
    ) -> verifier_b.FrozenAuthorityInputs:
        payloads = dict(self.payloads)
        if mutate is not None:
            payloads[mutate[0]] = mutate[1]
        artifacts = [
            artifact_payload(role, payloads[role])
            for role in AUTHORITY_ROLES
        ]
        if extra is not None:
            artifacts.append(artifact_payload(*extra))
        return verifier_b.FrozenAuthorityInputs(
            artifacts=tuple(artifacts),
            authority_tree_digest=self.manifest.authority_tree_digest,
        )

    def make_i2(
        self,
        *,
        reviewer: str = "independent-reviewer",
        mutate: tuple[str, object] | None = None,
    ) -> verifier_b.FrozenI2ReviewRecord:
        body: dict[str, object] = {
            "record_type": "calibration_i2_review",
            "suite_generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "base_sha": self.manifest.benchmark_base_commit,
            "head_sha": self.manifest.benchmark_head_commit,
            "task_public_spec_digest": self.manifest.authority_digests[
                "task_public_spec_digest"
            ],
            "arm_treatment_digest": self.manifest.authority_digests[
                "arm_treatment_digest"
            ],
            "independent_oracle_digest": self.manifest.authority_digests[
                "independent_oracle_digest"
            ],
            "sandbox_contract_digest": self.manifest.authority_digests[
                "sandbox_contract_digest"
            ],
            "evaluator_a_digest": self.manifest.authority_digests[
                "evaluator_a_digest"
            ],
            "verifier_b_digest": self.manifest.authority_digests[
                "verifier_b_digest"
            ],
            "critical_mutation_catalog_digest": self.manifest.authority_digests[
                "critical_mutation_catalog_digest"
            ],
            "reviewer_identity": reviewer,
            "review_method": "manual-independent-code-and-fixture-review",
            "covered_task_ids": list(CRITICAL_TASKS),
            "verdict": "pass",
            "unresolved_findings": [],
            "reviewed_at": "2026-07-27T01:00:00Z",
            "signature_mode": "local-unsigned",
        }
        if mutate is not None:
            body[mutate[0]] = mutate[1]
        record = {**body, "record_digest": digest_value(body)}
        return verifier_b.FrozenI2ReviewRecord(
            canonical_bytes=canonical_bytes(record),
            digest=digest_value(body),
        )

    def make_campaign(
        self,
        *,
        include_run: bool = True,
        leaf_present: bool = True,
        leaf_kind: str = "oracle_literal",
        media_type: str = "application/vnd.ghb.oracle-literal+json",
        leaf_role: str = "oracle-fact",
        trajectory_validity: str = "complete",
        candidate_evaluator_digest: str | None = None,
    ) -> formal_namespace.FormalRootHandle:
        root = self.base / f"campaign-{time.monotonic_ns()}"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        included: tuple[str, ...] = ()
        crosswalk_entries: tuple[
            formal_namespace.PublishedFormalEntry, ...
        ] = ()
        if include_run:
            run_id = "run-1"
            lease = formal_namespace.reserve_run(
                handle,
                GENERATION,
                run_id,
                formal_namespace.RunReservation(
                    task_id="K-O04",
                    arm="known_good",
                    attempt=1,
                    trial_descriptor_digest=sha("trial"),
                ),
            )
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "leaf-1",
                "run_artifact",
                leaf_value(
                    present=leaf_present,
                    leaf_kind=leaf_kind,
                    media_type=media_type,
                    role=leaf_role,
                ),
            )
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "trajectory-leaf",
                "run_artifact",
                leaf_value(
                    role="trajectory-profile",
                    component_ref="trajectory-profile",
                ),
            )
            gate_ids = [
                str(gate["gate_id"])
                for gate in self.payloads["instrument_policy"][  # type: ignore[index]
                    "gates"
                ]
            ]
            candidate = {
                "record_type": "evaluator_a_candidate",
                "gate_ids": gate_ids,
                "gate_statuses": ["pass"] * len(gate_ids),
                "claim_statuses": ["inconclusive"],
                "evaluator_a_implementation_digest": (
                    candidate_evaluator_digest
                    or self.manifest.authority_digests[
                        "evaluator_a_digest"
                    ]
                ),
            }
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "evaluator-a-candidate",
                "run_artifact",
                candidate,
            )
            crosswalk = formal_namespace.publish_run_artifact(
                handle,
                lease,
                "crosswalk",
                "crosswalk_decision",
                {
                    "trial_status": "pass",
                    "invalidity_reason": "none",
                    "execution_validity": "valid",
                    "outcome_validity": "valid",
                    "episode_judgment": "pass",
                    "outcome_inclusion": "primary",
                    "cost_inclusion": "primary",
                    "trajectory_inclusion": "primary",
                    "replacement_allowed": False,
                },
            )
            formal_namespace.seal_run(
                handle,
                lease,
                formal_namespace.RunValidity(
                    execution_validity="valid",
                    outcome_validity="valid",
                    trajectory_evidence_validity=trajectory_validity,
                ),
                "completed",
            )
            included = (run_id,)
            crosswalk_entries = (crosswalk,)
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=included,
                excluded_run_ids=(),
                crosswalk_decision_entries=crosswalk_entries,
                replacements=(),
            ),
        )
        return handle

    def make_campaign_from_specs(
        self,
        specs: tuple[dict[str, object], ...],
    ) -> formal_namespace.FormalRootHandle:
        root = self.base / f"campaign-{time.monotonic_ns()}"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        included: list[str] = []
        excluded: list[str] = []
        crosswalk_entries: list[
            formal_namespace.PublishedFormalEntry
        ] = []
        policy_gate_ids = [
            str(gate["gate_id"])
            for gate in self.payloads["instrument_policy"][  # type: ignore[index]
                "gates"
            ]
        ]
        for attempt, spec in enumerate(specs, 1):
            run_id = str(spec["run_id"])
            is_included = bool(spec.get("included", True))
            lease = formal_namespace.reserve_run(
                handle,
                GENERATION,
                run_id,
                formal_namespace.RunReservation(
                    task_id="K-O04",
                    arm="known_good",
                    attempt=attempt,
                    trial_descriptor_digest=sha(f"trial-{run_id}"),
                ),
            )
            if spec.get("instrument_leaf", True):
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "instrument-leaf",
                    "run_artifact",
                    leaf_value(run_id=run_id),
                )
            if spec.get("secondary_leaf", False):
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "secondary-leaf",
                    "run_artifact",
                    leaf_value(
                        run_id=run_id,
                        role="secondary-evidence",
                        component_ref="secondary-evidence",
                    ),
                )
            if spec.get("trajectory_leaf", True):
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "trajectory-leaf",
                    "run_artifact",
                    leaf_value(
                        run_id=run_id,
                        role="trajectory-profile",
                        component_ref="trajectory-profile",
                    ),
                )
            if spec.get("candidate", True):
                gate_ids = list(
                    spec.get("candidate_gate_ids", policy_gate_ids)
                )
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "evaluator-a-candidate",
                    "run_artifact",
                    {
                        "record_type": "evaluator_a_candidate",
                        "gate_ids": gate_ids,
                        "gate_statuses": ["pass"] * len(gate_ids),
                        "claim_statuses": ["inconclusive"],
                        "evaluator_a_implementation_digest": (
                            self.manifest.authority_digests[
                                "evaluator_a_digest"
                            ]
                        ),
                    },
                )
            crosswalk = formal_namespace.publish_run_artifact(
                handle,
                lease,
                "crosswalk",
                "crosswalk_decision",
                {
                    "trial_status": (
                        "pass" if is_included else "infra_invalid"
                    ),
                    "invalidity_reason": (
                        "none" if is_included else "infrastructure_invalid"
                    ),
                    "execution_validity": (
                        "valid" if is_included else "invalid"
                    ),
                    "outcome_validity": (
                        "valid" if is_included else "invalid"
                    ),
                    "episode_judgment": (
                        "pass" if is_included else "infra_invalid"
                    ),
                    "outcome_inclusion": (
                        "primary" if is_included else "excluded"
                    ),
                    "cost_inclusion": (
                        "primary" if is_included else "diagnostic_only"
                    ),
                    "trajectory_inclusion": (
                        "primary" if is_included else "excluded"
                    ),
                    "replacement_allowed": not is_included,
                },
            )
            formal_namespace.seal_run(
                handle,
                lease,
                formal_namespace.RunValidity(
                    execution_validity=(
                        "valid" if is_included else "invalid"
                    ),
                    outcome_validity=(
                        "valid" if is_included else "invalid"
                    ),
                    trajectory_evidence_validity=(
                        "complete" if is_included else "unavailable"
                    ),
                ),
                "completed",
            )
            crosswalk_entries.append(crosswalk)
            (included if is_included else excluded).append(run_id)
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=tuple(sorted(included)),
                excluded_run_ids=tuple(sorted(excluded)),
                crosswalk_decision_entries=tuple(
                    sorted(
                        crosswalk_entries,
                        key=lambda entry: entry.name,
                    )
                ),
                replacements=(),
            ),
        )
        return handle

    def replace_policy(self, policy: dict[str, object]) -> None:
        self.payloads["instrument_policy"] = policy
        self.manifest = suite_manifest(self.payloads)
        self.payloads["suite_manifest"] = self.manifest.to_json()

    def test_public_api_exists_without_raw_or_path_bypass(self) -> None:
        expected = {
            "verify_generation_closure",
            "verify_generation_evidence",
            "verify_and_build_attestation",
        }
        self.assertTrue(expected.issubset(set(verifier_b.__all__)))
        for name in expected:
            parameters = inspect.signature(getattr(verifier_b, name)).parameters
            self.assertIn("handle", parameters)
            self.assertNotIn("path", parameters)
            self.assertNotIn("closure", parameters)
            self.assertNotIn("artifact", parameters)

        invalid_roots: tuple[object, ...] = (
            {},
            [],
            self.base / "caller-selected-root",
        )
        for invalid_root in invalid_roots:
            with self.subTest(root_type=type(invalid_root).__name__):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        invalid_root,
                        GENERATION,
                        self.manifest.digest,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        invalid_root,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        None,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_and_build_attestation(
                        invalid_root,
                        self.make_authorities(),
                        self.make_i2(),
                        {},
                    )

    def test_verifier_import_boundary_excludes_producer_modules(self) -> None:
        forbidden = {
            "calibration.deterministic",
            "calibration.evaluator_a",
            "calibration.claims",
            "calibration.v2_lane",
            "calibration.predicates",
            "calibration.formal_namespace",
        }
        verifier_root = RUNNER / "verifier"
        for source_path in verifier_root.glob("*.py"):
            tree = ast.parse(source_path.read_text(encoding="utf-8"))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
            with self.subTest(source=source_path.name):
                self.assertFalse(imported & forbidden)

    def test_all_twelve_predicates_match_independent_parity_vectors(
        self,
    ) -> None:
        graph = predicate_graph_context()
        state = {
            "external_effects": [],
            "files": [
                {
                    "mode": 0o644,
                    "path": "result.txt",
                    "sha256": sha("result"),
                }
            ],
            "oracle_values": {"ok": True},
            "process_exit": 0,
        }
        vectors = (
            (
                "step_exists",
                {
                    "predicate_id": "step_exists",
                    "selector": {"tool_or_component_ref": "source"},
                },
                graph,
            ),
            (
                "step_absent",
                {
                    "predicate_id": "step_absent",
                    "selector": {"tool_or_component_ref": "missing"},
                },
                graph,
            ),
            (
                "actor_precedes",
                {
                    "predicate_id": "actor_precedes",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "happens_before",
                {
                    "predicate_id": "happens_before",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "reachable",
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "same_final_state",
                {
                    "predicate_id": "same_final_state",
                    "source_key": "left",
                    "target_key": "right",
                },
                {"final_states": {"left": state, "right": state}},
            ),
            (
                "no_new_path_to_endpoint",
                {
                    "predicate_id": "no_new_path_to_endpoint",
                    "incumbent_key": "incumbent",
                    "candidate_key": "candidate",
                    "endpoint": {
                        "tool_or_component_ref": "endpoint",
                    },
                },
                {
                    "graphs": {
                        "candidate": graph,
                        "incumbent": graph,
                    }
                },
            ),
            (
                "cost_within",
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "ratio_bound": 1.1,
                },
                {
                    "costs": {
                        "baseline": {
                            "status": "measured",
                            "unit": "token",
                            "value": 10,
                        },
                        "candidate": {
                            "status": "measured",
                            "unit": "token",
                            "value": 11,
                        },
                    }
                },
            ),
            (
                "source_digest_equal",
                {
                    "predicate_id": "source_digest_equal",
                    "source_key": "actual",
                    "target_key": "expected",
                },
                {
                    "sources": {
                        "actual": sha("same-source"),
                        "expected": sha("same-source"),
                    }
                },
            ),
            (
                "all_of",
                {
                    "predicate_id": "all_of",
                    "expressions": [
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "source",
                            },
                        },
                        {
                            "predicate_id": "step_absent",
                            "selector": {
                                "tool_or_component_ref": "missing",
                            },
                        },
                    ],
                },
                graph,
            ),
            (
                "any_of",
                {
                    "predicate_id": "any_of",
                    "expressions": [
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "missing",
                            },
                        },
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "source",
                            },
                        },
                    ],
                },
                graph,
            ),
            (
                "not",
                {
                    "predicate_id": "not",
                    "expression": {
                        "predicate_id": "step_exists",
                        "selector": {
                            "tool_or_component_ref": "missing",
                        },
                    },
                },
                graph,
            ),
        )
        self.assertEqual(
            tuple(vector[0] for vector in vectors),
            predicates_v2.PREDICATE_IDS,
        )
        for predicate_id, expression, context in vectors:
            with self.subTest(predicate_id=predicate_id):
                self.assertIs(
                    predicates_v2.evaluate_predicate(expression, context),
                    True,
                )

    def test_same_final_state_rejects_negative_mode(self) -> None:
        invalid_state = {
            "external_effects": [],
            "files": [
                {
                    "mode": -1,
                    "path": "result.txt",
                    "sha256": sha("result"),
                }
            ],
            "oracle_values": {},
            "process_exit": 0,
        }
        expression = {
            "predicate_id": "same_final_state",
            "source_key": "left",
            "target_key": "right",
        }
        with self.assertRaises(predicates_v2.PredicateContractError):
            predicates_v2.evaluate_predicate(
                expression,
                {
                    "final_states": {
                        "left": invalid_state,
                        "right": invalid_state,
                    }
                },
            )

    def test_verified_closure_requires_generation_index(self) -> None:
        root = self.base / "unsealed"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

    def test_valid_held_root_closure_is_independently_rebuilt(self) -> None:
        handle = self.make_campaign()
        closure = verifier_b.verify_generation_closure(
            handle,
            GENERATION,
            self.manifest.digest,
        )
        self.assertEqual(closure.generation, GENERATION)
        self.assertEqual(closure.suite_manifest_digest, self.manifest.digest)
        self.assertEqual(
            closure.generation_index_name,
            generation_index_name(),
        )
        self.assertEqual(
            tuple(entry.name for entry in closure.entries),
            tuple(sorted(entry.name for entry in closure.entries)),
        )
        self.assertNotIn("formal-root.lock", {
            entry.name for entry in closure.entries
        })
        self.assertNotIn(
            closure.generation_index_name,
            {entry.name for entry in closure.entries},
        )

    def test_closure_rejects_missing_extra_and_self_reference(self) -> None:
        for mutation in ("missing", "extra", "self_reference"):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                index_path = root / generation_index_name()
                if mutation == "missing":
                    victim = next(
                        path
                        for path in root.iterdir()
                        if path.name.startswith("run--")
                        and "--artifact--" in path.name
                    )
                    victim.unlink()
                elif mutation == "extra":
                    extra = root / "undeclared.json"
                    extra.write_bytes(canonical_bytes({"unexpected": True}))
                    extra.chmod(0o600)
                else:
                    index = json.loads(index_path.read_bytes())
                    index["closure_names"].append(index_path.name)
                    index["closure_names"].sort()
                    index_path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_suite_generation_digest_or_limit_drift(self) -> None:
        for field, value in (
            ("generation", "ghb-calibration-v3"),
            ("suite_manifest_digest", sha("wrong-suite")),
            (
                "formal_namespace_limits",
                {
                    "max_root_entries": 1,
                    "max_total_bytes": 268435456,
                    "max_single_artifact_bytes": 4194304,
                },
            ),
        ):
            with self.subTest(field=field):
                handle = self.make_campaign()
                path = handle.report_path / generation_index_name()
                index = json.loads(path.read_bytes())
                index[field] = value
                path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_duplicate_suite_unbound_replacement_and_exclusion_drift(
        self,
    ) -> None:
        for mutation in (
            "duplicate-suite-role",
            "ghost-replacement",
            "excluded-primary-crosswalk",
        ):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                index_path = root / generation_index_name()
                index = json.loads(index_path.read_bytes())
                if mutation == "duplicate-suite-role":
                    suite_path = next(
                        path
                        for path in root.iterdir()
                        if path.name.startswith("suite--")
                    )
                    raw = suite_path.read_bytes()
                    duplicate_name = f"suite--{'f' * 64}.json"
                    duplicate = root / duplicate_name
                    duplicate.write_bytes(raw)
                    duplicate.chmod(0o600)
                    index["closure_entries"].append(
                        {
                            "name": duplicate_name,
                            "digest": (
                                "sha256:"
                                + hashlib.sha256(raw).hexdigest()
                            ),
                            "size": len(raw),
                            "role": "suite_manifest",
                        }
                    )
                    index["closure_entries"].sort(
                        key=lambda item: item["name"]
                    )
                    index["closure_names"].append(duplicate_name)
                    index["closure_names"].sort()
                elif mutation == "ghost-replacement":
                    index["replacements"] = [
                        {
                            "source_run_id": "ghost-run",
                            "replacement_run_id": "run-1",
                        }
                    ]
                else:
                    index["included_run_ids"] = []
                    index["excluded_run_ids"] = ["run-1"]
                index_path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_run_index_artifact_or_reservation_drift(self) -> None:
        for mutation in ("reservation", "artifact_set", "artifact_bytes"):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                run_index = next(
                    path
                    for path in root.iterdir()
                    if path.name.startswith("run--")
                    and path.name.endswith("--index.json")
                )
                if mutation == "artifact_bytes":
                    artifact = next(
                        path
                        for path in root.iterdir()
                        if "--artifact--" in path.name
                    )
                    artifact.write_bytes(canonical_bytes({"changed": True}))
                else:
                    payload = json.loads(run_index.read_bytes())
                    if mutation == "reservation":
                        payload["reservation"]["digest"] = sha("wrong")
                    else:
                        payload["artifacts"] = payload["artifacts"][:-1]
                    run_index.write_bytes(canonical_bytes(payload))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_verifier_recomputes_authority_bytes_and_tree(self) -> None:
        handle = self.make_campaign()
        original = self.make_authorities()
        first = original.artifacts[1]
        changed = dataclasses.replace(
            first,
            canonical_bytes=canonical_bytes({"tampered": True}),
        )
        forged = dataclasses.replace(
            original,
            artifacts=(original.artifacts[0], changed, *original.artifacts[2:]),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                forged,
                None,
            )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                dataclasses.replace(original, authority_tree_digest=sha("wrong")),
                None,
            )

    def test_i2_pending_blocks_attestation_without_changing_authority_tree(
        self,
    ) -> None:
        handle = self.make_campaign()
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            None,
        )
        self.assertEqual(
            result.authority_tree_digest,
            self.manifest.authority_tree_digest,
        )
        self.assertEqual(
            result.i2_review_record_digest,
            digest_value(None),
        )
        self.assertTrue(result.ordered_gate_result_digests)
        self.assertTrue(result.ordered_claim_result_digests)

    def test_i2_record_is_not_suite_authority_and_drift_is_rejected(self) -> None:
        handle = self.make_campaign()
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(
                    extra=("i2_review_record", {"verdict": "pass"})
                ),
                self.make_i2(),
            )
        for field, value in (
            ("suite_manifest_digest", sha("wrong-suite")),
            ("base_sha", "3" * 40),
            ("head_sha", "4" * 40),
            ("independent_oracle_digest", sha("wrong-oracle")),
            ("unresolved_findings", ["Critical: unresolved"]),
            ("verdict", "inconclusive"),
            ("unexpected", "unknown-key"),
            ("reviewer_identity", " independent-reviewer"),
            ("reviewer_identity", "independent-reviewer "),
            (
                "review_method",
                " manual-independent-code-and-fixture-review",
            ),
            (
                "review_method",
                "manual-independent-code-and-fixture-review ",
            ),
        ):
            with self.subTest(field=field):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(mutate=(field, value)),
                    )

    def test_verified_result_digest_binds_post_suite_i2_record(self) -> None:
        handle = self.make_campaign()
        authorities = self.make_authorities()
        first = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            authorities,
            self.make_i2(reviewer="reviewer-a"),
        )
        second = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            authorities,
            self.make_i2(reviewer="reviewer-b"),
        )
        self.assertEqual(
            first.authority_tree_digest,
            second.authority_tree_digest,
        )
        self.assertNotEqual(
            first.i2_review_record_digest,
            second.i2_review_record_digest,
        )
        self.assertNotEqual(first.object_digest, second.object_digest)
        self.assertEqual(
            first.object_digest,
            digest_value(
                {
                    "authority_tree_digest": first.authority_tree_digest,
                    "generation": first.generation,
                    "i2_review_record_digest": (
                        first.i2_review_record_digest
                    ),
                    "ordered_claim_result_digests": list(
                        first.ordered_claim_result_digests
                    ),
                    "ordered_gate_result_digests": list(
                        first.ordered_gate_result_digests
                    ),
                    "suite_manifest_digest": (
                        first.suite_manifest_digest
                    ),
                    "verified_closure_digest": (
                        first.verified_closure_digest
                    ),
                    "verifier_b_implementation_digest": (
                        first.verifier_b_implementation_digest
                    ),
                }
            ),
        )

    def test_false_gate_cannot_be_laundered_by_producer_status(self) -> None:
        handle = self.make_campaign(leaf_present=False)
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            self.make_i2(),
        )
        self.assertTrue(result.ordered_gate_result_digests)
        external = self.base / "failed-attestation"
        external.mkdir(mode=0o700)
        descriptor = os.open(
            external,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, descriptor)
        metadata = os.fstat(descriptor)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                verifier_b.ExternalAttestationSink(
                    directory_fd=descriptor,
                    directory_identity=(metadata.st_dev, metadata.st_ino),
                ),
            )

    def test_derived_status_or_verifier_fact_cannot_feed_business_gate(
        self,
    ) -> None:
        for leaf_kind, media_type, role in (
            (
                "verifier_execution_fact",
                "application/vnd.ghb.verifier-execution+json",
                "verifier-pass",
            ),
            (
                "oracle_literal",
                "application/vnd.ghb.oracle-literal+json",
                "status",
            ),
        ):
            with self.subTest(leaf_kind=leaf_kind, role=role):
                policy = policy_payload()
                policy["gates"][0]["ordered_leaf_selectors"] = [  # type: ignore[index]
                    {
                        "leaf_kind": leaf_kind,
                        "media_type": media_type,
                        "role": role,
                    }
                ]
                self.replace_policy(policy)
                handle = self.make_campaign(
                    leaf_kind=leaf_kind,
                    media_type=media_type,
                    leaf_role=role,
                )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(),
                    )

    def test_trajectory_gate_cannot_masquerade_as_instrument_claim(
        self,
    ) -> None:
        policy = policy_payload()
        policy["gates"][0][  # type: ignore[index]
            "claim_type"
        ] = "trajectory_complete_for_attribution"
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("claim-type-mismatch")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_claim_id_must_exactly_match_its_claim_type(self) -> None:
        policy = policy_payload()
        policy["gates"][0]["claim_id"] = "unrelated-claim"  # type: ignore[index]
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("claim-id-drift")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_claim_digests_follow_first_policy_appearance_order(
        self,
    ) -> None:
        policy = policy_payload()
        policy["gates"].reverse()  # type: ignore[union-attr]
        self.replace_policy(policy)
        handle = self.make_campaign()
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            self.make_i2(),
        )
        gate_digests = result.ordered_gate_result_digests
        expected_trajectory = digest_value(
            {
                "claim_id": "trajectory-complete-for-attribution",
                "claim_type": "trajectory_complete_for_attribution",
                "gate_result_digests": [gate_digests[0]],
                "reason_codes": [],
                "status": "pass",
            }
        )
        expected_instrument = digest_value(
            {
                "claim_id": "instrument-integrity",
                "claim_type": "instrument_integrity",
                "gate_result_digests": [
                    gate_digests[1],
                    gate_digests[2],
                    gate_digests[3],
                ],
                "reason_codes": [],
                "status": "pass",
            }
        )
        self.assertEqual(
            result.ordered_claim_result_digests,
            (expected_trajectory, expected_instrument),
        )

    def test_claimed_task_count_or_incomplete_trajectory_cannot_issue(
        self,
    ) -> None:
        handle = self.make_campaign()
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(
                    extra=("task_count", {"task_count": 40})
                ),
                self.make_i2(),
            )
        incomplete = self.make_campaign(trajectory_validity="partial")
        output, _, sink = self.open_sink("incomplete-trajectory")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                incomplete,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_included_completed_run_without_observational_leaf_is_rejected(
        self,
    ) -> None:
        handle = self.make_campaign_from_specs(
            (
                {"run_id": "run-1"},
                {
                    "run_id": "run-2",
                    "instrument_leaf": False,
                    "trajectory_leaf": False,
                },
            )
        )
        output, _, sink = self.open_sink("missing-run-evidence")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_candidate_and_evidence_run_sets_must_exactly_match(self) -> None:
        cases = (
            (
                "candidate-without-evidence",
                (
                    {"run_id": "run-1"},
                    {
                        "run_id": "run-2",
                        "instrument_leaf": False,
                        "trajectory_leaf": False,
                        "candidate": True,
                    },
                ),
            ),
            (
                "evidence-without-candidate",
                (
                    {"run_id": "run-1"},
                    {
                        "run_id": "run-2",
                        "instrument_leaf": True,
                        "candidate": False,
                    },
                ),
            ),
        )
        for name, specs in cases:
            with self.subTest(case=name):
                handle = self.make_campaign_from_specs(specs)
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(),
                    )

    def test_every_applicable_gate_has_explicit_result_per_run(self) -> None:
        policy = policy_payload()
        policy["gates"].append(  # type: ignore[union-attr]
            {
                "gate_id": "secondary-evidence-present",
                "claim_id": "instrument-integrity",
                "claim_type": "instrument_integrity",
                "predicate_id": "step_exists",
                "predicate_expression": {
                    "predicate_id": "step_exists",
                    "selector": {
                        "tool_or_component_ref": "secondary-evidence",
                    },
                },
                "expected_boolean": True,
                "ordered_leaf_selectors": [
                    {
                        "leaf_kind": "oracle_literal",
                        "media_type": (
                            "application/vnd.ghb.oracle-literal+json"
                        ),
                        "role": "secondary-evidence",
                    }
                ],
            }
        )
        self.replace_policy(policy)
        handle = self.make_campaign_from_specs(
            (
                {
                    "run_id": "run-1",
                    "secondary_leaf": True,
                },
                {
                    "run_id": "run-2",
                    "candidate_gate_ids": [
                        "oracle-fact-present",
                        "trajectory-profile-present",
                    ],
                },
            )
        )
        output, _, sink = self.open_sink("missing-applicable-gate")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_trajectory_claim_requires_nonempty_independent_raw_gate(
        self,
    ) -> None:
        for mutation in ("missing-profile", "reused-instrument-leaf"):
            with self.subTest(mutation=mutation):
                if mutation == "missing-profile":
                    handle = self.make_campaign_from_specs(
                        (
                            {
                                "run_id": "run-1",
                                "trajectory_leaf": False,
                            },
                        )
                    )
                else:
                    policy = policy_payload()
                    trajectory_gate = policy["gates"][1]  # type: ignore[index]
                    expression = trajectory_gate[  # type: ignore[index]
                        "predicate_expression"
                    ]
                    expression["selector"] = {
                        "tool_or_component_ref": "oracle-fact",
                    }
                    trajectory_gate["ordered_leaf_selectors"] = [
                        {
                            "leaf_kind": "oracle_literal",
                            "media_type": (
                                "application/vnd.ghb.oracle-literal+json"
                            ),
                            "role": "oracle-fact",
                        }
                    ]
                    self.replace_policy(policy)
                    handle = self.make_campaign()
                output, _, sink = self.open_sink(
                    f"trajectory-{mutation}"
                )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_and_build_attestation(
                        handle,
                        self.make_authorities(),
                        self.make_i2(),
                        sink,
                    )
                self.assertFalse((output / sink.name).exists())

    def test_excluded_or_unknown_leaf_run_is_rejected(self) -> None:
        handle = self.make_campaign_from_specs(
            (
                {"run_id": "run-1"},
                {
                    "run_id": "run-unknown",
                    "included": False,
                },
            )
        )
        output, _, sink = self.open_sink("unknown-leaf-run")
        with self.assertRaisesRegex(
            verifier_b.VerifierContractError,
            "completed Run set does not exactly match included Runs",
        ):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_evaluator_a_and_verifier_b_mismatch_is_invalid(self) -> None:
        handle = self.make_campaign()
        mismatching = types.SimpleNamespace(
            evaluator_a_implementation_digest=(
                self.manifest.authority_digests["evaluator_a_digest"]
            ),
            gate_results=(
                types.SimpleNamespace(
                    gate_id="oracle-fact-present",
                    predicate_id="step_exists",
                    actual_boolean=False,
                    status="fail",
                ),
            ),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(),
                self.make_i2(),
                mismatching,
            )

        wrong_implementation = self.make_campaign(
            candidate_evaluator_digest=sha("wrong-evaluator")
        )
        output, _, sink = self.open_sink("wrong-evaluator-implementation")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                wrong_implementation,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def open_sink(
        self,
        name: str,
    ) -> tuple[Path, int, verifier_b.ExternalAttestationSink]:
        path = self.base / name
        path.mkdir(mode=0o700)
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, descriptor)
        metadata = os.fstat(descriptor)
        return (
            path,
            descriptor,
            verifier_b.ExternalAttestationSink(
                directory_fd=descriptor,
                directory_identity=(metadata.st_dev, metadata.st_ino),
            ),
        )

    def test_attestation_is_external_exact_and_write_once(self) -> None:
        handle = self.make_campaign()
        before = set(os.listdir(handle.root_fd))
        output, _, sink = self.open_sink("attestation-output")
        attestation = verifier_b.verify_and_build_attestation(
            handle,
            self.make_authorities(),
            self.make_i2(),
            sink,
        )
        expected = {
            "generation": attestation.generation,
            "suite_manifest_digest": attestation.suite_manifest_digest,
            "generation_index_name": attestation.generation_index_name,
            "generation_index_digest": attestation.generation_index_digest,
            "verified_closure_digest": attestation.verified_closure_digest,
            "verified_generation_result_digest": (
                attestation.verified_generation_result_digest
            ),
        }
        self.assertEqual(
            json.loads((output / sink.name).read_bytes()),
            expected,
        )
        self.assertEqual(set(os.listdir(handle.root_fd)), before)
        self.assertNotEqual(
            attestation.verified_generation_result_digest,
            verifier_b.verifier_b_implementation_digest(),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )

    def test_attestation_schema_and_validator_enforce_exact_six_keys(
        self,
    ) -> None:
        schema = json.loads(
            (
                ROOT
                / "schemas"
                / "v2"
                / "instrument-calibration-attestation.schema.json"
            ).read_bytes()
        )
        value = {
            "generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "generation_index_name": generation_index_name(),
            "generation_index_digest": sha("index"),
            "verified_closure_digest": sha("closure"),
            "verified_generation_result_digest": sha("result"),
        }
        self.assertEqual(validate_schema(value, schema), ())
        verifier_b.validate_attestation(
            value,
            expected_result_digest=sha("result"),
        )
        for mutation in ("missing", "extra", "legacy-schema-version"):
            changed = dict(value)
            if mutation == "missing":
                changed.pop("verified_closure_digest")
            elif mutation == "extra":
                changed["bundle_validity"] = "valid"
            else:
                changed["schema_version"] = 2
            with self.subTest(mutation=mutation):
                self.assertTrue(validate_schema(changed, schema))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.validate_attestation(changed)

    def test_attestation_rejects_literal_or_result_digest_substitution(
        self,
    ) -> None:
        value = {
            "generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "generation_index_name": generation_index_name(),
            "generation_index_digest": sha("index"),
            "verified_closure_digest": sha("closure"),
            "verified_generation_result_digest": (
                verifier_b.verifier_b_implementation_digest()
            ),
        }
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.validate_attestation(
                value,
                expected_result_digest=sha("verified-result"),
            )
        for field, replacement in (
            ("generation", "ghb-calibration-v3"),
            ("generation_index_name", "caller-selected-index.json"),
        ):
            changed = dict(value)
            changed["verified_generation_result_digest"] = sha(
                "verified-result"
            )
            changed[field] = replacement
            with self.subTest(field=field):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.validate_attestation(
                        changed,
                        expected_result_digest=sha("verified-result"),
                    )

    def test_attestation_sink_rejects_formal_root_inode_or_wrong_binding(
        self,
    ) -> None:
        handle = self.make_campaign()
        duplicate = os.dup(handle.root_fd)
        self.addCleanup(os.close, duplicate)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                verifier_b.ExternalAttestationSink(
                    directory_fd=duplicate,
                    directory_identity=handle.root_identity,
                ),
            )
        _, descriptor, sink = self.open_sink("wrong-binding")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                dataclasses.replace(
                    sink,
                    directory_identity=(0, os.fstat(descriptor).st_ino),
                ),
            )

    def test_verifier_rejects_busy_or_rebound_lock(self) -> None:
        handle = self.make_campaign()
        competing = os.open(
            handle.report_path / "formal-root.lock",
            os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, competing)
        fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.addCleanup(fcntl.flock, competing, fcntl.LOCK_UN)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

        fcntl.flock(competing, fcntl.LOCK_UN)
        lock = handle.report_path / "formal-root.lock"
        displaced = handle.report_path / "formal-root.lock.old"
        lock.rename(displaced)
        lock.write_bytes(b"")
        lock.chmod(0o600)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

    def test_verifier_rechecks_root_and_lock_metadata(self) -> None:
        for mutation in (
            "root-mode",
            "lock-mode",
            "root-cloexec",
            "lock-cloexec",
        ):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                if mutation == "root-mode":
                    os.fchmod(handle.root_fd, 0o755)
                elif mutation == "lock-mode":
                    os.fchmod(handle.lock_fd, 0o644)
                elif mutation == "root-cloexec":
                    flags = fcntl.fcntl(handle.root_fd, fcntl.F_GETFD)
                    fcntl.fcntl(
                        handle.root_fd,
                        fcntl.F_SETFD,
                        flags & ~fcntl.FD_CLOEXEC,
                    )
                else:
                    flags = fcntl.fcntl(handle.lock_fd, fcntl.F_GETFD)
                    fcntl.fcntl(
                        handle.lock_fd,
                        fcntl.F_SETFD,
                        flags & ~fcntl.FD_CLOEXEC,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

        handle = self.make_campaign()
        original = formal_closure._verify_generation_closure_under_lock

        def drift_after_read(*args: object, **kwargs: object) -> object:
            result = original(*args, **kwargs)
            os.fchmod(handle.root_fd, 0o755)
            return result

        with patch.object(
            formal_closure,
            "_verify_generation_closure_under_lock",
            side_effect=drift_after_read,
        ):
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b.verify_generation_closure(
                    handle,
                    GENERATION,
                    self.manifest.digest,
                )

    def test_verifier_waits_for_shared_process_mutex(self) -> None:
        handle = self.make_campaign()
        started = threading.Event()
        returned = threading.Event()
        errors: list[BaseException] = []

        def verify() -> None:
            started.set()
            try:
                verifier_b.verify_generation_closure(
                    handle,
                    GENERATION,
                    self.manifest.digest,
                )
            except BaseException as error:
                errors.append(error)
            finally:
                returned.set()

        handle.process_mutex.acquire()
        try:
            worker = threading.Thread(target=verify)
            worker.start()
            self.assertTrue(started.wait(2))
            self.assertFalse(returned.wait(0.1))
        finally:
            handle.process_mutex.release()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
