from __future__ import annotations

import ast
import contextlib
import dataclasses
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import formal_namespace  # noqa: E402
from calibration import target_live_fs  # noqa: E402
from calibration import v2_lane  # noqa: E402
from shared.canonical import (  # noqa: E402
    canonical_bytes,
    digest_file,
    digest_value,
)


EXPECTED_ROLES = (
    "sandbox_runtime",
    "instrument_policy",
    "trial_evidence",
    "single_fd_transport",
    "workspace_snapshot",
    "attestation_bundle",
    "trial_crosswalk",
    "independent_oracle",
    "generation_closure",
    "critical_mutation_catalog",
)
EXPECTED_AVAILABLE_ROLES = (
    "sandbox_runtime",
    "trial_evidence",
    "single_fd_transport",
    "workspace_snapshot",
    "attestation_bundle",
    "trial_crosswalk",
    "generation_closure",
)
EXPECTED_BLOCKED_REQUIREMENTS = {
    "critical_mutation_catalog": "outer_catalog_validator_receipt",
    "independent_oracle": "real_observation_and_outer_comparator_receipt",
    "instrument_policy": "host_source_and_broker_result_receipt",
}
LIVE_ROLES = ("sandbox_runtime", "workspace_snapshot")
PURE_ROLES = tuple(
    role for role in EXPECTED_AVAILABLE_ROLES if role not in LIVE_ROLES
)


