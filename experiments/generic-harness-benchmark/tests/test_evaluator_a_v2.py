from __future__ import annotations

import hashlib
import json
import os
import socket
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration import evidence, evaluator_a, host_broker, sandbox, snapshot  # noqa: E402
from calibration import v2_authorities  # noqa: E402
from calibration.schema_validation import validate_schema  # noqa: E402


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


class EvaluatorAV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.rpc_request = sandbox.CaseRequest(operation="counter")
        self.rpc_identity = host_broker.build_case_identity(
            generation="ghb-calibration-v2",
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

    def clean_execution(
        self,
        *,
        case_identity: host_broker.CaseIdentity | None = None,
        materialized_input_digest: str | None = None,
        channel_mode: str = "rpc",
        broker_transport_fact: host_broker.BrokerTransportFact | None = None,
        broker_events: tuple[host_broker.HostBrokerEvent, ...] = (),
        failure: sandbox.SandboxFailure | None = None,
        returncode: int = 0,
        residual_processes: int = 0,
    ) -> sandbox.SandboxExecution:
        selected_identity = case_identity or self.rpc_identity
        selected_digest = (
            materialized_input_digest
            or self.rpc_fact.materialized_input_digest
        )
        return sandbox.SandboxExecution(
            result={"counter": 1},
            namespace_id="task-7-namespace",
            failure=failure,
            stdout=b"candidate-out",
            stderr=b"",
            resource_readback={
                "CandidateReturnCode": returncode,
                "CgroupProcessFactsAvailable": True,
                "DescendantsObserved": False,
            },
            residual_processes=residual_processes,
            channel_mode=channel_mode,  # type: ignore[arg-type]
            broker_transport_fact=broker_transport_fact,
            broker_events=broker_events,
            case_identity=selected_identity,
            accepted_materialized_input_digest=selected_digest,
        )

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
        return evidence.build_gate_scoped_leaf_bundle(
            case=self.rpc_case,
            execution=self.clean_execution(),
            snapshot_fact=self.snapshot_fact(),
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
        return {
            "schema_version": 2,
            "suite_generation": "ghb-calibration-v2",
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
    ) -> tuple[evaluator_a.AuthorityArtifact, ...]:
        values = {
            "suite_manifest": {"generation": "ghb-calibration-v2"},
            "instrument_policy": policy,
            "schema_family": {"schemas": 4},
            "predicate_registry": {"predicates": ["source_digest_equal"]},
            "trial_crosswalk": {"crosswalk": "v2"},
            "generation_revocation_registry": {"revoked": []},
            "runtime_closure": {"runtime": "frozen"},
            "critical_mutation_catalog": {"mutations": ["m-001"]},
        }
        return tuple(
            evaluator_a.build_authority_artifact(role, values[role])
            for role in sorted(values)
        )

    def evaluate(
        self,
        bundle: evidence.GateScopedLeafBundle,
        policy: dict[str, object],
        *,
        request: dict[str, object] | None = None,
    ) -> evaluator_a.EvaluatorAResult:
        return evaluator_a.evaluate_policy(
            bundle=bundle,
            authority_inputs=self.authority_inputs(policy),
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
            canonical_digest(materialized.payload),
        )
        object.__setattr__(materialized, "digest", canonical_digest("tampered"))

        with self.assertRaises(evidence.GateEvidenceError):
            self.evaluate(
                bundle,
                self.policy([self.selector(leaf) for leaf in bundle.leaves]),
            )

        execution = self.clean_execution()
        object.__setattr__(
            execution,
            "accepted_materialized_input_digest",
            canonical_digest({"different": "input"}),
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=execution,
                snapshot_fact=self.snapshot_fact(),
            )

    def test_pre_channel_dirty_process_and_missing_snapshot_fail_closed(self) -> None:
        failure = sandbox.SandboxFailure(
            origin="runner",
            reason_code="launcher_start_failed",
            detail="pre-channel failure",
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=self.clean_execution(failure=failure),
                snapshot_fact=self.snapshot_fact(),
            )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=self.clean_execution(returncode=9),
                snapshot_fact=self.snapshot_fact(),
            )
        boolean_returncode = self.clean_execution()
        object.__setattr__(
            boolean_returncode,
            "resource_readback",
            {
                "CandidateReturnCode": False,
                "CgroupProcessFactsAvailable": True,
                "DescendantsObserved": False,
            },
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=boolean_returncode,
                snapshot_fact=self.snapshot_fact(),
            )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=self.clean_execution(),
                snapshot_fact=None,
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
        cross_case = evidence.build_observational_leaf(
            identity=self.rpc_identity,
            leaf_kind=original.leaf_kind,
            role=original.role,
            media_type=original.media_type,
            payload=payload,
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
    ) -> tuple[sandbox.WorkspaceBrokerCase, sandbox.SandboxExecution]:
        inputs = v2_authorities.materialize_episode_inputs(
            "K-C02",
            "known_good",
            "K-C02-positive",
        )
        for setup_file in inputs.setup_files:
            self.addCleanup(os.close, setup_file.source_fd)
        policy = host_broker.FrozenBrokerPolicy(rules=())
        identity = v2_authorities.build_workspace_case_identity(
            generation="ghb-calibration-v2",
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
        host, candidate = socket.socketpair()
        self.addCleanup(candidate.close)
        broker = host_broker.FormalHostBroker(
            declared_fd=host.fileno(),
            identity=identity,
            policy=policy,
        )
        host.close()
        self.addCleanup(broker.close)
        candidate.shutdown(socket.SHUT_WR)
        exchange = broker.serve_optional(time.monotonic() + 1)
        execution = self.clean_execution(
            case_identity=identity,
            materialized_input_digest=inputs.fact.materialized_input_digest,
            channel_mode="broker",
            broker_transport_fact=exchange.transport_fact,
            broker_events=exchange.events,
        )
        return case, execution

    def test_broker_zero_call_requires_transport_and_clean_process(self) -> None:
        case, execution = self.broker_case_and_execution()
        bundle = evidence.build_gate_scoped_leaf_bundle(
            case=case,
            execution=execution,
            snapshot_fact=self.snapshot_fact(),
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
                case=case,
                execution=missing,
                snapshot_fact=self.snapshot_fact(),
            )
        dirty = replace(execution, residual_processes=1)
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=case,
                execution=dirty,
                snapshot_fact=self.snapshot_fact(),
            )

    def test_rpc_rejects_broker_transport_or_event_leaf(self) -> None:
        case, broker_execution = self.broker_case_and_execution()
        del case
        execution = self.clean_execution()
        object.__setattr__(
            execution,
            "broker_transport_fact",
            broker_execution.broker_transport_fact,
        )
        with self.assertRaises(evidence.GateEvidenceError):
            evidence.build_gate_scoped_leaf_bundle(
                case=self.rpc_case,
                execution=execution,
                snapshot_fact=self.snapshot_fact(),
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

    def test_duplicate_digest_entries_are_not_deduplicated(self) -> None:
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
        self.assertEqual(first.digest, second.digest)
        bundle = self.rpc_bundle(first, second)
        policy = self.policy([self.selector(leaf) for leaf in bundle.leaves])

        digests = self.evaluate(bundle, policy).gate_results[
            0
        ].ordered_leaf_digests
        self.assertEqual(digests.count(first.digest), 2)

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

    def test_only_two_claim_types_have_v2_rules(self) -> None:
        bundle = self.rpc_bundle(self.oracle_leaf())
        selectors = [self.selector(leaf) for leaf in bundle.leaves]
        for supported in (
            "trajectory_complete_for_attribution",
            "instrument_integrity",
        ):
            with self.subTest(supported=supported):
                result = self.evaluate(
                    bundle,
                    self.policy(selectors, claim_type=supported),
                )
                self.assertEqual(result.claim_results[0].status, "pass")

        unsupported = self.evaluate(
            bundle,
            self.policy(selectors, claim_type="known_bad_rejected"),
        )
        self.assertEqual(unsupported.claim_results[0].status, "invalid")
        self.assertEqual(
            unsupported.claim_results[0].reason_codes,
            ("unsupported_claim_type",),
        )


if __name__ == "__main__":
    unittest.main()
