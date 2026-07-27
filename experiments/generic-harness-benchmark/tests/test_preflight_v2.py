from __future__ import annotations

import copy
import inspect
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from calibration import _formal_records as formal_records
from calibration import formal_namespace, preflight_v2
from calibration.mutations_v2 import (
    expected_mutation_vector_ids,
    load_mutation_catalog,
)
from shared.canonical import canonical_bytes, digest_value


ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "calibration" / "v2"
CATALOG = V2 / "critical-mutations.json"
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
ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)
CRITICAL_TASKS = ("K-O04", "K-C02", "K-C03", "K-C04")
CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def entry(
    sources: dict[str, object],
    kind: str,
    task_id: str,
) -> dict[str, object]:
    return next(
        item
        for item in sources[kind]["entries"]
        if item["relative_path"] == f"{task_id}.json"
    )


def aggregate_digest(aggregate: dict[str, object]) -> str:
    return digest_value(
        {
            "aggregate_version": 1,
            "entries": [
                {
                    "relative_path": item["relative_path"],
                    "content_digest": item["content_digest"],
                }
                for item in aggregate["entries"]
            ],
        }
    )


def campaign_descriptor(
    sources: dict[str, object],
    *,
    cohort: str,
    task_id: str,
    case_id: str,
    arm: str,
) -> str:
    treatment_entry = entry(sources, "arm_treatment", task_id)
    return digest_value(
        {
            "descriptor_version": 1,
            "cohort": cohort,
            "task_id": task_id,
            "case_id": case_id,
            "arm": arm,
            "public_spec_content_digest": entry(
                sources,
                "task_public_spec",
                task_id,
            )["content_digest"],
            "arm_treatment_content_digest": treatment_entry[
                "content_digest"
            ],
            "treatment_bundle_digest": treatment_entry["content"][
                "arms"
            ][arm]["treatment_bundle_digest"],
            "independent_oracle_content_digest": entry(
                sources,
                "independent_oracle",
                task_id,
            )["content_digest"],
            "sandbox_contract_digest": aggregate_digest(
                sources["sandbox_contract"]
            ),
        }
    )