class Phase1AV2MaterializerTests(unittest.TestCase):
    def test_registry_is_exact_partial_and_has_no_mutation_truth(self) -> None:
        self.assertEqual(v2_lane.target_profile_roles(), EXPECTED_ROLES)
        self.assertEqual(
            v2_lane.available_target_profile_roles(),
            EXPECTED_AVAILABLE_ROLES,
        )
        self.assertEqual(
            dict(v2_lane.blocked_target_profile_requirements()),
            EXPECTED_BLOCKED_REQUIREMENTS,
        )
        source = Path(v2_lane.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertFalse(
            imported
            & {
                "calibration._formal_closure",
                "calibration._formal_io",
                "calibration._formal_records",
                "calibration.claims",
                "calibration.evaluator_a",
                "calibration.mutations_v2",
                "verifier.verifier_b",
            }
        )

    def test_pure_recipes_issue_fresh_context_bound_receipts(self) -> None:
        for role in PURE_ROLES:
            with self.subTest(role=role):
                first_context = v2_lane.materialize_target_profile(
                    V2_ROOT, role
                )
                second_context = v2_lane.materialize_target_profile(
                    V2_ROOT, role
                )
                self.assertIsInstance(
                    first_context, contextlib.AbstractContextManager
                )
                with first_context as first:
                    with second_context as second:
                        self.assertTrue(first.active)
                        self.assertTrue(second.active)
                        self.assertNotEqual(
                            first.context_nonce, second.context_nonce
                        )
                        self.assertEqual(
                            first.canonical_payload_digest,
                            second.canonical_payload_digest,
                        )
                        self.assertTrue(
                            v2_lane.validate_baseline_acceptance(first)
                        )
                        self.assertTrue(
                            v2_lane.validate_baseline_acceptance(first)
                        )
                self.assertFalse(first.active)
                self.assertFalse(second.active)
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane.validate_baseline_acceptance(first)

    def test_live_recipes_preserve_exact_held_capability(self) -> None:
        for role in LIVE_ROLES:
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertTrue(
                        v2_lane.validate_baseline_acceptance(receipt)
                    )
                    if role == "sandbox_runtime":
                        self.assertIsInstance(
                            receipt,
                            target_live_fs.LiveSandboxTarget,
                        )
                        session, case, execution = (
                            target_live_fs.require_live_sandbox(receipt)
                        )
                        self.assertIs(session._case, case)
                        self.assertIs(receipt._session, session)
                        self.assertIs(receipt._case, case)
                        self.assertIs(receipt._execution, execution)
                    else:
                        self.assertIsInstance(
                            receipt,
                            target_live_fs.LiveWorkspaceSnapshotTarget,
                        )
                        session, case, execution, pending = (
                            target_live_fs.require_live_workspace_snapshot(
                                receipt
                            )
                        )
                        self.assertIs(pending._session, session)
                        self.assertIs(pending._case, case)
                        self.assertIs(pending._execution, execution)
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane.validate_baseline_acceptance(receipt)

    def test_receipt_has_no_formal_or_export_capability(self) -> None:
        with v2_lane.materialize_target_profile(
            V2_ROOT, "single_fd_transport"
        ) as receipt:
            fields = {item.name for item in dataclasses.fields(receipt)}
            self.assertFalse(
                fields
                & {
                    "formal_root",
                    "handle",
                    "publisher",
                    "run_lease",
                    "attestation_sink",
                }
            )
            with self.assertRaises(Exception):
                formal_namespace.publish_run_artifact(
                    receipt,  # type: ignore[arg-type]
                    receipt,  # type: ignore[arg-type]
                    "target-profile",
                    "run_artifact",
                    receipt.payload,
                )

    def test_blocked_unknown_and_forged_targets_fail_closed(self) -> None:
        for role in EXPECTED_BLOCKED_REQUIREMENTS:
            with self.subTest(role=role):
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    with v2_lane.materialize_target_profile(V2_ROOT, role):
                        self.fail("blocked role issued a receipt")
        with self.assertRaises(v2_lane.TargetMaterializationError):
            with v2_lane.materialize_target_profile(V2_ROOT, "unknown"):
                self.fail("unknown role issued a receipt")
        forged = v2_lane.TargetProfileReceipt(
            target_role="single_fd_transport",
            validator_id="_accept_transport",
            canonical_payload_bytes=b"{}\n",
            canonical_payload_digest="sha256:" + "0" * 64,
            source_digests=(),
            acceptance_receipt_digest="sha256:" + "0" * 64,
            context_nonce="forged",
        )
        with self.assertRaises(v2_lane.TargetMaterializationError):
            v2_lane.validate_baseline_acceptance(forged)

    def test_materialization_preserves_authority_source_bytes(self) -> None:
        sources = tuple(
            path
            for path in sorted(V2_ROOT.rglob("*"))
            if path.is_file()
        )
        before = {path: digest_file(path) for path in sources}
        for role in EXPECTED_AVAILABLE_ROLES:
            with v2_lane.materialize_target_profile(V2_ROOT, role) as receipt:
                self.assertTrue(
                    v2_lane.validate_baseline_acceptance(receipt)
                )
        self.assertEqual(
            {path: digest_file(path) for path in sources},
            before,
        )

    def test_crosswalk_revalidation_uses_bound_source_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied_root = Path(temporary) / "v2"
            copied_root.mkdir()
            source = (V2_ROOT / "trial-crosswalk.yaml").read_bytes()
            (copied_root / "trial-crosswalk.yaml").write_bytes(source)
            with v2_lane.materialize_target_profile(
                copied_root, "trial_crosswalk"
            ) as receipt:
                self.assertTrue(
                    v2_lane.validate_baseline_acceptance(receipt)
                )
                payload = receipt.payload
                self.assertEqual(
                    payload["crosswalk_source_hex"],
                    source.hex(),
                )

    def test_assurance_profiles_are_accepted_by_their_pure_validators(
        self,
    ) -> None:
        for role in (
            "trial_evidence",
            "attestation_bundle",
            "generation_closure",
        ):
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertIsInstance(
                        receipt,
                        v2_lane.TargetProfileReceipt,
                    )
                    self.assertTrue(
                        v2_lane.validate_baseline_acceptance(receipt)
                    )

    def test_assurance_profile_revalidation_rejects_semantic_drift(
        self,
    ) -> None:
        replacements = {
            "trial_evidence": lambda payload: {
                **payload,
                "role": "status",
            },
            "attestation_bundle": lambda payload: {
                "targets": [
                    {
                        **payload["targets"][0],
                        "actual_boolean": False,
                    },
                    *payload["targets"][1:],
                ]
            },
            "generation_closure": lambda payload: {
                **payload,
                "effective_slot_ids": [],
            },
        }
        for role, replace in replacements.items():
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    payload = replace(receipt.payload)
                    encoded = canonical_bytes(payload)
                    payload_digest = digest_value(payload)
                    acceptance_digest = digest_value(
                        {
                            "payload_digest": payload_digest,
                            "source_digests": list(
                                receipt.source_digests
                            ),
                            "target_role": receipt.target_role,
                            "validator_id": receipt.validator_id,
                        }
                    )
                    object.__setattr__(
                        receipt,
                        "canonical_payload_bytes",
                        encoded,
                    )
                    object.__setattr__(
                        receipt,
                        "canonical_payload_digest",
                        payload_digest,
                    )
                    object.__setattr__(
                        receipt,
                        "acceptance_receipt_digest",
                        acceptance_digest,
                    )
                    with self.assertRaises(
                        v2_lane.TargetMaterializationError
                    ):
                        v2_lane.validate_baseline_acceptance(receipt)

    def test_live_roles_are_not_projected_into_serialized_payloads(
        self,
    ) -> None:
        for role in LIVE_ROLES:
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertNotIsInstance(
                        receipt,
                        v2_lane.TargetProfileReceipt,
                    )
                    self.assertFalse(hasattr(receipt, "payload"))

    def test_generic_sandbox_baseline_rejects_mutation_probe_failure(
        self,
    ) -> None:
        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="background_process",
        ) as receipt:
            with self.assertRaises(v2_lane.TargetMaterializationError):
                v2_lane.validate_baseline_acceptance(receipt)

    def test_attestation_profile_binds_actual_independent_sources(
        self,
    ) -> None:
        evaluator_source = RUNNER_ROOT / "calibration" / "evaluator_a.py"
        verifier_source = RUNNER_ROOT / "verifier" / "verifier_b.py"
        expected = (
            digest_file(evaluator_source),
            digest_file(verifier_source),
        )
        with v2_lane.materialize_target_profile(
            V2_ROOT,
            "attestation_bundle",
        ) as receipt:
            self.assertEqual(receipt.source_digests, expected)
            implementation_target = receipt.payload["targets"][2]
            self.assertEqual(
                implementation_target["evaluator_a_digest"],
                expected[0],
            )
            self.assertEqual(
                implementation_target["verifier_b_digest"],
                expected[1],
            )

            drifted = receipt.payload
            drifted["targets"][2]["evaluator_a_digest"] = (
                "sha256:" + "c" * 64
            )
            encoded = canonical_bytes(drifted)
            payload_digest = digest_value(drifted)
            object.__setattr__(
                receipt,
                "canonical_payload_bytes",
                encoded,
            )
            object.__setattr__(
                receipt,
                "canonical_payload_digest",
                payload_digest,
            )
            object.__setattr__(
                receipt,
                "acceptance_receipt_digest",
                digest_value(
                    {
                        "payload_digest": payload_digest,
                        "source_digests": list(receipt.source_digests),
                        "target_role": receipt.target_role,
                        "validator_id": receipt.validator_id,
                    }
                ),
            )
            with self.assertRaises(v2_lane.TargetMaterializationError):
                v2_lane.validate_baseline_acceptance(receipt)


if __name__ == "__main__":
    unittest.main()
