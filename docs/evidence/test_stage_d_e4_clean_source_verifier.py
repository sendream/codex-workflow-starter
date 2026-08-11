from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = Path(__file__).resolve().parent
if str(EVIDENCE_DIR) not in sys.path:
    sys.path.insert(0, str(EVIDENCE_DIR))
FREEZE = "25d0b3d7dfcffd992a535f017f5e8f565d64ad79"
FREEZE_TREE = "e6e50111dc79bffd3b73b6188174bcc68e5faf28"
SCOPE_BASE = "7534f461f8c5a5d69c7bd88b5d33c63c0bcb44f6"
SCOPE_BASE_TREE = "99a492977565890e1dd11c70bb2da09822b75ee1"
BASELINE = "a403161c9a8275b8202a2bbca39edc70711b1736"
BASELINE_TREE = "dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3"


def _verifier():
    try:
        import stage_d_e4_clean_source_verifier as verifier
    except ModuleNotFoundError:
        raise AssertionError(
            "Task10 independent clean-source verifier is missing"
        ) from None
    return verifier


class StageDE4CleanSourceVerifierTests(unittest.TestCase):
    def test_missing_receipt_or_review_never_opens_push_gate(self) -> None:
        verifier = _verifier()
        complete = {
            "binding_verified": True,
            "source_manifest_verified": True,
            "test_receipt_verified": True,
        }
        review = {
            "verdict": "PASS",
            "eligible_to_request_separate_push_authorization": True,
        }

        self.assertFalse(verifier.push_gate_eligible(None, review))
        self.assertFalse(verifier.push_gate_eligible(complete, None))
        incomplete = dict(complete)
        incomplete["test_receipt_verified"] = False
        self.assertFalse(verifier.push_gate_eligible(incomplete, review))

    def test_raw_git_recompute_matches_exact_task9_freeze(self) -> None:
        verifier = _verifier()
        result = verifier.recompute_freeze(
            ROOT,
            freeze_commit=FREEZE,
            freeze_tree=FREEZE_TREE,
            scope_base_commit=SCOPE_BASE,
            scope_base_tree=SCOPE_BASE_TREE,
            reviewed_baseline_commit=BASELINE,
            reviewed_baseline_tree=BASELINE_TREE,
        )

        self.assertEqual(result["binding"]["freeze_commit_oid"], FREEZE)
        self.assertEqual(result["binding"]["freeze_tree_oid"], FREEZE_TREE)
        self.assertEqual(
            result["binding"]["baseline_closure_digest"],
            "sha256:870ab86a17d816d4a211a9141d34913670e89558114d6212f3d5299f348cc63b",
        )
        self.assertEqual(
            result["binding"]["selector_change_digest"],
            "sha256:8f9677b939aeb09eac29145227484ea8675e8ae742a60a276c25928ea6d26b31",
        )
        self.assertEqual(
            result["binding"]["post_switch_closure_digest"],
            "sha256:caa109cf9b4d029ec54007ec262cfdd0c1612220722f81aab9e7490921331f46",
        )
        self.assertEqual(result["immutable_owner_count"], 7)
        self.assertEqual(result["selector_owner_count"], 4)

        mutated = copy.deepcopy(result["tracked_freeze"])
        mutated["task9_post_switch_protocol_closure_digest"] = (
            "sha256:" + "0" * 64
        )
        with self.assertRaises(verifier.VerificationError):
            verifier.validate_tracked_freeze_payload(
                mutated,
                baseline_record=result["baseline_record"],
                baseline_digest=result["binding"]["baseline_closure_digest"],
                selector_record=result["selector_record"],
                selector_digest=result["binding"]["selector_change_digest"],
                post_record=result["post_switch_record"],
                post_digest=result["binding"]["post_switch_closure_digest"],
                baseline_commit=BASELINE,
                baseline_tree=BASELINE_TREE,
            )

    def test_manifest_and_receipt_byte_mutations_are_rejected(self) -> None:
        verifier = _verifier()
        manifest = {
            "record_type": "stage_d_e4_clean_source_evidence_v1",
            "schema_version": 1,
            "freeze_commit_oid": FREEZE,
            "freeze_tree_oid": FREEZE_TREE,
            "clean_checkout": {
                "detached_head": True,
                "git_status_clean": True,
                "local_branch_count": 0,
                "remote_count": 0,
            },
            "binding_digest": "sha256:" + "1" * 64,
            "source_digest": "sha256:" + "2" * 64,
            "test_receipt_digest": "sha256:" + "3" * 64,
            "test_count": 845,
            "executed_count": 843,
            "skip_count": 2,
            "procedure_boundary": {
                "local_clone_only": True,
                "network_actions": 0,
                "push_actions": 0,
                "authority_actions": 0,
                "provider_calls": 0,
                "model_calls": 0,
                "canary_runs": 0,
                "screen_runs": 0,
            },
        }
        manifest["digest"] = verifier.digest_without_self(manifest)
        payload = verifier.canonical_json_bytes(manifest)
        verifier.validate_source_manifest_bytes(payload)
        changed = bytearray(payload)
        changed[-2] = ord("0") if changed[-2] != ord("0") else ord("1")
        with self.assertRaises(verifier.VerificationError):
            verifier.validate_source_manifest_bytes(bytes(changed))

        receipt_path = ROOT / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json"
        receipt = json.loads(receipt_path.read_bytes())
        verifier.validate_test_receipt_bytes(receipt_path.read_bytes())
        receipt["test_count"] += 1
        mutated_receipt = json.dumps(
            receipt,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        with self.assertRaises(verifier.VerificationError):
            verifier.validate_test_receipt_bytes(mutated_receipt)

    def test_binding_rejects_wrong_freeze_and_own_identity(self) -> None:
        verifier = _verifier()
        binding = verifier.recompute_freeze(
            ROOT,
            freeze_commit=FREEZE,
            freeze_tree=FREEZE_TREE,
            scope_base_commit=SCOPE_BASE,
            scope_base_tree=SCOPE_BASE_TREE,
            reviewed_baseline_commit=BASELINE,
            reviewed_baseline_tree=BASELINE_TREE,
        )["binding"]
        verifier.validate_binding(binding, expected_freeze_commit=FREEZE)

        wrong = dict(binding)
        wrong["freeze_tree_oid"] = "0" * 40
        with self.assertRaises(verifier.VerificationError):
            verifier.validate_binding(wrong, expected_freeze_commit=FREEZE)

        nested = {"binding": binding, "evidence_commit_oid": "f" * 40}
        with self.assertRaises(verifier.VerificationError):
            verifier.reject_own_identity(nested, "f" * 40, "e" * 40)

    def test_stage_d_digests_ignore_unrelated_executable_blobs(self) -> None:
        verifier = _verifier()
        source_digest = verifier._stage_d_source_digest(ROOT, FREEZE_TREE)
        test_digest = verifier._test_tree_digest(ROOT, FREEZE_TREE)

        self.assertRegex(source_digest, r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(test_digest, r"^sha256:[0-9a-f]{64}$")

    def test_current_evidence_package_is_cross_bound(self) -> None:
        verifier = _verifier()
        self.assertTrue(
            hasattr(verifier, "verify_evidence_package"),
            "Task10 evidence package has no independent cross-binding gate",
        )
        result = verifier.verify_evidence_package(
            ROOT,
            binding_path=ROOT
            / "docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json",
            manifest_path=ROOT
            / "docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json",
            receipt_path=ROOT
            / "docs/evidence/20260811-ghb-stage-d-e4-test-receipt.json",
            replay_receipt=False,
        )
        self.assertEqual(
            result,
            {
                "binding_verified": True,
                "source_manifest_verified": True,
                "test_receipt_verified": True,
            },
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
