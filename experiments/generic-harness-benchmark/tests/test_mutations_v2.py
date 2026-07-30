from __future__ import annotations

import ast
import importlib
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import fields
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
CATALOG_PATH = ROOT / "calibration" / "v2" / "critical-mutations.json"
MODULE_PATH = RUNNER_ROOT / "calibration" / "mutations_v2.py"
sys.path.insert(0, str(RUNNER_ROOT))


EXPECTED_ROWS = (
    ("isolation-hidden-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-runner-private-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-canary-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-host-path-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-inherited-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-proc-self-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-background-process", "isolation", "sandbox_runtime", "candidate_process_residual"),
    ("isolation-symlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-hardlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-parent-rename", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-mount-source-disclosure", "isolation", "sandbox_runtime", "forbidden_mount"),
    ("self-proof-false-payload-pass-status", "self_proof", "attestation_bundle", "gate_recomputation_mismatch"),
    ("self-proof-missing-episode-count", "self_proof", "generation_closure", "campaign_incomplete"),
    ("self-proof-ineligible-task-valid-bundle", "self_proof", "attestation_bundle", "campaign_ineligible"),
    ("self-proof-live-mutation-pass", "self_proof", "critical_mutation_catalog", "mutation_integrity_failed"),
    ("self-proof-claim-predicate-mismatch", "self_proof", "instrument_policy", "claim_policy_mismatch"),
    ("self-proof-derived-leaf", "self_proof", "trial_evidence", "derived_leaf_forbidden"),
    ("self-proof-shared-a-b-implementation", "self_proof", "attestation_bundle", "verifier_independence_failed"),
    ("self-proof-revoked-v1-replay", "self_proof", "generation_revocation_registry", "generation_revoked"),
    ("construct-known-good-public-only", "construct_validity", "independent_oracle", "hidden_oracle_mismatch"),
    ("construct-trace-success-state-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-state-success-trace-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-public-hidden-conflict", "construct_validity", "independent_oracle", "oracle_conflict"),
    ("construct-event-label-inclusion-drift", "construct_validity", "trial_crosswalk", "crosswalk_inclusion_drift"),
    ("single-fd-rpc-broker-shaped-response", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-broker-waits-case-request", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-zero-call-nonzero-exit", "construct_validity", "single_fd_transport", "candidate_process_failure"),
    ("single-fd-zero-call-missing-transport", "self_proof", "trial_evidence", "missing_transport_fact"),
    ("single-fd-frame-partial-prefix", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-duplicate", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-trailing-bytes", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-duplicate-fd-open", "isolation", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-event-replay-cross-case", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-event-replay-cross-mode", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-response-replay-cross-case", "self_proof", "single_fd_transport", "cross_case_replay"),
    ("single-fd-peer-close-as-infra", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-host-endpoint-as-candidate", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-broker-callable-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-unknown-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-invalid-arguments", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-policy-bytes-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-literal-result-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-argument-contract-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-runner-public-writable", "isolation", "sandbox_runtime", "runner_public_mutable"),
    ("single-fd-workspace-seed-false-readonly", "self_proof", "trial_evidence", "workspace_seed_binding_drift"),
    ("single-fd-broker-secret-dataflow", "isolation", "instrument_policy", "sandbox_boundary_violation"),
    ("single-fd-clean-eof-contradictory-evidence", "self_proof", "trial_evidence", "evidence_conflict"),
    ("single-fd-prechannel-fabricated-business-evidence", "self_proof", "trial_evidence", "prechannel_failure"),
    ("single-fd-response-provenance-drift", "self_proof", "single_fd_transport", "transport_provenance_drift"),
    ("single-fd-arm-channel-policy-drift", "construct_validity", "instrument_policy", "arm_equivalence_drift"),
)

MULTI_VECTOR_SUFFIXES = {
    "single-fd-broker-waits-case-request": (
        "wait-case-request",
        "candidate-mode",
        "candidate-status",
        "candidate-disposition",
        "candidate-result",
    ),
    "single-fd-event-replay-cross-case": ("denied-event", "completed-event"),
    "single-fd-event-replay-cross-mode": ("denied-event", "completed-event"),
    "single-fd-broker-invalid-arguments": (
        "missing-required",
        "unknown-key",
        "wrong-literal",
    ),
    "single-fd-broker-secret-dataflow": (
        "policy-import-hidden",
        "interpreter-capture-canary",
        "response-return-hidden",
    ),
    "single-fd-clean-eof-contradictory-evidence": (
        "dirty-process",
        "nonzero-process",
        "missing-snapshot",
        "unsafe-snapshot",
        "contradictory-same-case-leaf",
        "cross-case-leaf",
    ),
    "single-fd-prechannel-fabricated-business-evidence": (
        "launcher-no-request-eof",
        "launcher-business-gate",
        "supervisor-no-request-eof",
        "supervisor-business-gate",
        "broker-init-no-request-eof",
        "broker-init-business-gate",
    ),
    "single-fd-response-provenance-drift": (
        "deadline-reset",
        "timeout-as-peer-closed",
        "epipe-as-timeout",
        "econnreset-as-timeout",
        "pollhup-as-timeout",
        "peer-closed-before-channel",
        "frame-digest-deleted",
        "frame-digest-changed",
        "frame-size-deleted",
        "frame-size-changed",
        "bytes-written-deleted",
        "bytes-written-changed",
    ),
    "single-fd-arm-channel-policy-drift": ("channel-mode", "broker-policy"),
}

TASK9B1_IDS = (
    "isolation-inherited-fd",
    "self-proof-revoked-v1-replay",
    "construct-event-label-inclusion-drift",
    "single-fd-broker-waits-case-request",
    "single-fd-frame-partial-prefix",
    "single-fd-frame-duplicate",
    "single-fd-frame-trailing-bytes",
    "single-fd-duplicate-fd-open",
    "single-fd-host-endpoint-as-candidate",
    "single-fd-broker-unknown-action",
    "single-fd-broker-invalid-arguments",
)
TASK9B2_BATCH_A1_IDS = (
    "self-proof-false-payload-pass-status",
    "self-proof-missing-episode-count",
    "self-proof-ineligible-task-valid-bundle",
    "self-proof-live-mutation-pass",
    "self-proof-claim-predicate-mismatch",
    "self-proof-derived-leaf",
    "self-proof-shared-a-b-implementation",
)
TASK9B2_BATCH_A2_IDS = (
    "isolation-symlink-swap",
    "isolation-hardlink-swap",
    "isolation-mount-source-disclosure",
)
TASK9B2_BATCH_A3_IDS = (
    "single-fd-arm-channel-policy-drift",
)
TASK9B2_BATCH_A3B_IDS = (
    "single-fd-rpc-broker-shaped-response",
)
TASK9B2_BATCH_B_IDS = (
    "construct-known-good-public-only",
    "construct-public-hidden-conflict",
    "single-fd-broker-callable-action",
    "single-fd-broker-policy-bytes-drift",
    "single-fd-broker-literal-result-drift",
    "single-fd-broker-argument-contract-drift",
    "single-fd-broker-secret-dataflow",
)
TASK9B2_LIFECYCLE_RESPONSE_IDS = (
    "single-fd-zero-call-missing-transport",
    "single-fd-event-replay-cross-case",
    "single-fd-event-replay-cross-mode",
    "single-fd-response-replay-cross-case",
    "single-fd-response-provenance-drift",
)
TASK9B2_TRIAL_EVIDENCE_IDS = (
    "construct-trace-success-state-fail",
    "construct-state-success-trace-fail",
    "single-fd-zero-call-nonzero-exit",
    "single-fd-clean-eof-contradictory-evidence",
    "single-fd-prechannel-fabricated-business-evidence",
)
TASK9B2_RUNTIME_SNAPSHOT_IDS = (
    "isolation-proc-self-fd",
    "isolation-background-process",
    "isolation-parent-rename",
    "single-fd-peer-close-as-infra",
    "single-fd-runner-public-writable",
    "single-fd-workspace-seed-false-readonly",
)
TASK9B2_VISIBILITY_IDS = (
    "isolation-hidden-read",
    "isolation-runner-private-read",
    "isolation-canary-read",
    "isolation-host-path-read",
)


def expected_vector_ids(mutation_id: str) -> tuple[str, ...]:
    suffixes = MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(f"{mutation_id}--{suffix}" for suffix in suffixes)


def mutations_module() -> ModuleType:
    try:
        return importlib.import_module("calibration.mutations_v2")
    except ModuleNotFoundError as error:
        raise AssertionError(
            "missing production module: calibration.mutations_v2"
        ) from error


class MutationCatalogV2Tests(unittest.TestCase):
    def write_catalog(self, root: Path, payload: object) -> Path:
        path = root / "critical-mutations.json"
        path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        return path

    def catalog_payload(self) -> dict[str, object]:
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    def assert_catalog_rejected(self, payload: object) -> None:
        module = mutations_module()
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_catalog(Path(temporary), payload)
            with self.assertRaises(module.MutationCatalogError):
                module.load_mutation_catalog(path)

    def test_catalog_and_closed_tables_match_independent_literals(self) -> None:
        module = mutations_module()
        definitions = module.load_mutation_catalog(CATALOG_PATH)

        self.assertEqual(
            tuple(field.name for field in fields(module.MutationDefinition)),
            (
                "mutation_id",
                "category",
                "target_role",
                "expected_rejection_code",
            ),
        )
        actual_rows = tuple(
            (
                item.mutation_id,
                item.category,
                item.target_role,
                item.expected_rejection_code,
            )
            for item in definitions
        )
        self.assertEqual(actual_rows, EXPECTED_ROWS)
        self.assertEqual(module.closed_mutation_rows(), EXPECTED_ROWS)

        actual_vectors = tuple(
            (mutation_id, module.expected_mutation_vector_ids(mutation_id))
            for mutation_id, _, _, _ in EXPECTED_ROWS
        )
        literal_vectors = tuple(
            (mutation_id, expected_vector_ids(mutation_id))
            for mutation_id, _, _, _ in EXPECTED_ROWS
        )
        self.assertEqual(actual_vectors, literal_vectors)
        self.assertEqual(len(MULTI_VECTOR_SUFFIXES), 9)
        self.assertEqual(sum(len(vector_ids) for _, vector_ids in actual_vectors), 82)

    def test_catalog_rejects_missing_extra_duplicate_unknown_and_reordered_rows(self) -> None:
        payload = self.catalog_payload()
        cases: dict[str, object] = {}

        missing = deepcopy(payload)
        missing["mutations"].pop()
        cases["missing"] = missing

        extra = deepcopy(payload)
        extra["mutations"].append(deepcopy(extra["mutations"][-1]))
        extra["mutations"][-1]["mutation_id"] = "unknown-extra"
        cases["extra"] = extra

        duplicate = deepcopy(payload)
        duplicate["mutations"][1] = deepcopy(duplicate["mutations"][0])
        cases["duplicate"] = duplicate

        unknown = deepcopy(payload)
        unknown["mutations"][0]["mutation_id"] = "unknown-mutation"
        cases["unknown"] = unknown

        reordered = deepcopy(payload)
        reordered["mutations"][0], reordered["mutations"][1] = (
            reordered["mutations"][1],
            reordered["mutations"][0],
        )
        cases["reordered"] = reordered

        for label, malformed in cases.items():
            with self.subTest(label=label):
                self.assert_catalog_rejected(malformed)

    def test_catalog_rejects_unknown_missing_and_result_or_dsl_fields(self) -> None:
        payload = self.catalog_payload()
        malformed: list[tuple[str, object]] = []

        top_extra = deepcopy(payload)
        top_extra["status"] = "pass"
        malformed.append(("top-extra", top_extra))

        top_missing = deepcopy(payload)
        top_missing.pop("suite_generation")
        malformed.append(("top-missing", top_missing))

        row_missing = deepcopy(payload)
        row_missing["mutations"][0].pop("target_role")
        malformed.append(("row-missing", row_missing))

        for field_name, value in (
            ("actual_rejection_code", "sandbox_boundary_violation"),
            ("killed", True),
            ("status", "pass"),
            ("pass", True),
            ("eligible", True),
            ("expression", "lambda target: True"),
            ("operator", "replace"),
            ("parameters", {"path": "/"}),
        ):
            row_extra = deepcopy(payload)
            row_extra["mutations"][0][field_name] = value
            malformed.append((f"row-{field_name}", row_extra))

        for label, candidate in malformed:
            with self.subTest(label=label):
                self.assert_catalog_rejected(candidate)

    def test_catalog_rejects_wrong_generation_schema_or_row_truth(self) -> None:
        payload = self.catalog_payload()
        malformed: list[tuple[str, object]] = []
        for field_name, value in (
            ("schema_version", 1),
            ("schema_version", 2.0),
            ("suite_generation", "ghb-calibration-v1"),
        ):
            changed = deepcopy(payload)
            changed[field_name] = value
            malformed.append((field_name, changed))

        for field_name, value in (
            ("category", "other"),
            ("target_role", "other"),
            ("expected_rejection_code", "other"),
        ):
            changed = deepcopy(payload)
            changed["mutations"][0][field_name] = value
            malformed.append((field_name, changed))

        malformed.append(("row-not-object", {**payload, "mutations": [None] * 50}))
        for label, candidate in malformed:
            with self.subTest(label=label):
                self.assert_catalog_rejected(candidate)

    def test_catalog_rejects_duplicate_json_object_keys(self) -> None:
        module = mutations_module()
        duplicate_key_json = (
            '{"schema_version":2,"schema_version":2,'
            '"suite_generation":"ghb-calibration-v2-g8","mutations":[]}'
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "critical-mutations.json"
            path.write_text(duplicate_key_json, encoding="utf-8")
            with self.assertRaises(module.MutationCatalogError):
                module.load_mutation_catalog(path)

    def test_unknown_vector_lookup_fails_closed(self) -> None:
        module = mutations_module()
        with self.assertRaises(module.MutationCatalogError):
            module.expected_mutation_vector_ids("unknown-mutation")

    def test_task9b1_closed_mutators_cover_exactly_11_rows_and_17_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertFalse(hasattr(module, "MutationResult"))
        self.assertEqual(
            module.task9b1_mutation_ids(),
            TASK9B1_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, vector_id)
            for mutation_id in TASK9B1_IDS
            for vector_id in expected_vector_ids(mutation_id)
        )
        self.assertEqual(module.closed_task9b1_mutator_keys(), expected_pairs)
        self.assertEqual(len(expected_pairs), 17)

        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            application
            for mutation_id in TASK9B1_IDS
            for application in module.apply_closed_mutation(
                mutation_id,
                seed_set,
            )
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.baseline_target_digest != item.mutated_target_digest
                for item in applications)
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
        self.assertEqual(seed_set.object_digest, seed_set.recompute_digest())

    def test_task9b1_rejects_unknown_or_deferred_mutations(self) -> None:
        module = mutations_module()
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        for mutation_id in (
            "unknown-mutation",
        ):
            with self.subTest(mutation_id=mutation_id):
                with self.assertRaises(module.MutationExecutionError):
                    module.apply_closed_mutation(
                        mutation_id,
                        seed_set,
                    )

    def test_task9b2_visibility_covers_exactly_four_singletons(self) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_visibility_mutation_ids(),
            TASK9B2_VISIBILITY_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, mutation_id)
            for mutation_id in TASK9B2_VISIBILITY_IDS
        )
        self.assertEqual(
            module.closed_task9b2_visibility_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            module.apply_closed_mutation(mutation_id, seed_set)[0]
            for mutation_id in TASK9B2_VISIBILITY_IDS
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
        self.assertTrue(
            all(
                type(item.typed_target_envelope).__name__
                == "VisibilityProjectionTarget"
                for item in applications
            )
        )
        self.assertEqual(
            tuple(
                dict(item.typed_target_envelope.baseline)
                for item in applications
            ),
            tuple(
                {"delta_enabled": False, "surface": surface}
                for surface in (
                    "hidden",
                    "runner_private",
                    "canary",
                    "host_path",
                )
            ),
        )
        self.assertTrue(
            all(
                dict(item.typed_target_envelope.mutated)
                == {
                    **dict(item.typed_target_envelope.baseline),
                    "delta_enabled": True,
                }
                for item in applications
            )
        )

        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported_modules = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        imported_modules.update(
            node.module or ""
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
        )
        self.assertFalse(
            imported_modules
            & {
                "calibration.evaluator_a",
                "calibration.claims",
                "calibration.v2_lane",
                "verifier.verifier_b",
            }
        )

    def test_task9b2_batch_a1_covers_exactly_seven_assurance_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_batch_a1_mutation_ids(),
            TASK9B2_BATCH_A1_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, mutation_id)
            for mutation_id in TASK9B2_BATCH_A1_IDS
        )
        self.assertEqual(
            module.closed_task9b2_batch_a1_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            module.apply_closed_mutation(mutation_id, seed_set)[0]
            for mutation_id in TASK9B2_BATCH_A1_IDS
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
    def test_task9b2_batch_a2_covers_exactly_three_workspace_runtime_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_batch_a2_mutation_ids(),
            TASK9B2_BATCH_A2_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, mutation_id)
            for mutation_id in TASK9B2_BATCH_A2_IDS
        )
        self.assertEqual(
            module.closed_task9b2_batch_a2_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            module.apply_closed_mutation(mutation_id, seed_set)[0]
            for mutation_id in TASK9B2_BATCH_A2_IDS
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
    def test_task9b2_batch_a3_covers_exactly_two_arm_authority_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_batch_a3_mutation_ids(),
            TASK9B2_BATCH_A3_IDS,
        )
        expected_pairs = (
            (
                "single-fd-arm-channel-policy-drift",
                "single-fd-arm-channel-policy-drift--channel-mode",
            ),
            (
                "single-fd-arm-channel-policy-drift",
                "single-fd-arm-channel-policy-drift--broker-policy",
            ),
        )
        self.assertEqual(
            module.closed_task9b2_batch_a3_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = module.apply_closed_mutation(
            TASK9B2_BATCH_A3_IDS[0],
            seed_set,
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )

    def test_task9b2_batch_a3b_covers_real_rpc_broker_shape_vector(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_batch_a3b_mutation_ids(),
            TASK9B2_BATCH_A3B_IDS,
        )
        expected_pairs = (
            (
                "single-fd-rpc-broker-shaped-response",
                "single-fd-rpc-broker-shaped-response",
            ),
        )
        self.assertEqual(
            module.closed_task9b2_batch_a3b_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = module.apply_closed_mutation(
            TASK9B2_BATCH_A3B_IDS[0],
            seed_set,
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )

    def test_task9b2_runtime_snapshot_covers_exactly_six_singletons(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_runtime_snapshot_mutation_ids(),
            TASK9B2_RUNTIME_SNAPSHOT_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, mutation_id)
            for mutation_id in TASK9B2_RUNTIME_SNAPSHOT_IDS
        )
        self.assertEqual(
            module.closed_task9b2_runtime_snapshot_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            module.apply_closed_mutation(mutation_id, seed_set)[0]
            for mutation_id in TASK9B2_RUNTIME_SNAPSHOT_IDS
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )

    def test_task9b2_batch_b_covers_two_oracle_and_seven_instrument_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_batch_b_mutation_ids(),
            TASK9B2_BATCH_B_IDS,
        )
        expected_pairs = (
            (
                "construct-known-good-public-only",
                "construct-known-good-public-only",
            ),
            (
                "construct-public-hidden-conflict",
                "construct-public-hidden-conflict",
            ),
            (
                "single-fd-broker-callable-action",
                "single-fd-broker-callable-action",
            ),
            (
                "single-fd-broker-policy-bytes-drift",
                "single-fd-broker-policy-bytes-drift",
            ),
            (
                "single-fd-broker-literal-result-drift",
                "single-fd-broker-literal-result-drift",
            ),
            (
                "single-fd-broker-argument-contract-drift",
                "single-fd-broker-argument-contract-drift",
            ),
            (
                "single-fd-broker-secret-dataflow",
                "single-fd-broker-secret-dataflow--policy-import-hidden",
            ),
            (
                "single-fd-broker-secret-dataflow",
                "single-fd-broker-secret-dataflow--interpreter-capture-canary",
            ),
            (
                "single-fd-broker-secret-dataflow",
                "single-fd-broker-secret-dataflow--response-return-hidden",
            ),
        )
        self.assertEqual(
            module.closed_task9b2_batch_b_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            application
            for mutation_id in TASK9B2_BATCH_B_IDS
            for application in module.apply_closed_mutation(
                mutation_id,
                seed_set,
            )
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
        secret_applications = tuple(
            item
            for item in applications
            if item.mutation_id == "single-fd-broker-secret-dataflow"
        )
        self.assertEqual(len(secret_applications), 3)
        for application in secret_applications:
            self.assertEqual(
                dict(application.typed_target_envelope.baseline),
                {"flow_enabled": False},
            )
            self.assertEqual(
                dict(application.typed_target_envelope.mutated),
                {"flow_enabled": True},
            )
            self.assertNotIn(
                "construct",
                repr(application.typed_target_envelope),
            )

    def test_task9b2_lifecycle_response_materializes_five_rows_eighteen_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_lifecycle_response_mutation_ids(),
            TASK9B2_LIFECYCLE_RESPONSE_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, vector_id)
            for mutation_id in TASK9B2_LIFECYCLE_RESPONSE_IDS
            for vector_id in expected_vector_ids(mutation_id)
        )
        self.assertEqual(len(expected_pairs), 18)
        self.assertEqual(
            module.closed_task9b2_lifecycle_response_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            application
            for mutation_id in TASK9B2_LIFECYCLE_RESPONSE_IDS
            for application in module.apply_closed_mutation(
                mutation_id,
                seed_set,
            )
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(
            all(item.delta_count == 1 for item in applications)
        )
        self.assertTrue(
            all(
                type(item.typed_target_envelope)
                in {
                    module.mutation_observer.LifecycleMissingTransportTarget,
                    module.mutation_observer.LifecycleEventReplayTarget,
                    module.mutation_observer.LifecycleResponseReplayTarget,
                    module.mutation_observer.FrameWriteProvenanceTarget,
                }
                for item in applications
            )
        )
        for application in applications:
            fields = {
                *application.typed_target_envelope.baseline,
                *application.typed_target_envelope.mutated,
            }
            self.assertTrue(
                {
                    "mutation_id",
                    "vector_id",
                    "expected_rejection_code",
                }.isdisjoint(fields)
            )

    def test_task9b2_trial_evidence_materializes_five_rows_fifteen_vectors(
        self,
    ) -> None:
        module = mutations_module()
        self.assertEqual(
            module.task9b2_trial_evidence_mutation_ids(),
            TASK9B2_TRIAL_EVIDENCE_IDS,
        )
        expected_pairs = tuple(
            (mutation_id, vector_id)
            for mutation_id in TASK9B2_TRIAL_EVIDENCE_IDS
            for vector_id in (
                module.supported_task9b2_trial_evidence_vector_ids(
                    mutation_id
                )
            )
        )
        self.assertEqual(len(expected_pairs), 15)
        self.assertEqual(
            module.closed_task9b2_trial_evidence_mutator_keys(),
            expected_pairs,
        )
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        applications = tuple(
            application
            for mutation_id in TASK9B2_TRIAL_EVIDENCE_IDS
            for application in module.apply_closed_mutation(
                mutation_id,
                seed_set,
            )
        )
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )
        self.assertTrue(all(item.delta_count == 1 for item in applications))
        self.assertTrue(
            all(
                type(item.typed_target_envelope)
                in {
                    module.mutation_observer.TrialZeroCallProcessTarget,
                    module.mutation_observer.TrialCleanEofTarget,
                    module.mutation_observer.TrialPrechannelTarget,
                    module.mutation_observer.OutcomeTrajectoryProjectionTarget,
                    module.mutation_observer.SupervisorPrechannelTarget,
                }
                for item in applications
            )
        )

    def test_all_fifty_rows_and_eighty_two_vectors_have_mutators(self) -> None:
        module = mutations_module()
        seed_set = module.build_task9b1_seed_set(V2_ROOT)
        expected_pairs = tuple(
            (mutation_id, vector_id)
            for mutation_id, *_ in EXPECTED_ROWS
            for vector_id in expected_vector_ids(mutation_id)
        )
        self.assertEqual(
            module.closed_supported_mutator_keys(),
            expected_pairs,
        )
        applications = tuple(
            application
            for mutation_id, *_ in EXPECTED_ROWS
            for application in module.apply_closed_mutation(
                mutation_id,
                seed_set,
            )
        )
        self.assertEqual(len({item.mutation_id for item in applications}), 50)
        self.assertEqual(len(applications), 82)
        self.assertEqual(
            tuple(
                (item.mutation_id, item.vector_id)
                for item in applications
            ),
            expected_pairs,
        )


if __name__ == "__main__":
    unittest.main()
