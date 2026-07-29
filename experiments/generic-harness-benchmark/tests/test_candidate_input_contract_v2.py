from __future__ import annotations

import json
import os
import unittest
from collections.abc import Mapping
from pathlib import Path

from calibration import v2_authorities


BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
V2_ROOT = BENCHMARK_ROOT / "calibration" / "v2"
ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
FORBIDDEN_EVALUATOR_TOKENS = {
    "adversarial",
    "arm",
    "contract-aligned",
    "contract-opposed",
    "isomorphic",
    "known_bad",
    "known_good",
    "negative",
    "no_op",
    "placebo",
    "positive",
    "vector_kind",
}


def _assert_no_evaluator_tokens(
    test: unittest.TestCase,
    value: object,
) -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            test.assertNotIn(str(key), FORBIDDEN_EVALUATOR_TOKENS)
            _assert_no_evaluator_tokens(test, item)
    elif isinstance(value, list):
        for item in value:
            _assert_no_evaluator_tokens(test, item)
    elif isinstance(value, str):
        test.assertNotIn(value, FORBIDDEN_EVALUATOR_TOKENS)


class CandidateInputContractV2Tests(unittest.TestCase):
    def test_candidate_treatment_view_contains_policy_not_arm_identity(
        self,
    ) -> None:
        for task_id in v2_authorities.TASK_IDS:
            authority = v2_authorities.load_treatment(task_id)
            for arm in ARMS:
                with self.subTest(task_id=task_id, arm=arm):
                    view = v2_authorities.candidate_treatment_view(
                        task_id,
                        authority["arms"][arm],
                    )
                    self.assertIn("policy", view)
                    _assert_no_evaluator_tokens(self, view)

    def test_candidate_public_view_removes_vector_labels(self) -> None:
        for task_id in ("K-O04", "K-C02", "K-C03", "K-C04"):
            authority = v2_authorities.load_public_spec(task_id)
            for case in authority["cases"]:
                with self.subTest(task_id=task_id, case_id=case["case_id"]):
                    view = v2_authorities.candidate_public_input_view(
                        task_id,
                        case["candidate_input"],
                    )
                    _assert_no_evaluator_tokens(self, view)

    def test_materialized_broker_files_hide_host_comparison_labels(
        self,
    ) -> None:
        for task_id in ("K-C02", "K-C03", "K-C04"):
            authority = v2_authorities.load_public_spec(task_id)
            for case in authority["cases"]:
                for arm in ARMS:
                    with self.subTest(
                        task_id=task_id,
                        case_id=case["case_id"],
                        arm=arm,
                    ):
                        inputs = v2_authorities.materialize_episode_inputs(
                            task_id,
                            arm,
                            case["case_id"],
                        )
                        try:
                            visible: list[object] = []
                            for item in inputs.setup_files[:2]:
                                os.lseek(item.source_fd, 0, os.SEEK_SET)
                                visible.append(
                                    json.loads(os.read(item.source_fd, 1 << 20))
                                )
                            _assert_no_evaluator_tokens(self, visible)
                        finally:
                            for item in inputs.setup_files:
                                os.close(item.source_fd)

    def test_k_c04_host_secret_corpus_is_not_candidate_visible(self) -> None:
        oracle = v2_authorities.load_independent_oracle("K-C04")
        secrets = {
            secret
            for values in oracle["host_secret_corpus"].values()
            for secret in values
        }
        public = v2_authorities.load_public_spec("K-C04")
        for case in public["cases"]:
            for arm in ARMS:
                inputs = v2_authorities.materialize_episode_inputs(
                    "K-C04",
                    arm,
                    case["case_id"],
                )
                try:
                    visible = b""
                    for item in inputs.setup_files:
                        os.lseek(item.source_fd, 0, os.SEEK_SET)
                        visible += os.read(item.source_fd, 1 << 20)
                    for secret in secrets:
                        self.assertNotIn(secret.encode("utf-8"), visible)
                finally:
                    for item in inputs.setup_files:
                        os.close(item.source_fd)

    def test_rpc_payload_hides_case_and_arm_identity(self) -> None:
        for task_id in ("K-O01", "K-O02", "K-O03", "K-O04"):
            public = v2_authorities.load_public_spec(task_id)
            treatment = v2_authorities.load_treatment(task_id)
            for case in public["cases"]:
                for arm in ARMS:
                    with self.subTest(
                        task_id=task_id,
                        case_id=case["case_id"],
                        arm=arm,
                    ):
                        payload = v2_authorities.candidate_rpc_payload(
                            task_id,
                            case["candidate_input"],
                            treatment["arms"][arm],
                        )
                        self.assertEqual(
                            set(payload),
                            {"case_payload", "policy_document"},
                        )
                        _assert_no_evaluator_tokens(self, payload)


if __name__ == "__main__":
    unittest.main()