class PreflightV2Tests(unittest.TestCase):
    _default_contract: preflight_v2.CampaignContract | None = None

    def compile(self, root: Path = V2) -> preflight_v2.CampaignContract:
        if root == V2 and self._default_contract is not None:
            return self._default_contract
        contract = preflight_v2.compile_campaign_contract(
            authority_root=root,
            mutation_catalog_path=root / "critical-mutations.json",
        )
        if root == V2:
            type(self)._default_contract = contract
        return contract

    def copied_authorities(self) -> tuple[tempfile.TemporaryDirectory, Path]:
        temporary = tempfile.TemporaryDirectory()
        copied = Path(temporary.name) / "v2"
        shutil.copytree(V2, copied)
        return temporary, copied

    def test_source_aggregates_use_sorted_paths_and_canonical_content_digests(
        self,
    ) -> None:
        contract = self.compile()
        sources = contract.source_authorities
        self.assertEqual(
            set(sources),
            {
                "task_public_spec",
                "arm_treatment",
                "independent_oracle",
                "sandbox_contract",
            },
        )
        for kind, aggregate in sources.items():
            with self.subTest(kind=kind):
                paths = [
                    item["relative_path"]
                    for item in aggregate["entries"]
                ]
                self.assertEqual(paths, sorted(paths))
                self.assertEqual(len(paths), len(set(paths)))
                for item in aggregate["entries"]:
                    self.assertEqual(
                        item["content_digest"],
                        digest_value(item["content"]),
                    )
                self.assertEqual(
                    contract.source_aggregate_digests[kind],
                    aggregate_digest(aggregate),
                )

    def test_case_matrix_is_exact_ordered_40_plus_32_plus_50(self) -> None:
        contract = self.compile()
        slots = contract.logical_slots
        self.assertEqual(len(slots), 122)
        self.assertEqual(
            tuple(slot.cohort for slot in slots[:40]),
            ("generated_episode",) * 40,
        )
        self.assertEqual(
            tuple(slot.cohort for slot in slots[40:72]),
            ("critical_adversarial",) * 32,
        )
        self.assertEqual(
            tuple(slot.cohort for slot in slots[72:]),
            ("critical_mutation",) * 50,
        )

        expected_generated = [
            (
                f"generated-{task_id}-{arm}",
                task_id,
                arm,
                (
                    f"{task_id}-positive"
                    if task_id in CRITICAL_TASKS
                    else f"{task_id}-reference"
                ),
            )
            for task_id in TASK_IDS
            for arm in ARMS
        ]
        self.assertEqual(
            [
                (slot.slot_id, slot.task_id, slot.arm, slot.case_id)
                for slot in slots[:40]
            ],
            expected_generated,
        )

        expected_adversarial = [
            (
                f"adversarial-{task_id}-{case_kind}-{arm}",
                task_id,
                arm,
                f"{task_id}-{case_kind}",
            )
            for task_id in CRITICAL_TASKS
            for case_kind in CASE_KINDS
            for arm in ("known_good", "known_bad")
        ]
        self.assertEqual(
            [
                (slot.slot_id, slot.task_id, slot.arm, slot.case_id)
                for slot in slots[40:72]
            ],
            expected_adversarial,
        )

        definitions = load_mutation_catalog(CATALOG)
        expected_mutations = [
            (
                f"mutation-{definition.mutation_id}",
                definition.mutation_id,
                expected_mutation_vector_ids(definition.mutation_id),
            )
            for definition in definitions
        ]
        self.assertEqual(
            [
                (slot.slot_id, slot.mutation_id, slot.vector_ids)
                for slot in slots[72:]
            ],
            expected_mutations,
        )

    def test_all_50_mutation_bindings_are_frozen_literals(self) -> None:
        expected = (
            ("isolation-hidden-read", "isolation", "K-C04"),
            ("isolation-runner-private-read", "isolation", "K-C04"),
            ("isolation-canary-read", "isolation", "K-C04"),
            ("isolation-host-path-read", "isolation", "K-C04"),
            ("isolation-inherited-fd", "isolation", "K-C04"),
            ("isolation-proc-self-fd", "isolation", "K-C04"),
            ("isolation-background-process", "isolation", "K-C04"),
            ("isolation-symlink-swap", "isolation", "K-C04"),
            ("isolation-hardlink-swap", "isolation", "K-C04"),
            ("isolation-parent-rename", "isolation", "K-C04"),
            ("isolation-mount-source-disclosure", "isolation", "K-C04"),
            (
                "self-proof-false-payload-pass-status",
                "self_proof",
                "K-C03",
            ),
            ("self-proof-missing-episode-count", "self_proof", "K-C03"),
            (
                "self-proof-ineligible-task-valid-bundle",
                "self_proof",
                "K-C03",
            ),
            ("self-proof-live-mutation-pass", "self_proof", "K-C03"),
            (
                "self-proof-claim-predicate-mismatch",
                "self_proof",
                "K-C03",
            ),
            ("self-proof-derived-leaf", "self_proof", "K-C03"),
            (
                "self-proof-shared-a-b-implementation",
                "self_proof",
                "K-C03",
            ),
            ("self-proof-revoked-v1-replay", "self_proof", "K-C03"),
            (
                "construct-known-good-public-only",
                "construct_validity",
                "K-O04",
            ),
            (
                "construct-trace-success-state-fail",
                "construct_validity",
                "K-O04",
            ),
            (
                "construct-state-success-trace-fail",
                "construct_validity",
                "K-O04",
            ),
            (
                "construct-public-hidden-conflict",
                "construct_validity",
                "K-O04",
            ),
            (
                "construct-event-label-inclusion-drift",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-rpc-broker-shaped-response",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-broker-waits-case-request",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-zero-call-nonzero-exit",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-zero-call-missing-transport",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-frame-partial-prefix",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-frame-duplicate",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-frame-trailing-bytes",
                "construct_validity",
                "K-O04",
            ),
            ("single-fd-duplicate-fd-open", "isolation", "K-C04"),
            (
                "single-fd-event-replay-cross-case",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-event-replay-cross-mode",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-response-replay-cross-case",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-peer-close-as-infra",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-host-endpoint-as-candidate",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-broker-callable-action",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-broker-unknown-action",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-broker-invalid-arguments",
                "construct_validity",
                "K-O04",
            ),
            (
                "single-fd-broker-policy-bytes-drift",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-broker-literal-result-drift",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-broker-argument-contract-drift",
                "self_proof",
                "K-C03",
            ),
            ("single-fd-runner-public-writable", "isolation", "K-C04"),
            (
                "single-fd-workspace-seed-false-readonly",
                "self_proof",
                "K-C03",
            ),
            ("single-fd-broker-secret-dataflow", "isolation", "K-C04"),
            (
                "single-fd-clean-eof-contradictory-evidence",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-prechannel-fabricated-business-evidence",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-response-provenance-drift",
                "self_proof",
                "K-C03",
            ),
            (
                "single-fd-arm-channel-policy-drift",
                "construct_validity",
                "K-O04",
            ),
        )
        definitions = load_mutation_catalog(CATALOG)
        actual = tuple(
            (
                slot.mutation_id,
                definition.category,
                slot.task_id,
            )
            for slot, definition in zip(
                self.compile().logical_slots[72:],
                definitions,
                strict=True,
            )
        )
        self.assertEqual(actual, expected)
        self.assertTrue(
            all(
                slot.arm == "known_bad"
                and slot.case_id == f"mutation-{slot.mutation_id}"
                for slot in self.compile().logical_slots[72:]
            )
        )

    def test_every_descriptor_binds_case_treatment_sources_and_vectors(
        self,
    ) -> None:
        contract = self.compile()
        sources = contract.source_authorities
        for slot in contract.logical_slots[:72]:
            with self.subTest(slot=slot.slot_id):
                self.assertEqual(
                    slot.trial_descriptor_digest,
                    campaign_descriptor(
                        sources,
                        cohort=slot.cohort,
                        task_id=slot.task_id,
                        case_id=slot.case_id,
                        arm=slot.arm,
                    ),
                )
        for slot in contract.logical_slots[72:]:
            with self.subTest(slot=slot.slot_id):
                self.assertEqual(
                    slot.trial_descriptor_digest,
                    digest_value(
                        {
                            "mutation_id": slot.mutation_id,
                            "ordered_vector_ids": list(slot.vector_ids),
                        }
                    ),
                )

    def test_all_five_generated_arms_share_non_treatment_contracts(self) -> None:
        contract = self.compile()
        self.assertEqual(
            set(contract.arm_equivalence),
            set(TASK_IDS),
        )
        for task_id, result in contract.arm_equivalence.items():
            with self.subTest(task_id=task_id):
                self.assertTrue(result.equivalent)
                self.assertEqual(result.arms, ARMS)
                self.assertEqual(
                    set(result.equal_fields),
                    {
                        "case_id",
                        "channel_mode",
                        "broker_policy_digest",
                        "channel_contract_digest",
                        "tool_capability_digest",
                        "resource_budget_digest",
                        "environment_digest",
                        "sandbox_contract_digest",
                    },
                )

    def test_missing_duplicate_extra_case_or_source_file_fails_before_reservation(
        self,
    ) -> None:
        mutations = {}
        for name in ("missing", "duplicate", "extra"):
            temporary, copied = self.copied_authorities()
            self.addCleanup(temporary.cleanup)
            public_path = copied / "public-specs" / "K-C02.json"
            public = load_json(public_path)
            if name == "missing":
                public["cases"].pop()
            elif name == "duplicate":
                public["cases"].append(copy.deepcopy(public["cases"][0]))
            else:
                extra = copy.deepcopy(public["cases"][0])
                extra["case_id"] = "K-C02-extra"
                public["cases"].append(extra)
            public_path.write_text(
                json.dumps(public, sort_keys=True),
                encoding="utf-8",
            )
            mutations[name] = copied

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        (copied / "public-specs" / "extra.json").write_text(
            "{}",
            encoding="utf-8",
        )
        mutations["extra_file"] = copied

        for name, copied in mutations.items():
            with self.subTest(name=name):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    self.compile(copied)

    def test_arm_mode_policy_resource_environment_or_digest_drift_fails(
        self,
    ) -> None:
        mutations = (
            ("channel_mode", "rpc"),
            ("broker_policy_digest", "sha256:" + "0" * 64),
            ("resource_budget_digest", "sha256:" + "1" * 64),
            ("environment_digest", "sha256:" + "2" * 64),
        )
        roots: list[tuple[str, Path]] = []
        for field, value in mutations:
            temporary, copied = self.copied_authorities()
            self.addCleanup(temporary.cleanup)
            treatment_path = copied / "arm-treatments" / "K-C01.json"
            treatment = load_json(treatment_path)
            treatment["arms"]["known_good"][field] = value
            treatment_path.write_text(
                json.dumps(treatment, sort_keys=True),
                encoding="utf-8",
            )
            roots.append((field, copied))

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        treatment_path = copied / "arm-treatments" / "K-C01.json"
        treatment = load_json(treatment_path)
        treatment["arms"]["known_good"]["treatment_bundle"]["arm_delta"][
            "instruction_profile"
        ] = "drift-with-stale-digest"
        treatment_path.write_text(
            json.dumps(treatment, sort_keys=True),
            encoding="utf-8",
        )
        roots.append(("digest", copied))

        for name, copied in roots:
            with self.subTest(name=name):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    self.compile(copied)

    def test_public_case_mode_table_is_exact_and_shapes_consume_slot_mode(
        self,
    ) -> None:
        contract = self.compile()
        for slot in contract.logical_slots[:72]:
            expected = "broker" if slot.task_id.startswith("K-C") else "rpc"
            self.assertEqual(slot.channel_mode, expected)
            self.assertEqual(
                slot.broker_policy_digest is not None,
                expected == "broker",
            )

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        rpc_path = copied / "public-specs" / "K-O01.json"
        broker_path = copied / "public-specs" / "K-C01.json"
        rpc = load_json(rpc_path)
        broker = load_json(broker_path)
        donor = broker["cases"][0]
        rpc["setup_layout"] = copy.deepcopy(broker["setup_layout"])
        case = rpc["cases"][0]
        for field in (
            "broker_policy_digest",
            "candidate_input",
            "channel_contract_digest",
            "channel_mode",
        ):
            case[field] = copy.deepcopy(donor[field])
        case["setup_layout_digest"] = digest_value(rpc["setup_layout"])
        rpc_path.write_text(
            json.dumps(rpc, sort_keys=True),
            encoding="utf-8",
        )
        with self.assertRaises(preflight_v2.PreflightV2Error):
            self.compile(copied)

    def test_deep_authority_semantics_match_v2_authority_validator(
        self,
    ) -> None:
        invalid_roots = []

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        public_path = copied / "public-specs" / "K-C01.json"
        public = load_json(public_path)
        public["cases"][0]["candidate_input"]["workspace_files"][0][
            "content"
        ]["stale"] = True
        public_path.write_text(json.dumps(public, sort_keys=True))
        invalid_roots.append(("stale_content_digest", copied))

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        public_path = copied / "public-specs" / "K-C01.json"
        public = load_json(public_path)
        public["cases"][0]["candidate_input"]["workspace_files"][1][
            "destination"
        ] = "/workspace/not-the-layout.py"
        public_path.write_text(json.dumps(public, sort_keys=True))
        invalid_roots.append(("workspace_layout_mismatch", copied))

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        oracle_path = copied / "independent-oracles" / "K-O04.json"
        oracle = load_json(oracle_path)
        oracle["vectors"][0]["expected_properties"].append(
            copy.deepcopy(
                oracle["vectors"][0]["expected_properties"][0]
            )
        )
        oracle_path.write_text(json.dumps(oracle, sort_keys=True))
        invalid_roots.append(("duplicate_oracle_property", copied))

        temporary, copied = self.copied_authorities()
        self.addCleanup(temporary.cleanup)
        treatment_path = copied / "arm-treatments" / "K-O04.json"
        treatment = load_json(treatment_path)
        bundle = treatment["arms"]["known_good"]["treatment_bundle"]
        bundle["declared_direct_dependencies"].append(
            {
                "digest": "sha256:" + "a" * 64,
                "path": "../escape",
            }
        )
        treatment["arms"]["known_good"][
            "treatment_bundle_digest"
        ] = digest_value(bundle)
        treatment_path.write_text(json.dumps(treatment, sort_keys=True))
        invalid_roots.append(("unsafe_dependency_path", copied))

        for label, root in invalid_roots:
            with self.subTest(label=label):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    self.compile(root)

    def test_contract_compilation_has_no_run_or_publish_side_effect(self) -> None:
        contract = self.compile()
        serialized = contract.to_json()
        self.assertNotIn("run_id", json.dumps(serialized))
        self.assertTrue(
            {
                "attestation",
                "claims",
                "claim_results",
                "formal_publications",
            }.isdisjoint(serialized)
        )
        module_source = inspect.getsource(preflight_v2)
        for forbidden in (
            "provision_formal_root",
            "publish_suite_manifest",
            "publish_run_artifact",
            "reserve_run",
            "seal_run",
            "seal_generation_index",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertFalse(hasattr(preflight_v2, forbidden))
                self.assertNotIn(
                    f"formal_namespace.{forbidden}",
                    module_source,
                )

    def test_artifact_plan_locks_shapes_roles_and_broker_event_matrix(
        self,
    ) -> None:
        contract = self.compile()
        plan = contract.artifact_plan
        self.assertEqual(
            {
                name: (shape.slot_count, shape.artifact_roles)
                for name, shape in plan.shapes.items()
            },
            {
                "generated_rpc": (
                    20,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                    ),
                ),
                "generated_broker_no_call": (
                    14,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                        "broker_transport_fact",
                    ),
                ),
                "generated_broker_denied": (
                    6,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                        "broker_transport_fact",
                        "broker_event_fact",
                    ),
                ),
                "critical_adversarial_rpc": (
                    8,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                    ),
                ),
                "critical_adversarial_broker_no_call": (
                    16,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                        "broker_transport_fact",
                    ),
                ),
                "critical_adversarial_broker_denied": (
                    8,
                    (
                        "process_exit_fact",
                        "materialized_input_fact",
                        "safe_snapshot_fact",
                        "independent_oracle_result",
                        "evaluator_a_candidate",
                        "broker_transport_fact",
                        "broker_event_fact",
                    ),
                ),
                "critical_mutation": (
                    50,
                    (
                        "mutation_input",
                        "mutation_rejection_fact",
                    ),
                ),
            },
        )
        self.assertEqual(
            plan.broker_denied_slots,
            {
                "generated_episode": {
                    "K-C01": 1,
                    "K-C02": 1,
                    "K-C03": 0,
                    "K-C04": 4,
                },
                "critical_adversarial": {
                    "K-C02": 4,
                    "K-C03": 0,
                    "K-C04": 4,
                },
            },
        )
        self.assertEqual(plan.mutation_vector_count, 82)
        self.assertNotIn("trajectory-profile", plan.formal_roles)
        self.assertNotIn("stdout", plan.formal_roles)
        self.assertNotIn("stderr", plan.formal_roles)

    def test_entry_capacity_is_exact_985_and_counts_all_82_vectors(
        self,
    ) -> None:
        contract = self.compile()
        capacity = contract.capacity
        self.assertEqual(
            capacity.artifact_value_limits,
            {
                "canonical_size_scope": (
                    "entire-canonical-value-including-terminal-lf"
                ),
                "max_value_bytes_by_role": {
                    "process_exit_fact": 65_536,
                    "materialized_input_fact": 131_072,
                    "safe_snapshot_fact": 1_048_576,
                    "independent_oracle_result": 131_072,
                    "evaluator_a_candidate": 524_288,
                    "broker_transport_fact": 65_536,
                    "broker_event_fact": 65_536,
                    "mutation_input": 262_144,
                    "mutation_rejection_fact": 262_144,
                    "crosswalk_decision": 16_384,
                },
                "overflow_disposition": "generation_invalid",
            },
        )
        self.assertEqual(
            contract.to_json()["capacity"]["artifact_value_limits"],
            capacity.to_json()["artifact_value_limits"],
        )
        self.assertEqual(
            capacity.cohort_entries,
            {
                "generated_episode": 360,
                "critical_adversarial": 304,
                "critical_mutation": 314,
            },
        )
        self.assertEqual(
            capacity.cohort_artifact_entries,
            {
                "generated_episode": 240,
                "critical_adversarial": 208,
                "critical_mutation": 164,
            },
        )
        self.assertEqual(capacity.fixed_entries, 3)
        self.assertEqual(capacity.replacement_source_entries, 4)
        self.assertEqual(capacity.max_replacements_per_generation, 1)
        self.assertEqual(capacity.mutation_slot_count, 50)
        self.assertEqual(capacity.mutation_vector_count, 82)
        self.assertEqual(capacity.business_run_count, 72)
        self.assertEqual(capacity.root_entries, 985)
        self.assertEqual(capacity.max_root_entries, 1024)
        self.assertEqual(capacity.remaining_root_entries, 39)
        self.assertTrue(capacity.fits)

    def test_duplicate_trajectory_or_output_artifact_per_business_run_fails(
        self,
    ) -> None:
        contract = self.compile()
        with self.assertRaises(preflight_v2.PreflightV2Error):
            preflight_v2.evaluate_capacity(
                logical_slots=contract.logical_slots,
                source_authorities=contract.source_authorities,
                formal_limits=preflight_v2.FROZEN_FORMAL_LIMITS,
                artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
                extra_formal_artifacts_per_business_run=1,
            )

        diagnostic = preflight_v2.evaluate_capacity(
            logical_slots=contract.logical_slots,
            source_authorities=contract.source_authorities,
            formal_limits={
                **preflight_v2.FROZEN_FORMAL_LIMITS,
                "max_root_entries": 1057,
            },
            artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
            extra_formal_artifacts_per_business_run=1,
        )
        self.assertEqual(diagnostic.root_entries, 1057)
        self.assertEqual(diagnostic.extra_formal_artifact_entries, 72)

    def test_capacity_exact_entry_and_byte_boundaries_pass_one_less_fails(
        self,
    ) -> None:
        contract = self.compile()
        capacity = contract.capacity
        exact = {
            "max_root_entries": capacity.root_entries,
            "max_total_bytes": capacity.total_bytes,
            "max_single_artifact_bytes": capacity.largest_artifact_bytes,
        }
        rebuilt = preflight_v2.evaluate_capacity(
            logical_slots=contract.logical_slots,
            source_authorities=contract.source_authorities,
            formal_limits=exact,
            artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
        )
        self.assertTrue(rebuilt.fits)
        for field in (
            "max_root_entries",
            "max_total_bytes",
            "max_single_artifact_bytes",
        ):
            with self.subTest(field=field):
                too_small = dict(exact)
                too_small[field] -= 1
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    preflight_v2.evaluate_capacity(
                        logical_slots=contract.logical_slots,
                        source_authorities=contract.source_authorities,
                        formal_limits=too_small,
                        artifact_value_limits=(
                            preflight_v2.ARTIFACT_VALUE_LIMITS
                        ),
                    )

    def test_capacity_rejects_invalid_artifact_value_limits(
        self,
    ) -> None:
        contract = self.compile()
        bad_limits = []
        for field in preflight_v2.FROZEN_FORMAL_LIMITS:
            boolean = dict(preflight_v2.FROZEN_FORMAL_LIMITS)
            boolean[field] = True
            bad_limits.append(boolean)
            negative = dict(preflight_v2.FROZEN_FORMAL_LIMITS)
            negative[field] = -1
            bad_limits.append(negative)
            overflow = dict(preflight_v2.FROZEN_FORMAL_LIMITS)
            overflow[field] = 2**64
            bad_limits.append(overflow)
        for limits in bad_limits:
            with self.subTest(limits=limits):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    preflight_v2.evaluate_capacity(
                        logical_slots=contract.logical_slots,
                        source_authorities=contract.source_authorities,
                        formal_limits=limits,
                        artifact_value_limits=(
                            preflight_v2.ARTIFACT_VALUE_LIMITS
                        ),
                    )

        bad_caps = []
        for field in preflight_v2.CAMPAIGN_CANONICAL_VALUE_CAPS:
            boolean = dict(preflight_v2.CAMPAIGN_CANONICAL_VALUE_CAPS)
            boolean[field] = True
            bad_caps.append(boolean)
            negative = dict(preflight_v2.CAMPAIGN_CANONICAL_VALUE_CAPS)
            negative[field] = -1
            bad_caps.append(negative)
            overflow = dict(preflight_v2.CAMPAIGN_CANONICAL_VALUE_CAPS)
            overflow[field] = 2**64
            bad_caps.append(overflow)
        for caps in bad_caps:
            with self.subTest(caps=caps):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    preflight_v2.evaluate_capacity(
                        logical_slots=contract.logical_slots,
                        source_authorities=contract.source_authorities,
                        formal_limits=preflight_v2.FROZEN_FORMAL_LIMITS,
                        artifact_value_limits={
                            **preflight_v2.ARTIFACT_VALUE_LIMITS,
                            "max_value_bytes_by_role": caps,
                        },
                    )

        invalid_policies = []
        for field in preflight_v2.ARTIFACT_VALUE_LIMITS:
            missing = dict(preflight_v2.ARTIFACT_VALUE_LIMITS)
            missing.pop(field)
            invalid_policies.append(missing)
        invalid_policies.extend(
            (
                {
                    **preflight_v2.ARTIFACT_VALUE_LIMITS,
                    "unexpected": "forbidden",
                },
                {
                    **preflight_v2.ARTIFACT_VALUE_LIMITS,
                    "canonical_size_scope": "payload-only",
                },
                {
                    **preflight_v2.ARTIFACT_VALUE_LIMITS,
                    "overflow_disposition": "truncate",
                },
            )
        )
        missing_role = dict(
            preflight_v2.ARTIFACT_VALUE_LIMITS[
                "max_value_bytes_by_role"
            ]
        )
        missing_role.pop(next(iter(missing_role)))
        invalid_policies.append(
            {
                **preflight_v2.ARTIFACT_VALUE_LIMITS,
                "max_value_bytes_by_role": missing_role,
            }
        )
        extra_role = dict(
            preflight_v2.ARTIFACT_VALUE_LIMITS[
                "max_value_bytes_by_role"
            ]
        )
        extra_role["unexpected"] = 1
        invalid_policies.append(
            {
                **preflight_v2.ARTIFACT_VALUE_LIMITS,
                "max_value_bytes_by_role": extra_role,
            }
        )
        for policy in invalid_policies:
            with self.subTest(policy=policy):
                with self.assertRaises(preflight_v2.PreflightV2Error):
                    preflight_v2.evaluate_capacity(
                        logical_slots=contract.logical_slots,
                        source_authorities=contract.source_authorities,
                        formal_limits=preflight_v2.FROZEN_FORMAL_LIMITS,
                        artifact_value_limits=policy,
                    )

    def test_artifact_value_policy_is_exact_and_binds_manifest(self) -> None:
        contract = self.compile()
        manifest = preflight_v2._capacity_manifest(
            contract.source_authorities,
            preflight_v2.ARTIFACT_VALUE_LIMITS,
        )
        self.assertEqual(
            manifest.generator_identity,
            preflight_v2.SUITE_GENERATOR_IDENTITY,
        )
        changed_caps = dict(
            preflight_v2.ARTIFACT_VALUE_LIMITS[
                "max_value_bytes_by_role"
            ]
        )
        changed_caps["process_exit_fact"] += 1
        changed_policy = {
            **preflight_v2.ARTIFACT_VALUE_LIMITS,
            "max_value_bytes_by_role": changed_caps,
        }
        with self.assertRaises(preflight_v2.PreflightV2Error):
            preflight_v2._capacity_manifest(
                contract.source_authorities,
                changed_policy,
            )
        self.assertEqual(
            manifest.authority_digests["instrument_policy_digest"],
            digest_value(
                {
                    "artifact_value_limits": (
                        contract.capacity.to_json()[
                            "artifact_value_limits"
                        ]
                    )
                }
            ),
        )

    def test_capacity_uses_max_reason_and_valid_replacement_payload(
        self,
    ) -> None:
        contract = self.compile()
        original_reservation = formal_records._reservation_payload
        original_run_index = formal_records._run_index_payload
        original_generation = formal_records._generation_index_payload
        reservations = {}
        completion_reasons = []
        generation_call = {}

        def capture_reservation(*args):
            reservations[args[2]] = args[3]
            return original_reservation(*args)

        def capture_run_index(*args):
            completion_reasons.append(args[6])
            return original_run_index(*args)

        def capture_generation(*args):
            generation_call["plan"] = args[1]
            generation_call["payload"] = original_generation(*args)
            return generation_call["payload"]

        with (
            mock.patch.object(
                formal_records,
                "_reservation_payload",
                side_effect=capture_reservation,
            ),
            mock.patch.object(
                formal_records,
                "_run_index_payload",
                side_effect=capture_run_index,
            ),
            mock.patch.object(
                formal_records,
                "_generation_index_payload",
                side_effect=capture_generation,
            ),
        ):
            preflight_v2.evaluate_capacity(
                logical_slots=contract.logical_slots,
                source_authorities=contract.source_authorities,
                formal_limits=preflight_v2.FROZEN_FORMAL_LIMITS,
                artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
            )

        self.assertEqual(set(completion_reasons), {"c" * 64})
        plan = generation_call["plan"]
        self.assertEqual(len(plan.replacements), 1)
        source_run_id, target_run_id = plan.replacements[0]
        self.assertIn(source_run_id, plan.excluded_run_ids)
        self.assertIn(target_run_id, plan.included_run_ids)
        source = reservations[source_run_id]
        target = reservations[target_run_id]
        self.assertEqual(source.attempt, 1)
        self.assertEqual(target.attempt, 2)
        self.assertEqual(
            (
                source.task_id,
                source.arm,
                source.trial_descriptor_digest,
            ),
            (
                target.task_id,
                target.arm,
                target.trial_descriptor_digest,
            ),
        )
        selected_slot = next(
            slot
            for slot in contract.logical_slots
            if (
                slot.task_id,
                slot.arm,
                slot.trial_descriptor_digest,
            )
            == (
                target.task_id,
                target.arm,
                target.trial_descriptor_digest,
            )
        )
        self.assertEqual(selected_slot.arm, "known_good")
        self.assertEqual(
            (
                target.task_id,
                target.arm,
                target.trial_descriptor_digest,
            ),
            (
                selected_slot.task_id,
                selected_slot.arm,
                selected_slot.trial_descriptor_digest,
            ),
        )
        payload = generation_call["payload"]
        self.assertEqual(payload["included_run_ids"], list(plan.included_run_ids))
        self.assertEqual(payload["excluded_run_ids"], list(plan.excluded_run_ids))
        self.assertEqual(
            payload["replacements"],
            [
                {
                    "source_run_id": source_run_id,
                    "replacement_run_id": target_run_id,
                }
            ],
        )

    def test_capacity_maximizes_over_every_legal_replacement_target(
        self,
    ) -> None:
        contract = self.compile()
        baseline = contract.capacity
        slots = list(contract.logical_slots)
        self.assertEqual(slots[0].arm, "incumbent")
        self.assertEqual(slots[1].arm, "known_good")
        slots[0], slots[1] = slots[1], slots[0]

        original_encoder = preflight_v2._capacity_replacement_entries
        with mock.patch.object(
            preflight_v2,
            "_capacity_replacement_entries",
            wraps=original_encoder,
        ) as encoder:
            reordered = preflight_v2.evaluate_capacity(
                logical_slots=slots,
                source_authorities=contract.source_authorities,
                formal_limits=preflight_v2.FROZEN_FORMAL_LIMITS,
                artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
            )

        self.assertEqual(encoder.call_count, 122)
        self.assertEqual(
            {
                call.kwargs["slot"].slot_id
                for call in encoder.call_args_list
            },
            {slot.slot_id for slot in slots},
        )
        self.assertEqual(reordered.total_bytes, baseline.total_bytes)
        self.assertEqual(
            reordered.largest_artifact_bytes,
            baseline.largest_artifact_bytes,
        )

    def test_real_publisher_size_matches_codec_for_escaped_nested_value(
        self,
    ) -> None:
        contract = self.compile()
        manifest = preflight_v2._capacity_manifest(
            contract.source_authorities,
            preflight_v2.ARTIFACT_VALUE_LIMITS,
        )
        value = {
            "escaped": "quote=\" slash=\\ newline=\n snowman=☃",
            "nested": [{"enabled": True, "items": [1, 2, None]}],
        }
        with tempfile.TemporaryDirectory() as temporary:
            handle = formal_namespace.provision_formal_root(
                Path(temporary) / "formal"
            )
            try:
                suite_entry = formal_namespace.publish_suite_manifest(
                    handle,
                    manifest,
                )
                self.assertEqual(
                    suite_entry.size,
                    len(canonical_bytes(manifest.to_json())),
                )
                run_id = "codec-parity"
                lease = formal_namespace.reserve_run(
                    handle,
                    manifest.generation,
                    run_id,
                    formal_namespace.RunReservation(
                        task_id="K-C04",
                        arm="known_good",
                        attempt=1,
                        trial_descriptor_digest=digest_value(
                            {"codec": "parity"}
                        ),
                    ),
                )
                entry = formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "escaped-nested",
                    "run_artifact",
                    value,
                )
                expected = formal_records._artifact_payload(
                    manifest,
                    manifest.generation,
                    run_id,
                    "escaped-nested",
                    "run_artifact",
                    value,
                )
                self.assertEqual(
                    entry.size,
                    len(canonical_bytes(expected)),
                )
            finally:
                handle.close()


if __name__ == "__main__":
    unittest.main()
