from __future__ import annotations

import copy
import hashlib
import sys
import unittest
from pathlib import Path


RUNNER_ROOT = Path(__file__).resolve().parents[1] / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration import raw_case_facts_v2  # noqa: E402
from shared.canonical import canonical_bytes  # noqa: E402
from verifier import raw_case_facts_b_v2  # noqa: E402


class RawCaseFactsV2Tests(unittest.TestCase):
    def test_a_and_b_generate_the_frozen_maximum_witness(self) -> None:
        a = raw_case_facts_v2.maximum_witness()
        b = raw_case_facts_b_v2.maximum_witness()
        self.assertEqual(canonical_bytes(a), canonical_bytes(b))
        self.assertEqual(len(canonical_bytes(a)), 1_633_805)
        self.assertEqual(len(canonical_bytes(a["workspace"])), 1_108_406)
        self.assertEqual(
            a["workspace"]["tree_digest"],
            "sha256:856fee464253db109052ccf329cc1b5fae0225460364a29caf4dffdcec14c159",
        )
        self.assertEqual(
            a["artifact_digest"],
            "sha256:46e90dee3aceb8f3a73734b6a087df8ac0208a8dfd2cf2751036f9cb0eba1e37",
        )
        self.assertEqual(raw_case_facts_v2.validate_raw_case_facts(a), a)
        self.assertEqual(raw_case_facts_b_v2.validate_raw_case_facts(a), a)

    def test_complete_record_rejects_every_one_byte_limit_overflow(self) -> None:
        value = raw_case_facts_v2.maximum_witness()
        mutations = []
        for channel in ("candidate_result", "stdout", "stderr"):
            changed = copy.deepcopy(value)
            changed["channels"][channel]["byte_count"] += 1
            mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["workspace"]["content_byte_count"] += 1
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["workspace"]["entries"].append(
            copy.deepcopy(changed["workspace"]["entries"][-1])
        )
        changed["workspace"]["entry_count"] += 1
        mutations.append(changed)
        changed = copy.deepcopy(value)
        changed["workspace"]["entries"][0]["relative_path"] += "x"
        mutations.append(changed)
        for index, mutation in enumerate(mutations):
            mutation["artifact_digest"] = raw_case_facts_v2.artifact_digest(
                mutation
            )
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    raw_case_facts_v2.validate_raw_case_facts(mutation)
                with self.assertRaises(ValueError):
                    raw_case_facts_b_v2.validate_raw_case_facts(mutation)

    def test_failure_union_contains_no_partial_content_or_sentinel_capture(self) -> None:
        failure = raw_case_facts_v2.build_failure_record(
            generation="ghb-calibration-v2-g10",
            run_id="run-1",
            task_id="K-O01",
            case_id="K-O01-adversarial",
            case_identity_digest="sha256:" + "1" * 64,
            process_fact_digest="sha256:" + "2" * 64,
            snapshot_fact_digest="sha256:" + "3" * 64,
            failure_reason_code="stdout_limit_exceeded",
            candidate_result_capture={
                "availability": "available",
                "source": "rpc_payload",
                "byte_count": 2,
                "sha256": "sha256:" + "4" * 64,
            },
            observed_counts={
                "maximum_depth": 0,
                "maximum_path_bytes": 0,
                "stderr_bytes": 0,
                "stdout_bytes": 131073,
                "workspace_entries": 0,
                "workspace_regular_content_bytes": 0,
            },
            observed_digests={
                "stderr_sha256": "sha256:" + "5" * 64,
                "stdout_sha256": "sha256:" + "6" * 64,
                "workspace_observation_sha256": "sha256:" + "7" * 64,
            },
            first_offending_path_sha256=None,
            first_offending_object_kind=None,
        )
        self.assertEqual(raw_case_facts_v2.validate_raw_case_facts(failure), failure)
        self.assertEqual(raw_case_facts_b_v2.validate_raw_case_facts(failure), failure)
        for field, injected in (
            ("channels", {}),
            ("content_base64", "eA=="),
            ("bytes_base64", "eA=="),
        ):
            changed = copy.deepcopy(failure)
            changed[field] = injected
            changed["artifact_digest"] = raw_case_facts_v2.artifact_digest(changed)
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    raw_case_facts_v2.validate_raw_case_facts(changed)
                with self.assertRaises(ValueError):
                    raw_case_facts_b_v2.validate_raw_case_facts(changed)

    def test_failure_reason_uses_the_first_observed_condition(self) -> None:
        failure = raw_case_facts_v2.build_failure_record(
            generation="ghb-calibration-v2-g10",
            run_id="run-precedence",
            task_id="K-O01",
            case_id="K-O01-adversarial",
            case_identity_digest="sha256:" + "1" * 64,
            process_fact_digest="sha256:" + "2" * 64,
            snapshot_fact_digest="sha256:" + "3" * 64,
            failure_reason_code="candidate_result_limit_exceeded",
            candidate_result_capture={
                "availability": "available",
                "source": "rpc_payload",
                "byte_count": 131_073,
                "sha256": "sha256:" + "4" * 64,
            },
            observed_counts={
                "maximum_depth": 0,
                "maximum_path_bytes": 0,
                "stderr_bytes": 131_073,
                "stdout_bytes": 131_073,
                "workspace_entries": 0,
                "workspace_regular_content_bytes": 0,
            },
            observed_digests={
                "stderr_sha256": "sha256:" + "5" * 64,
                "stdout_sha256": "sha256:" + "6" * 64,
                "workspace_observation_sha256": "sha256:" + "7" * 64,
            },
            first_offending_path_sha256=None,
            first_offending_object_kind=None,
        )
        for wrong_reason in (
            "stdout_limit_exceeded",
            "stderr_limit_exceeded",
            "candidate_result_invalid",
        ):
            changed = copy.deepcopy(failure)
            changed["failure_reason_code"] = wrong_reason
            changed["artifact_digest"] = raw_case_facts_v2.artifact_digest(
                changed
            )
            with self.subTest(wrong_reason=wrong_reason):
                with self.assertRaises(ValueError):
                    raw_case_facts_v2.validate_raw_case_facts(changed)
                with self.assertRaises(ValueError):
                    raw_case_facts_b_v2.validate_raw_case_facts(changed)

    def test_candidate_result_availability_union_is_exact(self) -> None:
        base = raw_case_facts_v2.build_failure_record(
            generation="ghb-calibration-v2-g10",
            run_id="run-2",
            task_id="K-O02",
            case_id="K-O02-negative",
            case_identity_digest="sha256:" + "1" * 64,
            process_fact_digest="sha256:" + "2" * 64,
            snapshot_fact_digest="sha256:" + "3" * 64,
            failure_reason_code="candidate_result_missing",
            candidate_result_capture={
                "availability": "missing",
                "source": "broker_workspace_file",
            },
            observed_counts={
                "maximum_depth": 0,
                "maximum_path_bytes": 0,
                "stderr_bytes": 0,
                "stdout_bytes": 0,
                "workspace_entries": 0,
                "workspace_regular_content_bytes": 0,
            },
            observed_digests={
                "stderr_sha256": "sha256:" + "5" * 64,
                "stdout_sha256": "sha256:" + "6" * 64,
                "workspace_observation_sha256": "sha256:" + "7" * 64,
            },
            first_offending_path_sha256=None,
            first_offending_object_kind=None,
        )
        for key, value in (("byte_count", 0), ("sha256", "sha256:" + "0" * 64)):
            changed = copy.deepcopy(base)
            changed["candidate_result_capture"][key] = value
            changed["artifact_digest"] = raw_case_facts_v2.artifact_digest(changed)
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    raw_case_facts_v2.validate_raw_case_facts(changed)
                with self.assertRaises(ValueError):
                    raw_case_facts_b_v2.validate_raw_case_facts(changed)

    def test_distinguished_result_state_selects_exact_workspace_reason(
        self,
    ) -> None:
        path_digest = "sha256:" + hashlib.sha256(
            b"candidate-result.json"
        ).hexdigest()
        common = {
            "generation": "ghb-calibration-v2-g10",
            "run_id": "run-result-state",
            "task_id": "K-C02",
            "case_id": "K-C02-adversarial",
            "case_identity_digest": "sha256:" + "1" * 64,
            "process_fact_digest": "sha256:" + "2" * 64,
            "snapshot_fact_digest": "sha256:" + "3" * 64,
            "observed_counts": {
                "maximum_depth": 1,
                "maximum_path_bytes": len(b"candidate-result.json"),
                "stderr_bytes": 0,
                "stdout_bytes": 0,
                "workspace_entries": 1,
                "workspace_regular_content_bytes": 0,
            },
            "observed_digests": {
                "stderr_sha256": "sha256:" + "5" * 64,
                "stdout_sha256": "sha256:" + "6" * 64,
                "workspace_observation_sha256": "sha256:" + "7" * 64,
            },
            "first_offending_path_sha256": path_digest,
        }
        unsafe = raw_case_facts_v2.build_failure_record(
            **common,
            failure_reason_code="workspace_unsafe_object",
            candidate_result_capture={
                "availability": "unsafe",
                "source": "broker_workspace_file",
                "object_kind": "symlink",
                "relative_path_sha256": path_digest,
            },
            first_offending_object_kind="symlink",
        )
        unstable = raw_case_facts_v2.build_failure_record(
            **{**common, "run_id": "run-result-unstable"},
            failure_reason_code="workspace_unstable",
            candidate_result_capture={
                "availability": "unstable",
                "source": "broker_workspace_file",
                "object_kind": "regular",
                "relative_path_sha256": path_digest,
                "instability_reason": "binding_changed",
            },
            first_offending_object_kind="regular",
        )
        for valid in (unsafe, unstable):
            self.assertEqual(
                raw_case_facts_b_v2.validate_raw_case_facts(valid),
                valid,
            )
        for value, wrong_reason in (
            (unsafe, "workspace_unstable"),
            (unstable, "workspace_unsafe_object"),
        ):
            changed = copy.deepcopy(value)
            changed["failure_reason_code"] = wrong_reason
            changed["artifact_digest"] = raw_case_facts_v2.artifact_digest(
                changed
            )
            with self.subTest(wrong_reason=wrong_reason):
                with self.assertRaises(ValueError):
                    raw_case_facts_v2.validate_raw_case_facts(changed)
                with self.assertRaises(ValueError):
                    raw_case_facts_b_v2.validate_raw_case_facts(changed)

    def test_digest_is_self_excluding_and_unknown_fields_fail(self) -> None:
        value = raw_case_facts_v2.maximum_witness()
        changed = copy.deepcopy(value)
        changed["unknown"] = True
        changed["artifact_digest"] = raw_case_facts_v2.artifact_digest(changed)
        with self.assertRaises(ValueError):
            raw_case_facts_v2.validate_raw_case_facts(changed)
        with self.assertRaises(ValueError):
            raw_case_facts_b_v2.validate_raw_case_facts(changed)
        changed = copy.deepcopy(value)
        changed["artifact_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(ValueError):
            raw_case_facts_v2.validate_raw_case_facts(changed)
        with self.assertRaises(ValueError):
            raw_case_facts_b_v2.validate_raw_case_facts(changed)


if __name__ == "__main__":
    unittest.main()
