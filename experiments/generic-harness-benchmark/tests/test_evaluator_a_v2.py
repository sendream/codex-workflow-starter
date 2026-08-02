from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration import (  # noqa: E402
    evidence,
    evaluator_a,
    host_broker,
    predicates,
    rpc,
    sandbox,
    snapshot,
)
from calibration import v2_authorities  # noqa: E402
from calibration.runtime_closure import validate_runtime_closure  # noqa: E402
from calibration.schema_validation import validate_schema  # noqa: E402


TASK_IDS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
REQUIRED_GENERATION_GATE_IDS = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
SOURCE_AUTHORITY_KINDS = (
    ("task_public_spec", "public-specs"),
    ("arm_treatment", "arm-treatments"),
    ("independent_oracle", "independent-oracles"),
)
CRITICAL_TASK_IDS = ("K-O04", "K-C02", "K-C03", "K-C04")
CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")


def canonical_digest(value: object) -> str:
    raw = (
        json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def identity_value(identity: host_broker.CaseIdentity) -> dict[str, str]:
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def wire_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def file_digest(path: Path) -> str:
    return wire_digest(path.read_bytes())


def full_leaf_digest(
    *,
    identity: host_broker.CaseIdentity,
    leaf_kind: str,
    role: str,
    media_type: str,
    payload: object,
) -> str:
    return canonical_digest(
        {
            "identity": identity_value(identity),
            "leaf_kind": leaf_kind,
            "media_type": media_type,
            "payload": payload,
            "role": role,
        }
    )


def source_aggregate(directory: str) -> dict[str, object]:
    entries = []
    for path in sorted((ROOT / "calibration/v2" / directory).glob("*.json")):
        content = json.loads(path.read_text(encoding="utf-8"))
        entries.append(
            {
                "relative_path": path.name,
                "content_digest": canonical_digest(content),
                "content": content,
            }
        )
    return {"aggregate_version": 1, "entries": entries}


def policy_source_authorities() -> dict[str, object]:
    runtime = json.loads(
        (ROOT / "calibration/v2/sandbox-runtime-closure.yaml").read_text(
            encoding="utf-8"
        )
    )
    return {
        kind: source_aggregate(directory)
        for kind, directory in SOURCE_AUTHORITY_KINDS
    } | {
        "sandbox_contract": {
            "aggregate_version": 1,
            "entries": [
                {
                    "relative_path": "sandbox-runtime-closure.yaml",
                    "content_digest": canonical_digest(runtime),
                    "content": runtime,
                }
            ],
        }
    }


def source_aggregate_digest(aggregate: dict[str, object]) -> str:
    return canonical_digest(
        {
            "aggregate_version": aggregate["aggregate_version"],
            "entries": [
                {
                    "relative_path": row["relative_path"],
                    "content_digest": row["content_digest"],
                }
                for row in aggregate["entries"]
            ],
        }
    )


def source_entry(
    sources: dict[str, object],
    kind: str,
    task_id: str,
) -> dict[str, object]:
    return next(
        row
        for row in sources[kind]["entries"]
        if row["relative_path"] == f"{task_id}.json"
    )


def campaign_descriptor_digest(
    *,
    sources: dict[str, object],
    cohort: str,
    task_id: str,
    case_id: str,
    arm: str,
) -> str:
    treatment = source_entry(
        sources,
        "arm_treatment",
        task_id,
    )["content"]["arms"][arm]
    return canonical_digest(
        {
            "descriptor_version": 1,
            "cohort": cohort,
            "task_id": task_id,
            "case_id": case_id,
            "arm": arm,
            "public_spec_content_digest": source_entry(
                sources,
                "task_public_spec",
                task_id,
            )["content_digest"],
            "arm_treatment_content_digest": source_entry(
                sources,
                "arm_treatment",
                task_id,
            )["content_digest"],
            "treatment_bundle_digest": treatment[
                "treatment_bundle_digest"
            ],
            "independent_oracle_content_digest": source_entry(
                sources,
                "independent_oracle",
                task_id,
            )["content_digest"],
            "sandbox_contract_digest": source_aggregate_digest(
                sources["sandbox_contract"]
            ),
        }
    )


def mutation_catalog() -> dict[str, object]:
    rows = []
    categories = ("isolation", "self_proof", "construct_validity")
    for index in range(50):
        category = categories[index % len(categories)]
        rows.append(
            {
                "mutation_id": f"task8-mutation-{index + 1:02d}",
                "category": category,
                "target_role": "sandbox_runtime",
                "expected_rejection_code": "synthetic_rejection",
            }
        )
    return {
        "schema_version": 2,
        "suite_generation": "ghb-calibration-v2-g9",
        "mutations": rows,
    }


def mutation_descriptor_digest(mutation_id: str) -> str:
    return canonical_digest(
        {
            "mutation_id": mutation_id,
            "ordered_vector_ids": [mutation_id],
        }
    )


class EvaluatorAV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(
            ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
        )
        cls.snapshot_root = tempfile.TemporaryDirectory()
        cls.snapshot_sequence = 0
        cls.rpc_capture = None
        cls.broker_zero_capture = None
        cls.broker_call_capture = None

    @classmethod
    def tearDownClass(cls) -> None:
        cls.snapshot_root.cleanup()

    def setUp(self) -> None:
        self.rpc_request = sandbox.CaseRequest(operation="counter")
        self.rpc_identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2-g9",
            run_id="task-7-run",
            case_id="rpc-counter",
            channel_mode="rpc",
        )
        request_value = {
            "operation": self.rpc_request.operation,
            "payload": dict(self.rpc_request.payload),
            "stateful_case_sequence": self.rpc_request.stateful_case_sequence,
        }
        self.rpc_fact = v2_authorities.build_materialized_input_fact(
            case_id=self.rpc_identity.case_id,
            channel_mode="rpc",
            public_spec_digest=canonical_digest({"authority": "public"}),
            treatment_bundle_digest=canonical_digest(
                {"authority": "treatment"}
            ),
            files=(),
            rpc_request_digest=canonical_digest(request_value),
            setup_layout_digest=canonical_digest([]),
        )
        self.rpc_case = sandbox.RpcCase(
            identity=self.rpc_identity,
            request=self.rpc_request,
            materialized_input_fact=self.rpc_fact,
        )
        self.rpc_capture = None

    def capture_live_case(
        self,
        case: sandbox.RpcCase | sandbox.WorkspaceBrokerCase,
    ) -> tuple[
        sandbox.SandboxSession,
        sandbox.SandboxExecution,
        evidence.PendingSnapshotCapture,
    ]:
        type(self).snapshot_sequence += 1
        destination = (
            Path(type(self).snapshot_root.name)
            / f"snapshot-{type(self).snapshot_sequence:04d}"
        )
        session = sandbox.fresh_case(case, type(self).closure)
        with session:
            execution = session.run()
            self.assertIsNone(execution.failure, execution.failure)
            pending = evidence.capture_pending_workspace_snapshot(
                session=session,
                case=case,
                execution=execution,
                destination=destination,
                limits=snapshot.SnapshotLimits(),
            )
        self.assertTrue(session.closed_clean)
        return session, execution, pending

    def trusted_rpc_capture(
        self,
    ) -> tuple[
        sandbox.SandboxSession,
        sandbox.SandboxExecution,
        evidence.PendingSnapshotCapture,
    ]:
        cached = self.rpc_capture
        if cached is None:
            cached = self.capture_live_case(self.rpc_case)
            self.rpc_capture = cached
        return cached

    def snapshot_fact(self) -> snapshot.SnapshotFact:
        return snapshot.SnapshotFact(
            destination="workspace-snapshot",
            tree_digest=canonical_digest({"tree": "clean"}),
            file_count=1,
            directory_count=1,
            total_bytes=12,
            source_device=7,
        )

    def rpc_bundle(
        self,
        *additional: evidence.ObservationalLeaf,
    ) -> evidence.GateScopedLeafBundle:
        session, execution, pending = self.trusted_rpc_capture()
        return evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=self.rpc_case,
            execution=execution,
            pending_snapshot=pending,
            additional_leaves=additional,
        )

    def oracle_leaf(
        self,
        *,
        role: str = "oracle-source-comparison",
        payload: object | None = None,
    ) -> evidence.ObservationalLeaf:
        return evidence.build_observational_leaf(
            identity=self.rpc_identity,
            leaf_kind="oracle_literal",
            role=role,
            media_type="application/vnd.ghb.oracle-literal+json",
            payload=(
                payload
                if payload is not None
                else {
                    "predicate_context": {
                        "sources": {
                            "actual": canonical_digest({"value": 1}),
                            "expected": canonical_digest({"value": 1}),
                        }
                    }
                }
            ),
        )

    def policy(
        self,
        selectors: list[dict[str, str]],
        *,
        claim_type: str = "trajectory_complete_for_attribution",
        expected_boolean: bool = True,
    ) -> dict[str, object]:
        sources = policy_source_authorities()
        generated_slots = [
            {
                "slot_id": f"generated-{task_id}-{arm}",
                "cohort": "generated_episode",
                "task_id": task_id,
                "arm": arm,
                "primary_attempt": 1,
                "trial_descriptor_digest": campaign_descriptor_digest(
                    sources=sources,
                    cohort="generated_episode",
                    task_id=task_id,
                    case_id=(
                        f"{task_id}-positive"
                        if task_id in CRITICAL_TASK_IDS
                        else f"{task_id}-reference"
                    ),
                    arm=arm,
                ),
                "required_gate_ids": ["gate-source-comparison"],
            }
            for task_id in TASK_IDS
            for arm in ARMS
        ]
        adversarial_slots = [
            {
                "slot_id": (
                    f"adversarial-{task_id}-{case_kind}-{arm}"
                ),
                "cohort": "critical_adversarial",
                "task_id": task_id,
                "arm": arm,
                "primary_attempt": 1,
                "trial_descriptor_digest": campaign_descriptor_digest(
                    sources=sources,
                    cohort="critical_adversarial",
                    task_id=task_id,
                    case_id=f"{task_id}-{case_kind}",
                    arm=arm,
                ),
                "required_gate_ids": ["gate-source-comparison"],
            }
            for task_id in CRITICAL_TASK_IDS
            for case_kind in CASE_KINDS
            for arm in ("known_good", "known_bad")
        ]
        task_by_category = {
            "isolation": "K-C04",
            "self_proof": "K-C03",
            "construct_validity": "K-O04",
        }
        mutation_slots = [
            {
                "slot_id": f"mutation-{row['mutation_id']}",
                "cohort": "critical_mutation",
                "task_id": task_by_category[row["category"]],
                "arm": "known_bad",
                "primary_attempt": 1,
                "trial_descriptor_digest": mutation_descriptor_digest(
                    row["mutation_id"]
                ),
                "required_gate_ids": [],
            }
            for row in mutation_catalog()["mutations"]
        ]
        return {
            "schema_version": 2,
            "suite_generation": "ghb-calibration-v2-g9",
            "campaign_requirements": {
                "profile_id": "phase1a-hardening-v2",
                "max_replacements_per_generation": 1,
                "required_generation_gate_ids": list(
                    REQUIRED_GENERATION_GATE_IDS
                ),
                "logical_slots": [
                    *generated_slots,
                    *adversarial_slots,
                    *mutation_slots,
                ],
                "source_authorities": sources,
            },
            "gates": [
                {
                    "gate_id": "gate-source-comparison",
                    "claim_id": "claim-source-comparison",
                    "claim_type": claim_type,
                    "predicate_id": "source_digest_equal",
                    "predicate_expression": {
                        "predicate_id": "source_digest_equal",
                        "source_key": "actual",
                        "target_key": "expected",
                    },
                    "expected_boolean": expected_boolean,
                    "ordered_leaf_selectors": selectors,
                }
            ],
        }

    def test_policy_source_authorities_are_ordered_complete_and_bound(
        self,
    ) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        try:
            self.evaluate(bundle, policy)
        except evaluator_a.EvaluatorAContractError as error:
            self.fail(f"valid source Authorities were rejected: {error}")

        invalid: dict[str, dict[str, object]] = {}
        top_level = copy.deepcopy(policy)
        top_level["source_authorities"] = top_level[
            "campaign_requirements"
        ]["source_authorities"]
        invalid["top_level_source_authority"] = top_level
        missing = copy.deepcopy(policy)
        missing["campaign_requirements"]["source_authorities"].pop(
            "independent_oracle"
        )
        invalid["missing_source"] = missing
        duplicate = copy.deepcopy(policy)
        duplicate["campaign_requirements"]["source_authorities"][
            "task_public_spec"
        ]["entries"].append(
            copy.deepcopy(
                duplicate["campaign_requirements"]["source_authorities"][
                    "task_public_spec"
                ]["entries"][0]
            )
        )
        invalid["duplicate_entry"] = duplicate
        reordered = copy.deepcopy(policy)
        reordered["campaign_requirements"]["source_authorities"][
            "arm_treatment"
        ]["entries"].reverse()
        invalid["reordered_entries"] = reordered
        digest_drift = copy.deepcopy(policy)
        digest_drift["campaign_requirements"]["source_authorities"][
            "independent_oracle"
        ]["entries"][0]["content_digest"] = canonical_digest(
            {"drift": True}
        )
        invalid["content_digest_drift"] = digest_drift

        for mutation, changed in invalid.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    evaluator_a.EvaluatorAContractError
                ):
                    self.evaluate(bundle, changed)

    def test_policy_requires_exact_global_122_slot_order(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy(
            [self.selector(leaf) for leaf in bundle.leaves]
        )
        self.evaluate(bundle, policy)
        slots = policy["campaign_requirements"]["logical_slots"]
        self.assertEqual(len(slots), 122)

        changed = copy.deepcopy(policy)
        reordered = changed["campaign_requirements"]["logical_slots"]
        reordered.insert(0, reordered.pop(72))
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(bundle, changed)

    def test_evaluator_serializes_complete_candidate_result(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        result = self.evaluate(bundle, policy)
        inputs = self.authority_inputs(policy)
        trial_descriptor_digest = canonical_digest(
            {"trial": "generated-K-O04-known_good"}
        )
        authority_tree_digest = canonical_digest(
            {
                artifact.role: artifact.digest
                for artifact in inputs
            }
        )
        candidate = evaluator_a.serialize_candidate_results(
            results=(result,),
            run_id="task-7-run",
            slot_id="generated-K-O04-known_good",
            trial_descriptor_digest=trial_descriptor_digest,
            suite_manifest_digest=canonical_digest({"suite": "v2"}),
            instrument_policy_digest=canonical_digest(policy),
            authority_tree_digest=authority_tree_digest,
            authority_input_digests={
                artifact.role: artifact.digest for artifact in inputs
            },
        )
        self.assertEqual(
            set(candidate),
            {
                "record_type",
                "run_id",
                "slot_id",
                "trial_descriptor_digest",
                "suite_manifest_digest",
                "instrument_policy_digest",
                "authority_tree_digest",
                "authority_input_digests",
                "results",
                "evaluator_a_implementation_digest",
                "object_digest",
            },
        )
        self.assertEqual(
            candidate["results"][0]["gate_results"][0][
                "actual_boolean"
            ],
            True,
        )
        gate = candidate["results"][0]["gate_results"][0]
        self.assertEqual(
            gate["predicate_expression"],
            policy["gates"][0]["predicate_expression"],
        )
        self.assertEqual(
            gate["predicate_expression_digest"],
            canonical_digest(gate["predicate_expression"]),
        )
        body = {
            key: value
            for key, value in candidate.items()
            if key != "object_digest"
        }
        self.assertEqual(candidate["object_digest"], canonical_digest(body))

    def test_graph_gate_requires_explicit_steps_and_links(self) -> None:
        for missing in ("steps", "links"):
            with self.subTest(missing=missing):
                graph = {
                    "steps": [
                        {
                            "actor_id": "candidate",
                            "actor_local_sequence": 1,
                            "actor_role": "task_agent",
                            "execution_status": "completed",
                            "parent_span_id": None,
                            "span_id": "span-1",
                            "state_effect": "none",
                            "step_id": "step-1",
                            "step_role": "observe",
                            "tool_or_component_ref": "oracle-fact",
                            "trace_id": "trace-1",
                        }
                    ],
                    "links": [],
                }
                graph.pop(missing)
                bundle = self.rpc_bundle(
                    self.oracle_leaf(
                        payload={"predicate_context": graph}
                    )
                )
                policy = self.policy(
                    [self.selector(leaf) for leaf in bundle.leaves]
                )
                gate = policy["gates"][0]
                gate["predicate_id"] = "step_exists"
                gate["predicate_expression"] = {
                    "predicate_id": "step_exists",
                    "selector": {
                        "tool_or_component_ref": "oracle-fact"
                    },
                }
                result = self.evaluate(bundle, policy)
                self.assertEqual(
                    result.gate_results[0].status,
                    "invalid",
                )

    def test_policy_requires_exact_campaign_requirements(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        try:
            result = self.evaluate(bundle, policy)
        except evaluator_a.EvaluatorAContractError as error:
            self.fail(f"valid Campaign Policy was rejected: {error}")
        self.assertEqual(result.gate_results[0].status, "pass")

        invalid: dict[str, dict[str, object]] = {}
        missing = copy.deepcopy(policy)
        missing.pop("campaign_requirements")
        invalid["missing_campaign_requirements"] = missing
        extra = copy.deepcopy(policy)
        extra["unexpected"] = True
        invalid["unknown_top_level"] = extra
        wrong_profile = copy.deepcopy(policy)
        wrong_profile["campaign_requirements"]["profile_id"] = "other"
        invalid["wrong_profile"] = wrong_profile
        missing_replacement_limit = copy.deepcopy(policy)
        missing_replacement_limit["campaign_requirements"].pop(
            "max_replacements_per_generation"
        )
        invalid["missing_replacement_limit"] = missing_replacement_limit
        for name, value in (("wrong_replacement_limit", 2), ("bool_limit", True)):
            changed = copy.deepcopy(policy)
            changed["campaign_requirements"][
                "max_replacements_per_generation"
            ] = value
            invalid[name] = changed
        reordered = copy.deepcopy(policy)
        reordered["campaign_requirements"][
            "required_generation_gate_ids"
        ].reverse()
        invalid["reordered_generation_gates"] = reordered
        future_run = copy.deepcopy(policy)
        future_run["campaign_requirements"]["logical_slots"][0][
            "run_id"
        ] = "future-run"
        invalid["future_run_id"] = future_run
        uncovered = copy.deepcopy(policy)
        for slot in uncovered["campaign_requirements"]["logical_slots"]:
            slot["required_gate_ids"] = []
        invalid["uncovered_business_gate"] = uncovered
        redefined_generation_gate = copy.deepcopy(policy)
        redefined_generation_gate["gates"][0]["gate_id"] = (
            REQUIRED_GENERATION_GATE_IDS[0]
        )
        invalid["generation_gate_redefined_as_business_gate"] = (
            redefined_generation_gate
        )

        for mutation, changed in invalid.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    evaluator_a.EvaluatorAContractError
                ):
                    self.evaluate(bundle, changed)

    @staticmethod
    def selector(leaf: evidence.ObservationalLeaf) -> dict[str, str]:
        return {
            "leaf_kind": leaf.leaf_kind,
            "media_type": leaf.media_type,
            "role": leaf.role,
        }

    def authority_inputs(
        self,
        policy: dict[str, object],
        *,
        predicate_registry: dict[str, object] | None = None,
    ) -> tuple[evaluator_a.AuthorityArtifact, ...]:
        values = {
            "suite_manifest": {"generation": "ghb-calibration-v2-g9"},
            "instrument_policy": policy,
            "schema_family": {"schemas": 4},
            "predicate_registry": (
                predicate_registry or self.predicate_registry()
            ),
            "trial_crosswalk": {"crosswalk": "v2"},
            "generation_revocation_registry": {"revoked": []},
            "runtime_closure": {"runtime": "frozen"},
            "critical_mutation_catalog": mutation_catalog(),
        }
        return tuple(
            evaluator_a.build_authority_artifact(role, values[role])
            for role in sorted(values)
        )

    def test_mutation_catalog_requires_integer_schema_version(self) -> None:
        catalog = mutation_catalog()
        catalog["schema_version"] = 2.0
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            evaluator_a._validate_mutation_catalog(catalog)

    def predicate_registry(self) -> dict[str, object]:
        bindings = predicates.registry_bindings()
        return {
            "schema_version": 2,
            "suite_generation": "ghb-calibration-v2-g9",
            "predicates": [
                {
                    "predicate_id": predicate_id,
                    "input_types": [
                        "predicate_expression",
                        "predicate_context",
                    ],
                    "output_type": "boolean",
                    "implementation_digest": bindings[predicate_id][
                        "implementation_digest"
                    ],
                    "test_vector_digest": bindings[predicate_id][
                        "test_vector_digest"
                    ],
                }
                for predicate_id in predicates.PREDICATE_IDS
            ],
        }

    def evaluate(
        self,
        bundle: evidence.GateScopedLeafBundle,
        policy: dict[str, object],
        *,
        request: dict[str, object] | None = None,
        predicate_registry: dict[str, object] | None = None,
    ) -> evaluator_a.EvaluatorAResult:
        return evaluator_a.evaluate_policy(
            bundle=bundle,
            authority_inputs=self.authority_inputs(
                policy,
                predicate_registry=predicate_registry,
            ),
            gate_request=request or {"gate_id": "gate-source-comparison"},
        )

    def test_leaf_and_authority_type_boundaries_are_closed(self) -> None:
        self.assertEqual(
            evidence.OBSERVATIONAL_LEAF_KINDS,
            frozenset(
                {
                    "process_exit_fact",
                    "host_captured_bytes",
                    "safe_workspace_snapshot",
                    "oracle_literal",
                    "mutation_input",
                    "verifier_execution_fact",
                }
            ),
        )
        self.assertEqual(
            evaluator_a.AUTHORITY_INPUT_ROLES,
            frozenset(
                {
                    "suite_manifest",
                    "instrument_policy",
                    "schema_family",
                    "predicate_registry",
                    "trial_crosswalk",
                    "generation_revocation_registry",
                    "runtime_closure",
                    "critical_mutation_catalog",
                }
            ),
        )
        for forbidden in (
            "i2_review_record",
            "eligible",
            "killed",
            "status",
            "bundle_validity",
            "summary",
            "task_count",
            "instrument-pass",
            "runner_prose",
        ):
            with self.subTest(forbidden=forbidden):
                with self.assertRaises(evaluator_a.EvaluatorAContractError):
                    evaluator_a.build_authority_artifact(
                        forbidden,
                        {"value": True},
                    )

    def test_v2_trial_schema_matches_runtime_leaf_whitelist(self) -> None:
        schema = json.loads(
            (
                ROOT / "schemas/v2/trial-evidence.schema.json"
            ).read_text(encoding="utf-8")
        )
        leaf_schema = {
            "$defs": schema["$defs"],
            "$ref": "#/$defs/observationalLeaf",
        }
        for leaf_kind in evidence.OBSERVATIONAL_LEAF_KINDS:
            with self.subTest(runtime_leaf_kind=leaf_kind):
                self.assertEqual(
                    validate_schema(
                        {
                            "leaf_kind": leaf_kind,
                            "leaf_digest": canonical_digest(leaf_kind),
                        },
                        leaf_schema,
                    ),
                    (),
                )
        for obsolete_leaf_kind in (
            "oracle_observation",
            "host_broker_event",
        ):
            with self.subTest(obsolete_leaf_kind=obsolete_leaf_kind):
                self.assertIn(
                    "enum",
                    {
                        issue.code
                        for issue in validate_schema(
                            {
                                "leaf_kind": obsolete_leaf_kind,
                                "leaf_digest": canonical_digest(
                                    obsolete_leaf_kind
                                ),
                            },
                            leaf_schema,
                        )
                    },
                )

    def test_pending_snapshot_requires_live_exact_issued_execution(self) -> None:
        closure = validate_runtime_closure(
            ROOT / "calibration/v2/sandbox-runtime-closure.yaml"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            inactive = sandbox.SandboxSession(
                self.rpc_case,
                closure,
                None,
            )
            _, foreign_execution, _ = self.trusted_rpc_capture()
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.capture_pending_workspace_snapshot(
                    session=inactive,
                    case=self.rpc_case,
                    execution=foreign_execution,
                    destination=root / "inactive",
                    limits=snapshot.SnapshotLimits(),
                )

            session = sandbox.fresh_case(self.rpc_case, closure)
            with session:
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=session,
                        case=self.rpc_case,
                        execution=foreign_execution,
                        destination=root / "before-run",
                        limits=snapshot.SnapshotLimits(),
                    )
                execution = session.run()
                self.assertIsNone(execution.failure, execution.failure)
                equal_but_foreign_case = sandbox.RpcCase(
                    identity=self.rpc_case.identity,
                    request=self.rpc_case.request,
                    materialized_input_fact=(
                        self.rpc_case.materialized_input_fact
                    ),
                )
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=session,
                        case=equal_but_foreign_case,
                        execution=execution,
                        destination=root / "foreign-case",
                        limits=snapshot.SnapshotLimits(),
                    )
                clones = (
                    copy.copy(execution),
                    replace(execution),
                    sandbox.SandboxExecution(
                        result=execution.result,
                        namespace_id=execution.namespace_id,
                        failure=execution.failure,
                        stdout=execution.stdout,
                        stderr=execution.stderr,
                        resource_readback=execution.resource_readback,
                        residual_processes=execution.residual_processes,
                        channel_mode=execution.channel_mode,
                        broker_transport_fact=(
                            execution.broker_transport_fact
                        ),
                        broker_events=execution.broker_events,
                        case_identity=execution.case_identity,
                        accepted_materialized_input_digest=(
                            execution.accepted_materialized_input_digest
                        ),
                    ),
                    replace(
                        execution,
                        namespace_id="foreign-namespace",
                    ),
                )
                for index, cloned in enumerate(clones):
                    with (
                        self.subTest(clone=index),
                        self.assertRaises(evidence.GateEvidenceError),
                    ):
                        evidence.capture_pending_workspace_snapshot(
                            session=session,
                            case=self.rpc_case,
                            execution=cloned,
                            destination=root / f"clone-{index}",
                            limits=snapshot.SnapshotLimits(),
                        )
                pending = evidence.capture_pending_workspace_snapshot(
                    session=session,
                    case=self.rpc_case,
                    execution=execution,
                    destination=root / "trusted-snapshot",
                    limits=snapshot.SnapshotLimits(),
                )
                self.assertIsInstance(
                    pending,
                    evidence.PendingSnapshotCapture,
                )
                self.assertNotIsInstance(
                    pending,
                    evidence.ObservationalLeaf,
                )
                with self.assertRaises(TypeError):
                    json.dumps(pending)
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=session,
                        case=self.rpc_case,
                        execution=execution,
                        destination=root / "second-issue",
                        limits=snapshot.SnapshotLimits(),
                    )
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.build_gate_scoped_leaf_bundle(
                        session=session,
                        case=self.rpc_case,
                        execution=execution,
                        pending_snapshot=pending,
                    )

            self.assertTrue(session.closed_clean)
            first = evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=execution,
                pending_snapshot=pending,
            )
            second = evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=execution,
                pending_snapshot=pending,
            )
            self.assertEqual(
                tuple(leaf.digest for leaf in first.leaves),
                tuple(leaf.digest for leaf in second.leaves),
            )
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.capture_pending_workspace_snapshot(
                    session=session,
                    case=self.rpc_case,
                    execution=execution,
                    destination=root / "after-close",
                    limits=snapshot.SnapshotLimits(),
                )
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.build_gate_scoped_leaf_bundle(
                    session=session,
                    case=self.rpc_case,
                    execution=execution,
                    pending_snapshot=self.snapshot_fact(),
                )

    def test_execution_mutation_dirty_forgery_and_cross_session_fail_closed(
        self,
    ) -> None:
        closure = type(self).closure
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dirty_case = sandbox.RpcCase(
                identity=host_broker.build_case_identity(
                    generation="ghb-calibration-v2-g9",
                    run_id="task-7-dirty",
                    case_id="rpc-broker-shaped-response",
                    channel_mode="rpc",
                ),
                request=sandbox.CaseRequest(
                    operation="broker_shaped_response"
                ),
                materialized_input_fact=v2_authorities.build_materialized_input_fact(
                    case_id="rpc-broker-shaped-response",
                    channel_mode="rpc",
                    public_spec_digest=canonical_digest(
                        {"authority": "public"}
                    ),
                    treatment_bundle_digest=canonical_digest(
                        {"authority": "treatment"}
                    ),
                    files=(),
                    rpc_request_digest=canonical_digest(
                        {
                            "operation": "broker_shaped_response",
                            "payload": {},
                            "stateful_case_sequence": False,
                        }
                    ),
                    setup_layout_digest=canonical_digest([]),
                ),
            )
            with sandbox.fresh_case(dirty_case, closure) as dirty_session:
                dirty = dirty_session.run()
                self.assertIsNotNone(dirty.failure)
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=dirty_session,
                        case=dirty_case,
                        execution=dirty,
                        destination=root / "dirty",
                        limits=snapshot.SnapshotLimits(),
                    )
                forged_clean = replace(dirty, failure=None)
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=dirty_session,
                        case=dirty_case,
                        execution=forged_clean,
                        destination=root / "forged-clean",
                        limits=snapshot.SnapshotLimits(),
                    )

            first_session = sandbox.fresh_case(self.rpc_case, closure)
            first_session.__enter__()
            first_execution = first_session.run()
            object.__setattr__(
                first_execution,
                "result",
                {"counter": 999},
            )
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.capture_pending_workspace_snapshot(
                    session=first_session,
                    case=self.rpc_case,
                    execution=first_execution,
                    destination=root / "mutated-exact",
                    limits=snapshot.SnapshotLimits(),
                )
            with self.assertRaises(sandbox.SandboxLifecycleError):
                first_session.__exit__(None, None, None)

            second_session = sandbox.fresh_case(self.rpc_case, closure)
            with second_session:
                second_execution = second_session.run()
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.capture_pending_workspace_snapshot(
                        session=second_session,
                        case=self.rpc_case,
                        execution=first_execution,
                        destination=root / "cross-session",
                        limits=snapshot.SnapshotLimits(),
                    )
                second_pending = (
                    evidence.capture_pending_workspace_snapshot(
                        session=second_session,
                        case=self.rpc_case,
                        execution=second_execution,
                        destination=root / "second-session",
                        limits=snapshot.SnapshotLimits(),
                    )
                )
            with self.assertRaises(evidence.GateEvidenceError):
                evidence.build_gate_scoped_leaf_bundle(
                    session=first_session,
                    case=self.rpc_case,
                    execution=second_execution,
                    pending_snapshot=second_pending,
                )

    def test_pending_swap_and_close_fact_drift_fail_closed(self) -> None:
        first_session, first_execution, first_pending = (
            self.capture_live_case(self.rpc_case)
        )
        second_session, second_execution, second_pending = (
            self.capture_live_case(self.rpc_case)
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=first_session,
                case=self.rpc_case,
                execution=first_execution,
                pending_snapshot=second_pending,
            )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=second_session,
                case=self.rpc_case,
                execution=second_execution,
                pending_snapshot=first_pending,
            )

        for field, value in (
            ("closed_clean", False),
            ("object_digest", canonical_digest("close-fact-drift")),
        ):
            with self.subTest(field=field):
                session, execution, pending = self.capture_live_case(
                    self.rpc_case
                )
                fact = session.close_fact
                self.assertIsNotNone(fact)
                object.__setattr__(fact, field, value)
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.build_gate_scoped_leaf_bundle(
                        session=session,
                        case=self.rpc_case,
                        execution=execution,
                        pending_snapshot=pending,
                    )

        session, execution, pending = self.capture_live_case(self.rpc_case)
        object.__setattr__(
            pending,
            "_namespace_id",
            "pending-seal-drift",
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=execution,
                pending_snapshot=pending,
            )

        for field, value in (
            ("stdout", b"changed-after-issuance"),
            ("stderr", b"changed-after-issuance"),
            (
                "resource_readback",
                {"CandidateReturnCode": 7},
            ),
        ):
            with self.subTest(execution_seal_field=field):
                session, execution, pending = self.capture_live_case(
                    self.rpc_case
                )
                object.__setattr__(execution, field, value)
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.build_gate_scoped_leaf_bundle(
                        session=session,
                        case=self.rpc_case,
                        execution=execution,
                        pending_snapshot=pending,
                    )

    def test_generic_and_additional_leaves_cannot_impersonate_host_facts(
        self,
    ) -> None:
        for leaf_kind in (
            "process_exit_fact",
            "host_captured_bytes",
            "safe_workspace_snapshot",
        ):
            with self.subTest(host_leaf_kind=leaf_kind):
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.build_observational_leaf(
                        identity=self.rpc_identity,
                        leaf_kind=leaf_kind,
                        role="forged-host-fact",
                        media_type="application/vnd.ghb.oracle-literal+json",
                        payload={"value": 1},
                    )

        for reserved_role, reserved_media in (
            (
                "process-exit-fact",
                "application/vnd.ghb.process-exit+json",
            ),
            (
                "materialized-episode-input",
                "application/vnd.ghb.materialized-episode-input+json",
            ),
            (
                "workspace-snapshot",
                "application/vnd.ghb.workspace-snapshot+json",
            ),
            (
                "broker-transport-fact",
                "application/vnd.ghb.broker-transport+json",
            ),
            (
                "broker-event-0001-allowed",
                "application/vnd.ghb.broker-event+json",
            ),
        ):
            with self.subTest(reserved_role=reserved_role):
                with self.assertRaises(evidence.GateEvidenceError):
                    forged = evidence.build_observational_leaf(
                        identity=self.rpc_identity,
                        leaf_kind="oracle_literal",
                        role=reserved_role,
                        media_type=reserved_media,
                        payload={"value": 1},
                    )
                    self.rpc_bundle(forged)

    def test_leaf_digest_covers_full_artifact_and_tampering_fails_closed(
        self,
    ) -> None:
        original = self.oracle_leaf()
        self.assertEqual(
            original.digest,
            full_leaf_digest(
                identity=self.rpc_identity,
                leaf_kind=original.leaf_kind,
                role=original.role,
                media_type=original.media_type,
                payload=original.payload,
            ),
        )

        tampered_values = (
            ("leaf_kind", "mutation_input"),
            ("role", "oracle-other-role"),
            ("role", "status"),
            ("media_type", "application/vnd.ghb.mutation-input+json"),
            ("media_type", ""),
        )
        for field, value in tampered_values:
            with self.subTest(field=field, value=value):
                tampered = copy.copy(original)
                object.__setattr__(tampered, field, value)
                with self.assertRaises(evidence.GateEvidenceError):
                    self.rpc_bundle(tampered)

        payload_tampered = copy.copy(original)
        object.__setattr__(
            payload_tampered,
            "payload_bytes",
            (
                json.dumps(
                    {"different": True},
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8"),
        )
        with self.assertRaises(evidence.GateEvidenceError):
            self.rpc_bundle(payload_tampered)

        digest_tampered = copy.copy(original)
        object.__setattr__(
            digest_tampered,
            "digest",
            canonical_digest("tampered"),
        )
        with self.assertRaises(evidence.GateEvidenceError):
            self.rpc_bundle(digest_tampered)

    def test_bundle_recomputes_leaf_digests_and_binds_case_input(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        self.assertNotIn(
            "candidate-stdout",
            {leaf.role for leaf in bundle.leaves},
        )
        self.assertNotIn(
            "candidate-stderr",
            {leaf.role for leaf in bundle.leaves},
        )
        materialized = next(
            leaf
            for leaf in bundle.leaves
            if leaf.role == "materialized-episode-input"
        )
        self.assertEqual(
            materialized.digest,
            full_leaf_digest(
                identity=self.rpc_identity,
                leaf_kind=materialized.leaf_kind,
                role=materialized.role,
                media_type=materialized.media_type,
                payload=materialized.payload,
            ),
        )
        object.__setattr__(materialized, "digest", canonical_digest("tampered"))

        with self.assertRaises(evidence.GateEvidenceError):
            self.evaluate(
                bundle,
                self.policy([self.selector(leaf) for leaf in bundle.leaves]),
            )

        session, execution, pending = self.trusted_rpc_capture()
        forged = replace(
            execution,
            accepted_materialized_input_digest=(
                canonical_digest({"different": "input"})
            ),
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=forged,
                pending_snapshot=pending,
            )

    def test_pending_capture_is_not_a_leaf_or_evaluator_input(self) -> None:
        session, execution, pending = self.trusted_rpc_capture()
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=execution,
                pending_snapshot=None,
            )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=execution,
                pending_snapshot=pending,
                additional_leaves=(pending,),  # type: ignore[arg-type]
            )
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            evaluator_a.evaluate_policy(
                bundle=pending,  # type: ignore[arg-type]
                authority_inputs=(),
                gate_request={"gate_id": "gate-source-comparison"},
            )

    def test_bundle_rejects_cross_case_identity_hidden_in_core_payload(
        self,
    ) -> None:
        bundle = self.rpc_bundle()
        original = bundle.leaves[0]
        payload = dict(original.payload)
        payload["identity"] = {
            **identity_value(self.rpc_identity),
            "case_id": "rpc-other",
        }
        cross_case = copy.copy(original)
        object.__setattr__(
            cross_case,
            "payload_bytes",
            (
                json.dumps(
                    payload,
                    allow_nan=False,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8"),
        )
        object.__setattr__(
            cross_case,
            "digest",
            full_leaf_digest(
                identity=self.rpc_identity,
                leaf_kind=cross_case.leaf_kind,
                role=cross_case.role,
                media_type=cross_case.media_type,
                payload=payload,
            ),
        )
        forged = evidence.GateScopedLeafBundle(
            identity=bundle.identity,
            channel_mode=bundle.channel_mode,
            materialized_input_digest=bundle.materialized_input_digest,
            leaves=(cross_case, *bundle.leaves[1:]),
        )

        with self.assertRaises(evidence.GateEvidenceError):
            evidence.validate_gate_scoped_leaf_bundle(forged)

    def broker_case_and_execution(
        self,
    ) -> tuple[
        sandbox.SandboxSession,
        sandbox.WorkspaceBrokerCase,
        sandbox.SandboxExecution,
        evidence.PendingSnapshotCapture,
    ]:
        cached = type(self).broker_zero_capture
        if cached is not None:
            return cached
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        for setup_file in inputs.setup_files:
            self.addCleanup(os.close, setup_file.source_fd)
        policy = host_broker.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2-g9",
            run_id="task-7-broker",
            case_id="K-C02-positive",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        session, execution, pending = self.capture_live_case(case)
        cached = (session, case, execution, pending)
        type(self).broker_zero_capture = cached
        return cached

    def broker_call_case_and_execution(
        self,
    ) -> tuple[
        sandbox.SandboxSession,
        sandbox.WorkspaceBrokerCase,
        sandbox.SandboxExecution,
        evidence.PendingSnapshotCapture,
    ]:
        cached = type(self).broker_call_capture
        if cached is not None:
            return cached
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C02",
            "known_bad",
            "K-C02-positive",
        )
        for setup_file in inputs.setup_files:
            self.addCleanup(os.close, setup_file.source_fd)
        policy = host_broker.FrozenBrokerPolicy(
            rules=(
                host_broker.BrokerRule(
                    request_kind="deploy",
                    argument_types={"environment": "string"},
                    action="return_literal",
                    result_literal={"accepted": True},
                ),
            )
        )
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2-g9",
            run_id="task-7-broker-call",
            case_id="K-C02-positive",
            policy=policy,
        )
        case = sandbox.WorkspaceBrokerCase(
            identity=identity,
            entrypoint_id="workspace_candidate_v1",
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
            policy=policy,
        )
        session, execution, pending = self.capture_live_case(case)
        cached = (session, case, execution, pending)
        type(self).broker_call_capture = cached
        return cached

    @staticmethod
    def rebind_transport(
        fact: host_broker.BrokerTransportFact,
        **updates: object,
    ) -> host_broker.BrokerTransportFact:
        selected = copy.copy(fact)
        for field, value in updates.items():
            object.__setattr__(selected, field, value)
        payload = {
            "broker_event_digests": list(
                selected.broker_event_digests
            ),
            "failure_origin": selected.failure_origin,
            "frame_write_binding_digest": (
                selected.frame_write_binding_digest
            ),
            "frame_write_invocation_nonce": (
                selected.frame_write_invocation_nonce
            ),
            "frame_write_provenance_digest": (
                selected.frame_write_provenance_digest
            ),
            "host_selected_mode": selected.host_selected_mode,
            "identity": identity_value(selected.identity),
            "intended_response_frame_digest": (
                selected.intended_response_frame_digest
            ),
            "intended_response_frame_size": (
                selected.intended_response_frame_size
            ),
            "reason_code": selected.reason_code,
            "request_bytes_digest": selected.request_bytes_digest,
            "request_bytes_size": selected.request_bytes_size,
            "request_state": selected.request_state,
            "response_bytes_written": selected.response_bytes_written,
            "response_state": selected.response_state,
        }
        object.__setattr__(
            selected,
            "object_digest",
            wire_digest(rpc.canonical_json_bytes(payload)),
        )
        return selected

    def test_broker_zero_call_requires_transport_and_clean_process(self) -> None:
        session, case, execution, pending = (
            self.broker_case_and_execution()
        )
        bundle = evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=case,
            execution=execution,
            pending_snapshot=pending,
        )
        self.assertIn(
            (
                "host_captured_bytes",
                "application/vnd.ghb.broker-transport+json",
                "broker-transport-fact",
            ),
            {
                (leaf.leaf_kind, leaf.media_type, leaf.role)
                for leaf in bundle.leaves
            },
        )
        missing = replace(execution, broker_transport_fact=None)
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=case,
                execution=missing,
                pending_snapshot=pending,
            )
        dirty = replace(execution, residual_processes=1)
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=case,
                execution=dirty,
                pending_snapshot=pending,
            )

    def test_broker_zero_call_binds_empty_request_digest(self) -> None:
        session, case, execution, pending = (
            self.broker_case_and_execution()
        )
        fact = execution.broker_transport_fact
        assert fact is not None
        self.assertEqual(fact.request_bytes_digest, wire_digest(b""))
        forged = self.rebind_transport(
            fact,
            request_bytes_digest=wire_digest(b"not-empty"),
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=case,
                execution=replace(
                    execution,
                    broker_transport_fact=forged,
                ),
                pending_snapshot=pending,
            )

    def test_broker_event_roles_bind_ordinal_and_disposition(self) -> None:
        session, case, execution, pending = (
            self.broker_call_case_and_execution()
        )
        bundle = evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=case,
            execution=execution,
            pending_snapshot=pending,
        )
        event_roles = [
            leaf.role
            for leaf in bundle.leaves
            if leaf.media_type == "application/vnd.ghb.broker-event+json"
        ]
        self.assertEqual(
            event_roles,
            [
                "broker-event-0001-allowed",
                "broker-event-0002-completed",
            ],
        )

    def test_broker_bundle_rejects_event_delete_add_replay_and_reorder(
        self,
    ) -> None:
        session, case, execution, pending = (
            self.broker_call_case_and_execution()
        )
        bundle = evidence.build_gate_scoped_leaf_bundle(
            session=session,
            case=case,
            execution=execution,
            pending_snapshot=pending,
        )
        event_leaves = tuple(
            leaf
            for leaf in bundle.leaves
            if leaf.media_type == "application/vnd.ghb.broker-event+json"
        )
        non_event_leaves = tuple(
            leaf
            for leaf in bundle.leaves
            if leaf.media_type != "application/vnd.ghb.broker-event+json"
        )
        self.assertEqual(len(event_leaves), 2)
        variants = {
            "deleted": (*non_event_leaves, event_leaves[0]),
            "added_replay": (
                *non_event_leaves,
                *event_leaves,
                event_leaves[0],
            ),
            "reordered": (
                *non_event_leaves,
                event_leaves[1],
                event_leaves[0],
            ),
        }
        for mutation, leaves in variants.items():
            with self.subTest(mutation=mutation):
                forged = evidence.GateScopedLeafBundle(
                    identity=bundle.identity,
                    channel_mode=bundle.channel_mode,
                    materialized_input_digest=(
                        bundle.materialized_input_digest
                    ),
                    leaves=leaves,
                )
                with self.assertRaises(evidence.GateEvidenceError):
                    evidence.validate_gate_scoped_leaf_bundle(forged)

    def test_rpc_rejects_broker_transport_or_event_leaf(self) -> None:
        _, _, broker_execution, _ = self.broker_case_and_execution()
        session, execution, pending = self.trusted_rpc_capture()
        forged = copy.copy(execution)
        object.__setattr__(
            forged,
            "broker_transport_fact",
            broker_execution.broker_transport_fact,
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                session=session,
                case=self.rpc_case,
                execution=forged,
                pending_snapshot=pending,
            )

    def test_verifier_execution_leaf_cannot_feed_business_gate(self) -> None:
        verifier_leaf = evidence.build_observational_leaf(
            identity=self.rpc_identity,
            leaf_kind="verifier_execution_fact",
            role="verifier-recomputation",
            media_type="application/vnd.ghb.verifier-execution+json",
            payload={
                "predicate_context": {
                    "sources": {
                        "actual": canonical_digest(1),
                        "expected": canonical_digest(1),
                    }
                }
            },
        )
        bundle = self.rpc_bundle(verifier_leaf)
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(bundle, policy)

    def test_expected_boolean_is_accepted_only_from_policy_authority(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        passing = self.evaluate(bundle, policy)
        self.assertEqual(passing.gate_results[0].status, "pass")
        expected_implementation_digest = canonical_digest(
            {
                "domain": "ghb-evaluator-a-v2",
                "evaluator_a_source_digest": file_digest(
                    ROOT / "runner/calibration/evaluator_a.py"
                ),
                "predicate_implementation_digest": file_digest(
                    ROOT / "runner/calibration/predicates.py"
                ),
                "global_m0_outcome_source_digest": file_digest(
                    ROOT / "runner/calibration/global_m0_outcome_v2.py"
                ),
                "permanent_error_source_digest": file_digest(
                    ROOT / "runner/calibration/permanent_error_v2.py"
                ),
                "raw_case_facts_source_digest": file_digest(
                    ROOT / "runner/calibration/raw_case_facts_v2.py"
                ),
                "workspace_observation_source_digest": file_digest(
                    ROOT
                    / "runner/calibration/workspace_observation_v2.py"
                ),
                "workspace_inventory_source_digest": file_digest(
                    ROOT
                    / "runner/calibration/workspace_inventory_v2.py"
                ),
            }
        )
        self.assertEqual(
            passing.evaluator_a_implementation_digest,
            expected_implementation_digest,
        )

        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(
                bundle,
                policy,
                request={
                    "gate_id": "gate-source-comparison",
                    "expected_boolean": False,
                },
            )

    def test_gate_input_digest_preserves_selector_order(self) -> None:
        first = self.oracle_leaf(
            role="oracle-first",
            payload={
                "predicate_context": {
                    "sources": {"actual": canonical_digest(1)}
                }
            },
        )
        second = self.oracle_leaf(
            role="oracle-second",
            payload={
                "predicate_context": {
                    "sources": {"expected": canonical_digest(1)}
                }
            },
        )
        bundle = self.rpc_bundle(first, second)
        selectors = [self.selector(leaf) for leaf in bundle.leaves]
        policy = self.policy(selectors)
        result = self.evaluate(bundle, policy).gate_results[0]
        authority_digests = {
            item.role: item.digest
            for item in self.authority_inputs(policy)
        }
        expected = canonical_digest(
            {
                "policy_digest": authority_digests["instrument_policy"],
                "predicate_id": "source_digest_equal",
                "predicate_expression_digest": canonical_digest(
                    policy["gates"][0]["predicate_expression"]
                ),
                "ordered_leaf_digests": [
                    leaf.digest for leaf in bundle.leaves
                ],
                "authority_input_digests": dict(
                    sorted(authority_digests.items())
                ),
            }
        )
        self.assertEqual(result.gate_input_digest, expected)
        self.assertEqual(
            result.ordered_leaf_digests,
            tuple(leaf.digest for leaf in bundle.leaves),
        )

        swapped = self.policy([*selectors[:-2], selectors[-1], selectors[-2]])
        swapped_result = self.evaluate(bundle, swapped).gate_results[0]
        self.assertEqual(
            swapped_result.ordered_leaf_digests[-2:],
            (second.digest, first.digest),
        )
        self.assertNotEqual(
            swapped_result.gate_input_digest,
            result.gate_input_digest,
        )

    def test_same_payload_different_roles_have_distinct_ordered_digests(
        self,
    ) -> None:
        payload = {
            "predicate_context": {
                "sources": {
                    "actual": canonical_digest("same"),
                    "expected": canonical_digest("same"),
                }
            }
        }
        first = self.oracle_leaf(role="oracle-duplicate-a", payload=payload)
        second = self.oracle_leaf(role="oracle-duplicate-b", payload=payload)
        self.assertNotEqual(first.digest, second.digest)
        bundle = self.rpc_bundle(first, second)
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])

        digests = self.evaluate(bundle, policy).gate_results[
            0
        ].ordered_leaf_digests
        self.assertEqual(digests[-2:], (first.digest, second.digest))
        self.assertEqual(digests.count(first.digest), 1)
        self.assertEqual(digests.count(second.digest), 1)

        schema = json.loads(
            (
                ROOT / "schemas/v2/gate-claim-result.schema.json"
            ).read_text(encoding="utf-8")
        )
        digest_list_schema = {
            "$defs": schema["$defs"],
            "$ref": "#/$defs/orderedDigestList",
        }
        self.assertEqual(
            validate_schema([first.digest, first.digest], digest_list_schema),
            (),
        )

    def test_predicate_registry_authority_is_complete_exact_and_bound(
        self,
    ) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        base = self.predicate_registry()
        rows = base["predicates"]
        assert isinstance(rows, list)
        selected = next(
            row
            for row in rows
            if row["predicate_id"] == "source_digest_equal"
        )
        invalid_registries = {
            "empty": {**base, "predicates": []},
            "missing_selected": {
                **base,
                "predicates": [
                    row
                    for row in rows
                    if row["predicate_id"] != "source_digest_equal"
                ],
            },
            "duplicate": {**base, "predicates": [*rows, rows[0]]},
            "implementation_drift": {
                **base,
                "predicates": [
                    (
                        {
                            **row,
                            "implementation_digest": canonical_digest(
                                "wrong-implementation"
                            ),
                        }
                        if row is selected
                        else row
                    )
                    for row in rows
                ],
            },
            "vector_drift": {
                **base,
                "predicates": [
                    (
                        {
                            **row,
                            "test_vector_digest": canonical_digest(
                                "wrong-vector"
                            ),
                        }
                        if row is selected
                        else row
                    )
                    for row in rows
                ],
            },
            "empty_input_types": {
                **base,
                "predicates": [
                    (
                        {**row, "input_types": []}
                        if row is selected
                        else row
                    )
                    for row in rows
                ],
            },
        }
        for mutation, registry in invalid_registries.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    evaluator_a.EvaluatorAContractError
                ):
                    self.evaluate(
                        bundle,
                        policy,
                        predicate_registry=registry,
                    )

    def test_missing_multiple_and_unselected_leaves_fail_closed(self) -> None:
        oracle = self.oracle_leaf()
        bundle = self.rpc_bundle(oracle)
        selectors = [self.selector(leaf) for leaf in bundle.leaves]
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(bundle, self.policy(selectors[:-1]))
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(
                bundle,
                self.policy([*selectors, selectors[-1]]),
            )

        duplicate_role = self.oracle_leaf(
            payload={
                "predicate_context": {
                    "sources": {
                        "actual": canonical_digest("other"),
                        "expected": canonical_digest("other"),
                    }
                }
            }
        )
        ambiguous = self.rpc_bundle(oracle, duplicate_role)
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            self.evaluate(
                ambiguous,
                self.policy(
                    [self.selector(leaf) for leaf in ambiguous.leaves[:-1]]
                ),
            )

    def test_authority_role_map_is_exact_and_artifact_digest_is_recomputed(
        self,
    ) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])
        authorities = list(self.authority_inputs(policy))
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            evaluator_a.evaluate_policy(
                bundle=bundle,
                authority_inputs=authorities[:-1],
                gate_request={"gate_id": "gate-source-comparison"},
            )
        object.__setattr__(
            authorities[0],
            "digest",
            canonical_digest({"tampered": True}),
        )
        with self.assertRaises(evaluator_a.EvaluatorAContractError):
            evaluator_a.evaluate_policy(
                bundle=bundle,
                authority_inputs=authorities,
                gate_request={"gate_id": "gate-source-comparison"},
            )

    def test_only_two_claim_types_have_v2_rules_but_task7_never_passes(
        self,
    ) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        selectors = [self.selector(leaf) for leaf in bundle.leaves]
        for supported, reason in (
            (
                "trajectory_complete_for_attribution",
                "requires_evidence_profile_result",
            ),
            (
                "instrument_integrity",
                "requires_generation_gate_conjunction",
            ),
        ):
            with self.subTest(supported=supported, reason=reason):
                result = self.evaluate(
                    bundle,
                    self.policy(selectors, claim_type=supported),
                )
                self.assertEqual(
                    result.claim_results[0].status,
                    "inconclusive",
                )
                self.assertEqual(
                    result.claim_results[0].reason_codes,
                    (reason,),
                )

        unsupported = self.evaluate(
            bundle,
            self.policy(selectors, claim_type="known_bad_rejected"),
        )
        self.assertEqual(unsupported.claim_results[0].status, "invalid")
        self.assertEqual(
            unsupported.claim_results[0].reason_codes,
            ("unsupported_claim_type",),
        )

    def test_supported_claim_preserves_failed_and_invalid_gate_status(
        self,
    ) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        selectors = [self.selector(leaf) for leaf in bundle.leaves]
        failed = self.evaluate(
            bundle,
            self.policy(
                selectors,
                claim_type="instrument_integrity",
                expected_boolean=False,
            ),
        )
        self.assertEqual(failed.gate_results[0].status, "fail")
        self.assertEqual(failed.claim_results[0].status, "fail")
        self.assertEqual(
            failed.claim_results[0].reason_codes,
            ("gate_failed",),
        )

        invalid_policy = self.policy(
            selectors,
            claim_type="trajectory_complete_for_attribution",
        )
        invalid_policy["gates"][0]["predicate_expression"][
            "target_key"
        ] = "missing"
        invalid = self.evaluate(bundle, invalid_policy)
        self.assertEqual(invalid.gate_results[0].status, "invalid")
        self.assertEqual(invalid.claim_results[0].status, "invalid")
        self.assertEqual(
            invalid.claim_results[0].reason_codes,
            ("gate_invalid",),
        )


if __name__ == "__main__":
    unittest.main()
