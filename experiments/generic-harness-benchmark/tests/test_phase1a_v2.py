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
from calibration import v2_lane  # noqa: E402
from shared.canonical import digest_file  # noqa: E402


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
    "single_fd_transport",
    "trial_crosswalk",
)
EXPECTED_BLOCKED_REQUIREMENTS = {
    "attestation_bundle": "outer_attestation_validator_receipt",
    "critical_mutation_catalog": "outer_catalog_validator_receipt",
    "generation_closure": "outer_closure_validator_receipt",
    "independent_oracle": "real_observation_and_outer_comparator_receipt",
    "instrument_policy": "host_source_and_broker_result_receipt",
    "sandbox_runtime": "live_namespace_and_process_receipt",
    "trial_evidence": "live_gate_bundle_receipt",
    "workspace_snapshot": "held_workspace_root_receipt",
}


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

    def test_available_recipes_issue_fresh_context_bound_receipts(self) -> None:
        for role in EXPECTED_AVAILABLE_ROLES:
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


if __name__ == "__main__":
    unittest.main()
